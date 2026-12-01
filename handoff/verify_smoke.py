"""Run the fixed smoke-test command for a registered handoff receipt."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from receipt import read_object


def verify(task_dir):
    workspace = Path(__file__).resolve().parents[1] / "smoke-test"
    receipt = read_object(task_dir / "pending.json")
    task = read_object(task_dir / "task.json")
    if (not receipt.get("task_id") or not receipt.get("thread_id")
            or receipt != {key: task.get(key) for key in ("task_id", "thread_id")}
            or task.get("workspace") != str(workspace)):
        raise ValueError("Receipt does not match the registered smoke test")
    report = task_dir / "smoke-verification.json"
    with (task_dir / "smoke-verification.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if report.exists():
            return read_object(report)
        command = [sys.executable, "-B", "-m", "unittest", "-v"]
        run = subprocess.run(command, cwd=workspace, capture_output=True, text=True, timeout=30)
        result = {
            **receipt, "command": command, "cwd": str(workspace),
            "exit_code": run.returncode, "output": run.stdout + run.stderr,
        }
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=task_dir,
                                        delete=False) as draft:
            json.dump(result, draft, ensure_ascii=False, indent=2)
        os.replace(draft.name, report)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", type=Path)
    result = verify(parser.parse_args().task_dir)
    print(result["output"], end="")
    raise SystemExit(result["exit_code"])
