# ✈️ AI Travel Agent

An AI travel agent built with **LangGraph** that turns a simple trip request into a budget-friendly,
day-wise travel plan, and books only after the user approves it.

> **Status: In Progress.** The full agent flow works with live flight and hotel prices from
> Google Flights and Google Hotels (via SerpApi). Booking is simulated. Live deployment is coming next.

## What it does

- **Talks in the user's language:** understands English, Hinglish and Hindi, and replies in the same
  language the user writes in, e.g. "Delhi se Goa, 2 log, budget 60000, beaches pasand hain" gets a
  Hinglish plan, and "Delhi to Goa, 2 people, budget 60000" gets an English one.
- **Asks for missing details:** if dates or budget are missing, or a date is in the past, the agent asks again.
- **Searches in parallel:** flights, hotels and activities are searched at the same time.
- **Uses live prices:** flight and hotel prices come from Google Flights and Google Hotels. If live data
  is not available (no key, monthly limit reached, network error), the app switches to sample data and
  tells the user.
- **Stays within budget:** picks the best flight and hotel for the budget and shows a cost breakdown.
- **Plans day by day:** morning, afternoon and evening plans based on the user's interests.
- **Waits for approval:** nothing is booked until the user clicks **Approve**.
- **Handles changes:** "make the hotel premium" re-plans the trip.

## How it works

```mermaid
flowchart TD
    A[User message] --> B[intake: extract trip details]
    B -->|details missing| C[ask_user: pause and ask]
    C --> B
    B -->|details complete| D[search_flights]
    B --> E[search_hotels]
    B --> F[search_activities]
    D --> G[select: best options within budget]
    E --> G
    F --> G
    G --> H[planner: day-wise itinerary]
    H --> I{review: user decides}
    I -->|approve| J[book]
    I -->|change| B
    I -->|cancel| K[cancelled]
```

**Key design decisions**

- **Money is calculated in Python, not by the LLM.** LLMs can make mistakes with numbers, so flight and hotel
  selection and the budget breakdown are plain Python code. The LLM only extracts trip details and writes
  the itinerary.
- **Live data with a safe backup.** Each search has a sample-data backup, so the app keeps working when the
  free monthly search limit runs out. Flight prices are searched for 1 adult so the price is always per
  person, and the total is calculated in Python.
- **Human approval before booking.** The `review` step uses a LangGraph `interrupt`, so the graph pauses
  and there is no path to `book` without the user's approval.
- **Language is detected, not hard-coded.** The LLM detects the language of each message while
  extracting trip details. All fixed messages live in `texts.py` in English and Hinglish, and a test
  checks that every message exists in both. Short replies like "15 Jan, 60000" keep the current language.
- **The question step is a separate node.** When LangGraph resumes after a pause, it re-runs the paused
  node. Keeping the pause in its own small node avoids calling the LLM again.

## Tech stack

Python · LangGraph · LangChain · Google Gemini · SerpApi (Google Flights, Google Hotels) · Pydantic · Streamlit · pytest

## Run it locally

```bash
git clone https://github.com/shreyagautam1526/ai-travel-agent.git
cd ai-travel-agent
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your API keys (Google AI Studio for Gemini, serpapi.com for travel data).
To run without a SerpApi key, set `TRAVEL_PROVIDER=mock`. Then:

```bash
pytest -v                # tests use a fake LLM and fake travel data, so no API key is needed
streamlit run app.py     # opens the app in your browser
```

## Project structure

```
travel_agent/
├── state.py       # trip details and graph state
├── nodes.py       # each step of the agent
├── graph.py       # connects the steps into a graph
├── budget.py      # picks flight and hotel within budget
├── texts.py       # all agent messages in English and Hinglish
├── runner.py      # starts and resumes the graph
└── providers/     # flights, hotels (live via SerpApi, with sample data backup), activities
app.py             # Streamlit chat app
cli.py             # terminal version
tests/             # tests with a fake LLM
```

## Roadmap

- [x] Agent flow with LangGraph, sample data, chat app and tests
- [x] Live flight and hotel prices (Google Flights and Google Hotels via SerpApi)
- [ ] Save trips in a database
- [ ] Deploy on Streamlit Community Cloud