import streamlit as st
from src.database.db import enroll_student_to_subject
from src.database.config import supabase
import time

@st.dialog("Join Subject")
def join_subject_dialog(join_code):
    # opened after login/registration when the app was started from a share link / QR code
    res=supabase.table('subjects').select('subject_id','name','subject_code').eq('subject_code',join_code).execute()
    if not res.data:
        st.warning(f'No subject found for code {join_code}')
        return
    
    subject=res.data[0]
    student_id=st.session_state.student_data['student_id']
    
    check=supabase.table('subject_students').select('*').eq('subject_id',subject['subject_id']).eq('student_id',student_id).execute()
    if check.data:
        st.info(f"You are already enrolled in {subject['name']}")
        return
    
    st.write(f"Do you want to join **{subject['name']}** ({subject['subject_code']})?")
    if st.button('Join Now',type='primary',width='stretch'):
        enroll_student_to_subject(student_id,subject['subject_id'])
        st.success('Succesfully enrolled!')
        time.sleep(1)
        st.rerun()


@st.dialog("Enroll in Subject")
def enroll_dialog():
    st.write('Write the subject code to enroll')
    join_code=st.text_input('Subject Code',placeholder='Eg. CS101').strip().upper()
    
    if st.button('Enroll Now',type='primary',width='stretch'):
        if join_code:
            res=supabase.table('subjects').select('subject_id','name','subject_code').eq('subject_code',join_code).execute()
            if res.data:
                subject=res.data[0]
                student_id=st.session_state.student_data['student_id']
                
                check=supabase.table('subject_students').select('*').eq('subject_id',subject['subject_id']).eq('student_id',student_id).execute()
                if check.data:
                    st.warning('You are already enrolled')
                else:
                    enroll_student_to_subject(student_id,subject['subject_id'])
                    st.success('Succesfully enrolled!')
                    time.sleep(1)
                    st.rerun()
            else:
                st.warning('Plz enter a valid subject code!')
        else:
            st.warning('Plz enter a subject code')
    
    
   