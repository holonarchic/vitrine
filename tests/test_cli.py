"""The commands end to end, posting to a server on this machine that stands in for Bluesky."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from vitrine.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def bluesky(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("BLUESKY_APP_PASSWORD", "app-password")
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, self.headers.get("Authorization"), body))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"accessJwt": "jwt", "did": "did:plc:me", "uri": "at://did:plc:me/app.bsky.feed.post/3k"}).encode())

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", calls
    httpd.shutdown()


def test_the_whole_loop(project, bluesky, capsys):
    server, calls = bluesky
    project.data["channels"][0]["options"]["server"] = server
    project.save()

    def vitrine(*args):
        code = main(["--project", str(project.path), *args])
        return code, "".join(capsys.readouterr())

    assert vitrine("check") == (0, "The manifest and 2 actions are fine.\n")
    assert "Hello from the demo." in vitrine("show", "hello")[1]
    assert "Nothing to send." in vitrine("run", "--live")[1]

    vitrine("approve", "hello")
    assert "dry run" in vitrine("run")[1]
    assert calls == []

    code, out = vitrine("run", "--live")
    assert code == 0 and "https://bsky.app/profile/did:plc:me/post/3k" in out
    assert [c[0].rsplit(".", 1)[-1] for c in calls] == ["createSession", "createRecord"]
    assert calls[1][1] == "Bearer jwt" and calls[1][2]["record"]["text"] == "Hello from the demo."

    assert "Nothing to send." in vitrine("run", "--live")[1]
    assert len(calls) == 2
    assert "hello  [bluesky]  done" in vitrine("status")[1]
    assert "app-password" not in (project.path / ".vitrine/ledger.jsonl").read_text()


def test_a_scheduled_job_leaves_hand_overs_for_the_person(project, capsys):
    main(["--project", str(project.path), "approve", "show"])
    main(["--project", str(project.path), "run", "--unattended"])
    assert "Nothing to send." in capsys.readouterr().out
    main(["--project", str(project.path), "run"])
    assert "would go to hackernews" in capsys.readouterr().out


def test_a_waiting_plan_is_still_a_valid_plan(project, capsys):
    project.data["readiness"] = [{"gap": "No demo.", "fix": "Record one.", "blocks": ["hackernews"]}]
    project.save()
    assert main(["--project", str(project.path), "check"]) == 0
    assert "action `show` waits. Fix first: No demo." in capsys.readouterr().out


def test_says_what_is_missing(tmp_path, capsys):
    assert main(["--project", str(tmp_path), "status"]) == 1
    assert "no manifest at" in capsys.readouterr().err


def test_claude_skills_match_the_shared_ones():
    def tree(folder):
        return {p.relative_to(ROOT / folder): p.read_bytes() for p in (ROOT / folder).rglob("*") if p.is_file()}

    assert tree(".agents/skills") == tree(".claude/skills"), "run: python scripts/sync_skills.py"
