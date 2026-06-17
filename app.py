from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_file
import os
import json
import datetime
import io
import pandas as pd
from fpdf import FPDF
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
import db_helper
import face_helper

app = Flask(__name__)
app.config.from_object(Config)

# Ensure face uploads directory exists
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

# Initialize database pool and schema on startup
try:
    db_helper.init_db_pool()
    db_helper.init_db_schema('schema.sql')
except Exception as e:
    print(f"CRITICAL ERROR: Could not connect to MySQL database: {e}")

# ----------------- Decorators / Helper Guards -----------------
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Authentication required. Please sign in.", "error")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'Admin':
            flash("Access denied. Administrator privileges required.", "error")
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# ----------------- Auth Routes -----------------
def _logged_in_user():
    if 'user_id' not in session:
        return None
    return {
        'name': session.get('name'),
        'username': session.get('username'),
        'role': session.get('role'),
    }

@app.route('/')
def index():
    return render_template(
        'login.html',
        logged_in_user=_logged_in_user(),
        active_tab=request.args.get('tab', 'login')
    )

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if 'user_id' in session:
            return redirect(url_for('dashboard'))
        
        role = request.form.get('role')
        username = request.form.get('username')
        password = request.form.get('password')
        
        try:
            users = db_helper.execute_query(
                "SELECT * FROM users WHERE username = %s AND role = %s", 
                (username, role)
            )
            
            if users and check_password_hash(users[0]['password_hash'], password):
                user = users[0]
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']
                session['name'] = user['name']
                
                flash(f"Welcome back, {user['name']}!", "success")
                return redirect(url_for('dashboard'))
            else:
                flash("Invalid username, password, or role selector.", "error")
        except Exception as e:
            flash(f"Database error during login: {str(e)}", "error")
            
    return render_template(
        'login.html',
        logged_in_user=_logged_in_user(),
        active_tab='login'
    )

@app.route('/signup', methods=['POST'])
def signup():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    name = (request.form.get('name') or '').strip()
    username = (request.form.get('username') or '').strip()
    email = (request.form.get('email') or '').strip()
    role = request.form.get('role')
    password = request.form.get('password') or ''
    confirm_password = request.form.get('confirm_password') or ''

    if not name or not username or not email or not role:
        flash("All fields are required to create an account.", "error")
        return redirect(url_for('index', tab='signup'))

    if role not in ('Admin', 'Faculty'):
        flash("Please select a valid access role.", "error")
        return redirect(url_for('index', tab='signup'))

    if len(username) < 3:
        flash("Username must be at least 3 characters.", "error")
        return redirect(url_for('index', tab='signup'))

    if '@' not in email or '.' not in email.split('@')[-1]:
        flash("Please enter a valid email address.", "error")
        return redirect(url_for('index', tab='signup'))

    if len(password) < 6:
        flash("Password must be at least 6 characters.", "error")
        return redirect(url_for('index', tab='signup'))

    if password != confirm_password:
        flash("Passwords do not match.", "error")
        return redirect(url_for('index', tab='signup'))

    try:
        existing_username = db_helper.execute_query(
            "SELECT id FROM users WHERE username = %s", (username,)
        )
        if existing_username:
            flash("That username is already taken. Please choose another or log in.", "error")
            return redirect(url_for('index', tab='signup'))

        existing_email = db_helper.execute_query(
            "SELECT id FROM users WHERE email = %s", (email,)
        )
        if existing_email:
            flash("That email is already registered. Please log in instead.", "error")
            return redirect(url_for('index', tab='signup'))

        password_hash = generate_password_hash(password)
        db_helper.execute_query(
            """INSERT INTO users (username, email, password_hash, role, name)
               VALUES (%s, %s, %s, %s, %s)""",
            (username, email, password_hash, role, name),
            commit=True
        )

        new_user = db_helper.execute_query(
            "SELECT * FROM users WHERE username = %s AND role = %s",
            (username, role)
        )[0]
        session['user_id'] = new_user['id']
        session['username'] = new_user['username']
        session['role'] = new_user['role']
        session['name'] = new_user['name']

        flash(f"Account created successfully. Welcome, {name}!", "success")
        return redirect(url_for('dashboard'))
    except Exception as e:
        flash(f"Could not create account: {str(e)}", "error")
        return redirect(url_for('index', tab='signup'))

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been successfully logged out.", "success")
    return redirect(url_for('login'))

