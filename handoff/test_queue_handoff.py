import json
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from queue_handoff import queue


class QueueHandoffTests(unittest.TestCase):
    def test_ready_receipt_is_sent_once_and_incomplete_receipt_is_ignored(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            thread = str(uuid4())
            task = {"task_id": "test", "thread_id": thread, "workspace": directory}
            (path / "task.json").write_text(json.dumps(task))
            (path / "RESULT.json").write_text(json.dumps({
                "task_id": "test", "status": "ready_for_review",
            }))
            event = {"hook_event_name": "Stop", "cwd": directory}
            with patch("queue_handoff.subprocess.run", return_value=CompletedProcess(
                [], 0, "queued", "",
            )) as run:
                queue(path, event, "/codex")
                run.assert_not_called()
                (path / "RESULT.md").write_text("done")
                queue(path, event, "/codex")
                queue(path, event, "/codex")
                run.assert_called_once()
                self.assertEqual(run.call_args.args[0][:5],
                                 ["/codex", "queue", "--thread", thread, "--message"])
                self.assertEqual(json.loads((path / "queue-attempt.json").read_text())["status"],
                                 "queued")

    def test_existing_pending_recovers_but_uncertain_send_does_not_retry(self):
        from subprocess import TimeoutExpired
        from receipt import enqueue

        with TemporaryDirectory() as directory:
            path = Path(directory)
            task = {"task_id": "recover", "thread_id": str(uuid4()), "workspace": directory}
            (path / "task.json").write_text(json.dumps(task))
            (path / "RESULT.json").write_text(json.dumps({
                "task_id": "recover", "status": "ready_for_review",
            }))
            (path / "RESULT.md").write_text("done")
            event = {"hook_event_name": "Stop", "cwd": directory}
            self.assertTrue(enqueue(path, event))
            with patch("queue_handoff.subprocess.run", side_effect=TimeoutExpired("codex", 20)) as run:
                queue(path, {**event, "cwd": "/"}, "/codex")
                run.assert_not_called()
                queue(path, event, "/codex")
                queue(path, event, "/codex")
                run.assert_called_once()
            marker = json.loads((path / "queue-attempt.json").read_text())
            self.assertEqual(marker["status"], "unconfirmed")
            self.assertTrue((path / "pending.json").is_file())
