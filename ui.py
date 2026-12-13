import streamlit as st


def render_header():
    st.title("💳 Card Dispute Intake Assistant")
    st.caption("A task-oriented conversational AI demo using synthetic banking data.")
    st.info("Demo only: no real bank account, card network, or payment system is connected.")


def render_sidebar():
    with st.sidebar:
        st.header("How to use")
        st.markdown(
            "- Start with a transaction ID, e.g. `TXN1001`.\n"
            "- Or search using a merchant name, e.g. `Northstar Store`.\n"
            "- Explain why you are disputing it.\n"
            "- Review the generated mock case ID."
        )
        st.markdown("**Sample transaction IDs**")
        st.code("TXN1001\nTXN1002\nTXN1003\nTXN1004\nTXN1005")
        if st.button("Start a new conversation"):
            st.session_state.messages = [{
                "role": "assistant",
                "content": "Hello! I can help you raise a dispute for a card transaction. Please provide a transaction ID or merchant name."
            }]
            st.session_state.controller.reset(st.session_state.session_id)
            st.rerun()


def render_chat(messages):
    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])


def render_audit_trail(db):
    st.subheader("Application Audit Trail")
    st.caption("Recorded application events. Raw chat messages are not stored in this log.")
    col1, col2 = st.columns(2)
    with col1:
        transaction_filter = st.text_input("Filter by transaction ID", placeholder="e.g. TXN1001")
        event_options = ["All"] + sorted({r["event_type"] for r in db.get_audit_logs(limit=2000)})
        event_filter = st.selectbox("Event type", event_options)
    with col2:
        case_filter = st.text_input("Filter by case ID", placeholder="e.g. DSP000001")
        outcome_filter = st.selectbox("Outcome", ["All", "SUCCESS", "NOT_FOUND", "REJECTED", "FAILED"])

    logs = db.get_audit_logs(
        transaction_id=transaction_filter or None,
        case_id=case_filter or None,
        event_type=event_filter,
        outcome=outcome_filter,
        limit=500,
    )
    st.caption(f"Showing {len(logs)} event(s), newest first (maximum 500 displayed).")
    if logs:
        st.dataframe(logs, use_container_width=True, hide_index=True)
        csv_data = __import__("pandas").DataFrame(logs).to_csv(index=False).encode("utf-8")
        st.download_button("Download filtered audit trail (CSV)", csv_data,
                           file_name="card_dispute_audit_trail.csv", mime="text/csv")
    else:
        st.info("No audit events match these filters.")
