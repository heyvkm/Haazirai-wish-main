import streamlit as st
import time

from src.pipelines.voice_pipeline import get_voice_embedding
from src.database.db import update_student_voice

@st.dialog("🎤 Voice Enrollment")
def voice_enroll_dialog(student_id):
    st.info("Record in a quiet place, for 3-4 seconds. Say: **'I am present, my name is ...'**")

    audio_data = st.audio_input("Record your voice")

    if st.button('Save Voice',type='primary',width='stretch'):
        if audio_data is None:
            st.warning("🎤 Please record an audio first.")
            return

        with st.spinner('Checking your voice..'):
            voice_emb,problem = get_voice_embedding(audio_data.getvalue())

        if problem:
            st.error(problem)
            return

        if not update_student_voice(student_id,voice_emb):
            st.error('Voice could not be saved. Check database permissions.')
            return

        st.session_state.student_data['voice_embedding']=voice_emb
        st.success('Voice saved!')
        time.sleep(1)
        st.rerun()
