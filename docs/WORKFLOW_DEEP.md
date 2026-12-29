# Haazir AI - Deep Workflow (function and database level)

This document follows every action from the button click to the database. For the overview, read [WORKFLOW.md](WORKFLOW.md).

## Contents
1. [Module map](#1-module-map)
2. [Session state](#2-session-state)
3. [App start and routing](#3-app-start-and-routing)
4. [Student face login](#4-student-face-login)
5. [Student registration](#5-student-registration)
6. [Student dashboard](#6-student-dashboard)
7. [Enroll, join and unenroll](#7-enroll-join-and-unenroll)
8. [Add or update voice](#8-add-or-update-voice)
9. [Teacher register and login](#9-teacher-register-and-login)
10. [Create, share and delete a subject](#10-create-share-and-delete-a-subject)
11. [Face attendance](#11-face-attendance)
12. [Voice attendance](#12-voice-attendance)
13. [Review and save](#13-review-and-save)
14. [Attendance records](#14-attendance-records)
15. [Database query reference](#15-database-query-reference)

## 1. Module map

```mermaid
flowchart TD
    APP["app.py"] --> HOME["home_screen.py"]
    APP --> STU["student_screen.py"]
    APP --> TEA["teacher_screen.py"]
    STU --> SD["enroll, unenroll, voice dialogs"]
    TEA --> TD["create, share, delete, photo dialogs"]
    TEA --> AD["attendance_result_dialog.py"]
    TEA --> VD["voice_attendance_dialog.py"]
    VD --> AD
    STU --> FP["face_pipeline.py"]
    TEA --> FP
    SD --> VP["voice_pipeline.py"]
    VD --> VP
    FP --> DB["db.py"]
    SD --> DB
    TD --> DB
    AD --> DB
    DB --> CFG["config.py"]
    CFG --> SB[("Supabase")]
```

## 2. Session state

Streamlit reruns the whole script on every interaction. `st.session_state` keeps data between reruns.

| Key | Holds | Set when |
|---|---|---|
| `login_type` | `student`, `teacher` or empty | A portal is chosen |
| `join_code` | Subject code from the link | App opens with `?join-code=` |
| `student_data` | Logged in student row | Face login or registration |
| `teacher_data` | Logged in teacher row | Password login |
| `teacher_login_type` | `login` or `register` | Teacher switches form |
| `current_teacher_tab` | Open dashboard tab | Tab button clicked |
| `attendance_image` | Class photos | Photo captured or uploaded |
| `photo_tab` | `camera` or `upload` | Inside the photo dialog |
| `pending_attendance` | Unsaved results per subject | Face or voice analysis |
| `voice_analyzed` | Subject analyzed in the open voice dialog | Analyze Audio |

## 3. App start and routing

```mermaid
flowchart TD
    A["main()"] --> B{"join-code in URL and no portal chosen?"}
    B -- Yes --> C["Store join_code, login_type = student"]
    B -- No --> D{"login_type"}
    C --> D
    D -- teacher --> T["teacher_screen()"]
    D -- student --> S["student_screen()"]
    D -- empty --> H["home_screen()"]
```

## 4. Student face login

```mermaid
sequenceDiagram
    participant S as Student
    participant UI as student_screen
    participant F as face_pipeline
    participant DB as Supabase
    S->>UI: Takes a photo
    UI->>F: predict_attendance(image)
    F->>F: get_face_embedding (detect, landmarks, 128-D)
    F->>DB: get_all_students
    F->>F: Train SVM and predict
    F->>F: Check distance <= 0.6
    F-->>UI: detected ids and number of faces
    alt exactly one face, recognized
        UI->>DB: get_all_students
        UI->>UI: Save student_data and rerun
    else exactly one face, unknown
        UI-->>S: Show registration form
    else zero or many faces
        UI-->>S: Show warning
    end
```

## 5. Student registration

```mermaid
flowchart TD
    A["Create Account"] --> B{"Name entered?"}
    B -- No --> W["Warning"]
    B -- Yes --> C["get_face_embedding"]
    C --> D{"Face captured?"}
    D -- No --> E["Error"]
    D -- Yes --> F{"Voice recorded?"}
    F -- No --> I["create_student"]
    F -- Yes --> G["get_voice_embedding"]
    G --> H{"Clear enough?"}
    H -- No --> R["Show reason and stop"]
    H -- Yes --> I
    I --> J["train_classifier clears cached models"]
    J --> K["Dashboard"]
```

## 6. Student dashboard

```mermaid
flowchart TD
    A["student_dashboard()"] --> V{"Voice saved?"}
    V -- No --> V1["Warning and Add Voice"]
    V -- Yes --> V2["Update Voice"]
    V1 --> J{"join_code waiting?"}
    V2 --> J
    J -- Yes --> J1["join_subject_dialog"]
    J -- No --> Q["get_student_subject"]
    J1 --> Q
    Q --> E{"Any subject?"}
    E -- No --> N["Show not enrolled message"]
    E -- Yes --> L["get_student_attendance and get_teacher_names"]
    L --> C["Count total and present per subject"]
    C --> K["subject_card for each subject"]
```

`percentage = present / total x 100`, rounded to one decimal. It is 0 when there are no classes.

## 7. Enroll, join and unenroll

```mermaid
sequenceDiagram
    participant S as Student
    participant D as Dialog
    participant DB as Supabase
    S->>D: Enroll with a code, or open a QR link
    D->>DB: Find subject by code
    alt code not found
        D-->>S: Warning
    else found
        D->>DB: Check subject_students
        alt already enrolled
            D-->>S: Already enrolled
        else new
            S->>D: Enroll Now or Join Now
            D->>DB: enroll_student_to_subject
            D-->>S: Success and rerun
        end
    end
```

- Manual enroll checks the database after the button click. The join popup checks first, then shows **Join Now**.
- **Unenroll** asks for confirmation and deletes only the enrollment row. Old attendance logs stay in the database and show again if the student rejoins.

## 8. Add or update voice

```mermaid
sequenceDiagram
    participant S as Student
    participant D as voice_enroll_dialog
    participant V as voice_pipeline
    participant DB as Supabase
    S->>D: Records and clicks Save Voice
    D->>V: get_voice_embedding(audio)
    V->>V: check_voice_quality
    alt poor recording
        V-->>D: Reason
        D-->>S: Record again
    else clear
        V-->>D: 256-D embedding
        D->>DB: update_student_voice
        D->>D: Update student_data
        D-->>S: Voice saved
    end
```

Quality checks run in this order: length, distortion, loudness, background noise, amount of speech. The first failure is shown.

## 9. Teacher register and login

```mermaid
flowchart TD
    subgraph Register
        R1["Register Now"] --> R2{"Passwords match and fields filled?"}
        R2 -- No --> R3["Error"]
        R2 -- Yes --> R4{"check_teacher_exists"}
        R4 -- Taken --> R3
        R4 -- Free --> R5["hash_pass with bcrypt"]
        R5 --> R6["create_teacher"]
    end
    subgraph Login
        L1["Login"] --> L2["teacher_login"]
        L2 --> L3{"check_pass"}
        L3 -- Wrong --> L4["Invalid username or password"]
        L3 -- Correct --> L5["Save teacher_data and open dashboard"]
    end
    R6 --> L1
```

## 10. Create, share and delete a subject

```mermaid
flowchart TD
    A["Create New Subject"] --> B{"All fields filled?"}
    B -- No --> W["Warning"]
    B -- Yes --> C["Code and section to upper case"]
    C --> D{"check_subject_code_exists"}
    D -- Yes --> E["Choose another code"]
    D -- No --> F["create_subjects"]
```

**Share:** `share_subject_dialog` builds `APP_URL/?join-code=CODE`, then `segno` draws the QR image.

```mermaid
sequenceDiagram
    participant T as Teacher
    participant D as delete dialog
    participant DB as Supabase
    T->>D: Delete
    D-->>T: Warning
    T->>D: Yes, Delete
    D->>DB: Check teacher owns the subject
    D->>DB: Delete attendance_logs
    D->>DB: Delete subject_students
    D->>DB: Delete subject
    D->>D: clear_pending
    D-->>T: Deleted
```

The three deletes run one after another, not as a single transaction.

## 11. Face attendance

```mermaid
sequenceDiagram
    participant T as Teacher
    participant UI as teacher_screen
    participant F as face_pipeline
    participant R as attendance_result_dialog
    T->>UI: Add class photos
    T->>UI: Run Face Analysis
    loop each photo
        UI->>F: predict_attendance(photo)
        F-->>UI: Recognized student ids
    end
    UI->>R: add_to_pending(subject, ids with photo numbers)
    UI->>R: Open review dialog
```

## 12. Voice attendance

```mermaid
sequenceDiagram
    participant T as Teacher
    participant D as voice_attendance_dialog
    participant V as voice_pipeline
    participant DB as Supabase
    T->>D: Records the class and clicks Analyze Audio
    D->>DB: Enrolled students with voice embeddings
    D->>V: process_bulk_audio
    V->>V: Split on silence
    loop each part of 0.5 s or more
        V->>V: Embed and identify_speaker (score >= 0.65)
    end
    V-->>D: Best score per student
    D->>D: add_to_pending
    D-->>T: Review in the same popup
```

Each part of the recording is matched to one student only, so students should speak one at a time with a short pause.

## 13. Review and save

```mermaid
flowchart TD
    A["pending_attendance for the subject"] --> B["Load enrolled students"]
    B --> C["Present = manual choice, else found by face or voice"]
    C --> D["data_editor: teacher ticks or unticks"]
    D --> E{"Button"}
    E -- Discard --> F["clear_pending"]
    E -- Add more --> G["Keep manual changes and close"]
    E -- Confirm and Save --> H["One row per student, same timestamp"]
    H --> I["create_attendance"]
    I --> J["clear_pending and clear photos"]
```

Shape of the pending data:

```python
{subject_id: {"sources": {student_id: ["photo 1", "voice 0.82"]},
              "manual":  {student_id: False},
              "version": 2}}
```

- `sources` only grows, so face and voice add up.
- `manual` stores rows the teacher changed before pressing **Add more**. It wins over `sources`.
- `version` refreshes the table after new results.
- `saved_today` shows a warning if the subject already has attendance with the same date.

## 14. Attendance records

```mermaid
flowchart LR
    A["get_attendance_for_teacher"] --> B["Format time, student, subject, status"]
    B --> C["Filter by subject"]
    C --> D["Filter by status"]
    D --> E["Table"]
    E --> F["Download CSV"]
```

## 15. Database query reference

| Function | Table | Action |
|---|---|---|
| `check_teacher_exists` | teachers | Select by username |
| `create_teacher` | teachers | Insert |
| `teacher_login` | teachers | Select by username |
| `get_teacher_names` | teachers | Select id and name |
| `get_all_students` | students | Select all |
| `create_student` | students | Insert |
| `update_student_voice` | students | Update voice embedding |
| `check_subject_code_exists` | subjects | Select by code |
| `create_subjects` | subjects | Insert |
| `get_teacher_subjects` | subjects | Select with student count and class timestamps |
| `delete_subject` | subjects and child tables | Ownership check, then delete |
| `enroll_student_to_subject` | subject_students | Insert |
| `unenroll_student_to_subject` | subject_students | Delete |
| `get_student_subject` | subject_students | Select with subject |
| `get_student_attendance` | attendance_logs | Select by student |
| `create_attendance` | attendance_logs | Insert many |
| `get_attendance_for_teacher` | attendance_logs | Select with subject and student, newest first |

Some dialogs (join, enroll, voice attendance, review) also query Supabase directly without a `db.py` function.
