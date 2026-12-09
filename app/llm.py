"""Groq chat models, wrapped as LangChain chat models (so LangGraph can use them)."""
from functools import lru_cache

from langchain_groq import ChatGroq

from app.config import GROQ_API_KEY, GROQ_MODEL, REASONING_MODEL


def _check_key() -> None:
    if not GROQ_API_KEY or GROQ_API_KEY.startswith("your_"):
        raise RuntimeError("GROQ_API_KEY is missing: put your Groq key in .env (see .env.example).")


@lru_cache
def agent_llm() -> ChatGroq:
    """The 'brain' of the agent: decides which tool to call next (needs tool-calling support)."""
    _check_key()
    return ChatGroq(model=GROQ_MODEL, api_key=GROQ_API_KEY, temperature=0, max_retries=2)


@lru_cache
def reasoning_llm() -> ChatGroq:
    """Used only inside the llm_reasoning tool: a model that is good at step-by-step thinking."""
    _check_key()
    return ChatGroq(model=REASONING_MODEL, api_key=GROQ_API_KEY, temperature=0, max_retries=2)
