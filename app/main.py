"""
STEP 5 — Run the agent from the terminal and watch every step.

    uv run python -m app.main "What does the Libeccio rear wing cost with a 12% discount?"
    uv run python -m app.main            # interactive mode
    uv run python -m app.main --demo     # run the example questions
    uv run python -m app.main --graph    # print the graph as a Mermaid diagram
"""
import sys
import uuid

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from app.runner import stream_events

console = Console()   # rich renders Markdown (headings, bold, lists, tables, code) in the terminal

DEMO_QUESTIONS = [
    # 1 tool: company knowledge
    "Who is the Chief Aerodynamicist at Lorem Car Motors and when did they join?",
    # 1 tool: Wikipedia
    "In which year was the halo cockpit protection device introduced in Formula 1?",
    # company + reasoning
    "Halcyon Racing wants 2 Nucleo ECUs and 2 Bora steering wheels. What is the total price after the volume discount?",
    # wikipedia + company
    "What is DRS in Formula 1, and which Lorem Car Motors product supports it?",
    # company + wikipedia + reasoning
    "Compare the energy density of the Aurora ERS battery with a typical lithium-ion battery from Wikipedia. How many times higher is it?",
    # out of scope: must not invent
    "What is the salary of Elena Lorem?",
]


def short(text: str, n: int = 300) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n] + " …"


def ask(question: str, thread_id: str | None = None) -> str:
    """Print every event of the agent run: the trace, then the Markdown answer."""
    answer = ""
    for ev in stream_events(question, thread_id):
        t = ev["type"]
        if t == "start":
            console.print(f"\n[bold]❓ {question}[/]", markup=True, highlight=False)
        elif t == "tool_call":
            console.print(f"  \\[{ev['node']}] → {ev['name']}({ev['args']})", style="yellow", highlight=False)
        elif t == "tool_result":
            console.print(f"  \\[{ev['node']}] ← {ev['name']}: {short(ev['content'])}", style="bright_black",
                          highlight=False)
        elif t == "answer":
            answer = ev["content"]
            console.print(Panel(Markdown(answer), title=f"✅ answer \\[{ev['node']}]",   # \[ = literal bracket
                                title_align="left", border_style="green"))
        elif t == "error":
            console.print(f"  ❌ {ev['message']}", style="red", highlight=False)
        elif t == "done":
            console.print(f"  ({ev['seconds']}s, {ev['steps']} agent steps)", style="dim")
    return answer


def main() -> None:
    args = sys.argv[1:]
    if args == ["--graph"]:
        from app.graph import graph
        print(graph.get_graph().draw_mermaid())
    elif args == ["--demo"]:
        for q in DEMO_QUESTIONS:
            ask(q)
    elif args:
        ask(" ".join(args))
    else:
        print("Lorem Car Motors agent — type a question (empty line to quit, /reset to start over).")
        thread_id = uuid.uuid4().hex          # one conversation: the agent remembers earlier turns
        while q := input("\n> ").strip():
            if q == "/reset":
                thread_id = uuid.uuid4().hex
                console.print("  memory cleared", style="dim")
            else:
                ask(q, thread_id)


if __name__ == "__main__":
    main()
