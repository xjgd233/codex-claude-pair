import json
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from desktop import deliver


class DesktopTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.thread = str(uuid4())
        receipt = {"task_id": "desktop-probe", "thread_id": self.thread}
        (self.directory / "task.json").write_text(json.dumps({**receipt, "workspace": temp.name}))
        (self.directory / "pending.json").write_text(json.dumps(receipt))
        self.marker = self.directory / "dispatch.json"
        self.starts = 0
        self.status = "idle"

    def request(self, method, params):
        self.assertEqual(params["threadId"], self.thread)
        if method == "thread/read":
            return {"thread": {"id": self.thread, "status": {"type": self.status}}}
        self.assertEqual(method, "turn/start")
        self.starts += 1
        return {"turn": {"id": "started"}}

    def completed(self, thread_id, turn_id):
        self.assertEqual((thread_id, turn_id), (self.thread, "started"))
        return {"status": "completed"}

    def test_busy_or_not_loaded_remains_pending(self):
        for self.status in ("active", "notLoaded"):
            self.assertEqual(deliver(self.directory, self.request, self.completed), "thread_not_idle")
        self.assertEqual(self.starts, 0)
        self.assertFalse(self.marker.exists())

    def test_completion_confirms_once(self):
        self.assertEqual(deliver(self.directory, self.request, self.completed), "completed")
        self.assertEqual(deliver(self.directory, self.request, self.completed), "already_attempted")
        self.assertEqual(self.starts, 1)

    def test_connection_loss_keeps_receipt_and_prevents_second_start(self):
        def disconnected(*_):
            raise ConnectionError
        with self.assertRaises(ConnectionError):
            deliver(self.directory, self.request, disconnected)
        self.assertEqual(deliver(self.directory, self.request, self.completed), "already_attempted")
        self.assertTrue((self.directory / "pending.json").exists())

    def test_failed_turn_is_unconfirmed(self):
        status = deliver(self.directory, self.request, lambda *_: {"status": "failed"})
        self.assertEqual(status, "unconfirmed")
