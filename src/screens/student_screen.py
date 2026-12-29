import streamlit as st
import numpy as np

from src.ui.base_layout import style_background_dashboard,style_base_layout
from src.components.header import header_dashboard
from PIL import Image

from src.pipelines.face_pipeline import predict_attendance,get_face_embedding,train_classifier
from src.pipelines.voice_pipeline import get_voice_embedding
from src.database.db import get_all_students,create_student,get_student_subject,get_student_attendance,unenroll_student_to_subject,get_teacher_names
import time

from src.components.enroll_dialog import enroll_dialog,join_subject_dialog
from src.components.subject_card import subject_card
from src.components.voice_enroll_dialog import voice_enroll_dialog
from src.components.unenroll_confirmation_dialog import unenroll_confirm_dialog
from src.components.already_registered_dialog import already_registered_dialog

def student_dashboard():
    # st.header('Student_dashboard')
    student_data=st.session_state.student_data
    student_id=student_data['student_id']
        
    c1,c2=st.columns(2,vertical_alignment='center',gap='xxlarge')
    with c1:
        header_dashboard()
    with c2:
        st.subheader(f"""Welcome, {student_data['name']}""")
        if st.button('Logout',key='loginbackbtn'):
            st.session_state['login_type']=None
            st.session_state['is_logged_in']=False
            del st.session_state.student_data
            st.rerun()
                
    st.space()

    if not student_data.get('voice_embedding'):
        st.warning("🎤 You haven't added your voice yet. Add it so that voice attendance can mark you present.")
        if st.button('Add Voice',key='add_voice',type='primary'):
            voice_enroll_dialog(student_id)
    else:
        if st.button('Update Voice',key='update_voice',type='tertiary',icon=':material/mic:'):
            voice_enroll_dialog(student_id)

    c1,c2=st.columns(2)
    with c1:
        st.header("Your Enrolled Subject")
    with c2:
        if st.button("Enroll in Subject",type='primary',width='stretch'):
            enroll_dialog()
    
    st.divider()

    # code from share link / QR: use it once, and drop it from the URL so logout goes back to home
    join_code=st.session_state.pop('join_code',None)
    if join_code:
        st.query_params.pop('join-code',None)
        join_subject_dialog(join_code)

    with st.spinner('Loading your enrolled subjects..'):
        subjects=get_student_subject(student_id)
        if not subjects:
            st.info("You are not enrolled in any subject.")
            return
        logs=get_student_attendance(student_id)
        teacher_names=get_teacher_names({s['subjects']['teacher_id'] for s in subjects})

    stats_map={}
    
    for log in logs:
        sid=log['subject_id']
        
        if sid not in stats_map:
            stats_map[sid]={"total":0,"attended":0}
            
        stats_map[sid]['total']+=1
        
        
        if log.get('is_present'):
            stats_map[sid]['attended']+=1
            
    
    cols=st.columns(2)
    for i, sub_node in enumerate(subjects):
        sub=sub_node['subjects']
        sid=sub_node['subject_id']
        
        stats=stats_map.get(sid,{"total":0,"attended":0})
        
        percentage = (
            round((stats["attended"] / stats["total"]) * 100, 1)
            if stats["total"] > 0
            else 0
        )
        
        
        def unenroll_btn():
            if st.button('Unenroll from this course', key=f"unenroll_{sub['subject_code']}", type='tertiary', width='stretch'):
                unenroll_confirm_dialog(student_id=student_id,subject_id=sid,subject_name=sub["name"])
        
             
                
          
        
        with cols[i%2]:
            subject_card(
                name=sub['name'], 
                code=sub['subject_code'], 
                section=sub['section'],
                teacher=teacher_names.get(sub['teacher_id']),
                stats=[
                    ("🗓️", "Total Classes", stats["total"]),
                    ("✅", "Present", stats["attended"]),
                    ("❌","absent", stats["total"] - stats["attended"]),
                    ("🙋‍♂️", "Attendance", f"{percentage}%"),
                ],
                footer_callback=unenroll_btn, 
                
            )
        
        
        
        
    

def student_screen():
    
    style_base_layout()
    style_background_dashboard()
    
    if "student_data" in st.session_state:
       student_dashboard()
       return  
   
     
    c1,c2=st.columns(2,vertical_alignment='center',gap='xxlarge')
    with c1:
        header_dashboard()
    with c2:
        if st.button('Go back to Home',key='loginbackbtn'):
            st.session_state['login_type']=None
            st.rerun()
            
            
    st.header('Login using FaceID',text_alignment='center')
    st.space()
    st.space()
    
    show_registration=False
    photo_src=st.camera_input("Position your face in the center")
    
    if photo_src:
        img=np.array(Image.open(photo_src))
        
        with st.spinner("AI is scanning your face..."):
            detected,all_id,num_faces=predict_attendance(img)
            
            if num_faces==0:
                st.warning('Face not found')
            elif num_faces>1:
                st.warning('Multiple faces found')
            else:
                if detected:
                    student_id=list(detected.keys())[0]
                    all_students=get_all_students()
                    student=next((s for s in all_students if s['student_id']==student_id),None)
                    
                    if student:
                        # already_registered_dialog(student)                    
                        st.session_state.is_logged_in=True
                        st.session_state.user_role='student'
                        st.session_state.student_data=student
                        st.toast(f"Welcome Back! {student['name']}")
                        time.sleep(1)
                        st.rerun() 
                        
                else:
                    st.info('face not recognized! you might be a new student!') 
                    show_registration=True
    
    if show_registration:
        with st.container(border=True):
            st.header('Register new Profile')
            new_name=st.text_input("Enter your name",placeholder='E.g. Vishal Maurya')
            new_name = new_name.strip().title()
            
            st.subheader('Optional: Voice Enrollment')
            st.info("Enroll your voice for attendance")
            
            audio_data=None
            
            try:
                audio_data=st.audio_input('Record a short phrase like I am present ,My name is Wish')
            except Exception:
                st.error('Audio Data failed')
                
            if st.button('Create Account',type='primary'):
                if new_name:
                    with st.spinner('Creating Profile..'):
                        img=np.array(Image.open(photo_src))
                        encoding=get_face_embedding(img)
                        if encoding:
                            face_emb=encoding[0].tolist()
                            
                            voice_emb=None
                            if audio_data:
                                voice_emb,problem=get_voice_embedding(audio_data.getvalue())
                                if problem:
                                    st.error(f"{problem} (Or remove the recording to skip voice for now.)")
                                    st.stop()

                            response_data=create_student(new_name,face_embedding=face_emb,voice_embedding=voice_emb)
                            
                            if response_data:
                                train_classifier()
                                st.session_state.is_logged_in=True
                                st.session_state.user_role='student'
                                st.session_state.student_data=response_data[0]
                                st.toast(f'Profile Created! Hi {new_name}')
                                time.sleep(1)
                                st.rerun()       
                        else:
                            st.error('Couldnt capture your facial feature for registration')
                            
                else:
                    st.warning('Please, enter your name!')
                    