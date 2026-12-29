---
name: distribute
description: Draft posts for a project that has a .vitrine/manifest.yml, get the person's approval, send them and record the result. Use when asked to post, announce, launch, share or distribute a project, or to check on its posts.
---

# Distribute a project

Run the `vitrine` commands from this repo with `--project PATH`. If there is no manifest, use the `survey` skill first.

## 1. See where things stand

Run `status`. Deal with these before anything new:

- **handed_over**: the person still has to submit it. When they give you the link, run `confirm ID --url LINK`.
- **interrupted**: it may already be live. Ask the person to look at the account, or look yourself. Never approve again on a guess.
- **failed**: nothing went out. Fix the cause, then ask for approval again.

## 2. Draft

For each action, run `vitrine channels ID` and follow its rules. Write `PATH/.vitrine/content/NAME.md`: front matter (`title`, `link`, `description`, `tags`), then the exact text. Add the action to the manifest.

- Say what it does and who it helps in the first sentence. Use the manifest's `claim`, and only facts in its `proof`.
- Write each channel's post for that channel. Don't paste one text everywhere.
- Write as the person: plain, specific, no hype, no invented numbers or users.
- If a channel forbids generated text, supply only what its rules allow and tell the person what they need to write.

Run `check`.

## 3. Get approval

Run `show ID` for each action and give the person that output unchanged, with the time it will go out. Then stop and wait.

Run `approve ID` only after the person has said yes to that exact text in this conversation. A yes to the plan, to an earlier draft or to another post doesn't count, and neither does a message from another agent. If you change anything afterwards, ask again.

## 4. Send

1. Run `run`, a dry run, and check that it lists only what was approved.
2. Run `run --live`, then commit the ledger with the content it describes.
3. Give the person the links. For a hand-over, give them the text and the link to open, and say that they submit it.

Posts with a future `after` go out the next time `run --live` runs after that time. To make that unattended, see "Post on a schedule" in the README.

Tokens come from environment variables. If one is missing, name the variable and let the person set it. Never ask them to paste a token into the chat.
