"""Streamlit chat UI.  Chalane ke liye:  streamlit run app.py"""
import uuid

import streamlit as st

from travel_agent.config import TRAVEL_PROVIDER
from travel_agent.graph import build_graph
from travel_agent.runner import resume_trip, start_trip

st.set_page_config(page_title="AI Travel Agent", page_icon="✈️", layout="centered")


@st.cache_resource
def get_app():
    # Ek hi graph (aur uski memory) saare reruns mein use hoga
    return build_graph()


def new_trip():
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = [{
        "role": "assistant",
        "content": "Namaste! 🙏 Main aapka AI travel agent hoon. Bataiye kahan jaana hai?\n\n"
                   "_Example: Delhi se Goa, 15 se 19 Jan, 2 log, budget 60000, beaches aur seafood pasand hai_",
    }]
    st.session_state.pending = None    # graph kis cheez ka wait kar raha hai
    st.session_state.done = False


if "thread_id" not in st.session_state:
    new_trip()
ss = st.session_state


def show_result(result: dict):
    if result["kind"] == "done":
        ss.pending, ss.done = None, True
        ss.messages.append({"role": "assistant", "content": result["message"]})
        return
    payload = result["payload"]
    ss.pending = payload
    if payload["type"] == "review":
        content = f"{payload['summary']}\n\n---\n\n{payload['itinerary']}\n\n---\n\n**{payload['message']}**"
    else:
        content = payload["message"]
    ss.messages.append({"role": "assistant", "content": content})


def handle(user_value, shown_text: str):
    ss.messages.append({"role": "user", "content": shown_text})
    try:
        with st.spinner("Soch raha hoon... ✈️"):
            if ss.pending is None:
                result = start_trip(get_app(), ss.thread_id, user_value)
            else:
                result = resume_trip(get_app(), ss.thread_id, user_value)
        show_result(result)
    except Exception as e:
        ss.messages.append({"role": "assistant", "content": f"❌ Error: `{e}`\n\n.env file mein API key check karein."})
    st.rerun()


# ---------------- Sidebar
with st.sidebar:
    st.header("✈️ AI Travel Agent")
    st.caption(f"Provider: **{TRAVEL_PROVIDER}**" + (" (fake data, koi asli booking nahi)" if TRAVEL_PROVIDER == "mock" else ""))
    if st.button("🆕 Naya trip", width="stretch"):
        new_trip()
        st.rerun()
    st.caption(f"Thread: `{ss.thread_id[:8]}`")

# ---------------- Chat
for m in ss.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

placeholder = "Apna trip describe karo..."
if ss.pending and ss.pending["type"] == "review":
    c1, c2 = st.columns(2)
    if c1.button("✅ Approve & Book", type="primary", width="stretch"):
        handle({"action": "approve"}, "✅ Approve")
    if c2.button("❌ Cancel", width="stretch"):
        handle({"action": "cancel"}, "❌ Cancel")
    placeholder = "Ya batao kya badalna hai (e.g. 'hotel premium kar do')"
elif ss.done:
    placeholder = "Naya trip plan karne ke liye sidebar mein 'Naya trip' dabao"

if prompt := st.chat_input(placeholder, disabled=ss.done):
    if ss.pending and ss.pending["type"] == "review":
        handle({"action": "change", "text": prompt}, prompt)
    else:
        handle(prompt, prompt)