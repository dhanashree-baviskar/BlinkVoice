import cv2
import logging
import math
import time
import mediapipe as mp
import numpy as np
from backend.config import (
    CAMERA_INDEX, FRAME_WIDTH, FRAME_HEIGHT,
    DEFAULT_EAR_THRESHOLD, SINGLE_BLINK_MIN_SEC, SINGLE_BLINK_MAX_SEC,
    DOUBLE_BLINK_INTERVAL_SEC, LONG_BLINK_DURATION_SEC, LOG_FILE_PATH
)

logger = logging.getLogger("BlinkVoice.BlinkDetector")

# MediaPipe Eye Landmark Indices
# Left Eye
LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]
# Right Eye
RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]


class BlinkDetector:
    """
    OpenCV + MediaPipe Face Mesh real-time eye blink detector using Eye Aspect Ratio (EAR).
    Recognizes 3 gesture types:
      - SINGLE_BLINK: Advance scanning highlight / navigate
      - DOUBLE_BLINK: Confirm current selection / speak
      - LONG_BLINK: Emergency alert trigger (~1.8-2.0s eye hold)
    """

    def __init__(self, ear_threshold=DEFAULT_EAR_THRESHOLD):
        self.ear_threshold = ear_threshold
        self.cap = None
        self.face_mesh = None
        self.is_camera_open = False
        
        # Blink state tracking variables
        self.eye_closed = False
        self.closure_start_time = None
        self.last_single_blink_time = None
        self.pending_single_blink = False
        self.long_blink_triggered = False
        
        self.current_ear = 0.0
        self.latest_gesture = None # 'SINGLE_BLINK', 'DOUBLE_BLINK', 'LONG_BLINK'
        self.status_message = "Initializing Camera..."

        self._init_mediapipe()

    def _init_mediapipe(self):
        """Initialize MediaPipe FaceMesh solution."""
        try:
            self.mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            logger.info("MediaPipe FaceMesh successfully initialized.")
        except Exception as e:
            logger.error(f"Failed to initialize MediaPipe FaceMesh: {e}")

    def start_camera(self, camera_index=CAMERA_INDEX):
        """Open laptop webcam capture stream."""
        try:
            self.cap = cv2.VideoCapture(camera_index)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

            if not self.cap.isOpened():
                logger.error(f"Webcam at index {camera_index} could not be opened.")
                self.is_camera_open = False
                self.status_message = "Camera Not Found"
                return False
            
            self.is_camera_open = True
            self.status_message = "Camera Active"
            logger.info(f"Webcam initialized successfully at index {camera_index}.")
            return True
        except Exception as e:
            logger.error(f"Error starting webcam: {e}")
            self.is_camera_open = False
            self.status_message = "Camera Error"
            return False

    def set_ear_threshold(self, threshold: float):
        """Update EAR sensitivity threshold dynamically (from patient calibration profile)."""
        self.ear_threshold = float(threshold)
        logger.info(f"BlinkDetector EAR threshold updated to: {self.ear_threshold}")

    @staticmethod
    def _euclidean_distance(point1, point2):
        """Calculate Euclidean distance between two 2D landmark coordinates."""
        return math.sqrt((point1[0] - point2[0]) ** 2 + (point1[1] - point2[1]) ** 2)

    def _calculate_eye_ear(self, landmarks, eye_indices, frame_w, frame_h):
        """
        Calculate Eye Aspect Ratio (EAR) for a single eye given 6 MediaPipe landmark indices.
        Formula: EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)
        """
        coords = []
        for idx in eye_indices:
            lm = landmarks[idx]
            coords.append((int(lm.x * frame_w), int(lm.y * frame_h)))

        p1, p2, p3, p4, p5, p6 = coords

        # Vertical distances
        v1 = self._euclidean_distance(p2, p6)
        v2 = self._euclidean_distance(p3, p5)

        # Horizontal distance
        h = self._euclidean_distance(p1, p4)

        if h == 0:
            return 0.0, coords

        ear = (v1 + v2) / (2.0 * h)
        return ear, coords

    def process_frame(self):
        """
        Captures and processes a single frame from the camera feed.
        Returns:
            frame (ndarray): OpenCV BGR frame annotated with EAR & landmarks.
            detected_gesture (str or None): 'SINGLE_BLINK', 'DOUBLE_BLINK', or 'LONG_BLINK'.
        """
        detected_gesture = None

        if not self.is_camera_open or self.cap is None:
            # Return dummy black frame if camera failed
            blank_frame = np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)
            cv2.putText(blank_frame, "Webcam Offline / Disconnected", (50, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            return blank_frame, None

        ret, frame = self.cap.read()
        if not ret or frame is None:
            logger.warning("Failed to grab video frame from camera.")
            blank_frame = np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)
            cv2.putText(blank_frame, "Camera Read Error", (150, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            return blank_frame, None

        # Flip horizontally for natural mirror display
        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        current_time = time.time()

        if self.face_mesh:
            results = self.face_mesh.process(rgb_frame)

            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark

                left_ear, left_coords = self._calculate_eye_ear(landmarks, LEFT_EYE_LANDMARKS, w, h)
                right_ear, right_coords = self._calculate_eye_ear(landmarks, RIGHT_EYE_LANDMARKS, w, h)

                # Average EAR of both eyes
                avg_ear = (left_ear + right_ear) / 2.0
                self.current_ear = avg_ear

                # Draw eye landmark contours
                for (cx, cy) in left_coords + right_coords:
                    cv2.circle(frame, (cx, cy), 2, (0, 255, 255), -1)

                # -------------------------------------------------------------
                # BLINK GESTURE STATE MACHINE
                # -------------------------------------------------------------
                if avg_ear < self.ear_threshold:
                    # Eye is CLOSED
                    if not self.eye_closed:
                        self.eye_closed = True
                        self.closure_start_time = current_time
                        self.long_blink_triggered = False

                    # Check for Long Blink emergency hold (while eyes remain closed)
                    closure_duration = current_time - self.closure_start_time
                    if closure_duration >= LONG_BLINK_DURATION_SEC and not self.long_blink_triggered:
                        self.long_blink_triggered = True
                        detected_gesture = "LONG_BLINK"
                        self.pending_single_blink = False
                        logger.info("Gesture Detected: LONG_BLINK (Emergency Alert)")

                    eye_status_str = f"CLOSED ({closure_duration:.1f}s)"
                    cv_color = (0, 0, 255)
                else:
                    # Eye is OPEN
                    if self.eye_closed:
                        # Eye just re-opened!
                        closure_duration = current_time - self.closure_start_time
                        self.eye_closed = False

                        if not self.long_blink_triggered:
                            # Valid short blink
                            if SINGLE_BLINK_MIN_SEC <= closure_duration <= SINGLE_BLINK_MAX_SEC:
                                if self.last_single_blink_time and (current_time - self.last_single_blink_time <= DOUBLE_BLINK_INTERVAL_SEC):
                                    # Double blink confirmed!
                                    detected_gesture = "DOUBLE_BLINK"
                                    self.pending_single_blink = False
                                    self.last_single_blink_time = None
                                    logger.info("Gesture Detected: DOUBLE_BLINK")
                                else:
                                    # First single blink detected, start window wait
                                    self.pending_single_blink = True
                                    self.last_single_blink_time = current_time

                    eye_status_str = "OPEN"
                    cv_color = (0, 255, 0)

                    # Check if pending single blink timed out without a 2nd blink
                    if self.pending_single_blink and self.last_single_blink_time:
                        if (current_time - self.last_single_blink_time) > DOUBLE_BLINK_INTERVAL_SEC:
                            detected_gesture = "SINGLE_BLINK"
                            self.pending_single_blink = False
                            self.last_single_blink_time = None
                            logger.info("Gesture Detected: SINGLE_BLINK")

                # Visual HUD overlays
                cv2.putText(frame, f"EAR: {avg_ear:.3f} / Thresh: {self.ear_threshold:.2f}",
                            (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                cv2.putText(frame, f"Eyes: {eye_status_str}",
                            (20, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, cv_color, 2)
                
                if detected_gesture:
                    self.latest_gesture = detected_gesture
                    cv2.putText(frame, f"GESTURE: {detected_gesture}",
                                (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 3)

            else:
                self.status_message = "No Face Detected"
                cv2.putText(frame, "Position Face in Camera", (50, 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)

        return frame, detected_gesture

    def stop_camera(self):
        """Release camera hardware resources."""
        if self.cap:
            self.cap.release()
            self.is_camera_open = False
            logger.info("Camera capture released.")
