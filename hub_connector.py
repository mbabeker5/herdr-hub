"""Run a hub-only MCP server using its existing local authorization."""

import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path.home() / "workspace_repos"
HOSTS = {"supabase": "mcp.supabase.com",
         "taste-portal": "taste-portal-api-production.up.railway.app"}


def connection(name, server):
    url = urlsplit(server["url"])
    if (url.scheme, url.netloc, url.path.rstrip("/")) != ("https", HOSTS[name], "/mcp"):
        raise ValueError("Unexpected server address")
    if name == "supabase" and parse_qs(url.query).get("read_only") != ["true"]:
        raise ValueError("Expected read-only Supabase")
    return server["url"], {"Authorization": server["headers"]["Authorization"]}


def main(name):
    if Path.cwd() != ROOT:
        raise SystemExit("Only available in the Herdr hub")
    from fastmcp.client.transports import StreamableHttpTransport
    from fastmcp.server import create_proxy

    settings = json.loads((Path.home() / ".claude.json").read_text())
    server = settings["projects"][str(ROOT)]["mcpServers"][name]
    url, headers = connection(name, server)
    proxy = create_proxy(StreamableHttpTransport(url, headers=headers), name=name)
    proxy.run(transport="stdio", show_banner=False, log_level="ERROR")


if __name__ == "__main__":
    main(sys.argv[1])
