import json
import os
import time
import logging
from typing import Optional, TypedDict
from dataclasses import dataclass, field

import httpx
import google.generativeai as genai
from langgraph.graph import StateGraph, END

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("country-agent")


MODEL          = "gemini-2.5-flash"
COUNTRIES_API  = "https://restcountries.com/v3.1/name"
MAX_TOKENS_INTENT = 300
MAX_TOKENS_SYNTH  = 500
 
genai.configure(api_key=os.environ.get("GEMINI_API_KEY", "AIzaSyCwLf8x2yN0IxZQBIJ80dFOWFlaIkfSHeA"))
model = genai.GenerativeModel(MODEL)


class AgentState(TypedDict):
    user_query:   str
    intent:       Optional[dict]
    country_data: Optional[dict]
    answer:       Optional[str]
    error:        Optional[str]
    latency_ms:   Optional[int]


def intent_parser(state: AgentState) -> AgentState:
    """
    LangGraph Node 1: Parse user intent using gemini.
    Extracts country name and relevant fields from natural language.
    """
    logger.info("[NODE 1] Intent Parser — query: %s", state["user_query"])

    SYSTEM = """You are the Intent Parser node inside a LangGraph pipeline for a Country Information Agent.

Your job is to extract structured intent from a natural language query.

Return ONLY valid JSON. No markdown fences. No extra text.

{
  "country": "<country name or null if unclear>",
  "fields": ["capital", "population"],
  "summary": "User wants the capital and population of Germany"
}

Allowed field values (pick only those relevant to the query):
- capital       : capital city
- population    : population count
- currency      : currency name and code
- languages     : official languages
- region        : geographic region / subregion
- area          : land area in km²
- timezones     : timezone identifiers
- borders       : bordering country codes
- calling_code  : international dialing code
- flag          : emoji flag

Rules:
- If user asks generally about a country → return ALL fields.
- If country is ambiguous or missing → set "country" to null.
- Always include "summary" as a one-line description.
"""

    response = model.generate_content(
        state["user_query"],
        generation_config=genai.GenerationConfig(
            max_output_tokens=MAX_TOKENS_INTENT,
            response_mime_type="application/json"
        ),
        request_options={"timeout": 60}
    )

    raw = response.text.strip()

    try:
        intent = json.loads(raw)
        if isinstance(intent, str):
            intent = json.loads(intent)
        if not isinstance(intent, dict):
            raise ValueError("Intent parser returned JSON but it is not a dictionary.")
    except Exception as e:
        raise ValueError(f"Intent parser returned invalid format: {raw[:120]}") from e

    return {**state, "intent": intent}



def tool_invoker(state: AgentState) -> AgentState:
    """
    LangGraph Node 2: Invoke the REST Countries API.
    Fetches structured country data based on parsed intent.
    """
    intent = state["intent"]
    country = intent.get("country")

    if not country:
        raise ValueError("NO_COUNTRY_IDENTIFIED")

    logger.info("[NODE 2] Tool Invoke — GET %s/%s", COUNTRIES_API, country)

    with httpx.Client(timeout=10.0) as http:
        resp = http.get(f"{COUNTRIES_API}/{country}", params={"fullText": "false"})

    if resp.status_code == 404:
        raise ValueError(f"COUNTRY_NOT_FOUND: {country}")

    resp.raise_for_status()
    data = resp.json()

    if not data:
        raise ValueError(f"Empty API response for: {country}")

    country_data = data[0]
    logger.info(
        "[NODE 2] ✓ Fetched: %s (%s) | pop: %s",
        country_data.get("name", {}).get("common"),
        country_data.get("cca2"),
        f"{country_data.get('population', 0):,}",
    )

    return {**state, "country_data": country_data}