# ----------------- Dashboard Route -----------------
@app.route('/dashboard')
@login_required
def dashboard():
    today_str = datetime.date.today().isoformat()
    
    # 1. Gather statistics cards information
    try:
        students_count = db_helper.execute_query("SELECT COUNT(*) as count FROM students")[0]['count']
        subjects_count = db_helper.execute_query("SELECT COUNT(*) as count FROM subjects")[0]['count']
        faculty_count = db_helper.execute_query("SELECT COUNT(*) as count FROM users WHERE role = 'Faculty'")[0]['count']
        
        # Today's presence rate: (Unique students marked present/late today / Total registered students) * 100
        today_marked = db_helper.execute_query(
            "SELECT COUNT(DISTINCT student_id) as count FROM attendance WHERE date = %s AND status IN ('Present', 'Late')",
            (today_str,)
        )[0]['count']
        
        today_rate = round((today_marked / students_count * 100), 1) if students_count > 0 else 0.0
        
        stats = {
            'total_students': students_count,
            'total_subjects': subjects_count,
            'total_faculty': faculty_count,
            'today_rate': today_rate
        }
        
        # 2. Get Chart Data - Attendance rates by Subject
        subject_rates = db_helper.execute_query("""
            SELECT s.name, s.code,
            COUNT(CASE WHEN a.status IN ('Present', 'Late') THEN 1 END) as present_count,
            COUNT(a.id) as total_records
            FROM subjects s
            LEFT JOIN attendance a ON s.id = a.subject_id
            GROUP BY s.id
        """)
        
        subject_labels = []
        subject_data = []
        for sr in subject_rates:
            rate = (sr['present_count'] / sr['total_records'] * 100) if sr['total_records'] > 0 else 0.0
            subject_labels.append(f"{sr['code']}")
            subject_data.append(round(rate, 1))
            
        # 3. Get Chart Data - Today's status counts
        status_stats = db_helper.execute_query("""
            SELECT 
            SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) as present,
            SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) as late,
            SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) as absent
            FROM attendance WHERE date = %s
        """, (today_str,))
        
        status_counts = [0, 0, 0] # Present, Late, Absent
        if status_stats and status_stats[0]['present'] is not None:
            status_counts = [
                int(status_stats[0]['present']),
                int(status_stats[0]['late']),
                int(status_stats[0]['absent'])
            ]
            
        chart_data = {
            'subject_labels': subject_labels,
            'subject_data': subject_data,
            'status_counts': status_counts
        }
        
        # 4. Fetch 10 most recent logs for display
        recent_logs = db_helper.execute_query("""
            SELECT a.id, a.student_id, a.date, a.time, a.status, a.marked_by,
            s.name as student_name, sub.name as subject_name, sub.code as subject_code
            FROM attendance a
            JOIN students s ON a.student_id = s.id
            JOIN subjects sub ON a.subject_id = sub.id
            ORDER BY a.date DESC, a.time DESC
            LIMIT 10
        """)
        
    except Exception as e:
        flash(f"Error loading dashboard: {str(e)}", "error")
        stats = {'total_students': 0, 'total_subjects': 0, 'total_faculty': 0, 'today_rate': 0.0}
        chart_data = {'subject_labels': [], 'subject_data': [], 'status_counts': [0, 0, 0]}
        recent_logs = []
        
    return render_template('dashboard.html', stats=stats, chart_data=chart_data, recent_logs=recent_logs)

