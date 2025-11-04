from flask import Flask, render_template, request, redirect, session, jsonify, flash, url_for, get_flashed_messages, send_file, abort
from datetime import datetime, time, timedelta, MINYEAR
import mysql.connector
import hashlib
import smtplib
import io, csv, zipfile
import random
import re
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

def get_db_connection():
    return mysql.connector.connect(
        host="127.0.0.1",  
        user="root",
        password="malinz#05",
        database="vetericare_db",
        port=3307
    )

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def _require_admin():
    if 'user_id' not in session or session.get('role') != 'admin':
        return False
    return True


@app.route('/')
def home():
    return 'VeteriCare Home Page'


#login

@app.route('/login', methods=['GET','POST'])
def login():


    if request.method == 'POST':
        email = request.form['email']
        password = hash_password(request.form['password'])

        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("SELECT userId, role FROM login WHERE email = %s AND password = %s",(email,password))
        user = cursor.fetchone()

        cursor.close()
        db.close()


        if user:
            session['user_id'] = user[0]
            session['email'] = email
            session['role'] = user[1]
            if request.method == 'POST':
                flash('Login successful!', 'success')


            if session['role'] == 'pet_owner':
                return redirect('/petowner/home')
            elif session['role'] == 'veterinarian':
                return redirect('/veterinarian/home')
            elif session['role'] == 'staff':
                return redirect('/staff/home')
            elif session['role'] == 'admin':
                return redirect('/admin/home')
            
        else:
            return render_template('login.html', page="auth", error="Invalid username or password")

    return render_template('login.html', page="auth")


# forgot password
@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']

        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM login WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user:
            reset_link = url_for('reset_password', email=email, _external=True)

            # Gmail credentials
            gmail_user = 'vetericarepets@gmail.com'
            gmail_app_password = 'wopitqfybzpdgxbn'

            subject = 'Reset Password - VeteriCare'

            # HTML email body
            body_html = f"""
            <p>Hello,</p>
            <p>Please <a href="{reset_link}">click here to reset your password</a>.</p>
            <p>If you did not request this, please ignore this email.</p>
            <p>Regards,<br>VeteriCare Team</p>
            """

            msg = MIMEMultipart()
            msg['From'] = f'VeteriCare <{gmail_user}>'
            msg['To'] = email
            msg['Subject'] = subject
            msg.attach(MIMEText(body_html, 'html'))

            try:
                server = smtplib.SMTP('smtp.gmail.com', 587)
                server.starttls()
                server.login(gmail_user, gmail_app_password)
                server.sendmail(gmail_user, email, msg.as_string())
                server.quit()
                return render_template('forgot_password.html', page="auth", success="Verification link sent to your email!")
            except Exception as e:
                print("Email sending error:", e)
                return render_template('forgot_password.html', page="auth", error="Failed to send email. Try again later.")

    return render_template('forgot_password.html', page="auth")


#reset password
@app.route('/reset_password', methods=['GET', 'POST'])
def reset_password():
    email = request.args.get('email')
    if not email:
        return redirect('/forgot_password')

    if request.method == 'POST':
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']

        if len(new_password) < 6:
            return render_template('reset_password.html', page="auth", error="Password must be at least 6 characters long.", email=email)
        if new_password != confirm_password:
            return render_template('reset_password.html', page="auth", error="Passwords do not match.", email=email)

        hashed_pw = hash_password(new_password)
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute("UPDATE login SET password = %s WHERE email = %s", (hashed_pw, email))
        db.commit()
        cursor.close()
        db.close()

        flash("Password updated successfully! You can now log in.", "success")
        return redirect('/login')

    return render_template('reset_password.html', page="auth", email=email)

#select role
@app.route('/selectrole')
def select_role():
    return render_template('selectrole.html', page="auth")

#register

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        role = request.args.get('role')
        if not role:
            return redirect('/selectrole')
        return render_template("register.html", page="auth", role=role)

    role = request.form['role']
    name = request.form['name']
    email = request.form['email']
    contact = request.form['contact']
    password = request.form['password']
    confirm_password = request.form['confirm_password']

    ADMIN_SECRET = "Admin@123"

    if password != confirm_password:
        flash("Passwords do not match!", "error")
        return redirect(request.url)

    if role == 'admin':
        admin_key = request.form.get('admin_key')
        if admin_key != ADMIN_SECRET:
            flash("Invalid Admin Access Key!", "error")
            return redirect(request.url)

    hashed_password = hash_password(password)

    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("INSERT INTO login (email, password, role) VALUES (%s, %s, %s)",
                   (email, hashed_password, role))
    user_id = cursor.lastrowid

    if role == 'pet_owner':
        cursor.execute("INSERT INTO petowner (userId,name,email,contact) VALUES (%s, %s, %s, %s)",
                       (user_id, name, email, contact))
    elif role == 'veterinarian':
        specialty = request.form['specialty']
        cursor.execute("INSERT INTO veterinarian (userId,name,email,contact,specialty) VALUES (%s, %s, %s, %s, %s)",
                       (user_id, name, email, contact, specialty))
    elif role == 'staff':
        cursor.execute("INSERT INTO staff (userId,name,email,contact) VALUES (%s, %s, %s, %s)",
                       (user_id, name, email, contact))
    elif role == 'admin':
        cursor.execute("INSERT INTO admin (userId,name,email,contact) VALUES (%s, %s, %s, %s)",
                       (user_id, name, email, contact))

    db.commit()
    cursor.close()
    db.close()

    flash("Registration successful! Please log in.", "success")
    return redirect('/login')

#dashboards
@app.route('/petowner/home')
def petowner_home():
    if 'user_id' not in session or session.get('role') != 'pet_owner':
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("SELECT name FROM petowner WHERE userId = %s", (session['user_id'],))
    name_result = cursor.fetchone()
    cursor.close()
    db.close()

    name = name_result[0] if name_result else 'Pet Owner'

    return render_template('petowner_home.html', page="main", email=session['email'], owner_name=name.title())