def synthesizer(state: AgentState) -> AgentState:
    """
    LangGraph Node 3: Synthesize a grounded answer with gemini.
    Only uses data from the API response — no hallucination.
    """
    logger.info("[NODE 3] Synthesizer — generating answer...")

    SYSTEM = """You are the Answer Synthesis node inside a LangGraph pipeline for a Country Information Agent.

Your job is to answer the user's question accurately using ONLY the structured data provided.
- Be concise: 2–4 sentences unless more detail is clearly needed.
- Format numbers with commas (e.g. 1,234,567).
- Do NOT hallucinate. If a field is missing, say "not available".
- Write in a friendly, informative tone.
"""

    cd = state["country_data"]
    payload = {
        "name": cd.get("name", {}).get("common"),
        "official": cd.get("name", {}).get("official"),
        "capital": cd.get("capital"),
        "population": cd.get("population"),
        "area": cd.get("area"),
        "region": cd.get("region"),
        "subregion": cd.get("subregion"),
        "languages": cd.get("languages"),
        "currencies": cd.get("currencies"),
        "timezones": cd.get("timezones"),
        "borders": cd.get("borders"),
        "cca2": cd.get("cca2"),
        "idd": cd.get("idd"),
    }

    user_message = (
        f'User question: "{state["user_query"]}"\n'
        f"Intent detected: {json.dumps(state['intent'])}\n"
        f"Country data from REST API: {json.dumps(payload)}\n\n"
        "Please answer the user's question based solely on this data."
    )

    response = model.generate_content(
        SYSTEM + "\n\n" + user_message,
        generation_config=genai.GenerationConfig(
            max_output_tokens=MAX_TOKENS_SYNTH,
        ),
        request_options={"timeout": 60}
    )

    answer = response.text.strip()

    return {**state, "answer": answer}



def build_graph() -> StateGraph:
    """
    Build the LangGraph StateGraph with 3 sequential nodes.
    Conditional edges handle error routing.
    """
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("intent_parser", intent_parser)
    graph.add_node("tool_invoker",  tool_invoker)
    graph.add_node("synthesizer",   synthesizer)

    # Define edges (sequential pipeline)
    graph.set_entry_point("intent_parser")
    graph.add_edge("intent_parser", "tool_invoker")
    graph.add_edge("tool_invoker",  "synthesizer")
    graph.add_edge("synthesizer",   END)

    return graph.compile()



def run_agent(user_query: str) -> dict:
    """
    Run the country agent pipeline for a given user query.

    Returns:
        dict with keys: answer, country_data, intent, error, latency_ms
    """
    graph = build_graph()
    t0 = time.perf_counter()

    initial_state: AgentState = {
        "user_query":   user_query,
        "intent":       None,
        "country_data": None,
        "answer":       None,
        "error":        None,
        "latency_ms":   None,
    }

    try:
        final_state = graph.invoke(initial_state)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        logger.info("Pipeline complete in %dms", latency_ms)
        return {**final_state, "latency_ms": latency_ms}

    except Exception as e:
        err_msg = str(e)
        latency_ms = int((time.perf_counter() - t0) * 1000)

        if isinstance(e, ValueError):
            if err_msg == "NO_COUNTRY_IDENTIFIED":
                friendly = "I couldn't identify a country in your question. Please mention a specific country name."
            elif err_msg.startswith("COUNTRY_NOT_FOUND"):
                name = err_msg.split(": ", 1)[-1]
                friendly = f"I couldn't find data for \"{name}\". Please check the spelling."
            else:
                friendly = f"An error occurred: {err_msg}"
        elif "ResourceExhausted" in type(e).__name__ or "429" in str(e):
            friendly = "I'm currently experiencing high traffic and hit my API limit. Please try again in a few seconds."
            logger.warning("Rate limit hit: %s", e)
        else:
            friendly = f"An unexpected error occurred: {err_msg}"

        logger.error("Pipeline error: %s", err_msg)
        return {**initial_state, "error": err_msg, "answer": friendly, "latency_ms": latency_ms}
