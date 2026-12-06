import os, sqlite3, secrets
from pathlib import Path
from flask import Flask, g, session, request, redirect, render_template, abort
from werkzeug.security import generate_password_hash, check_password_hash
if os.environ.get("RENDER"):
    raise RuntimeError("Local academic lab only")
app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config.update(MAX_CONTENT_LENGTH=64 * 1024, MAX_FORM_MEMORY_SIZE=64 * 1024)

@app.context_processor
def csrf_context():
    def csrf_token():
        if not session.get('csrf_token'):
            session['csrf_token'] = secrets.token_hex(32)
        return session['csrf_token']
    return dict(csrf_token=csrf_token)

@app.after_request
def security_headers(response):
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    response.headers['X-Frame-Options'] = 'DENY'
    return response

def bounded_int(value, minimum=0, maximum=2147483647):
    if not isinstance(value, str) or not 1 <= len(value) <= 10 or not value.isascii() or not value.isdecimal():
        abort(400, description='Invalid numeric input')
    number = int(value)
    if not minimum <= number <= maximum:
        abort(400, description='Numeric input out of range')
    return number

DB = Path(__file__).with_name("hostel_portal.db")
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def close(e):
    if "db" in g: g.db.close()
def query(sql, args=()):
    return db().execute(sql,args).fetchall()
def write(sql,args=()):
    db().execute(sql,args)
    db().commit()
