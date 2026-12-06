import logging
import mysql.connector
from mysql.connector import Error as MySQLError
from backend.config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, LOG_FILE_PATH

# Configure logging
logging.basicConfig(
    filename=LOG_FILE_PATH,
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger("BlinkVoice.DB")


class DatabaseHandler:
    """
    Handles MySQL Database interactions for BlinkVoice.
    Includes automatic connection management, logging, and in-memory fallback
    mode if the MySQL server is unreachable.
    """

    def __init__(self):
        self.connection = None
        self.is_connected = False
        self.connect()

    def connect(self):
        """Establishes connection to the MySQL database."""
        try:
            self.connection = mysql.connector.connect(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                database=DB_NAME,
                connect_timeout=5
            )
            if self.connection.is_connected():
                self.is_connected = True
                logger.info(f"Successfully connected to MySQL database '{DB_NAME}' at {DB_HOST}:{DB_PORT}.")
        except MySQLError as e:
            self.is_connected = False
            logger.error(f"MySQL Connection Error: {e}. Operating in Fallback Local Mode.")

    def ensure_connection(self):
        """Reconnects if connection was lost."""
        if self.connection and self.connection.is_connected():
            return True
        self.connect()
        return self.is_connected

    # -------------------------------------------------------------------------
    # PATIENT & CALIBRATION PROCEDURES
    # -------------------------------------------------------------------------

    def get_patients_list(self):
        """Fetch list of all patients."""
        if not self.ensure_connection():
            return [
                {"patient_id": 1, "name": "John Doe (Offline Demo)", "age": 58, "medical_condition": "ALS"},
                {"patient_id": 2, "name": "Jane Smith (Offline Demo)", "age": 64, "medical_condition": "Locked-in"}
            ]

        query = "SELECT patient_id, name, age, medical_condition, preferred_language FROM Patients"
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query)
            result = cursor.fetchall()
            cursor.close()
            return result
        except MySQLError as e:
            logger.error(f"Error fetching patients: {e}")
            return []

    def get_calibration_profile(self, patient_id):
        """Retrieve patient-specific Eye Aspect Ratio (EAR) threshold & blink duration."""
        if not self.ensure_connection():
            return {"EAR_threshold": 0.21, "blink_duration": 0.30}

        query = """
            SELECT EAR_threshold, blink_duration 
            FROM Calibration_Profile 
            WHERE patient_id = %s
        """
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, (patient_id,))
            result = cursor.fetchone()
            cursor.close()
            if result:
                return result
            # Return default if profile missing
            return {"EAR_threshold": 0.21, "blink_duration": 0.30}
        except MySQLError as e:
            logger.error(f"Error fetching calibration profile for patient {patient_id}: {e}")
            return {"EAR_threshold": 0.21, "blink_duration": 0.30}

    def update_calibration_profile(self, patient_id, ear_threshold, blink_duration):
        """Update or insert calibration profile settings for a patient."""
        if not self.ensure_connection():
            logger.warning("DB disconnected: Cannot persist calibration update.")
            return False

        query = """
            INSERT INTO Calibration_Profile (patient_id, EAR_threshold, blink_duration)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE 
                EAR_threshold = VALUES(EAR_threshold),
                blink_duration = VALUES(blink_duration),
                last_calibrated_on = NOW()
        """
        try:
            cursor = self.connection.cursor()
            cursor.execute(query, (patient_id, ear_threshold, blink_duration))
            self.connection.commit()
            cursor.close()
            logger.info(f"Updated calibration profile for patient_id={patient_id}: EAR={ear_threshold}")
            return True
        except MySQLError as e:
            logger.error(f"Failed to update calibration for patient_id={patient_id}: {e}")
            return False

    # -------------------------------------------------------------------------
    # MESSAGE LIBRARY & FAVORITES
    # -------------------------------------------------------------------------

    def get_message_library(self, category=None):
        """Fetch predefined messages from library."""
        if not self.ensure_connection():
            # In-memory fallback dataset
            messages = [
                {"message_id": 1, "text": "I need water", "category": "Basic Needs", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 2, "text": "I am in pain", "category": "Emergency", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 3, "text": "Call nurse", "category": "Emergency", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 4, "text": "I am fine", "category": "Status", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 5, "text": "Yes", "category": "Response", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 6, "text": "No", "category": "Response", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 7, "text": "EMERGENCY / HELP NEEDED", "category": "Emergency", "blink_pattern_code": "LONG_BLINK"},
                {"message_id": 8, "text": "Adjust my position", "category": "Basic Needs", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 9, "text": "Turn off the lights", "category": "Comfort", "blink_pattern_code": "DOUBLE_BLINK"},
                {"message_id": 10, "text": "Thank you", "category": "Status", "blink_pattern_code": "DOUBLE_BLINK"},
            ]
            if category:
                return [m for m in messages if m['category'] == category]
            return messages

        try:
            cursor = self.connection.cursor(dictionary=True)
            if category:
                query = "SELECT * FROM Message_Library WHERE category = %s ORDER BY message_id"
                cursor.execute(query, (category,))
            else:
                query = "SELECT * FROM Message_Library ORDER BY message_id"
                cursor.execute(query)
            result = cursor.fetchall()
            cursor.close()
            return result
        except MySQLError as e:
            logger.error(f"Error reading Message_Library: {e}")
            return []

    # -------------------------------------------------------------------------
    # COMMUNICATION LOGGING & ALERTS
    # -------------------------------------------------------------------------

    def log_communication(self, patient_id, message_id=None, response_time_ms=0, output_mode='TTS_and_Screen', custom_text=None):
        """Record communication event in Communication_Logs & increment Patient_Favorites."""
        logger.info(f"Communication Event Logged -> Patient: {patient_id}, Msg ID: {message_id}, Custom: {custom_text}")

        if not self.ensure_connection():
            return True

        try:
            cursor = self.connection.cursor()
            # 1. Insert into Communication_Logs
            insert_log = """
                INSERT INTO Communication_Logs 
                (patient_id, message_id, response_time_ms, output_mode, custom_text)
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(insert_log, (patient_id, message_id, response_time_ms, output_mode, custom_text))

            # 2. Increment Patient_Favorites count if message_id exists
            if message_id:
                fav_query = """
                    INSERT INTO Patient_Favorites (patient_id, message_id, usage_count)
                    VALUES (%s, %s, 1)
                    ON DUPLICATE KEY UPDATE usage_count = usage_count + 1
                """
                cursor.execute(fav_query, (patient_id, message_id))

            self.connection.commit()
            cursor.close()
            return True
        except MySQLError as e:
            logger.error(f"Failed to insert Communication_Log: {e}")
            return False

    def raise_emergency_alert(self, patient_id, message_id=7):
        """Insert emergency entry into Alerts table."""
        logger.warning(f"ALERT TRIGGERED -> Patient ID: {patient_id}, Message ID: {message_id}")

        if not self.ensure_connection():
            return True

        try:
            cursor = self.connection.cursor()
            query = """
                INSERT INTO Alerts (patient_id, message_id, status, raised_at)
                VALUES (%s, %s, 'PENDING', NOW())
            """
            cursor.execute(query, (patient_id, message_id))
            self.connection.commit()
            cursor.close()
            return True
        except MySQLError as e:
            logger.error(f"Failed to raise emergency alert in DB: {e}")
            return False

    # -------------------------------------------------------------------------
    # COMPLEX JOIN QUERY EXAMPLE
    # -------------------------------------------------------------------------

    def get_patient_frequent_messages_with_caregivers(self, patient_id):
        """
        Executes a SQL JOIN query to fetch a patient's most frequently used 
        messages along with their assigned caregiver contact details.
        """
        if not self.ensure_connection():
            return []

        query = """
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
            WHERE p.patient_id = %s
            ORDER BY pf.usage_count DESC
        """
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, (patient_id,))
            result = cursor.fetchall()
            cursor.close()
            return result
        except MySQLError as e:
            logger.error(f"Error executing JOIN query for patient {patient_id}: {e}")
            return []

    def close(self):
        """Close DB connection."""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            logger.info("MySQL connection closed.")
