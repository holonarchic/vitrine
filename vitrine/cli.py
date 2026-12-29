"""The commands an agent session, a person or a scheduled job runs."""

import argparse
import json
import sys
from pathlib import Path

from vitrine import channels as registry
from vitrine import engine, manifest
from vitrine import ledger as book
from vitrine.channel import HANDED_OVER
from vitrine.ledger import Ledger, LedgerError
from vitrine.manifest import ManifestError
from vitrine.survey import survey


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    try:
        return args.run(args) or 0
    except (ManifestError, LedgerError) as e:
        print(e, file=sys.stderr)
        return 1


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="vitrine", description=__doc__)
    top.add_argument("--project", type=Path, default=Path("."), help="the surveyed project (default: this folder)")
    sub = top.add_subparsers(required=True, metavar="command")

    def command(name, run, text):
        p = sub.add_parser(name, help=text, description=text)
        p.set_defaults(run=run)
        return p

    command("survey", cmd_survey, "print facts about the project as JSON")
    p = command("channels", cmd_channels, "list the channels, or one channel's rules and settings")
    p.add_argument("id", nargs="?")
    command("check", cmd_check, "check the manifest and every post")
    command("status", cmd_status, "say where each action stands")
    p = command("show", cmd_show, "print exactly what an action will send")
    p.add_argument("action")
    p = command("approve", cmd_approve, "record the person's approval of an action's exact text")
    p.add_argument("action")
    p.add_argument("--checked", action="store_true", help="a cut-off attempt was looked up and isn't live")
    p = command("run", cmd_run, "send what is approved and due; only lists it without --live")
    p.add_argument("--live", action="store_true", help="really send")
    p.add_argument(
        "--unattended", action="store_true",
        help="for scheduled jobs: commit and push the ledger around each send, and leave out posts a person submits",
    )
    p = command("confirm", cmd_confirm, "record the link of a post the person submitted")
    p.add_argument("action")
    p.add_argument("--url", required=True)
    return top


def cmd_survey(args):
    print(json.dumps(survey(args.project), indent=2, ensure_ascii=False, default=str))


def cmd_channels(args):
    found = registry.load()
    if args.id is None:
        for c in found.values():
            print(f"{c.id:15} {c.outcome:12} {c.reach}")
        return 0
    if args.id not in found:
        raise ManifestError(f"there is no channel `{args.id}`; run `vitrine channels` for the list")
    c = found[args.id]
    print(f"{c.name} ({c.id})\nOutcome: {c.outcome}\nReach: {c.reach}")
    for title, lines in (
        ("Rules", c.rules),
        ("Options", [f"{k}{' (needed)' if k in c.required else ''}: {v}" for k, v in c.options.items()]),
        ("Environment variables", c.secrets),
        (f"Sources, read {c.checked}" if c.checked else "Sources", c.sources),
    ):
        if lines:
            print(f"{title}:", *lines, sep="\n  - ")
    return 0


def cmd_check(args):
    plan = manifest.load(args.project, registry.load())
    found = list(plan.problems)
    found += [f"action `{a}`: {p}" for a, ps in plan.action_problems.items() for p in ps]
    print("\n".join(found) if found else f"The manifest and {len(plan.actions)} actions are fine.")
    for a, gaps in plan.waiting.items():
        for g in gaps:
            print(f"action `{a}` waits. {g[0].upper()}{g[1:]}")
    return 1 if found else 0


def cmd_status(args):
    plan, ledger = _open(args)
    for s in engine.steps(plan, ledger, engine.utcnow()):
        last = ledger.last(s.action.id)
        extra = last.get("url") or last.get("error") or "; ".join(plan.waiting[s.action.id])
        if s.state == book.APPROVED:
            extra = "; ".join(s.why_not) or "ready to send"
        print(f"{s.action.id}  [{s.action.entry}]  {s.state}{f'  {extra}' if extra else ''}")
    for a, ps in plan.action_problems.items():
        if ps:
            print(f"{a}  has problems: {'; '.join(ps)}")


def cmd_show(args):
    plan, ledger = _open(args)
    a = _action(plan, args.action)
    when = f"not before {a.after:%Y-%m-%d %H:%M} UTC" if a.after else "as soon as it is approved"
    print(f"{a.id} on {a.entry}, {when}. State: {ledger.state(a)}.\n\n{a.text}")


def cmd_approve(args):
    plan, ledger = _open(args)
    a = _action(plan, args.action)
    engine.approve(a, plan, ledger, checked=args.checked)
    print(f"Approved {a.id}. Editing its text, channel or time cancels this.")


def cmd_run(args):
    ledger = Ledger(args.project, push=args.live and args.unattended)
    ledger.pull()
    plan = manifest.load(args.project, registry.load())
    steps = engine.steps(plan, ledger, engine.utcnow())
    if args.unattended:
        steps = [s for s in steps if s.action.channel.outcome != HANDED_OVER]
    worst = 0
    for s in steps:
        if not s.ready:
            if s.state in (book.INTERRUPTED, book.FAILED):
                worst = 1
                last = ledger.last(s.action.id)
                print(f"{s.action.id}: {s.state}, needs a look. {last.get('error', '')}".rstrip())
            elif s.state == book.APPROVED:
                print(f"{s.action.id}: {'; '.join(s.why_not)}")
            continue
        if not args.live:
            print(f"{s.action.id}: would go to {s.action.entry} now (dry run)\n\n{s.action.text}\n")
            continue
        event = engine.send(s, ledger)
        last = ledger.last(s.action.id)
        print(f"{s.action.id}: {event}. {last.get('url') or last.get('error', '')} {last.get('note', '')}".rstrip())
        worst = max(worst, event in (book.FAILED, book.INTERRUPTED))
    if not any(s.ready for s in steps):
        print("Nothing to send.")
    return int(worst)


def cmd_confirm(args):
    plan, ledger = _open(args)
    engine.confirm(_action(plan, args.action), ledger, args.url)
    print("Recorded.")


def _open(args):
    return manifest.load(args.project, registry.load()), Ledger(args.project)


def _action(plan, action_id):
    found = next((a for a in plan.actions if a.id == action_id), None)
    if found is None:
        why = "; ".join(plan.action_problems.get(action_id, [])) or "it isn't in the manifest"
        raise ManifestError(f"can't open action `{action_id}`: {why}")
    return found
