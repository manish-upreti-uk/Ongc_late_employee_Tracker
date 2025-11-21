from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import mysql.connector
from mysql.connector import Error
import pandas as pd
from datetime import datetime, time
import os
import json
from datetime import timedelta  # Add this with your other imports
app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# Database configuration
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'employee_portal'
}

def get_db_connection():
    try:
        connection = mysql.connector.connect(**db_config)
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None


#new COde
# Add this to your app.py before the Flask routes

def initialize_database():
    """Initialize database tables if they don't exist"""
    connection = get_db_connection()
    if connection:
        try:
            cursor = connection.cursor()
            
            # Create employees table if not exists
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS employees (
                id INT AUTO_INCREMENT PRIMARY KEY,
                employee_name VARCHAR(255) NOT NULL,
                designation VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """)
            
            # Create attendance table if not exists
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INT AUTO_INCREMENT PRIMARY KEY,
                employee_id INT NOT NULL,
                punching_in TIME NOT NULL,
                date DATE NOT NULL,
                late_by TIME NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (employee_id) REFERENCES employees(id)
            )
            """)
            
            connection.commit()
            cursor.close()
            print("Database tables initialized successfully")
        except Error as e:
            print(f"Error initializing database: {e}")
        finally:
            connection.close()

# Call this function when the app starts
initialize_database()

# Add these new routes to your app.py

@app.route('/late_employees')
def late_employees():
    # Get date range from request or use defaults
    start_date = request.args.get('start_date', default='')
    end_date = request.args.get('end_date', default='')
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        
        # Base query to count late days per employee
        query = """
        SELECT 
            e.id as employee_id,
            e.employee_name,
            e.designation,
            COUNT(a.id) as late_days,
            SEC_TO_TIME(AVG(TIME_TO_SEC(a.late_by))) as avg_late_time
        FROM employees e
        JOIN attendance a ON e.id = a.employee_id
        WHERE a.late_by > '00:00:00'
        """
        
        # Add date filters if provided
        params = []
        if start_date:
            query += " AND a.date >= %s"
            params.append(start_date)
        if end_date:
            query += " AND a.date <= %s"
            params.append(end_date)
            
        query += """
        GROUP BY e.id, e.employee_name, e.designation
        ORDER BY late_days DESC, avg_late_time DESC
        """
        
        cursor.execute(query, params)
        late_employees_data = cursor.fetchall()
        
        # Get date boundaries for the date picker
        cursor.execute("SELECT MIN(date) as min_date, MAX(date) as max_date FROM attendance")
        date_boundaries = cursor.fetchone()
        
        cursor.close()
        connection.close()
        
        return render_template(
            'late_employees.html',
            late_employees=late_employees_data,
            start_date=start_date,
            end_date=end_date,
            min_date=date_boundaries['min_date'] if date_boundaries else None,
            max_date=date_boundaries['max_date'] if date_boundaries else None
        )
    return render_template('late_employees.html', late_employees=[])

@app.route('/late_employees_graph')
def late_employees_graph():
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        
        # Get the limit parameter from request, default to 10
        limit = request.args.get('limit', default=10, type=int)
        
        # Query to get late employees with their late days and total working days
        query = """
        SELECT 
            e.employee_name,
            COUNT(a.id) as late_days,
            (SELECT COUNT(DISTINCT date) FROM attendance) as total_days,
            SEC_TO_TIME(AVG(TIME_TO_SEC(a.late_by))) as avg_late_time
        FROM employees e
        JOIN attendance a ON e.id = a.employee_id
        WHERE a.late_by > '00:00:00'
        GROUP BY e.id, e.employee_name
        ORDER BY late_days DESC
        LIMIT %s
        """
        
        cursor.execute(query, (limit,))
        graph_data = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
        # Prepare data for Chart.js
        labels = [emp['employee_name'] for emp in graph_data]
        late_days = [emp['late_days'] for emp in graph_data]
        total_days = graph_data[0]['total_days'] if graph_data else 1  # Avoid division by zero
        late_percentages = [(days/total_days)*100 for days in late_days]
        avg_late_minutes = [emp['avg_late_time'].total_seconds()/60 if isinstance(emp['avg_late_time'], timedelta) else 0 for emp in graph_data]
        
        return render_template(
            'late_employees_graph.html',
            labels=labels,
            late_days=late_days,
            late_percentages=late_percentages,
            avg_late_minutes=avg_late_minutes,
            total_days=total_days,
            limit=limit,
            has_data=bool(graph_data)
        )
    return render_template('late_employees_graph.html', has_data=False)


