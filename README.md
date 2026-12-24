# LeadPipeline

LeadPipeline is an open-source Python toolset that automates local B2B lead generation from start to finish. It handles scraping Google Maps, storing leads in Google Sheets, sending personalized cold emails, hosting a demo landing page, and tracking replies via IMAP.

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

## Overview

Most outreach tools only cover one step of the sales process, requiring separate subscriptions for scraping, CRM storage, and email sequencing. LeadPipeline connects these steps into a single self-hosted workflow using Python and free service tiers:

```text
Google Maps Scraper -> Google Sheets CRM -> Personalized Emails -> Demo Page -> Reply Tracking
```

By running this locally with free tiers (Apify, Google Sheets, and your own SMTP provider), you can avoid paying $32 to $49 per month for commercial alternatives like Lemlist or Apollo.io.

## Prerequisites

Before you begin, make sure you have the following:

- Python 3.10 or higher
- Git
- A free [Apify](https://apify.com) account ($5/month in free credits)
- A Google Cloud account with Google Sheets API enabled
- An email account with SMTP and IMAP access (such as Gmail or Hostinger)
- Docker (optional, for hosting the demo landing page locally or on a VPS)

## Quick Start

1. Clone the repository:
   ```bash
   git clone [https://github.com/AI-Invention/lead-pipeline.git](https://github.com/AI-Invention/lead-pipeline.git)
   cd lead-pipeline
   ```

2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows, use: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Copy the example configuration files:
   ```bash
   cp scraper/config.py.example scraper/config.py
   cp outreach/config.py.example outreach/config.py
   ```

4. Add your API keys, Google Sheet ID, and SMTP credentials to the copied config files.

5. Run the pipeline scripts:
   ```bash
   python scraper/apify_scraper.py     # Scrape Google Maps leads
   python outreach/pitch_sender.py     # Send personalized emails
   python outreach/reply_checker.py    # Check inbox for replies and bounces
   bash demo/deploy_landing.sh         # Deploy the demo page
   ```

## Architecture

```text
+-----------------+     +------------------+     +------------------+
|  Google Maps    | --> |  Google Sheets   | --> |  SMTP Email      |
|  Scraper        |     |  CRM Database    |     |  Outreach        |
|  (Apify Free)   |     |  (Free Tier)     |     |  (Gmail/Hostinger|
+-----------------+     +------------------+     +------------------+
                                                          |
                                                          v
+-----------------+     +------------------+     +------------------+
|  Reply Tracker  | <-- |  Demo Showcase   | <-- |  Prospect Views  |
|  (IMAP Scanner) |     |  (Static HTML)   |     |  Demo Page       |
+-----------------+     +------------------+     +------------------+
```

## Project Structure

```text
lead-pipeline/
├── scraper/
│   ├── apify_scraper.py        # Scrapes Google Maps business listings
│   └── config.py.example       # Template for Apify API key and search queries
├── sheets/
│   ├── google_sheets.py        # Reads and writes lead records to Google Sheets
│   └── credentials.json        # Google Service Account key (not tracked in Git)
├── outreach/
│   ├── pitch_sender.py         # Sends personalized cold emails via SMTP with BCC
│   ├── reply_checker.py        # Scans IMAP inbox for bounces and prospect replies
│   └── config.py.example       # Template for SMTP/IMAP credentials and email copy
├── demo/
│   ├── landing.html            # Static dark-theme HTML page for client demos
│   ├── Dockerfile              # Container setup for static hosting
│   ├── deploy_landing.sh       # Deployment helper script
│   └── preview.png             # Screenshot of the demo page
├── requirements.txt            # Python package dependencies
└── README.md
```

## Configuration

### `scraper/config.py`
Store your Apify token, target search terms, and location filters here:

```python
APIFY_API_TOKEN = "your_apify_api_token"
SEARCH_QUERY = "dental clinics in Austin, TX"
MAX_RESULTS = 50
GOOGLE_SHEET_ID = "your_google_sheet_id"
```

### `outreach/config.py`
Store your SMTP and IMAP settings, sender details, and demo URL here:

```python
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
IMAP_HOST = "imap.gmail.com"
EMAIL_ADDRESS = "you@yourdomain.com"
EMAIL_PASSWORD = "your_app_password"
BCC_ADDRESS = "tracking@yourdomain.com"
DEMO_URL = "[https://demo.yourdomain.com/](https://demo.yourdomain.com/)"
```

Keep both `config.py` files and `sheets/credentials.json` out of version control. They are listed in `.gitignore` by default.

## Setup Guide

### 1. Apify API Key
1. Create a free account at [apify.com](https://apify.com).
2. Go to **Settings > Integrations** and copy your API token.
3. Paste the token into `scraper/config.py`.

### 2. Google Sheets API
1. Open the [Google Cloud Console](https://console.cloud.google.com) and create a new project.
2. Enable the **Google Sheets API** under **APIs & Services > Library**.
3. Create a Service Account under **IAM & Admin > Service Accounts**.
4. Generate a JSON key for that service account, download it, and save it as `sheets/credentials.json`.
5. Create a new Google Sheet and share it with the service account email address (granting **Editor** permissions).
6. Copy the Sheet ID from the URL and add it to `scraper/config.py`.

### 3. SMTP and IMAP Credentials
- **Gmail:** Enable 2-Factor Authentication on your Google account, then generate an App Password under **Settings > Security > 2FA > App Passwords**. Use this 16-character password in `outreach/config.py`.
- **Hostinger (or custom domain):** Use your standard business email address, password, and your host's SMTP/IMAP server addresses.

### 4. Hosting the Demo Page
To run the demo page in Docker:

```bash
cd demo
docker build -t demo-landing .
docker run -d -p 80:80 --name demo-landing demo-landing
```

If you prefer managed static hosting, deploy the `demo/` directory directly to Netlify, Vercel, or GitHub Pages.

## Usage

Run the scripts in order for a full campaign cycle:

1. **Collect leads:**
   ```bash
   python scraper/apify_scraper.py
   ```
   Pulls business names, phone numbers, websites, and addresses from Google Maps and appends them to your Google Sheet.

2. **Send outreach emails:**
   ```bash
   python outreach/pitch_sender.py
   ```
   Reads uncontacted rows from your Google Sheet, sends a personalized email linking to your demo page, and marks the row as contacted.

3. **Track replies and bounces:**
   ```bash
   python outreach/reply_checker.py
   ```
   Connects to your inbox via IMAP, flags bounced addresses, and updates your Google Sheet when a prospect replies.

## Demo Showcase

Every outgoing email can include a link to your self-hosted demo page (for example, `https://demo.yourdomain.com/`). The included `demo/landing.html` template uses a dark theme with card layouts so you can display multiple client demos on a single page.


## Common Use Cases

- **Agencies:** Run separate lead lists for multiple clients without paying per-seat software fees.
- **Freelancers:** Automate daily prospecting and outreach to local businesses.
- **Early-Stage Startups:** Build an initial outbound sales list while keeping overhead low.
- **Developers and AI Workflows:** Connect the scripts to existing automation agents to handle prospecting end to end.

## Feature and Cost Comparison

| Feature | Apollo.io | Lemlist | LeadPipeline |
| :--- | :---: | :---: | :---: |
| **Monthly Cost** | $49 | $32 | $0 (uses free tiers) |
| **Annual Cost** | $588 | $384 | $0 |
| **Google Maps Scraping** | Basic | No | Yes |
| **Email Outreach** | Yes | Yes | Yes (subject to SMTP limits) |
| **Reply Tracking** | Yes | Yes | Yes |
| **Demo Landing Page** | No | No | Yes |
| **Open Source & Self-Hosted** | No | No | Yes |
| **Credit Card Required** | Yes | Yes | No |

## Troubleshooting and Limits

- **Email sending limits:** Free Gmail accounts are generally limited to 500 emails per day (and lower for new accounts). Keep daily volume modest and add delays between emails to protect deliverability.
- **Apify free credits:** The free tier includes $5/month in platform usage. If a scrape stops early, check your remaining credit balance in the Apify dashboard.
- **Google Sheets permission errors:** If `google_sheets.py` returns a `403 Forbidden` error, confirm that you shared the target spreadsheet with the exact `client_email` listed inside `sheets/credentials.json`.

## 2026 Roadmap

Completed:
- [x] Google Maps scraping via Apify
- [x] Google Sheets CRM integration
- [x] SMTP email outreach
- [x] Static demo landing page
- [x] IMAP reply and bounce tracking

Planned for Q3 2026:
- [ ] Web UI dashboard
- [ ] LinkedIn lead finder
- [ ] AI-assisted email personalization
- [ ] Multi-channel outreach (WhatsApp and SMS)

A hosted version is also planned for users who prefer not to self-host. Watch this repository for updates.

## Contributing

Contributions are welcome. If you find a bug, have a feature request, or want to improve the documentation:

1. Fork the repository.
2. Create a feature branch (`git checkout -b feature/your-feature`).
3. Commit your changes (`git commit -m "Add your feature"`).
4. Push to your branch (`git push origin feature/your-feature`).
5. Open a pull request.
