"""
Run the agent graph and turn every step into a simple event (a dict).

Both the CLI (app/main.py) and the API (app/api.py) use this, so the terminal and the
browser show exactly the same trace. Event types:

    {"type": "start",       "question": ...}
    {"type": "tool_call",   "node": "agent", "step": 1, "name": ..., "args": {...}}
    {"type": "tool_result", "node": "tools", "name": ..., "content": ...}
    {"type": "answer",      "node": "agent" | "final_answer", "content": <markdown>}
    {"type": "done",        "seconds": 3.2, "steps": 2}
    {"type": "error",       "message": ...}
"""
import time
import uuid
from collections.abc import Iterator

from langchain_core.messages import AIMessage, ToolMessage

from app.graph import checkpointer, graph


def stream_events(question: str, thread_id: str | None = None) -> Iterator[dict]:
    """thread_id = the conversation. Same id -> the agent remembers the earlier turns.
    No id -> a fresh one-off conversation."""
    start, steps = time.time(), 0
    config = {"configurable": {"thread_id": thread_id or uuid.uuid4().hex}}
    yield {"type": "start", "question": question}
    try:
        # Only the NEW message is passed: the checkpointer adds the saved conversation.
        # "steps": 0 resets the per-question step counter (it is not a reducer field).
        # stream_mode="updates" -> after each node finishes we get {node_name: its_output}
        for update in graph.stream({"messages": [("user", question)], "steps": 0}, config,
                                   stream_mode="updates"):
            for node, out in update.items():
                steps = out.get("steps", steps)
                for msg in out["messages"]:
                    if isinstance(msg, AIMessage) and msg.tool_calls:
                        for tc in msg.tool_calls:
                            yield {"type": "tool_call", "node": node, "step": steps,
                                   "name": tc["name"], "args": tc["args"]}
                    elif isinstance(msg, ToolMessage):
                        yield {"type": "tool_result", "node": node, "name": msg.name, "content": msg.content}
                    elif isinstance(msg, AIMessage):
                        yield {"type": "answer", "node": node, "content": msg.content}
    except Exception as e:                       # e.g. Groq errors: report them instead of crashing
        yield {"type": "error", "message": f"{type(e).__name__}: {e}"}
    yield {"type": "done", "seconds": round(time.time() - start, 1), "steps": steps}


def reset_thread(thread_id: str) -> None:
    """Forget a conversation."""
    checkpointer.delete_thread(thread_id)
