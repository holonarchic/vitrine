"""Facts about a project that need no judgment. The agent reads the project for the rest."""

import json
import re
import subprocess
import tomllib
import urllib.request
from collections import Counter
from pathlib import Path

import yaml

IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}
VIDEOS = {".mp4", ".webm", ".mov"}
HOW_TO = re.compile(r"install|usage|quick ?start|getting started|set ?up|run\b|how to", re.I)


def survey(project: Path) -> dict:
    names = _git(project, "ls-files").splitlines()
    if not names:
        names = [p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file() and ".git" not in p.parts]
    root = {n.lower(): n for n in names if "/" not in n}
    readme = _readme(project, root)
    repo = _repo(project)
    github = _github(repo) if repo else None
    facts = {
        "folder": project.resolve().name,
        "described_as": _descriptions(project, root),
        "repo": repo,
        "github": github or "not readable from here (private, or no network access)",
        "git": _history(project),
        "files": _files(names),
        "readme": readme,
        "has": {
            "licence": any(n.startswith(("license", "licence", "copying")) for n in root),
            "changelog": any(n.startswith(("changelog", "changes", "history")) for n in root),
            "tests": any(re.search(r"(^|/)(tests?|spec)/|(^|/)test_|\.test\.", n) for n in names),
            "ci": any(n.startswith(".github/workflows/") for n in names),
            "docs": any(n.startswith("docs/") for n in names),
            "agent_rules": sorted(n for k, n in root.items() if k in ("agents.md", "claude.md")),
            "manifest": ".vitrine/manifest.yml" in names or (project / ".vitrine/manifest.yml").exists(),
        },
    }
    facts["likely_gaps"] = _gaps(facts)
    return facts


def _git(project: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip() if done.returncode == 0 else ""


def _repo(project: Path) -> str | None:
    found = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", _git(project, "remote", "get-url", "origin"))
    return found.group(1) if found else None


def _github(repo: str) -> dict | None:
    """Public details only. Reading them needs no token."""
    try:
        with urllib.request.urlopen(
            urllib.request.Request(f"https://api.github.com/repos/{repo}", headers={"User-Agent": "vitrine"}), timeout=15
        ) as reply:
            data = json.load(reply)
    except (OSError, ValueError):
        return None
    keys = ("visibility", "description", "homepage", "topics", "stargazers_count", "forks_count", "created_at", "archived")
    return {k: data.get(k) for k in keys}


def _history(project: Path) -> dict:
    dates = _git(project, "log", "--format=%as").splitlines()
    return {
        "commits": len(dates),
        "first": dates[-1] if dates else None,
        "last": dates[0] if dates else None,
        "last_90_days": len(_git(project, "log", "--since=90 days ago", "--format=%h").splitlines()),
        "authors": len(set(_git(project, "log", "--format=%ae").splitlines())),
        "tags": _git(project, "tag", "--sort=-creatordate").splitlines()[:5],
        "partial_clone": _git(project, "rev-parse", "--is-shallow-repository") == "true",
    }


def _files(names: list[str]) -> dict:
    suffixes = Counter(Path(n).suffix.lower() for n in names)
    return {
        "count": len(names),
        "top_types": {k or "(none)": v for k, v in suffixes.most_common(8)},
        "folders": sorted({n.split("/")[0] for n in names if "/" in n}),
        "images": [n for n in names if Path(n).suffix.lower() in IMAGES][:30],
        "videos": [n for n in names if Path(n).suffix.lower() in VIDEOS][:10],
    }


def _readme(project: Path, root: dict) -> dict | None:
    name = next((root[k] for k in ("readme.md", "readme.rst", "readme.txt", "readme") if k in root), None)
    if name is None:
        return None
    text = (project / name).read_text("utf-8", errors="replace")
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    headings = re.findall(r"^#{1,3} +(.+?) *$", prose, re.M)
    return {
        "file": name,
        "words": len(prose.split()),
        "headings": headings,
        "code_blocks": text.count("```") // 2,
        "images": len(re.findall(r"!\[|<img|<video", prose)),
        "links": list(dict.fromkeys(re.findall(r"https?://[^\s)>\"'\]]+", prose)))[:30],
        "says_how_to_run": any(HOW_TO.search(h) for h in headings),
    }


def _descriptions(project: Path, root: dict) -> dict:
    """What the project already says about itself, by file."""
    readers = {
        ".alignment.yml": lambda t: _pick(yaml.safe_load(t), "name", "summary", "status", "profile"),
        "package.json": lambda t: _pick(json.loads(t), "name", "description", "keywords", "homepage", "version"),
        "pyproject.toml": lambda t: _pick(tomllib.loads(t).get("project"), "name", "description", "keywords", "urls", "version"),
        "cargo.toml": lambda t: _pick(tomllib.loads(t).get("package"), "name", "description", "keywords", "homepage", "version"),
    }
    found = {}
    for key, read in readers.items():
        if key in root:
            try:
                found[root[key]] = read((project / root[key]).read_text("utf-8"))
            except (ValueError, yaml.YAMLError) as e:
                found[root[key]] = {"unreadable": str(e)}
    return found


def _pick(data, *keys: str) -> dict:
    return {k: data[k] for k in keys if data.get(k)} if isinstance(data, dict) else {}


def _gaps(facts: dict) -> list[str]:
    readme, github = facts["readme"], facts["github"]
    gaps = []
    if readme is None:
        gaps.append("There is no README.")
    else:
        if readme["words"] < 150:
            gaps.append(f"The README is {readme['words']} words long.")
        if not readme["says_how_to_run"]:
            gaps.append("No README heading says how to install or run it.")
        if not readme["images"]:
            gaps.append("The README shows no picture or demo.")
    if not facts["has"]["licence"]:
        gaps.append("There is no licence, so others can't legally reuse it.")
    if isinstance(github, dict):
        if github["visibility"] != "public":
            gaps.append("The repo isn't public.")
        gaps += [f"The GitHub {name} is empty." for name in ("description", "homepage", "topics") if not github[name]]
    return gaps