@app.route('/petowner/profile', methods=['GET','POST'])
def view_profile():
    if 'user_id' not in session or session['role'] != 'pet_owner':
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT po.name, po.email, po.contact
        FROM petowner po
        JOIN login l ON po.userId = l.userId
        WHERE l.userId = %s
    """, (session['user_id'],))
    
    profile = cursor.fetchone()

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        contact = request.form['contact']

        cursor.execute("""
            UPDATE petowner
            SET name = %s, email = %s, contact = %s
            WHERE userId = %s
        """, (name, email, contact, session['user_id']))

        db.commit()
        cursor.close()
        db.close()

        flash("Profile updated successfully.")
        return redirect(url_for('view_profile'))

    cursor.close()
    db.close()

    return render_template("view_profile.html", profile=profile)

@app.route('/api/get_profile')
def api_get_profile():
    if 'user_id' not in session or session.get('role') != 'pet_owner':
        return jsonify({'error': 'Unauthorized'}), 401

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT name, email, contact FROM petowner WHERE userId = %s", (session['user_id'],))
    profile = cursor.fetchone()

    cursor.close()
    db.close()

    return jsonify(profile)

@app.route('/api/update_profile', methods=['POST'])
def api_update_profile():
    if 'user_id' not in session or session.get('role') != 'pet_owner':
        return jsonify({'success': False}), 401

    name = request.form['name']
    email = request.form['email']
    contact = request.form['contact']

    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("""
        UPDATE petowner
        SET name = %s, email = %s, contact = %s
        WHERE userId = %s
    """, (name, email, contact, session['user_id']))

    cursor.execute("""
        UPDATE login
        SET email=%s
        WHERE userId=%s
    """, (email, session['user_id']))
    
    db.commit()

    cursor.close()
    db.close()

    return jsonify({'success': True})



@app.route('/petowner/pets', methods=['GET', 'POST'])
def manage_pets():
    if 'user_id' not in session or session['role'] != 'pet_owner':
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Get ownerId
    cursor.execute("SELECT ownerId FROM petowner WHERE userId = %s", (session['user_id'],))
    owner = cursor.fetchone()

    if not owner:
        cursor.close()
        db.close()
        return "Pet owner not found"

    owner_id = owner['ownerId']

    if request.method == 'POST':
        action = request.form.get('action')
        pet_id = request.form.get('petId')

        if action == 'update' and pet_id:
            name = request.form['name']
            breed = request.form['breed']
            age = request.form['age']
            gender = request.form['gender']

            cursor.execute("""
                UPDATE pets SET name=%s, breed=%s, age=%s, gender=%s
                WHERE petId=%s AND ownerId=%s
            """, (name, breed, age, gender, pet_id, owner_id))
            flash("Pet details updated successfully!")

        elif action == 'delete' and pet_id:
            cursor.execute("DELETE FROM pets WHERE petId=%s AND ownerId=%s", (pet_id, owner_id))
            flash("Pet removed successfully!")

        elif action == 'add':
            name = request.form['name']
            breed = request.form['breed']
            age = request.form['age']
            gender = request.form['gender']
            
            if not all([name, breed, age, gender]):
                flash("Please fill all fields!")
            else:
                cursor.execute("""
                    INSERT INTO pets (ownerId, name, breed, age, gender)
                    VALUES (%s, %s, %s, %s, %s)
                """, (owner_id, name, breed, age, gender))
                flash("New pet added successfully!")

        db.commit()
        
        cursor.close()
        db.close()
        return redirect(url_for('manage_pets'))

    # Fetch pets
    cursor.execute("SELECT * FROM pets WHERE ownerId = %s", (owner_id,))
    pets = cursor.fetchall()

    print("DEBUG: pets fetched from DB", pets)

    cursor.close()
    db.close()

    return render_template('manage_pets.html', pets=pets)

@app.route('/petowner/pets/update/<int:pet_id>', methods=['POST'])
def update_pet(pet_id):
    if 'user_id' not in session or session['role'] != 'pet_owner':
        return redirect('/login')

    name = request.form['name']
    breed = request.form['breed']
    age = request.form['age']
    gender = request.form['gender']

    db = get_db_connection()
    cursor = db.cursor()

    # Get ownerId
    cursor.execute("SELECT ownerId FROM petowner WHERE userId = %s", (session['user_id'],))
    owner = cursor.fetchone()

    if not owner:
        cursor.close()
        db.close()
        return "Pet owner not found"

    owner_id = owner[0]

    cursor.execute("""
        UPDATE pets SET name=%s, breed=%s, age=%s, gender=%s
        WHERE petId=%s AND ownerId=%s
    """, (name, breed, age, gender, pet_id, owner_id))

    db.commit()
    cursor.close()
    db.close()

    return redirect('/petowner/pets')


# Helper function: Rule-based urgency classifier
def classify_urgency(symptoms):
    if not symptoms:
        return "Routine"
    
    urgent_keywords = [
        "bleed", "injur", "laceration",
        "unconscious", "collapse", "faint", 
        "seizure", "convulsion", "fit", "shaking", "tremor",
        "breath", "choking", "gasp", "pant", "respiratory",
        "fracture", "broken", "limp", "lame", "swollen",
        "poison", "blood",
        "pain", "crying", "whin", "distress",
        "trauma", "accident", "hit", "attack", "bite",
        "allerg", "swelling", "hives", "reaction",
        "urinate", "blockage", "strain"
    ]
    
    symptoms_lower = symptoms.lower()
    
    for word in urgent_keywords:
        # Use regex to find the word as a whole word or part of a word
        if re.search(r'\b' + re.escape(word), symptoms_lower):
            return "Emergency"
    
    return "Routine"

# Updated route
@app.route('/petowner/book', methods=['GET', 'POST'])
def book_appointment():
    if 'email' not in session:
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Fetch logged-in owner's ID
    email = session['email']
    cursor.execute("SELECT ownerId FROM petowner WHERE email = %s", (email,))
    owner = cursor.fetchone()

    if not owner:
        cursor.close()
        db.close()
        flash("Owner not found!", "error")
        return redirect('/petowner/home')

    ownerId = owner['ownerId']

    # Fetch pets belonging to this owner
    cursor.execute("SELECT petId, name FROM pets WHERE ownerId = %s", (ownerId,))
    pets = cursor.fetchall()

    if request.method == 'POST':
        petId = request.form.get('petId')
        purpose = request.form.get('purpose')
        symptoms = request.form.get('symptoms')

        if not petId or not purpose:
            flash("Please fill all required fields.", "error")
            return render_template('book_appointment.html', pets=pets)

        # 1️⃣ Determine urgency
        urgency_level = classify_urgency(symptoms)

        # 2️⃣ Get next available date & time slot
        date_slot, time_slot = get_next_available_slot(db, urgency_level)

        appstatus = "Pending"
        vetId = None

        try:
            cursor.execute("""
                INSERT INTO appointments (purpose, symptoms, urgency_level, appstatus, petId, vetId, ownerId, date, time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (purpose, symptoms, urgency_level, appstatus, petId, vetId, ownerId, date_slot, time_slot))
            db.commit()
            flash(f"Appointment submitted successfully!", "success")
            return redirect('/petowner/home')
        except Exception as e:
            print("Error inserting appointment:", e)
            flash("An error occurred while booking the appointment.", "error")
            db.rollback()

    cursor.close()
    db.close()
    return render_template('book_appointment.html', pets=pets)


