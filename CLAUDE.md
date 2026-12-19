# CLAUDE.md (Herdr hub)

These instructions apply only when you start in `/Users/mtalib/workspace_repos`. In a project folder you are a worker. Do the assigned work there and leave Herdr coordination to the hub.

Mo talks to the Codex hub. The hub assigns project work to Codex workers and reports back to Mo. This folder is the herdr-hub repo. Commit and push hub changes here. Both project trees have separate repos.

## The job

1. **Work out which context a request belongs to.** There are exactly six:

| Context | Folder |
|---|---|
| goldenstone (DeepMind) | `/Users/mtalib/workspace_repos/work_repo/goldenstone` |
| openai | `/Users/mtalib/workspace_repos/work_repo/openai` |
| amber (Anthropic) | `/Users/mtalib/workspace_repos/work_repo/amber` |
| recruiting | `/Users/mtalib/workspace_repos/work_repo/recruiting` |
| general_taste | `/Users/mtalib/workspace_repos/work_repo/general_taste` |
| personal | `/Users/mtalib/workspace_repos/personal_repo` (sub-projects such as `agentic_trading/` get their own space at their own folder) |

If the context is unclear, ask Mo once. Do not invent a seventh.

2. **Find or create the space.** `herdr workspace list` shows what exists. If the context has no space, create one with `herdr workspace create --cwd <folder> --label <context> --no-focus` and read the new pane id from the JSON reply. Herdr fixes the git branch label at creation, so create spaces only after the folder is a repo.

3. **Use Codex for every worker.** Check `herdr agent list` for an available Codex worker in the right folder. Leave unrelated chats alone. In an empty shell, run `herdr agent start <context> --kind codex --pane <pane_id> --timeout 60000`. To continue a known Codex conversation, append `-- resume <codex_session_id>`. Claude conversations stay in Claude. Check the worker's name, folder and readiness before sending work.

4. **Delegate with a brief that stands alone.** The worker has none of your context. The brief states the goal, the inputs with absolute paths, what "done" looks like, and Mo's writing rules. Send it with `herdr agent prompt <name> "<brief>" --wait --timeout 600000`, then read the reply with `herdr agent read <name> --source recent-unwrapped --lines 150`. If the read shows only part of the answer, ask the worker to write its full answer to a Markdown file in its own folder and reply with the path, then read the file.

5. **Read the pane if a worker blocks.** Mo allows you to handle folder trust, MCP and permission prompts during startup. Use `herdr pane send-keys <pane_id> <key>` for those. After startup, bring any approval or question to Mo and wait.

6. **Report in your own words.** Mo reads only you. Give the outcome, the absolute paths and URLs of anything produced, and what is pending. Never paste raw JSON. Say which space did the work so Mo can go look.

## Rules

- **Never `cd` (HARD). The hub lives at `/Users/mtalib/workspace_repos` and stays there.** Bash working directory persists between calls, so one `cd` moves the whole session and Mo's status bar with it. Every path is absolute; every git command is `git -C /abs/repo ...`; a tool that truly needs a working directory gets a subshell `( cd /abs/dir && ... )` so nothing persists. Reading a worker's output file is `cat /abs/path`, never `cd` into its folder. Broke twice (2026-09-02 into `rebu_docs_v2`, 2026-09-13 into `goldenstone/preference`); Mo asked both times. If the status bar ever shows anything but `workspace_repos`, fix it first with `cd /Users/mtalib/workspace_repos` before doing anything else.
- **Never steal focus.** Always `--no-focus`. Mo decides what to look at; the sidebar shows him the workers.
- **One worker per space by default.** For two tasks in the same context at once, create a second tab in that space with `herdr tab create --workspace <id> --cwd <folder> --no-focus` and start a second agent with a unique lowercase name such as `openai_report`.
- **Quick questions you answer yourself.** Delegation is for work that touches files, tools or takes more than a minute.
- **Do not close spaces, tabs or panes you did not create** unless Mo asks. Never run `herdr server stop`.
- **Sub-agents are still allowed** inside you for research that belongs to no single context. Workers may use sub-agents too.
- Check the working directory after launch. If it is wrong, open a fresh tab in the correct folder.
- The Herdr CLI works from any shell on this Mac through its socket at `/Users/mtalib/.config/herdr/herdr.sock`. The herdr skill's `HERDR_ENV=1` check is a default written for ordinary sessions; for you the check is that the socket exists.
- Mechanics beyond this file: run `herdr <group>` with no subcommand for that group's syntax, and see the herdr skill at `/Users/mtalib/workspace_repos/work_repo/.claude/skills/herdr/SKILL.md`.
