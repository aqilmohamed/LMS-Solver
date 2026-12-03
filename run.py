"""Main entry point for BMSCE LMS Competitive Coding Automation (Phases 1-3).

Features:
- Discovers course structure, weekly modules, deadlines, and problem statuses.
- Supports --dry-run (default): generates solutions and tests locally against sample test cases.
- Supports --submit: opens a visible browser window (headed mode), navigates to each problem's
  /solve workspace, types the verified Python solution into Monaco, clicks Submit, and records the verdict.
"""

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Tuple

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding="utf-8")

from src.config import (
    LMS_EMAIL,
    LMS_PASSWORD,
    LMS_COURSE_URL,
    RECON_HTML_PATH,
    DRY_RUN,
    LMS_HEADLESS,
)
from src.session_manager import LMSSessionManager
from src.course_parser import CourseParser, WeekModule, Problem
from src.solver import LocalRunner, get_solution, SOLUTIONS_DB
from src.submission import SubmissionManager

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("lms.runner")


def display_weeks_table(weeks: List[WeekModule], target_week: Optional[WeekModule]):
    print("\n" + "=" * 80)
    print(f" {'WEEK':<10} {'STATUS':<12} {'PROGRESS':<12} {'DEADLINE (UTC)':<24} {'INFO'}")
    print("=" * 80)
    for w in weeks:
        is_target = target_week and w.week_number == target_week.week_number
        marker = "-> [TARGET]" if is_target else ("[CURRENT]" if w.is_current else "")
        progress = f"{w.solved_count}/{w.problem_count} solved"
        deadline_str = w.closes_at.strftime("%Y-%m-%d %H:%M UTC") if w.closes_at else "No deadline"
        print(f" {w.title:<10} {w.status:<12} {progress:<12} {deadline_str:<24} {marker}")
    print("=" * 80 + "\n")


def display_unsolved_problems(problems: List[Problem]):
    print(f" Found {len(problems)} Unsolved Problem(s):")
    print("-" * 80)
    for idx, p in enumerate(problems, 1):
        deadline_text = p.deadline.strftime("%Y-%m-%d %H:%M") if p.deadline else "N/A"
        has_sol = "[SOLVED AVAILABLE]" if p.slug in SOLUTIONS_DB else ""
        print(f" {idx:2d}. [{p.difficulty:<12}] {p.title} {has_sol}")
        print(f"     Slug     : {p.slug}")
        print(f"     Deadline : {deadline_text} ({p.deadline_state or 'N/A'})")
        print(f"     URL      : {p.url}")
    print("-" * 80 + "\n")


