# SmartTrip AI — Agentic AI Travel Planner

**SmartTrip AI** is a modern, multi-agent travel planning web application built with **Python**, **Streamlit**, the **Google Gemini API** (`google-genai`), **SQLite**, **Altair** charts, and **PyDeck** interactive maps.

Instead of relying on a single monolithic prompt, SmartTrip AI coordinates **five specialized AI agents** in a feedback-driven loop that researches your destination, calculates realistic INR budgets, designs a day-wise schedule, optimizes stop order for map routing, and automatically audits and regenerates plans if budget or schedule problems are detected.

---

## Multi-Agent Architecture

```text
User Request (Origin, Destination, Date, Days, Travellers, INR Budget, Preferences, Transport)
   │
   ▼
1. Research Agent ──────► Destination overview, weather, famous attractions, restaurants, activities
   │
   ▼
2. Budget Agent ────────► Estimated INR breakdown (Transport, Stay, Food, Activities, Contingency)
   │
   ▼
3. Itinerary Agent ─────► Day-wise time-slotted schedule clustered by neighborhood & interests
   │
   ▼
4. Route Agent ─────────► Spatial stop optimization (Haversine) + interactive PyDeck map & transit modes
   │
   ▼
5. AI Coordinator ──────► Reviews outputs, checks INR budget & schedule balance
   │                         ├─ Issues detected? ──► Feedback sent to Budget/Itinerary/Route (Regenerate)
   │                         └─ Approved? ─────────► Saved to SQLite + Displayed in Dashboard
```

### Agent Responsibilities

1. **Research Agent (`agents/research_agent.py`)**: Researches destination highlights, seasonal context, top tourist attractions, recommended restaurants across tiers, curated activities, local tips, and packing suggestions, while sanitizing geographic coordinates.
2. **Budget Agent (`agents/budget_agent.py`)**: Computes **estimated** costs in Indian Rupees (INR) divided into Transport, Accommodation, Food, Activities, and Contingency, reconciling arithmetic totals and advising cost-saving adjustments.
3. **Itinerary Agent (`agents/itinerary_agent.py`)**: Generates a logical `Day 1..N` schedule organized by time periods (`Morning`, `Afternoon`, `Evening`) and neighborhood clusters tailored to preferences and pacing.
4. **Route Agent (`agents/route_agent.py`)**: Orders stops within daily time windows using Haversine shortest-path optimization to prevent zig-zagging, calculates leg distances and transit estimates, and powers the interactive Carto Voyager travel map.
5. **AI Coordinator Agent (`agents/coordinator_agent.py`)**: Orchestrates the pipeline, performs programmatic + LLM audits (budget overruns, missing days, overloaded schedules, spend mismatches), and triggers automatic regeneration passes when needed.

> **Important Note on Costs:** All monetary figures displayed in SmartTrip AI are **AI-generated estimated planning costs in INR** based on typical travel ranges. The app **never** fabricates live flight/train ticket prices or real-time hotel availability.

---

## Project Structure

```text
smarttrip-ai/
├── app.py                        # Streamlit entrypoint, navigation, sidebar & API controls
├── config.py                     # Environment (.env) loader and app configuration
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variable template
├── .gitignore                    # Ignores .env, SQLite DBs, caches
├── README.md                     # Setup, Gemini API configuration, and usage guide
├── .streamlit/
│   └── config.toml               # Streamlit UI theme configuration
├── models/
│   ├── __init__.py
│   └── schemas.py                # Pydantic schemas for all agents, routes, and DB records
├── database/
│   ├── __init__.py
│   └── db.py                     # SQLite repository (`trips` & `agent_logs` tables)
├── services/
│   ├── __init__.py
│   ├── gemini_service.py         # Google Gemini SDK client, structured JSON, retries & error handling
│   ├── geocoding_service.py      # OpenStreetMap Nominatim lookup, coordinate validation & Haversine math
│   └── export_service.py         # Markdown & JSON itinerary exporters
├── agents/
│   ├── __init__.py
│   ├── base_agent.py             # Shared agent base class & execution timing
│   ├── research_agent.py         # Agent 1: Destination Research
│   ├── budget_agent.py           # Agent 2: INR Budget Planner
│   ├── itinerary_agent.py        # Agent 3: Day-Wise Itinerary Generator
│   ├── route_agent.py            # Agent 4: Spatial Route Optimizer & Mapper
│   └── coordinator_agent.py      # Agent 5: Master Orchestrator & Self-Correction Loop
├── components/
│   ├── __init__.py
│   ├── styles.py                 # Custom CSS styling, INR formatting, status badges
│   ├── landing.py                # Landing page, quick-start templates, live stats
│   ├── planner_form.py           # Travel planning input form & live agent progress UI
│   ├── dashboard.py              # Multi-tab travel dashboard & agent execution trace
│   ├── itinerary_view.py         # Day-wise interactive schedule cards
│   ├── budget_charts.py          # Interactive Altair charts (Donut, Comparison Bar, Daily Stack)
│   ├── map_view.py               # Interactive PyDeck travel map & stop order table
│   └── history_view.py           # SQLite trip history search, reload, export, and delete
└── tests/
    ├── __init__.py
    ├── fixtures.py
    ├── test_agents.py
    ├── test_database.py
    ├── test_services.py
    └── test_ui.py
```

---

## Setup & Installation

### 1. Create and Activate a Virtual Environment (Recommended)

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

---

## How to Configure the Gemini API Key

SmartTrip AI uses the official `google-genai` SDK and reads credentials from a `.env` file in the project root.

1. Obtain an API key from **Google AI Studio**: <https://aistudio.google.com/apikey>
2. Copy `.env.example` to `.env`:
   - **Windows (PowerShell):** `Copy-Item .env.example .env`
   - **macOS / Linux:** `cp .env.example .env`
3. Open `.env` and replace `your_gemini_api_key_here` with your real key:
   ```dotenv
   GEMINI_API_KEY=your_actual_google_gemini_api_key
   GEMINI_MODEL=gemini-2.5-flash
   DATABASE_PATH=data/smarttrip.db
   MAX_COORDINATOR_REVISIONS=1
   ```
4. Save `.env` (it is already listed in `.gitignore` so your key is never committed to Git).
5. You can also verify your key directly inside the running app using the **Test Gemini Connection** button in the sidebar.

---

## Launch the Application

From the `smarttrip-ai` project directory, run:

```bash
streamlit run app.py
```

Streamlit will open the app in your browser at `http://localhost:8501`.

---

## Running the Automated Test Suite

```bash
python -m pytest -v tests
```
