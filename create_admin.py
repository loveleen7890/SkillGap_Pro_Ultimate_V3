import getpass
from werkzeug.security import generate_password_hash
from app import db

email = input("Admin email: ").strip().lower()
name = input("Admin name: ").strip()
password = getpass.getpass("Admin password (minimum 12 characters): ")
if len(password) < 12:
    raise SystemExit("Use a password with at least 12 characters.")
with db() as con:
    existing = con.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    if existing:
        con.execute("UPDATE users SET role='admin' WHERE id=?", (existing["id"],))
        print("Existing account promoted to admin.")
    else:
        con.execute("INSERT INTO users(name,email,password,plan,role,created_at) VALUES(?,?,?,?,?,datetime('now'))",
                    (name, email, generate_password_hash(password), "Premium", "admin"))
        print("Admin account created.")
print("You can now log in through the app's Login page.")
