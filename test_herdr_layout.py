import unittest
from unittest.mock import patch

import herdr_layout as layout


@patch("builtins.print")
@patch("herdr_layout.herdr")
class LaunchTests(unittest.TestCase):
    worker = dict(name="worker", agent="codex", pane_id="p1", agent_status="idle")
    start = ("agent", "start", "worker", "--kind", "codex", "--pane", "p1",
             "--timeout", str(layout.START_TIMEOUT_MS))

    def test_legacy_id_is_never_forwarded(self, cli, output):
        legacy = dict(name="worker", kind="claude", session_id="old")
        layout.start_agent(legacy, "p1", False, False)
        cli.assert_called_once_with(*self.start)

    def test_codex_resume(self, cli, output):
        agent = dict(name="worker", kind="codex", session_id="thread")
        layout.start_agent(agent, "p1", False, False)
        cli.assert_called_once_with(*self.start, "--", "resume", "thread")

    def test_missing_id_keeps_existing_session(self, cli, output):
        self.assertFalse(layout.restart_one(self.worker, False, False))
        cli.assert_not_called()

    def test_dry_run_skips_busy_and_unnamed(self, cli, output):
        cli.return_value = {"agents": [self.worker, {"pane_id": "p2"},
                                       dict(self.worker, name="busy", agent_status="working")]}
        layout.restart(True, True, set(), True)
        cli.assert_called_once_with("agent", "list")
        output.assert_any_call("    herdr " + " ".join(self.start))
        self.assertNotIn("start busy", str(output.call_args_list))

    def test_restore_skips_missing_id_before_creating_workspace(self, cli, output):
        pane = dict(agent=dict(name="worker", kind="codex", session_id=None))
        space = dict(label="space", tabs=[dict(panes=[pane])])
        layout.restore(dict(workspaces=[space]), False, False, set(), True)
        cli.assert_not_called()

    def test_busy_after_initial_check(self, cli, output):
        cli.return_value = dict(agent=dict(self.worker, agent_status="working"))
        self.assertFalse(layout.restart_one(self.worker, True, False))
        cli.assert_called_once_with("agent", "get", "worker")

    def test_failed_list_is_not_an_empty_pane(self, cli, output):
        cli.return_value = None
        with self.assertRaises(RuntimeError):
            layout.live_agents()
