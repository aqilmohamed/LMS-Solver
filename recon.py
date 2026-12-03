"""Phase 1: LMS Reconnaissance & Inspection Module.

Performs authenticated discovery of:
- Course page DOM structure and React/Next.js hydration
- Active/upcoming assignments, weekly blocks, and deadlines
- Problem statement view, code editor presence, and test/submit controls
- Underlying REST/GraphQL/WebSocket network traffic
"""

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path
from typing import Dict, Any, List

from bs4 import BeautifulSoup

from src.config import (
    LMS_EMAIL,
    LMS_PASSWORD,
    LMS_COURSE_URL,
    LMS_HEADLESS,
    RECON_DIR,
    STORAGE_STATE_PATH,
    RECON_HTML_PATH,
    RECON_SCREENSHOT_PATH,
    RECON_SUMMARY_PATH,
    RECON_NETWORK_LOG_PATH,
    USER_AGENT,
    LMS_BROWSER_TIMEOUT_MS,
)
from src.session_manager import LMSSessionManager

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("lms.recon")


def analyze_html_structure(html_content: str, base_url: str) -> Dict[str, Any]:
    """Parses raw HTML with BeautifulSoup and extracts structural components."""
    soup = BeautifulSoup(html_content, "html.parser")

    # Basic metadata
    title = soup.title.string.strip() if soup.title and soup.title.string else ""

    # Headings
    headings = []
    for tag in ["h1", "h2", "h3", "h4"]:
        for el in soup.find_all(tag):
            text = el.get_text(separator=" ", strip=True)
            if text:
                headings.append({"tag": tag, "text": text})

    # Links analysis
    course_links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        text = a.get_text(separator=" ", strip=True)
        if href.startswith("/"):
            href = f"https://lms.bmsce.in{href}"
        if any(kw in href.lower() for kw in ["course", "problem", "assignment", "week", "exercise", "lab", "vpl"]):
            course_links.append({"text": text, "href": href})

    # Look for week / module / topic blocks
    week_patterns = re.compile(r"(week\s*\d+|module\s*\d+|topic\s*\d+|day\s*\d+|unit\s*\d+)", re.I)
    detected_weeks = []
    for el in soup.find_all(["div", "section", "article", "li"]):
        text = el.get_text(separator=" ", strip=True)
        match = week_patterns.search(text[:60])
        if match:
            heading = match.group(0)
            if heading not in [w["name"] for w in detected_weeks]:
                detected_weeks.append({
                    "name": heading,
                    "preview": text[:150],
                    "classes": el.get("class", []),
                })

    # Look for deadline / date indicators
    date_patterns = re.compile(
        r"(due|deadline|ends|submit by|closes|available until)[\s:]*([^\n\r<]{3,40})",
        re.I,
    )
    detected_deadlines = []
    for match in date_patterns.finditer(html_content):
        detected_deadlines.append({
            "prefix": match.group(1),
            "date_str": match.group(2).strip(),
        })

    # Code editor / problem solving elements detection
    code_editor_hints = []
    if "monaco-editor" in html_content:
        code_editor_hints.append("Monaco Editor detected")
    if "ace_editor" in html_content:
        code_editor_hints.append("Ace Editor detected")
    if soup.find("textarea"):
        code_editor_hints.append("Standard textarea detected")
    if "emkc.org" in html_content:
        code_editor_hints.append("Piston execution API referenced")

    # Detect interactive buttons
    action_buttons = []
    for btn in soup.find_all(["button", "a"]):
        btn_text = btn.get_text(separator=" ", strip=True)
        if any(kw in btn_text.lower() for kw in ["run", "test", "submit", "solve", "compile", "execute"]):
            action_buttons.append({
                "text": btn_text,
                "tag": btn.name,
                "classes": btn.get("class", []),
            })

    return {
        "title": title,
        "headings": headings[:15],
        "course_links_count": len(course_links),
        "sample_links": course_links[:15],
        "detected_sections_or_weeks": detected_weeks[:10],
        "detected_deadlines": detected_deadlines[:10],
        "code_editor_hints": code_editor_hints,
        "action_buttons": action_buttons[:10],
    }


