
import os, json, csv, io, urllib.parse, datetime, base64, traceback, base64
import pg8000
from flask import Flask, request, redirect, session, render_template_string, Response, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

APP_VERSION = "SD Invoice V5.2 Professional Login Layout SaaS Update Release"
DISPLAY_BRAND = "SMART DADA SOLUTION"
DISPLAY_VERSION = "V5.2"

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "sdinvoice123")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# ---------------- DATABASE ----------------

def db():
    if not DATABASE_URL:
        raise Exception("DATABASE_URL missing. Add External Database URL in Render Environment Variables.")

    u = urllib.parse.urlparse(DATABASE_URL)

    if not u.username or not u.password or not u.hostname or not u.path:
        raise Exception("Invalid DATABASE_URL. Copy full External Database URL from Render PostgreSQL.")

    return pg8000.connect(
        user=urllib.parse.unquote(u.username),
        password=urllib.parse.unquote(u.password),
        host=u.hostname,
        port=u.port or 5432,
        database=u.path.lstrip("/"),
        ssl_context=True
    )

def q(sql, params=(), fetch=False):
    con = db()
    cur = con.cursor()
    cur.execute(sql, params)
    rows, cols = None, []
    if fetch:
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description] if cur.description else []
    con.commit()
    cur.close()
    con.close()
    if fetch:
        return [dict(zip(cols, r)) for r in rows]
    return None

def one(sql, params=()):
    rows = q(sql, params, True)
    return rows[0] if rows else None

def money(v):
    try:
        return round(float(v or 0), 2)
    except Exception:
        return 0

def safe_int(v):
    try:
        return int(v or 0)
    except Exception:
        return 0

