# Attendance Portal

Simple Flask-based Attendance Portal for uploading and viewing employee attendance data stored in a MySQL database.

## Features
- Upload Excel (.xlsx) attendance files and persist records to MySQL.
- View employees and attendance records in the web UI.
- Reports for late employees with counts, averages, and charts.
- Per-employee late-time charting endpoint.

## Tech stack
- Python 3.8+
- Flask
- MySQL / MariaDB
- pandas (for reading Excel)
- mysql-connector-python (MySQL driver)
- Chart.js (used in templates for graphs)
- openpyxl (optional, for pandas to read .xlsx)

## Project layout (relevant)
- app.py — main Flask application and database initialization
- templates/ — HTML templates required by the routes:
  - upload.html
  - employees.html
  - attendance.html
  - late_employees.html
  - late_employees_graph.html
  - employee_late_times.html

## Database
The app will attempt to initialize the required tables on startup if they do not exist.

Schema (key fields)
- employees
  - id (INT AUTO_INCREMENT PRIMARY KEY)
  - employee_name (VARCHAR)
  - designation (VARCHAR)
  - created_at (TIMESTAMP)
- attendance
  - id (INT AUTO_INCREMENT PRIMARY KEY)
  - employee_id (INT) — FK -> employees.id
  - punching_in (TIME)
  - date (DATE)
  - late_by (TIME)
  - created_at (TIMESTAMP)

Note: The DB connection is configured in `app.py` via `db_config`. Create the database (example below) and update the credentials before running.

Example SQL to create DB:
```sql
CREATE DATABASE employee_portal CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;