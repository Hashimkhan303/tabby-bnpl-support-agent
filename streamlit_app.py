import streamlit as st
from pathlib import Path

from app.agent import answer_question, LOG_FILE

st.set_page_config(page_title="AI Support Assistant", page_icon="💬")
st.title("💬 AI Support Assistant — Demo")
st.caption("Sample demo trained on a fintech FAQ. Ask about payments, refunds, or policies. "
           "Account-specific questions get routed to human support.")

if Path(LOG_FILE).is_file():
    with open(LOG_FILE, "rb") as f:
        st.download_button(
            label="Download conversation log (CSV)",
            data=f,
            file_name="conversation_log.csv",
            mime="text/csv",
        )

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

if prompt := st.chat_input("Ask a question..."):
    history = list(st.session_state.messages)
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = answer_question(prompt, history)
            st.write(result["reply"])

    st.session_state.messages.append({"role": "assistant", "content": result["reply"]})