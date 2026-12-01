import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from project_hook import configure


class ProjectHookTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name).resolve()
        subprocess.run(["git", "init", "-qb", "probe"], cwd=self.workspace, check=True)
        self.task = self.workspace / "task"
        self.task.mkdir()
        (self.task / "TASK.md").write_text("Probe")
        (self.task / "task.json").write_text(json.dumps({
            "task_id": "probe", "thread_id": str(uuid4()),
            "workspace": str(self.workspace), "branch": "probe",
        }))
        self.settings = self.workspace / ".claude/settings.json"

    def test_remove_preserves_existing_and_later_edits(self):
        self.settings.parent.mkdir()
        original = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "true"}]}]}}
        self.settings.write_text(json.dumps(original))
        configure("install", self.task, "/codex")
        current = json.loads(self.settings.read_text())
        self.assertEqual(len(current["hooks"]["Stop"]), 2)
        current["permissions"] = {"allow": []}
        self.settings.write_text(json.dumps(current))
        configure("remove", self.task, "/codex")
        self.assertEqual(json.loads(self.settings.read_text()), {
            **original, "permissions": {"allow": []},
        })

    def test_remove_restores_absence(self):
        configure("install", self.task, "/codex")
        configure("remove", self.task, "/codex")
        self.assertFalse(self.settings.exists())
