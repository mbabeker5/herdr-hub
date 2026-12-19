"""A Codex statusline provider using newline-delimited MCP over stdio."""

import json
import sys
import time
import subprocess
from pathlib import Path


URI = "ui://herdr-footer/footer"
TOOL = {
    "name": "statusline",
    "title": "Herdr footer",
    "description": "Show the current model and agent state in the Codex footer.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {
        "openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}
    },
}


started = {}
branches = {}


def branch(cwd):
    now = time.monotonic()
    if cwd not in branches or now - branches[cwd][0] > 5:
        try:
            result = subprocess.run(
                ["git", "-C", cwd, "branch", "--show-current"],
                capture_output=True, text=True, timeout=1,
            )
            name = result.stdout.strip() or ("detached" if not result.returncode else "")
        except (OSError, subprocess.TimeoutExpired):
            name = ""
        branches[cwd] = now, name
    return branches[cwd][1]


def text(value, color="status-metadata"):
    return {"type": "text", "props": {"color": color, "preserveWhitespace": True},
            "children": [value]}


def line(*items):
    return {"type": "text", "props": {"preserveWhitespace": True}, "children": list(items)}


def render(state):
    thread = state.get("thread", {})
    model = thread.get("model", {}).get("display_name") or "Codex"
    cwd = thread.get("workspace", {}).get("cwd", "")
    top = [text(f"[{model}]  ", "cyan"), text("📁 " + (Path(cwd).name or cwd))]
    if cwd and (name := branch(cwd)):
        top.extend([text("  |  "), text("🌿 " + name, "green")])

    usage = thread.get("usage", {})
    percent = usage.get("context", {}).get("used_percentage")
    filled = round(min(100, max(0, percent or 0)) / 5)
    label = f"{percent:.0f}%" if percent is not None else "?"
    cost = usage.get("cost") or {}
    dollars, credits = cost.get("total_cost_usd"), cost.get("total_credits")
    price = f"${dollars:.2f}" if dollars is not None else (
        f"{credits:g} credits" if credits is not None else "cost n/a")
    now = time.monotonic()
    minutes, seconds = divmod(int(now - started.setdefault(thread.get("id"), now)), 60)
    middle = line(text("█" * filled, "green"), text("░" * (20 - filled) + f" {label}  |  "),
                  text(price, "yellow"), text(f"  |  ⏱ {minutes}m {seconds}s"))
    mode = (thread.get("permissions") or {}).get("display_name")
    status = thread.get("agent", {}).get("state", "")
    bottom = line(text("⏵⏵ " + (mode or "Codex"), "yellow"), text(" · " + status if status else ""))
    return {"type": "col", "props": {"gap": 0}, "children": [line(*top), middle, bottom]}


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "herdr-footer", "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError("Unknown tool name")
        return {
            "content": [{"type": "text", "text": f"The statusline resource is {URI}."}]
        }
    if method == "resources/list":
        return {
            "resources": [
                {"name": "footer", "uri": URI, "mimeType": "application/json"}
            ]
        }
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError("Unknown resource URI")
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {
            "contents": [
                {
                    "uri": URI,
                    "mimeType": "application/json",
                    "text": json.dumps(render(state), ensure_ascii=False),
                }
            ]
        }
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(
                request.get("method"), str
            ):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
