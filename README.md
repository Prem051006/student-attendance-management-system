# Student Attendance Management System

A Flask attendance platform for managing students, taking daily attendance, reviewing trends and exporting reports. It uses Flask-Login, CSRF protection, role-based access and SQLite.

## Features
- Admin and teacher accounts with hashed passwords and role checks
- CSRF-protected forms and secure session cookies
- Student records with search and pagination
- Daily attendance for Present, Absent, Late and Excused
- Date-range reports with CSV export
- Attendance percentage monitoring and low-attendance flags
- Student history, trend dashboard and audit log
- Fictional demo data and health endpoint for hosting

## Run locally
Use Python 3.10+.

1. Create and activate a virtual environment.
2. Install dependencies: `pip install -r requirements.txt`
3. Create the first administrator: `python setup_admin.py`
4. Start the app: `python app.py`
5. Open `http://127.0.0.1:5000`

The local database is not committed to Git. Existing student and attendance records remain on this computer. Never upload real student data to the public repository or demo.

## Deploy on Render
This repository includes `render.yaml`. In Render, create a Blueprint from this repository and deploy the detected service. Demo credentials:

- Username: `demo`
- Password: `attendance-demo`

The public service uses fictional records only and stores its disposable SQLite database under `/tmp`. Demo edits can reset after a restart. Use a persistent managed database, backups, access controls and appropriate privacy measures before any real institutional use.

## Project layout
```
app.py                 Flask routes and security
database.py            SQLite schema and connection helpers
setup_admin.py         Local administrator setup
render.yaml            Render deployment configuration
templates/             Jinja pages
static/style.css       Responsive interface
```

## License
MIT
