import subprocess
from pathlib import Path

import pytest
import yaml

BASE = {
    "version": 1,
    "surveyed": "2026-12-29",
    "project": {"name": "Demo", "summary": "A demo.", "stage": "usable"},
    "readiness": [],
    "audience": {
        "primary": {
            "who": "People who test", "need": "A project to test with", "found_in": ["Here"],
            "convinced_by": "It working", "confidence": "high",
            "evidence": [{"claim": "It is a demo", "source": "README.md"}],
        }
    },
    "message": {"claim": "It demos.", "proof": [{"claim": "It is a demo", "source": "README.md"}]},
    "channels": [
        {"id": "bluesky", "why": "Testers are there", "options": {"handle": "demo.bsky.social"}},
        {"id": "hackernews", "why": "Testers are there too"},
    ],
    "actions": [
        {"id": "hello", "channel": "bluesky", "content": "content/hello.md"},
        {"id": "show", "channel": "hackernews", "content": "content/show.md"},
    ],
}


class Project:
    def __init__(self, path: Path):
        self.path = path
        self.data = yaml.safe_load(yaml.safe_dump(BASE))
        (path / ".vitrine/content").mkdir(parents=True)
        (path / "README.md").write_text("# Demo\n", "utf-8")
        self.write("hello.md", "Hello from the demo.\n")
        self.write("show.md", "---\ntitle: 'Show HN: Demo'\nlink: https://example.com\n---\n")
        self.save()

    def write(self, name: str, text: str) -> None:
        (self.path / ".vitrine/content" / name).write_text(text, "utf-8")

    def save(self) -> None:
        (self.path / ".vitrine/manifest.yml").write_text(yaml.safe_dump(self.data), "utf-8")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.path), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            check=True, capture_output=True, text=True,
        ).stdout


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)
