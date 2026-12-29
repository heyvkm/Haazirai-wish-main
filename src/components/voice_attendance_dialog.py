import streamlit as st
from src.pipelines.voice_pipeline import process_bulk_audio
from src.database.config import supabase
from src.components.attendance_result_dialog import show_attendance_result,add_to_pending

@st.dialog("🎤 Voice Attendance",width='large')
def voice_attendance_dialog(selected_sub_id):

    st.markdown("### Record Student's audio")
    st.info("Student should clearly say:\n\n**'I am present'** \n\nThen Ai will recognize the students")

    audio_data = st.audio_input("Record Audio")

    if st.button("Analyze Audio", type="primary", width='stretch'):
        if audio_data is None:
            st.warning("🎤 Please record an audio first.")
            st.stop()

        with st.spinner("Recognizing voice..."):

            enrolled_res=supabase.table('subject_students').select("*,students(*)").eq('subject_id',selected_sub_id).execute()
            enrolled_students=enrolled_res.data

            if not enrolled_students:
                st.warning("No students enrolled in this course")
                return

            condidates_dict={
                s['students']['student_id']:s['students']['voice_embedding']
                for s in enrolled_students if s['students'].get('voice_embedding')
            }

            if not condidates_dict:
                st.error('No enrolled students have voice profiles registered')
                return

            detected_scores=process_bulk_audio(audio_data.getvalue(),condidates_dict)

            add_to_pending(selected_sub_id,{int(sid):[f"voice {score:.2f}"] for sid,score in detected_scores.items()})
            st.session_state.voice_analyzed=selected_sub_id

    # show the result only after an analysis in this popup, never an old one
    if st.session_state.get('voice_analyzed')==selected_sub_id:
        st.divider()
        show_attendance_result(selected_sub_id)
