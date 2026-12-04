"""LangGraph graph: saare nodes ko jodta hai.

Flow:
  START → intake ─(info missing)→ ask_user → intake
               └─(info complete)→ search_flights + search_hotels + search_activities (parallel)
         → select → planner → review ─approve→ book → END
                                      ├─change → intake (dobara search + plan)
                                      └─cancel → cancelled ─new→ END
                                                           ├─back → review (pichhla plan)
                                                           └─change → intake

Graph ka diagram dekhne ke liye:  python -m travel_agent.graph
"""
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from . import nodes
from .state import TripState

SEARCH_NODES = ["search_flights", "search_hotels", "search_activities"]


def build_graph(checkpointer=None):
    g = StateGraph(TripState)

    g.add_node("intake", nodes.intake)
    g.add_node("ask_user", nodes.ask_user)
    g.add_node("search_flights", nodes.search_flights)
    g.add_node("search_hotels", nodes.search_hotels)
    g.add_node("search_activities", nodes.search_activities)
    g.add_node("select", nodes.select)
    g.add_node("planner", nodes.planner)
    g.add_node("review", nodes.review)      # Command se khud aage route karta hai
    g.add_node("book", nodes.book)
    g.add_node("cancelled", nodes.cancelled)  # Command se: naya trip / pichhla plan / change

    g.add_edge(START, "intake")
    g.add_conditional_edges("intake", nodes.route_after_intake, ["ask_user", *SEARCH_NODES])
    g.add_edge("ask_user", "intake")
    g.add_edge(SEARCH_NODES, "select")       # teeno search khatam hone ka wait
    g.add_conditional_edges("select", nodes.route_after_select, {"planner": "planner", "end": END})
    g.add_edge("planner", "review")
    g.add_edge("book", END)

    # Checkpointer ke bina interrupt kaam nahi karta (state save karni padti hai)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


if __name__ == "__main__":
    print(build_graph().get_graph().draw_mermaid())