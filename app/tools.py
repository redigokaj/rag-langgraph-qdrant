"""
STEP 3 — The agent's tools.

A LangChain tool is a plain Python function + the @tool decorator. The function name,
its type hints and its DOCSTRING are sent to the LLM as the tool description, so the
docstring is effectively a prompt: it tells the model WHEN to use the tool.

Three tools, three kinds of knowledge:
  1. company_knowledge_search -> private corporate data (Qdrant)   — "what do WE know?"
  2. wikipedia_search         -> public world knowledge (Wikipedia) — "what does the WORLD know?"
  3. llm_reasoning            -> thinking: math, comparisons, plans — "what does it MEAN?"
"""
import json

import wikipedia
from langchain_community.utilities import WikipediaAPIWrapper
from langchain_core.tools import tool

from app import vectorstore
from app.llm import reasoning_llm

# Wikipedia asks API clients for a descriptive User-Agent. The `wikipedia` package's default
# one is shared by everybody using it, and Wikipedia rate-limits it (HTTP 429).
wikipedia.set_user_agent("rag-langgraph-qdrant/0.1 (LangGraph learning project)")
_wiki = WikipediaAPIWrapper(top_k_results=2, doc_content_chars_max=2500)


@tool
def company_knowledge_search(query: str) -> str:
    """Search the PRIVATE knowledge base of Lorem Car Motors (LCM), a supplier of Formula 1
    car equipment. Use it for anything about LCM: products, product codes, prices, discounts,
    customer teams and contracts, employees and roles, sites, R&D projects, wind tunnel,
    quality/warranty rules, HR and travel policies. This data is NOT on Wikipedia.
    Write a short, specific query (e.g. 'Libeccio rear wing price').
    """
    hits = vectorstore.search(query, k=4)
    return json.dumps(
        [{"source": h["source"], "section": h["section"], "score": h["score"], "text": h["text"]} for h in hits],
        ensure_ascii=False,
    )


@tool
def wikipedia_search(query: str) -> str:
    """Search Wikipedia for PUBLIC general knowledge: Formula 1 rules and history, racing
    technology (DRS, ERS, halo, carbon brakes, ground effect), real people, places, physics.
    Do NOT use it for Lorem Car Motors: the company is private and not on Wikipedia.
    Use a short topic as query (e.g. 'Drag reduction system').
    """
    try:
        return _wiki.run(query) or "No Wikipedia results."
    except Exception as e:                       # network errors etc. -> tell the agent, don't crash
        # Say clearly what to do next, or the agent keeps retrying with new queries.
        return (f"Wikipedia is unavailable right now ({type(e).__name__}). Do not call wikipedia_search "
                "again: answer with the other tools and say that Wikipedia could not be reached.")


@tool
def llm_reasoning(problem: str) -> str:
    """Think step by step about a problem: arithmetic (prices, discounts, totals, percentages),
    comparisons, unit conversions, pros/cons, or combining facts found by the other tools.
    This tool has NO access to any data: put ALL the needed facts and numbers into `problem`.
    """
    response = reasoning_llm().invoke([
        ("system", "You are a careful analyst. Reason step by step using ONLY the facts given. "
                   "Show the key steps briefly, then end with a line 'RESULT: ...'. "
                   "If facts are missing, say exactly which ones."),
        ("user", problem),
    ])
    return response.content


TOOLS = [company_knowledge_search, wikipedia_search, llm_reasoning]
