from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import time

from agent import run_agent

app = FastAPI(
    title="Country Intelligence Agent",
    description="LangGraph-powered multi-step agent for country information",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)

class AskRequest(BaseModel): 
    query: str = Field(..., min_length=2, max_length=500, example="What is the population of Germany?")


class AskResponse(BaseModel):
    answer:      str
    country:     Optional[str]
    country_data: Optional[dict]
    intent:      Optional[dict]
    latency_ms:  Optional[int]
    error:       Optional[str]


@app.get("/health")
def health():
    return {"status": "ok", "service": "country-intelligence-agent"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest):
    """
    Run the 3-node LangGraph pipeline:
      1. Intent Parser  — extract country + fields
      2. Tool Invoker   — call REST Countries API
      3. Synthesizer    — generate grounded answer
    """
    result = run_agent(body.query)

    return AskResponse(
        answer=result.get("answer", "No answer generated."),
        country=result.get("country_data", {}).get("name", {}).get("common") if result.get("country_data") else None,
        country_data=result.get("country_data"),
        intent=result.get("intent"),
        latency_ms=result.get("latency_ms"),
        error=result.get("error"),
    )
