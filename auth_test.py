import streamlit as st

st.title("Auth Test")
if not getattr(st.user, "is_logged_in", False):
    st.button("Login", on_click=st.login)
    st.stop()

st.write("Logged in as:", st.user.email)
st.button("Logout", on_click=st.logout)
