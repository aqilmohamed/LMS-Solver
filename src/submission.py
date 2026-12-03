"""Submission module with automated headed browser execution.

Can run in:
1. --dry-run mode (default): records prompts, code, and test results locally.
2. --submit mode: opens a visible browser window, navigates to each problem's /solve workspace,
   inserts the verified Python solution into Monaco, clicks Submit, and records the verdict.
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from playwright.sync_api import sync_playwright, Page, BrowserContext

from src.config import (
    PROBLEMS_DIR,
    SOLUTIONS_DIR,
    STORAGE_STATE_PATH,
    USER_AGENT,
    LMS_BASE_URL,
    LMS_BROWSER_TIMEOUT_MS,
)
from src.course_parser import Problem
from src.solver import TestResult

logger = logging.getLogger("lms.submission")


class SubmissionManager:
    """Manages solution persistence and controlled submission."""

    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run

    def record_dry_run(
        self,
        problem: Problem,
        solution_code: str,
        test_results: List[TestResult],
    ) -> Dict[str, Path]:
        """Saves prompt, solution code, and test run results locally under data/."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = "".join(c if c.isalnum() else "_" for c in problem.title.lower()).strip("_")
        base_name = f"{problem.problem_id}_{slug}"

        # 1. Save problem statement
        prob_file = PROBLEMS_DIR / f"{base_name}.md"
        with open(prob_file, "w", encoding="utf-8") as f:
            f.write(f"# {problem.title}\n\n")
            f.write(f"**Problem ID:** `{problem.problem_id}`  \n")
            f.write(f"**URL:** {problem.url}  \n")
            if problem.deadline:
                f.write(f"**Deadline:** {problem.deadline.isoformat()}  \n")
            f.write(f"\n## Description\n\n{problem.description}\n\n")
            if problem.constraints:
                f.write("## Constraints\n\n")
                for c in problem.constraints:
                    f.write(f"- {c}\n")
            if problem.test_cases:
                f.write("\n## Sample Test Cases\n\n")
                for i, tc in enumerate(problem.test_cases, 1):
                    f.write(f"### Test Case {i}\n")
                    f.write(f"**Input:**\n```\n{tc.input_data}\n```\n\n")
                    f.write(f"**Expected Output:**\n```\n{tc.expected_output}\n```\n\n")

        # 2. Save solution code
        sol_file = SOLUTIONS_DIR / f"{base_name}_{timestamp}.py"
        with open(sol_file, "w", encoding="utf-8") as f:
            f.write(solution_code)

        # 3. Save test results log
        results_file = SOLUTIONS_DIR / f"{base_name}_{timestamp}_results.json"
        results_data = [
            {
                "test_case": r.test_case_idx,
                "passed": r.passed,
                "expected": r.expected_output,
                "actual": r.actual_output,
                "time_sec": r.execution_time_sec,
                "error": r.error_message,
            }
            for r in test_results
        ]
        with open(results_file, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "problem_id": problem.problem_id,
                    "title": problem.title,
                    "timestamp": timestamp,
                    "dry_run": self.dry_run,
                    "all_passed": all(r.passed for r in test_results),
                    "test_cases": results_data,
                },
                f,
                indent=2,
            )

        logger.info(
            "[DRY-RUN] Saved problem prompt: %s, solution: %s, test results: %s",
            prob_file,
            sol_file,
            results_file,
        )

        return {
            "problem": prob_file,
            "solution": sol_file,
            "results": results_file,
        }

    def submit_problem_in_page(
        self,
        page: Page,
        problem: Problem,
        solution_code: str,
        course_id: str = "cmukqulxo07b92iuftcmscwzy",
    ) -> Tuple[bool, str]:
        """Submits a single problem using an active Playwright page."""
        solve_url = f"{LMS_BASE_URL}/problems/{problem.slug}/solve?courseId={course_id}"
        logger.info("Opening problem solve workspace: %s", solve_url)

        try:
            # Auto-accept any confirmation dialogs (e.g. "Confirm submission?")
            page.on("dialog", lambda d: d.accept())

            for attempt in range(2):
                try:
                    page.goto(solve_url, wait_until="domcontentloaded", timeout=45000)
                    break
                except Exception as nav_err:
                    if attempt == 0:
                        logger.warning("Navigation attempt 1 failed (%s); retrying in 3s...", nav_err)
                        time.sleep(3)
                    else:
                        raise
            time.sleep(3)

            # Wait for Monaco editor to mount in DOM
            for _ in range(20):
                if page.locator(".monaco-editor").count() > 0:
                    break
                time.sleep(1)

            # Check if language is Python
            lang_combobox = page.locator('[role="combobox"]:has-text("Python")').first
            if not lang_combobox.count():
                logger.info("Selecting Python in language combobox...")
                cb = page.locator('[role="combobox"]').first
                if cb.count():
                    cb.click()
                    time.sleep(1)
                    py_opt = page.locator('[role="option"]:has-text("Python"), div:has-text("Python")').first
                    if py_opt.count():
                        py_opt.click()
                        time.sleep(1)

            # Inject solution code into Monaco Editor directly via React Fiber
            logger.info("Setting solution code in Monaco editor...")
            set_success = page.evaluate('''(newCode) => {
                let el = document.querySelector('.monaco-editor');
                let curr = el;
                while (curr) {
                    let key = Object.keys(curr).find(k => k.startsWith('__reactFiber$'));
                    if (key) {
                        let f = curr[key];
                        while (f) {
                            if (f.memoizedProps && f.memoizedProps.onMount) {
                                let p = f;
                                while (p) {
                                    if (p.memoizedState) {
                                        let s = p.memoizedState;
                                        while (s) {
                                            if (s.memoizedState && typeof s.memoizedState === 'object') {
                                                let ed = s.memoizedState.setValue ? s.memoizedState : (s.memoizedState.current && s.memoizedState.current.setValue ? s.memoizedState.current : null);
                                                if (ed) {
                                                    ed.setValue(newCode);
                                                    return true;
                                                }
                                            }
                                            s = s.next;
                                        }
                                    }
                                    p = p.return;
                                }
                            }
                            f = f.return;
                        }
                    }
                    curr = curr.parentElement;
                }
                return false;
            }''', solution_code)

            if not set_success:
                logger.warning("Fiber setValue failed; falling back to editor click...")
                editor = page.locator(".monaco-editor .view-lines, .monaco-editor").first
                if editor.count():
                    editor.click()
                    time.sleep(0.5)
                    page.keyboard.press("Control+A")
                    page.keyboard.press("Backspace")
                    time.sleep(0.5)
                    page.keyboard.insert_text(solution_code)

            time.sleep(1)

            # Click Submit button
            submit_btn = page.locator('button:has-text("Submit")').first
            if not submit_btn.count():
                logger.error("Submit button not found!")
                return False, "Submit Button Not Found"

            logger.info("Clicking Submit button for '%s'...", problem.title)
            submit_btn.click()

            # Wait for submission evaluation to finish
            logger.info("Waiting for evaluation verdict...")
            body_text = ""
            for _ in range(15):
                time.sleep(1)
                try:
                    body_text = page.locator("body").inner_text()
                    if any(kw in body_text for kw in ["All test cases passed", "Accepted", "Wrong Answer", "Time Limit Exceeded", "Runtime Error"]):
                        break
                except Exception:
                    pass

            # Capture screenshot of result
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            screenshot_path = SOLUTIONS_DIR / f"{problem.slug}_{timestamp}_submitted.png"
            page.screenshot(path=str(screenshot_path))
            logger.info("Captured submission screenshot: %s", screenshot_path)

            # Check verdict text in output/tabs
            verdict = "Submitted"
            if any(kw in body_text for kw in ["All test cases passed", "Accepted", "Score: 100", "100%"]):
                verdict = "ACCEPTED (All Tests Passed)"
                logger.info("Problem '%s': %s", problem.title, verdict)
            elif "Time Limit Exceeded" in body_text:
                verdict = "Time Limit Exceeded"
                logger.warning("Problem '%s': %s", problem.title, verdict)
            elif "Wrong Answer" in body_text:
                verdict = "Wrong Answer"
                logger.warning("Problem '%s': %s", problem.title, verdict)
            else:
                logger.info("Problem '%s' submission finished.", problem.title)

            # Pause so user can observe the browser
            time.sleep(3)
            return True, verdict

        except Exception as e:
            logger.error("Error submitting problem %s: %s", problem.slug, e)
            return False, str(e)

    def batch_submit(
        self,
        problems_with_code: List[Tuple[Problem, str]],
        course_id: str = "cmukqulxo07b92iuftcmscwzy",
        headed: bool = True,
    ) -> List[Dict[str, Any]]:
        """Opens a visible browser window and submits each problem sequentially."""
        if self.dry_run:
            logger.warning("[DRY-RUN SAFEGUARD] Submission skipped because dry_run=True.")
            return []

        logger.info(
            "Launching browser for batch submission (%d problems, headed=%s)...",
            len(problems_with_code),
            headed,
        )

        results = []
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=not headed,
                args=["--disable-blink-features=AutomationControlled"],
            )
            context = browser.new_context(
                storage_state=str(STORAGE_STATE_PATH),
                user_agent=USER_AGENT,
                viewport={"width": 1600, "height": 960},
            )
            page = context.new_page()

            for i, (prob, code) in enumerate(problems_with_code, 1):
                logger.info("\n" + "=" * 60)
                logger.info("[%d/%d] Submitting: %s", i, len(problems_with_code), prob.title)
                logger.info("=" * 60)

                success, verdict = self.submit_problem_in_page(page, prob, code, course_id=course_id)
                results.append({
                    "problem": prob.title,
                    "slug": prob.slug,
                    "success": success,
                    "verdict": verdict,
                })

            logger.info("All problems processed. Keeping window open for 5 seconds...")
            time.sleep(5)
            browser.close()

        return results
