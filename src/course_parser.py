"""Phase 2: Course & Weekly Problem Parser.

Extracts weekly modules, active/upcoming assignments, deadlines, problem status (SOLVED vs UNSOLVED),
starter code, and test cases using both Next.js RSC data and DOM parsing fallbacks.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple

import requests
from bs4 import BeautifulSoup

from src.config import LMS_BASE_URL

logger = logging.getLogger("lms.parser")


@dataclass
class TestCase:
    input_data: str
    expected_output: str
    is_sample: bool = True
    points: int = 0
    explanation: Optional[str] = None


@dataclass
class Problem:
    problem_id: str
    title: str
    slug: str
    url: str
    difficulty: str = "INTERMEDIATE"
    category: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    week_number: Optional[int] = None
    deadline: Optional[datetime] = None
    deadline_state: Optional[str] = None  # e.g., "ON_TIME", "DUE", "LATE"
    time_limit_sec: float = 2.0
    memory_limit_mb: int = 256
    description: str = ""
    input_format: str = ""
    output_format: str = ""
    constraints: List[str] = field(default_factory=list)
    starter_code_py: Optional[str] = None
    test_cases: List[TestCase] = field(default_factory=list)
    submission_status: str = "UNSOLVED"  # "SOLVED" or "UNSOLVED"
    raw_metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_solved(self) -> bool:
        return self.submission_status.upper() == "SOLVED"


@dataclass
class WeekModule:
    week_id: str
    week_number: int
    title: str
    status: str  # "OPEN", "CLOSED", "UPCOMING"
    opens_at: Optional[datetime] = None
    closes_at: Optional[datetime] = None
    problem_count: int = 0
    solved_count: int = 0
    problems: List[Problem] = field(default_factory=list)

    @property
    def is_current(self) -> bool:
        """Determines if the week is currently active and open for submissions."""
        if self.status.upper() != "OPEN":
            return False
        now = datetime.now(timezone.utc)
        if self.closes_at and now > self.closes_at:
            return False
        return True

    @property
    def unsolved_problems(self) -> List[Problem]:
        """Returns only problems that are not yet solved."""
        return [p for p in self.problems if not p.is_solved]


class CourseParser:
    """Parses course structure, weekly assignments, and problem details."""

    def __init__(self, course_id: str = "cmukqulxo07b92iuftcmscwzy"):
        self.course_id = course_id

    @staticmethod
    def _parse_iso_date(date_str: Optional[str]) -> Optional[datetime]:
        """Safely parses ISO 8601 date strings."""
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except Exception:
            return None

    def extract_rsc_data(self, html_content: str) -> Dict[str, Any]:
        """Extracts serialized Next.js React Server Component JSON from script pushes."""
        # Find all self.__next_f.push([1, "..."]) chunks
        idx = 0
        target_chunk = ""
        while True:
            start = html_content.find('self.__next_f.push([1,"', idx)
            if start == -1:
                break
            start_str = start + len('self.__next_f.push([1,"')
            end_str = html_content.find('"])</script>', start_str)
            if end_str == -1:
                end_str = html_content.find('"])', start_str)
            if end_str != -1:
                chunk = html_content[start_str:end_str]
                if "closesAt" in chunk or "Week 1" in chunk:
                    target_chunk = chunk
                    break
                idx = end_str + 3
            else:
                break

        if not target_chunk:
            logger.warning("Could not locate course data chunk in RSC scripts.")
            return {}

        clean_chunk = target_chunk.encode().decode("unicode_escape")

        # 1. Extract courseId
        course_id_match = re.search(r'courseId=([a-zA-Z0-9]+)', clean_chunk)
        if course_id_match:
            self.course_id = course_id_match.group(1)

        # 2. Extract weeks array
        weeks_data = []
        weeks_match = re.search(r'\[\{"id":"[a-z0-9]+","title":"Week 1".*?\}\]', clean_chunk)
        if weeks_match:
            try:
                weeks_data = json.loads(weeks_match.group(0))
            except Exception as e:
                logger.error("Failed parsing weeks JSON: %s", e)

        # 3. Extract problems array
        problems_data = []
        prob_match = re.search(r'\[\{"id":"[a-z0-9]+","title":".*?","slug":".*?"difficulty":.*?\}\]', clean_chunk)
        if prob_match:
            try:
                problems_data = json.loads(prob_match.group(0))
            except Exception as e:
                logger.error("Failed parsing problems JSON: %s", e)

        # 4. Extract hrefBySlug mapping
        hrefs_data = {}
        href_match = re.search(r'"hrefBySlug":(\{.*?\})', clean_chunk)
        if href_match:
            try:
                hrefs_data = json.loads(href_match.group(1))
            except Exception as e:
                logger.error("Failed parsing hrefBySlug JSON: %s", e)

        return {
            "weeks": weeks_data,
            "problems": problems_data,
            "hrefBySlug": hrefs_data,
            "courseId": self.course_id,
        }

    def parse_course(self, html_content: str) -> List[WeekModule]:
        """Parses course page into a list of WeekModule objects with attached Problems."""
        data = self.extract_rsc_data(html_content)
        weeks_raw = data.get("weeks", [])
        problems_raw = data.get("problems", [])
        hrefs = data.get("hrefBySlug", {})

        # Map problems by ID
        problems_by_id: Dict[str, Problem] = {}
        for p in problems_raw:
            pid = p.get("id", "")
            title = p.get("title", "")
            slug = p.get("slug", "")
            diff = p.get("difficulty", "INTERMEDIATE")
            cat = p.get("category")
            tags = p.get("tags", [])
            raw_status = p.get("status")
            status = "SOLVED" if raw_status and raw_status.upper() == "SOLVED" else "UNSOLVED"

            deadline_info = p.get("deadline") or {}
            deadline_state = deadline_info.get("state")
            closes_at = self._parse_iso_date(deadline_info.get("closesAt"))

            rel_href = hrefs.get(slug, f"/problems/{slug}?courseId={self.course_id}")
            full_url = f"{LMS_BASE_URL}{rel_href}" if rel_href.startswith("/") else rel_href

            problem_obj = Problem(
                problem_id=pid,
                title=title,
                slug=slug,
                url=full_url,
                difficulty=diff,
                category=cat,
                tags=tags,
                deadline=closes_at,
                deadline_state=deadline_state,
                submission_status=status,
                raw_metadata=p,
            )
            problems_by_id[pid] = problem_obj

        # Build WeekModules
        modules: List[WeekModule] = []
        for w in weeks_raw:
            wid = w.get("id", "")
            wtitle = w.get("title", "")
            wstatus = w.get("status", "OPEN")
            opens_at = self._parse_iso_date(w.get("opensAt"))
            closes_at = self._parse_iso_date(w.get("closesAt"))
            p_count = w.get("problemCount") or 0
            on_time = w.get("onTime") or 0
            late = w.get("late") or 0

            # Extract week number from title (e.g., "Week 6" -> 6)
            week_num = 0
            num_match = re.search(r"\d+", wtitle)
            if num_match:
                week_num = int(num_match.group(0))

            attached_problems: List[Problem] = []
            for pid in w.get("problemIds", []):
                prob = problems_by_id.get(pid)
                if prob:
                    prob.week_number = week_num
                    attached_problems.append(prob)

            module = WeekModule(
                week_id=wid,
                week_number=week_num,
                title=wtitle,
                status=wstatus,
                opens_at=opens_at,
                closes_at=closes_at,
                problem_count=p_count or len(attached_problems),
                solved_count=on_time + late,
                problems=attached_problems,
            )
            modules.append(module)

        # Sort weeks by week_number
        modules.sort(key=lambda m: m.week_number)
        logger.info("Parsed %d weekly modules with %d total problems.", len(modules), len(problems_by_id))
        return modules

    def get_target_week(self, weeks: List[WeekModule]) -> Optional[WeekModule]:
        """Finds the active open week with unsolved problems, or the latest open week."""
        # 1. Look for open weeks with unsolved problems
        for w in weeks:
            if w.status.upper() == "OPEN" and len(w.unsolved_problems) > 0:
                return w
        # 2. Fallback to any current/open week
        for w in reversed(weeks):
            if w.is_current or w.status.upper() == "OPEN":
                return w
        return weeks[-1] if weeks else None

    def fetch_problem_details(self, problem: Problem, session: requests.Session) -> Problem:
        """Enriches Problem with full description, test cases, and Python starter code via API."""
        from src.config import PROBLEMS_DIR

        cache_file = PROBLEMS_DIR / f"{problem.slug}.json"
        data = None

        # 1. Check local cache first
        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                logger.info("Loaded problem '%s' from local cache.", problem.slug)
            except Exception as e:
                logger.debug("Failed reading cache file %s: %s", cache_file, e)

        # 2. Fetch from API if not in cache
        if not data:
            api_url = f"{LMS_BASE_URL}/api/problems/{problem.slug}?courseId={self.course_id}"
            headers = {
                "Referer": problem.url or f"{LMS_BASE_URL}/courses/competitive-coding/competitive",
                "Accept": "application/json, text/plain, */*",
            }

            for attempt in range(3):
                logger.info("Fetching problem details from API (attempt %d/3): %s", attempt + 1, api_url)
                try:
                    resp = session.get(api_url, headers=headers, timeout=20)
                    if resp.status_code == 200:
                        payload = resp.json()
                        data = payload.get("problem", {})
                        if data:
                            # Save to cache
                            try:
                                with open(cache_file, "w", encoding="utf-8") as f:
                                    json.dump(data, f, indent=2)
                                logger.info("Cached problem definition to %s", cache_file)
                            except Exception as ce:
                                logger.debug("Failed saving cache: %s", ce)
                        break
                    else:
                        logger.warning("API returned HTTP %d for %s", resp.status_code, problem.slug)
                except Exception as e:
                    logger.warning("Attempt %d failed fetching %s: %s", attempt + 1, problem.slug, e)
                    import time
                    time.sleep(2)

        if not data:
            logger.error("Could not obtain problem details for %s", problem.slug)
            return problem

        try:
            # Parse statement & formats
            raw_statement = data.get("statement", "")
            # Convert basic HTML to plain text for prompt
            soup = BeautifulSoup(raw_statement, "html.parser")
            problem.description = soup.get_text(separator="\n", strip=True)
            problem.input_format = data.get("inputFormat", "")
            problem.output_format = data.get("outputFormat", "")

            # Constraints
            constraints_raw = data.get("constraints", "")
            if constraints_raw:
                problem.constraints = [c.strip() for c in constraints_raw.split("\n") if c.strip()]

            # Limits
            problem.time_limit_sec = float(data.get("timeLimit", 2.0))
            problem.memory_limit_mb = int(data.get("memoryLimit", 256))

            # Starter Code (extract Python)
            starter_codes = data.get("starterCodes", [])
            for sc in starter_codes:
                if sc.get("language", "").upper() == "PYTHON":
                    problem.starter_code_py = sc.get("code")
                    break

            # Test Cases (Public / Samples)
            test_cases: List[TestCase] = []
            for tc in data.get("testCases", []):
                # Only include public/sample test cases with valid input
                tc_type = tc.get("type", "").upper()
                input_data = tc.get("input", "")
                expected = tc.get("expected", "")

                if input_data and input_data != "[Hidden]":
                    test_cases.append(
                        TestCase(
                            input_data=input_data,
                            expected_output=expected,
                            is_sample=(tc_type == "PUBLIC"),
                            points=tc.get("points", 0),
                        )
                    )

            problem.test_cases = test_cases
            logger.info(
                "Enriched problem '%s': %d test cases, Python starter code: %s",
                problem.title,
                len(test_cases),
                bool(problem.starter_code_py),
            )
        except Exception as e:
            logger.error("Exception parsing problem details for %s: %s", problem.slug, e)

        return problem