with app.app_context():
    db().executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT, name TEXT, room TEXT, fee INTEGER, email TEXT);
    CREATE TABLE IF NOT EXISTS rooms(id TEXT PRIMARY KEY, capacity INTEGER);
    CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, student INTEGER, kind TEXT, message TEXT, status TEXT DEFAULT 'Pending');
    CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY, message TEXT);
    CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY, student INTEGER, amount INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP);
    INSERT OR IGNORE INTO rooms VALUES ('A101',2),('A102',3),('B201',2);
    """)
    for i,u,role,n,room,fee in [(1,'admin','admin','Residence Administrator','',0),(2,'student1','student','Arun Kumar','A101',1200),(3,'student2','student','Meera Nair','A102',500),(4,'student3','student','Dev Thomas','B201',0)]:
        db().execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?,?,?,?)",(i,u,generate_password_hash('demo1234'),role,n,room,fee,u+'@example.test'))
    if not query("SELECT id FROM notices"):
        db().execute("INSERT INTO notices(message) VALUES (?)",("Welcome to Hostel Hub. Quiet hours begin at 10 PM.",))
    db().commit()
@app.before_request
def guard():
    if request.remote_addr not in ('127.0.0.1','::1'):
        abort(403)
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        expected = session.get('csrf_token', '')
        supplied = request.form.get('csrf_token', '')
        if not expected or not supplied.isascii() or not secrets.compare_digest(expected, supplied):
            abort(403, description='Invalid or missing CSRF token')
    if request.endpoint in ('login','static','lab_login'): return
    if not session.get('uid'): return redirect('/login')
    rows=query("SELECT * FROM users WHERE id=?",(session['uid'],))
    if not rows:
        session.clear()
        return redirect('/login')
    g.user=rows[0]
def admin():
    if g.user['role']!='admin': abort(403)
@app.route('/login',methods=['GET','POST'])
def login():
    if os.environ.get('HOSTEL_LOGIN_LAB') == '1':
        return lab_login()
    error=''
    if request.method=='POST':
        rows=query("SELECT * FROM users WHERE username=?",(request.form.get('username',''),))
        if rows and check_password_hash(rows[0]['password'],request.form.get('password','')):
            session.clear()
            session['uid']=rows[0]['id']
            return redirect('/')
        error='Invalid credentials'
    return render_template('login.html',configured=True,error=error)
@app.post('/logout')
def logout():
    session.clear()
    return redirect('/login')
@app.get('/')
def home():
    is_admin=g.user['role']=='admin'
    q=request.args.get('q','')
    error=''
    students=[]
    if is_admin:
        try:
            # Existing intentional SQL injection exercise, local lab only.
            students=query("SELECT id,name,room,fee,email FROM users WHERE role='student' AND name LIKE '%"+q+"%'")
        except sqlite3.Error as e: error=str(e)
    args=() if is_admin else (g.user['id'],)
    where='' if is_admin else ' WHERE student=?'
    return render_template('portal.html',user=g.user,students=students,q=q,error=error,rooms=query("SELECT rooms.*, (SELECT count(*) FROM users WHERE users.room=rooms.id) AS occupied FROM rooms"),requests=query("SELECT requests.*, users.name FROM requests JOIN users ON users.id=requests.student"+where+" ORDER BY requests.id DESC",args),payments=query("SELECT payments.*,users.name FROM payments JOIN users ON users.id=payments.student"+where+" ORDER BY payments.id DESC",args),notices=query("SELECT * FROM notices ORDER BY id DESC"))
@app.post('/students')
def add():
    admin()
    f=request.form
    write("INSERT INTO users(username,password,role,name,room,fee,email) VALUES (?,?,'student',?,?,?,?)",(f['username'],generate_password_hash(f['password']),f['name'],f['room'],bounded_int(f.get('fee')),f['email']))
    return redirect('/#students')
@app.post('/students/<int:i>/edit')
def edit(i):
    admin()
    f=request.form
    write("UPDATE users SET name=?,room=?,fee=? WHERE id=? AND role='student'",(f['name'],f['room'],bounded_int(f.get('fee')),i))
    return redirect('/#students')
@app.post('/profile')
def profile():
    write("UPDATE users SET email=? WHERE id=?",(request.form['email'],g.user['id']))
    return redirect('/#profile')
@app.post('/requests')
def submit():
    kind=request.form['kind']
    if kind not in ('Complaint','Leave'): abort(400)
    write("INSERT INTO requests(student,kind,message) VALUES (?,?,?)",(g.user['id'],kind,request.form['message']))
    return redirect('/#requests')
@app.post('/requests/<int:i>/status')
def status(i):
    admin()
    value=request.form['status']
    if value not in ('Approved','Rejected','Resolved','Pending'): abort(400)
    write("UPDATE requests SET status=? WHERE id=?",(value,i))
    return redirect('/#requests')
@app.post('/payments')
def payment():
    admin()
    i=bounded_int(request.form.get('student'), minimum=1)
    amount=bounded_int(request.form.get('amount'), minimum=1)
    if amount<=0: abort(400)
    row=query("SELECT fee FROM users WHERE id=? AND role='student'",(i,))
    if not row or amount>row[0]['fee']: abort(400)
    db().execute("INSERT INTO payments(student,amount) VALUES (?,?)",(i,amount))
    db().execute("UPDATE users SET fee=fee-? WHERE id=?",(amount,i))
    db().commit()
    return redirect('/#fees')
@app.post('/notices')
def notice():
    admin()
    write("INSERT INTO notices(message) VALUES (?)",(request.form['message'],))
    return redirect('/#notices')

@app.route('/lab/login', methods=['GET','POST'])
def lab_login():
    result = ''
    if request.method == 'POST':
        # Independent in-memory fixture; no application credentials or sessions.
        with sqlite3.connect(':memory:') as fixture:
            fixture.execute('CREATE TABLE demo_accounts(username TEXT, password TEXT)')
            fixture.execute('INSERT INTO demo_accounts VALUES (?,?)', ('demo', 'fictional-password'))
            username = request.form.get('username','')
            password = request.form.get('password','')
            try:
                rows = fixture.execute("SELECT username FROM demo_accounts WHERE username = '" + username + "' AND password = '" + password + "'").fetchall()
                result = 'Mock authentication accepted' if rows else 'Mock authentication rejected'
            except sqlite3.Error:
                result = 'Mock query rejected by database'
    return render_template('lab_login.html', result=result)

if __name__=='__main__':
    app.run(host='127.0.0.1',port=5000)
