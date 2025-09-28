from flask import Flask, render_template, request, redirect, url_for, flash
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from functools import wraps
from db_connection import get_connection
from datetime import date

app = Flask(__name__)
app.config['SECRET_KEY'] = 'a_very_secret_and_secure_key_that_you_must_change'

bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# --- User Authentication & Role Management ---

class User(UserMixin):
    def __init__(self, id, username, role):
        self.id = id
        self.username = username
        self.role = role

@login_manager.user_loader
def load_user(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT user_id, username, role FROM Users WHERE user_id = %s", (user_id,))
    user_data = cursor.fetchone()
    conn.close()
    if user_data:
        return User(id=user_data['user_id'], username=user_data['username'], role=user_data['role'])
    return None

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role not in allowed_roles:
                flash("You do not have permission to access this page.", "danger")
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# --- Main & Auth Routes ---

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM Users WHERE username = %s", (username,))
        user_data = cursor.fetchone()
        conn.close()
        if user_data and bcrypt.check_password_hash(user_data['password'], password):
            user = User(id=user_data['user_id'], username=user_data['username'], role=user_data['role'])
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Login failed. Check username and password.', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO Users (username, password, role) VALUES (%s, %s, %s)",
                           (username, hashed_password, role))
            conn.commit()
            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception:
            conn.rollback()
            flash('Username already exists.', 'danger')
        finally:
            conn.close()
    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# --- Patient Management Routes ---

@app.route('/patients')
@login_required
@role_required(['Admin', 'Receptionist', 'Doctor'])
def list_patients():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    query = request.args.get('search', '')
    if query:
        search_term = f"%{query}%"
        cursor.execute("SELECT * FROM Patients WHERE patient_name LIKE %s OR contact_info LIKE %s", (search_term, search_term))
    else:
        cursor.execute("SELECT * FROM Patients ORDER BY patient_name")
    patients = cursor.fetchall()
    conn.close()
    return render_template('patients/list_patients.html', patients=patients, search_query=query)

@app.route('/patients/new', methods=['GET', 'POST'])
@login_required
@role_required(['Admin', 'Receptionist'])
def add_patient():
    if request.method == 'POST':
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO Patients (patient_name, date_of_birth, gender, contact_info, medical_history, created_by_user_id)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                request.form['patient_name'], request.form['date_of_birth'], request.form['gender'],
                request.form['contact_info'], request.form['medical_history'], current_user.id
            ))
            conn.commit()
            flash('Patient registered successfully!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Error registering patient: {e}', 'danger')
        finally:
            conn.close()
        return redirect(url_for('list_patients'))
    return render_template('patients/add_patient.html')

