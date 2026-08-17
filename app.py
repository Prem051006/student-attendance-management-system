from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from datetime import date
from database import init_db

app = Flask(__name__)
init_db()


# ---------------- HOME ---------------- #

@app.route('/')
def home():
    return render_template('index.html')


# ---------------- LOGIN ---------------- #

@app.route('/login')
def login():
    return render_template('login.html')


# ---------------- ADD STUDENT ---------------- #

@app.route('/add_student', methods=['GET', 'POST'])
def add_student():

    if request.method == 'POST':

        name = request.form.get('name', '').strip()
        roll_no = request.form.get('roll_no', '').strip()

        # Check empty fields
        if not name or not roll_no:
            return """
            <h2>Name and Roll Number are required.</h2>
            <br>
            <a href="/add_student">Go Back</a>
            """

        conn = sqlite3.connect('attendance.db')
        cursor = conn.cursor()

        # Check duplicate roll number
        cursor.execute(
            "SELECT id FROM students WHERE roll_no=?",
            (roll_no,)
        )

        existing_student = cursor.fetchone()

        if existing_student:

            conn.close()

            return """
            <h2>Roll Number Already Exists!</h2>
            <br>
            <a href="/add_student">Go Back</a>
            """

        # Add student
        cursor.execute(
            """
            INSERT INTO students(name, roll_no)
            VALUES (?, ?)
            """,
            (name, roll_no)
        )

        conn.commit()
        conn.close()

        return redirect(url_for('students'))

    return render_template('add_student.html')
# ---------------- VIEW / SEARCH STUDENTS ---------------- #

@app.route('/students')
def students():

    search = request.args.get('search', '').strip()

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    if search:

        cursor.execute("""
            SELECT *
            FROM students
            WHERE name LIKE ?
            OR roll_no LIKE ?
        """,
        (
            '%' + search + '%',
            '%' + search + '%'
        ))

    else:

        cursor.execute("SELECT * FROM students")

    students = cursor.fetchall()

    conn.close()

    return render_template(
        'students.html',
        students=students,
        search=search
    )

# ---------------- STUDENT ATTENDANCE ---------------- #

@app.route('/student_attendance/<int:id>')
def student_attendance(id):

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    # Get student details
    cursor.execute("""
        SELECT id, name, roll_no
        FROM students
        WHERE id=?
    """, (id,))

    student = cursor.fetchone()

    if not student:
        conn.close()
        return "Student not found", 404

    # Get attendance history
    cursor.execute("""
        SELECT date, status
        FROM attendance
        WHERE student_id=?
        ORDER BY date DESC
    """, (id,))

    attendance_records = cursor.fetchall()

    # Calculate attendance
    total_classes = len(attendance_records)

    present_classes = sum(
        1 for record in attendance_records
        if record[1] == 'Present'
    )

    absent_classes = sum(
        1 for record in attendance_records
        if record[1] == 'Absent'
    )

    if total_classes == 0:
        attendance_percentage = 0
    else:
        attendance_percentage = (
            present_classes / total_classes
        ) * 100

    conn.close()

    return render_template(
        'student_attendance.html',
        student=student,
        attendance_records=attendance_records,
        total_classes=total_classes,
        present_classes=present_classes,
        absent_classes=absent_classes,
        attendance_percentage=attendance_percentage
    )


# ---------------- EDIT ATTENDANCE ---------------- #

@app.route('/edit_attendance/<int:id>', methods=['GET', 'POST'])
def edit_attendance(id):

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    if request.method == 'POST':

        status = request.form['status']

        cursor.execute("""
            UPDATE attendance
            SET status=?
            WHERE id=?
        """, (status, id))

        conn.commit()
        conn.close()

        return redirect(url_for('attendance_report'))

    cursor.execute("""
        SELECT
            attendance.id,
            students.name,
            students.roll_no,
            attendance.date,
            attendance.status
        FROM attendance
        JOIN students
        ON attendance.student_id = students.id
        WHERE attendance.id=?
    """, (id,))

    record = cursor.fetchone()

    conn.close()

    if not record:
        return "Attendance record not found", 404

    return render_template(
        'edit_attendance.html',
        record=record
    )

# ---------------- DELETE STUDENT ---------------- #

@app.route('/delete_student/<int:id>')
def delete_student(id):

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM students WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for('students'))


# ---------------- EDIT STUDENT ---------------- #

@app.route('/edit_student/<int:id>', methods=['GET', 'POST'])
def edit_student(id):

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    if request.method == 'POST':

        name = request.form['name']
        roll_no = request.form['roll_no']

        cursor.execute("""
            UPDATE students
            SET name=?,
                roll_no=?
            WHERE id=?
        """,
        (name, roll_no, id))

        conn.commit()
        conn.close()

        return redirect(url_for('students'))

    cursor.execute(
        "SELECT * FROM students WHERE id=?",
        (id,)
    )

    student = cursor.fetchone()

    conn.close()

    return render_template(
        'edit_student.html',
        student=student
    )



# ---------------- MARK ATTENDANCE ---------------- #

