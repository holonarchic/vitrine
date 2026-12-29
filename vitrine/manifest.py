"""Loads and checks .vitrine/ in a surveyed project."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from importlib.resources import files
from pathlib import Path

import jsonschema
import yaml

from vitrine.channel import Channel, Post

SCHEMA = json.loads(files("vitrine").joinpath("manifest.schema.json").read_text("utf-8"))
POST_FIELDS = ("title", "link", "description")


class ManifestError(Exception):
    pass


@dataclass(frozen=True)
class Action:
    id: str
    entry: str            # the channel's id in the manifest
    channel: Channel
    options: dict
    post: Post
    after: datetime | None

    @property
    def text(self) -> str:
        return self.channel.render(self.post, self.options)

    @property
    def fingerprint(self) -> str:
        """Changes when the content, the destination or the time does, which cancels an approval."""
        p = self.post
        what = [
            self.channel.id, self.options, str(self.after),
            p.body, p.title, p.link, p.description, p.tags, p.extra, self.text,
        ]
        return hashlib.sha256(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Plan:
    data: dict
    actions: list[Action]
    problems: list[str]                 # about the manifest as a whole
    action_problems: dict[str, list[str]]
    waiting: dict[str, list[str]]       # readiness gaps to fix first, by action


def folder(project: Path) -> Path:
    return project / ".vitrine"


def read_post(path: Path) -> Post:
    text = path.read_text("utf-8").replace("\r\n", "\n")
    front = {}
    if text.startswith("---\n"):
        head, found, text = text[4:].partition("\n---\n")
        if not found:
            raise ManifestError(f"{path.name}: the front matter has no closing ---")
        front = yaml.safe_load(head) or {}
        if not isinstance(front, dict):
            raise ManifestError(f"{path.name}: the front matter isn't a list of `name: value` lines")
    tags = front.pop("tags", None) or []
    if not isinstance(tags, list):
        raise ManifestError(f"{path.name}: `tags` must be a list")
    fields = {k: str(front.pop(k, None) or "").strip() for k in POST_FIELDS}
    return Post(body=text.strip(), tags=tuple(str(t) for t in tags), extra=front, **fields)


def parse_after(value) -> datetime | None:
    if value is None:
        return None
    when = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    if when.tzinfo is None:
        raise ValueError("no time zone")
    return when.astimezone(timezone.utc)


def load(project: Path, channels: dict[str, Channel]) -> Plan:
    path = folder(project) / "manifest.yml"
    try:
        data = yaml.safe_load(path.read_text("utf-8"))
    except FileNotFoundError:
        raise ManifestError(f"no manifest at {path}") from None
    except yaml.YAMLError as e:
        raise ManifestError(f"{path} isn't valid YAML: {e}") from None
    if isinstance(data, dict) and isinstance(data.get("surveyed"), date):
        data["surveyed"] = data["surveyed"].isoformat()
    errors = sorted(jsonschema.Draft202012Validator(SCHEMA).iter_errors(data), key=lambda e: str(e.path))
    if errors:
        raise ManifestError("\n".join(f"{'.'.join(map(str, e.path)) or 'manifest'}: {e.message}" for e in errors))

    problems = _evidence_problems(project, data)
    entries, entry_problems = {}, {}
    for c in data["channels"]:
        if c["id"] in entries:
            problems.append(f"channel `{c['id']}` is listed twice")
        entries[c["id"]] = c
        entry_problems[c["id"]] = _entry_problems(c, channels)
        problems += [f"channel `{c['id']}`: {p}" for p in entry_problems[c["id"]]]
    blocked = {}
    for r in data["readiness"]:
        for b in r["blocks"]:
            blocked.setdefault(b, []).append(f"fix first: {r['gap']}")
            if b not in entries:
                problems.append(f"readiness: `{b}` isn't a chosen channel")

    actions, action_problems, waiting = [], {}, {}
    for a in data["actions"]:
        if a["id"] in action_problems:
            problems.append(f"action `{a['id']}` is listed twice")
            continue
        found = action_problems[a["id"]] = []
        entry = entries.get(a["channel"])
        if entry is None:
            found.append(f"channel `{a['channel']}` isn't one of the chosen channels")
            continue
        found += entry_problems[a["channel"]]
        waiting[a["id"]] = blocked.get(a["channel"], [])
        channel = channels.get(entry.get("uses", entry["id"]))
        if channel is None:
            continue
        try:
            post = read_post(folder(project) / a["content"])
            after = parse_after(a.get("after"))
        except FileNotFoundError:
            found.append(f"{a['content']} doesn't exist")
            continue
        except (ManifestError, yaml.YAMLError) as e:
            found.append(str(e))
            continue
        except ValueError:
            found.append("`after` must be a date and time with a time zone, such as 2027-01-05T17:00:00Z")
            continue
        options = entry.get("options") or {}
        found += channel.problems(post, options)
        actions.append(Action(a["id"], entry["id"], channel, options, post, after))
    return Plan(data, actions, problems, action_problems, waiting)


def _entry_problems(entry: dict, channels: dict[str, Channel]) -> list[str]:
    uses = entry.get("uses", entry["id"])
    channel = channels.get(uses)
    if channel is None:
        return [f"there is no channel file for `{uses}`"]
    options = entry.get("options") or {}
    found = [f"needs the option `{o}`" for o in channel.required if not options.get(o)]
    # Refusing unknown options also keeps a token from being pasted into the manifest.
    found += [f"has no option `{o}`" for o in options if o not in channel.options]
    return found


def _evidence_problems(project: Path, data: dict) -> list[str]:
    audience = data["audience"]
    cited = [e for p in (audience["primary"], *audience.get("secondary", [])) for e in p["evidence"]]
    cited += data["message"]["proof"]
    root = project.resolve()
    found = []
    for e in cited:
        source = e["source"]
        if source.startswith(("https://", "http://")):
            continue
        target = (root / source.split("#")[0]).resolve()
        if not target.is_relative_to(root) or not target.exists():
            found.append(f"evidence for \"{e['claim']}\" cites `{source}`, which isn't in the project")
    return found