@app.route('/patients/<int:patient_id>')
@login_required
@role_required(['Admin', 'Receptionist', 'Doctor'])
def view_patient(patient_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM Patients WHERE patient_id = %s", (patient_id,))
    patient = cursor.fetchone()
    conn.close()
    if not patient:
        flash('Patient not found.', 'danger')
        return redirect(url_for('list_patients'))
    return render_template('patients/view_patient.html', patient=patient)

@app.route('/patients/edit/<int:patient_id>', methods=['GET', 'POST'])
@login_required
@role_required(['Admin', 'Receptionist'])
def edit_patient(patient_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'POST':
        try:
            update_cursor = conn.cursor()
            update_cursor.execute("""
                UPDATE Patients SET
                patient_name = %s, date_of_birth = %s, gender = %s,
                contact_info = %s, medical_history = %s
                WHERE patient_id = %s
            """, (
                request.form['patient_name'], request.form['date_of_birth'], request.form['gender'],
                request.form['contact_info'], request.form['medical_history'], patient_id
            ))
            conn.commit()
            flash('Patient details updated successfully!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Error updating patient: {e}', 'danger')
        finally:
            conn.close()
        return redirect(url_for('view_patient', patient_id=patient_id))
    
    cursor.execute("SELECT * FROM Patients WHERE patient_id = %s", (patient_id,))
    patient = cursor.fetchone()
    conn.close()
    
    if not patient:
        flash('Patient not found.', 'danger')
        return redirect(url_for('list_patients'))
    return render_template('patients/edit_patient.html', patient=patient)

# --- Appointment Management Routes ---

@app.route('/appointments')
@login_required
@role_required(['Admin', 'Receptionist', 'Doctor'])
def list_appointments():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    if current_user.role == 'Doctor':
        cursor.execute("""
            SELECT a.*, p.patient_name, d.doctor_name
            FROM Appointments a
            JOIN Patients p ON a.patient_id = p.patient_id
            JOIN Doctors d ON a.doctor_id = d.doctor_id
            WHERE d.user_id = %s
            ORDER BY a.appointment_date DESC
        """, (current_user.id,))
    else:
        cursor.execute("""
            SELECT a.*, p.patient_name, d.doctor_name
            FROM Appointments a
            JOIN Patients p ON a.patient_id = p.patient_id
            JOIN Doctors d ON a.doctor_id = d.doctor_id
            ORDER BY a.appointment_date DESC
        """)
        
    appointments = cursor.fetchall()
    conn.close()
    return render_template('appointments/list_appointments.html', appointments=appointments)


@app.route('/appointments/new', methods=['GET', 'POST'])
@login_required
@role_required(['Admin', 'Receptionist'])
def new_appointment():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        try:
            insert_cursor = conn.cursor()
            insert_cursor.execute("""
                INSERT INTO Appointments (patient_id, doctor_id, appointment_date, reason, created_by_user_id)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                request.form['patient_id'], request.form['doctor_id'],
                request.form['appointment_date'], request.form['reason'], current_user.id
            ))
            conn.commit()
            flash('Appointment booked successfully!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Error booking appointment: {e}', 'danger')
        finally:
            conn.close()
        return redirect(url_for('list_appointments'))
        
    cursor.execute("SELECT * FROM Patients ORDER BY patient_name")
    patients = cursor.fetchall()
    cursor.execute("SELECT * FROM Doctors ORDER BY doctor_name")
    doctors = cursor.fetchall()
    conn.close()
    return render_template('appointments/new_appointment.html', patients=patients, doctors=doctors)

# --- Admin Routes ---

@app.route('/admin/doctors')
@login_required
@role_required(['Admin'])
def manage_doctors():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT d.*, u.username FROM Doctors d LEFT JOIN Users u ON d.user_id = u.user_id")
    doctors = cursor.fetchall()
    cursor.execute("SELECT * FROM Users WHERE role = 'Doctor' AND user_id NOT IN (SELECT user_id FROM Doctors WHERE user_id IS NOT NULL)")
    unlinked_users = cursor.fetchall()
    conn.close()
    return render_template('admin/manage_doctors.html', doctors=doctors, unlinked_users=unlinked_users)

@app.route('/admin/doctors/add', methods=['POST'])
@login_required
@role_required(['Admin'])
def add_doctor():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Doctors (doctor_name, specialization, user_id) VALUES (%s, %s, %s)",
                       (request.form['doctor_name'], request.form['specialization'], request.form['user_id']))
        conn.commit()
        flash('Doctor profile created and linked successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error creating doctor profile: {e}', 'danger')
    finally:
        conn.close()
    return redirect(url_for('manage_doctors'))

# --- Doctor Routes ---

@app.route('/consultation/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
@role_required(['Doctor'])
def consultation(appointment_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        try:
            # 1. Gather all data from the form
            diagnosis = request.form['diagnosis']
            notes = request.form['notes']
            prescription_details = request.form['prescription_details']
            consultation_fee = float(request.form['consultation_fee'])
            
            item_ids = request.form.getlist('item_id[]')
            quantities = request.form.getlist('quantity[]')
            
            cursor.execute("SELECT patient_id, doctor_id FROM Appointments WHERE appointment_id = %s", (appointment_id,))
            appointment_info = cursor.fetchone()
            patient_id = appointment_info['patient_id']
            doctor_id = appointment_info['doctor_id']

            # 2. Save the Medical Record
            db_cursor = conn.cursor()
            db_cursor.execute("""
                INSERT INTO MedicalRecords (appointment_id, patient_id, doctor_id, visit_date, diagnosis, notes, prescription_details)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (appointment_id, patient_id, doctor_id, date.today(), diagnosis, notes, prescription_details))

            # 3. Calculate Invoice Total and Prepare Items
            pharmacy_total = 0.0  # Initialize as a float
            invoice_items_to_insert = []
            
            if item_ids:
                query_placeholders = ', '.join(['%s'] * len(item_ids))
                cursor.execute(f"SELECT item_id, item_name, price FROM Inventory WHERE item_id IN ({query_placeholders})", tuple(item_ids))
                inventory_lookup = {item['item_id']: {'price': item['price'], 'name': item['item_name']} for item in cursor.fetchall()}

                for i in range(len(item_ids)):
                    item_id = int(item_ids[i])
                    quantity = int(quantities[i])
                    
                    # --- THIS IS THE FIX ---
                    # Convert the Decimal price from the database to a float
                    unit_price = float(inventory_lookup[item_id]['price'])
                    description = inventory_lookup[item_id]['name']
                    
                    pharmacy_total += unit_price * quantity
                    invoice_items_to_insert.append((item_id, description, quantity, unit_price))

            grand_total = consultation_fee + pharmacy_total
            
            # 4. Create the Main Invoice Record
            db_cursor.execute("""
                INSERT INTO Invoices (patient_id, appointment_id, created_by_user_id, issue_date, total_amount, status)
                VALUES (%s, %s, %s, %s, %s, 'Unpaid')
            """, (patient_id, appointment_id, current_user.id, date.today(), grand_total))
            invoice_id = db_cursor.lastrowid
            
            # 5. Add Consultation Fee as an Invoice Item
            db_cursor.execute("""
                INSERT INTO InvoiceItems (invoice_id, description, quantity, unit_price)
                VALUES (%s, 'Doctor Consultation Fee', 1, %s)
            """, (invoice_id, consultation_fee))
            
            # 6. Add all Pharmacy Items to the Invoice
            for item in invoice_items_to_insert:
                db_cursor.execute("""
                    INSERT INTO InvoiceItems (invoice_id, inventory_item_id, description, quantity, unit_price)
                    VALUES (%s, %s, %s, %s, %s)
                """, (invoice_id, item[0], item[1], item[2], item[3]))

            # 7. Update the Appointment Status to 'Completed'
            db_cursor.execute("UPDATE Appointments SET status = 'Completed' WHERE appointment_id = %s", (appointment_id,))
            
            conn.commit()
            flash('Consultation saved and invoice generated successfully!', 'success')
            return redirect(url_for('view_invoice', invoice_id=invoice_id))

        except Exception as e:
            conn.rollback()
            flash(f"An error occurred during invoice creation: {e}", "danger")
            return redirect(url_for('list_appointments'))
        finally:
            conn.close()

    # --- GET Request Logic ---
    cursor.execute("""
        SELECT a.*, p.patient_name, p.date_of_birth, p.medical_history
        FROM Appointments a JOIN Patients p ON a.patient_id = p.patient_id
        WHERE a.appointment_id = %s
    """, (appointment_id,))
    appointment = cursor.fetchone()
    
    age = None
    if appointment and appointment['date_of_birth']:
        today = date.today()
        dob = appointment['date_of_birth']
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    cursor.execute("SELECT item_id, item_name, quantity, price FROM Inventory WHERE quantity > 0")
    pharmacy_items = cursor.fetchall()
    
    conn.close()
    
    return render_template('doctor/consultation.html', appointment=appointment, pharmacy_items=pharmacy_items, age=age)

# --- Invoicing System Routes ---

@app.route('/invoicing')
@login_required
@role_required(['Admin', 'Receptionist'])
def list_invoices():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT i.*, p.patient_name, u.username as created_by
        FROM Invoices i
        JOIN Patients p ON i.patient_id = p.patient_id
        JOIN Users u ON i.created_by_user_id = u.user_id
        ORDER BY i.issue_date DESC
    """)
    invoices = cursor.fetchall()
    conn.close()
    return render_template('invoicing/list_invoices.html', invoices=invoices)
@app.route('/invoicing/new')
@login_required
@role_required(['Admin', 'Receptionist'])
def create_invoice_selector():
    """Page to select a patient to create an invoice for."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    # Find patients with completed but not-yet-invoiced appointments
    cursor.execute("""
        SELECT DISTINCT p.* FROM Patients p
        JOIN Appointments a ON p.patient_id = a.patient_id
        WHERE a.status = 'Completed'
    """)
    patients = cursor.fetchall()
    conn.close()
    return render_template('invoicing/create_invoice_selector.html', patients=patients)

@app.route('/invoicing/<int:invoice_id>')
@login_required
@role_required(['Admin', 'Receptionist', 'Doctor'])
def view_invoice(invoice_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT i.*, p.patient_name, p.contact_info, u.username as created_by
        FROM Invoices i
        JOIN Patients p ON i.patient_id = p.patient_id
        JOIN Users u ON i.created_by_user_id = u.user_id
        WHERE i.invoice_id = %s
    """, (invoice_id,))
    invoice = cursor.fetchone()
    
    cursor.execute("SELECT * FROM InvoiceItems WHERE invoice_id = %s", (invoice_id,))
    items = cursor.fetchall()
    
    conn.close()
    return render_template('invoicing/view_invoice.html', invoice=invoice, items=items)

# --- Pharmacy: Inventory & Supplier Routes ---

@app.route('/inventory')
@login_required
@role_required(['Admin', 'Pharmacist'])
def inventory():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT i.*, s.supplier_name 
        FROM Inventory i 
        LEFT JOIN Supplier s ON i.supplier_id = s.supplier_id
    """)
    inventory_list = cursor.fetchall()
    cursor.execute("SELECT * FROM Supplier")
    suppliers_list = cursor.fetchall()
    conn.close()
    return render_template('pharmacy/inventory.html', inventory=inventory_list, suppliers=suppliers_list)

@app.route('/add_inventory', methods=['POST'])
@login_required
@role_required(['Admin', 'Pharmacist'])
def add_inventory():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO Inventory (item_name, quantity, price, supplier_id)
            VALUES (%s, %s, %s, %s)
        """, (
            request.form['item_name'], request.form['quantity'], 
            request.form['price'], request.form['supplier_id']
        ))
        conn.commit()
        flash('Medicine added successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error adding medicine: {e}', 'danger')
    finally:
        conn.close()
    return redirect(url_for('inventory'))

@app.route('/suppliers')
@login_required
@role_required(['Admin', 'Pharmacist'])
def suppliers():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM Supplier")
    suppliers_list = cursor.fetchall()
    conn.close()
    return render_template('pharmacy/suppliers.html', suppliers=suppliers_list)

@app.route('/add_supplier', methods=['POST'])
@login_required
@role_required(['Admin', 'Pharmacist'])
def add_supplier():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Supplier (supplier_name, contact_info) VALUES (%s, %s)",
                       (request.form['supplier_name'], request.form['contact_info']))
        conn.commit()
        flash('Supplier added successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error adding supplier: {e}', 'danger')
    finally:
        conn.close()
    return redirect(url_for('suppliers'))

@app.route('/delete_supplier/<int:supplier_id>', methods=['POST'])
@login_required
@role_required(['Admin', 'Pharmacist'])
def delete_supplier(supplier_id):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM Inventory WHERE supplier_id = %s LIMIT 1", (supplier_id,))
        if cursor.fetchone():
            flash('Cannot delete this supplier as they are linked to existing inventory items.', 'danger')
            return redirect(url_for('suppliers'))
        
        cursor.execute("DELETE FROM Supplier WHERE supplier_id = %s", (supplier_id,))
        conn.commit()
        flash('Supplier deleted successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error deleting supplier: {e}', 'danger')
    finally:
        conn.close()
    return redirect(url_for('suppliers'))

if __name__ == '__main__':
    app.run(debug=True)