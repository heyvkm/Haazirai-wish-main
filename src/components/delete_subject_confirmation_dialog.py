import streamlit as st
from src.database.db import delete_subject
from src.components.attendance_result_dialog import clear_pending

@st.dialog("⚠️ Confirm Delete Subject")
def delete_subject_confirm_dialog(subject_id, teacher_id, subject_name):
    st.warning(
        f"Are you sure you want to delete **{subject_name}**?"
    )

    st.info(
        "All enrolled students will be removed from this subject and all its attendance records will be permanently deleted. This cannot be undone."
    )

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Cancel", width='stretch'):
            st.rerun()

    with col2:
        if st.button("Yes, Delete",type="primary",width='stretch'):
            try:
                deleted=delete_subject(subject_id, teacher_id)
            except Exception as e:
                st.error(f"Delete failed: {e}")
                return

            if not deleted:
                st.error("Subject could not be deleted. Check database permissions.")
                return

            clear_pending(subject_id)
            st.toast(f"{subject_name} deleted successfully!",icon="✅")
            st.rerun()