# ----------------- Student Management Routes -----------------
@app.route('/students', methods=['GET'])
@login_required
@admin_required
def manage_students():
    search_term = request.args.get('search', '').strip()
    selected_dept = request.args.get('dept', '').strip()
    selected_sem = request.args.get('sem', '').strip()
    
    query = "SELECT * FROM students WHERE 1=1"
    params = []
    
    if search_term:
        query += " AND (id LIKE %s OR name LIKE %s)"
        params.extend([f"%{search_term}%", f"%{search_term}%"])
        
    if selected_dept:
        query += " AND department = %s"
        params.append(selected_dept)
        
    if selected_sem:
        query += " AND semester = %s"
        params.append(selected_sem)
        
    query += " ORDER BY created_at DESC"
    
    try:
        students = db_helper.execute_query(query, tuple(params))
    except Exception as e:
        flash(f"Error loading students list: {str(e)}", "error")
        students = []
        
    return render_template(
        'students.html', 
        students=students, 
        search_term=search_term, 
        selected_dept=selected_dept, 
        selected_sem=selected_sem
    )

@app.route('/students/register', methods=['GET', 'POST'])
@login_required
@admin_required
def register_student():
    if request.method == 'POST':
        student_id = request.form.get('student_id').strip()
        name = request.form.get('name').strip()
        email = request.form.get('email').strip()
        department = request.form.get('department')
        semester = request.form.get('semester')
        enroll_method = request.form.get('enroll_method')
        
        # Check duplicate student ID
        existing = db_helper.execute_query("SELECT id FROM students WHERE id = %s", (student_id,))
        if existing:
            flash(f"Student ID {student_id} is already registered.", "error")
            return redirect(url_for('register_student'))
            
        # Handle Face Image Capture/Upload
        image_bgr = None
        photo_filename = f"{secure_filename(student_id)}.jpg"
        photo_path = os.path.join(Config.UPLOAD_FOLDER, photo_filename)
        
        if enroll_method == 'webcam':
            base64_str = request.form.get('face_image_base64')
            if not base64_str:
                flash("No camera snapshot received. Please try capturing again.", "error")
                return redirect(url_for('register_student'))
                
            image_bgr = face_helper.decode_base64_image(base64_str)
        else: # File upload source
            file = request.files.get('photo_file')
            if not file or file.filename == '':
                flash("No photo file uploaded.", "error")
                return redirect(url_for('register_student'))
                
            # Read image directly using OpenCV
            filestr = file.read()
            import numpy as np
            import cv2
            nparr = np.frombuffer(filestr, np.uint8)
            image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        # AI Check: Extract encodings
        err_msg, encoding = face_helper.get_face_encoding(image_bgr, student_id)
        if err_msg:
            flash(err_msg, "error")
            return redirect(url_for('register_student'))
            
        # Save image file to disk
        import cv2
        cv2.imwrite(photo_path, image_bgr)
        
        # Save to MySQL database
        try:
            encoding_json = json.dumps(encoding)
            # relative path to match static routing
            rel_photo_path = f"static/uploads/faces/{photo_filename}"
            
            db_helper.execute_query(
                """INSERT INTO students (id, name, email, department, semester, photo_path, face_encoding) 
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (student_id, name, email, department, semester, rel_photo_path, encoding_json),
                commit=True
            )
            flash(f"Student {name} registered and face template enrolled successfully!", "success")
            return redirect(url_for('manage_students'))
        except Exception as e:
            # Cleanup saved photo if database insert fails
            if os.path.exists(photo_path):
                os.remove(photo_path)
            flash(f"Error registering student: {str(e)}", "error")
            
    return render_template('register.html')

@app.route('/api/enroll_face', methods=['POST'])
@login_required
@admin_required
def api_enroll_face():
    req_data = request.get_json()
    if not req_data or not all(k in req_data for k in ('student_id', 'name', 'email', 'department', 'semester', 'image_base64')):
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400
        
    student_id = req_data['student_id'].strip()
    name = req_data['name'].strip()
    email = req_data['email'].strip()
    department = req_data['department']
    semester = req_data['semester']
    base64_str = req_data['image_base64']
    
    # Check duplicate student ID
    existing = db_helper.execute_query("SELECT id FROM students WHERE id = %s", (student_id,))
    if existing:
        return jsonify({'success': False, 'message': f'Student ID {student_id} is already registered.'})
        
    # Check duplicate Email
    existing_email = db_helper.execute_query("SELECT id FROM students WHERE email = %s", (email,))
    if existing_email:
        return jsonify({'success': False, 'message': f'Email {email} is already registered.'})

    image_bgr = face_helper.decode_base64_image(base64_str)
    if image_bgr is None:
        return jsonify({'success': False, 'message': 'Failed to decode image data.'})
        
    # AI Check: Extract encodings
    err_msg, encoding = face_helper.get_face_encoding(image_bgr, student_id)
    if err_msg:
        return jsonify({'success': False, 'message': err_msg})
        
    # Save image file to disk
    photo_filename = f"{secure_filename(student_id)}.jpg"
    photo_path = os.path.join(Config.UPLOAD_FOLDER, photo_filename)
    import cv2
    cv2.imwrite(photo_path, image_bgr)
    
    # Save to MySQL database
    try:
        encoding_json = json.dumps(encoding)
        rel_photo_path = f"static/uploads/faces/{photo_filename}"
        
        db_helper.execute_query(
            """INSERT INTO students (id, name, email, department, semester, photo_path, face_encoding) 
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (student_id, name, email, department, semester, rel_photo_path, encoding_json),
            commit=True
        )
        return jsonify({'success': True, 'message': f'Student {name} registered and face enrolled successfully!'})
    except Exception as e:
        # Cleanup saved photo if database insert fails
        if os.path.exists(photo_path):
            os.remove(photo_path)
        return jsonify({'success': False, 'message': f'Database error: {str(e)}'})

