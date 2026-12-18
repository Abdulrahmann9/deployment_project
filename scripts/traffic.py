"""Generate normal requests and expected errors for the dashboard."""
import argparse
import time

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--count", type=int, default=60)
    parser.add_argument("--interval", type=float, default=2)
    args = parser.parse_args()
    if args.count < 1 or args.interval < 0:
        parser.error("count must be positive and interval cannot be negative")
    try:
        with httpx.Client(base_url=args.base_url, timeout=10) as client:
            client.get("/health").raise_for_status()
            for number in range(args.count):
                response = client.post("/tasks", json={"title": f"Practice deployment {number + 1}"})
                response.raise_for_status()
                client.get("/tasks").raise_for_status()
                client.patch(f"/tasks/{response.json()['id']}/complete").raise_for_status()
                responses = [(client.post("/tasks", json={"title": ""}), 422),
                             (client.patch("/tasks/999999999/complete"), 404)]
                for result, expected in responses:
                    if result.status_code != expected:
                        raise RuntimeError(f"Expected {expected}, received {result.status_code}")
                print(f"Round {number + 1}/{args.count}: 3 successful requests, 2 expected errors", flush=True)
                if number + 1 < args.count:
                    time.sleep(args.interval)
    except (httpx.HTTPError, RuntimeError) as exc:
        parser.exit(1, f"Traffic generation failed: {exc}\nStart the app or Compose stack first.\n")


if __name__ == "__main__":
    main()
