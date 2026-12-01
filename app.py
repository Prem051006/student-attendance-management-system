import csv
import io
import os
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, Response, abort, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash
from database import db_session, init_db

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY") or os.urandom(32),
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1")
CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
STATUSES = ("Present", "Absent", "Late", "Excused")
init_db()

class User(UserMixin):
    def __init__(self, row):
        self.id, self.username, self.role = str(row["id"]), row["username"], row["role"]

@login_manager.user_loader
def load_user(user_id):
    with db_session() as db:
        row = db.execute("SELECT * FROM users WHERE id=? AND active=1", (user_id,)).fetchone()
    return User(row) if row else None

def role_required(*roles):
    def decorate(fn):
        @wraps(fn)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles: abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return decorate

def audit(action, details="", db=None):
    if current_user.is_authenticated:
        if db is not None:
            db.execute("INSERT INTO audit_log(user_id,action,details) VALUES(?,?,?)",
                       (current_user.id, action, details[:250]))
        else:
            with db_session() as connection:
                connection.execute("INSERT INTO audit_log(user_id,action,details) VALUES(?,?,?)",
                                   (current_user.id, action, details[:250]))

def valid_date(value):
    try: return datetime.strptime(value, "%Y-%m-%d").date().isoformat() == value
    except (TypeError, ValueError): return False

@app.context_processor
def context():
    return {"demo_mode": os.environ.get("DEMO_MODE") == "1", "today": date.today().isoformat()}

@app.route("/health")
def health(): return {"status": "ok"}