@app.route('/students/delete', methods=['POST'])
@login_required
@admin_required
def delete_student():
    student_id = request.form.get('student_id')
    try:
        # Retrieve photo path first to delete the file
        student = db_helper.execute_query("SELECT photo_path FROM students WHERE id = %s", (student_id,))
        if student:
            # Delete record
            db_helper.execute_query("DELETE FROM students WHERE id = %s", (student_id,), commit=True)
            
            # Delete file on disk
            img_path = student[0]['photo_path']
            if os.path.exists(img_path):
                os.remove(img_path)
                
            flash("Student profile and face registration deleted.", "success")
        else:
            flash("Student not found.", "error")
    except Exception as e:
        flash(f"Failed to delete student: {str(e)}", "error")
        
    return redirect(url_for('manage_students'))

# ----------------- Scanning Routes -----------------
@app.route('/attendance')
@login_required
def attendance_scan():
    # If Admin, fetch all subjects. If Faculty, fetch only subjects assigned to them.
    try:
        if session.get('role') == 'Admin':
            subjects = db_helper.execute_query("SELECT * FROM subjects ORDER BY name ASC")
        else:
            subjects = db_helper.execute_query(
                "SELECT * FROM subjects WHERE faculty_id = %s ORDER BY name ASC",
                (session.get('user_id'),)
            )
    except Exception as e:
        flash(f"Error fetching subjects: {str(e)}", "error")
        subjects = []
        
    return render_template('attendance.html', subjects=subjects, face_rec_available=face_helper.FACE_REC_AVAILABLE)

