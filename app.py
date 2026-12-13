import streamlit as st
from app_controller import AppController
from ui import render_header, render_chat, render_sidebar, render_audit_trail
from session_utils import ensure_session_id

st.set_page_config(page_title="Card Dispute Assistant", page_icon="💳", layout="wide")

if "controller" not in st.session_state:
    st.session_state.controller = AppController()
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Hello! I can help you raise a dispute for a card transaction. You can provide a transaction ID, merchant name, or ask me how to get started."}
    ]
ensure_session_id(st.session_state)

render_header()
render_sidebar()
chat_tab, audit_tab = st.tabs(["💬 Chat", "📋 Audit Trail"])
with chat_tab:
    render_chat(st.session_state.messages)
    prompt = st.chat_input("Type your message...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.spinner("Processing your request..."):
            answer = st.session_state.controller.process_message(prompt, st.session_state.session_id)
        st.session_state.messages.append({"role": "assistant", "content": answer})
        st.rerun()
with audit_tab:
    render_audit_trail(st.session_state.controller.db)