@app.route('/mark_attendance')
def mark_attendance():

    selected_date = request.args.get(
        'date',
        str(date.today())
    )

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM students
        ORDER BY roll_no
    """)

    students = cursor.fetchall()

    conn.close()

    return render_template(
        'mark_attendance.html',
        students=students,
        selected_date=selected_date
    )
# ---------------- SAVE BULK ATTENDANCE ---------------- #

@app.route('/save_bulk_attendance', methods=['POST'])
def save_bulk_attendance():

    selected_date = request.form.get('attendance_date')

    if not selected_date:
        selected_date = str(date.today())

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM students")

    students = cursor.fetchall()

    for student in students:

        student_id = student[0]

        status = request.form.get(
            f'status_{student_id}'
        )

        if not status:
            continue

        # Check whether attendance already exists
        cursor.execute("""
            SELECT id
            FROM attendance
            WHERE student_id=?
            AND date=?
        """, (student_id, selected_date))

        existing_record = cursor.fetchone()

        if existing_record:

            # Update existing attendance
            cursor.execute("""
                UPDATE attendance
                SET status=?
                WHERE student_id=?
                AND date=?
            """,
            (
                status,
                student_id,
                selected_date
            ))

        else:

            # Insert new attendance
            cursor.execute("""
                INSERT INTO attendance
                (student_id, date, status)
                VALUES (?, ?, ?)
            """,
            (
                student_id,
                selected_date,
                status
            ))

    conn.commit()
    conn.close()

    return redirect(
        url_for(
            'attendance_report',
            date=selected_date
        )
    )

# ---------------- SAVE ATTENDANCE ---------------- #

@app.route('/save_attendance/<int:student_id>/<status>')
def save_attendance(student_id, status):

    today = str(date.today())

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT *
        FROM attendance
        WHERE student_id=?
        AND date=?
        """,
        (student_id, today)
    )

    record = cursor.fetchone()

    if record:

        conn.close()

        return """
        <h2>Attendance Already Marked For Today!</h2>
        <br>
        <a href="/mark_attendance">
        Back
        </a>
        """

    cursor.execute(
        """
        INSERT INTO attendance
        (student_id, date, status)
        VALUES (?, ?, ?)
        """,
        (student_id, today, status)
    )

    conn.commit()
    conn.close()

    return redirect(url_for('attendance_report'))


# ---------------- ATTENDANCE REPORT ---------------- #

@app.route('/attendance_report')
def attendance_report():

    selected_date = request.args.get('date')

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    if selected_date:

        cursor.execute("""
            SELECT
                students.name,
                students.roll_no,
                attendance.date,
                attendance.status,
                attendance.id

            FROM attendance

            JOIN students
            ON attendance.student_id = students.id

            WHERE attendance.date = ?

            ORDER BY students.roll_no
        """, (selected_date,))

    else:

        cursor.execute("""
            SELECT
                students.name,
                students.roll_no,
                attendance.date,
                attendance.status,
                attendance.id

            FROM attendance

            JOIN students
            ON attendance.student_id = students.id

            ORDER BY attendance.date DESC
        """)

    records = cursor.fetchall()

    conn.close()

    return render_template(
        'attendance_report.html',
        records=records,
        selected_date=selected_date
    )

@app.route('/attendance_percentage')
def attendance_percentage():

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            students.name,
            students.roll_no,
            SUM(CASE
                    WHEN attendance.status='Present'
                    THEN 1
                    ELSE 0
                END) AS present_days,
            COUNT(attendance.id) AS total_days

        FROM students

        LEFT JOIN attendance
        ON students.id = attendance.student_id

        GROUP BY students.id
    """)

    records = cursor.fetchall()

    conn.close()

    return render_template(
        'attendance_percentage.html',
        records=records
    )
# ---------------- DASHBOARD ---------------- #

@app.route('/dashboard')
def dashboard():

    today = str(date.today())

    conn = sqlite3.connect('attendance.db')
    cursor = conn.cursor()

    # Total students
    cursor.execute("""
        SELECT COUNT(*)
        FROM students
    """)

    total_students = cursor.fetchone()[0]

    # Present today
    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance
        WHERE date=?
        AND status='Present'
    """, (today,))

    present_today = cursor.fetchone()[0]

    # Absent today
    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance
        WHERE date=?
        AND status='Absent'
    """, (today,))

    absent_today = cursor.fetchone()[0]

    # Total marked today
    total_marked = present_today + absent_today

    # Students whose attendance is not marked
    not_marked = total_students - total_marked

    # Today's attendance percentage
    if total_students == 0:
        attendance_percentage = 0
    else:
        attendance_percentage = (
        present_today / total_students) * 100

    conn.close()

    return render_template(
        'dashboard.html',
        total_students=total_students,
        present_today=present_today,
        absent_today=absent_today,
        not_marked=not_marked,
        attendance_percentage=attendance_percentage,
        today=today
    )


# ---------------- MAIN ---------------- #

if __name__ == '__main__':
    app.run(debug=True)