"""Inspect an actual LMS problem workspace.

Navigates to a problem URL using saved session, captures:
- Rendered problem DOM and layout
- Full problem screenshot
- Problem description, constraints, and sample test cases
- Code editor type (Monaco, CodeMirror, Textarea)
- Language selector options (e.g., Python, C++, Java)
- Action buttons ('Run', 'Submit', 'Reset')
- Network endpoints invoked during page load and code execution
"""

import json
import logging
import time
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from src.config import (
    RECON_DIR,
    STORAGE_STATE_PATH,
    USER_AGENT,
    LMS_BROWSER_TIMEOUT_MS,
)

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("lms.inspect_problem")

TARGET_PROBLEM_URL = (
    "https://lms.bmsce.in/problems/p26-i13-watchtower-placement"
    "?courseId=cmukqulxo07b92iuftcmscwzy&returnTo=%2Fcourses%2Fcompetitive-coding%2Fcompetitive"
)


def inspect_problem(url: str = TARGET_PROBLEM_URL, headless: bool = True):
    logger.info("Inspecting problem workspace: %s", url)
    network_calls = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )

        context = browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1600, "height": 1000},
            storage_state=str(STORAGE_STATE_PATH),
        )
        page = context.new_page()

        def handle_request(req):
            if any(ext in req.url for ext in [".woff", ".png", ".jpg", ".svg", ".ico"]):
                return
            network_calls.append({
                "method": req.method,
                "url": req.url,
                "resource_type": req.resource_type,
                "post_data": req.post_data[:300] if req.post_data else None,
            })

        def handle_response(res):
            if "/api/" in res.url or "piston" in res.url or "emkc" in res.url or "execute" in res.url:
                logger.info("API Response: %s -> status %d", res.url, res.status)

        page.on("request", handle_request)
        page.on("response", handle_response)

        logger.info("Navigating to problem page...")
        page.goto(url, wait_until="networkidle", timeout=LMS_BROWSER_TIMEOUT_MS)
        time.sleep(3)

        # 1. Capture screenshot
        screenshot_path = RECON_DIR / "problem_workspace.png"
        page.screenshot(path=str(screenshot_path), full_page=True)
        logger.info("Saved problem workspace screenshot to %s", screenshot_path)

        # 2. Dump HTML
        html_path = RECON_DIR / "problem_workspace.html"
        html = page.content()
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        logger.info("Saved problem workspace HTML to %s (%d bytes)", html_path, len(html))

        # 3. Analyze DOM components
        soup = BeautifulSoup(html, "html.parser")

        # Detect editor
        has_monaco = bool(page.locator(".monaco-editor").count())
        has_codemirror = bool(page.locator(".cm-editor, .CodeMirror").count())
        has_textarea = bool(page.locator("textarea").count())

        editor_type = "Unknown"
        if has_monaco:
            editor_type = "Monaco Editor"
        elif has_codemirror:
            editor_type = "CodeMirror"
        elif has_textarea:
            editor_type = "Textarea"

        logger.info("Detected Editor: %s", editor_type)

        # Detect buttons
        buttons = []
        for btn in page.locator("button").all():
            try:
                txt = btn.inner_text().strip()
                if txt:
                    buttons.append(txt)
            except Exception:
                pass

        logger.info("Detected Buttons: %s", buttons)

        # Detect language dropdown or text
        languages = []
        try:
            # Check for select or combobox
            comboboxes = page.locator('[role="combobox"]').all()
            for cb in comboboxes:
                languages.append(cb.inner_text().strip())
        except Exception:
            pass

        # Save network traffic
        net_path = RECON_DIR / "problem_network.json"
        with open(net_path, "w", encoding="utf-8") as f:
            json.dump(network_calls, f, indent=2)

        summary = {
            "url": page.url,
            "title": page.title(),
            "editor_type": editor_type,
            "has_monaco": has_monaco,
            "has_codemirror": has_codemirror,
            "has_textarea": has_textarea,
            "buttons": buttons,
            "comboboxes": languages,
            "network_calls_count": len(network_calls),
            "api_endpoints_called": [c["url"] for c in network_calls if "/api/" in c["url"]],
        }

        summary_path = RECON_DIR / "problem_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        logger.info("Problem inspection complete! Summary saved to %s", summary_path)
        browser.close()
        return summary


if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else TARGET_PROBLEM_URL
    inspect_problem(url)
