import unittest
from unittest.mock import patch

from hub_connector import ROOT, connection, main


class ConnectionTests(unittest.TestCase):
    def test_only_expected_header_is_forwarded(self):
        url = "https://mcp.supabase.com/mcp?read_only=true"
        headers = {"Authorization": "test", "Other": "omit"}
        self.assertEqual(connection("supabase", dict(url=url, headers=headers)),
                         (url, {"Authorization": "test"}))

    def test_wrong_server_or_write_access(self):
        for url in ["https://other.example/mcp?read_only=true",
                    "http://mcp.supabase.com/mcp?read_only=true",
                    "https://mcp.supabase.com/mcp?read_only=false",
                    "https://mcp.supabase.com/mcp"]:
            with self.assertRaises(ValueError):
                connection("supabase", dict(url=url))

    def test_outside_hub(self):
        with patch("hub_connector.Path.cwd", return_value=ROOT / "personal_repo"):
            with self.assertRaises(SystemExit):
                main("supabase")
