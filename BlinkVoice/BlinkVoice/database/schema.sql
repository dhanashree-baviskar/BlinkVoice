-- ============================================================================
-- BlinkVoice - MySQL Database Schema
-- Assistive Communication System for Speech/Mobility Impaired Patients
-- ============================================================================

CREATE DATABASE IF NOT EXISTS blinkvoice;
USE blinkvoice;

-- Disable Foreign Key checks temporarily during schema initialization
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS Alerts;
DROP TABLE IF EXISTS Communication_Logs;
DROP TABLE IF EXISTS Patient_Favorites;
DROP TABLE IF EXISTS Message_Library;
DROP TABLE IF EXISTS Calibration_Profile;
DROP TABLE IF EXISTS Patient_Caregiver;
DROP TABLE IF EXISTS Caregivers;
DROP TABLE IF EXISTS Patients;

SET FOREIGN_KEY_CHECKS = 1;

-- ----------------------------------------------------------------------------
-- Table: Patients
-- Stores basic demographic and medical metadata for registered patients.
-- ----------------------------------------------------------------------------
CREATE TABLE Patients (
    patient_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    age INT,
    medical_condition VARCHAR(150),
    preferred_language VARCHAR(50) DEFAULT 'English',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- Table: Caregivers
-- Stores information about healthcare staff, family members, or attendants.
-- ----------------------------------------------------------------------------
CREATE TABLE Caregivers (
    caregiver_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    role VARCHAR(100) DEFAULT 'Primary Caregiver',
    contact_number VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- Table: Patient_Caregiver
-- Junction mapping table (Many-to-Many relationship between Patients & Caregivers).
-- ----------------------------------------------------------------------------
CREATE TABLE Patient_Caregiver (
    patient_id INT NOT NULL,
    caregiver_id INT NOT NULL,
    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (patient_id, caregiver_id),
    CONSTRAINT fk_pc_patient FOREIGN KEY (patient_id) REFERENCES Patients(patient_id) ON DELETE CASCADE,
    CONSTRAINT fk_pc_caregiver FOREIGN KEY (caregiver_id) REFERENCES Caregivers(caregiver_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- Table: Calibration_Profile
-- Holds customized Eye Aspect Ratio (EAR) sensitivity settings per patient.
-- ----------------------------------------------------------------------------
CREATE TABLE Calibration_Profile (
    patient_id INT PRIMARY KEY,
    EAR_threshold FLOAT DEFAULT 0.21,
    blink_duration FLOAT DEFAULT 0.30,
    last_calibrated_on TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_calib_patient FOREIGN KEY (patient_id) REFERENCES Patients(patient_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- Table: Message_Library
-- Catalog of predefined phrases, categories, and blink shortcut codes.
-- ----------------------------------------------------------------------------
CREATE TABLE Message_Library (
    message_id INT AUTO_INCREMENT PRIMARY KEY,
    text VARCHAR(255) NOT NULL,
    category VARCHAR(50) DEFAULT 'General',
    blink_pattern_code VARCHAR(50) DEFAULT 'SINGLE_BLINK',
    language VARCHAR(50) DEFAULT 'English'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- Table: Patient_Favorites
-- Tracks usage count of specific messages per patient for quick retrieval.
-- ----------------------------------------------------------------------------
CREATE TABLE Patient_Favorites (
    patient_id INT NOT NULL,
    message_id INT NOT NULL,
    usage_count INT DEFAULT 1,
    last_used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (patient_id, message_id),
    CONSTRAINT fk_fav_patient FOREIGN KEY (patient_id) REFERENCES Patients(patient_id) ON DELETE CASCADE,
    CONSTRAINT fk_fav_message FOREIGN KEY (message_id) REFERENCES Message_Library(message_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- Table: Communication_Logs
-- Audit log recording every message triggered by a patient via blink interaction.
-- ----------------------------------------------------------------------------
CREATE TABLE Communication_Logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_id INT NOT NULL,
    message_id INT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    response_time_ms INT DEFAULT 0,
    output_mode VARCHAR(50) DEFAULT 'TTS_and_Screen',
    custom_text VARCHAR(255) NULL,
    CONSTRAINT fk_log_patient FOREIGN KEY (patient_id) REFERENCES Patients(patient_id) ON DELETE CASCADE,
    CONSTRAINT fk_log_message FOREIGN KEY (message_id) REFERENCES Message_Library(message_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- Table: Alerts
-- System notifications generated during Long Blink emergency triggers.
-- ----------------------------------------------------------------------------
CREATE TABLE Alerts (
    alert_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_id INT NOT NULL,
    message_id INT NULL,
    status VARCHAR(20) DEFAULT 'PENDING', -- PENDING, ACKNOWLEDGED, RESOLVED
    raised_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP NULL,
    CONSTRAINT fk_alert_patient FOREIGN KEY (patient_id) REFERENCES Patients(patient_id) ON DELETE CASCADE,
    CONSTRAINT fk_alert_message FOREIGN KEY (message_id) REFERENCES Message_Library(message_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- SAMPLE JOIN QUERY EXAMPLE:
-- Fetching a patient's most frequently used messages along with their assigned
-- caregiver contact details.
-- ============================================================================
/*
SELECT 
    p.patient_id,
    p.name AS patient_name,
    m.text AS favorite_message,
    m.category,
    pf.usage_count,
    c.name AS caregiver_name,
    c.role AS caregiver_role,
    c.contact_number AS caregiver_contact
FROM Patients p
INNER JOIN Patient_Favorites pf ON p.patient_id = pf.patient_id
INNER JOIN Message_Library m ON pf.message_id = m.message_id
LEFT JOIN Patient_Caregiver pc ON p.patient_id = pc.patient_id
LEFT JOIN Caregivers c ON pc.caregiver_id = c.caregiver_id
WHERE p.patient_id = 1
ORDER BY pf.usage_count DESC;
*/
