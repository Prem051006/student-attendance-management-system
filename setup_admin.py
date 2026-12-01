import getpass
from werkzeug.security import generate_password_hash
from database import db_session, init_db

init_db()
username=input("Admin username (3+ characters): ").strip()
password=getpass.getpass("Admin password (12+ characters): ")
if len(username)<3 or len(password)<12:
    raise SystemExit("Username or password is too short.")
with db_session() as db:
    if db.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone():
        raise SystemExit("An admin account already exists.")
    db.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
               (username,generate_password_hash(password),"admin"))
print("Admin account created.")
