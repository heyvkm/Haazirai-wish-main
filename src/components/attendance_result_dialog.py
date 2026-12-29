import streamlit as st
import pandas as pd
from datetime import datetime

from src.database.config import supabase
from src.database.db import create_attendance

# Unsaved attendance is kept per subject, so face and voice results add up to one class:
# {subject_id: {'sources': {student_id: [..]}, 'manual': {student_id: bool}, 'version': int}}


def get_pending(subject_id):
    return st.session_state.get('pending_attendance',{}).get(subject_id)

def add_to_pending(subject_id, detected):
    """detected = {student_id: [where the student was recognized]}"""
    all_pending=st.session_state.setdefault('pending_attendance',{})
    pending=all_pending.setdefault(subject_id,{'sources':{},'manual':{},'version':0})
    for student_id,found in detected.items():
        sources=pending['sources'].setdefault(student_id,[])
        sources.extend(s for s in found if s not in sources)
    pending['version']+=1

def clear_pending(subject_id):
    st.session_state.get('pending_attendance',{}).pop(subject_id,None)

def saved_today(subject_id):
    logs=supabase.table('attendance_logs').select('timestamp').eq('subject_id',subject_id).execute().data
    today=datetime.now().strftime("%Y-%m-%d")
    return any(str(log['timestamp']).startswith(today) for log in logs)


def show_attendance_result(subject_id):
    pending=get_pending(subject_id)
    if pending is None:
        return

    enrolled=supabase.table('subject_students').select("*,students(*)").eq('subject_id',subject_id).execute().data
    if not enrolled:
        st.warning("No students enrolled in this course")
        return

    rows=[]
    for node in enrolled:
        student=node['students']
        student_id=int(student['student_id'])
        sources=pending['sources'].get(student_id,[])
        rows.append({
            "Present":pending['manual'].get(student_id,bool(sources)),
            "Name":student['name'],
            "ID":student_id,
            "Source":", ".join(sources) if sources else "-",
        })

    st.write('Review attendance. Tick or untick **Present** to correct it.')
    if saved_today(subject_id):
        st.warning("Attendance for this subject was already saved today. Saving again counts as another class.")

    edited=st.data_editor(
        pd.DataFrame(rows),
        width='stretch',
        hide_index=True,
        disabled=["Name","ID","Source"],
        key=f"attendance_editor_{subject_id}_{pending['version']}",
    )
    present={int(r['ID']):bool(r['Present']) for _,r in edited.iterrows()}

    col1,col2,col3=st.columns(3)
    with col1:
        if st.button('Discard',width='stretch'):
            clear_pending(subject_id)
            st.rerun()

    with col2:
        if st.button('Add more',width='stretch',help='Keep this and run face or voice as well'):
            # remember only the rows the teacher changed
            for row in rows:
                if present[row['ID']]!=row['Present']:
                    pending['manual'][row['ID']]=present[row['ID']]
            pending['version']+=1
            st.rerun()

    with col3:
        if st.button('Confirm & Save', width='stretch',type='primary'):
            timestamp=datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
            logs=[{'subject_id':subject_id,'student_id':student_id,'timestamp':timestamp,'is_present':is_present}
                  for student_id,is_present in present.items()]
            try:
                create_attendance(logs)
            except Exception as e:
                st.error(f'Sync failed: {e}')
                return

            clear_pending(subject_id)
            st.session_state.attendance_image=[]
            st.toast('Attendance taken')
            st.rerun()


@st.dialog("Attendance Reports",width='large')
def attendance_result_dialog(subject_id):
    show_attendance_result(subject_id)
