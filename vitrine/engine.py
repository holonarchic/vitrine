"""Decides what is due and sends it. Never sends the same action twice."""

import os
from dataclasses import dataclass
from datetime import datetime, timezone

from vitrine import ledger as book
from vitrine import web
from vitrine.ledger import Ledger, LedgerError
from vitrine.manifest import Action, Plan


@dataclass(frozen=True)
class Step:
    action: Action
    state: str
    why_not: list[str]      # empty when it can be sent now

    @property
    def ready(self) -> bool:
        return not self.why_not


def steps(plan: Plan, ledger: Ledger, now: datetime, env=os.environ) -> list[Step]:
    result = []
    for a in plan.actions:
        state = ledger.state(a)
        why_not = []
        if state == book.APPROVED:
            why_not += plan.problems + plan.action_problems[a.id] + plan.waiting[a.id]
            if a.after and a.after > now:
                why_not.append(f"waits until {a.after:%Y-%m-%d %H:%M} UTC")
            why_not += [f"{s} isn't set" for s in a.channel.secrets if not env.get(s)]
        else:
            why_not.append(state)
        result.append(Step(a, state, why_not))
    return result


def send(step: Step, ledger: Ledger, env=os.environ, request=web.request) -> str:
    """Deliver one ready step. Returns the ledger event it ended in."""
    a = step.action
    if not step.ready:
        raise ValueError(f"{a.id} isn't ready: {step.why_not}")
    # Recorded, and pushed when asked, before anything goes out. A crash after this
    # line leaves `started` as the last event, which stops every later run.
    try:
        ledger.add(a.id, "started", fingerprint=a.fingerprint)
    except LedgerError as e:
        ledger.push = False
        ledger.add(a.id, "failed", error=f"nothing was sent: {e}")
        raise
    secrets = {s: env[s] for s in a.channel.secrets}
    try:
        delivery = a.channel.deliver(a.post, a.options, secrets, f"vitrine-{a.id}-{a.fingerprint}", request)
    except web.Refused as e:
        ledger.add(a.id, "failed", error=str(e))
        return "failed"
    except web.Uncertain as e:
        ledger.add(a.id, "unclear", error=str(e))
        return book.INTERRUPTED
    ledger.add(a.id, a.channel.outcome, url=delivery.url, note=delivery.note)
    return a.channel.outcome


def approve(action: Action, plan: Plan, ledger: Ledger, checked: bool = False) -> None:
    state = ledger.state(action)
    if state in (book.DONE, book.HANDED_OVER):
        raise LedgerError(f"{action.id} already went out. Add a new action to post again.")
    if state == book.INTERRUPTED and not checked:
        raise LedgerError(
            f"{action.id} was cut off while sending and may be live. Look at the account first. If it is there, "
            f"run `vitrine confirm {action.id} --url LINK`. If it isn't, approve again with --checked."
        )
    problems = plan.problems + plan.action_problems[action.id] + plan.waiting[action.id]
    if problems:
        raise LedgerError(f"{action.id} can't be approved: {'; '.join(problems)}")
    if state != book.APPROVED:
        ledger.add(action.id, "approved", fingerprint=action.fingerprint)


def confirm(action: Action, ledger: Ledger, url: str) -> None:
    if ledger.state(action) not in (book.HANDED_OVER, book.INTERRUPTED):
        raise LedgerError(f"{action.id} isn't waiting for a link")
    ledger.add(action.id, "confirmed", url=url)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
