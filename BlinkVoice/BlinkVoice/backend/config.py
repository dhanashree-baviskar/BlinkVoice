import os
import sys

# Base Directory
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Logs Directory
LOGS_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOGS_DIR, exist_ok=True)
LOG_FILE_PATH = os.path.join(LOGS_DIR, "app.log")

# MySQL Database Configuration
DB_HOST = os.environ.get("BLINKVOICE_DB_HOST", "localhost")
DB_PORT = int(os.environ.get("BLINKVOICE_DB_PORT", 3306))
DB_USER = os.environ.get("BLINKVOICE_DB_USER", "root")
DB_PASSWORD = os.environ.get("BLINKVOICE_DB_PASS", "root")
DB_NAME = os.environ.get("BLINKVOICE_DB_NAME", "blinkvoice")

# Camera Configuration
CAMERA_INDEX = int(os.environ.get("BLINKVOICE_CAM_INDEX", 0))
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
TARGET_FPS = 30

# Blink Detection Sensitivity Defaults (Overridden per patient via Calibration_Profile)
DEFAULT_EAR_THRESHOLD = 0.21  # Eye Aspect Ratio below which eye is considered closed
SINGLE_BLINK_MIN_SEC = 0.12   # Minimum closure duration for a valid single blink
SINGLE_BLINK_MAX_SEC = 0.50   # Maximum closure duration for single blink
DOUBLE_BLINK_INTERVAL_SEC = 0.60 # Max gap between two blinks to qualify as double blink
LONG_BLINK_DURATION_SEC = 1.80   # Closure duration for emergency long blink alert

# UI & Auto-Scan Configuration
AUTO_SCAN_INTERVAL_SEC = 2.5 # Time in seconds to auto-advance highlighted option
DEFAULT_PATIENT_ID = 1

# Text-to-Speech Defaults
TTS_RATE = 150    # Speech rate (words per minute)
TTS_VOLUME = 1.0  # Volume (0.0 to 1.0)