@app.route('/petowner/calendar-data')
def calendar_data():
    if 'user_id' not in session or session.get('role') != 'pet_owner':
        return jsonify([])

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Fetch ownerId
    cursor.execute("SELECT ownerId FROM petowner WHERE userId = %s", (session['user_id'],))
    owner = cursor.fetchone()
    if not owner:
        cursor.close()
        db.close()
        return jsonify([])

    owner_id = owner['ownerId']

    # Fetch appointments
    cursor.execute("""
        SELECT a.date, a.time, a.purpose, a.urgency_level, a.appstatus, v.name AS vet_name
        FROM appointments a
        LEFT JOIN veterinarian v ON a.vetId = v.vetId
        WHERE a.ownerId = %s AND a.appstatus != 'Cancelled'
        ORDER BY a.date, a.time
    """, (owner_id,))
    rows = cursor.fetchall()

    events = []
    for row in rows:
        date_str = row['date'].strftime("%Y-%m-%d")
        
        # MySQL TIME might come as datetime.time already
        if isinstance(row['time'], (datetime, timedelta)):
            time_obj = (datetime.min + row['time']).time()
        else:
            time_obj = row['time']

        start_datetime = f"{date_str}T{time_obj.strftime('%H:%M:%S')}"
        time_display = time_obj.strftime("%I:%M %p")
        vet_display = f"Dr. {row['vet_name']}" if row['vet_name'] else "Unassigned"
        status_display = row['appstatus']

        events.append({
            'title': f"{time_display} | {row['purpose']} | Vet: {vet_display} | Status: {status_display}",
            'start': start_datetime,
            'urgency_level': row['urgency_level']
        })

    cursor.close()
    db.close()
    return jsonify(events)

@app.route('/petowner/view-records')
def petowner_view_records():
    if 'user_id' not in session or session.get('role') != 'pet_owner':
        return redirect(url_for('login'))

    user_id = session['user_id']

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Get ownerId corresponding to logged-in user
    cursor.execute("SELECT ownerId FROM petowner WHERE userId = %s", (user_id,))
    owner = cursor.fetchone()
    if not owner:
        cursor.close()
        db.close()
        return render_template('view_health_records.html', pets=[])

    owner_id = owner['ownerId']

    # Fetch pets for that owner
    cursor.execute("SELECT * FROM pets WHERE ownerId = %s", (owner_id,))
    pets = cursor.fetchall()
    cursor.close()
    db.close()

    return render_template('view_health_records.html', pets=pets)


@app.route('/petowner/get-records/<int:pet_id>')
def get_petowner_records(pet_id):
    if 'user_id' not in session or session.get('role') != 'pet_owner':
        return jsonify([])

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT treatment_date, diagnosis, prescription, notes
        FROM treatmentrecord
        WHERE petId = %s
        ORDER BY treatment_date DESC
    """, (pet_id,))
    records = cursor.fetchall()
    cursor.close()
    db.close()
    return jsonify(records)


#vet dashboard

@app.route('/veterinarian/home')
def veterinarian_home():
    if 'user_id' not in session or session.get('role') != 'veterinarian':
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Get vet name
    cursor.execute("SELECT name, vetId FROM veterinarian WHERE userId = %s", (session['user_id'],))
    vet = cursor.fetchone()
    if not vet:
        return "Veterinarian not found."

    vet_name = vet['name']
    vet_id = vet['vetId']
    cursor.close()
    db.close()

    return render_template('veterinarian_home.html', vet_name=vet_name.title(), vet_id=vet_id, page='main')

@app.route('/api/vet/get_profile')
def api_vet_get_profile():
    if 'user_id' not in session or session['role'] != 'veterinarian':
        return jsonify({'error': 'Unauthorized'}), 401

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT name, email, contact, specialty FROM veterinarian WHERE userId = %s", (session['user_id'],))
    profile = cursor.fetchone()
    cursor.close()
    db.close()
    return jsonify(profile)

@app.route('/api/vet/update_profile', methods=['POST'])
def api_vet_update_profile():
    if 'user_id' not in session or session['role'] != 'veterinarian':
        return jsonify({'success': False}), 401

    name = request.form['name']
    email = request.form['email']
    contact = request.form['contact']
    specialty = request.form['specialty']

    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("""
        UPDATE veterinarian
        SET name=%s, email=%s, contact=%s, specialty=%s
        WHERE userId=%s
    """, (name, email, contact, specialty, session['user_id']))

    cursor.execute("""
        UPDATE login
        SET email=%s
        WHERE userId=%s
    """, (email, session['user_id']))

    db.commit()
    cursor.close()
    db.close()
    return jsonify({'success': True})


@app.route('/veterinarian/calendar-data')
def veterinarian_calendar_data():
    if 'user_id' not in session or session.get('role') != 'veterinarian':
        return jsonify([])

    user_id = session['user_id']
    db = get_db_connection()
    cursor = db.cursor()

    # Get vetId
    cursor.execute("SELECT vetId FROM veterinarian WHERE userId = %s", (user_id,))
    vet = cursor.fetchone()
    if not vet:
        cursor.close()
        db.close()
        return jsonify([])

    vet_id = vet[0]

    # Fetch appointments relevant to the vet
    cursor.execute("""
        SELECT a.date, a.time, a.purpose, a.urgency_level, a.appstatus, 
               p.name, p.breed, p.age, p.gender,po.name, po.contact
        FROM appointments a
        JOIN pets p ON a.petId = p.petId
        JOIN petowner po ON a.ownerId = po.ownerId
        WHERE a.vetId = %s AND a.appstatus != 'Cancelled'
    """, (vet_id,))

    rows = cursor.fetchall()
    events = []
    for row in rows:
        date_str = row[0].strftime("%Y-%m-%d")
        time_obj = (datetime.min + row[1]).time()
        time_str = time_obj.strftime("%H:%M:%S")
        time_display = time_obj.strftime("%I:%M %p")

        events.append({
            'title': f"{time_display} | {row[2]}| Pet: {row[5]}",
            'start': f"{date_str}T{time_str}",
            'extendedProps': {
                'urgency': row[3],
                'status': row[4],
                'pet_name': row[5],
                'breed': row[6],
                'age': row[7],
                'gender': row[8],
                'owner': row[9],
                'contact': row[10],
                'date': row[0].strftime("%Y-%m-%d"),
                'time': time_display,
                'purpose': row[2]
            }
        })

    cursor.close()
    db.close()
    return jsonify(events)

@app.route('/veterinarian/profile', methods=['GET', 'POST'])
def veterinarian_profile():
    if 'user_id' not in session or session['role'] != 'veterinarian':
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT name, email, contact, specialty FROM veterinarian WHERE userId = %s", (session['user_id'],))
    profile = cursor.fetchone()

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        contact = request.form['contact']
        specialty = request.form['specialty']

        cursor.execute("""
            UPDATE veterinarian SET name = %s, email = %s, contact = %s, specialty = %s
            WHERE userId = %s
        """, (name, email, contact, specialty, session['user_id']))
        db.commit()
        flash("Profile updated successfully.")

    cursor.close()
    db.close()

    return render_template("vet_profile.html", profile=profile)

# ============================
# VETERINARIAN - MANAGE PET HEALTH RECORDS
# ============================

@app.route('/vet/manage-records')
def manage_health_records():
    if 'user_id' not in session or session.get('role') != 'veterinarian':
        return redirect(url_for('login'))

    user_id = session['user_id']

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Fetch vetId
    cursor.execute("SELECT vetId FROM veterinarian WHERE userId = %s", (user_id,))
    vet = cursor.fetchone()
    if not vet:
        cursor.close()
        db.close()
        return "Veterinarian profile not found", 404

    vet_id = vet['vetId']
    session['vet_id'] = vet_id  # ✅ STORE IN SESSION

    # Fetch all pets for this vet
    query = """
        SELECT DISTINCT p.petId, p.name AS pet_name, p.breed, p.age
        FROM pets p
        INNER JOIN appointments a ON p.petId = a.petId
        WHERE a.vetId = %s
    """
    cursor.execute(query, (vet_id,))
    pets = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template('manage_health_records.html', pets=pets, vet_id=vet_id)

@app.route('/vet/get-records/<int:pet_id>')
def get_pet_records(pet_id):
    if 'user_id' not in session or session.get('role') != 'veterinarian':
        return jsonify([])

    vet_id = session.get('vet_id')  # ✅ now this is set
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT recordId, treatment_date, diagnosis, prescription, notes
        FROM treatmentrecord
        WHERE petId = %s AND vetId = %s
        ORDER BY treatment_date DESC
    """, (pet_id, vet_id))
    records = cursor.fetchall()
    cursor.close()
    db.close()
    return jsonify(records)



