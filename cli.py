"""Terminal se agent chalao (debugging ke liye aasaan).  Chalane ke liye:  python cli.py"""
import uuid

from travel_agent.graph import build_graph
from travel_agent.runner import resume_trip, start_trip


def main():
    app = build_graph()
    thread_id = str(uuid.uuid4())
    print("✈️  AI Travel Agent (exit likho band karne ke liye)\n")
    text = input("Aap: Kahan jaana hai? > ").strip()
    if text.lower() == "exit":
        return
    result = start_trip(app, thread_id, text)

    while result["kind"] == "interrupt":
        payload = result["payload"]
        if payload["type"] == "review":
            print("\n" + payload["summary"] + "\n\n" + payload["itinerary"] + "\n")
        print(f"\nAgent: {payload['message']}")
        answer = input("Aap > ").strip()
        if answer.lower() == "exit":
            return
        result = resume_trip(app, thread_id, answer)

    print("\n" + result["message"])


if __name__ == "__main__":
    main()