"""Report the first Claude permission prompt without changing its decision."""

import argparse
import fcntl
import json
from pathlib import Path
import subprocess
import sys
from uuid import UUID

from queue_handoff import save_state
from receipt import read_object


def notify(task_dir, event, codex):
    task = read_object(task_dir / "task.json")
    if (event.get("hook_event_name") != "Notification"
            or event.get("notification_type") != "permission_prompt"
            or not task.get("workspace") or event.get("cwd") != task["workspace"]
            or not task.get("task_id") or (task_dir / "RESULT.json").exists()):
        return
    if task.get("claude_session_id") and event.get("session_id") != task["claude_session_id"]:
        return
    thread = str(UUID(task["thread_id"]))
    marker = task_dir / "approval-notice.json"
    with (task_dir / "approval-notice.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if marker.exists():
            return
        save_state(marker, {"status": "attempted"})
        message = (
            f"双代理任务 {task['task_id']}：Claude 请求人工审批。"
            "请提醒用户到 Claude Desktop 的 Code 会话查看审批。"
            "本消息只是提醒，不是验收回执。不要代替用户批准，不要修改项目，不要重新投递。"
        )
        try:
            run = subprocess.run([codex, "queue", "--thread", thread, "--message", message],
                                 capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired) as error:
            save_state(marker, {"status": "unconfirmed", "error": type(error).__name__})
            return
        save_state(marker, {"status": "queued" if run.returncode == 0 else "unconfirmed",
                            "exit_code": run.returncode})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", type=Path)
    parser.add_argument("codex")
    args = parser.parse_args()
    event = json.load(sys.stdin)
    if isinstance(event, dict):
        notify(args.task_dir, event, args.codex)
