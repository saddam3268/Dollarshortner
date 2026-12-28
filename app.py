import os, sqlite3, secrets, hashlib
from functools import wraps
from urllib.parse import urlparse
from flask import Flask, request, redirect, session, render_template_string, flash, url_for, abort

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploy")
DB = os.environ.get("DATABASE_PATH", "dollarshortner.db")
ADMIN_USER = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
          password_hash TEXT NOT NULL, is_admin INTEGER DEFAULT 0,
          balance REAL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS links(
          id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, code TEXT UNIQUE NOT NULL,
          target TEXT NOT NULL, clicks INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS rates(
          country TEXT PRIMARY KEY, cpm REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS withdrawals(
          id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, amount REAL NOT NULL,
          method TEXT NOT NULL, account TEXT NOT NULL, status TEXT DEFAULT 'Pending',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        if not c.execute("SELECT id FROM users WHERE username=?", (ADMIN_USER,)).fetchone():
            c.execute("INSERT INTO users(username,password_hash,is_admin) VALUES(?,?,1)",
                      (ADMIN_USER, hashlib.sha256(ADMIN_PASS.encode()).hexdigest()))
        if not c.execute("SELECT country FROM rates LIMIT 1").fetchone():
            c.executemany("INSERT INTO rates(country,cpm) VALUES(?,?)",
              [("US",5.0),("GB",4.0),("CA",3.5),("DE",3.0),("PK",0.5),("IN",0.4)])

init_db()
def current_user():
    if "uid" not in session: return None
    with db() as c: return c.execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not current_user(): return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        u=current_user()
        if not u or not u["is_admin"]: abort(403)
        return fn(*a, **kw)
    return wrapped

PAGE = """
<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DollarShortner</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f6fb;color:#172033;font:15px Arial,sans-serif}
header{background:#111c35;color:white;padding:18px 5%;display:flex;justify-content:space-between;align-items:center}
a{color:#2457d6;text-decoration:none}.brand{font-size:22px;font-weight:800;color:white}
nav a{color:white;margin-left:16px}.wrap{max-width:1050px;margin:30px auto;padding:0 18px}
.card{background:white;border-radius:14px;padding:22px;margin:14px 0;box-shadow:0 5px 22px #1720330d}
h1{font-size:28px;margin:0 0 12px}h2{font-size:19px;margin-top:0}
input,select{width:100%;padding:12px;border:1px solid #d8deea;border-radius:8px;margin:7px 0 14px}
button,.btn{border:0;background:#2457d6;color:white;padding:11px 16px;border-radius:8px;cursor:pointer;display:inline-block}
.muted{color:#667085}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
.stat{font-size:25px;font-weight:bold}.msg{background:#fff3cd;padding:10px;border-radius:8px;margin:10px 0}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px;border-bottom:1px solid #edf0f5}
small{color:#667085}@media(max-width:600px){header{display:block}nav{margin-top:12px}nav a{margin:0 12px 0 0}}
</style></head><body><header><a class="brand" href="/">DollarShortner</a><nav>
{% if user %}<a href="/dashboard">Dashboard</a>{% if user.is_admin %}<a href="/admin">Admin</a>{% endif %}<a href="/logout">Logout</a>{% else %}<a href="/login">Login</a><a href="/register">Sign up</a>{% endif %}
</nav></header><main class="wrap">
{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="msg">{{m}}</div>{% endfor %}{% endwith %}
{{body|safe}}</main></body></html>
"""

def page(body, **kwargs):
    return render_template_string(PAGE, body=body, user=current_user(), **kwargs)

@app.route("/")
def home():
    return page("""<section class="card"><h1>Short links. Track clicks. Grow your reach.</h1>
    <p class="muted">Create short URLs and monitor link performance from one simple dashboard.</p>
    <a class="btn" href="/register">Create a free account</a></section>
    <div class="grid"><section class="card"><h2>Link management</h2><p>Organize your short links and track visits.</p></section>
    <section class="card"><h2>Analytics</h2><p>See click totals and account activity.</p></section>
    <section class="card"><h2>Publisher rewards</h2><p>Country rates can be configured by the administrator. Earnings are disabled until valid ad tracking is integrated.</p></section></div>""")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form.get("username","").strip()
        pw=request.form.get("password","")
        if len(name)<3 or len(pw)<8:
            flash("Use a username with at least 3 characters and a password with at least 8 characters.")
        else:
            try:
                with db() as c:
                    c.execute("INSERT INTO users(username,password_hash) VALUES(?,?)",
                              (name,hashlib.sha256(pw.encode()).hexdigest()))
                flash("Account created. Please log in.")
                return redirect("/login")
            except sqlite3.IntegrityError: flash("That username is already taken.")
    return page("""<section class="card"><h1>Create account</h1><form method="post">
    <label>Username</label><input name="username" required minlength="3">
    <label>Password</label><input type="password" name="password" required minlength="8">
    <button>Create account</button></form></section>""")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        name=request.form.get("username","")
        pw=hashlib.sha256(request.form.get("password","").encode()).hexdigest()
        with db() as c: u=c.execute("SELECT * FROM users WHERE username=? AND password_hash=?",(name,pw)).fetchone()
        if u: session["uid"]=u["id"]; return redirect("/dashboard")
        flash("Invalid username or password.")
    return page("""<section class="card"><h1>Login</h1><form method="post">
    <label>Username</label><input name="username" required>
    <label>Password</label><input type="password" name="password" required>
    <button>Login</button></form></section>""")

@app.route("/logout")
def logout():
    session.clear(); return redirect("/")

@app.route("/dashboard", methods=["GET","POST"])
@login_required
def dashboard():
    u=current_user()
    if request.method=="POST":
        target=request.form.get("url","").strip()
        parsed=urlparse(target)
        if parsed.scheme not in ("http","https") or not parsed.netloc:
            flash("Enter a valid URL starting with http:// or https://.")
        else:
            code=secrets.token_urlsafe(5).replace("-","").replace("_","")[:7]
            with db() as c: c.execute("INSERT INTO links(user_id,code,target) VALUES(?,?,?)",(u["id"],code,target))
            flash("Short link created.")
    with db() as c:
        links=c.execute("SELECT * FROM links WHERE user_id=? ORDER BY id DESC",(u["id"],)).fetchall()
        total=sum(x["clicks"] for x in links)
        w=c.execute("SELECT * FROM withdrawals WHERE user_id=? ORDER BY id DESC",(u["id"],)).fetchall()
    body=f"""<section class="grid"><div class="card"><small>Available balance</small><div class="stat">${u['balance']:.2f}</div></div>
    <div class="card"><small>Total clicks</small><div class="stat">{total}</div></div><div class="card"><small>Your links</small><div class="stat">{len(links)}</div></div></section>
    <section class="card"><h2>Create a short link</h2><form method="post"><label>Destination URL</label><input name="url" type="url" placeholder="https://example.com/page" required><button>Shorten URL</button></form></section>
    <section class="card"><h2>Your links</h2><table><tr><th>Short link</th><th>Destination</th><th>Clicks</th></tr>"""
    for x in links:
        body+=f"<tr><td><a href='/{x['code']}' target='_blank'>/{x['code']}</a></td><td>{x['target'][:65]}</td><td>{x['clicks']}</td></tr>"
    body+="</table></section><section class='card'><h2>Request withdrawal</h2><p class='muted'>Minimum withdrawal: $5.00. Payout requests require admin review.</p><form method='post' action='/withdraw'><label>Amount (USD)</label><input type='number' name='amount' min='5' step='.01' required><label>Payment method</label><select name='method'><option>JazzCash</option><option>Easypaisa</option><option>Bank Transfer</option></select><label>Account / IBAN details</label><input name='account' required><button>Submit request</button></form></section>"
    return page(body)

@app.route("/withdraw",methods=["POST"])
@login_required
def withdraw():
    u=current_user()
    try: amount=float(request.form.get("amount","0"))
    except: amount=0
    if amount<5 or amount>u["balance"]:
        flash("Minimum is $5 and the amount cannot exceed your available balance.")
    else:
        with db() as c:
            c.execute("UPDATE users SET balance=balance-? WHERE id=?",(amount,u["id"]))
            c.execute("INSERT INTO withdrawals(user_id,amount,method,account) VALUES(?,?,?,?)",
                      (u["id"],amount,request.form.get("method",""),request.form.get("account","")))
        flash("Withdrawal request submitted for admin review.")
    return redirect("/dashboard")

@app.route("/<code>")
def go(code):
    if code in ("favicon.ico",): abort(404)
    with db() as c:
        link=c.execute("SELECT * FROM links WHERE code=?",(code,)).fetchone()
        if not link: abort(404)
        c.execute("UPDATE links SET clicks=clicks+1 WHERE id=?",(link["id"],))
    return redirect(link["target"], code=302)

@app.route("/admin",methods=["GET","POST"])
@admin_required
def admin():
    if request.method=="POST":
        action=request.form.get("action")
        with db() as c:
            if action=="rate":
                country=request.form.get("country","").upper()
                try: rate=float(request.form.get("cpm","0"))
                except: rate=-1
                if len(country)==2 and rate>=0:
                    c.execute("INSERT INTO rates(country,cpm) VALUES(?,?) ON CONFLICT(country) DO UPDATE SET cpm=excluded.cpm",(country,rate))
                    flash("Country rate saved.")
            elif action in ("approve","reject"):
                wid=int(request.form.get("wid","0"))
                w=c.execute("SELECT * FROM withdrawals WHERE id=?",(wid,)).fetchone()
                if w and w["status"]=="Pending":
                    status="Approved" if action=="approve" else "Rejected"
                    if status=="Rejected": c.execute("UPDATE users SET balance=balance+? WHERE id=?",(w["amount"],w["user_id"]))
                    c.execute("UPDATE withdrawals SET status=? WHERE id=?",(status,wid))
                    flash("Withdrawal updated.")
    with db() as c:
        users=c.execute("SELECT id,username,balance,is_admin FROM users ORDER BY id DESC").fetchall()
        rates=c.execute("SELECT * FROM rates ORDER BY country").fetchall()
        withdrawals=c.execute("SELECT withdrawals.*,users.username FROM withdrawals JOIN users ON users.id=withdrawals.user_id ORDER BY withdrawals.id DESC").fetchall()
        links=c.execute("SELECT links.*,users.username FROM links JOIN users ON users.id=links.user_id ORDER BY links.id DESC LIMIT 100").fetchall()
    body="<section class='card'><h1>Admin dashboard</h1><h2>Country CPM rates (example configuration only)</h2><form method='post'><input type='hidden' name='action' value='rate'><div class='grid'><input name='country' placeholder='Country code, e.g. US' maxlength='2' required><input name='cpm' type='number' step='.01' min='0' placeholder='USD per 1,000 valid views' required></div><button>Save rate</button></form><table><tr><th>Country</th><th>CPM</th></tr>"
    for r in rates: body+=f"<tr><td>{r['country']}</td><td>${r['cpm']:.2f}</td></tr>"
    body+="</table></section><section class='card'><h2>Users</h2><table><tr><th>ID</th><th>Username</th><th>Balance</th><th>Role</th></tr>"
    for x in users: body+=f"<tr><td>{x['id']}</td><td>{x['username']}</td><td>${x['balance']:.2f}</td><td>{'Admin' if x['is_admin'] else 'User'}</td></tr>"
    body+="</table></section><section class='card'><h2>Withdrawal requests</h2><table><tr><th>User</th><th>Amount</th><th>Method</th><th>Account</th><th>Status / Action</th></tr>"
    for w in withdrawals:
        act=f"<form method='post' style='display:inline'><input type='hidden' name='wid' value='{w['id']}'><button name='action' value='approve'>Approve</button> <button name='action' value='reject'>Reject</button></form>" if w['status']=="Pending" else w['status']
        body+=f"<tr><td>{w['username']}</td><td>${w['amount']:.2f}</td><td>{w['method']}</td><td>{w['account']}</td><td>{act}</td></tr>"
    body+="</table></section><section class='card'><h2>Recent links</h2><table><tr><th>User</th><th>Code</th><th>Destination</th><th>Clicks</th></tr>"
    for x in links: body+=f"<tr><td>{x['username']}</td><td>{x['code']}</td><td>{x['target'][:55]}</td><td>{x['clicks']}</td></tr>"
    body+="</table></section>"
    return page(body)

if __name__=="__main__":
    init_db()
    app.run(debug=True, port=int(os.environ.get("PORT","5000")))
