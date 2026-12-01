import json
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from approval_notice import notify


class ApprovalNoticeTests(unittest.TestCase):
    def test_permission_only_once_and_never_includes_command(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            thread = str(uuid4())
            (path / "task.json").write_text(json.dumps({
                "task_id": "approval-1", "workspace": directory, "thread_id": thread,
                "claude_session_id": "test-session",
            }))
            event = {"hook_event_name": "Notification", "notification_type": "permission_prompt",
                     "cwd": directory, "session_id": "test-session", "message": "PRIVATE COMMAND"}
            with patch("approval_notice.subprocess.run", return_value=CompletedProcess([], 0)) as run:
                notify(path, {**event, "notification_type": "idle_prompt"}, "/codex")
                notify(path, {**event, "session_id": "other"}, "/codex")
                run.assert_not_called()
                notify(path, event, "/codex")
                notify(path, event, "/codex")
                run.assert_called_once()
                args = run.call_args.args[0]
                self.assertEqual(args[:5], ["/codex", "queue", "--thread", thread, "--message"])
                self.assertNotIn("PRIVATE COMMAND", args[-1])
            self.assertFalse((path / "pending.json").exists())
