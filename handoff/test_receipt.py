import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from receipt import enqueue


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.task = Path(directory.name)
        self.workspace = self.task / "workspace"
        self.workspace.mkdir()
        self.thread = str(uuid4())
        self.event = {"hook_event_name": "Stop", "cwd": str(self.workspace)}
        (self.task / "task.json").write_text(json.dumps({
            "task_id": "probe-1", "thread_id": self.thread,
            "workspace": str(self.workspace),
        }))

    def result(self, task_id="probe-1", status="ready_for_review"):
        (self.task / "RESULT.md").write_text("完成记录")
        (self.task / "RESULT.json").write_text(json.dumps({
            "task_id": task_id, "status": status,
        }))

    def test_one_receipt_under_concurrent_delivery(self):
        self.result()
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda _: enqueue(self.task, self.event), range(16)))
        self.assertEqual(outcomes.count(True), 1)
        self.assertEqual(json.loads((self.task / "pending.json").read_text()), {
            "task_id": "probe-1", "thread_id": self.thread,
        })

    def test_missing_partial_wrong_or_blocked_result(self):
        self.assertFalse(enqueue(self.task, self.event))
        (self.task / "RESULT.json").write_text("{")
        self.assertFalse(enqueue(self.task, self.event))
        self.result(task_id="other")
        self.assertFalse(enqueue(self.task, self.event))
        self.result(status="blocked")
        self.assertFalse(enqueue(self.task, self.event))
        self.assertFalse((self.task / "pending.json").exists())

    def test_manifest_without_result_document(self):
        self.result()
        (self.task / "RESULT.md").unlink()
        self.assertFalse(enqueue(self.task, self.event))

    def test_wrong_workspace_or_event(self):
        self.result()
        self.assertFalse(enqueue(self.task, {**self.event, "cwd": str(self.task)}))
        self.assertFalse(enqueue(self.task, {**self.event, "hook_event_name": "SessionEnd"}))

    def test_pending_receipt_survives_consumer_restart(self):
        self.result()
        self.assertTrue(enqueue(self.task, self.event))
        original = (self.task / "pending.json").read_bytes()
        self.assertFalse(enqueue(self.task, self.event))
        self.assertEqual((self.task / "pending.json").read_bytes(), original)
