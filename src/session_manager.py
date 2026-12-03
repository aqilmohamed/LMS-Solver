"""Session management and authentication for BMSCE LMS (Auth.js / Next.js).

Supports dual-mode auth:
1. Fast HTTP API auth via Auth.js endpoints (requests).
2. Full browser automation via Playwright (headed/headless) with state persistence.
"""

import json
import logging
import time
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

import requests

from src.config import (
    LMS_BASE_URL,
    LMS_LOGIN_URL,
    LMS_AUTH_CSRF_URL,
    LMS_AUTH_CALLBACK_URL,
    LMS_AUTH_SESSION_URL,
    LMS_COURSE_URL,
    STORAGE_STATE_PATH,
    COOKIES_JSON_PATH,
    USER_AGENT,
    LMS_BROWSER_TIMEOUT_MS,
)

logger = logging.getLogger("lms.session")


class LMSSessionManager:
    """Handles authentication, session persistence, and cookie synchronization."""

    def __init__(self, email: str = "", password: str = ""):
        self.email = email
        self.password = password
        self.http_session = requests.Session()
        self.http_session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            }
        )

    def load_saved_cookies_to_http(self) -> bool:
        """Loads saved cookies from cookies.json or storage_state.json into http_session."""
        # Check storage_state.json first (Playwright format)
        if STORAGE_STATE_PATH.exists():
            try:
                with open(STORAGE_STATE_PATH, "r", encoding="utf-8") as f:
                    state = json.load(f)
                cookies = state.get("cookies", [])
                for c in cookies:
                    self.http_session.cookies.set(
                        name=c["name"],
                        value=c["value"],
                        domain=c.get("domain", "lms.bmsce.in").lstrip("."),
                        path=c.get("path", "/"),
                        secure=c.get("secure", True),
                    )
                logger.info("Loaded %d cookies from storage_state.json", len(cookies))
                return True
            except Exception as e:
                logger.warning("Failed to load storage_state.json: %s", e)

        # Fallback to cookies.json
        if COOKIES_JSON_PATH.exists():
            try:
                with open(COOKIES_JSON_PATH, "r", encoding="utf-8") as f:
                    cookies = json.load(f)
                for name, val in cookies.items():
                    self.http_session.cookies.set(name, val, domain="lms.bmsce.in")
                logger.info("Loaded cookies from cookies.json")
                return True
            except Exception as e:
                logger.warning("Failed to load cookies.json: %s", e)

        return False

    def save_http_cookies(self):
        """Saves current requests.Session cookies to cookies.json."""
        cookies_dict = self.http_session.cookies.get_dict()
        with open(COOKIES_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(cookies_dict, f, indent=2)
        logger.info("Saved %d cookies to %s", len(cookies_dict), COOKIES_JSON_PATH)

    def check_auth_status(self) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """Checks if current session is authenticated against Auth.js session endpoint.

        Returns:
            Tuple[bool, Optional[dict]]: (is_authenticated, session_data)
        """
        try:
            resp = self.http_session.get(LMS_AUTH_SESSION_URL, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                # Auth.js returns non-empty user object if authenticated
                if data and isinstance(data, dict) and data.get("user"):
                    return True, data
                # NextAuth can return {} if unauthenticated
                return False, data
            return False, None
        except Exception as e:
            logger.debug("Error checking auth status via API: %s", e)
            return False, None

    def login_via_api(self, email: Optional[str] = None, password: Optional[str] = None) -> bool:
        """Attempts direct API authentication with Auth.js credentials provider.

        Returns True if successful, False if credentials invalid or CSRF fails.
        """
        email = email or self.email
        password = password or self.password

        if not email or not password:
            logger.error("Email and password required for API login")
            return False

        logger.info("Attempting direct Auth.js API login for: %s", email)

        # Step 1: Fetch CSRF Token
        try:
            csrf_resp = self.http_session.get(LMS_AUTH_CSRF_URL, timeout=10)
            if csrf_resp.status_code != 200:
                logger.error("Failed to fetch CSRF token: status %d", csrf_resp.status_code)
                return False

            csrf_token = csrf_resp.json().get("csrfToken")
            if not csrf_token:
                logger.error("CSRF token missing from response: %s", csrf_resp.text)
                return False

            logger.info("Retrieved CSRF token successfully")
        except Exception as e:
            logger.error("Exception fetching CSRF token: %s", e)
            return False

        # Step 2: POST credentials to Auth.js callback endpoint
        payload = {
            "email": email,
            "password": password,
            "csrfToken": csrf_token,
            "callbackUrl": LMS_COURSE_URL,
            "redirect": "false",
            "json": "true",
        }

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": LMS_BASE_URL,
            "Referer": f"{LMS_LOGIN_URL}?callbackUrl={requests.utils.quote(LMS_COURSE_URL)}",
        }

        try:
            post_resp = self.http_session.post(
                LMS_AUTH_CALLBACK_URL,
                data=payload,
                headers=headers,
                allow_redirects=False,
                timeout=15,
            )
            logger.info("Login POST response status: %d", post_resp.status_code)

            # Check cookies in response
            is_authed, user_info = self.check_auth_status()
            if is_authed:
                logger.info("API Login SUCCESS! Authenticated as: %s", user_info)
                self.save_http_cookies()
                return True

            # If status is 302/303 redirect or JSON error check
            logger.warning(
                "API login did not authenticate. Response: status=%d, body=%s",
                post_resp.status_code,
                post_resp.text[:300],
            )
            return False

        except Exception as e:
            logger.error("Exception during API login POST: %s", e)
            return False

    def login_via_playwright(
        self,
        email: Optional[str] = None,
        password: Optional[str] = None,
        headless: bool = True,
        manual_fallback: bool = True,
    ) -> bool:
        """Automates login via Playwright browser and persists storage_state.json.

        Supports automated form submission and manual fallback if MFA/OAuth is prompted.
        """
        from playwright.sync_api import sync_playwright

        email = email or self.email
        password = password or self.password

        logger.info(
            "Starting Playwright login (headless=%s, target=%s)...",
            headless,
            LMS_COURSE_URL,
        )

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=headless,
                args=["--disable-blink-features=AutomationControlled"],
            )

            # Use existing storage state if available
            context_kwargs = {
                "user_agent": USER_AGENT,
                "viewport": {"width": 1280, "height": 800},
            }
            if STORAGE_STATE_PATH.exists():
                context_kwargs["storage_state"] = str(STORAGE_STATE_PATH)

            context = browser.new_context(**context_kwargs)
            page = context.new_page()

            # Test if existing session takes us directly to the course page
            if STORAGE_STATE_PATH.exists():
                try:
                    logger.info("Navigating to course page to test existing session...")
                    page.goto(LMS_COURSE_URL, wait_until="domcontentloaded", timeout=LMS_BROWSER_TIMEOUT_MS)
                    time.sleep(2)

                    # Check if we landed on login page
                    if "/login" not in page.url and "signin" not in page.url:
                        logger.info("Already authenticated! Landed on: %s", page.url)
                        context.storage_state(path=str(STORAGE_STATE_PATH))
                        self._sync_playwright_cookies(context)
                        browser.close()
                        return True
                except Exception as e:
                    logger.debug("Initial course navigation error: %s", e)

            # Navigate to Login page
            logger.info("Navigating to login page: %s", LMS_LOGIN_URL)
            page.goto(f"{LMS_LOGIN_URL}?callbackUrl={requests.utils.quote(LMS_COURSE_URL)}", wait_until="domcontentloaded", timeout=45000)

            # Try automated filling
            if email and password:
                logger.info("Attempting automated form fill for %s...", email)
                try:
                    # Locate email input
                    email_input = page.locator('input[type="email"], input[name="email"], #email').first
                    email_input.wait_for(state="visible", timeout=20000)
                    email_input.fill(email)

                    # Locate password input
                    pass_input = page.locator('input[type="password"], input[name="password"], #password').first
                    pass_input.fill(password)

                    # Submit button
                    submit_btn = page.locator('button[type="submit"], button:has-text("Sign in")').first
                    submit_btn.click()

                    logger.info("Credentials submitted, waiting for navigation...")
                    # Wait for redirect away from /login
                    page.wait_for_url(lambda u: "/login" not in u and "signin" not in u, timeout=30000)
                    logger.info("Successfully navigated to: %s", page.url)

                except Exception as e:
                    logger.warning("Automated form fill/wait timed out: %s", e)
                    if not headless:
                        logger.info("Browser is headed. Waiting 45s for manual login completion...")
                        try:
                            page.wait_for_url(lambda u: "/login" not in u and "signin" not in u, timeout=45000)
                            logger.info("Manual login detected! URL: %s", page.url)
                        except Exception as manual_err:
                            logger.error("Manual login timeout: %s", manual_err)
                            browser.close()
                            return False
                    else:
                        browser.close()
                        return False

            # Verify successful login
            if "/login" not in page.url:
                logger.info("Login succeeded! Saving storage state to %s", STORAGE_STATE_PATH)
                context.storage_state(path=str(STORAGE_STATE_PATH))
                self._sync_playwright_cookies(context)
                browser.close()
                return True
            else:
                logger.error("Login failed; still on %s", page.url)
                browser.close()
                return False

    def _sync_playwright_cookies(self, context):
        """Extracts cookies from Playwright context into cookies.json and requests.Session."""
        cookies = context.cookies()
        cookies_dict = {}
        for c in cookies:
            cookies_dict[c["name"]] = c["value"]
            self.http_session.cookies.set(
                name=c["name"],
                value=c["value"],
                domain=c.get("domain", "lms.bmsce.in").lstrip("."),
                path=c.get("path", "/"),
            )
        with open(COOKIES_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(cookies_dict, f, indent=2)
        logger.info("Synchronized %d cookies with HTTP session and cookies.json", len(cookies))

    def get_authenticated_session(
        self,
        headless: bool = True,
        force_relogin: bool = False,
    ) -> requests.Session:
        """Ensures an authenticated session is ready and returns requests.Session.

        Tries:
        1. Existing saved cookies
        2. Fast API login if credentials available
        3. Playwright browser login as fallback
        """
        if not force_relogin and self.load_saved_cookies_to_http():
            is_authed, user_info = self.check_auth_status()
            if is_authed:
                logger.info("Reusing valid existing session for %s", user_info.get("user", {}).get("email"))
                return self.http_session
            logger.info("Saved session expired or invalid. Re-authenticating...")

        # Try API login first (fastest)
        if self.email and self.password:
            if self.login_via_api():
                return self.http_session

        # Fallback to Playwright
        logger.info("Trying Playwright browser login...")
        if self.login_via_playwright(headless=headless):
            self.load_saved_cookies_to_http()
            return self.http_session

        raise RuntimeError(
            "Authentication failed. Please verify LMS_EMAIL and LMS_PASSWORD in .env, "
            "or run with --headed to inspect/login manually."
        )