@app.route("/")
def home(): return redirect(url_for("dashboard") if current_user.is_authenticated else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        with db_session() as db:
            row = db.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
        if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
            login_user(User(row), remember=bool(request.form.get("remember")))
            target = request.args.get("next", "")
            if target.startswith("/") and not target.startswith("//"):
                return redirect(target)
            return redirect(url_for("dashboard"))
        flash("Sign-in details were not recognized.", "error")
    return render_template("login.html")

@app.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        with db_session() as db:
            row = db.execute("SELECT password_hash FROM users WHERE id=?", (current_user.id,)).fetchone()
            old, new = request.form.get("current_password", ""), request.form.get("new_password", "")
            if not check_password_hash(row["password_hash"], old): flash("Current password is incorrect.", "error")
            elif len(new) < 12: flash("Use at least 12 characters for the new password.", "error")
            else:
                db.execute("UPDATE users SET password_hash=? WHERE id=?",
                           (generate_password_hash(new), current_user.id))
                audit("password_changed", db=db)
                flash("Password updated.", "success")
                return redirect(url_for("dashboard"))
    return render_template("change_password.html")

@app.route("/dashboard")
@login_required
def dashboard():
    today = date.today().isoformat()
    with db_session() as db:
        total = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        counts = {r["status"]: r["n"] for r in db.execute(
            "SELECT status,COUNT(*) n FROM attendance WHERE date=? GROUP BY status", (today,))}
        marked = sum(counts.values())
        trend = db.execute("""SELECT date,COUNT(*) total,SUM(status='Present') present
            FROM attendance WHERE date>=? GROUP BY date ORDER BY date""",
            ((date.today()-timedelta(days=13)).isoformat(),)).fetchall()
        low = db.execute("""SELECT s.id,s.name,s.roll_no,
            ROUND(100.0*SUM(a.status='Present')/COUNT(a.id),1) pct FROM students s
            JOIN attendance a ON a.student_id=s.id GROUP BY s.id
            HAVING COUNT(a.id)>=3 AND pct<75 ORDER BY pct LIMIT 6""").fetchall()
    pct = round(100*counts.get("Present",0)/marked,1) if marked else 0
    return render_template("dashboard.html", total=total, counts=counts, marked=marked,
                           pct=pct, trend=trend, low=low)

@app.route("/students")
@login_required
def students():
    q = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    with db_session() as db:
        total = db.execute("SELECT COUNT(*) FROM students WHERE name LIKE ? OR roll_no LIKE ?",
                           (f"%{q}%", f"%{q}%")).fetchone()[0]
        rows = db.execute("""SELECT * FROM students WHERE name LIKE ? OR roll_no LIKE ?
            ORDER BY roll_no LIMIT 25 OFFSET ?""", (f"%{q}%", f"%{q}%", (page-1)*25)).fetchall()
    return render_template("students.html", students=rows, q=q, page=page, pages=max(1,(total+24)//25))

@app.route("/students/add", methods=["GET", "POST"])
@role_required("admin", "teacher")
def add_student():
    if request.method == "POST":
        name, roll = request.form.get("name","").strip(), request.form.get("roll_no","").strip()
        if not name or not roll: flash("Name and roll number are required.", "error")
        else:
            try:
                with db_session() as db:
                    cur = db.execute("INSERT INTO students(name,roll_no) VALUES(?,?)", (name[:100],roll[:40]))
                    audit("student_added", roll, db=db)
                flash("Student added.", "success")
                return redirect(url_for("student_attendance", student_id=cur.lastrowid))
            except sqlite3.IntegrityError: flash("That roll number is already in use.", "error")
    return render_template("student_form.html", student=None)

@app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@role_required("admin", "teacher")
def edit_student(student_id):
    with db_session() as db: student=db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    if not student: abort(404)
    if request.method == "POST":
        name, roll=request.form.get("name","").strip(), request.form.get("roll_no","").strip()
        try:
            if not name or not roll: raise ValueError()
            with db_session() as db:
                db.execute("UPDATE students SET name=?,roll_no=? WHERE id=?", (name[:100],roll[:40],student_id))
                audit("student_updated", roll, db=db)
            flash("Student updated.", "success")
            return redirect(url_for("students"))
        except ValueError: flash("Name and roll number are required.", "error")
        except sqlite3.IntegrityError: flash("That roll number is already in use.", "error")
    return render_template("student_form.html", student=student)

@app.post("/students/<int:student_id>/delete")
@role_required("admin")
def delete_student(student_id):
    with db_session() as db:
        db.execute("DELETE FROM students WHERE id=?", (student_id,))
        audit("student_deleted", str(student_id), db=db)
    flash("Student and linked attendance history deleted.", "success")
    return redirect(url_for("students"))

@app.route("/attendance/mark", methods=["GET", "POST"])
@role_required("admin", "teacher")
def mark_attendance():
    selected=request.values.get("date", date.today().isoformat())
    if not valid_date(selected): selected=date.today().isoformat()
    if request.method == "POST":
        with db_session() as db:
            for r in db.execute("SELECT id FROM students").fetchall():
                status=request.form.get(f"status_{r['id']}", "")
                if not status: continue
                if status not in STATUSES: abort(400)
                db.execute("""INSERT INTO attendance(student_id,date,status) VALUES(?,?,?)
                    ON CONFLICT(student_id,date) DO UPDATE SET status=excluded.status""",
                    (r["id"],selected,status))
            audit("attendance_saved", selected, db=db)
        flash("Attendance saved.", "success")
        return redirect(url_for("attendance_report", start=selected, end=selected))
    with db_session() as db:
        rows=db.execute("""SELECT s.id,s.name,s.roll_no,a.status FROM students s
            LEFT JOIN attendance a ON a.student_id=s.id AND a.date=? ORDER BY s.roll_no""",(selected,)).fetchall()
    return render_template("mark_attendance.html", students=rows, selected=selected, statuses=STATUSES)

@app.route("/attendance/report")
@login_required
def attendance_report():
    start,end=request.args.get("start",""),request.args.get("end","")
    status=request.args.get("status","")
    if start and not valid_date(start): start=""
    if end and not valid_date(end): end=""
    if status not in ("",*STATUSES): status=""
    sql="""SELECT a.id,a.date,a.status,s.name,s.roll_no FROM attendance a
        JOIN students s ON s.id=a.student_id WHERE 1=1"""
    args=[]
    if start: sql+=" AND a.date>=?"; args.append(start)
    if end: sql+=" AND a.date<=?"; args.append(end)
    if status: sql+=" AND a.status=?"; args.append(status)
    sql+=" ORDER BY a.date DESC,s.roll_no"
    with db_session() as db: rows=db.execute(sql,args).fetchall()
    return render_template("attendance_report.html", records=rows, start=start, end=end,
                           selected_status=status, statuses=STATUSES)

@app.route("/attendance/export.csv")
@login_required
def export_csv():
    start,end=request.args.get("start",""),request.args.get("end","")
    if (start and not valid_date(start)) or (end and not valid_date(end)): abort(400)
    sql="""SELECT a.date,s.roll_no,s.name,a.status FROM attendance a
        JOIN students s ON s.id=a.student_id WHERE 1=1"""
    args=[]
    if start: sql+=" AND a.date>=?"; args.append(start)
    if end: sql+=" AND a.date<=?"; args.append(end)
    sql+=" ORDER BY a.date DESC,s.roll_no"
    with db_session() as db: rows=db.execute(sql,args).fetchall()
    out=io.StringIO(); writer=csv.writer(out); writer.writerow(["Date","Roll number","Student","Status"])
    for row in rows:
        writer.writerow([("'" + str(v) if str(v).startswith(("=","+","-","@")) else v) for v in row])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment; filename=attendance-report.csv"})

@app.route("/attendance/<int:record_id>/edit", methods=["GET", "POST"])
@role_required("admin", "teacher")
def edit_attendance(record_id):
    with db_session() as db:
        record=db.execute("""SELECT a.id,a.date,a.status,s.name,s.roll_no FROM attendance a
            JOIN students s ON s.id=a.student_id WHERE a.id=?""", (record_id,)).fetchone()
    if not record: abort(404)
    if request.method == "POST":
        status=request.form.get("status","")
        if status not in STATUSES:
            flash("Choose a valid attendance status.", "error")
        else:
            with db_session() as db:
                db.execute("UPDATE attendance SET status=? WHERE id=?", (status,record_id))
                audit("attendance_updated", f"{record['roll_no']} {record['date']}", db=db)
            flash("Attendance record updated.", "success")
            return redirect(url_for("attendance_report", start=record["date"], end=record["date"]))
    return render_template("edit_attendance.html", record=record, statuses=STATUSES)

@app.route("/attendance/percentage")
@login_required
def attendance_percentage():
    threshold=min(100,max(1,request.args.get("threshold",75,type=int)))
    with db_session() as db:
        rows=db.execute("""SELECT s.id,s.name,s.roll_no,COUNT(a.id) total,
            SUM(a.status='Present') present FROM students s LEFT JOIN attendance a
            ON a.student_id=s.id GROUP BY s.id ORDER BY s.roll_no""").fetchall()
    records=[dict(r, percentage=round(100*r["present"]/r["total"],1) if r["total"] else 0) for r in rows]
    return render_template("attendance_percentage.html", records=records, threshold=threshold)

@app.route("/students/<int:student_id>")
@login_required
def student_attendance(student_id):
    with db_session() as db:
        student=db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
        if not student: abort(404)
        rows=db.execute("SELECT date,status FROM attendance WHERE student_id=? ORDER BY date DESC",
                        (student_id,)).fetchall()
    total=len(rows); present=sum(r["status"]=="Present" for r in rows)
    return render_template("student_attendance.html", student=student, records=rows, total=total,
                           present=present, pct=round(100*present/total,1) if total else 0)

@app.route("/admin/users", methods=["GET", "POST"])
@role_required("admin")
def users():
    if request.method=="POST":
        username=request.form.get("username","").strip(); password=request.form.get("password","")
        if len(username)<3 or len(password)<12: flash("Use a 3+ character username and 12+ character password.", "error")
        else:
            try:
                with db_session() as db:
                    db.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                               (username,generate_password_hash(password),"teacher"))
                    audit("user_created",username,db=db)
                flash("Teacher account created.", "success")
            except sqlite3.IntegrityError: flash("That username is already taken.", "error")
    with db_session() as db: rows=db.execute("SELECT id,username,role,active,created_at FROM users ORDER BY username").fetchall()
    return render_template("users.html", users=rows)

@app.post("/admin/users/<int:user_id>/toggle")
@role_required("admin")
def toggle_user(user_id):
    if str(user_id)==str(current_user.id): flash("You cannot deactivate your own account.", "error")
    else:
        with db_session() as db:
            db.execute("UPDATE users SET active=1-active WHERE id=?", (user_id,))
            audit("user_access_toggled",str(user_id),db=db)
        flash("Account access updated.", "success")
    return redirect(url_for("users"))

@app.route("/admin/audit")
@role_required("admin")
def audit_log():
    with db_session() as db:
        rows=db.execute("""SELECT audit_log.created_at,users.username,audit_log.action,audit_log.details
            FROM audit_log LEFT JOIN users ON users.id=audit_log.user_id
            ORDER BY audit_log.id DESC LIMIT 150""").fetchall()
    return render_template("audit_log.html", records=rows)

if os.environ.get("DEMO_MODE")=="1":
    with db_session() as db:
        if not db.execute("SELECT COUNT(*) FROM students").fetchone()[0]:
            for i in range(1,31):
                db.execute("INSERT INTO students(name,roll_no) VALUES(?,?)",(f"Demo Student {i:02d}",f"DEMO-{i:03d}"))
            for offset in range(28,0,-1):
                d=(date.today()-timedelta(days=offset)).isoformat()
                for i in range(1,31):
                    status="Absent" if (i+offset)%9==0 else ("Late" if (i+offset)%13==0 else "Present")
                    db.execute("INSERT INTO attendance(student_id,date,status) VALUES(?,?,?)",(i,d,status))
        if not db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            db.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                       ("demo",generate_password_hash(os.environ.get("DEMO_PASSWORD","attendance-demo")),"admin"))

if __name__=="__main__": app.run(debug=False)