@app.route('/api/mark_attendance', methods=['POST'])
@login_required
def api_mark_attendance():
    req_data = request.get_json()
    if not req_data or 'image_base64' not in req_data or 'subject_id' not in req_data:
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400
        
    subject_id = req_data['subject_id']
    image_base64 = req_data['image_base64']
    
    # 1. Fetch all registered students face encodings
    try:
        students = db_helper.execute_query("SELECT id, name, face_encoding FROM students")
    except Exception as e:
        return jsonify({'success': False, 'message': f'Database lookup error: {str(e)}'}), 500
        
    if not students:
        return jsonify({'success': True, 'faces': [], 'message': 'No students enrolled in database.'})
        
    # 2. Decode the frame
    image_bgr = face_helper.decode_base64_image(image_base64)
    if image_bgr is None:
        return jsonify({'success': False, 'message': 'Failed to decode image'}), 400
        
    # 3. Match faces
    recognized_faces = face_helper.recognize_faces(image_bgr, students)
    
    today = datetime.date.today().isoformat()
    now_time = datetime.datetime.now().strftime('%H:%M:%S')
    
    # 4. Mark attendance in DB for matched ones
    for face in recognized_faces:
        if face['matched']:
            student_id = face['student_id']
            try:
                # Insert if not already logged for this subject today (to prevent duplicate ticks)
                db_helper.execute_query(
                    """INSERT IGNORE INTO attendance (student_id, subject_id, date, time, status, marked_by) 
                       VALUES (%s, %s, %s, %s, 'Present', 'Face Recognition')""",
                    (student_id, subject_id, today, now_time),
                    commit=True
                )
                face['status'] = 'Present'
            except Exception as e:
                # Log error but don't crash loop
                print(f"Error marking attendance for {student_id}: {e}")
                
    return jsonify({
        'success': True,
        'faces': recognized_faces
    })

