# ✈️ AI Travel Agent

An AI travel agent built with **LangGraph** that turns a simple trip request into a budget-friendly,
day-wise travel plan, and books only after the user approves it.

**🔗 Live demo:**
https://ai-travel-agent-shreya.streamlit.app/
&nbsp;·&nbsp; Booking is simulated (no real tickets are booked).

![How the AI Travel Agent works](docs/architecture.png)

![AI Travel Agent screenshot](docs/screenshot.png)

## What it does

- **Talks in the user's language:** understands English, Hinglish and Hindi, and replies in the same
  language the user writes in, e.g. "Delhi se Goa, 2 log, budget 60000, beaches pasand hain" gets a
  Hinglish plan, and "Delhi to Goa, 2 people, budget 60000" gets an English one.
- **Asks for missing details:** if dates or budget are missing, or a date is in the past, the agent asks again.
- **Searches in parallel:** flights, hotels and activities are searched at the same time.
- **Uses live prices:** flight and hotel prices come from Google Flights and Google Hotels. If live data
  is not available (no key, monthly limit reached, network error), the app switches to sample data and
  tells the user.
- **Stays within budget:** picks the best flight and hotel for the budget and shows a cost breakdown
  with a chart, including how the daily cost is calculated (e.g. ₹1,200 × 2 people × 5 days).
- **Suggests how to save:** if the trip costs more than the budget, it shows ways to save (budget hotel,
  one night shorter, or train/bus instead of flights) with the amount saved. One click re-plans the trip.
  Train/bus fares are shown only as estimates, with links to IRCTC and redBus.
- **Shows famous places:** top sights at the destination from Google, with photos and ratings. Places that
  match the user's interests are marked and the day-wise plan is built around them.
- **Handles small cities:** if there are no flights from a small airport (e.g. Agra), it searches from the
  nearest big airport (e.g. Delhi) and tells the user.
- **Plans around your preferences:** a sidebar form for food (veg / non-veg), pace, hotel type and
  interests. The plan starts by explaining how it fits these preferences, and changing the form
  re-plans the current trip.
- **Plans day by day:** morning, afternoon and evening plans, shown as one tab per day.
- **Waits for approval:** nothing is booked until the user clicks **Approve**.
- **Handles changes:** "make the hotel premium" re-plans the trip. After cancelling, the user can start
  a new trip, see the previous plan again, or change something.
- **Adds the trip to Google Calendar:** one-click "Add to Google Calendar" links for flights, the hotel stay
  and each day, plus an `.ics` file to import the whole trip at once. No Google sign-in needed.
- **Protects the free API limits:** the public demo allows a fixed number of agent steps per visit.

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
- **Savings are calculated, not guessed.** The savings suggestions also come from Python code. The LLM is
  never asked to estimate prices.
- **The question step is a separate node.** When LangGraph resumes after a pause, it re-runs the paused
  node. Keeping the pause in its own small node avoids calling the LLM again.

## Tech stack

Python · LangGraph · LangChain · Google Gemini · SerpApi (Google Flights, Google Hotels, Google Top Sights) · Pydantic · Streamlit · pytest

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
├── savings.py     # ways to save when the trip is over budget
├── texts.py       # all agent messages in English and Hinglish
├── calendar_export.py  # Google Calendar links and .ics file
├── runner.py      # starts and resumes the graph
└── providers/     # flights, hotels, famous places (live via SerpApi, with sample data backup)
app.py             # Streamlit chat app
cli.py             # terminal version
tests/             # tests with a fake LLM
```

## Roadmap

- [x] Agent flow with LangGraph, sample data, chat app and tests
- [x] Live flight and hotel prices (Google Flights and Google Hotels via SerpApi)
- [x] Famous places, savings suggestions and Google Calendar export
- [x] Deployed on Streamlit Community Cloud
- [ ] Save trips in a database