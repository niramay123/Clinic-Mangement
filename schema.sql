-- Drop the database if it exists to start fresh, then create and use it.
DROP DATABASE IF EXISTS clinicwell_db;
CREATE DATABASE clinicwell_db;
USE clinicwell_db;

-- ----------------------------
-- AUTHENTICATION & USERS
-- ----------------------------
CREATE TABLE Users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    role ENUM('Admin', 'Doctor', 'Receptionist', 'Pharmacist') NOT NULL
);

-- ----------------------------
-- CLINICAL MANAGEMENT
-- ----------------------------
CREATE TABLE Doctors (
    doctor_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNIQUE, -- Link to a user account for login
    doctor_name VARCHAR(100) NOT NULL,
    specialization VARCHAR(100),
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE SET NULL
);

CREATE TABLE Patients (
    patient_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_name VARCHAR(100) NOT NULL,
    date_of_birth DATE,
    gender ENUM('Male', 'Female', 'Other'),
    contact_info VARCHAR(100),
    medical_history TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by_user_id INT,
    FOREIGN KEY (created_by_user_id) REFERENCES Users(user_id)
);

CREATE TABLE Appointments (
    appointment_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_id INT,
    doctor_id INT,
    appointment_date DATETIME NOT NULL,
    reason TEXT,
    status ENUM('Scheduled', 'Completed', 'Cancelled', 'Invoiced') DEFAULT 'Scheduled',
    consultation_fee DECIMAL(10, 2) DEFAULT 100.00,
    created_by_user_id INT,
    FOREIGN KEY (patient_id) REFERENCES Patients(patient_id),
    FOREIGN KEY (doctor_id) REFERENCES Doctors(doctor_id),
    FOREIGN KEY (created_by_user_id) REFERENCES Users(user_id)
);

CREATE TABLE MedicalRecords (
    record_id INT AUTO_INCREMENT PRIMARY KEY,
    appointment_id INT UNIQUE,
    patient_id INT,
    doctor_id INT,
    visit_date DATE NOT NULL,
    diagnosis TEXT NOT NULL,
    notes TEXT,
    prescription_details TEXT,
    FOREIGN KEY (appointment_id) REFERENCES Appointments(appointment_id),
    FOREIGN KEY (patient_id) REFERENCES Patients(patient_id),
    FOREIGN KEY (doctor_id) REFERENCES Doctors(doctor_id)
);

-- ----------------------------
-- INVOICING SYSTEM
-- ----------------------------
CREATE TABLE Invoices (
    invoice_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_id INT,
    appointment_id INT,
    created_by_user_id INT,
    issue_date DATE NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    status ENUM('Paid', 'Unpaid') DEFAULT 'Unpaid',
    FOREIGN KEY (patient_id) REFERENCES Patients(patient_id),
    FOREIGN KEY (appointment_id) REFERENCES Appointments(appointment_id),
    FOREIGN KEY (created_by_user_id) REFERENCES Users(user_id)
);

CREATE TABLE InvoiceItems (
    item_id INT AUTO_INCREMENT PRIMARY KEY,
    invoice_id INT,
    inventory_item_id INT NULL,
    description VARCHAR(255) NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (invoice_id) REFERENCES Invoices(invoice_id)
);

-- ----------------------------
-- PHARMACY MANAGEMENT
-- ----------------------------
CREATE TABLE Supplier (
  supplier_id INT AUTO_INCREMENT PRIMARY KEY,
  supplier_name VARCHAR(100) NOT NULL,
  contact_info VARCHAR(100)
);

CREATE TABLE Inventory (
  item_id INT AUTO_INCREMENT PRIMARY KEY,
  item_name VARCHAR(100) NOT NULL,
  quantity INT NOT NULL,
  price DECIMAL(10, 2) NOT NULL,
  supplier_id INT,
  FOREIGN KEY (supplier_id) REFERENCES Supplier(supplier_id)
);

ALTER TABLE InvoiceItems
ADD CONSTRAINT fk_inventory_item
FOREIGN KEY (inventory_item_id) REFERENCES Inventory(item_id);

-- ----------------------------
-- TRIGGERS
-- ----------------------------
DELIMITER //
CREATE TRIGGER update_inventory_after_invoice
AFTER INSERT ON InvoiceItems
FOR EACH ROW
BEGIN
  IF NEW.inventory_item_id IS NOT NULL THEN
    UPDATE Inventory
    SET quantity = quantity - NEW.quantity
    WHERE item_id = NEW.inventory_item_id;
  END IF;
END;
//
DELIMITER ;