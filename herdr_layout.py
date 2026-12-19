#!/usr/bin/env python3
"""Snapshot Herdr and launch Codex workers.

Snapshot before restarting Herdr. Restore creates new spaces and tabs without
changing focus. Restart replaces idle named workers in their existing panes.
Only Codex session IDs can be resumed. Legacy workers start fresh. Use --fresh
for a Codex worker when Herdr has no session ID and you want a new conversation.

Usage
    python3 /Users/mtalib/workspace_repos/herdr_layout.py snapshot
    python3 /Users/mtalib/workspace_repos/herdr_layout.py restore
    python3 /Users/mtalib/workspace_repos/herdr_layout.py restart --dry-run

    restore --fresh          start every agent with a clean context
    restore --only a,b,c     restore just these agent names
    restore --include-hub    also recreate the workspace this script runs in
    snapshot -o PATH         write somewhere other than the default

Default snapshot file: /Users/mtalib/.config/herdr/layout.json

Restore is additive. It never closes anything. Run it against a fresh Herdr, or
pass --only to bring back the few that died.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_FILE = Path.home() / ".config" / "herdr" / "layout.json"
START_TIMEOUT_MS = 90000


def herdr(*args, check=True):
    """Run a herdr CLI command and return its .result, or None on failure."""
    proc = subprocess.run(["herdr", *args], capture_output=True, text=True)
    if proc.returncode != 0:
        if check:
            print(f"  ! herdr {' '.join(args)}\n    {proc.stderr.strip()[:300]}")
        return None
    try:
        return json.loads(proc.stdout)["result"]
    except (json.JSONDecodeError, KeyError):
        return None


def snapshot(path: Path) -> dict:
    """Read the live layout into a plain dict, ordered as the sidebar shows it."""
    workspaces = herdr("workspace", "list")["workspaces"]
    agents = {a["pane_id"]: a for a in herdr("agent", "list")["agents"]}

    out = []
    for w in workspaces:
        wid = w["workspace_id"]
        tabs = herdr("tab", "list", "--workspace", wid).get("tabs", [])
        panes = herdr("pane", "list", "--workspace", wid).get("panes", [])
        by_tab = {}
        for p in panes:
            by_tab.setdefault(p.get("tab_id"), []).append(p)

        tab_records = []
        for t in tabs:
            tid = t["tab_id"]
            pane_records = []
            for p in by_tab.get(tid, []):
                a = agents.get(p["pane_id"])
                pane_records.append({
                    "pane_id": p["pane_id"],
                    "cwd": p.get("cwd"),
                    "agent": None if not a else {
                        # agents started by hand in a pane have no name; derive one from the pane
                        "name": a.get("name") or "pane_" + p["pane_id"].lower().replace(":", "_"),
                        "kind": a["agent"],
                        "session_id": (a.get("agent_session") or {}).get("value"),
                        "cwd": a.get("cwd"),
                    },
                })
            tab_records.append({
                "tab_id": tid,
                "label": t.get("label"),
                "panes": pane_records,
            })

        out.append({
            "workspace_id": wid,
            "label": w.get("label"),
            "number": w.get("number"),
            "tabs": tab_records,
        })

    data = {
        "captured_at": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "workspaces": out,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + "\n")
    return data


def describe(data: dict) -> None:
    n_ws = len(data["workspaces"])
    n_agents = sum(1 for w in data["workspaces"] for t in w["tabs"]
                   for p in t["panes"] if p["agent"])
    print(f"{n_ws} workspaces, {n_agents} agents, captured {data['captured_at']}")
    for w in data["workspaces"]:
        names = [p["agent"]["name"] for t in w["tabs"] for p in t["panes"] if p["agent"]]
        print(f"  {w['label']!r}: {', '.join(names) if names else 'no agents'}")


def can_launch(agent: dict, fresh: bool) -> bool:
    if not fresh and agent["kind"] == "codex" and not agent.get("session_id"):
        print(f"    ! {agent['name']} skipped. Missing Codex session ID. "
              "Use --fresh to start a new conversation.")
        return False
    return True


def start_agent(agent: dict, pane_id: str, fresh: bool, dry: bool) -> bool:
    if not can_launch(agent, fresh):
        return False
    cmd = ["agent", "start", agent["name"], "--kind", "codex",
           "--pane", pane_id, "--timeout", str(START_TIMEOUT_MS)]
    if not fresh and agent["kind"] == "codex":
        cmd += ["--", "resume", agent["session_id"]]
    if dry:
        print("    herdr " + " ".join(cmd))
        return True
    res = herdr(*cmd)
    if res is None:
        print(f"    ! {agent['name']} did not come up. Pane {pane_id} is there; "
              f"start it by hand or re-run with --only {agent['name']}.")
        return False
    print(f"    started {agent['name']} in {pane_id}")
    return True


def restore(data: dict, fresh: bool, dry: bool, only: set, include_hub: bool) -> int:
    here = os.environ.get("HERDR_WORKSPACE_ID")
    ok = failed = 0

    for w in data["workspaces"]:
        if not include_hub and here and w["workspace_id"] == here:
            print(f"- {w['label']!r}: skipped, this script is running in it "
                  f"(use --include-hub to recreate it anyway)")
            continue

        wanted = [(t, p) for t in w["tabs"] for p in t["panes"]
                  if p["agent"] and (not only or p["agent"]["name"] in only)]
        valid = [(t, p) for t, p in wanted if can_launch(p["agent"], fresh)]
        failed += len(wanted) - len(valid)
        wanted = valid
        if not wanted:
            continue

        first_cwd = wanted[0][1]["cwd"] or wanted[0][1]["agent"]["cwd"]
        print(f"- {w['label']!r}")

        if dry:
            print(f"    herdr workspace create --cwd {first_cwd} "
                  f"--label {w['label']!r} --no-focus")
            new_ws = "<new-ws>"
            root_pane = "<new-root-pane>"
        else:
            created = herdr("workspace", "create", "--cwd", first_cwd or str(Path.home()),
                            "--label", w["label"] or "", "--no-focus")
            if created is None:
                print("    ! could not create the workspace, skipping it")
                failed += len(wanted)
                continue
            new_ws = created["workspace"]["workspace_id"]
            root_pane = created["root_pane"]["pane_id"]

        # A new workspace arrives with one tab. Its agent goes in the root pane;
        # every later tab is created here.
        for i, (tab, pane) in enumerate(wanted):
            agent = pane["agent"]
            if i == 0:
                target = root_pane
            elif dry:
                print(f"    herdr tab create --workspace {new_ws} "
                      f"--cwd {pane['cwd']} --no-focus")
                target = "<new-tab-pane>"
            else:
                t = herdr("tab", "create", "--workspace", new_ws,
                          "--cwd", pane["cwd"] or first_cwd, "--no-focus")
                if t is None:
                    print(f"    ! could not create a tab for {agent['name']}")
                    failed += 1
                    continue
                target = t["root_pane"]["pane_id"]

            if start_agent(agent, target, fresh, dry):
                ok += 1
            else:
                failed += 1

    print(f"\n{ok} started, {failed} failed."
          + ("  (dry run, nothing was created)" if dry else ""))
    return int(failed > 0)


def live_agents():
    """Current agents from the server, which is truer than the snapshot."""
    res = herdr("agent", "list")
    if res is None:
        raise RuntimeError("Cannot verify live Herdr agents. Stopping.")
    return res["agents"]


def restart_one(a: dict, fresh: bool, dry: bool) -> bool:
    """Replace an idle named worker in place, preserving known Codex sessions."""
    name, pane = a["name"], a["pane_id"]
    agent = {"name": name, "kind": a["agent"],
             "session_id": (a.get("agent_session") or {}).get("value")}
    if not can_launch(agent, fresh):
        return False
    keys = ["ctrl+d"] if a["agent"] == "codex" else ["ctrl+c", "ctrl+c"]
    if dry:
        print(f"    herdr agent send-keys {name} " + " ".join(keys))
        return start_agent(agent, pane, fresh, dry)

    current = (herdr("agent", "get", name) or {}).get("agent")
    if not current or current.get("agent_status") not in ("idle", "done") or any(
            current.get(k) != a.get(k) for k in ("pane_id", "terminal_id", "agent", "agent_session")):
        print(f"    ! {name} changed or is unavailable, left alone")
        return False
    if herdr("agent", "send-keys", name, *keys) is None:
        return False
    for _ in range(40):
        time.sleep(0.5)
        if not any(x["pane_id"] == pane for x in live_agents()):
            return start_agent(agent, pane, fresh, dry)
    print(f"    ! {name} did not exit, left alone")
    return False


def restart(fresh: bool, dry: bool, only: set, include_self: bool) -> int:
    here = os.environ.get("HERDR_PANE_ID")
    agents = [a for a in live_agents() if a.get("name")]
    ok = failed = 0

    for a in sorted(agents, key=lambda x: x["name"]):
        if only and a["name"] not in only:
            continue
        if not include_self and here and a["pane_id"] == here:
            print(f"- {a['name']}: skipped, this script is running in it. "
                  f"Restart it from a shell outside Herdr, or with --include-self.")
            continue
        if a["agent_status"] not in ("idle", "done"):
            print(f"- {a['name']}: skipped, it is not idle. Re-run for it later.")
            continue
        print(f"- {a['name']} ({a['pane_id']})")
        if restart_one(a, fresh, dry):
            ok += 1
        else:
            failed += 1

    print(f"\n{ok} restarted, {failed} failed."
          + ("  (dry run, nothing was touched)" if dry else ""))
    return int(failed > 0)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("snapshot", help="write the current layout to a file")
    s.add_argument("-o", "--out", type=Path, default=DEFAULT_FILE)

    r = sub.add_parser("restore", help="recreate the layout from a file")
    r.add_argument("-f", "--file", type=Path, default=DEFAULT_FILE)
    r.add_argument("--fresh", action="store_true",
                   help="start agents with a clean context instead of resuming")
    r.add_argument("--dry-run", action="store_true", help="print commands only")
    r.add_argument("--only", default="", help="comma separated agent names")
    r.add_argument("--include-hub", action="store_true",
                   help="also recreate the workspace this script runs in")

    x = sub.add_parser("restart", help="quit and restart agents in their existing panes")
    x.add_argument("--fresh", action="store_true",
                   help="start with a clean context instead of resuming")
    x.add_argument("--dry-run", action="store_true", help="print commands only")
    x.add_argument("--only", default="", help="comma separated agent names")
    x.add_argument("--include-self", action="store_true",
                   help="also restart the agent running this script")

    a = ap.parse_args()

    if a.cmd == "snapshot":
        data = snapshot(a.out)
        describe(data)
        print(f"\nwrote {a.out}")
        return 0

    if a.cmd == "restart":
        return restart(a.fresh, a.dry_run,
                       {x.strip() for x in a.only.split(",") if x.strip()}, a.include_self)

    if not a.file.is_file():
        print(f"No snapshot at {a.file}. Run the snapshot command first.")
        return 1
    data = json.loads(a.file.read_text())
    describe(data)
    print()
    return restore(data, a.fresh, a.dry_run,
                   {x.strip() for x in a.only.split(",") if x.strip()}, a.include_hub)


if __name__ == "__main__":
    sys.exit(main())
