"""Publish and enqueue a project handoff receipt from a Claude Stop hook."""

import argparse
import fcntl
import json
import os
import tempfile
from pathlib import Path
import subprocess
import sys

from receipt import eligible_receipt, enqueue, read_object


def save_state(path, state):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as draft:
        json.dump(state, draft, ensure_ascii=False)
        draft.flush()
        os.fsync(draft.fileno())
    os.replace(draft.name, path)


def queue(task_dir, event, codex):
    receipt = eligible_receipt(task_dir, event)
    if receipt is None:
        return
    enqueue(task_dir, event)
    if read_object(task_dir / "pending.json") != receipt:
        return
    marker = task_dir / "queue-attempt.json"
    with (task_dir / "queue.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if marker.exists():
            return
        save_state(marker, {"status": "attempted"})
        message = (
            f"双代理自动验收回执 {receipt['task_id']}。"
            f"请核对 {task_dir / 'pending.json'} 和同目录的 task.json、TASK.md、RESULT.md。"
            "在登记的工作区和分支核对完整 Git 状态及允许的改动，"
            "独立运行 TASK.md 中由 Codex 登记的验收命令。"
            "按证据给出 PASS、REWORK 或 BLOCKED，记录实际退出码。"
            "如果本任务使用临时项目 hook，在确认 Claude 已停止后按任务单收尾。"
            "只验收这一条回执，不重新投递，不修改桌面或全局配置。"
        )
        try:
            run = subprocess.run(
                [codex, "queue", "--thread", receipt["thread_id"], "--message", message],
                capture_output=True, text=True, timeout=20,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            save_state(marker, {"status": "unconfirmed", "error": type(error).__name__})
            return
        save_state(marker, {
            "status": "queued" if run.returncode == 0 else "unconfirmed",
            "exit_code": run.returncode, "output": run.stdout + run.stderr,
        })



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", type=Path)
    parser.add_argument("codex")
    args = parser.parse_args()
    event = json.load(sys.stdin)
    if isinstance(event, dict):
        queue(args.task_dir, event, args.codex)
