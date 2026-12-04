# ✈️ AI Travel Agent

An AI travel agent built with **LangGraph** that turns a simple trip request into a budget-friendly,
day-wise travel plan, and books only after the user approves it.

> **Status: In Progress.** The full agent flow works. Flights and hotels currently use sample data;
> real flight and hotel data (Duffel API) and a live deployment are coming next.

## What it does

- **Understands normal language:** "Delhi se Goa, 2 log, budget 60000, beaches pasand hain"
  (English, Hindi or Hinglish).
- **Asks for missing details:** if dates or budget are missing, or a date is in the past, the agent asks again.
- **Searches in parallel:** flights, hotels and activities are searched at the same time.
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
- **Human approval before booking.** The `review` step uses a LangGraph `interrupt`, so the graph pauses
  and there is no path to `book` without the user's approval.
- **The question step is a separate node.** When LangGraph resumes after a pause, it re-runs the paused
  node. Keeping the pause in its own small node avoids calling the LLM again.

## Tech stack

Python · LangGraph · LangChain · Google Gemini · Pydantic · Streamlit · pytest

## Run it locally

```bash
git clone https://github.com/shreyagautam1526/ai-travel-agent.git
cd ai-travel-agent
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your API key, then:

```bash
pytest -v                # tests use a fake LLM, so no API key is needed
streamlit run app.py     # opens the app in your browser
```

## Project structure

```
travel_agent/
├── state.py       # trip details and graph state
├── nodes.py       # each step of the agent
├── graph.py       # connects the steps into a graph
├── budget.py      # picks flight and hotel within budget
├── runner.py      # starts and resumes the graph
└── providers/     # flights, hotels, activities (sample data for now)
app.py             # Streamlit chat app
cli.py             # terminal version
tests/             # tests with a fake LLM
```

## Roadmap

- [x] Agent flow with LangGraph, sample data, chat app and tests
- [ ] Real flight and hotel data with the Duffel API (test mode)
- [ ] Save trips in a database
- [ ] Deploy on Streamlit Community Cloud