@app.route('/api/mark_manual', methods=['POST'])
@login_required
def api_mark_manual():
    req_data = request.get_json()
    if not req_data or 'student_id' not in req_data or 'subject_id' not in req_data or 'status' not in req_data:
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400
        
    student_id = req_data['student_id'].strip()
    subject_id = req_data['subject_id']
    status = req_data['status']
    
    # Validate student ID exists
    student = db_helper.execute_query("SELECT name FROM students WHERE id = %s", (student_id,))
    if not student:
        return jsonify({'success': False, 'message': f'Student ID {student_id} is not registered.'})
        
    today = datetime.date.today().isoformat()
    now_time = datetime.datetime.now().strftime('%H:%M:%S')
    marked_by = f"Manual - {session.get('name')}"
    
    try:
        # Check if attendance is already marked
        existing = db_helper.execute_query(
            "SELECT id FROM attendance WHERE student_id = %s AND subject_id = %s AND date = %s",
            (student_id, subject_id, today)
        )
        
        if existing:
            # Update status
            db_helper.execute_query(
                "UPDATE attendance SET status = %s, time = %s, marked_by = %s WHERE id = %s",
                (status, now_time, marked_by, existing[0]['id']),
                commit=True
            )
            msg = f"Updated status to {status}."
        else:
            # Insert new
            db_helper.execute_query(
                """INSERT INTO attendance (student_id, subject_id, date, time, status, marked_by) 
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (student_id, subject_id, today, now_time, status, marked_by),
                commit=True
            )
            msg = f"Attendance logged as {status}."
            
        return jsonify({
            'success': True,
            'message': f"Success! {student[0]['name']}: {msg}",
            'student_name': student[0]['name']
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'Database error: {str(e)}'}), 500

# ----------------- Reports & Export Routes -----------------
def get_filtered_logs_query(args):
    """Utility helper to build report search query based on URL parameters."""
    query = """
        SELECT a.id, a.student_id, a.date, a.time, a.status, a.marked_by,
        s.name as student_name, s.department, sub.name as subject_name, sub.code as subject_code
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        JOIN subjects sub ON a.subject_id = sub.id
        WHERE 1=1
    """
    params = []
    
    start_date = args.get('start_date', '').strip()
    end_date = args.get('end_date', '').strip()
    student_id = args.get('student_id', '').strip()
    subject_id = args.get('subject_id', '').strip()
    department = args.get('department', '').strip()
    status = args.get('status', '').strip()
    
    if start_date:
        query += " AND a.date >= %s"
        params.append(start_date)
    if end_date:
        query += " AND a.date <= %s"
        params.append(end_date)
    if student_id:
        query += " AND (a.student_id = %s OR s.name LIKE %s)"
        params.extend([student_id, f"%{student_id}%"])
    if subject_id:
        query += " AND a.subject_id = %s"
        params.append(subject_id)
    if department:
        query += " AND s.department = %s"
        params.append(department)
    if status:
        query += " AND a.status = %s"
        params.append(status)
        
    query += " ORDER BY a.date DESC, a.time DESC"
    return query, params

@app.route('/reports')
@login_required
def reports():
    query, params = get_filtered_logs_query(request.args)
    
    try:
        logs = db_helper.execute_query(query, tuple(params))
        
        # Calculate summaries for the UI filters search
        total = len(logs)
        present = sum(1 for log in logs if log['status'] == 'Present')
        late = sum(1 for log in logs if log['status'] == 'Late')
        absent = sum(1 for log in logs if log['status'] == 'Absent')
        
        summary = {'total': total, 'present': present, 'late': late, 'absent': absent}
        
        # Load filter options
        if session.get('role') == 'Admin':
            subjects = db_helper.execute_query("SELECT * FROM subjects ORDER BY name ASC")
        else:
            subjects = db_helper.execute_query(
                "SELECT * FROM subjects WHERE faculty_id = %s ORDER BY name ASC",
                (session.get('user_id'),)
            )
            
    except Exception as e:
        flash(f"Error loading reports database: {str(e)}", "error")
        logs = []
        summary = {'total': 0, 'present': 0, 'late': 0, 'absent': 0}
        subjects = []
        
    # Standardize empty dictionary parameter maps
    filters = {
        'start_date': request.args.get('start_date', ''),
        'end_date': request.args.get('end_date', ''),
        'student_id': request.args.get('student_id', ''),
        'subject_id': request.args.get('subject_id', ''),
        'department': request.args.get('department', ''),
        'status': request.args.get('status', '')
    }
    
    return render_template('reports.html', logs=logs, summary=summary, subjects=subjects, filters=filters)

@app.route('/reports/delete', methods=['POST'])
@login_required
@admin_required
def delete_attendance():
    attendance_id = request.form.get('attendance_id')
    try:
        db_helper.execute_query("DELETE FROM attendance WHERE id = %s", (attendance_id,), commit=True)
        flash("Attendance record successfully removed.", "success")
    except Exception as e:
        flash(f"Failed to remove attendance record: {str(e)}", "error")
    return redirect(url_for('reports', **request.args))

@app.route('/reports/export/excel')
@login_required
def export_excel():
    query, params = get_filtered_logs_query(request.args)
    try:
        logs = db_helper.execute_query(query, tuple(params))
        if not logs:
            flash("No data available to export.", "error")
            return redirect(url_for('reports'))
            
        # Convert list of dicts to DataFrame
        data = []
        for l in logs:
            data.append({
                'Date': l['date'].isoformat() if isinstance(l['date'], datetime.date) else l['date'],
                'Time': str(l['time']),
                'Student ID': l['student_id'],
                'Student Name': l['student_name'],
                'Department': l['department'],
                'Subject': f"{l['subject_name']} ({l['subject_code']})",
                'Status': l['status'],
                'Marked By': l['marked_by']
            })
            
        df = pd.DataFrame(data)
        
        # Save to memory stream
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Attendance Report')
            
        output.seek(0)
        
        filename = f"Attendance_Report_{datetime.date.today().isoformat()}.xlsx"
        return send_file(
            output,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        flash(f"Failed to export excel: {str(e)}", "error")
        return redirect(url_for('reports'))

@app.route('/reports/export/pdf')
@login_required
def export_pdf():
    query, params = get_filtered_logs_query(request.args)
    try:
        logs = db_helper.execute_query(query, tuple(params))
        if not logs:
            flash("No data available to export.", "error")
            return redirect(url_for('reports'))
            
        # Assemble PDF document
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", size=11)
        
        # Title
        pdf.set_font("Helvetica", style="B", size=16)
        pdf.cell(0, 10, "Smart Attendance System - Audit Trail", ln=True, align="C")
        pdf.set_font("Helvetica", size=9)
        pdf.cell(0, 8, f"Exported: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True, align="C")
        pdf.ln(8)
        
        # Statistics Summary Box
        total = len(logs)
        present = sum(1 for log in logs if log['status'] == 'Present')
        late = sum(1 for log in logs if log['status'] == 'Late')
        absent = sum(1 for log in logs if log['status'] == 'Absent')
        pdf.set_font("Helvetica", style="B", size=10)
        pdf.cell(0, 8, f"Summary Metrics - Records: {total} | Present: {present} | Late: {late} | Absent: {absent}", ln=True)
        pdf.ln(4)
        
        # Table Headers
        pdf.set_font("Helvetica", style="B", size=9)
        pdf.set_fill_color(220, 224, 230)
        
        # Define columns: Date(22), Time(18), ID(24), Name(36), Dept(36), Subject(36), Status(18)
        pdf.cell(22, 8, "Date", border=1, fill=True)
        pdf.cell(18, 8, "Time", border=1, fill=True)
        pdf.cell(24, 8, "Student ID", border=1, fill=True)
        pdf.cell(38, 8, "Student Name", border=1, fill=True)
        pdf.cell(38, 8, "Department", border=1, fill=True)
        pdf.cell(34, 8, "Subject", border=1, fill=True)
        pdf.cell(16, 8, "Status", border=1, fill=True, ln=True)
        
        # Rows
        pdf.set_font("Helvetica", size=8)
        for row in logs:
            dt = row['date'].isoformat() if isinstance(row['date'], datetime.date) else row['date']
            tm = str(row['time'])[:5] # HH:MM format
            
            # Shorten labels if they exceed cells
            name = row['student_name'][:20]
            dept = row['department'][:20]
            sub = row['subject_name'][:18]
            
            pdf.cell(22, 8, dt, border=1)
            pdf.cell(18, 8, tm, border=1)
            pdf.cell(24, 8, str(row['student_id']), border=1)
            pdf.cell(38, 8, name, border=1)
            pdf.cell(38, 8, dept, border=1)
            pdf.cell(34, 8, sub, border=1)
            pdf.cell(16, 8, str(row['status']), border=1, ln=True)
            
        # Output PDF memory stream
        pdf_bytes = pdf.output()
        # In fpdf2, .output() returns bytes if no dest filename is specified.
        # Let's wrap bytes in BytesIO
        output = io.BytesIO(pdf_bytes)
        
        filename = f"Attendance_Report_{datetime.date.today().isoformat()}.pdf"
        return send_file(
            output,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        flash(f"Failed to export PDF: {str(e)}", "error")
        return redirect(url_for('reports'))

if __name__ == '__main__':
    # Add dummy subjects on database load if none exist
    try:
        subjects = db_helper.execute_query("SELECT COUNT(*) as count FROM subjects")
        if subjects and subjects[0]['count'] == 0:
            print("No subjects found. Adding dummy subjects...")
            # Assigning to Dr. John Faculty (id: 2)
            db_helper.execute_query(
                "INSERT INTO subjects (code, name, faculty_id) VALUES (%s, %s, %s)",
                ("CSE-301", "Computer Graphics & AI", 2),
                commit=True
            )
            db_helper.execute_query(
                "INSERT INTO subjects (code, name, faculty_id) VALUES (%s, %s, %s)",
                ("CSE-402", "Deep Learning & Neural Networks", 2),
                commit=True
            )
            db_helper.execute_query(
                "INSERT INTO subjects (code, name, faculty_id) VALUES (%s, %s, %s)",
                ("IT-303", "Data Warehousing", 2),
                commit=True
            )
            print("Dummy subjects added.")
    except Exception as e:
        print(f"Error seeding initial subjects: {e}")
        
    app.run(host='0.0.0.0', port=5000, debug=True)
