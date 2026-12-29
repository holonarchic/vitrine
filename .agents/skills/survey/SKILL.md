---
name: survey
description: Survey a project, decide who it is for and where to reach them, and write its .vitrine/manifest.yml. Use when asked to survey, plan distribution for, or find the audience or channels of a project.
---

# Survey a project

You decide the audience and channels. The `vitrine` commands gather facts and check your work. Run them from this repo with `--project PATH`.

## 1. Read

1. Run `vitrine --project PATH survey`. Its `likely_gaps` are hints, not findings: confirm each one.
2. Read the README, the agent rules and whatever explains why the project exists. Look for any earlier plan for reaching people, and build on it.
3. If `.vitrine/` exists, read the manifest and ledger. Update the plan. Never change the ledger by hand.

## 2. Find the audience

Name one primary audience, and up to two secondary ones, narrow enough that you could list ten real places they gather. "Developers" is too wide.

- Search for where people discuss this problem, the closest alternatives, and what those did to be found. Open the pages you rely on.
- Every claim needs evidence: a file in the project, or a URL you opened. If you only have a hunch, set `confidence: low`.
- Say who it is not for.

## 3. Judge readiness

List what would waste a visitor's first look: no way to try it, no example, no licence, a claim nothing backs up. For each gap, name the channels that must wait. A one-shot channel such as Hacker News should wait for more than a small one does.

If the honest answer is "not ready", the plan is the list of fixes and no actions. Say so plainly.

## 4. Choose channels

1. List where people already get this kind of project: package registries, app stores, mod sites, directories. Include places Vitrine has no channel for.
2. Run `vitrine channels`, then `vitrine channels ID` for each candidate, and follow its rules.
3. Choose the few where the primary audience already is. Two good ones beat six.
4. For a place without its own file, use `uses: venue`. Outside software this is often most of the plan.
5. Check that each venue is active and open: next date, whether calls have closed, how to propose.
6. Record the serious candidates you turned down, and why, under `rejected`. Judge each site by its own rules. If the only problem is something the person can fix, such as an unreleased package, keep the channel and add the problem to `readiness`.

## 5. Write the manifest

Write `PATH/.vitrine/manifest.yml`. The schema is `vitrine/manifest.schema.json`.

- Write prose in block style (`why: ...` on its own line). Inside `{}`, a comma ends the value.
- No tokens or passwords, and nothing the person would not want public if the repo is public.
- Leave `actions` empty unless asked for posts too. The `distribute` skill writes them.

Run `vitrine --project PATH check` until it passes. Then tell the person the primary audience, the channels in order, what to fix first, and any channel they would expect that you rejected, with the reason. Ask before pushing to the project's repo if they haven't already asked for it.
