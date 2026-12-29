# Vitrine

Vitrine surveys a project, works out who it is for and where those people are, writes that plan into the project's own repo, and carries out the posting.

An agent session on your normal AI subscription does the thinking. Plain Python checks the plan, sends the posts and keeps the record. It needs no AI API key.

## Use it

Install it once with `pip install -e .`. Then open this repo in Claude Code, Codex or another agent and ask:

- "Survey ../my-project" writes the plan to `../my-project/.vitrine/manifest.yml`.
- "Draft the first posts for ../my-project" writes them and shows you the exact text.
- "Send them" posts what you approved, and hands you the text and link for channels where you have to press submit.

## What it writes to your project

| File in `.vitrine/` | Holds |
| --- | --- |
| `manifest.yml` | Audience, message, channels, what to fix first, and the planned posts |
| `content/*.md` | The exact text of each post |
| `ledger.jsonl` | Approvals, posts with their links, and failures |

If the project's repo is public, so are its plan and unsent drafts.

## Channels

Each channel is one file in `vitrine/channels/` behind a [common interface](vitrine/channel.py). Add a file to add a channel, delete it to remove one. `vitrine channels` lists them.

| Channel | What happens | Environment variable |
| --- | --- | --- |
| Bluesky | Posts | `BLUESKY_APP_PASSWORD` |
| Mastodon | Posts | `MASTODON_ACCESS_TOKEN` (scope `write:statuses`) |
| GitHub profile | Sets the repo's description, website and topics | `VITRINE_GITHUB_TOKEN` (repository administration: write) |
| DEV | Saves a private draft for you to finish | `DEVTO_API_KEY` |
| Hacker News, Reddit, X, LinkedIn, Product Hunt | Prepares the text and link; you submit | none |
| Any other venue | Same, with the venue's own instructions | none |

## Safety

- Nothing is sent without your approval of the exact text. Changing the text, channel or time cancels the approval.
- An attempt is recorded before it is sent. If it is cut off, Vitrine stops and asks someone to look rather than risk a second post.
- `vitrine run` only lists what it would do. Sending needs `--live`.

## Post on a schedule

Sending approved posts needs no agent. Copy [templates/vitrine-post.yml](templates/vitrine-post.yml) to `.github/workflows/` in the project and add the channel's variables as repository secrets. It sends whatever is approved and due, and commits the ledger. Posts that you submit yourself are left for your next session.
