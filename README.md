# DollarShortner starter application

## Included
- English responsive website
- User registration and login
- Short URL creation and redirects
- Per-link click totals
- Admin dashboard
- Country CPM rate configuration
- Withdrawal requests with $5 minimum and admin approve/reject
- SQLite database

## Run locally
1. Install Python 3.10+
2. In this folder run: `python -m venv .venv`
3. Activate the environment, then run: `pip install -r requirements.txt`
4. Set secure environment variables before running:
   - `SECRET_KEY` (long random secret)
   - `ADMIN_USERNAME`
   - `ADMIN_PASSWORD` (strong unique password)
5. Run: `python app.py`
6. Open `http://127.0.0.1:5000`

Default local admin if environment variables are not set:
- username: `admin`
- password: `ChangeMe123!`
Change these immediately. Do not deploy with defaults or Flask debug mode.

## Important production work still required
This is a starter MVP, not a production-ready ad-earning network. Earnings are intentionally not credited automatically. Before real launch, add:
- HTTPS, production WSGI server, secure secret management, CSRF protection, rate limiting, email verification, password reset, audit logs and backups
- Trusted ad-network integration and its policy-compliant impression/click callbacks
- Reliable country detection (trusted proxy/IP geolocation), bot/fraud filtering and deduplication
- Payment provider integration and payout verification
- Privacy policy, terms, abuse reporting, URL malware/phishing screening and legal review

Never pay users based on self-reported clicks or encourage ad clicks. CPM examples are editable placeholders, not guaranteed rates.
