# Hostel Hub — security lab

Intentionally vulnerable educational prototype. Synthetic data only. Do not deploy publicly.

## Run locally

```sh
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. SQLite initializes automatically. Use OWASP ZAP against this local instance only. The resident search intentionally constructs SQL unsafely; missing security headers and CSRF protection are additional assessment targets. Actual ZAP findings have not been verified. Delete hostel.db to reset the demo.

Current scope: resident listing/search/addition, room listing, complaint submission. Authentication, fee workflows, editing and deletion are not yet implemented.

## Restricted Render demonstration

Build: `pip install -r requirements.txt`

Start: `gunicorn --workers 1 --bind 0.0.0.0:$PORT app:app`

Set `LAB_PASSWORD` to a unique random password of at least 20 characters in Render environment settings. Browser HTTP Basic username: `lab`. Render requests fail closed if the password is missing. Use HTTPS only, synthetic data only, and do not share credentials. SQLite storage is ephemeral. Keep active vulnerability scans local. Remove the cloud service after the demonstration.
