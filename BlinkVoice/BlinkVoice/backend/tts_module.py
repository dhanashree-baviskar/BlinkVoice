import logging
import queue
import threading
import time
import pyttsx3
from backend.config import LOG_FILE_PATH, TTS_RATE, TTS_VOLUME

logger = logging.getLogger("BlinkVoice.TTS")


class TextToSpeechModule:
    """
    Thread-safe Offline Text-to-Speech Engine wrapper using pyttsx3.
    Uses a worker queue to prevent speech synthesis calls from freezing
    the Tkinter main UI or OpenCV camera feed.
    """

    def __init__(self, rate=TTS_RATE, volume=TTS_VOLUME):
        self.rate = rate
        self.volume = volume
        self.speech_queue = queue.Queue()
        self.is_running = True
        self.worker_thread = threading.Thread(target=self._speech_loop, daemon=True)
        self.worker_thread.start()

    def _speech_loop(self):
        """Worker loop that initializes pyttsx3 engine and processes queued text."""
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', self.rate)
            engine.setProperty('volume', self.volume)
            logger.info("pyttsx3 TTS engine initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to initialize pyttsx3 engine: {e}")
            engine = None

        while self.is_running:
            try:
                # Wait for text from the queue (timeout allows clean thread exit)
                text = self.speech_queue.get(timeout=0.5)
                if text is None:
                    break

                if engine:
                    try:
                        logger.info(f"Speaking text: '{text}'")
                        engine.say(text)
                        engine.runAndWait()
                    except Exception as e:
                        logger.error(f"Error during TTS synthesis for '{text}': {e}")
                else:
                    logger.warning(f"TTS offline: cannot speak '{text}'")
                
                self.speech_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Unexpected error in TTS speech loop: {e}")

    def speak(self, text: str):
        """Queue text for speech synthesis asynchronously."""
        if text and text.strip():
            # Clear previous unsaid queued messages if queue gets long
            while not self.speech_queue.empty():
                try:
                    self.speech_queue.get_nowait()
                    self.speech_queue.task_done()
                except queue.Empty:
                    break
            self.speech_queue.put(text)

    def stop(self):
        """Shutdown the TTS worker thread."""
        self.is_running = False
        self.speech_queue.put(None)