def main():
    parser = argparse.ArgumentParser(description="BMSCE LMS Competitive Coding Automation")
    parser.add_argument(
        "--week",
        type=int,
        default=None,
        help="Target specific week number (e.g. --week 6). Defaults to current active week.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Number of unsolved problems to process (default: 0 = all problems in the week).",
    )
    parser.add_argument(
        "--problem",
        type=str,
        default=None,
        help="Process a specific problem by slug (e.g. --problem p26-i13-watchtower-placement)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Run without submitting code to LMS",
    )
    parser.add_argument(
        "--submit",
        action="store_true",
        default=False,
        help="Enable live submission in a visible browser window",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        default=False,
        help="Run browser headless instead of visible window when submitting",
    )
    parser.add_argument(
        "--refresh-course",
        action="store_true",
        help="Force re-fetching course DOM from LMS instead of using latest cached HTML",
    )
    args = parser.parse_args()

    # Determine execution mode: submit if --submit requested, otherwise dry-run
    is_submit_mode = args.submit
    is_headed = not args.headless

    print("=" * 80)
    print(" BMSCE LMS COMPETITIVE CODING AUTOMATION WORKFLOW")
    print("=" * 80)
    print(f" Execution Mode : {'[LIVE BROWSER SUBMIT]' if is_submit_mode else '[DRY-RUN SAFEGUARD ACTIVE]'}")
    print(f" Browser Window : {'VISIBLE (HEADED)' if is_headed else 'HEADLESS'}")
    print(f" Target Course  : {LMS_COURSE_URL}")
    print("=" * 80)

    # 1. Initialize session manager
    session_mgr = LMSSessionManager(email=LMS_EMAIL, password=LMS_PASSWORD)
    session_mgr.load_saved_cookies_to_http()
    session = session_mgr.http_session

    # 2. Obtain course HTML (live or cached)
    course_html = ""
    if not args.refresh_course and RECON_HTML_PATH.exists():
        logger.info("Loading course page structure from latest local dump: %s", RECON_HTML_PATH)
        with open(RECON_HTML_PATH, "r", encoding="utf-8") as f:
            course_html = f.read()

    if not course_html or args.refresh_course:
        logger.info("Fetching fresh course page from %s...", LMS_COURSE_URL)
        try:
            resp = session.get(LMS_COURSE_URL, timeout=20)
            if resp.status_code == 200:
                course_html = resp.text
                with open(RECON_HTML_PATH, "w", encoding="utf-8") as f:
                    f.write(course_html)
        except Exception as e:
            logger.warning("Live fetch failed: %s. Using cached dump if available.", e)
            if RECON_HTML_PATH.exists():
                with open(RECON_HTML_PATH, "r", encoding="utf-8") as f:
                    course_html = f.read()

    if not course_html:
        logger.error("No course HTML available. Please run 'python recon.py' first.")
        sys.exit(1)

    # 3. Parse course weeks and problems
    course_parser = CourseParser()
    weeks = course_parser.parse_course(course_html)
    if not weeks:
        logger.error("Failed to parse weekly modules from course HTML.")
        sys.exit(1)

    # Determine target week
    target_week: Optional[WeekModule] = None
    if args.week:
        target_week = next((w for w in weeks if w.week_number == args.week), None)
        if not target_week:
            logger.error("Specified week %d not found in course modules.", args.week)
            sys.exit(1)
    else:
        target_week = course_parser.get_target_week(weeks)

    display_weeks_table(weeks, target_week)

    if not target_week:
        logger.info("No active week found to process.")
        return

    print(f" Selected Target Week : {target_week.title} ({target_week.status})")
    print(f" Solved Progress      : {target_week.solved_count}/{target_week.problem_count}")
    print(f" Closes At            : {target_week.closes_at}")

    # 4. Filter unsolved problems
    unsolved = target_week.unsolved_problems
    if args.problem:
        unsolved = [p for p in target_week.problems if p.slug == args.problem]
        if not unsolved:
            for w in weeks:
                matching = [p for p in w.problems if p.slug == args.problem]
                if matching:
                    unsolved = matching
                    break

    if not unsolved:
        print(f"\n [ALL SOLVED] All problems in {target_week.title} are already completed!")
        return

    display_unsolved_problems(unsolved)

    to_process = unsolved if args.limit <= 0 else unsolved[:args.limit]
    print(f" Processing {len(to_process)} problem(s)...\n")

    # 5. Local Solution Verification
    runner = LocalRunner(timeout_sec=3.0)
    sub_mgr = SubmissionManager(dry_run=not is_submit_mode)

    verified_queue: List[Tuple[Problem, str]] = []

    for i, problem in enumerate(to_process, 1):
        print("=" * 80)
        print(f" [{i}/{len(to_process)}] Verifying Problem: {problem.title} ({problem.difficulty})")
        print("=" * 80)

        # Enrich problem details
        course_parser.fetch_problem_details(problem, session)

        # Retrieve solution code
        solution_code = get_solution(problem)
        if not solution_code:
            logger.error("No solution found for problem: %s", problem.slug)
            continue

        # Evaluate against local sample test cases
        test_results = runner.evaluate_solution(solution_code, problem)
        all_passed = all(r.passed for r in test_results) if test_results else False

        print(f" Description Length : {len(problem.description)} chars")
        print(f" Sample Test Cases  : {len(problem.test_cases)} case(s)")
        print(f" Solution Code Size : {len(solution_code)} chars")
        print(f"\n Local Test Verification ({len(test_results)} run):")
        for res in test_results:
            status_icon = "[PASS]" if res.passed else "[FAIL]"
            print(
                f"   {status_icon} Case {res.test_case_idx}: "
                f"{res.execution_time_sec*1000:.1f}ms - "
                f"{res.error_message or 'Output matched'}"
            )

        # Record dry-run artifacts
        artifacts = sub_mgr.record_dry_run(problem, solution_code, test_results)

        if all_passed:
            verified_queue.append((problem, solution_code))
        else:
            logger.warning("Local test cases failed for %s. Skipping submission queue.", problem.title)

        print("=" * 80 + "\n")

    print(f" Summary: {len(verified_queue)}/{len(to_process)} problems passed local verification.")

    # 6. Live Submission Phase
    if is_submit_mode:
        if not verified_queue:
            logger.error("No verified solutions ready for submission!")
            return

        print("\n" + "=" * 80)
        print(f" LAUNCHING BROWSER WINDOW TO SUBMIT {len(verified_queue)} PROBLEM(S)...")
        print("=" * 80)

        results = sub_mgr.batch_submit(
            verified_queue,
            course_id=course_parser.course_id,
            headed=is_headed,
        )

        print("\n" + "=" * 80)
        print(" BATCH SUBMISSION REPORT")
        print("=" * 80)
        for r in results:
            print(f" * {r['problem']:<40} : {r['verdict']}")
        print("=" * 80 + "\n")

    else:
        print("\n [INFO] Running in DRY-RUN mode. All solutions and test logs saved locally.")
        print(" To open the browser window and submit all solutions, run:")
        print("   python run.py --week 6 --submit\n")


if __name__ == "__main__":
    main()
