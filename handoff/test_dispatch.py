import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from uuid import uuid4

from dispatch import dispatch


class DispatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.task = Path(temp.name)
        self.thread = str(uuid4())
        pending = {"task_id": "test", "thread_id": self.thread}
        (self.task / "pending.json").write_text(json.dumps(pending))
        (self.task / "task.json").write_text(json.dumps({**pending, "workspace": temp.name}))
        self.calls = 0

    def runner(self, events):
        def run(argv, **kwargs):
            self.calls += 1
            self.assertEqual(argv[:5], ["codex", "exec", "resume", "--json", self.thread])
            self.assertEqual(kwargs["cwd"], self.task)
            return CompletedProcess(argv, 0, "\n".join(map(json.dumps, events)), "")
        return run

    def test_confirmed_completion_is_delivered_once(self):
        run = self.runner([
            {"type": "thread.started", "thread_id": self.thread},
            {"type": "turn.completed"},
        ])
        self.assertTrue(dispatch(self.task, run))
        self.assertFalse(dispatch(self.task, run))
        self.assertEqual(self.calls, 1)

    def test_thread_acknowledgment_without_completion_is_unconfirmed(self):
        run = self.runner([{"type": "thread.started", "thread_id": self.thread}])
        self.assertFalse(dispatch(self.task, run))
        self.assertFalse(dispatch(self.task, run))
        self.assertTrue((self.task / "pending.json").exists())
        self.assertEqual(self.calls, 1)

    def test_wrong_thread_completion_is_unconfirmed(self):
        run = self.runner([
            {"type": "thread.started", "thread_id": str(uuid4())},
            {"type": "turn.completed"},
        ])
        self.assertFalse(dispatch(self.task, run))
