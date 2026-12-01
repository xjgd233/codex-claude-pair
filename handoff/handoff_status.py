"""Show a local handoff's recorded state without sending a message."""

import argparse
import json
from pathlib import Path

from receipt import read_object


def status(task_dir):
    task = read_object(task_dir / "task.json")
    task_id = task.get("task_id")
    if not task_id:
        raise ValueError("Missing task registration")
    result = read_object(task_dir / "RESULT.json")
    attempt = read_object(task_dir / "queue-attempt.json")
    if (task_dir / "ACCEPTANCE.md").is_file():
        return {"task_id": task_id, "state": "review_recorded"}
    if result.get("task_id") == task_id and result.get("status") == "blocked":
        return {"task_id": task_id, "state": "blocked",
                "reason": result.get("reason") or "See RESULT.md or Claude's session"}
    if attempt.get("status") in {"attempted", "queued", "unconfirmed"}:
        return {"task_id": task_id, "state": attempt["status"]}
    if (task_dir / "pending.json").is_file():
        return {"task_id": task_id, "state": "pending"}
    return {"task_id": task_id, "state": "awaiting_result"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", type=Path)
    print(json.dumps(status(parser.parse_args().task_dir), ensure_ascii=False))
