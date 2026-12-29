# Haazir AI - Complete Project Workflow

Haazir AI is an attendance system that marks students present using **face recognition** and **voice recognition**, with separate portals for teachers and students.

For function and database level detail, read [WORKFLOW_DEEP.md](WORKFLOW_DEEP.md).

## Contents
1. [Tech stack](#1-tech-stack)
2. [Architecture](#2-architecture)
3. [Folder structure](#3-folder-structure)
4. [App routing](#4-app-routing)
5. [Student workflow](#5-student-workflow)
6. [Teacher workflow](#6-teacher-workflow)
7. [Join by QR code or link](#7-join-by-qr-code-or-link)
8. [Face recognition pipeline](#8-face-recognition-pipeline)
9. [Voice recognition pipeline](#9-voice-recognition-pipeline)
10. [Attendance workflow](#10-attendance-workflow)
11. [Database](#11-database)
12. [Run locally](#12-run-locally)
13. [Limitations and future work](#13-limitations-and-future-work)

## 1. Tech stack

| Area | Tools |
|---|---|
| UI and server | Streamlit (Python) |
| Database | Supabase (PostgreSQL) |
| Face recognition | dlib, face_recognition_models, Scikit-learn (SVM) |
| Voice recognition | Resemblyzer, Librosa |
| Passwords | bcrypt |
| QR code | segno |
| Data and images | NumPy, Pandas, Pillow |

## 2. Architecture

```mermaid
flowchart LR
    U["Teacher / Student browser"] --> S["Streamlit app"]
    S --> SC["screens"]
    SC --> C["components (popups and cards)"]
    SC --> P["pipelines (face, voice)"]
    C --> P
    C --> DB["database layer"]
    P --> DB
    SC --> DB
    DB --> SB[("Supabase")]
```

## 3. Folder structure

```
app.py                      Entry point and routing
src/
  screens/                  home, student and teacher screens
  components/               dialogs (enroll, share, delete, voice, attendance) and subject card
  pipelines/                face_pipeline.py, voice_pipeline.py
  database/                 config.py (connection), db.py (queries)
  ui/base_layout.py         CSS styling
.streamlit/                 theme config (secrets.toml is kept out of git)
.devcontainer/              GitHub Codespaces setup
requirements.txt            Python packages
```

## 4. App routing

`app.py` reads `login_type` from the session and opens the matching screen. A `?join-code=` in the URL sends a new visitor straight to the student screen.

```mermaid
flowchart TD
    A["Open app"] --> B{"join-code in URL?"}
    B -- Yes --> S["Student screen"]
    B -- No --> H["Home screen"]
    H -- Student Portal --> S
    H -- Teacher Portal --> T["Teacher screen"]
```

## 5. Student workflow

```mermaid
flowchart TD
    A["Take photo with camera"] --> B{"Faces found"}
    B -- "0" --> C["Face not found"]
    B -- "2 or more" --> D["Multiple faces warning"]
    B -- "1" --> E{"Face recognized?"}
    E -- Yes --> H["Student dashboard"]
    E -- No --> F["Register: name and optional voice"]
    F --> G["Save face and voice embeddings"]
    G --> H
```

**On the dashboard a student can:**
- See every enrolled subject with the teacher name, total classes, present, absent and percentage.
- Join a subject by typing its code, or unenroll after a confirmation.
- **Add Voice** (shown with a warning when no voice is saved) or **Update Voice**.

## 6. Teacher workflow

```mermaid
flowchart TD
    A["Teacher screen"] --> B{"Has account?"}
    B -- No --> R["Register: username, name, password"]
    R --> L["Login"]
    B -- Yes --> L
    L --> D["Dashboard"]
    D --> T1["Take Attendance"]
    D --> T2["Manage Subjects"]
    D --> T3["Attendance Records"]
    T2 --> C["Create subject"]
    T2 --> SH["Share code, link or QR"]
    T2 --> DL["Delete subject"]
    T3 --> CSV["Filter and download CSV"]
```

- **Passwords** are stored as bcrypt hashes.
- **Subject code** must be unique across all teachers, because students join with the code alone.
- **Delete subject** asks for confirmation, checks that the teacher owns it, then removes its attendance logs, enrollments and the subject itself. This cannot be undone.

## 7. Join by QR code or link

```mermaid
sequenceDiagram
    participant T as Teacher
    participant S as Student
    participant A as App
    participant DB as Supabase
    T->>A: Share Code
    A-->>T: Link and QR with join-code
    T->>S: Shows QR or sends link
    S->>A: Opens link
    A-->>S: Face login or registration
    S->>A: Logs in
    A->>DB: Find subject by code
    A-->>S: "Join Now" popup
    S->>A: Join Now
    A->>DB: Insert enrollment
```

The code is used once and removed from the URL, so logging out returns to the home screen.

## 8. Face recognition pipeline

File: `src/pipelines/face_pipeline.py`

```mermaid
flowchart LR
    A["Image"] --> B["dlib face detector"]
    B --> C["68-point landmarks"]
    C --> D["128-D face embedding"]
    D --> E["SVM predicts student"]
    E --> F{"Distance <= 0.6?"}
    F -- Yes --> G["Recognized"]
    F -- No --> H["Unknown"]
```

- The SVM (linear kernel) is trained from the embeddings of all registered students when a prediction is made.
- The SVM always picks the closest class, so the distance check is what rejects strangers.
- With only one registered student, the SVM is skipped and only the distance is checked.

## 9. Voice recognition pipeline

File: `src/pipelines/voice_pipeline.py`

**Enrollment** (registration, Add Voice, Update Voice). A recording is saved only if it passes these checks:

| Check | Rule |
|---|---|
| Length | at least 1 second of audio and 1.5 seconds of speech |
| Distortion | no more than 1% of samples clipped |
| Loudness | loud frames have RMS of at least 0.01 |
| Noise | loud frames at least 3 times stronger than quiet frames |

The audio is loaded at 16 kHz and turned into a 256-D speaker embedding.

**Class recording**

```mermaid
flowchart LR
    A["Class audio"] --> B["Split on silence"]
    B --> C["Skip parts under 0.5 s"]
    C --> D["Embedding for each part"]
    D --> E["Cosine similarity with enrolled voices"]
    E --> F{"Score >= 0.65?"}
    F -- Yes --> G["Mark student as heard"]
    F -- No --> H["Ignore"]
```

## 10. Attendance workflow

```mermaid
flowchart TD
    A["Select subject"] --> B{"Method"}
    B -- Face --> C["Add class photos and run analysis"]
    B -- Voice --> D["Record audio and analyze"]
    C --> E["Pending result for this subject"]
    D --> E
    E --> F["Review: tick or untick Present"]
    F -- Add more --> B
    F -- Discard --> X["Nothing saved"]
    F -- Confirm and Save --> G["One class saved in attendance_logs"]
```

- Face and voice results are combined: a student found by either one is Present.
- The teacher can correct any row before saving.
- A warning appears if attendance for the subject was already saved the same day.
- Every enrolled student gets one row, all with the same timestamp. One timestamp counts as one class.
- Unsaved results live only in the browser session and are lost on logout or page reload.

## 11. Database

The schema is not stored in this repository. The tables below are the ones the code uses.

```mermaid
erDiagram
    teachers ||--o{ subjects : creates
    subjects ||--o{ subject_students : has
    students ||--o{ subject_students : joins
    subjects ||--o{ attendance_logs : records
    students ||--o{ attendance_logs : gets
    teachers {
        int teacher_id
        string username
        string password
        string name
    }
    students {
        int student_id
        string name
        json face_embedding
        json voice_embedding
    }
    subjects {
        int subject_id
        string subject_code
        string name
        string section
        int teacher_id
    }
    subject_students {
        int student_id
        int subject_id
    }
    attendance_logs {
        int subject_id
        int student_id
        datetime timestamp
        boolean is_present
    }
```

## 12. Run locally

1. Install Python 3.11 and clone the repository.
2. Install the packages:
   ```
   pip install -r requirements.txt
   ```
   On Windows, if `webrtcvad` fails to build, install the Microsoft C++ Build Tools.
3. Create `.streamlit/secrets.toml` (never commit this file):
   ```toml
   SUPABASE_URL = "your-project-url"
   SUPABASE_KEY = "your-key"
   ```
4. Start the app:
   ```
   streamlit run app.py
   ```

The live app runs on Streamlit Community Cloud from the `main` branch: https://haazirai-main.streamlit.app

## 13. Limitations and future work

- No liveness check yet, so a photo or a voice recording of a student could be accepted.
- Recognition thresholds (face 0.6, voice 0.65) and voice quality limits may need tuning for a new classroom or microphone.
- The face model is retrained on each prediction, which will be slow with many students.
- Planned: low attendance alerts, charts, Excel/PDF reports, enrolled student list and password change.
