# Student Attendance Management System

A web-based Student Attendance Management System developed using **Python, Flask, and SQLite**.

The application allows users to manage student records, mark and update attendance, generate attendance reports, calculate attendance percentages, and monitor attendance through a dashboard.

---

## 🚀 Features

### Student Management
- Add new students
- View all students
- Search students by name or roll number
- Edit student details
- Delete students
- Duplicate roll number validation

### Attendance Management
- Mark students as Present or Absent
- Prevent duplicate attendance for the same student and date
- Filter attendance records by date
- Edit attendance records
- View complete attendance history
- View individual student attendance

### Attendance Analysis
- Calculate individual attendance percentage
- Display total classes attended
- Display total present and absent classes
- View class attendance reports

### Dashboard
- Total number of students
- Total attendance records
- Present count
- Absent count
- Attendance statistics

---

## 🛠️ Technologies Used

- **Python**
- **Flask**
- **SQLite**
- **HTML5**
- **CSS3**
- **Jinja2**
- **Git & GitHub**

---

## 📂 Project Structure

```text
Student Attendance Management System/
│
├── app.py
├── database.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── templates/
│   ├── add_student.html
│   ├── attendance_percentage.html
│   ├── attendance_report.html
│   ├── base.html
│   ├── dashboard.html
│   ├── edit_attendance.html
│   ├── edit_student.html
│   ├── index.html
│   ├── login.html
│   ├── mark_attendance.html
│   ├── student_attendance.html
│   └── students.html
│
└── static/
    └── style.css
```

---

## 📸 Screenshots

### Dashboard

![Dashboard](screenshots/dashboard-student-attendance.png)

### Student Management

![Student Management](screenshots/student-management.png)

### Attendance Percentage

![Attendance Percentage](screenshots/attendance-percentage.png)