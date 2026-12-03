# BMSCE LMS Competitive Coding Automation

A modular Python automation workflow for [lms.bmsce.in](https://lms.bmsce.in/courses/competitive-coding/competitive).

## Architecture & Modules

```
focused-maxwell/
├── .env.example            # Template for LMS credentials & settings
├── .gitignore              # Protects .env, session cookies, dumps, and solutions
├── requirements.txt        # Playwright, BeautifulSoup4, requests, etc.
├── recon.py                # Phase 1: Reconnaissance & structure discovery CLI
├── run.py                  # End-to-end workflow runner (with --dry-run by default)
├── src/
│   ├── config.py           # Paths, URLs, and environment variables
│   ├── session_manager.py  # Dual-mode Auth (Auth.js API + Playwright browser)
│   ├── course_parser.py    # Week modules, assignments, and test cases
│   ├── solver.py           # Local runner & test case evaluator
│   └── submission.py       # Safe submission manager with dry-run protection
└── data/                   # (Ignored in git)
    ├── sessions/           # storage_state.json & cookies.json
    ├── recon/              # HTML dumps, full screenshots, network logs
    ├── problems/           # Parsed problem prompts (.md)
    └── solutions/          # Generated solutions (.py) & test results (.json)
```

## Quick Start (Phase 1 Testing)

### 1. Configure Credentials
Copy `.env.example` to `.env` and fill in your LMS credentials:
```bash
cp .env.example .env
```
Edit `.env`:
```env
LMS_EMAIL=your_email@bmsce.ac.in
LMS_PASSWORD=your_password
LMS_HEADLESS=true
```

### 2. Run Phase 1 Inspection
Execute `recon.py`:

```bash
# Standard headless browser recon
python recon.py

# Headed browser recon (visible window, useful if 2FA/Google OAuth is used)
python recon.py --headed

# Fast HTTP mode (uses saved session tokens or direct Auth.js API)
python recon.py --fast
```

### 3. Inspection Artifacts
All inspection results will be saved under `data/recon/`:
- `data/recon/course_page.html` — Full hydrated DOM of the competitive coding course page.
- `data/recon/course_page.png` — Full-page screenshot showing current weeks, cards, and UI layout.
- `data/recon/recon_summary.json` — Structured JSON with detected sections, deadlines, and problem links.
- `data/recon/network_traffic.json` — Background API calls and backend routes detected.
