"""
STEP 4 — The agent as a LangGraph state machine.

                 ┌──────────────┐  tool calls   ┌───────┐
    START ─────▶ │    agent     │ ────────────▶ │ tools │
                 │ (LLM + tools)│ ◀──────────── │       │
                 └──────────────┘   results     └───────┘
                    │        │ step limit reached
           no tool  │        ▼
           calls    │   ┌──────────────┐
                    │   │ final_answer │  (LLM WITHOUT tools: must answer now)
                    ▼   └──────────────┘
                   END ◀───────┘

- State  = the list of messages (+ a step counter). Every node returns a partial update;
           `add_messages` appends new messages instead of overwriting the list.
- agent  = calls the LLM with the tools "bound" to it. The LLM replies either with text
           (the final answer) or with `tool_calls` (which tools to run, with which args).
- tools  = LangGraph's prebuilt ToolNode: runs the requested tools, returns ToolMessages.
- route  = a conditional edge: decides where to go after the agent node.
- final_answer = graceful exit: if the agent loops too long, answer with what was found.

MEMORY — the graph is compiled with a checkpointer. Every run is tied to a `thread_id`
(one per conversation): LangGraph saves the state after each node and, on the next run with
the same thread_id, starts from the saved messages, so the new question is appended to the
whole conversation. Earlier turns are sent to the LLM as question + final answer only
(see `history_for_llm`): old tool calls/results would just eat tokens.
"""
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from app.config import MAX_HISTORY_TURNS, MAX_STEPS
from app.llm import agent_llm
from app.tools import TOOLS

SYSTEM_PROMPT = """You are the research assistant of Lorem Car Motors (LCM), a company that builds
equipment for Formula 1 cars. Answer the user's question using your tools:
- company_knowledge_search: private LCM data (products, prices, customers, people, policies, projects).
- wikipedia_search: public general knowledge (F1 rules, history, technology, real-world facts).
- llm_reasoning: calculations, comparisons and multi-step reasoning. Pass it every fact it needs.

Rules:
- Never invent LCM facts: if company_knowledge_search does not contain it, say you don't know.
- Questions can need several tools; call one after another until you have everything.
- Do arithmetic with llm_reasoning, not in your head.
- Final answer: concise, and mention where each fact came from (LCM file name or Wikipedia).
- This is a conversation: use the earlier messages for context (the user's car, product,
  choices, names already mentioned). Resolve follow-ups like "it" or "that part" from them.
  If a request is vague, ask a short clarifying question instead of guessing."""


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    steps: int


def _last_human_index(messages: list[AnyMessage]) -> int:
    return max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=0)


def past_turns(messages: list[AnyMessage]) -> list[AnyMessage]:
    """Earlier turns only: user questions and final answers (tool calls/results dropped),
    limited to the last MAX_HISTORY_TURNS turns. Dropping old tool calls also protects
    against a turn that was stopped halfway (an AI tool call without its ToolMessage
    makes Groq fail)."""
    past = [m for m in messages[:_last_human_index(messages)]
            if isinstance(m, HumanMessage) or (isinstance(m, AIMessage) and not m.tool_calls and m.content)]
    starts = [i for i, m in enumerate(past) if isinstance(m, HumanMessage)]
    if len(starts) > MAX_HISTORY_TURNS:
        past = past[starts[-MAX_HISTORY_TURNS]:]
    return past


def history_for_llm(messages: list[AnyMessage]) -> list[AnyMessage]:
    """Condensed earlier turns + the full current turn (the agent needs its own tool results)."""
    return past_turns(messages) + messages[_last_human_index(messages):]


def agent_node(state: AgentState) -> dict:
    llm = agent_llm().bind_tools(TOOLS)
    response = llm.invoke([SystemMessage(SYSTEM_PROMPT)] + history_for_llm(state["messages"]))
    return {"messages": [response], "steps": state.get("steps", 0) + 1}


def final_answer_node(state: AgentState) -> dict:
    """Step limit reached. Build a FRESH plain-text conversation (no tool messages, no tool
    descriptions), otherwise some models still try to call a tool and Groq returns an error."""
    messages = state["messages"]
    cut = _last_human_index(messages)
    question = messages[cut].content                       # the CURRENT question, not the first one
    notes = "\n\n".join(m.content for m in messages[cut:] if isinstance(m, ToolMessage))
    earlier = "\n".join(f"{'User' if isinstance(m, HumanMessage) else 'Assistant'}: {m.content}"
                        for m in past_turns(messages))
    response = agent_llm().invoke([
        SystemMessage("Answer the question using only the research notes and the earlier conversation. "
                      "If they are not enough, say what is missing."),
        HumanMessage(f"Earlier conversation:\n{earlier or '(none)'}\n\n"
                     f"Question: {question}\n\nResearch notes:\n{notes or '(none)'}"),
    ])
    return {"messages": [AIMessage(content=response.content)]}


def route(state: AgentState) -> str:
    last = state["messages"][-1]
    if not getattr(last, "tool_calls", None):
        return END                      # plain text = final answer
    if state["steps"] >= MAX_STEPS:
        return "final_answer"           # wants more tools but we're out of steps
    return "tools"


# Conversation memory. InMemorySaver keeps every thread in RAM: it is lost when the server
# restarts (fine for a playground; swap in a SQLite/Postgres saver to persist it).
checkpointer = InMemorySaver()


def build_graph():
    g = StateGraph(AgentState)
    g.add_node("agent", agent_node)
    g.add_node("tools", ToolNode(TOOLS))
    g.add_node("final_answer", final_answer_node)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route, ["tools", "final_answer", END])
    g.add_edge("tools", "agent")        # after running tools, let the agent think again
    g.add_edge("final_answer", END)
    return g.compile(checkpointer=checkpointer)


graph = build_graph()
