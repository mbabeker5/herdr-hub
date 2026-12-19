import json
import unittest
from unittest.mock import patch

import codex_footer as footer


class FooterTests(unittest.TestCase):
    def test_provider(self):
        tool, = footer.respond("tools/list", {})["tools"]
        entry, = tool["_meta"]["openai/ui"]["entrypoints"]
        self.assertEqual(entry["type"], "statusline")
        data = footer.respond("resources/read", {"uri": entry["resourceUri"]})
        self.assertIn("cost n/a", data["contents"][0]["text"])

    @patch("codex_footer.branch", return_value="main")
    def test_usage(self, branch):
        thread = {"workspace": {"cwd": "/work/example"},
                  "usage": {"context": {"used_percentage": 50},
                            "cost": {"total_cost_usd": 1.234}}}
        tree = footer.render({"thread": thread})
        self.assertEqual(len(tree["children"]), 3)
        view = json.dumps(tree, ensure_ascii=False)
        for label in ("example", "main", "50%", "█" * 10, "$1.23"):
            self.assertIn(label, view)
