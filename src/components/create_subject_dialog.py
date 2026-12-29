import streamlit as st
from src.database.db import create_subjects,check_subject_code_exists

@st.dialog("Create New Subject")
def create_subject_dialog(teacher_id):
    st.write("Enter the details Of new subject")
    
    sub_name = st.text_input("Subject Name", placeholder="e.g. Introduction to Computer Science")
    sub_code = st.text_input("Subject Code", placeholder="e.g. CS-101")
    sub_section = st.text_input("Section",placeholder="e.g. A")
    
    sub_name = sub_name.strip().title()
    sub_code = sub_code.strip().upper()
    sub_section = sub_section.strip().upper()
    
    st.divider()
    
    if st.button("Create Subject Now",type='primary', width='stretch'):
        if sub_name and sub_code and sub_section:
            try:
                if check_subject_code_exists(sub_code):
                    st.warning(f"Subject code {sub_code} is already used. Please choose another code.")
                    return
                create_subjects(sub_code,sub_name,sub_section,teacher_id)
                st.toast("Subject created successfully!")
                st.rerun()
            except Exception as e:
                st.error (f"Error:{str(e)}") 
        else:
            st.warning("Plz fill all the fields")
