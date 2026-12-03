"""Configuration and environment management for LMS automation."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base paths
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
SESSIONS_DIR = DATA_DIR / "sessions"
RECON_DIR = DATA_DIR / "recon"
PROBLEMS_DIR = DATA_DIR / "problems"
SOLUTIONS_DIR = DATA_DIR / "solutions"

# Ensure runtime directories exist
for directory in [DATA_DIR, SESSIONS_DIR, RECON_DIR, PROBLEMS_DIR, SOLUTIONS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# Load .env file
ENV_PATH = ROOT_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# LMS Settings
LMS_BASE_URL = os.getenv("LMS_BASE_URL", "https://lms.bmsce.in").rstrip("/")
LMS_COURSE_URL = os.getenv(
    "LMS_COURSE_URL",
    f"{LMS_BASE_URL}/courses/competitive-coding/competitive",
)
LMS_LOGIN_URL = f"{LMS_BASE_URL}/login"
LMS_AUTH_CSRF_URL = f"{LMS_BASE_URL}/api/auth/csrf"
LMS_AUTH_CALLBACK_URL = f"{LMS_BASE_URL}/api/auth/callback/credentials"
LMS_AUTH_SESSION_URL = f"{LMS_BASE_URL}/api/auth/session"

# Credentials
LMS_EMAIL = os.getenv("LMS_EMAIL", "").strip()
LMS_PASSWORD = os.getenv("LMS_PASSWORD", "").strip()

# Browser & Recon options
LMS_HEADLESS = os.getenv("LMS_HEADLESS", "true").lower() in ("true", "1", "yes")
LMS_BROWSER_TIMEOUT_MS = int(os.getenv("LMS_BROWSER_TIMEOUT_MS", "30000"))

# Dry-run flag
DRY_RUN = os.getenv("DRY_RUN", "true").lower() in ("true", "1", "yes")

# Storage filepaths
STORAGE_STATE_PATH = SESSIONS_DIR / "storage_state.json"
COOKIES_JSON_PATH = SESSIONS_DIR / "cookies.json"
RECON_HTML_PATH = RECON_DIR / "course_page.html"
RECON_SCREENSHOT_PATH = RECON_DIR / "course_page.png"
RECON_SUMMARY_PATH = RECON_DIR / "recon_summary.json"
RECON_NETWORK_LOG_PATH = RECON_DIR / "network_traffic.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)
