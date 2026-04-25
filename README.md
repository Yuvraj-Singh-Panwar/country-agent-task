# 🌍 Country Intelligence Agent

A **production-grade AI agent** that answers questions about countries using a LangGraph multi-step pipeline.

---

## Architecture

```
User Query
    │
    ▼
┌──────────────────┐
│  Node 1          │  gemini parses intent → country name + requested fields
│  Intent Parser   │
└──────────┬───────┘
           │
           ▼
┌──────────────────┐
│  Node 2          │  Calls restcountries.com/v3.1/name/{country}
│  Tool Invoker    │  Returns structured JSON: population, capital, currency...
└──────────┬───────┘
           │
           ▼
┌──────────────────┐
│  Node 3          │  gemini synthesizes a grounded, accurate natural-language answer
│  Synthesizer     │  using ONLY the API data (no hallucination)
└──────────────────┘
    │
    ▼
Final Answer + Data Card
```

---

## Project Structure

```
country-agent/
├── frontend/
│   ├── index.html       ← Beautiful UI (open directly in browser)
│   └── agent.js         ← Full LangGraph-style pipeline in JavaScript
├── backend/
│   ├── agent.py         ← Python LangGraph pipeline
│   ├── server.py        ← FastAPI REST server
│   └── requirements.txt
├── docs/
│   └── architecture.md
└── README.md
```

---

## Quick Start

### Option A — Frontend Only (React Frontend)


```bash
cd frontend
npm install or npm i

# Run frontend server
npm run dev
```


---

### Option B — Python Backend

```bash
cd backend
pip install -r requirements.txt

# Run as API server
uvicorn server:app --reload --port 8000
```

API usage:
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"query": "What currency does Japan use?"}'
```

---

## Example Queries

| Query | What the agent does |
|-------|---------------------|
| `What is the population of Germany?` | Extracts `Germany` + `population` field, fetches API, returns formatted number |
| `What currency does Japan use?` | Extracts `Japan` + `currency`, returns JPY with name |
| `Capital and population of Brazil?` | Multi-field extraction — `capital` + `population` |
| `Tell me about India` | All fields — full country card |
| `Is France in the EU?` | Synthesizes from `regionalBlocs` data |

---

## Design Decisions

### Why LangGraph (not a single prompt)?

| Concern | Single Prompt | LangGraph Pipeline |
|---------|--------------|-------------------|
| Testability | Hard to test intent vs synthesis | Each node testable independently |
| Observability | Black box | Per-node logging + latency |
| Error handling | All-or-nothing | Fail gracefully at each node |
| Extensibility | Hard to add tools | Add new nodes without refactoring |

### Why REST Countries API?

- Free, no auth, no rate limit (reasonable use)
- Structured data → no parsing/scraping
- 250+ countries with rich fields
- CORS-friendly for browser requests

### Grounding strategy

The synthesizer node receives **only the API payload** as context. Claude cannot invent facts it doesn't receive — all answers are verifiably grounded in the live API data.

---

## Known Limitations

- **Single country per query** — multi-country comparisons not yet supported
- **English-only intent parsing** — other languages may work but are not tested
- **REST Countries data gaps** — some smaller territories have incomplete data
- **No caching** — each query hits the API fresh (add Redis for production)
- **No streaming** — responses appear after full synthesis (add SSE for UX improvement)

---

## Production Improvements (Future)

- [ ] Redis cache for country data (TTL: 24h)
- [ ] Streaming responses via Server-Sent Events
- [ ] Multi-country comparison support
- [ ] Rate limiting on the FastAPI server
- [ ] Evaluation harness with golden test cases
- [ ] Retry logic with exponential backoff for API failures
- [ ] Telemetry with OpenTelemetry / Langsmith tracing

---

## Data Source

**REST Countries API v3.1** — https://restcountries.com  
Free, open, no authentication required.