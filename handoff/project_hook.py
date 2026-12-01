"""Check, install, or remove one task's Claude project Stop hook."""

import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys
from uuid import UUID

from queue_handoff import save_state


def configure(action, task_dir, codex):
    task_dir = task_dir.resolve(strict=True)
    task = json.loads((task_dir / "task.json").read_text())
    UUID(task["thread_id"])
    workspace = Path(task["workspace"])
    root = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=workspace, text=True,
    ).strip()
    branch = subprocess.check_output(
        ["git", "branch", "--show-current"], cwd=workspace, text=True,
    ).strip()
    if workspace != Path(root) or not branch or branch != task["branch"]:
        raise ValueError("Workspace or branch does not match the task")
    if not task_dir.is_relative_to(workspace) or not (task_dir / "TASK.md").is_file():
        raise ValueError("Task directory or TASK.md is missing from the workspace")

    settings = workspace / ".claude/settings.json"
    if settings.is_symlink() or settings.parent.is_symlink():
        raise ValueError("Refusing symlinked project settings")
    original = settings.read_text(encoding="utf-8") if settings.exists() else None
    data = json.loads(original) if original is not None else {}
    hooks = data.get("hooks", {})
    stops = hooks.get("Stop", [])
    if not isinstance(stops, list):
        raise ValueError("Project Stop settings must be a list")

    record = task_dir / "project-hook.json"
    if action == "check":
        help_text = subprocess.check_output([codex, "queue", "--help"], text=True)
        if "--thread" not in help_text or "--message" not in help_text:
            raise ValueError("Codex CLI does not support queueing by thread")
        return

    if action == "install":
        if record.exists():
            raise ValueError("Task already has a hook installation record")
        entries = {}
        for event, filename in (("Stop", "queue_handoff.py"), ("Notification", "approval_notice.py")):
            script = Path(__file__).with_name(filename).resolve()
            entry = {"hooks": [{"type": "command", "command": shlex.join(
                [sys.executable, "-B", str(script), str(task_dir), str(codex)],
            )}]}
            if event == "Notification":
                entry["matcher"] = "permission_prompt"
            existing = hooks.get(event, [])
            if not isinstance(existing, list) or entry in existing:
                raise ValueError(f"Invalid or duplicate project {event} hook")
            entries[event] = entry
            hooks[event] = [*existing, entry]
        settings.parent.mkdir(exist_ok=True)
        save_state(record, {"entries": entries, "original": original})
        data["hooks"] = hooks
        save_state(settings, data)
        return

    state = json.loads(record.read_text())
    before = json.loads(state["original"]) if state["original"] is not None else {}
    entries = state["entries"] if "entries" in state else {"Stop": state["entry"]}
    changed = False
    for event, entry in entries.items():
        current = hooks.get(event, [])
        if current.count(entry) > 1:
            raise ValueError("Duplicate hook entries require manual review")
        if entry in current:
            current.remove(entry)
            changed = True
            if not current and event not in before.get("hooks", {}):
                hooks.pop(event)
    if not changed:
        return
    if not hooks and "hooks" not in before:
        data.pop("hooks")
    if not data and state["original"] is None:
        settings.unlink()
    else:
        save_state(settings, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "install", "remove"])
    parser.add_argument("task_dir", type=Path)
    parser.add_argument("codex", type=Path)
    arguments = parser.parse_args()
    configure(arguments.action, arguments.task_dir, arguments.codex)
    print(f"{arguments.action}: OK")
