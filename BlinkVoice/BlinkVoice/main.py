import logging
import sys
import os
import tkinter as tk

# Ensure workspace root is in sys.path for clean package imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.config import LOG_FILE_PATH, DEFAULT_EAR_THRESHOLD
from backend.db_handler import DatabaseHandler
from backend.blink_detector import BlinkDetector
from backend.tts_module import TextToSpeechModule
from frontend.ui import BlinkVoiceUI

# Setup main application logger
logging.basicConfig(
    filename=LOG_FILE_PATH,
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger("BlinkVoice.Main")


def main():
    """Application Entry Point for BlinkVoice."""
    logger.info("==================================================")
    logger.info("Starting BlinkVoice Assistive Communication System")
    logger.info("==================================================")

    # 1. Initialize Database Handler
    db = DatabaseHandler()

    # 2. Initialize Text-to-Speech Engine
    tts = TextToSpeechModule()

    # 3. Initialize Blink Detector
    detector = BlinkDetector(ear_threshold=DEFAULT_EAR_THRESHOLD)
    camera_started = detector.start_camera()
    if not camera_started:
        logger.warning("Camera failed to start. App running with manual blink emulation controls.")

    # 4. Initialize Tkinter UI Root
    root = tk.Tk()
    app_ui = BlinkVoiceUI(
        root=root,
        db_handler=db,
        blink_detector=detector,
        tts_module=tts
    )

    def on_closing():
        """Handle application cleanup on window close."""
        logger.info("Shutting down BlinkVoice application...")
        detector.stop_camera()
        tts.stop()
        db.close()
        root.destroy()
        logger.info("Shutdown complete.")

    root.protocol("WM_DELETE_WINDOW", on_closing)

    # 5. Start background processing loop & Tkinter main loop
    root.after(100, app_ui.update_loop)
    root.mainloop()


if __name__ == "__main__":
    main()
