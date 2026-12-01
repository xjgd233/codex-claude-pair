"""Project-local Stop hook prototype. Publish one durable receipt per task."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from uuid import UUID


def read_object(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def eligible_receipt(task_dir, event):
    task = read_object(task_dir / "task.json")
    result = read_object(task_dir / "RESULT.json")
    task_id = task.get("task_id")
    workspace = task.get("workspace")
    if (
        event.get("hook_event_name") != "Stop"
        or not isinstance(workspace, str)
        or event.get("cwd") != workspace
        or not isinstance(task_id, str)
        or not task_id
        or result.get("task_id") != task_id
        or result.get("status") != "ready_for_review"
        or not (task_dir / "RESULT.md").is_file()
    ):
        return None

    try:
        thread_id = str(UUID(task["thread_id"]))
    except (KeyError, TypeError, AttributeError, ValueError):
        return None

    return {"task_id": task_id, "thread_id": thread_id}


def enqueue(task_dir, event):
    receipt = eligible_receipt(task_dir, event)
    if receipt is None:
        return False
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=task_dir, delete=False,
    ) as draft:
        path = Path(draft.name)
        try:
            json.dump(receipt, draft)
            draft.flush()
            os.fsync(draft.fileno())
            os.link(path, task_dir / "pending.json")
        except FileExistsError:
            return False
        finally:
            path.unlink()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", type=Path)
    args = parser.parse_args()
    event = json.load(sys.stdin)
    if isinstance(event, dict):
        enqueue(args.task_dir, event)
