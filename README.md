# Hostel Hub — security lab

Intentionally vulnerable educational prototype. Synthetic data only. Do not deploy publicly.

## Run locally

```sh
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. SQLite initializes automatically. Use OWASP ZAP against this local instance only. The resident search intentionally constructs SQL unsafely; missing security headers and CSRF protection are additional assessment targets. Actual ZAP findings have not been verified. Delete hostel.db to reset the demo.

Current scope: resident listing/search/addition, room listing, complaint submission. Authentication, fee workflows, editing and deletion are not yet implemented.