@app.route('/vet/add-record', methods=['POST'])
def add_record():
    if 'user_id' not in session or session.get('role') != 'veterinarian':
        return jsonify({'status': 'unauthorized'})

    data = request.json
    pet_id = data.get('petId')
    diagnosis = data.get('diagnosis')
    prescription = data.get('prescription')
    notes = data.get('notes', '')  # ✅ Fix: define notes properly

    # ✅ Ensure vet_id is retrieved from DB
    user_id = session['user_id']
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT vetId FROM veterinarian WHERE userId = %s", (user_id,))
    vet = cursor.fetchone()

    if not vet:
        cursor.close()
        db.close()
        return jsonify({'status': 'error', 'message': 'Vet not found'})

    vet_id = vet['vetId']
    treatment_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO treatmentrecord (petId, vetId, treatment_date, diagnosis, prescription, notes)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (pet_id, vet_id, treatment_date, diagnosis, prescription, notes))
        db.commit()
        return jsonify({'status': 'success'})
    except Exception as e:
        print("Error inserting record:", e)
        return jsonify({'status': 'error', 'message': str(e)})
    finally:
        cursor.close()
        db.close()


@app.route('/vet/delete-record', methods=['POST'])
def delete_record():
    if 'user_id' not in session or session.get('role') != 'veterinarian':
        return jsonify({'status': 'unauthorized'})

    record_id = request.json.get('recordId')

    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("DELETE FROM treatmentrecord WHERE recordId = %s", (record_id,))
    db.commit()
    cursor.close()
    db.close()

    return jsonify({'status': 'deleted'})


@app.route('/staff/home')
def staff_home():
    if 'user_id' not in session or session.get('role') != 'staff':
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("SELECT name FROM staff WHERE userId = %s", (session['user_id'],))
    result = cursor.fetchone()
    staff_name = result[0] if result else "Staff"
    cursor.close()
    db.close()

    return render_template('staff_home.html', staff_name=staff_name.title(), email=session['email'])

@app.route('/staff/calendar-data')
def staff_calendar_data():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify([])

    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("""
        SELECT a.appId, a.date, a.time, a.purpose, a.urgency_level, a.appstatus,
               p.name AS pet_name, po.name AS owner_name, po.contact AS owner_contact,
               v.name AS vet_name
        FROM appointments a
        JOIN pets p ON a.petId = p.petId
        JOIN petowner po ON a.ownerId = po.ownerId
        LEFT JOIN veterinarian v ON a.vetId = v.vetId
        WHERE a.appstatus IN ('Confirmed', 'Completed')
    """)
    rows = cursor.fetchall()

    events = []
    for row in rows:
        app_id, date, time_delta, purpose, urgency, status, pet_name, owner_name, owner_contact, vet_name_raw = row
        time_obj = (datetime.min + time_delta).time()

        vet_display = f"Dr. {vet_name_raw}" if vet_name_raw else "Unassigned"

        events.append({
            'id': app_id,
            'title': f"{time_obj.strftime('%I:%M %p')} | {purpose} | {vet_display} | Pet: {pet_name}",
            'start': f"{date}T{time_obj.strftime('%H:%M:%S')}",
            'extendedProps': {
                'urgency': urgency or "Not specified",
                'status': status or "Not specified",
                'pet_name': pet_name or "Unknown",
                'owner_name': owner_name or "Unknown",
                'owner_contact': owner_contact or "Unknown",
                'vet_name': vet_display,
                'date': date.strftime('%Y-%m-%d'),
                'time': time_obj.strftime('%I:%M %p'),
                'purpose': purpose or "General Checkup"
            }
        })

    cursor.close()
    db.close()
    return jsonify(events)