#end here




@app.route('/')
def home():
    return render_template('upload.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        flash('No file part')
        return redirect(request.url)
    
    file = request.files['file']
    if file.filename == '':
        flash('No selected file')
        return redirect(request.url)
    
    if file and file.filename.endswith('.xlsx'):
        try:
            # Read Excel file
            df = pd.read_excel(file)
            
            # Connect to database
            connection = get_db_connection()
            if connection:
                cursor = connection.cursor()
                
                # Process each row
                for _, row in df.iterrows():
                    # Check if employee exists, if not create
                    cursor.execute("SELECT id FROM employees WHERE employee_name = %s", (row['Employee Name'],))
                    employee = cursor.fetchone()
                    
                    if not employee:
                        cursor.execute(
                            "INSERT INTO employees (employee_name, designation) VALUES (%s, %s)",
                            (row['Employee Name'], row['Designation'])
                        )
                        employee_id = cursor.lastrowid
                    else:
                        employee_id = employee[0]
                    
                    # Parse date and time
                    in_datetime = datetime.strptime(row['Punching Time'].split('(I);')[0].strip(), '%H:%M:%S %d/%m/%Y')
                    #out_datetime = datetime.strptime(row['Punching Time'].split('(I);')[1].strip(), '%H:%M:%S %d/%m/%Y')
                    
                    # Insert attendance record
                    cursor.execute(
                        "INSERT INTO attendance (employee_id, punching_in , date, late_by) VALUES (%s, %s, %s, %s)",
                        (
                            employee_id,
                            in_datetime.time(),
                            #out_datetime.time(),
                            in_datetime.date(),
                            time.fromisoformat(str(row['Late By']))
                        )
                    )
                
                connection.commit()
                cursor.close()
                connection.close()
                flash('File successfully uploaded and data stored in database')
                return redirect(url_for('view_attendance'))
        
        except Exception as e:
            flash(f'Error processing file: {str(e)}')
            return redirect(request.url)
    
    flash('Invalid file format. Please upload an Excel file (.xlsx)')
    return redirect(request.url)

@app.route('/employees')
def view_employees():
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM employees ORDER BY employee_name")
        employees = cursor.fetchall()
        cursor.close()
        connection.close()
        return render_template('employees.html', employees=employees)
    return render_template('employees.html', employees=[])

@app.route('/attendance')
def view_attendance():
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        query = """
        SELECT a.id, e.employee_name, e.designation, 
               TIME_FORMAT(a.punching_in, '%H:%i:%s') as punching_in, 
               DATE_FORMAT(a.date, '%d/%m/%Y') as date, 
               TIME_FORMAT(a.late_by, '%H:%i:%s') as late_by
        FROM attendance a
        JOIN employees e ON a.employee_id = e.id
        ORDER BY a.date DESC, e.employee_name
        """
        cursor.execute(query)
        attendance = cursor.fetchall()
        cursor.close()
        connection.close()
        return render_template('attendance.html', attendance=attendance)
    return render_template('attendance.html', attendance=[])


#start2june
@app.route('/employee/<employee_id>/late_times')
def employee_late_times(employee_id):
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        
        # Query to get all late times for this employee
        cursor.execute("""
            SELECT 
                STR_TO_DATE(SUBSTRING_INDEX(punching_time, ' ', -1), '%d/%m/%Y') as date,
                late_by
            FROM employees
            WHERE employee_id = %s
            ORDER BY STR_TO_DATE(SUBSTRING_INDEX(punching_time, ' ', -1), '%d/%m/%Y')
        """, (employee_id,))
        
        late_times = cursor.fetchall()
        cursor.close()
        connection.close()
        
        # Process data for chart
        dates = []
        late_minutes = []
        
        for record in late_times:
            if record['date']:  # Ensure date exists
                dates.append(record['date'].strftime('%Y-%m-%d'))
            
            # Convert HH:MM:SS to total minutes late
            if record['late_by']:
                h, m, s = map(int, record['late_by'].split(':'))
                total_minutes = h * 60 + m
                late_minutes.append(total_minutes)
        
        return render_template('employee_late_times.html', 
                            employee_id=employee_id,
                            dates=json.dumps(dates),
                            late_minutes=json.dumps(late_minutes))
    
    flash('Database connection error', 'error')
    return redirect(url_for('view_attendance'))

#end2june



if __name__ == '__main__':
    app.run(debug=True)