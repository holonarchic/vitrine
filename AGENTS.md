# Vitrine

Vitrine is a content distribution engine. It surveys a project, decides who it is for and where to reach them, writes that plan into the project's own repo, and carries out the posting.

It runs on an ordinary AI subscription. The agent session does the thinking, through the skills in `.agents/skills/`. The Python in `vitrine/` is deterministic and never calls a model.

## Non-negotiables

- **The person approves each post's exact text.** Run `vitrine approve` only after they said yes to that text in the conversation.
- **Never send twice.** One action is one post, ever. Don't edit a ledger, and don't retry an interrupted action until someone has looked at the account.
- **Follow each channel's rules**, even where the code can't check them.
- **Secrets come from environment variables.** They never go in a manifest, a post, the ledger or a chat.

## Layout

| Path | What it is |
| --- | --- |
| `vitrine/channel.py` | The interface every channel implements |
| `vitrine/channels/` | One file per channel |
| `vitrine/survey.py` | Gathers facts about a project |
| `vitrine/manifest.py`, `manifest.schema.json` | Loads and checks a project's `.vitrine/` folder |
| `vitrine/ledger.py`, `engine.py` | Records what happened; decides what is due and sends it |
| `.agents/skills/` | Agent instructions. `.claude/skills/` is a copy: run `python scripts/sync_skills.py` after an edit |

## Add or remove a channel

To add one, copy the closest file in `vitrine/channels/` and end it with `CHANNEL = YourChannel()`. Nothing else lists channels. To remove one, delete its file; `vitrine check` then reports any manifest that still uses it.

- Read the platform's current rules on promotion, automation and generated text. Put them in `rules`, the pages in `sources` and the date in `checked`.
- If the platform forbids or doesn't offer automated posting, subclass `PersonChannel` and build the link to open.
- Set `publishes=True` on the request that makes the post public, so a timeout there is never retried blindly.
- `tests/test_channel_contract.py` covers the new file by itself. Add a test of what it sends to `tests/test_channels.py`.

## Work on this repo

Python 3.12 or later. Set up with `pip install -e . pytest`, test with `python -m pytest`. Tests never touch a real platform.
