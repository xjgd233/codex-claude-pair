"""Deliver a handoff through a shared Codex App Server."""

import argparse
import fcntl
import json
from pathlib import Path
import time
from uuid import UUID

from receipt import read_object


def deliver(task_dir, request, wait):
    with (task_dir / "dispatch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        marker = task_dir / "dispatch.json"
        if marker.exists():
            return "already_attempted"
        task = read_object(task_dir / "task.json")
        receipt = read_object(task_dir / "pending.json")
        if not receipt or receipt != {key: task.get(key) for key in ("task_id", "thread_id")}:
            raise ValueError("Receipt does not match task")
        thread_id = str(UUID(receipt["thread_id"]))
        thread = request("thread/read", {"threadId": thread_id, "includeTurns": False})["thread"]
        if thread["id"] != thread_id or thread["status"]["type"] != "idle":
            return "thread_not_idle"
        workspace = Path(task["workspace"])
        if not workspace.is_absolute() or not workspace.is_dir():
            raise ValueError("Invalid task workspace")
        prompt = (
            f"双代理任务 {json.dumps(receipt['task_id'], ensure_ascii=False)} 已提交待验收。"
            f"请核对回执目录 {task_dir.absolute()}，在任务工作区 {workspace} "
            "按原任务约定独立复测，并报告实际命令和结果。"
        )
        marker.write_text('{"status":"attempted"}\n', encoding="utf-8")
        turn = request("turn/start", {
            "threadId": thread_id, "input": [{"type": "text", "text": prompt, "text_elements": []}],
        })["turn"]
        finished = wait(thread_id, turn["id"])
        status = "completed" if finished["status"] == "completed" else "unconfirmed"
        marker.write_text(json.dumps({"status": status, "turn_id": turn["id"]}), encoding="utf-8")
        return status


class AppServer:
    def __init__(self, connection):
        self.connection = connection
        self.next_id = 0
        self.completions = {}

    def send(self, message):
        self.connection.send(json.dumps(message))

    def receive(self, deadline):
        message = json.loads(self.connection.recv(timeout=max(0, deadline - time.monotonic())))
        if message.get("method") == "turn/completed":
            payload = message["params"]
            turn = payload["turn"]
            self.completions[payload["threadId"], turn["id"]] = turn
        return message

    def request(self, method, params):
        self.next_id += 1
        self.send({"id": self.next_id, "method": method, "params": params})
        deadline = time.monotonic() + 10
        while True:
            response = self.receive(deadline)
            if response.get("id") == self.next_id and "method" not in response:
                if "error" in response:
                    raise RuntimeError(response["error"]["message"])
                return response["result"]

    def wait(self, thread_id, turn_id):
        key = thread_id, turn_id
        deadline = time.monotonic() + 300
        while key not in self.completions:
            self.receive(deadline)
        return self.completions.pop(key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", type=Path)
    args = parser.parse_args()
    socket = Path.home() / ".codex/app-server-control/app-server-control.sock"
    if not socket.is_socket():
        parser.exit(2, "Shared App Server unavailable. Receipt left pending.\n")
    from websockets.sync.client import unix_connect

    with unix_connect(str(socket), open_timeout=5) as connection:
        server = AppServer(connection)
        server.request("initialize", {"clientInfo": {"name": "pair_handoff", "version": "0.1"}})
        server.send({"method": "initialized"})
        status = deliver(args.task_dir, server.request, server.wait)
    print(status)
    raise SystemExit(0 if status == "completed" else 1)
