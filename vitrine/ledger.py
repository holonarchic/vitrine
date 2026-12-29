"""What has happened to each action, one JSON line per event, only ever appended to."""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from vitrine.channel import DRAFTED, HANDED_OVER, POSTED
from vitrine.manifest import Action, folder

DRAFT = "draft"
CHANGED = "changed since approval"
APPROVED = "approved"
INTERRUPTED = "interrupted"
FAILED = "failed"
DONE = "done"

FINISHED = {POSTED: DONE, DRAFTED: DONE, "confirmed": DONE, HANDED_OVER: HANDED_OVER}


class LedgerError(Exception):
    pass


class Ledger:
    def __init__(self, project: Path, push: bool = False):
        self.project, self.push = project, push
        self.path = folder(project) / "ledger.jsonl"
        self.events = []
        if self.path.exists():
            for number, line in enumerate(self.path.read_text("utf-8").splitlines(), 1):
                try:
                    if line.strip():
                        self.events.append(json.loads(line))
                except ValueError:
                    raise LedgerError(f"{self.path} line {number} isn't valid; fix it before posting") from None

    def last(self, action_id: str) -> dict:
        return next((e for e in reversed(self.events) if e["action"] == action_id), {})

    def state(self, action: Action) -> str:
        last = self.last(action.id)
        event = last.get("event")
        if event in FINISHED:
            return FINISHED[event]
        if event in ("started", "unclear"):
            return INTERRUPTED
        if event == "failed":
            return FAILED
        if event == "approved":
            return APPROVED if last["fingerprint"] == action.fingerprint else CHANGED
        return DRAFT

    def add(self, action_id: str, event: str, **details) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        entry = {"at": now, "action": action_id, "event": event, **{k: v for k, v in details.items() if v}}
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.events.append(entry)
        if self.push:
            self._git("add", "--", str(self.path.relative_to(self.project)))
            self._git("commit", "-m", f"Vitrine: {action_id} {event}", "--", str(self.path.relative_to(self.project)))
            self._git("push")

    def pull(self) -> None:
        """Pick up events from other runs before deciding what is due."""
        if self.push:
            self._git("pull", "--ff-only")
            self.__init__(self.project, self.push)

    def _git(self, *args: str) -> None:
        done = subprocess.run(["git", "-C", str(self.project), *args], capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            raise LedgerError(f"git {args[0]} failed: {(done.stderr or done.stdout).strip()}")
