"""UI aur CLI dono isi helper se graph chalate hain."""
from langgraph.types import Command


def _config(thread_id: str) -> dict:
    # thread_id = ek conversation. Resume hamesha usi thread_id se karna hai.
    return {"configurable": {"thread_id": thread_id}}


def _result(app, thread_id: str, output: dict) -> dict:
    interrupts = output.get("__interrupt__")
    if interrupts:
        return {"kind": "interrupt", "payload": interrupts[0].value}
    state = app.get_state(_config(thread_id)).values
    return {"kind": "done", "message": state.get("final_message", ""), "state": state}


def start_trip(app, thread_id: str, text: str, prefs: dict | None = None) -> dict:
    """Naya trip: user ka pehla message (aur form ki preferences) graph mein daalo.
    Chat mein likhi baat form se zyada important hai: LLM form wali prefs se shuru karke
    message ke hisaab se badalta hai."""
    start = {"user_input": text, "prefs": dict(prefs or {})}
    return _result(app, thread_id, app.invoke(start, _config(thread_id)))


def resume_trip(app, thread_id: str, answer) -> dict:
    """Ruke hue graph ko user ke jawab ke saath aage badhao."""
    return _result(app, thread_id, app.invoke(Command(resume=answer), _config(thread_id)))