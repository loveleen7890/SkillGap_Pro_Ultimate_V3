import os, re, sqlite3, secrets
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    from reportlab.lib.units import mm
except Exception:
    A4 = colors = getSampleStyleSheet = ParagraphStyle = None
    SimpleDocTemplate = Paragraph = Spacer = Table = TableStyle = PageBreak = mm = None

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None
try:
    from docx import Document
except Exception:
    Document = None

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "skillgap.db")
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

SKILLS = [
    "Python", "Java", "C++", "SQL", "HTML", "CSS", "JavaScript",
    "Data Analysis", "Excel", "Communication", "Problem Solving",
    "Teamwork", "Machine Learning", "Flask", "Git", "Power BI"
]
ROLES = {
    "Python Developer": ["Python", "SQL", "Flask", "Git", "Problem Solving", "Communication"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "SQL", "Git", "Problem Solving"],
    "Data Analyst": ["Python", "SQL", "Excel", "Data Analysis", "Power BI", "Communication"],
    "Java Developer": ["Java", "SQL", "Problem Solving", "Git", "Teamwork"],
    "Machine Learning Intern": ["Python", "SQL", "Data Analysis", "Machine Learning", "Problem Solving"]
}
QUESTION_BANK = [
    ("Python", "What is the difference between a list and a tuple in Python?",
     ["A list is mutable; a tuple is immutable", "A tuple is mutable; a list is immutable", "They are identical", "Neither can store multiple values"], 0,
     "Lists can be changed after creation; tuples cannot."),
    ("Python", "Which keyword defines a function in Python?",
     ["func", "define", "def", "function"], 2, "The def keyword starts a function definition."),
    ("SQL", "Which SQL command retrieves data from a table?",
     ["GET", "SELECT", "OPEN", "FETCH ALL"], 1, "SELECT retrieves rows from one or more tables."),
    ("SQL", "Which clause filters grouped results?",
     ["WHERE", "ORDER BY", "HAVING", "LIMIT"], 2, "HAVING filters groups after GROUP BY."),
    ("HTML", "Which element creates a hyperlink?",
     ["<link>", "<a>", "<href>", "<url>"], 1, "The anchor element <a> creates links."),
    ("JavaScript", "Which keyword declares a block-scoped variable that can be reassigned?",
     ["const", "let", "static", "varname"], 1, "let declares a block-scoped variable."),
    ("Data Analysis", "What is the median?",
     ["Most frequent value", "Middle value in ordered data", "Average of all values", "Largest value"], 1,
     "The median is the middle value after sorting."),
    ("Communication", "What is active listening?",
     ["Waiting to speak", "Listening carefully and confirming understanding", "Interrupting often", "Avoiding questions"], 1,
     "Active listening means paying attention and checking understanding.")
]

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          email TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
          plan TEXT NOT NULL DEFAULT 'Free', created_at TEXT NOT NULL,
          role TEXT NOT NULL DEFAULT 'user'
        );
        CREATE TABLE IF NOT EXISTS assessments(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          role TEXT NOT NULL, skill TEXT NOT NULL, current_level INTEGER NOT NULL,
          required_level INTEGER NOT NULL, created_at TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS resumes(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          filename TEXT NOT NULL, extracted_text TEXT NOT NULL,
          matched_skills TEXT NOT NULL, missing_skills TEXT NOT NULL,
          created_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS roadmap_tasks(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          role TEXT NOT NULL, skill TEXT NOT NULL, step TEXT NOT NULL,
          completed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
          UNIQUE(user_id, role, skill, step),
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)
        # Upgrade existing databases created by the earlier project version.
        columns = [row["name"] for row in con.execute("PRAGMA table_info(users)").fetchall()]
        if "role" not in columns:
            con.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'")
init_db()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def current_user():
    if "user_id" not in session:
        return None
    with db() as con:
        return con.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()

def premium_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user["plan"] != "Premium":
            flash("This feature is available on the Premium demo plan. You can upgrade from the Plans page.", "info")
            return redirect(url_for("plans"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user["role"] != "admin":
            flash("Administrator access is required.", "danger")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text(path, ext):
    if ext == "txt":
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    if ext == "pdf":
        if PdfReader is None:
            raise ValueError("Install dependencies from requirements.txt to read PDF files.")
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if ext == "docx":
        if Document is None:
            raise ValueError("Install dependencies from requirements.txt to read DOCX files.")
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    raise ValueError("Unsupported file format.")

def skill_match(text, skills):
    lower = text.lower()
    found = [s for s in skills if re.search(r"(?<![a-z0-9])" + re.escape(s.lower()) + r"(?![a-z0-9])", lower)]
    missing = [s for s in skills if s not in found]
    return found, missing

@app.context_processor
def inject_user():
    return {"logged_user": current_user(), "all_skills": SKILLS}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email and a password of at least 8 characters.", "danger")
            return render_template("register.html")
        try:
            with db() as con:
                cur = con.execute("INSERT INTO users(name,email,password,created_at) VALUES(?,?,?,?)",
                                  (name, email, generate_password_hash(password), datetime.now().isoformat()))
                session["user_id"] = cur.lastrowid
            return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    with db() as con:
        count = con.execute("SELECT COUNT(*) n FROM assessments WHERE user_id=?", (user["id"],)).fetchone()["n"]
        latest = con.execute("SELECT * FROM assessments WHERE user_id=? ORDER BY id DESC LIMIT 8", (user["id"],)).fetchall()
        resume_count = con.execute("SELECT COUNT(*) n FROM resumes WHERE user_id=?", (user["id"],)).fetchone()["n"]
    return render_template("dashboard.html", user=user, count=count, latest=latest, resume_count=resume_count)

@app.route("/assessment", methods=["GET", "POST"])
@login_required
def assessment():
    if request.method == "POST":
        role = request.form.get("role", "")
        skill = request.form.get("skill", "")
        try:
            level = int(request.form.get("level", "1"))
        except ValueError:
            level = 1
        if role not in ROLES or skill not in SKILLS or not 1 <= level <= 5:
            flash("Please select valid assessment details.", "danger")
        else:
            required = 4 if skill in ROLES[role] else 2
            with db() as con:
                con.execute("""INSERT INTO assessments(user_id,role,skill,current_level,required_level,created_at)
                               VALUES(?,?,?,?,?,?)""",
                            (session["user_id"], role, skill, level, required, datetime.now().isoformat()))
            flash("Assessment saved.", "success")
            return redirect(url_for("results"))
    return render_template("assessment.html", roles=ROLES, skills=SKILLS)

@app.route("/results")
@login_required
def results():
    with db() as con:
        rows = con.execute("SELECT * FROM assessments WHERE user_id=? ORDER BY id DESC",
                           (session["user_id"],)).fetchall()
    gaps = [{"skill": r["skill"], "role": r["role"], "current": r["current_level"],
             "required": r["required_level"], "gap": max(0, r["required_level"]-r["current_level"])} for r in rows]
    return render_template("results.html", gaps=gaps)

@app.route("/resume", methods=["GET", "POST"])
@login_required
def resume():
    result = None
    if request.method == "POST":
        f = request.files.get("resume")
        role = request.form.get("role", "")
        if not f or not f.filename or not allowed_file(f.filename):
            flash("Upload a PDF, DOCX or TXT file (maximum 5 MB).", "danger")
        elif role not in ROLES:
            flash("Choose a valid target role.", "danger")
        else:
            safe_name = secure_filename(f.filename)
            stored_name = secrets.token_hex(8) + "_" + safe_name
            path = os.path.join(UPLOAD_DIR, stored_name)
            f.save(path)
            try:
                text = extract_text(path, safe_name.rsplit(".", 1)[1].lower())
                matched, missing = skill_match(text, ROLES[role])
                with db() as con:
                    con.execute("""INSERT INTO resumes(user_id,filename,extracted_text,matched_skills,missing_skills,created_at)
                                   VALUES(?,?,?,?,?,?)""",
                                (session["user_id"], safe_name, text[:30000], ", ".join(matched),
                                 ", ".join(missing), datetime.now().isoformat()))
                result = {"matched": matched, "missing": missing, "role": role}
            except Exception as e:
                flash(str(e), "danger")
            finally:
                # Remove uploaded source after analysis; only extracted text and result are kept.
                try: os.remove(path)
                except OSError: pass
    return render_template("resume.html", roles=ROLES, result=result)

@app.route("/practice")
@login_required
def practice():
    user = current_user()
    questions = QUESTION_BANK if user["plan"] == "Premium" else QUESTION_BANK[:4]
    return render_template("practice.html", questions=questions, premium=user["plan"] == "Premium")

@app.route("/plans")
def plans():
    return render_template("plans.html")

@app.route("/demo-upgrade", methods=["POST"])
@login_required
def demo_upgrade():
    # Demonstration only: no payment is collected or processed.
    with db() as con:
        con.execute("UPDATE users SET plan='Premium' WHERE id=?", (session["user_id"],))
    flash("Premium demo access enabled. No payment was taken.", "success")
    return redirect(url_for("plans"))

@app.route("/history")
@login_required
def history():
    with db() as con:
        assessments = con.execute(
            "SELECT * FROM assessments WHERE user_id=? ORDER BY id DESC",
            (session["user_id"],)).fetchall()
        resumes = con.execute(
            "SELECT id,filename,matched_skills,missing_skills,created_at FROM resumes WHERE user_id=? ORDER BY id DESC",
            (session["user_id"],)).fetchall()
    return render_template("history.html", assessments=assessments, resumes=resumes)


def build_pdf(title, subtitle, table_rows, filename):
    """Create a simple branded PDF report in memory."""
    if SimpleDocTemplate is None:
        raise RuntimeError("PDF export package is missing. Run: python -m pip install reportlab")
    import io
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
                            topMargin=18*mm, bottomMargin=18*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="BrandTitle", parent=styles["Title"], textColor=colors.HexColor("#233876"),
                              fontSize=23, leading=28, spaceAfter=8))
    styles.add(ParagraphStyle(name="Subtle", parent=styles["Normal"], textColor=colors.HexColor("#64748b"),
                              fontSize=9, leading=13))
    story = [Paragraph("SKILLGAP PRO", styles["Heading2"]), Paragraph(title, styles["BrandTitle"]),
             Paragraph(subtitle, styles["Subtle"]), Spacer(1, 10*mm)]
    table = Table(table_rows, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#243b80")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("LEADING", (0,0), (-1,-1), 11),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#d8deeb")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f2f5fb")]),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    story.append(table)
    story += [Spacer(1, 8*mm), Paragraph("Generated by SkillGap Pro. Use this report as a learning guide, not as a hiring decision.", styles["Subtle"])]
    doc.build(story)
    from flask import make_response
    response = make_response(buffer.getvalue())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response

@app.route("/report")
@login_required
def report():
    with db() as con:
        rows = con.execute(
            """SELECT skill, MAX(required_level) required,
                      MAX(current_level) current_level,
                      MAX(required_level-current_level) gap
               FROM assessments WHERE user_id=? GROUP BY skill ORDER BY gap DESC, skill""",
            (session["user_id"],)).fetchall()
    labels = [r["skill"] for r in rows]
    current = [r["current_level"] for r in rows]
    required = [r["required"] for r in rows]
    gaps = [max(0, r["gap"]) for r in rows]
    return render_template("report.html", rows=rows, labels=labels,
                           current=current, required=required, gaps=gaps)

@app.route("/report.csv")
@login_required
def report_csv():
    import csv, io
    from flask import make_response
    with db() as con:
        rows = con.execute(
            "SELECT role,skill,current_level,required_level,MAX(0,required_level-current_level) gap,created_at FROM assessments WHERE user_id=? ORDER BY id DESC",
            (session["user_id"],)).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Role", "Skill", "Current Level", "Required Level", "Gap", "Date"])
    for r in rows:
        writer.writerow([r["role"], r["skill"], r["current_level"], r["required_level"], r["gap"], r["created_at"]])
    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=skill_gap_report.csv"
    response.headers["Content-Type"] = "text/csv"
    return response


@app.route("/report.pdf")
@login_required
def report_pdf():
    with db() as con:
        rows = con.execute(
            """SELECT skill, MAX(required_level) required,
                      MAX(current_level) current_level,
                      MAX(required_level-current_level) gap
               FROM assessments WHERE user_id=? GROUP BY skill ORDER BY gap DESC, skill""",
            (session["user_id"],)).fetchall()
    table_rows = [["Skill", "Current", "Required", "Gap", "Priority"]]
    for row in rows:
        gap = max(0, row["gap"])
        priority = "High" if gap >= 2 else ("Medium" if gap == 1 else "On track")
        table_rows.append([row["skill"], f'{row["current_level"]}/5', f'{row["required"]}/5', str(gap), priority])
    if len(table_rows) == 1:
        table_rows.append(["No assessments yet", "-", "-", "-", "-"])
    return build_pdf("Personal Skill Gap Report", f"Created: {datetime.now().strftime('%d %B %Y')}", table_rows,
                     "skillgap_skill_report.pdf")

@app.route("/roadmap", methods=["GET", "POST"])
@login_required
def roadmap():
    user_id = session["user_id"]
    if request.method == "POST":
        task_id = request.form.get("task_id", type=int)
        with db() as con:
            task = con.execute("SELECT completed FROM roadmap_tasks WHERE id=? AND user_id=?",
                               (task_id, user_id)).fetchone()
            if task:
                con.execute("UPDATE roadmap_tasks SET completed=? WHERE id=? AND user_id=?",
                            (0 if task["completed"] else 1, task_id, user_id))
        return redirect(url_for("roadmap"))
    with db() as con:
        assessed = con.execute(
            """SELECT role, skill, MAX(required_level) required,
                      MAX(current_level) current_level
               FROM assessments WHERE user_id=? GROUP BY role,skill
               ORDER BY required-current_level DESC""", (user_id,)).fetchall()
        for item in assessed:
            if item["required"] <= item["current_level"]:
                continue
            skill = item["skill"]
            steps = [
                f"Review the fundamentals of {skill} and write concise notes",
                f"Complete a guided beginner-to-intermediate {skill} exercise",
                f"Build a small practical project using {skill}",
                f"Practise role-based questions and document what you learned"
            ]
            for step in steps:
                con.execute("""INSERT OR IGNORE INTO roadmap_tasks
                    (user_id,role,skill,step,created_at) VALUES(?,?,?,?,?)""",
                    (user_id, item["role"], skill, step, datetime.now().isoformat()))
        tasks = con.execute(
            "SELECT * FROM roadmap_tasks WHERE user_id=? ORDER BY completed, skill, id",
            (user_id,)).fetchall()
    completed = sum(t["completed"] for t in tasks)
    progress = round((completed / len(tasks)) * 100) if tasks else 0
    return render_template("roadmap.html", tasks=tasks, completed=completed,
                           total=len(tasks), progress=progress)


@app.route("/roadmap.pdf")
@login_required
def roadmap_pdf():
    with db() as con:
        tasks = con.execute(
            "SELECT role,skill,step,completed FROM roadmap_tasks WHERE user_id=? ORDER BY role,skill,id",
            (session["user_id"],)).fetchall()
    table_rows = [["Role", "Skill", "Learning action", "Status"]]
    for task in tasks:
        table_rows.append([task["role"], task["skill"], task["step"], "Completed" if task["completed"] else "To do"])
    if len(table_rows) == 1:
        table_rows.append(["-", "-", "No roadmap tasks yet. Complete a skill assessment first.", "-"])
    return build_pdf("Personal Learning Roadmap", f"Created: {datetime.now().strftime('%d %B %Y')}", table_rows,
                     "skillgap_learning_roadmap.pdf")

@app.route("/admin")
@login_required
@admin_required
def admin():
    with db() as con:
        users = con.execute("SELECT id,name,email,plan,role,created_at FROM users ORDER BY id DESC").fetchall()
        assessment_count = con.execute("SELECT COUNT(*) n FROM assessments").fetchone()["n"]
        resume_count = con.execute("SELECT COUNT(*) n FROM resumes").fetchone()["n"]
    return render_template("admin.html", users=users, assessment_count=assessment_count,
                           resume_count=resume_count)

@app.route("/admin/user/<int:user_id>/plan", methods=["POST"])
@login_required
@admin_required
def admin_set_plan(user_id):
    plan = request.form.get("plan")
    if plan not in ("Free", "Premium"):
        flash("Invalid plan.", "danger")
    else:
        with db() as con:
            con.execute("UPDATE users SET plan=? WHERE id=?", (plan, user_id))
        flash("User plan updated.", "success")
    return redirect(url_for("admin"))

@app.errorhandler(413)
def too_large(_):
    flash("File is too large. Maximum upload size is 5 MB.", "danger")
    return redirect(url_for("resume"))

if __name__ == "__main__":
    app.run(debug=True)
