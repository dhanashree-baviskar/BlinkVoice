-- ============================================================================
-- BlinkVoice - Seed Data Script
-- Initial data insertion for testing and demo purposes
-- ============================================================================

USE blinkvoice;

-- Disable Foreign Key checks for clean populating
SET FOREIGN_KEY_CHECKS = 0;

TRUNCATE TABLE Alerts;
TRUNCATE TABLE Communication_Logs;
TRUNCATE TABLE Patient_Favorites;
TRUNCATE TABLE Message_Library;
TRUNCATE TABLE Calibration_Profile;
TRUNCATE TABLE Patient_Caregiver;
TRUNCATE TABLE Caregivers;
TRUNCATE TABLE Patients;

SET FOREIGN_KEY_CHECKS = 1;

-- 1. Insert Sample Patients
INSERT INTO Patients (patient_id, name, age, medical_condition, preferred_language) VALUES
(1, 'John Doe', 58, 'Amyotrophic Lateral Sclerosis (ALS)', 'English'),
(2, 'Jane Smith', 64, 'Locked-in Syndrome', 'English');

-- 2. Insert Sample Caregivers
INSERT INTO Caregivers (caregiver_id, name, role, contact_number) VALUES
(1, 'Nurse Sarah Jenkins', 'Primary Nurse', '+1-555-0192'),
(2, 'Dr. Alex Rivera', 'Attending Physician', '+1-555-0144'),
(3, 'Mark Doe', 'Family Member', '+1-555-0188');

-- 3. Map Patients to Caregivers
INSERT INTO Patient_Caregiver (patient_id, caregiver_id) VALUES
(1, 1), -- John -> Nurse Sarah
(1, 3), -- John -> Mark (Family)
(2, 1), -- Jane -> Nurse Sarah
(2, 2); -- Jane -> Dr. Alex

-- 4. Insert Calibration Profiles
INSERT INTO Calibration_Profile (patient_id, EAR_threshold, blink_duration) VALUES
(1, 0.21, 0.30),
(2, 0.19, 0.35);

-- 5. Insert Predefined Message Library
INSERT INTO Message_Library (message_id, text, category, blink_pattern_code, language) VALUES
(1, 'I need water', 'Basic Needs', 'DOUBLE_BLINK', 'English'),
(2, 'I am in pain', 'Emergency', 'DOUBLE_BLINK', 'English'),
(3, 'Call nurse', 'Emergency', 'DOUBLE_BLINK', 'English'),
(4, 'I am fine', 'Status', 'DOUBLE_BLINK', 'English'),
(5, 'Yes', 'Response', 'DOUBLE_BLINK', 'English'),
(6, 'No', 'Response', 'DOUBLE_BLINK', 'English'),
(7, 'EMERGENCY / HELP NEEDED', 'Emergency', 'LONG_BLINK', 'English'),
(8, 'Adjust my position', 'Basic Needs', 'DOUBLE_BLINK', 'English'),
(9, 'Turn off the lights', 'Comfort', 'DOUBLE_BLINK', 'English'),
(10, 'Thank you', 'Status', 'DOUBLE_BLINK', 'English');

-- 6. Insert Patient Favorites
INSERT INTO Patient_Favorites (patient_id, message_id, usage_count) VALUES
(1, 1, 15), -- John frequently asks for water
(1, 3, 8),  -- John frequently calls nurse
(1, 5, 22), -- John frequently uses 'Yes'
(2, 2, 5);

-- 7. Insert Initial Sample Communication Logs
INSERT INTO Communication_Logs (patient_id, message_id, response_time_ms, output_mode) VALUES
(1, 1, 1400, 'TTS_and_Screen'),
(1, 5, 900, 'TTS_and_Screen'),
(1, 3, 2100, 'TTS_and_Screen');

-- 8. Insert Sample Alert
INSERT INTO Alerts (patient_id, message_id, status, raised_at) VALUES
(1, 7, 'PENDING', NOW());
