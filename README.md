# SkillGap Pro — Advanced Skill Gap Analysis Project

A beginner-friendly Flask + SQLite web application for students and job seekers.

## Features
- Registration, login and logout with hashed passwords
- Dashboard with assessment and resume-analysis counts
- Skill self-assessment against selected job roles
- Skill-gap calculation (current level vs required level)
- Resume/CV analyser for PDF, DOCX and TXT files
- Resume keyword matching against a target role
- Practice MCQs with explanations (Free: 4 questions; Premium demo: all questions)
- Free and Premium plan pages
- Activity history for assessments and CV analyses
- Skill report with current-vs-required charts, CSV export and branded PDF download
- Personalized learning roadmap generated from recorded skill gaps, task completion tracking and PDF download
- Role-based administrator dashboard and user plan management
- Responsive Bootstrap interface

## Technology
Python 3.10+, Flask, SQLite, HTML, CSS, Bootstrap.

## Run in Visual Studio Code (Windows)
1. Install Python 3.10 or newer.
2. Extract this ZIP folder.
3. Open the extracted `skill_gap_analysis_advanced` folder in VS Code.
4. Open Terminal → New Terminal.
5. Create a virtual environment:
   ```powershell
   python -m venv .venv
   ```
6. Activate it:
   ```powershell
   .venv\Scripts\activate
   ```
   If PowerShell blocks activation, use Command Prompt terminal and run:
   ```cmd
   .venv\Scripts\activate.bat
   ```
7. Install packages:
   ```powershell
   pip install -r requirements.txt
   ```
8. Start the application:
   ```powershell
   python app.py
   ```
9. Open `http://127.0.0.1:5000` in your browser.
10. Register an account and explore the dashboard.

The SQLite database (`skillgap.db`) is created automatically on first run.

## How to use
1. Register or log in.
2. Open Skill Assessment and select a target role, skill and current level (1–5).
3. Open Results to view the gap between your current and required level.
4. Open Resume Analyser, choose a target role and upload a PDF/DOCX/TXT CV.
5. Open Practice to attempt MCQs and read explanations.
6. Visit Plans to compare Free and Premium demo features.
7. Visit History, Skill Report and Roadmap to review progress.
8. Download the Skill Report or Learning Roadmap as a PDF from their pages.

## Create a separate administrator account
1. Stop the Flask server with `Ctrl+C`.
2. In the activated virtual environment, run `python create_admin.py`.
3. Enter the admin name, email and a strong password (at least 12 characters).
4. Restart the app with `python app.py` and log in using that admin account.
5. The Admin link appears in the navigation only for administrator accounts.

Do not share administrator credentials or use a weak password.

## Skill levels
1 = Beginner, 2 = Basic, 3 = Intermediate, 4 = Advanced, 5 = Expert.
For this project prototype, a required level of 4 is used for skills listed under a role and 2 for other skills. Edit the `ROLES` dictionary and assessment logic in `app.py` to customize this rubric.

## Additional advanced features
- History stores assessment and CV analysis records for the signed-in user.
- Skill report includes a CSV export and interactive charts.
- Roadmap tasks are generated from assessed skill gaps and can be marked complete.
- Admin role is separate from Premium subscription status; create the first admin with `python create_admin.py`.

## Important limitations / production checklist
- Premium upgrade is a **demo switch only**. It does not take payments. For real subscriptions, integrate a payment provider such as Razorpay or Stripe on a server, verify payment webhooks, and never store card details.
- Resume matching is keyword-based, not an AI hiring decision. It can miss synonyms and should not be used to reject candidates automatically.
- Uploaded source files are deleted after text extraction. Extracted resume text is stored in the local SQLite database; use real access controls, encryption, retention rules and a privacy notice before deployment.
- This is a college/demo project. Before public deployment, set a strong `SECRET_KEY`, disable debug mode, add CSRF protection, rate limiting, email verification, secure hosting, backups and tests.
- The included practice bank is a small starter set. Add role-specific questions and validate answers with your instructor or subject expert.

PDF reports are generated locally with ReportLab. Install all dependencies using `python -m pip install -r requirements.txt`.