def init_db():
    stmts = [
        """CREATE TABLE IF NOT EXISTS super_admins(
            id SERIAL PRIMARY KEY,
            email TEXT UNIQUE,
            user_id TEXT,
            password TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS clients(
            id SERIAL PRIMARY KEY,
            company_name TEXT,
            email TEXT,
            user_id TEXT,
            password TEXT,
            gstin TEXT,
            pan TEXT,
            phone TEXT,
            state TEXT,
            state_code TEXT,
            address TEXT,
            bank_name TEXT,
            bank_account TEXT,
            bank_ifsc TEXT,
            payment_terms TEXT,
            terms_conditions TEXT,
            footer_text TEXT,
            logo_data TEXT,
            signature_data TEXT,
            qr_data TEXT,
            logo_text TEXT,
            signature_name TEXT,
            bank_branch TEXT,
            qr_enabled INTEGER DEFAULT 1,
            status TEXT DEFAULT 'Active',
            plan_name TEXT DEFAULT 'Trial',
            subscription_start DATE,
            subscription_end DATE,
            billing_cycle TEXT DEFAULT 'Yearly',
            max_users INTEGER DEFAULT 1,
            max_invoices INTEGER DEFAULT 100,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS customers(
            id SERIAL PRIMARY KEY,
            client_id INTEGER,
            name TEXT,
            gstin TEXT,
            pan TEXT,
            phone TEXT,
            email TEXT,
            state TEXT,
            state_code TEXT,
            address TEXT,
            shipping_name TEXT,
            shipping_address TEXT,
            due_days INTEGER DEFAULT 15,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS products(
            id SERIAL PRIMARY KEY,
            client_id INTEGER,
            name TEXT,
            hsn TEXT,
            price NUMERIC DEFAULT 0,
            gst NUMERIC DEFAULT 0,
            unit TEXT DEFAULT 'Nos',
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS rate_contracts(
            id SERIAL PRIMARY KEY,
            client_id INTEGER,
            customer_id INTEGER,
            product_id INTEGER,
            item_name TEXT,
            hsn TEXT,
            uom TEXT,
            approved_rate NUMERIC DEFAULT 0,
            gst NUMERIC DEFAULT 0,
            valid_from DATE,
            valid_to DATE,
            status TEXT DEFAULT 'Active',
            plan_name TEXT DEFAULT 'Trial',
            subscription_start DATE,
            subscription_end DATE,
            billing_cycle TEXT DEFAULT 'Yearly',
            max_users INTEGER DEFAULT 1,
            max_invoices INTEGER DEFAULT 100,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS invoices(
            id SERIAL PRIMARY KEY,
            client_id INTEGER,
            invoice_type TEXT,
            invoice_no TEXT,
            invoice_date DATE,
            due_date DATE,
            customer_id INTEGER,
            customer_name TEXT,
            taxable NUMERIC DEFAULT 0,
            gst_amount NUMERIC DEFAULT 0,
            total NUMERIC DEFAULT 0,
            final_total NUMERIC DEFAULT 0,
            status TEXT DEFAULT 'Draft',
            quotation_status TEXT DEFAULT 'Draft',
            proforma_status TEXT DEFAULT 'Draft',
            converted_from_id INTEGER,
            delivery_challan_enabled INTEGER DEFAULT 0,
            delivery_challan_no TEXT,
            discount_amount NUMERIC DEFAULT 0,
            roundoff_amount NUMERIC DEFAULT 0,
            invoice_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS receipts(
            id SERIAL PRIMARY KEY,
            client_id INTEGER,
            invoice_id INTEGER,
            receipt_no TEXT,
            receipt_date DATE,
            amount NUMERIC DEFAULT 0,
            payment_mode TEXT,
            payment_ref TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS credit_notes(
            id SERIAL PRIMARY KEY,
            client_id INTEGER,
            invoice_id INTEGER,
            credit_note_no TEXT,
            credit_note_date DATE,
            customer_name TEXT,
            amount NUMERIC DEFAULT 0,
            reason TEXT,
            status TEXT DEFAULT 'Active',
            plan_name TEXT DEFAULT 'Trial',
            subscription_start DATE,
            subscription_end DATE,
            billing_cycle TEXT DEFAULT 'Yearly',
            max_users INTEGER DEFAULT 1,
            max_invoices INTEGER DEFAULT 100,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS audit_logs(
            id SERIAL PRIMARY KEY,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            user_id TEXT,
            action TEXT,
            remarks TEXT
        )"""
    ]

    for s in stmts:
        q(s)

    if not one("SELECT id FROM super_admins LIMIT 1"):
        q("INSERT INTO super_admins(email,user_id,password) VALUES(%s,%s,%s)",
          ("superadmin@sdinvoice.com", "superadmin", generate_password_hash("admin123")))

    if not one("SELECT id FROM clients LIMIT 1"):
        q("""INSERT INTO clients(
                company_name,email,user_id,password,gstin,pan,state,state_code,address,
                payment_terms,terms_conditions,footer_text,status
             ) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          ("Demo Client Company", "demo@sdinvoice.com", "admin", generate_password_hash("1234"),
           "24ABCDE1234F1Z5", "ABCDE1234F", "Gujarat", "24", "Ahmedabad, Gujarat",
           "Payment via UPI / NEFT / Cash",
           "Payment due on or before due date.\nSubject to local jurisdiction.",
           "This invoice generated from SD Invoice portal.", "Active"))

def audit(action, remarks=""):
    try:
        q("INSERT INTO audit_logs(user_id,action,remarks) VALUES(%s,%s,%s)",
          (session.get("user", ""), action, str(remarks)[:500]))
    except Exception:
        pass


def upgrade_v42_schema():
    try:
        cols = q("SELECT column_name FROM information_schema.columns WHERE table_name='clients'", fetch=True)
        existing = {c["column_name"] for c in cols}
        upgrades = [
            ("plan_name", "TEXT DEFAULT 'Trial'"),
            ("subscription_start", "DATE"),
            ("subscription_end", "DATE"),
            ("billing_cycle", "TEXT DEFAULT 'Yearly'"),
            ("max_users", "INTEGER DEFAULT 1"),
            ("max_invoices", "INTEGER DEFAULT 100")
        ]
        for col, typ in upgrades:
            if col not in existing:
                q(f"ALTER TABLE clients ADD COLUMN {col} {typ}")
    except Exception:
        pass

# Initialize once at startup
try:
    init_db()
    upgrade_v42_schema()
    upgrade_v512_branding_schema()
    upgrade_v52_schema()
except Exception:
    pass


def file_to_data_url(file_obj):
    if not file_obj or not getattr(file_obj, "filename", ""):
        return None
    raw = file_obj.read()
    if not raw:
        return None
    ext = (file_obj.filename.rsplit(".", 1)[-1] or "png").lower()
    mime = "image/png"
    if ext in ["jpg", "jpeg"]:
        mime = "image/jpeg"
    elif ext == "webp":
        mime = "image/webp"
    elif ext == "gif":
        mime = "image/gif"
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("utf-8"))

def upgrade_v512_branding_schema():
    try:
        cols = q("SELECT column_name FROM information_schema.columns WHERE table_name='clients'", fetch=True)
        existing = {c["column_name"] for c in cols}
        for col, typ in [
            ("logo_data","TEXT"),
            ("signature_data","TEXT"),
            ("qr_data","TEXT"),
            ("logo_text","TEXT"),
            ("signature_name","TEXT"),
            ("bank_branch","TEXT")
        ]:
            if col not in existing:
                q(f"ALTER TABLE clients ADD COLUMN {col} {typ}")
    except Exception:
        pass



def upgrade_v52_schema():
    try:
        q("""CREATE TABLE IF NOT EXISTS plans(id SERIAL PRIMARY KEY, plan_name TEXT, billing_cycle TEXT, price NUMERIC DEFAULT 0, max_users INTEGER DEFAULT 1, max_invoices INTEGER DEFAULT 100, status TEXT DEFAULT 'Active', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        q("""CREATE TABLE IF NOT EXISTS app_updates(id SERIAL PRIMARY KEY, title TEXT, message TEXT, image_url TEXT, status TEXT DEFAULT 'Active', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        q("""CREATE TABLE IF NOT EXISTS branches(id SERIAL PRIMARY KEY, client_id INTEGER, branch_name TEXT, branch_code TEXT, status TEXT DEFAULT 'Active', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        if not one("SELECT id FROM plans LIMIT 1"):
            q("INSERT INTO plans(plan_name,billing_cycle,price,max_users,max_invoices,status) VALUES(%s,%s,%s,%s,%s,%s)", ("Trial","Yearly",0,1,100,"Active"))
            q("INSERT INTO plans(plan_name,billing_cycle,price,max_users,max_invoices,status) VALUES(%s,%s,%s,%s,%s,%s)", ("Premium","Yearly",9999,5,5000,"Active"))
        if not one("SELECT id FROM app_updates LIMIT 1"):
            q("INSERT INTO app_updates(title,message,image_url,status) VALUES(%s,%s,%s,%s)", ("Welcome to SMART DADA SOLUTION","Professional invoice, GST and SaaS ERP platform.","","Active"))
        fc = one("SELECT id FROM clients ORDER BY id LIMIT 1")
        if fc and not one("SELECT id FROM branches WHERE client_id=%s LIMIT 1", (fc["id"],)):
            q("INSERT INTO branches(client_id,branch_name,branch_code,status) VALUES(%s,%s,%s,%s)", (fc["id"], "Main Branch", "MAIN", "Active"))
    except Exception:
        pass

# ---------------- UI ----------------

CSS = """
<style>
body{font-family:Arial;margin:0;background:#eef4fb;color:#00112b}
header{background:#123b63;color:white;padding:18px;display:flex;justify-content:space-between;align-items:center}
nav{padding:12px;background:#e7f0fb}
nav a{background:#dbeafe;padding:10px 13px;border-radius:8px;text-decoration:none;margin:4px;display:inline-block;font-weight:bold;color:#00112b}
section{background:white;margin:16px;padding:20px;border-radius:14px;border:1px solid #cbd5e1}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
input,select,textarea{padding:10px;border:1px solid #cbd5e1;border-radius:8px;width:100%;box-sizing:border-box}
button,.btn{background:#0f3157;color:white;border:0;border-radius:8px;padding:10px 14px;text-decoration:none;display:inline-block;font-weight:bold;cursor:pointer}
table{width:100%;border-collapse:collapse;margin-top:12px}
th,td{border:1px solid #cbd5e1;padding:8px}
th{background:#e8f0fb}
.danger{background:#b91c1c}.green{background:#16813a}.gray{background:#475569}
.kpi{background:white;border:1px solid #cbd5e1;border-radius:12px;padding:14px}
.err{color:#b91c1c;font-weight:bold}.ok{color:#15803d;font-weight:bold}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
@media print{header,nav,.no-print,.btn,button{display:none!important}body{background:white}section{border:0;margin:0}}

.login-wrap{min-height:100vh;display:grid;grid-template-columns:45% 55%;background:#f4f8ff}
.login-left{display:flex;align-items:center;justify-content:center;padding:36px}
.login-card{width:100%;max-width:430px;background:white;border-radius:24px;padding:34px;border:1px solid #d7e2ef;box-shadow:0 18px 55px rgba(15,49,87,.12)}
.brand-logo{font-size:28px;font-weight:900;color:#0f3157}.login-card h1{font-size:25px;color:#344054}.login-card label{font-size:13px;color:#475467;font-weight:700}
.login-side{background:linear-gradient(135deg,#3b82f6,#06b6d4);display:flex;align-items:center;justify-content:center;padding:38px;color:white;position:relative}
.update-card{max-width:560px;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.35);border-radius:28px;padding:36px;box-shadow:0 18px 55px rgba(0,0,0,.15)}
.update-card h2{font-size:36px;line-height:1.1}.mobile-icon{width:56px;height:56px;border-radius:15px;background:linear-gradient(135deg,#0f3157,#2563eb);color:white;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:900;margin-bottom:12px}
@media(max-width:900px){.login-wrap{grid-template-columns:1fr}.login-side{min-height:340px}.grid,.kpis{grid-template-columns:1fr!important}}

</style>
"""

def is_login():
    return session.get("login_type") in ("superadmin", "client")

def require_login():
    if not is_login():
        return False
    return True

def cid():
    if session.get("login_type") == "superadmin":
        active = session.get("active_client_id")
        if active:
            return safe_int(active)
        c = one("SELECT id FROM clients ORDER BY id LIMIT 1")
        return c["id"] if c else None
    return safe_int(session.get("client_id"))

def page(body, **kw):
    nav = ""
    if is_login():
        links = [
            ("Dashboard","/dashboard"),
            ("Company/Profile","/company"),
            ("Subscription","/subscription"),
            ("Plans","/plans"),
            ("Updates","/updates"),
            ("Clients","/clients"),
            ("Masters","/masters"),
            ("Rate Contract","/roc"),
            ("Invoice","/invoices"),
            ("Document Register","/document-register"),
            ("Ledger","/ledger"),
            ("Credit Note","/credit-notes"),
            ("GST/GSP","/gst-gsp"),
            ("Tally/SAP","/tally-sap"),
            ("Audit","/audit"),
            ("Change Password","/change-password"),
        ]
        nav = "<header><div><h2>"+DISPLAY_BRAND+"</h2><div class='small' style='color:#dbeafe;font-weight:700'>"+DISPLAY_VERSION+"</div></div><div>"+session.get("user","")+" | <a style='color:white' href='/logout'>Logout</a></div></header><nav>"
        for name, url in links:
            if name == "Clients" and session.get("login_type") != "superadmin":
                continue
            nav += f"<a href='{url}'>{name}</a>"
        nav += "</nav>"
    return render_template_string("<html><head><title>SD Invoice</title>"+CSS+"</head><body>"+nav+body+"</body></html>", version=APP_VERSION, **kw)

@app.errorhandler(Exception)
def handle_error(e):
    return page("""<section><h1>Application Error</h1>
    <p class="err">{{error}}</p>
    <pre style="white-space:pre-wrap">{{trace}}</pre>
    <p><a class="btn" href="/">Back to Login</a></p></section>""",
    error=str(e), trace=traceback.format_exc()), 500


@app.route("/forgot-password", methods=["GET","POST"])
def forgot_password():
    init_db()
    upgrade_v42_schema()
    if request.method == "POST":
        login_type = request.form.get("login_type")
        email = request.form.get("email", "").strip()
        user_id = request.form.get("user_id", "").strip()
        new_password = request.form.get("new_password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()

        if not new_password or new_password != confirm_password:
            return page("""<section><h2>Password Reset Failed</h2><p class="err">Password and confirm password do not match.</p><a class="btn" href="/forgot-password">Back</a></section>""")

        hashed = generate_password_hash(new_password)

        if login_type == "superadmin":
            user = one("SELECT * FROM super_admins WHERE email=%s AND user_id=%s", (email, user_id))
            if not user:
                return page("""<section><h2>Password Reset Failed</h2><p class="err">Superadmin account not found.</p><a class="btn" href="/forgot-password">Back</a></section>""")
            q("UPDATE super_admins SET password=%s WHERE id=%s", (hashed, user["id"]))
            audit("FORGOT_PASSWORD_RESET", f"Superadmin password reset for {email}")
            return page("""<section><h2>Password Reset Successful</h2><p class="ok">Superadmin password updated successfully.</p><a class="btn" href="/">Login Now</a></section>""")

        user = one("SELECT * FROM clients WHERE email=%s AND user_id=%s", (email, user_id))
        if not user:
            return page("""<section><h2>Password Reset Failed</h2><p class="err">Client account not found.</p><a class="btn" href="/forgot-password">Back</a></section>""")
        q("UPDATE clients SET password=%s WHERE id=%s", (hashed, user["id"]))
        audit("FORGOT_PASSWORD_RESET", f"Client password reset for {email}")
        return page("""<section><h2>Password Reset Successful</h2><p class="ok">Client password updated successfully.</p><a class="btn" href="/">Login Now</a></section>""")

    return render_template_string("""<html><head><title>Forgot Password</title>"""+CSS+"""</head><body>
    <section>
    <h1>Forgot Password</h1>
    <form method="post" class="grid" style="grid-template-columns:1fr">
        <select name="login_type"><option value="client">Client</option><option value="superadmin">Super Admin</option></select>
        <input name="email" placeholder="Registered Email">
        <input name="user_id" placeholder="User ID">
        <input name="new_password" type="password" placeholder="New Password">
        <input name="confirm_password" type="password" placeholder="Confirm New Password">
        <button>Reset Password</button>
    </form>
    <p><a href="/">Back to Login</a></p>
    <p class="err"><b>Note:</b> Direct reset flow for testing. Add OTP/email verification for production.</p>
    </section></body></html>""")

@app.route("/change-password", methods=["GET","POST"])
def change_password():
    if not require_login():
        return redirect("/")

    if request.method == "POST":
        old_password = request.form.get("old_password", "").strip()
        new_password = request.form.get("new_password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()

        if not new_password or new_password != confirm_password:
            return page("""<section><h2>Password Change Failed</h2><p class="err">New password and confirm password do not match.</p><a class="btn" href="/change-password">Back</a></section>""")

        if session.get("login_type") == "superadmin":
            user = one("SELECT * FROM super_admins WHERE user_id=%s", (session.get("user"),))
            if not user or not check_password_hash(user["password"], old_password):
                return page("""<section><h2>Password Change Failed</h2><p class="err">Old password is incorrect.</p><a class="btn" href="/change-password">Back</a></section>""")
            q("UPDATE super_admins SET password=%s WHERE id=%s", (generate_password_hash(new_password), user["id"]))
            audit("CHANGE_PASSWORD", "Superadmin changed password")
            return page("""<section><h2>Password Changed</h2><p class="ok">Password changed successfully.</p><a class="btn" href="/dashboard">Dashboard</a></section>""")

        user = one("SELECT * FROM clients WHERE id=%s", (session.get("client_id"),))
        if not user or not check_password_hash(user["password"], old_password):
            return page("""<section><h2>Password Change Failed</h2><p class="err">Old password is incorrect.</p><a class="btn" href="/change-password">Back</a></section>""")
        q("UPDATE clients SET password=%s WHERE id=%s", (generate_password_hash(new_password), user["id"]))
        audit("CHANGE_PASSWORD", "Client changed password")
        return page("""<section><h2>Password Changed</h2><p class="ok">Password changed successfully.</p><a class="btn" href="/dashboard">Dashboard</a></section>""")

    return page("""<section><h2>Change Password</h2>
    <form method="post" class="grid" style="grid-template-columns:1fr">
        <input name="old_password" type="password" placeholder="Old Password">
        <input name="new_password" type="password" placeholder="New Password">
        <input name="confirm_password" type="password" placeholder="Confirm New Password">
        <button>Change Password</button>
    </form></section>""")


# ---------------- AUTH ----------------

@app.route("/", methods=["GET","POST"])
def login():
    init_db()
    try:
        upgrade_v52_schema()
    except Exception:
        pass
    u = one("SELECT * FROM app_updates WHERE status='Active' ORDER BY id DESC LIMIT 1")
    if request.method=="POST":
        email=request.form.get("email","").strip()
        uid=request.form.get("user_id","").strip()
        pwd=request.form.get("password","").strip()
        branch_id=request.form.get("branch_id","")
        c=one("SELECT * FROM clients WHERE email=%s AND user_id=%s AND status='Active'", (email,uid))
        if c and check_password_hash(c["password"], pwd):
            session.clear(); session["login_type"]="client"; session["client_id"]=c["id"]; session["branch_id"]=branch_id; session["user"]=uid
            audit("LOGIN","Client login")
            return redirect("/dashboard")
        return render_template_string("<html><head>"+CSS+"</head><body><section><h2>Invalid Login</h2><p class='err'>Please check email, branch, user ID and password.</p><a class='btn' href='/'>Back</a></section></body></html>")
    return render_template_string("""<html><head><title>SMART DADA SOLUTION</title>"""+CSS+"""</head><body>
    <div class="login-wrap">
      <div class="login-left"><div class="login-card">
        <div class="mobile-icon">SD</div><div class="brand-logo">SMART DADA SOLUTION</div><div class="small">{{version}}</div>
        <h1>Hello there! 👋</h1>
        <form method="post">
          <label>Registered Email</label><input name="email" id="email" value="demo@sdinvoice.com" onblur="loadBranches()" placeholder="Client email">
          <label>Branch</label><select name="branch_id" id="branch_id"><option>Main Branch</option></select>
          <label>User ID</label><input name="user_id" value="admin" placeholder="User ID">
          <label>Password</label><input name="password" value="1234" type="password" placeholder="Password">
          <button>Login</button>
        </form>
        <p style="text-align:right"><a href="/forgot-password">Forgot password?</a></p>
        <p class="small">Superadmin login: /admin</p>
      </div></div>
      <div class="login-side"><div class="update-card">
        <h2>{{u.title if u else 'SMART DADA SOLUTION Updates'}}</h2>
        <p style="font-size:18px">{{u.message if u else 'Professional invoice and SaaS ERP platform.'}}</p>
        {% if u and u.image_url %}<img src="{{u.image_url}}" style="max-width:100%;border-radius:18px">{% endif %}
        <a class="btn light" href="#">{{version}}</a>
      </div></div>
    </div>
    <script>
    async function loadBranches(){let email=document.getElementById('email').value;let s=document.getElementById('branch_id');let r=await fetch('/api/branches?email='+encodeURIComponent(email));let d=await r.json();s.innerHTML=''; if(!d.length){s.innerHTML='<option value="">Main Branch</option>';return;} d.forEach(b=>{let o=document.createElement('option');o.value=b.id;o.textContent=b.branch_name;s.appendChild(o);});}
    loadBranches();
    </script></body></html>""", version=DISPLAY_VERSION, u=u)

@app.route("/admin", methods=["GET","POST"])
def admin_login():
    init_db()
    try: upgrade_v52_schema()
    except Exception: pass
    if request.method=="POST":
        email=request.form.get("email","").strip(); uid=request.form.get("user_id","").strip(); pwd=request.form.get("password","").strip()
        s=one("SELECT * FROM super_admins WHERE email=%s AND user_id=%s", (email,uid))
        if s and check_password_hash(s["password"], pwd):
            session.clear(); session["login_type"]="superadmin"; session["user"]=uid; audit("LOGIN","Superadmin login"); return redirect("/dashboard")
        return render_template_string("<html><head>"+CSS+"</head><body><section><h2>Invalid Superadmin Login</h2><a class='btn' href='/admin'>Back</a></section></body></html>")
    return render_template_string("""<html><head><title>Admin Login</title>"""+CSS+"""</head><body><div class="login-wrap" style="grid-template-columns:1fr"><div class="login-left"><div class="login-card"><div class="mobile-icon">SD</div><div class="brand-logo">SMART DADA SOLUTION</div><div class="small">Superadmin Console | {{version}}</div><h1>Admin Login</h1><form method="post"><label>Email</label><input name="email" value="superadmin@sdinvoice.com"><label>User ID</label><input name="user_id" value="superadmin"><label>Password</label><input name="password" type="password" value="admin123"><button>Login</button></form><p><a href="/">Client Login</a></p></div></div></div></body></html>""", version=DISPLAY_VERSION)

@app.route("/api/branches")
def api_branches():
    email=request.args.get("email","")
    c=one("SELECT id FROM clients WHERE email=%s", (email,))
    if not c: return jsonify([])
    rows=q("SELECT id, branch_name FROM branches WHERE client_id=%s AND status='Active' ORDER BY id", (c["id"],), True)
    return jsonify(rows)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/health")
def health():
    init_db()
    upgrade_v42_schema()
    upgrade_v512_branding_schema()
    return jsonify({"status":"ok","version":APP_VERSION,"database":"postgresql","driver":"pg8000"})

# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
def dashboard():
    if not require_login(): return redirect("/")
    c = cid()

    inv = one("SELECT COUNT(*) AS cnt, COALESCE(SUM(final_total),0) AS total FROM invoices WHERE client_id=%s AND invoice_type='Tax Invoice' AND status!='Cancelled'", (c,))
    cust = one("SELECT COUNT(*) AS cnt FROM customers WHERE client_id=%s", (c,))
    prod = one("SELECT COUNT(*) AS cnt FROM products WHERE client_id=%s", (c,))
    docs = one("SELECT COUNT(*) AS cnt FROM invoices WHERE client_id=%s", (c,))
    client = one("SELECT * FROM clients WHERE id=%s", (c,))

    return page("""<section>
    <h2>Dashboard</h2>
    <p><b>Active Company:</b> {{client.company_name if client else '-'}}</p>
    <div class="grid">
        <div class="kpi"><b>Sales</b><h2>₹{{sales}}</h2></div>
        <div class="kpi"><b>Tax Invoices</b><h2>{{inv.cnt}}</h2></div>
        <div class="kpi"><b>Customers</b><h2>{{cust.cnt}}</h2></div>
        <div class="kpi"><b>Products</b><h2>{{prod.cnt}}</h2></div>
        <div class="kpi"><b>Documents</b><h2>{{docs.cnt}}</h2></div>
    </div>
    </section>""", inv=inv, cust=cust, prod=prod, docs=docs, client=client, sales=money(inv["total"] if inv else 0))

# ---------------- SUPERADMIN CLIENTS ----------------

@app.route("/clients", methods=["GET","POST"])
def clients():
    if not require_login(): return redirect("/")
    if session.get("login_type") != "superadmin":
        return redirect("/dashboard")

    if request.method == "POST":
        f = request.form
        q("""INSERT INTO clients(company_name,email,user_id,password,gstin,pan,state,state_code,address,status,payment_terms,terms_conditions,footer_text,plan_name,subscription_start,subscription_end,billing_cycle,max_users,max_invoices)
             VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          (f.get("company_name"), f.get("email"), f.get("user_id") or "admin", generate_password_hash(f.get("password") or "1234"),
           f.get("gstin"), f.get("pan"), f.get("state"), f.get("state_code"), f.get("address"), f.get("status") or "Active",
           "Payment via UPI / NEFT / Cash", "Payment due on or before due date.", "This invoice generated from SD Invoice portal.",
           f.get("plan_name") or "Trial", f.get("subscription_start") or None, f.get("subscription_end") or None, f.get("billing_cycle") or "Yearly", safe_int(f.get("max_users") or 1), safe_int(f.get("max_invoices") or 100)))
        audit("CLIENT_CREATE", f.get("company_name"))
        return redirect("/clients")

    rows = q("SELECT * FROM clients ORDER BY id DESC", fetch=True)
    return page("""<section><h2>Client Management</h2>
    <form method="post" class="grid">
        <input name="company_name" placeholder="Company Name">
        <input name="email" placeholder="Email">
        <input name="user_id" value="admin">
        <input name="password" value="1234">
        <input name="gstin" placeholder="GSTIN">
        <input name="pan" placeholder="PAN">
        <input name="state" placeholder="State">
        <input name="state_code" placeholder="State Code">
        <input name="address" placeholder="Address">
        <select name="status"><option>Active</option><option>Inactive</option><option>Suspended</option></select>
        <select name="plan_name"><option>Trial</option><option>Basic</option><option>Premium</option><option>Enterprise</option></select>
        <input type="date" name="subscription_start">
        <input type="date" name="subscription_end">
        <select name="billing_cycle"><option>Yearly</option><option>Lifetime</option></select>
        <input name="max_users" value="1" placeholder="Max Users">
        <input name="max_invoices" value="100" placeholder="Max Invoices">
        <button>Create Client</button>
    </form></section>
    <section><h2>Clients</h2>
    <table><tr><th>Company</th><th>Email</th><th>User</th><th>Status</th><th>Plan</th><th>Subscription End</th><th>Limits</th><th>Action</th></tr>
    {% for r in rows %}
    <tr><td>{{r.company_name}}</td><td>{{r.email}}</td><td>{{r.user_id}}</td><td>{{r.status}}</td><td>{{r.plan_name}}</td><td>{{r.subscription_end}}</td><td>Users {{r.max_users}} / Invoices {{r.max_invoices}}</td><td><a class="btn" href="/select-client/{{r.id}}">Work as Client</a> <a class="btn gray" href="/client-status/{{r.id}}/Active">Activate</a> <a class="btn danger" href="/client-status/{{r.id}}/Suspended">Suspend</a></td></tr>
    {% endfor %}
    </table></section>""", rows=rows)

@app.route("/select-client/<int:i>")
def select_client(i):
    if session.get("login_type") == "superadmin":
        session["active_client_id"] = i
    return redirect("/dashboard")


@app.route("/client-status/<int:i>/<status>")
def client_status(i, status):
    if session.get("login_type") != "superadmin":
        return redirect("/dashboard")
    if status not in ["Active","Inactive","Suspended"]:
        status = "Inactive"
    q("UPDATE clients SET status=%s WHERE id=%s", (status, i))
    audit("CLIENT_STATUS_UPDATE", f"{i} -> {status}")
    return redirect("/clients")

@app.route("/subscription")
def subscription_page():
    if not require_login(): return redirect("/")
    c = cid()
    r = one("SELECT * FROM clients WHERE id=%s", (c,))
    used = one("SELECT COUNT(*) AS cnt FROM invoices WHERE client_id=%s", (c,))
    return page("""<section><h2>Subscription</h2>
    <table>
    <tr><th>Company</th><td>{{r.company_name}}</td></tr>
    <tr><th>Plan</th><td>{{r.plan_name or 'Trial'}}</td></tr>
    <tr><th>Billing Cycle</th><td>{{r.billing_cycle or 'Yearly'}}</td></tr>
    <tr><th>Subscription Start</th><td>{{r.subscription_start}}</td></tr>
    <tr><th>Subscription End</th><td>{{r.subscription_end}}</td></tr>
    <tr><th>Invoice Usage</th><td>{{used.cnt}} / {{r.max_invoices or 100}}</td></tr>
    <tr><th>User Limit</th><td>{{r.max_users or 1}}</td></tr>
    <tr><th>Status</th><td>{{r.status}}</td></tr>
    </table></section>""", r=r, used=used)


@app.route("/plans", methods=["GET","POST"])
def plans():
    if not require_login(): return redirect("/")
    if session.get("login_type")!="superadmin": return redirect("/dashboard")
    upgrade_v52_schema()
    if request.method=="POST":
        f=request.form
        q("INSERT INTO plans(plan_name,billing_cycle,price,max_users,max_invoices,status) VALUES(%s,%s,%s,%s,%s,%s)", (f.get("plan_name"), f.get("billing_cycle"), money(f.get("price")), safe_int(f.get("max_users")), safe_int(f.get("max_invoices")), f.get("status") or "Active"))
        return redirect("/plans")
    rows=q("SELECT * FROM plans ORDER BY id DESC", fetch=True)
    return page("""<section><h2>Plan Dashboard</h2><form method="post" class="grid"><input name="plan_name" placeholder="Plan Name"><select name="billing_cycle"><option>Yearly</option><option>Lifetime</option><option>Trial</option></select><input name="price" placeholder="Price"><input name="max_users" placeholder="Max Users"><input name="max_invoices" placeholder="Max Invoices"><select name="status"><option>Active</option><option>Inactive</option></select><button>Add Plan</button></form></section><section><h2>Plans</h2><table><tr><th>Plan</th><th>Cycle</th><th>Price</th><th>Users</th><th>Invoices</th><th>Status</th></tr>{% for r in rows %}<tr><td>{{r.plan_name}}</td><td>{{r.billing_cycle}}</td><td>{{r.price}}</td><td>{{r.max_users}}</td><td>{{r.max_invoices}}</td><td>{{r.status}}</td></tr>{% endfor %}</table></section>""", rows=rows)

@app.route("/updates", methods=["GET","POST"])
def updates():
    if not require_login(): return redirect("/")
    if session.get("login_type")!="superadmin": return redirect("/dashboard")
    upgrade_v52_schema()
    if request.method=="POST":
        f=request.form
        q("INSERT INTO app_updates(title,message,image_url,status) VALUES(%s,%s,%s,%s)", (f.get("title"), f.get("message"), f.get("image_url"), f.get("status") or "Active"))
        return redirect("/updates")
    rows=q("SELECT * FROM app_updates ORDER BY id DESC", fetch=True)
    return page("""<section><h2>Software Updates / Announcement</h2><form method="post" class="grid"><input name="title" placeholder="Update Title"><input name="image_url" placeholder="Image URL"><select name="status"><option>Active</option><option>Inactive</option></select><textarea name="message" placeholder="Update message"></textarea><button>Publish Update</button></form></section><section><h2>Updates</h2><table><tr><th>Title</th><th>Message</th><th>Image</th><th>Status</th></tr>{% for r in rows %}<tr><td>{{r.title}}</td><td>{{r.message}}</td><td>{% if r.image_url %}<img src="{{r.image_url}}" style="max-width:140px">{% endif %}</td><td>{{r.status}}</td></tr>{% endfor %}</table></section>""", rows=rows)

# ---------------- COMPANY ----------------

@app.route("/company", methods=["GET","POST"])
def company():
    if not require_login():
        return redirect("/")
    upgrade_v512_branding_schema()
    c = cid()

    if request.method == "POST":
        f = request.form
        old = one("SELECT * FROM clients WHERE id=%s", (c,))
        logo_data = file_to_data_url(request.files.get("logo_file")) or (old.get("logo_data") if old else None)
        signature_data = file_to_data_url(request.files.get("signature_file")) or (old.get("signature_data") if old else None)
        qr_data = file_to_data_url(request.files.get("qr_file")) or (old.get("qr_data") if old else None)

        q("""UPDATE clients SET company_name=%s,gstin=%s,pan=%s,phone=%s,state=%s,state_code=%s,address=%s,
             bank_name=%s,bank_account=%s,bank_ifsc=%s,payment_terms=%s,terms_conditions=%s,footer_text=%s,
             logo_text=%s,signature_name=%s,bank_branch=%s,logo_data=%s,signature_data=%s,qr_data=%s WHERE id=%s""",
          (f.get("company_name"), f.get("gstin"), f.get("pan"), f.get("phone"), f.get("state"), f.get("state_code"),
           f.get("address"), f.get("bank_name"), f.get("bank_account"), f.get("bank_ifsc"),
           f.get("payment_terms"), f.get("terms_conditions"), f.get("footer_text"),
           f.get("logo_text"), f.get("signature_name"), f.get("bank_branch"),
           logo_data, signature_data, qr_data, c))
        audit("COMPANY_BRANDING_UPDATE", "Company profile, logo, signature and QR updated")
        return redirect("/company")

    r = one("SELECT * FROM clients WHERE id=%s", (c,))
    return page("""<section><h2>Company Registration / Profile</h2>
    <form method="post" enctype="multipart/form-data">
    <h3>Company Details</h3>
    <div class="grid">
        <input name="company_name" value="{{r.company_name or ''}}" placeholder="Company Name">
        <input name="logo_text" value="{{r.logo_text or ''}}" placeholder="Brand / Logo Text">
        <input name="gstin" value="{{r.gstin or ''}}" placeholder="GSTIN">
        <input name="pan" value="{{r.pan or ''}}" placeholder="PAN">
        <input name="phone" value="{{r.phone or ''}}" placeholder="Phone">
        <input name="state" value="{{r.state or ''}}" placeholder="State">
        <input name="state_code" value="{{r.state_code or ''}}" placeholder="State Code">
        <input name="address" value="{{r.address or ''}}" placeholder="Company Address">
    </div>

    <h3>Bank Details</h3>
    <div class="grid">
        <input name="bank_name" value="{{r.bank_name or ''}}" placeholder="Bank Name">
        <input name="bank_account" value="{{r.bank_account or ''}}" placeholder="Account Number">
        <input name="bank_ifsc" value="{{r.bank_ifsc or ''}}" placeholder="IFSC Code">
        <input name="bank_branch" value="{{r.bank_branch or ''}}" placeholder="Bank Branch">
        <input name="payment_terms" value="{{r.payment_terms or ''}}" placeholder="Payment Terms">
    </div>

    <h3>Logo / Digital Signature / Payment QR Upload</h3>
    <div class="grid">
        <label><b>Upload Company Logo</b><input type="file" name="logo_file" accept="image/*"></label>
        <label><b>Upload Digital Signature</b><input type="file" name="signature_file" accept="image/*"></label>
        <label><b>Upload Payment QR Code</b><input type="file" name="qr_file" accept="image/*"></label>
        <input name="signature_name" value="{{r.signature_name or ''}}" placeholder="Authorized Signatory Name">
    </div>

    <h3>Invoice Terms & Footer</h3>
    <textarea name="terms_conditions" placeholder="Terms & Conditions">{{r.terms_conditions or ''}}</textarea>
    <br><br>
    <input name="footer_text" value="{{r.footer_text or ''}}" placeholder="Invoice Footer Text">
    <br><br>
    <button>Save Company Details</button>
    </form></section>

    <section><h2>Branding Preview</h2>
    <div class="grid">
        <div><h3>Company Logo</h3>{% if r.logo_data %}<img src="{{r.logo_data}}" style="max-width:220px;max-height:100px">{% else %}<p>No logo uploaded</p>{% endif %}</div>
        <div><h3>Digital Signature</h3>{% if r.signature_data %}<img src="{{r.signature_data}}" style="max-width:220px;max-height:100px">{% else %}<p>No signature uploaded</p>{% endif %}</div>
        <div><h3>Payment QR</h3>{% if r.qr_data %}<img src="{{r.qr_data}}" style="max-width:170px;max-height:170px">{% else %}<p>No QR uploaded</p>{% endif %}</div>
    </div></section>""", r=r)

# ---------------- MASTERS ----------------

@app.route("/masters", methods=["GET","POST"])
def masters():
    if not require_login(): return redirect("/")
    c = cid()

    if request.method == "POST":
        f = request.form
        typ = f.get("type")
        if typ == "customer":
            q("""INSERT INTO customers(client_id,name,gstin,pan,phone,email,state,state_code,address,shipping_name,shipping_address,due_days)
                 VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
              (c, f.get("name"), f.get("gstin"), f.get("pan"), f.get("phone"), f.get("email"), f.get("state"),
               f.get("state_code"), f.get("address"), f.get("shipping_name"), f.get("shipping_address"), safe_int(f.get("due_days") or 15)))
            audit("CUSTOMER_CREATE", f.get("name"))
        if typ == "product":
            q("""INSERT INTO products(client_id,name,hsn,price,gst,unit,description)
                 VALUES(%s,%s,%s,%s,%s,%s,%s)""",
              (c, f.get("name"), f.get("hsn"), money(f.get("price")), money(f.get("gst")), f.get("unit") or "Nos", f.get("description")))
            audit("PRODUCT_CREATE", f.get("name"))
        return redirect("/masters")

    customers = q("SELECT * FROM customers WHERE client_id=%s ORDER BY id DESC", (c,), True)
    products = q("SELECT * FROM products WHERE client_id=%s ORDER BY id DESC", (c,), True)

    return page("""<section><h2>Customer Master</h2>
    <form method="post" class="grid"><input type="hidden" name="type" value="customer">
    <input name="name" placeholder="Customer Name"><input name="gstin" placeholder="GSTIN"><input name="pan" placeholder="PAN"><input name="phone" placeholder="Phone">
    <input name="email" placeholder="Email"><input name="state" placeholder="State"><input name="state_code" placeholder="State Code"><input name="due_days" value="15">
    <input name="address" placeholder="Bill To Address"><input name="shipping_name" placeholder="Ship To Name"><input name="shipping_address" placeholder="Ship To Address"><button>Save Customer</button></form></section>

    <section><h2>Product Master</h2>
    <form method="post" class="grid"><input type="hidden" name="type" value="product">
    <input name="name" placeholder="Product/Service"><input name="hsn" placeholder="HSN/SAC"><input name="price" placeholder="Rate"><input name="gst" placeholder="GST %"><input name="unit" value="Nos"><input name="description" placeholder="Description"><button>Save Product</button></form></section>

    <section><h2>Customers</h2><table><tr><th>Name</th><th>GSTIN</th><th>Phone</th><th>Email</th></tr>{% for r in customers %}<tr><td>{{r.name}}</td><td>{{r.gstin}}</td><td>{{r.phone}}</td><td>{{r.email}}</td></tr>{% endfor %}</table></section>
    <section><h2>Products</h2><table><tr><th>Name</th><th>HSN</th><th>Rate</th><th>GST</th><th>Unit</th></tr>{% for r in products %}<tr><td>{{r.name}}</td><td>{{r.hsn}}</td><td>{{r.price}}</td><td>{{r.gst}}</td><td>{{r.unit}}</td></tr>{% endfor %}</table></section>""",
    customers=customers, products=products)

# ---------------- ROC ----------------

@app.route("/roc", methods=["GET","POST"])
def roc():
    if not require_login(): return redirect("/")
    c = cid()

    if request.method == "POST":
        f = request.form
        p = one("SELECT * FROM products WHERE id=%s AND client_id=%s", (safe_int(f.get("product_id")), c))
        q("""INSERT INTO rate_contracts(client_id,customer_id,product_id,item_name,hsn,uom,approved_rate,gst,valid_from,valid_to,status)
             VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Active')""",
          (c, safe_int(f.get("customer_id")), safe_int(f.get("product_id")),
           p["name"] if p else f.get("item_name"), p["hsn"] if p else f.get("hsn"),
           p["unit"] if p else "Nos", money(f.get("approved_rate")), money(f.get("gst") or (p["gst"] if p else 0)),
           f.get("valid_from") or None, f.get("valid_to") or None))
        audit("ROC_CREATE", "Rate contract saved")
        return redirect("/roc")

    customers = q("SELECT * FROM customers WHERE client_id=%s", (c,), True)
    products = q("SELECT * FROM products WHERE client_id=%s", (c,), True)
    rocs = q("SELECT * FROM rate_contracts WHERE client_id=%s ORDER BY id DESC", (c,), True)

    return page("""<section><h2>Rate Contract</h2>
    <form method="post" class="grid">
        <select name="customer_id">{% for x in customers %}<option value="{{x.id}}">{{x.name}}</option>{% endfor %}</select>
        <select name="product_id">{% for p in products %}<option value="{{p.id}}">{{p.name}}</option>{% endfor %}</select>
        <input name="approved_rate" placeholder="Approved Rate"><input name="gst" placeholder="GST">
        <input type="date" name="valid_from"><input type="date" name="valid_to"><button>Save ROC</button>
    </form></section>
    <section><h2>ROC List</h2><table><tr><th>Item</th><th>Rate</th><th>GST</th><th>Status</th></tr>{% for r in rocs %}<tr><td>{{r.item_name}}</td><td>{{r.approved_rate}}</td><td>{{r.gst}}</td><td>{{r.status}}</td></tr>{% endfor %}</table></section>""",
    customers=customers, products=products, rocs=rocs)

@app.route("/api/rate")
def api_rate():
    if not require_login(): return jsonify({})
    c = cid()
    cust = safe_int(request.args.get("customer_id"))
    prod = safe_int(request.args.get("product_id"))
    roc = one("SELECT * FROM rate_contracts WHERE client_id=%s AND customer_id=%s AND product_id=%s AND status='Active' ORDER BY id DESC LIMIT 1", (c, cust, prod))
    if roc:
        return jsonify({"source":"ROC","name":roc["item_name"],"hsn":roc["hsn"],"unit":roc["uom"],"rate":money(roc["approved_rate"]),"gst":money(roc["gst"])})
    p = one("SELECT * FROM products WHERE id=%s AND client_id=%s", (prod, c))
    if p:
        return jsonify({"source":"Product","name":p["name"],"hsn":p["hsn"],"unit":p["unit"],"rate":money(p["price"]),"gst":money(p["gst"])})
    return jsonify({})

# ---------------- INVOICES ----------------

@app.route("/invoices", methods=["GET","POST"])
def invoices():
    if not require_login(): return redirect("/")
    c = cid()

    if request.method == "POST":
        f = request.form
        cust = one("SELECT * FROM customers WHERE id=%s AND client_id=%s", (safe_int(f.get("customer_id")), c))
        if not cust:
            raise Exception("Please create/select customer first.")

        items = []
        taxable = gstamt = total = 0

        for n in range(1, 6):
            name = f.get(f"name_{n}", "").strip()
            if not name:
                continue
            qty = money(f.get(f"qty_{n}") or 0)
            rate = money(f.get(f"rate_{n}") or 0)
            gst = money(f.get(f"gst_{n}") or 0)
            lt = qty * rate
            lg = lt * gst / 100
            ltot = lt + lg
            taxable += lt
            gstamt += lg
            total += ltot
            items.append({
                "name": name, "description": f.get(f"desc_{n}"), "hsn": f.get(f"hsn_{n}"),
                "uom": f.get(f"uom_{n}") or "Nos", "qty": qty, "rate": rate, "gst": gst,
                "taxable": lt, "gst_amount": lg, "total": ltot
            })

        if not items:
            raise Exception("Please add at least one line item.")

        discount = money(f.get("discount_amount"))
        after_discount = max(total - discount, 0)
        final_total = round(after_discount)
        roundoff = final_total - after_discount

        doc = f.get("invoice_type")
        prefix = {"Tax Invoice":"INV", "Quotation":"QT", "Proforma Invoice":"PI", "Delivery Challan":"DC"}.get(doc, "INV")
        count = one("SELECT COUNT(*) AS c FROM invoices WHERE client_id=%s", (c,))["c"]
        no = f.get("invoice_no") or f"{prefix}/{datetime.date.today().year}-{int(count)+1:03d}"

        status = "Draft" if doc in ("Quotation", "Proforma Invoice") else "Unpaid"

        data = {
            "customer_name": cust["name"],
            "customer_gstin": cust["gstin"],
            "bill_to_address": cust["address"],
            "ship_to_address": cust["shipping_address"],
            "items": items,
            "description": f.get("description")
        }

        q("""INSERT INTO invoices(client_id,invoice_type,invoice_no,invoice_date,due_date,customer_id,customer_name,taxable,gst_amount,total,final_total,status,discount_amount,roundoff_amount,delivery_challan_enabled,delivery_challan_no,invoice_json)
             VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          (c, doc, no, f.get("invoice_date") or datetime.date.today(), f.get("due_date") or datetime.date.today(),
           cust["id"], cust["name"], taxable, gstamt, total, final_total, status, discount, roundoff,
           1 if f.get("dc") else 0, "DC-" + no.replace("/", "-") if f.get("dc") else "", json.dumps(data)))

        audit("DOCUMENT_CREATE", no)
        return redirect("/invoices")

    customers = q("SELECT * FROM customers WHERE client_id=%s", (c,), True)
    products = q("SELECT * FROM products WHERE client_id=%s", (c,), True)
    inv = q("SELECT * FROM invoices WHERE client_id=%s ORDER BY id DESC", (c,), True)

    return page("""<script>
    async function fill(n){
        let c=document.getElementById('customer_id').value;
        let p=document.getElementById('product_'+n).value;
        if(!p)return;
        let r=await fetch('/api/rate?customer_id='+c+'&product_id='+p);
        let d=await r.json();
        document.getElementById('name_'+n).value=d.name||'';
        document.getElementById('hsn_'+n).value=d.hsn||'';
        document.getElementById('uom_'+n).value=d.unit||'Nos';
        document.getElementById('rate_'+n).value=d.rate||0;
        document.getElementById('gst_'+n).value=d.gst||0;
    }
    function cancelDoc(id){let r=prompt('Cancel reason');if(r)location='/invoice/cancel/'+id+'?reason='+encodeURIComponent(r)}
    </script>
    <section><h2>Create Document</h2>
    {% if not customers %}<p class="err">Please create Customer first in Masters.</p>{% endif %}
    {% if not products %}<p class="err">Please create Product first in Masters.</p>{% endif %}
    <form method="post">
    <div class="grid">
        <select name="invoice_type"><option>Tax Invoice</option><option>Quotation</option><option>Proforma Invoice</option><option>Delivery Challan</option></select>
        <input name="invoice_no" placeholder="Auto No">
        <input type="date" name="invoice_date">
        <input type="date" name="due_date">
        <select id="customer_id" name="customer_id">{% for x in customers %}<option value="{{x.id}}">{{x.name}}</option>{% endfor %}</select>
        <input name="description" placeholder="Description">
        <input name="discount_amount" value="0" placeholder="Discount">
        <label><input type="checkbox" name="dc"> Delivery Challan</label>
    </div>
    <table><tr><th>#</th><th>Product</th><th>Item</th><th>Description</th><th>HSN</th><th>UOM</th><th>Qty</th><th>Rate</th><th>GST</th></tr>
    {% for n in range(1,6) %}
    <tr><td>{{n}}</td><td><select id="product_{{n}}" onchange="fill({{n}})"><option value="">Select</option>{% for p in products %}<option value="{{p.id}}">{{p.name}}</option>{% endfor %}</select></td>
    <td><input id="name_{{n}}" name="name_{{n}}"></td><td><input name="desc_{{n}}"></td><td><input id="hsn_{{n}}" name="hsn_{{n}}"></td><td><input id="uom_{{n}}" name="uom_{{n}}"></td><td><input name="qty_{{n}}" value="{% if n==1 %}1{% endif %}"></td><td><input id="rate_{{n}}" name="rate_{{n}}"></td><td><input id="gst_{{n}}" name="gst_{{n}}"></td></tr>
    {% endfor %}
    </table><button>Save</button></form></section>
    <section><h2>Document List</h2><table><tr><th>No</th><th>Type</th><th>Date</th><th>Customer</th><th>Total</th><th>Status</th><th>Action</th></tr>
    {% for i in inv %}
    <tr><td>{{i.invoice_no}}</td><td>{{i.invoice_type}}</td><td>{{i.invoice_date}}</td><td>{{i.customer_name}}</td><td>{{i.final_total}}</td><td>{{i.status}}</td>
    <td><a class="btn" href="/invoice/{{i.id}}" target="_blank">Print</a>
    {% if i.invoice_type in ['Quotation','Proforma Invoice'] and i.status=='Draft' %}<a class="btn green" href="/approve/{{i.id}}">Approve</a>{% endif %}
    {% if i.invoice_type in ['Quotation','Proforma Invoice'] and i.status=='Approved' %}<a class="btn green" href="/convert/{{i.id}}">Create Invoice</a>{% endif %}
    {% if i.status!='Cancelled' %}<button class="danger" onclick="cancelDoc({{i.id}})">Cancel</button>{% endif %}</td></tr>
    {% endfor %}
    </table></section>""", customers=customers, products=products, inv=inv)

@app.route("/approve/<int:i>")
def approve(i):
    q("UPDATE invoices SET status='Approved' WHERE id=%s", (i,))
    audit("DOCUMENT_APPROVE", str(i))
    return redirect("/invoices")

@app.route("/convert/<int:i>")
def convert(i):
    old = one("SELECT * FROM invoices WHERE id=%s", (i,))
    if not old or old["status"] != "Approved":
        return redirect("/invoices")
    count = one("SELECT COUNT(*) AS c FROM invoices WHERE client_id=%s AND invoice_type='Tax Invoice'", (old["client_id"],))["c"]
    no = f"INV/{datetime.date.today().year}-{int(count)+1:03d}"
    q("""INSERT INTO invoices(client_id,invoice_type,invoice_no,invoice_date,due_date,customer_id,customer_name,taxable,gst_amount,total,final_total,status,invoice_json,converted_from_id)
         VALUES(%s,'Tax Invoice',%s,%s,%s,%s,%s,%s,%s,%s,%s,'Unpaid',%s,%s)""",
      (old["client_id"], no, datetime.date.today(), datetime.date.today(), old["customer_id"], old["customer_name"],
       old["taxable"], old["gst_amount"], old["total"], old["final_total"], old["invoice_json"], i))
    q("UPDATE invoices SET status='Converted' WHERE id=%s", (i,))
    audit("DOCUMENT_CONVERT", no)
    return redirect("/invoices")

@app.route("/invoice/cancel/<int:i>")
def cancel(i):
    q("UPDATE invoices SET status='Cancelled' WHERE id=%s", (i,))
    audit("DOCUMENT_CANCEL", request.args.get("reason", ""))
    return redirect("/invoices")

@app.route("/invoice/<int:i>")
def invoice_print(i):
    if not require_login(): return redirect("/")
    inv = one("SELECT * FROM invoices WHERE id=%s", (i,))
    c = one("SELECT * FROM clients WHERE id=%s", (inv["client_id"],))
    data = json.loads(inv["invoice_json"] or "{}")
    return page("""<section><h1>{{inv.invoice_type}}</h1>
    {% if c.logo_data %}<img src="{{c.logo_data}}" style="max-width:190px;max-height:90px">{% endif %}<h3>{{c.company_name}}</h3><p>{{c.address}}</p>
    <p><b>No:</b> {{inv.invoice_no}} | <b>Date:</b> {{inv.invoice_date}} | <b>Due:</b> {{inv.due_date}} | <b>Status:</b> {{inv.status}}</p>
    <hr><h3>Bill To</h3><p>{{data.customer_name}}<br>{{data.bill_to_address}}<br>GSTIN: {{data.customer_gstin}}</p>
    <p><b>Description:</b> {{data.description}}</p>
    <table><tr><th>#</th><th>Item</th><th>Description</th><th>HSN</th><th>Qty</th><th>Rate</th><th>GST</th><th>Total</th></tr>
    {% for it in data['items'] %}<tr><td>{{loop.index}}</td><td>{{it.name}}</td><td>{{it.description}}</td><td>{{it.hsn}}</td><td>{{it.qty}}</td><td>{{it.rate}}</td><td>{{it.gst}}</td><td>{{it.total}}</td></tr>{% endfor %}
    </table><h3 style="text-align:right">Final Payable: ₹{{inv.final_total}}</h3>
    <p><b>Payment:</b> {{c.payment_terms}}</p>{% if c.qr_data %}<h3>Payment QR</h3><img src="{{c.qr_data}}" style="max-width:150px;max-height:150px">{% endif %}<pre>{{c.terms_conditions}}</pre>{% if c.signature_data %}<h3>Digital Signature</h3><img src="{{c.signature_data}}" style="max-width:180px;max-height:80px"><p>{{c.signature_name or "Authorized Signatory"}}</p>{% endif %}<p>{{c.footer_text}}</p>
    <button class="no-print" onclick="window.print()">Print / Save PDF</button></section>""", inv=inv, c=c, data=data)

# ---------------- REPORTS ----------------

@app.route("/document-register")
def document_register():
    if not require_login(): return redirect("/")
    rows = q("SELECT * FROM invoices WHERE client_id=%s ORDER BY id DESC", (cid(),), True)
    return page("""<section><h2>Document Register</h2>
    <table><tr><th>No</th><th>Type</th><th>Customer</th><th>Total</th><th>Status</th></tr>
    {% for r in rows %}<tr><td>{{r.invoice_no}}</td><td>{{r.invoice_type}}</td><td>{{r.customer_name}}</td><td>{{r.final_total}}</td><td>{{r.status}}</td></tr>{% endfor %}
    </table></section>""", rows=rows)

@app.route("/ledger")
def ledger():
    if not require_login(): return redirect("/")
    rows = q("SELECT * FROM invoices WHERE client_id=%s AND invoice_type='Tax Invoice' AND status!='Cancelled' ORDER BY id DESC", (cid(),), True)
    return page("""<section><h2>Ledger</h2>
    <table><tr><th>No</th><th>Date</th><th>Customer</th><th>Amount</th><th>Status</th></tr>
    {% for r in rows %}<tr><td>{{r.invoice_no}}</td><td>{{r.invoice_date}}</td><td>{{r.customer_name}}</td><td>{{r.final_total}}</td><td>{{r.status}}</td></tr>{% endfor %}
    </table></section>""", rows=rows)

@app.route("/credit-notes")
def credit_notes():
    if not require_login(): return redirect("/")
    rows = q("SELECT * FROM credit_notes WHERE client_id=%s ORDER BY id DESC", (cid(),), True)
    return page("""<section><h2>Credit Note</h2><p>Create CN from Tax Invoice only. Full workflow can be added in next release.</p>
    <table><tr><th>CN No</th><th>Customer</th><th>Amount</th><th>Status</th></tr>
    {% for r in rows %}<tr><td>{{r.credit_note_no}}</td><td>{{r.customer_name}}</td><td>{{r.amount}}</td><td>{{r.status}}</td></tr>{% endfor %}
    </table></section>""", rows=rows)

@app.route("/gst-gsp")
def gst():
    if not require_login(): return redirect("/")
    rows = q("SELECT * FROM invoices WHERE client_id=%s AND invoice_type='Tax Invoice' AND status!='Cancelled'", (cid(),), True)
    return page("""<section><h2>GST/GSP Reports</h2>
    <p><a class="btn" href="/export/gstr1.csv">Export GSTR-1 CSV</a> <button onclick="window.print()">Print</button></p>
    <table><tr><th>Invoice</th><th>Date</th><th>Customer</th><th>Taxable</th><th>GST</th><th>Total</th></tr>
    {% for r in rows %}<tr><td>{{r.invoice_no}}</td><td>{{r.invoice_date}}</td><td>{{r.customer_name}}</td><td>{{r.taxable}}</td><td>{{r.gst_amount}}</td><td>{{r.final_total}}</td></tr>{% endfor %}
    </table></section>""", rows=rows)

@app.route("/tally-sap")
def tally():
    if not require_login(): return redirect("/")
    rows = q("SELECT * FROM invoices WHERE client_id=%s AND invoice_type='Tax Invoice' AND status!='Cancelled'", (cid(),), True)
    return page("""<section><h2>Tally/SAP Export</h2>
    <p><a class="btn" href="/export/tally.csv">Export Tally CSV</a> <a class="btn" href="/export/sap.csv">Export SAP CSV</a></p>
    <table><tr><th>Voucher</th><th>No</th><th>Customer</th><th>Amount</th></tr>
    {% for r in rows %}<tr><td>Sales</td><td>{{r.invoice_no}}</td><td>{{r.customer_name}}</td><td>{{r.final_total}}</td></tr>{% endfor %}
    </table></section>""", rows=rows)

def csv_download(filename, headers, rows):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(headers)
    w.writerows(rows)
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition":f"attachment; filename={filename}"})

@app.route("/export/gstr1.csv")
def export_gstr():
    rows = q("SELECT * FROM invoices WHERE client_id=%s AND invoice_type='Tax Invoice' AND status!='Cancelled'", (cid(),), True)
    return csv_download("gstr1.csv", ["Invoice","Date","Customer","Taxable","GST","Total"], [[r["invoice_no"],r["invoice_date"],r["customer_name"],r["taxable"],r["gst_amount"],r["final_total"]] for r in rows])

@app.route("/export/tally.csv")
@app.route("/export/sap.csv")
def export_accounting():
    rows = q("SELECT * FROM invoices WHERE client_id=%s AND invoice_type='Tax Invoice' AND status!='Cancelled'", (cid(),), True)
    return csv_download("accounting.csv", ["Voucher","Invoice","Date","Customer","Amount"], [["Sales",r["invoice_no"],r["invoice_date"],r["customer_name"],r["final_total"]] for r in rows])

@app.route("/audit")
def audit_page():
    if not require_login(): return redirect("/")
    rows = q("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 200", fetch=True)
    return page("""<section><h2>Audit Logs</h2><table><tr><th>Time</th><th>User</th><th>Action</th><th>Remarks</th></tr>
    {% for r in rows %}<tr><td>{{r.created_at}}</td><td>{{r.user_id}}</td><td>{{r.action}}</td><td>{{r.remarks}}</td></tr>{% endfor %}
    </table></section>""", rows=rows)

if __name__ == "__main__":
    app.run(debug=True)
