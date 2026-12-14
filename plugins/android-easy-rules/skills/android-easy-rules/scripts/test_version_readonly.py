"""Regressions for the user-level checker on read-only workspaces."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import check_android_easy_rules_version as checker


class ReadOnlyChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "AGENTS.md").write_text("<!-- ANDROID_EASY_RULES_VERSION: 1.2.3 -->")
        (self.root / "VERSION").write_text("1.2.3")
        self.options = dict(state_dir=self.root, local_version_file=self.root / "VERSION")

    def test_readonly_never_fetches_or_notifies_repeatedly(self):
        fetch = Mock(side_effect=AssertionError("network in read-only fallback"))
        with patch.object(checker.os, "open", side_effect=PermissionError()):
            result = checker.check_project(self.root, remote_fetcher=fetch, **self.options)
            self.assertEqual(result["status"], "current")
            state = self.root / "state.json"
            cached = json.dumps({"remote": {"version": "1.3.0"}})
            state.write_text(cached)
            result = checker.check_project(self.root, remote_fetcher=fetch, **self.options)
            self.assertEqual((result["status"], result["source"], result["latest"]),
                             ("suppressed", "remote-cache", "1.3.0"))
            self.assertEqual(state.read_text(), cached)
            self.assertFalse((self.root / "state.lock").exists())

    def test_failed_save_never_reports_a_persisted_notification(self):
        with patch.object(checker, "save_state", side_effect=PermissionError()):
            result = checker.check_project(self.root, remote_fetcher=lambda: "1.4.0", **self.options)
            self.assertNotEqual(result["status"], "notify")
            self.assertFalse((self.root / "state.lock").exists())

    def test_preference_write_failure_is_explicit(self):
        out = StringIO()
        with patch.object(checker, "update_preference", side_effect=PermissionError()), \
                patch("sys.argv", ["checker", "snooze", str(self.root)]), redirect_stdout(out):
            self.assertNotEqual(checker.main(), 0)
        self.assertEqual(json.loads(out.getvalue())["status"], "error")


if __name__ == "__main__":
    unittest.main()
