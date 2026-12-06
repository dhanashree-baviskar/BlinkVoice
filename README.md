# BlinkVoice 👁️🗣️
Eye-blink assistive communication system

**Speak with a blink.** BlinkVoice is an offline assistive communication app for people who cannot speak or use their hands but can still blink (for example ALS or locked-in syndrome). It watches the eyes through an ordinary laptop webcam and turns blinks into spoken sentences, so no special eye-tracking hardware is needed.

| Quick Phrases | Letter Board |
|---|---|
| ![Quick Phrases](assets/screenshots/quick-phrases.png) | ![Letter Board](assets/screenshots/letter-board.png) |

---

## 💡 How it works

```
Webcam → MediaPipe finds the eyes → Eye Aspect Ratio (EAR) → blink state machine
      → UI moves / selects / alerts → text-to-speech speaks + MySQL logs the event
```

1. **Capture:** OpenCV reads about 30 webcam frames per second.
2. **Eye landmarks:** MediaPipe Face Mesh locates six points around each eye.
3. **Openness score:** the Eye Aspect Ratio (EAR) drops when the eye closes.
4. **Gesture detection:** a small state machine times each closure and classifies it as a single, double or long blink.
5. **Action:** the interface highlights options one by one; a double blink selects and speaks, a long blink raises an emergency alert.
6. **Record:** every spoken message and alert is stored in MySQL (or skipped gracefully if the database is offline).

### Gestures

| Gesture | Detection rule | Action |
|---|---|---|
| Single blink | Eye closed 0.12 – 0.50 s | Move highlight to next option |
| Double blink | Two blinks within 0.6 s | Select and speak |
| Long blink | Eyes held closed ≥ 1.8 s | Emergency (SOS) alert |

All timings and thresholds live in `backend/config.py`.

---

## 🖥️ Interface

- **Sidebar:** logo, patient picker, mode navigation, live camera and database status, gesture cheat-sheet.
- **Stage:** the active mode, with a timer bar showing when auto-scan will advance.
- **Right panel:** webcam view with eye landmarks, blink-sensitivity slider, auto-scan switch and manual test controls.
- **Voice output bar:** shows what is being composed or spoken, plus a red SOS banner on emergencies.

Two input modes:
- **Quick Phrases:** 8 ready-made phrases in colour-coded categories (Basic Needs, Emergency, Status, Response, Comfort).
- **Letter Board:** A–Z with SPACE, BACK, SPEAK and CLEAR keys for building custom sentences.

---

## 🧰 Tech Stack

Python · OpenCV · MediaPipe Face Mesh · Tkinter · pyttsx3 (offline TTS) · MySQL · Pillow

---

## 📁 Project Structure

```
BlinkVoice/
│
├── backend/
│   ├── config.py          # Central configuration, thresholds, DB credentials
│   ├── db_handler.py      # MySQL connection, queries, offline fallback
│   ├── blink_detector.py  # OpenCV + MediaPipe EAR blink state machine
│   └── tts_module.py      # Thread-safe offline pyttsx3 text-to-speech
│
├── frontend/
│   └── ui.py              # Tkinter UI (sidebar, phrase grid, letter board, camera panel, SOS banner)
│
├── database/
│   ├── schema.sql         # Table creation scripts and foreign keys
│   └── seed_data.sql      # Demo data for patients, caregivers, profiles, messages
│
├── assets/
│   └── screenshots/       # README screenshots
│
├── logs/
│   └── app.log            # Runtime logs (camera, database, blink events)
│
├── main.py                # Entry point wiring backend and frontend together
├── requirements.txt       # Python dependencies
└── README.md
```

---

## ⚙️ Installation

### 1. Install dependencies

Python 3.8+ is required.

```bash
git clone https://github.com/<your-username>/BlinkVoice.git
cd BlinkVoice
pip install -r requirements.txt
```

### 2. MySQL setup (optional but recommended)

```bash
mysql -u root -p < database/schema.sql
mysql -u root -p < database/seed_data.sql
```

Defaults are `host=localhost`, `user=root`, `password=root`, database `blinkvoice`. Override them with environment variables:

| Variable | Purpose |
|---|---|
| `BLINKVOICE_DB_HOST` / `BLINKVOICE_DB_PORT` | Database address |
| `BLINKVOICE_DB_USER` / `BLINKVOICE_DB_PASS` | Credentials |
| `BLINKVOICE_DB_NAME` | Database name |
| `BLINKVOICE_CAM_INDEX` | Webcam index (default `0`) |

Without MySQL the app still runs in offline mode using built-in phrases.

---

## 🚀 Run

```bash
python main.py
```

---

## 🧪 Testing without a webcam

| Key | Emulates |
|---|---|
| `Space` | Single blink (next option) |
| `D` | Double blink (select / speak) |
| `E` | Long blink (SOS) |
| `Tab` | Switch between Quick Phrases and Letter Board |

The same actions are available as buttons under **Test Controls**.

---

## 🗃️ Database Schema

- `Patients`: ID, name, age, condition, language
- `Caregivers`: staff and family contact details
- `Patient_Caregiver`: many-to-many assignment of caregivers to patients
- `Calibration_Profile`: per-patient `EAR_threshold` and blink duration
- `Message_Library`: phrases, categories and blink pattern codes
- `Patient_Favorites`: usage counters for frequently used messages
- `Communication_Logs`: timestamped log of everything communicated
- `Alerts`: emergency alerts with `PENDING`, `ACKNOWLEDGED`, `RESOLVED` status

---

## 📐 Eye Aspect Ratio (EAR)

$$EAR = \frac{||p_2 - p_6|| + ||p_3 - p_5||}{2 \cdot ||p_1 - p_4||}$$

When the average EAR of both eyes falls below the patient's threshold (default `0.21`), the eye is treated as closed.

---

## ⚠️ Limitations

BlinkVoice is a prototype and not a medical device. It has not been tested with patients, natural blinks can trigger gestures by accident, and the EAR threshold depends on lighting and glasses.

## 🛣️ Roadmap

- [ ] Guided auto-calibration
- [ ] SOS countdown with a way to cancel, plus real caregiver notifications
- [ ] Row/column scanning and word suggestions for faster typing
- [ ] Editable phrases per patient
- [ ] Unit tests for the blink state machine

## Screenshot
<img width="1920" height="984" alt="Screenshot (105)" src="https://github.com/user-attachments/assets/303e39be-7e23-4a44-a389-1d715f0dfb6a" />

