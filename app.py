import sqlite3
import os
import hmac
import secrets
from pathlib import Path
from flask import Flask, request, render_template, redirect, url_for, g, session
if os.environ.get('RENDER'):
    raise RuntimeError('This academic security lab is local-only.')
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=bool(os.environ.get('RENDER')))

@app.before_request
def restrict_lab():
    if request.endpoint in ('login', 'static'):
        return None
    if not session.get('lab_authenticated'):
        return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    cloud = bool(os.environ.get('RENDER'))
    password = os.environ.get('LAB_PASSWORD', '') if cloud else os.environ.get('LAB_PASSWORD', 'local-demo')
    configured = not cloud or len(password) >= 20
    error = ''
    if request.method == 'POST':
        if configured and hmac.compare_digest(request.form.get('username','').encode(), b'lab') and hmac.compare_digest(request.form.get('password','').encode(), password.encode()):
            session.clear()
            session['lab_authenticated'] = True
            return redirect(url_for('home'))
        error = 'Invalid credentials.' if configured else 'Administrator setup required.'
    return render_template('login.html', error=error, configured=configured)

@app.post('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

DB = Path(__file__).with_name("hostel.db")
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def close(error):
    if "db" in g: g.db.close()
def init():
    db().executescript("""
    CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, name TEXT, room TEXT, fee INTEGER);
    CREATE TABLE IF NOT EXISTS complaints(id INTEGER PRIMARY KEY, message TEXT);
    CREATE TABLE IF NOT EXISTS rooms(id TEXT PRIMARY KEY, capacity INTEGER);
    INSERT OR IGNORE INTO rooms VALUES ('A101',2),('A102',3),('B201',2);
    INSERT OR IGNORE INTO students VALUES (1,'Demo Student A','A101',1200),(2,'Demo Student B','A102',0),(3,'Demo Student C','B201',500);
    """)
    db().commit()
with app.app_context(): init()
@app.route("/")
def home():
    q = request.args.get("q","")
    # Deliberately unsafe SQL for isolated educational testing only.
    try:
        students = db().execute("SELECT * FROM students WHERE name LIKE '%" + q + "%'").fetchall()
        error = ""
    except sqlite3.Error as exc:
        students, error = [], str(exc)
    return render_template("index.html", students=students, q=q, error=error, rooms=db().execute("SELECT * FROM rooms").fetchall(), complaints=db().execute("SELECT * FROM complaints").fetchall())
@app.post("/students")
def add():
    db().execute("INSERT INTO students(name,room,fee) VALUES (?,?,?)",(request.form["name"],request.form["room"],int(request.form["fee"])))
    db().commit()
    return redirect(url_for("home"))
@app.post("/complaints")
def complaint():
    db().execute("INSERT INTO complaints(message) VALUES (?)",(request.form["message"],))
    db().commit()
    return redirect(url_for("home"))
if __name__ == "__main__":
    app.run(host="127.0.0.1",port=5000)