def run_playwright_recon(
    url: str,
    headless: bool = True,
    inspect_first_problem: bool = True,
) -> Dict[str, Any]:
    """Runs in-depth browser recon with Playwright."""
    from playwright.sync_api import sync_playwright

    logger.info("Initializing Playwright browser recon for %s...", url)
    network_traffic: List[Dict[str, Any]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )

        context_kwargs: Dict[str, Any] = {
            "user_agent": USER_AGENT,
            "viewport": {"width": 1440, "height": 900},
        }
        if STORAGE_STATE_PATH.exists():
            context_kwargs["storage_state"] = str(STORAGE_STATE_PATH)

        context = browser.new_context(**context_kwargs)
        page = context.new_page()

        # Capture network traffic
        def on_request(req):
            if any(ext in req.url for ext in [".js", ".css", ".png", ".jpg", ".woff", ".ico"]):
                return
            network_traffic.append({
                "method": req.method,
                "url": req.url,
                "resource_type": req.resource_type,
            })

        page.on("request", on_request)

        # Navigate to target course page
        logger.info("Navigating to target course: %s", url)
        try:
            resp = page.goto(url, wait_until="networkidle", timeout=LMS_BROWSER_TIMEOUT_MS)
            logger.info("Page loaded with HTTP status: %s, Current URL: %s", resp.status if resp else "N/A", page.url)
        except Exception as e:
            logger.warning("Network idle timed out, proceeding with current DOM state: %s", e)

        # Handle login redirect if not already logged in
        if "/login" in page.url or "signin" in page.url:
            logger.warning("Landed on login page. Attempting credentials login...")
            if LMS_EMAIL and LMS_PASSWORD:
                try:
                    email_input = page.locator('input[type="email"], input[name="email"], #email').first
                    email_input.wait_for(state="visible", timeout=10000)
                    email_input.fill(LMS_EMAIL)

                    pass_input = page.locator('input[type="password"], input[name="password"], #password').first
                    pass_input.fill(LMS_PASSWORD)

                    submit_btn = page.locator('button[type="submit"], button:has-text("Sign in")').first
                    submit_btn.click()

                    page.wait_for_url(lambda u: "/login" not in u and "signin" not in u, timeout=20000)
                    logger.info("Login successful. Now at: %s", page.url)
                    context.storage_state(path=str(STORAGE_STATE_PATH))
                except Exception as login_err:
                    logger.error("Automated login failed during recon: %s", login_err)
            else:
                logger.error("No LMS_EMAIL / LMS_PASSWORD provided in .env!")

        # Allow client-side React hydration to settle
        time.sleep(3)

        # Save screenshot and DOM
        logger.info("Saving screenshot to %s...", RECON_SCREENSHOT_PATH)
        page.screenshot(path=str(RECON_SCREENSHOT_PATH), full_page=True)

        html_content = page.content()
        logger.info("Saving rendered HTML to %s (%d bytes)...", RECON_HTML_PATH, len(html_content))
        with open(RECON_HTML_PATH, "w", encoding="utf-8") as f:
            f.write(html_content)

        # Structural extraction
        summary = analyze_html_structure(html_content, url)
        summary["final_url"] = page.url
        summary["authenticated"] = "/login" not in page.url

        # Check for problem links to inspect problem detail page structure
        problem_link = None
        if inspect_first_problem and summary.get("sample_links"):
            for link in summary["sample_links"]:
                href = link.get("href", "")
                if any(k in href for k in ["/problem/", "/problems/", "/solve/", "/assignment/"]):
                    problem_link = href
                    break

        if problem_link and problem_link != page.url:
            logger.info("Detected specific problem link: %s. Inspecting problem workspace...", problem_link)
            try:
                page.goto(problem_link, wait_until="networkidle", timeout=20000)
                time.sleep(3)
                problem_html = page.content()
                problem_screenshot = RECON_DIR / "sample_problem.png"
                page.screenshot(path=str(problem_screenshot), full_page=True)
                summary["sample_problem_inspection"] = {
                    "url": problem_link,
                    "screenshot": str(problem_screenshot),
                    "analysis": analyze_html_structure(problem_html, problem_link),
                }
            except Exception as e:
                logger.warning("Failed inspecting sample problem: %s", e)

        # Save network traffic
        logger.info("Logged %d network requests.", len(network_traffic))
        with open(RECON_NETWORK_LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(network_traffic, f, indent=2)

        # Save overall summary
        with open(RECON_SUMMARY_PATH, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        browser.close()
        return summary


def run_http_recon(url: str, session: LMSSessionManager) -> Dict[str, Any]:
    """Runs lightweight HTTP recon using requests.Session."""
    logger.info("Running lightweight HTTP recon on %s...", url)
    resp = session.http_session.get(url, timeout=15)
    logger.info("HTTP Status: %d, Final URL: %s", resp.status_code, resp.url)

    html = resp.text
    with open(RECON_HTML_PATH, "w", encoding="utf-8") as f:
        f.write(html)

    summary = analyze_html_structure(html, url)
    summary["final_url"] = resp.url
    summary["authenticated"] = "/login" not in resp.url

    with open(RECON_SUMMARY_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


def main():
    parser = argparse.ArgumentParser(description="BMSCE LMS Reconnaissance & Inspection Tool (Phase 1)")
    parser.add_argument("--url", default=LMS_COURSE_URL, help="Target course URL to inspect")
    parser.add_argument("--headed", action="store_true", help="Launch browser visibly (not headless)")
    parser.add_argument("--fast", action="store_true", help="Use lightweight HTTP requests instead of Playwright")
    parser.add_argument("--force-login", action="store_true", help="Ignore saved session and re-authenticate")
    args = parser.parse_args()

    print("=" * 70)
    print(" BMSCE LMS RECONNAISSANCE & INSPECTION (PHASE 1)")
    print("=" * 70)
    print(f" Target URL : {args.url}")
    print(f" LMS Email  : {LMS_EMAIL if LMS_EMAIL else '<Not Set in .env>'}")
    print(f" Mode       : {'HTTP Requests' if args.fast else ('Headed Browser' if args.headed else 'Headless Browser')}")
    print("=" * 70)

    session_mgr = LMSSessionManager(email=LMS_EMAIL, password=LMS_PASSWORD)

    if args.fast:
        if args.force_login or not session_mgr.load_saved_cookies_to_http():
            logger.info("Authenticating via API...")
            if not session_mgr.login_via_api():
                logger.error("API login failed. Try running without --fast to use browser automation.")
                sys.exit(1)
        summary = run_http_recon(args.url, session_mgr)
    else:
        headless = not args.headed if args.headed else LMS_HEADLESS
        summary = run_playwright_recon(args.url, headless=headless)

    # Print summary findings to console
    print("\n" + "=" * 70)
    print(" RECONNAISSANCE REPORT SUMMARY")
    print("=" * 70)
    print(f" Authenticated       : {summary.get('authenticated')}")
    print(f" Page Title          : {summary.get('title')}")
    print(f" Final Landed URL    : {summary.get('final_url')}")
    print(f" Total Links Found   : {summary.get('course_links_count')}")
    print(f" Code Editor Hints   : {', '.join(summary.get('code_editor_hints', [])) or 'None detected'}")

    deadlines = summary.get("detected_deadlines", [])
    if deadlines:
        print(f"\n [Deadlines Detected ({len(deadlines)})]:")
        for d in deadlines[:5]:
            print(f"   * {d.get('prefix')}: {d.get('date_str')}")

    sections = summary.get("detected_sections_or_weeks", [])
    if sections:
        print(f"\n [Weekly Modules / Sections ({len(sections)})]:")
        for s in sections[:5]:
            print(f"   * {s.get('name')}: {s.get('preview')[:80]}...")

    sample_links = summary.get("sample_links", [])
    if sample_links:
        print(f"\n [Course / Problem Links Sample ({len(sample_links)})]:")
        for lnk in sample_links[:8]:
            print(f"   * [{lnk.get('text')[:30]}] -> {lnk.get('href')}")

    action_btns = summary.get("action_buttons", [])
    if action_btns:
        print(f"\n [Action Buttons (Submit/Run/Test) ({len(action_btns)})]:")
        for b in action_btns[:5]:
            print(f"   * <{b.get('tag')}> '{b.get('text')}'")

    print("\n" + "=" * 70)
    print(f" Artifacts Saved:")
    print(f"   * DOM HTML      : {RECON_HTML_PATH}")
    print(f"   * Screenshot    : {RECON_SCREENSHOT_PATH}")
    print(f"   * Recon Summary : {RECON_SUMMARY_PATH}")
    print(f"   * Network Log   : {RECON_NETWORK_LOG_PATH}")
    print("=" * 70)


if __name__ == "__main__":
    main()