@app.route('/staff/pending_requests')
def pending_requests():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify([])

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT a.appId, a.purpose, a.urgency_level, p.name AS pet_name
        FROM appointments a
        JOIN pets p ON a.petId = p.petId
        WHERE a.appstatus = 'Pending'
    """)
    results = cursor.fetchall()
    cursor.close()
    db.close()
    return jsonify(results)


@app.route('/api/vets')
def api_vets():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify([])

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT vetId, name FROM veterinarian ORDER BY name")
    vets = cursor.fetchall()
    cursor.close()
    db.close()
    return jsonify(vets)


# Helper function: Find next available appointment slot
def get_next_available_slot(db, urgency):
    cursor = db.cursor(dictionary=True)

    # Clinic working hours
    clinic_start = time(9, 0)
    clinic_end = time(17, 0)
    slot_duration = timedelta(minutes=30)

    today = datetime.today().date()
    if urgency.lower() == "urgent":
        check_date = today
    else:
        # For routine, start looking from tomorrow
        check_date = today + timedelta(days=1)

    while True:
        # Fetch all appointments for the date
        cursor.execute("""
            SELECT date, time 
            FROM appointments 
            WHERE date = %s AND appstatus != 'Cancelled'
        """, (check_date,))
        booked_slots = cursor.fetchall()
        booked_times = [row['time'] for row in booked_slots]

        current_time = datetime.combine(check_date, clinic_start)
        end_time = datetime.combine(check_date, clinic_end)

        while current_time < end_time:
            slot_time = current_time.time()
            if slot_time not in booked_times:
                cursor.close()
                return check_date, slot_time
            current_time += slot_duration

        # If no slot available, go to next day
        check_date += timedelta(days=1)

def send_appointment_email(owner_email, owner_name, pet_name, date, time_val, status, vet_name=None):
    """
    status: 'Confirmed', 'Cancelled', 'Pending', 'Completed', 'Updated'
    vet_name: optional, only if assigned
    """
    gmail_user = 'vetericarepets@gmail.com'
    gmail_app_password = 'wopitqfybzpdgxbn'

    subject = f"Appointment {status} - VeteriCare"
    body_html = f"<p>Dear {owner_name},</p>"

    if status.lower() == 'confirmed':
        body_html += f"<p>Your appointment for <b>{pet_name}</b> has been <b>confirmed</b>.</p>"
        if vet_name:
            body_html += f"<p>Assigned Veterinarian: Dr. {vet_name}<br>"
        body_html += f"Date: {date}<br>Time: {time_val}</p>"

    elif status.lower() == 'pending':
        body_html += f"<p>Your appointment for <b>{pet_name}</b> is currently <b>pending</b>. It will be confirmed soon.</p>"
        if vet_name:
            body_html += f"<p>Assigned Veterinarian: Dr. {vet_name}<br>"
        body_html += f"Date: {date}<br>Time: {time_val}</p>"

    elif status.lower() == 'cancelled':
        body_html += f"<p>Your appointment for <b>{pet_name}</b> has been <b>cancelled</b>.</p>"
        body_html += f"<p>Original Date & Time: {date} {time_val}</p>"

    elif status.lower() == 'completed':
        body_html += f"<p>Thank you! Your appointment for <b>{pet_name}</b> has been marked as <b>completed</b>.</p>"

    elif status.lower() == 'updated':
        body_html += f"<p>Your appointment for <b>{pet_name}</b> has been <b>updated</b>.</p>"
        if vet_name:
            body_html += f"<p>Assigned Veterinarian: Dr. {vet_name}<br>"
        body_html += f"Date: {date}<br>Time: {time_val}</p>"

    body_html += "<p>Thank you for using VeteriCare!</p>"

    # Create message
    msg = MIMEMultipart()
    msg['From'] = f'VeteriCare <{gmail_user}>'
    msg['To'] = owner_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body_html, 'html'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(gmail_user, gmail_app_password)
        server.sendmail(gmail_user, owner_email, msg.as_string())
        server.quit()
    except Exception as e:
        print("Email sending failed:", e)


@app.route('/staff/available_vets', methods=['POST'])
def available_vets():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify([])

    app_id = request.form.get("appId", None)
    date = request.form.get("date")
    time_val = request.form.get("time")

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # --- If date/time not provided, fetch from appointment (edit modal) ---
    current_vet_id = None
    if (not date or not time_val) and app_id:
        cursor.execute("SELECT date, time, vetId FROM appointments WHERE appId=%s", (app_id,))
        row = cursor.fetchone()
        if row:
            date = date or row['date']
            time_val = time_val or row['time']
            current_vet_id = row['vetId']

    # --- Must have date & time to check availability ---
    if not date or not time_val:
        # fallback: return all vets (if assign modal not yet has date/time)
        cursor.execute("SELECT vetId, name FROM veterinarian ORDER BY name")
        vets = cursor.fetchall()
        cursor.close()
        db.close()
        return jsonify(vets)

    # --- Get booked vets at the given date/time (exclude current appointment if editing) ---
    cursor.execute("""
        SELECT vetId FROM appointments
        WHERE date=%s AND time=%s AND appstatus IN ('Confirmed', 'Pending', 'Accepted')
          AND vetId IS NOT NULL
          AND (%s IS NULL OR appId != %s)
    """, (date, time_val, app_id, app_id or 0))
    booked_vets = [r['vetId'] for r in cursor.fetchall()]

    # --- Return available vets, include current vet ---
    cursor.execute("SELECT vetId, name FROM veterinarian ORDER BY name")
    vets = [v for v in cursor.fetchall() if v['vetId'] not in booked_vets or v['vetId'] == current_vet_id]

    cursor.close()
    db.close()
    return jsonify(vets)



@app.route('/staff/assign_confirm', methods=['POST'])
def assign_confirm():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    app_id = request.form.get("appId")

    if not app_id:
        return jsonify({"success": False, "error": "Missing appointment ID"}), 400

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # --- Get appointment details ---
    cursor.execute("SELECT urgency_level FROM appointments WHERE appId=%s", (app_id,))
    appointment = cursor.fetchone()
    if not appointment:
        cursor.close()
        db.close()
        return jsonify({"success": False, "error": "Appointment not found"}), 404

    urgency = appointment['urgency_level']

    # --- Auto-allocate date & time (earliest slot for any available vet) ---
    clinic_start = time(9, 0)
    clinic_end = time(18, 0)
    slot_duration = timedelta(minutes=30)

    now = datetime.now()
    check_date = now.date()

    # Fetch all vets
    cursor.execute("SELECT vetId, name FROM veterinarian")  # Get vet names too
    all_vets = cursor.fetchall()  # Get full vet objects

    slot_assigned = False
    date_str, time_str = None, None
    free_vets = []

    if now.time() >= clinic_end:
        check_date += timedelta(days=1)

    for day_offset in range(0, 7):  # look up to 7 days ahead
        current_date = check_date + timedelta(days=day_offset)
        current_time = datetime.combine(current_date, clinic_start)

        while current_time.time() < clinic_end:
            if current_date == now.date() and current_time <= now:
                current_time += slot_duration
                continue
            date_str = current_date.strftime('%Y-%m-%d')
            time_str = current_time.time().strftime('%H:%M:%S')

            # Check each vet's availability at this time
            cursor.execute("""
                SELECT vetId FROM appointments
                WHERE date=%s AND time=%s AND appstatus='Confirmed'
            """, (date_str, time_str))
            booked_vets = {row["vetId"] for row in cursor.fetchall() if row["vetId"]}

            # Find which vets are free
            free_vets = [vet for vet in all_vets if vet["vetId"] not in booked_vets]

            if free_vets:
                slot_assigned = True
                break

            current_time += slot_duration

        if slot_assigned:
            break

    if not slot_assigned:
        cursor.close()
        db.close()
        return jsonify({"success": False, "error": "No available slots within 7 days"}), 400

    cursor.close()
    db.close()

    # Return available vets with their names for the dropdown
    return jsonify({
        "success": True,
        "appId": app_id,
        "date": date_str,
        "time": time_str,
        "available_vets": free_vets  # This now contains vetId and name
    })

@app.route('/staff/assign_confirm_final', methods=['POST'])
def assign_confirm_final():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    app_id = request.form.get("appId")
    date = request.form.get("date")
    time_val = request.form.get("time")
    vet_id = request.form.get("vetId")

    if not all([app_id, date, time_val, vet_id]):
        return jsonify({"success": False, "error": "Missing required fields"}), 400

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        # 1️⃣ Update the appointment in DB first
        cursor.execute("""
            UPDATE appointments
            SET date = %s, time = %s, vetId = %s, appstatus = 'Confirmed'
            WHERE appId = %s
        """, (date, time_val, vet_id, app_id))
        db.commit()

        # 2️⃣ Get owner's email
        cursor.execute("""
            SELECT po.email, po.name AS owner_name, a.date, a.time 
            FROM appointments a 
            JOIN petowner po ON a.ownerId = po.ownerId
            WHERE a.appId = %s
        """, (app_id,))
        owner = cursor.fetchone()

        # 3️⃣ Send email using the helper
        if owner:
            cursor.execute("""
                SELECT p.name AS pet_name, v.name AS vet_name
                FROM appointments a
                JOIN pets p ON a.petId = p.petId
                LEFT JOIN veterinarian v ON a.vetId = v.vetId
                WHERE a.appId = %s
            """, (app_id,))
            pet_info = cursor.fetchone()
            send_appointment_email(
                owner_email=owner['email'],
                owner_name=owner['owner_name'],
                pet_name=pet_info['pet_name'] if pet_info else "",
                date=owner['date'],
                time_val=owner['time'],
                status='Confirmed',
                vet_name=pet_info['vet_name'] if pet_info else None
            )

        cursor.close()
        db.close()
        return jsonify({"success": True})

    except Exception as e:
        print("Error in assign_confirm_final:", str(e))
        return jsonify({"success": False, "error": str(e)})



@app.route("/staff/update_appointment_status", methods=["POST"])
def update_appointment_status():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify({"success": False, "error": "Unauthorized"})

    app_id = request.form.get("appId")
    status = request.form.get("status")
    vet_name = request.form.get("vetName")
    datetime_str = request.form.get("datetime")

    if not app_id:
        return jsonify({"success": False, "error": "Missing appointment ID"})

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # First, get the current appointment data
        cursor.execute("SELECT date, time, vetId, appstatus FROM appointments WHERE appId = %s", (app_id,))
        current_appointment = cursor.fetchone()
        
        if not current_appointment:
            cursor.close()
            conn.close()
            return jsonify({"success": False, "error": "Appointment not found"})

        # --- Parse the datetime if provided ---
        date_part = None
        time_part = None
        
        if datetime_str and datetime_str.strip():
            try:
                # Support "YYYY-MM-DDTHH:MM" (HTML5 datetime-local) and "YYYY-MM-DD HH:MM"
                if "T" in datetime_str:
                    dt_obj = datetime.strptime(datetime_str, "%Y-%m-%dT%H:%M")
                else:
                    dt_obj = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M")
                
                date_part = dt_obj.strftime("%Y-%m-%d")
                time_part = dt_obj.strftime("%H:%M:%S")
            except Exception as e:
                print("❌ Error parsing datetime_str:", datetime_str, e)
                # If parsing fails, don't update the datetime
                date_part = None
                time_part = None

        # --- Get vetId based on vetName ---
        vet_id = None
        if vet_name and vet_name.lower() != "unassigned":
            cursor.execute("SELECT vetId FROM veterinarian WHERE name = %s", (vet_name,))
            vet = cursor.fetchone()
            if vet:
                vet_id = vet["vetId"]
        elif vet_name and vet_name.lower() == "unassigned":
            vet_id = None

        # --- Build dynamic SQL update ---
        update_fields = []
        params = []

        # Always update status if provided (don't check for changes)
        if status:
            update_fields.append("appstatus = %s")
            params.append(status)

        # Update date/time if parsed successfully
        if date_part is not None and time_part is not None:
            update_fields.append("date = %s")
            params.append(date_part)
            update_fields.append("time = %s")
            params.append(time_part)

        # Update vet if vet_id is determined (even if it's None for unassigned)
        if vet_name is not None:  # This field was in the form
            update_fields.append("vetId = %s")
            params.append(vet_id)

        if not update_fields:
            cursor.close()
            conn.close()
            return jsonify({"success": True, "message": "No changes detected"})

        params.append(app_id)
        sql = f"UPDATE appointments SET {', '.join(update_fields)} WHERE appId = %s"
        cursor.execute(sql, tuple(params))
        conn.commit()

        # --- Send email for any relevant status ---
        cursor.execute("""
            SELECT po.email AS owner_email, po.name AS owner_name, p.name AS pet_name,
                   a.date, a.time, a.appstatus, v.name AS vet_name
            FROM appointments a
            JOIN pets p ON a.petId = p.petId
            JOIN petowner po ON a.ownerId = po.ownerId
            LEFT JOIN veterinarian v ON a.vetId = v.vetId
            WHERE a.appId = %s
        """, (app_id,))
        info = cursor.fetchone()

        if info:
            email_status = (info['appstatus'] or '').strip().lower()
            print("DEBUG EMAIL STATUS:", email_status)

            subject = None
            body_html = None

            if email_status == 'completed':
                subject = "Appointment Completed - VeteriCare"
                body_html = f"""
                    <p>Dear {info['owner_name']},</p>
                    <p>Your appointment for <b>{info['pet_name']}</b> on {info['date']} at {info['time']} has been <b>completed</b>.</p>
                    <p>Thank you for visiting VeteriCare!</p>
                """

            elif email_status == 'cancelled':
                subject = "Appointment Cancelled - VeteriCare"
                body_html = f"""
                    <p>Dear {info['owner_name']},</p>
                    <p>Your appointment for <b>{info['pet_name']}</b> on {info['date']} at {info['time']} has been <b>cancelled</b>.</p>
                    <p>Please contact the clinic if you wish to reschedule.</p>
                """

            elif email_status == 'confirmed':
                subject = "Appointment Confirmed - VeteriCare"
                vet_label = f"Dr. {info['vet_name']}" if info['vet_name'] else "Not Assigned"
                body_html = f"""
                    <p>Dear {info['owner_name']},</p>
                    <p>Your appointment for <b>{info['pet_name']}</b> has been <b>confirmed</b>.</p>
                    <p>Veterinarian: {vet_label}<br>
                       Date: {info['date']}<br>
                       Time: {info['time']}</p>
                    <p>Thank you for using VeteriCare!</p>
                """

            elif email_status == 'pending':
                subject = "Appointment Status Updated - VeteriCare"
                body_html = f"""
                    <p>Dear {info['owner_name']},</p>
                    <p>Your appointment for <b>{info['pet_name']}</b> is currently <b>pending</b> review by our clinic staff.</p>
                    <p>We'll notify you once it's confirmed. Thank you for your patience!</p>
                """

            else:
                subject = "Appointment Updated - VeteriCare"
                vet_label = f"Dr. {info['vet_name']}" if info['vet_name'] else "Not Assigned"
                body_html = f"""
                    <p>Dear {info['owner_name']},</p>
                    <p>Your appointment details for <b>{info['pet_name']}</b> have been updated.</p>
                    <p>Veterinarian: {vet_label}<br>
                       Date: {info['date']}<br>
                       Time: {info['time']}</p>
                    <p>Thank you for using VeteriCare!</p>
                """

            if subject and body_html:
                try:
                    send_email(
                        to_email=info['owner_email'],
                        subject=subject,
                        message=body_html
                    )
                    print("✅ Email sent for status:", email_status)
                except Exception as e:
                    print("❌ Error sending email:", e)
            else:
                print("⚠️ No email content generated for status:", email_status)

        cursor.close()
        conn.close()
        return jsonify({"success": True})

    except Exception as e:
        print("Update error:", e)
        return jsonify({"success": False, "error": str(e)})



@app.route('/api/staff/get_profile')
def api_staff_get_profile():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify({'error': 'Unauthorized'}), 401
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT name, email, contact FROM staff WHERE userId = %s", (session['user_id'],))
    profile = cursor.fetchone()
    cursor.close()
    db.close()
    return jsonify(profile)

@app.route('/api/staff/update_profile', methods=['POST'])
def api_staff_update_profile():
    if 'user_id' not in session or session.get('role') != 'staff':
        return jsonify({'success': False}), 401

    name = request.form['name']
    email = request.form['email']
    contact = request.form['contact']

    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("UPDATE staff SET name=%s, email=%s, contact=%s WHERE userId=%s",
                   (name, email, contact, session['user_id']))
    cursor.execute("UPDATE login SET email=%s WHERE userId=%s",
                   (email, session['user_id']))
    db.commit()
    cursor.close()
    db.close()
    return jsonify({'success': True})


#admin
# ----------------------
# ADMIN DASHBOARD ROUTES
# ----------------------

# Admin home/dashboard
@app.route("/admin/home")
def admin_home():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect("/login")

    admin_id = session['user_id']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Fetch admin name for greeting
    cursor.execute("SELECT name FROM admin WHERE userId = %s", (admin_id,))
    admin = cursor.fetchone()
    admin_name = admin["name"] if admin else "Admin"

    cursor.close()
    conn.close()

    return render_template("admin_home.html", admin_name=admin_name, page="main", email=session['email'])


@app.route("/admin/calendar-data")
def admin_calendar_data():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify([])

    db = get_db_connection()
    cursor = db.cursor()

    # Fetch all appointments with pet and vet info
    cursor.execute("""
        SELECT a.appId, a.date, a.time, a.purpose, a.urgency_level, a.appstatus,
               p.name AS pet_name, 
               po.name AS owner_name, po.contact AS owner_contact,
               v.name AS vet_name
        FROM appointments a
        JOIN pets p ON a.petId = p.petId
        JOIN petowner po ON a.ownerId = po.ownerId
        LEFT JOIN veterinarian v ON a.vetId = v.vetId
        WHERE a.appstatus IN ('Confirmed', 'Completed')
        ORDER BY a.date, a.time
    """)
    rows = cursor.fetchall()
    events = []

    for row in rows:
        app_id, date, time_delta, purpose, urgency, status, pet_name, owner_name, owner_contact, vet_name_raw = row
        # Convert time correctly (matches staff)
        time_obj = (datetime.min + time_delta).time()
        time_str = time_obj.strftime('%H:%M:%S')

        vet_display = f"Dr. {vet_name_raw}" if vet_name_raw else "Unassigned"

        events.append({
            'id': app_id,
            'title': f"Pet: {pet_name} | {time_obj.strftime('%I:%M %p')} | {purpose}",
            'start': f"{date}T{time_str}",
            'extendedProps': {
                'urgency': urgency or "Not specified",
                'status': status or "Not specified",
                'pet_name': pet_name or "Unknown",
                'owner_name': owner_name or "Unknown",
                'owner_contact': owner_contact or "Unknown",
                'vet_name': vet_display,
                'date': date.strftime('%Y-%m-%d'),
                'time': time_obj.strftime('%I:%M %p'),
                'purpose': purpose or "General Checkup"
            }
        })

    cursor.close()
    db.close()
    return jsonify(events)



# Get admin profile (for modal or API)
@app.route("/api/admin/get_profile")
def api_admin_get_profile():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({"success": False})

    admin_id = session['user_id']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT name, email, contact FROM admin WHERE userId = %s", (admin_id,))
    admin = cursor.fetchone()
    cursor.close()
    conn.close()

    if admin:
        return jsonify(admin)
    return jsonify({"success": False})


# Update admin profile
@app.route("/api/admin/update_profile", methods=["POST"])
def api_admin_update_profile():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({"success": False})

    admin_id = session['user_id']
    name = request.form.get("name")
    email = request.form.get("email")
    contact = request.form.get("contact")

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Update admin table
        cursor.execute("""
            UPDATE admin
            SET name=%s, email=%s, contact=%s
            WHERE userId=%s
        """, (name, email, contact, admin_id))

        # Update login table email (optional)
        cursor.execute("""
            UPDATE login
            SET email=%s
            WHERE userId=%s
        """, (email, admin_id))

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})

    except Exception as e:
        print("Error updating admin profile:", e)
        return jsonify({"success": False})


# Placeholder for manage users page
@app.route("/admin/manage_users")
def admin_manage_users():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect("/login")
    return render_template("manage_users.html", page="main")

@app.route("/admin/get_users")
def admin_get_users():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify([])

    search = request.args.get('search', '').strip()
    role = request.args.get('role', 'all')

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = "SELECT l.userId, l.email, l.role, " \
                "COALESCE(po.name, v.name, s.name, a.name) AS name, " \
                "COALESCE(po.contact, v.contact, s.contact, a.contact) AS contact " \
                "FROM login l " \
                "LEFT JOIN petowner po ON l.userId = po.userId " \
                "LEFT JOIN veterinarian v ON l.userId = v.userId " \
                "LEFT JOIN staff s ON l.userId = s.userId " \
                "LEFT JOIN admin a ON l.userId = a.userId WHERE 1=1"
        params = []

        if role != 'all':
            query += " AND l.role = %s"
            params.append(role)

        if search:
            query += " AND (COALESCE(po.name, v.name, s.name, a.name) LIKE %s OR l.email LIKE %s)"
            search_param = f"%{search}%"
            params.extend([search_param, search_param])

        cursor.execute(query, tuple(params))
        users = cursor.fetchall()
        cursor.close()
        conn.close()

        return jsonify(users)

    except Exception as e:
        print("Error fetching users:", e)
        return jsonify([])


# Fetch pets of a specific owner
@app.route("/admin/get_user_pets/<int:user_id>")
def admin_get_user_pets(user_id):
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify([])

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Join pets with petowner table to match login.userId
        cursor.execute("""
            SELECT p.petId, p.name, p.breed, p.age, p.gender
            FROM pets p
            JOIN petowner po ON p.ownerId = po.ownerId
            WHERE po.userId = %s
        """, (user_id,))
        
        pets = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(pets)
    except Exception as e:
        print("Error fetching pets:", e)
        return jsonify([])



@app.route("/admin/delete_user/<int:user_id>", methods=["POST"])
def admin_delete_user(user_id):
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"})

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Delete pets if this user is a pet owner
        cursor.execute("DELETE FROM pets WHERE ownerId = %s", (user_id,))
        # Delete role-specific tables safely
        cursor.execute("DELETE FROM petowner WHERE userId = %s", (user_id,))
        cursor.execute("DELETE FROM veterinarian WHERE userId = %s", (user_id,))
        cursor.execute("DELETE FROM staff WHERE userId = %s", (user_id,))
        cursor.execute("DELETE FROM admin WHERE userId = %s", (user_id,))
        # Delete login entry last
        cursor.execute("DELETE FROM login WHERE userId = %s", (user_id,))

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True, "message": "User deleted successfully."})
    except Exception as e:
        print("Error deleting user:", e)
        return jsonify({"success": False, "message": str(e)})



#manage database
#manage database
@app.route('/admin/manage_database', methods=['GET', 'POST'])
def admin_manage_database():
    if not _require_admin():
        flash("Unauthorized access", "error")
        return redirect(url_for('login'))

    search = request.args.get('search', '').strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Handle POST delete action
        if request.method == 'POST':
            action = request.form.get('action')
            table = request.form.get('table')
            pk = request.form.get('pk')
            record_id = request.form.get('record_id')
            if action == 'delete' and table and pk and record_id:
                cursor.execute(f"DELETE FROM `{table}` WHERE `{pk}`=%s", (record_id,))
                conn.commit()
                flash("Record deleted successfully", "success")
            return redirect(url_for('admin_manage_database'))

        # Fetch all tables
        cursor.execute("SHOW TABLES")
        tables_list = [t[f'Tables_in_vetericare_db'] for t in cursor.fetchall()]

        tables = []
        for table_name in tables_list:
            cursor.execute(f"SHOW COLUMNS FROM `{table_name}`")
            cols_info = cursor.fetchall()
            columns = [c['Field'] for c in cols_info]
            pk = next((c['Field'] for c in cols_info if c['Key']=='PRI'), None)

            query = f"SELECT * FROM `{table_name}`"
            params = []

            if search:
                # Only search in text/char columns
                text_cols = [c['Field'] for c in cols_info if 'char' in c['Type'].lower() or 'text' in c['Type'].lower()]
                if text_cols:
                    query += " WHERE " + " OR ".join([f"`{col}` LIKE %s" for col in text_cols])
                    params = [f"%{search}%"] * len(text_cols)

            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()

            # Only include tables with matching rows if search is applied
            if not search or (search and rows):
                tables.append({
                    'name': table_name,
                    'columns': columns,
                    'rows': rows,
                    'primary_key': pk
                })

        cursor.close()
        conn.close()
        return render_template('manage_database.html', tables=tables, search=search)

    except mysql.connector.Error as err:
        print("Database Error:", err)
        return f"Database error: {err}"


# --- Update Record ---
@app.route("/admin/update_record/<table_name>", methods=["POST"])
def admin_update_record(table_name):
    if not _require_admin():
        return jsonify({"success": False, "message": "unauthorized"}), 401

    payload = request.get_json() or {}
    pk = payload.get("pk")
    pk_value = payload.get("pk_value")
    updates = payload.get("updates")

    if not pk or pk_value is None or not updates:
        return jsonify({"success": False, "message": "bad_request"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        set_clause = ", ".join([f"`{col}`=%s" for col in updates.keys()])
        params = list(updates.values()) + [pk_value]
        sql = f"UPDATE `{table_name}` SET {set_clause} WHERE `{pk}`=%s"
        cursor.execute(sql, tuple(params))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except mysql.connector.Error as err:
        print("Error in update_record:", err)
        return jsonify({"success": False, "message": str(err)}), 500

# --- Delete Record ---
@app.route("/admin/delete_record/<table_name>/<pk_value>", methods=["POST"])
def admin_delete_record(table_name, pk_value):
    if not _require_admin():
        return jsonify({"success": False, "message": "unauthorized"}), 401

    pk = request.args.get("pk")
    if not pk:
        return jsonify({"success": False, "message": "missing_pk_param"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM `{table_name}` WHERE `{pk}`=%s", (pk_value,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except mysql.connector.Error as err:
        print("Error in delete_record:", err)
        return jsonify({"success": False, "message": str(err)}), 500

# --- Backup Single Table ---
@app.route("/admin/backup_table/<table_name>")
def admin_backup_table(table_name):
    if not _require_admin():
        return abort(401)
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM `{table_name}`")
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(columns)
        for row in rows:
            writer.writerow(row)

        mem = io.BytesIO()
        mem.write(output.getvalue().encode('utf-8'))
        mem.seek(0)
        output.close()
        cursor.close()
        conn.close()
        return send_file(mem, mimetype="text/csv", download_name=f"{table_name}_backup.csv", as_attachment=True)
    except mysql.connector.Error as err:
        print("Error in backup_table:", err)
        return abort(500)

# --- Backup All Tables ---
@app.route("/admin/backup_all")
def admin_backup_all():
    if not _require_admin():
        return abort(401)
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        tables = [r[0] for r in cursor.fetchall()]

        mem_zip = io.BytesIO()
        with zipfile.ZipFile(mem_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for table in tables:
                cursor.execute(f"SELECT * FROM `{table}`")
                rows = cursor.fetchall()
                cols = [desc[0] for desc in cursor.description]

                output = io.StringIO()
                writer = csv.writer(output)
                writer.writerow(cols)
                for row in rows:
                    writer.writerow(row)

                zf.writestr(f"{table}.csv", output.getvalue())
                output.close()

        cursor.close()
        conn.close()
        mem_zip.seek(0)
        return send_file(mem_zip, mimetype="application/zip", download_name="database_backup.zip", as_attachment=True)
    except mysql.connector.Error as err:
        print("Error in backup_all:", err)
        return abort(500)
        
#logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == '__main__':
    app.run(debug=True)

