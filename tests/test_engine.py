import json
from datetime import datetime, timezone

import pytest

from vitrine import channels, engine, ledger, manifest, web
from vitrine.ledger import Ledger, LedgerError
from vitrine.manifest import ManifestError

NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)
ENV = {"BLUESKY_APP_PASSWORD": "pw"}


def load(project):
    return manifest.load(project.path, channels.load())


def step(project, action="hello", now=NOW, env=ENV, book=None):
    return next(s for s in engine.steps(load(project), book or Ledger(project.path), now, env) if s.action.id == action)


def approve(project, action="hello", **kwargs):
    plan = load(project)
    engine.approve(next(a for a in plan.actions if a.id == action), plan, Ledger(project.path), **kwargs)


class Server:
    """Stands in for the network and counts public posts."""

    def __init__(self, error=None):
        self.error, self.posts = error, 0

    def __call__(self, method, url, publishes=False, **kwargs):
        if publishes:
            self.posts += 1
            if self.error:
                raise self.error
        return {"accessJwt": "t", "did": "d", "uri": "at://d/app.bsky.feed.post/1"}


def test_nothing_goes_out_without_approval(project):
    assert step(project).state == ledger.DRAFT
    with pytest.raises(ValueError):
        engine.send(step(project), Ledger(project.path), ENV, Server())


def test_an_approved_post_goes_out_once(project):
    approve(project)
    server, book = Server(), Ledger(project.path)
    assert engine.send(step(project), book, ENV, server) == "posted"
    assert step(project).state == ledger.DONE and not step(project).ready
    with pytest.raises(LedgerError):
        approve(project)
    assert server.posts == 1


@pytest.mark.parametrize("edit", ["text", "account", "time"])
def test_any_edit_cancels_the_approval(project, edit):
    approve(project)
    if edit == "text":
        project.write("hello.md", "Hello from the demo!\n")
    elif edit == "account":
        project.data["channels"][0]["options"]["handle"] = "other.bsky.social"
    else:
        project.data["actions"][0]["after"] = "2026-12-30T00:00:00Z"
    project.save()
    assert step(project).state == ledger.CHANGED and not step(project).ready


def test_waits_for_its_time(project):
    project.data["actions"][0]["after"] = "2027-01-05T17:00:00Z"
    project.save()
    approve(project)
    assert not step(project).ready
    assert step(project, now=datetime(2027, 1, 5, 17, 0, 1, tzinfo=timezone.utc)).ready


def test_waits_for_its_secret(project):
    approve(project)
    assert step(project, env={}).why_not == ["BLUESKY_APP_PASSWORD isn't set"]


def test_a_refused_post_needs_a_new_approval(project):
    approve(project)
    assert engine.send(step(project), Ledger(project.path), ENV, Server(web.Refused("400"))) == "failed"
    assert step(project).state == ledger.FAILED and not step(project).ready
    approve(project)
    assert step(project).ready


@pytest.mark.parametrize("error", [web.Uncertain("timed out"), KeyError("uri")])
def test_a_cut_off_post_is_never_retried_blindly(project, error):
    approve(project)
    try:
        engine.send(step(project), Ledger(project.path), ENV, Server(error))
    except KeyError:
        pass
    assert step(project).state == ledger.INTERRUPTED and not step(project).ready
    with pytest.raises(LedgerError, match="may be live"):
        approve(project)
    approve(project, checked=True)
    assert step(project).ready


def test_a_handed_over_post_waits_for_its_link(project):
    approve(project, "show")
    s = step(project, "show")
    assert engine.send(s, Ledger(project.path), ENV, Server()) == "handed_over"
    assert not step(project, "show").ready
    engine.confirm(s.action, Ledger(project.path), "https://news.ycombinator.com/item?id=1")
    assert step(project, "show").state == ledger.DONE


def test_a_readiness_gap_blocks_its_channel(project):
    project.data["readiness"] = [{"gap": "No demo", "fix": "Record one", "blocks": ["hackernews"]}]
    project.save()
    with pytest.raises(LedgerError, match="No demo"):
        approve(project, "show")
    approve(project, "hello")


def test_evidence_must_exist(project):
    project.data["message"]["proof"][0]["source"] = "docs/benchmarks.md"
    project.save()
    assert "docs/benchmarks.md" in load(project).problems[0]
    with pytest.raises(LedgerError, match="benchmarks"):
        approve(project)


@pytest.mark.parametrize("source", ["../outside.md", "/etc/hostname"])
def test_evidence_must_be_inside_the_project(project, source):
    project.data["message"]["proof"][0]["source"] = source
    project.save()
    assert load(project).problems


def test_a_token_in_the_manifest_is_refused(project):
    project.data["channels"][0]["options"]["password"] = "hunter2"
    project.save()
    assert any("no option `password`" in p for p in load(project).problems)


def test_a_removed_channel_is_reported(project):
    without = {k: v for k, v in channels.load().items() if k != "bluesky"}
    plan = manifest.load(project.path, without)
    assert any("no channel file for `bluesky`" in p for p in plan.problems)
    assert [a.id for a in plan.actions] == ["show"]


def test_one_module_can_serve_two_channels(project):
    project.data["channels"].append({"id": "seminar", "uses": "venue", "why": "w", "options": {"name": "S", "url": "https://s.example", "how": "Email"}})
    project.data["actions"].append({"id": "talk", "channel": "seminar", "content": "content/hello.md"})
    project.save()
    assert "S: Email" in step(project, "talk").action.text


@pytest.mark.parametrize("after", ["2027-01-05", "2027-01-05T17:00:00", "soon"])
def test_a_time_needs_a_zone(project, after):
    project.data["actions"][0]["after"] = after
    project.save()
    assert "time zone" in load(project).action_problems["hello"][0]


def test_unquoted_yaml_dates_work(project):
    text = (project.path / ".vitrine/manifest.yml").read_text()
    text = text.replace("surveyed: '2026-12-29'", "surveyed: 2026-12-29")
    text = text.replace("content: content/hello.md", "content: content/hello.md\n  after: 2027-01-05T17:00:00Z")
    (project.path / ".vitrine/manifest.yml").write_text(text)
    assert load(project).actions[0].after == datetime(2027, 1, 5, 17, tzinfo=timezone.utc)


def test_a_bad_manifest_says_where(project):
    del project.data["audience"]["primary"]["who"]
    project.save()
    with pytest.raises(ManifestError, match="audience.primary: 'who'"):
        load(project)


def test_a_damaged_ledger_stops_everything(project):
    (project.path / ".vitrine/ledger.jsonl").write_text('{"action": "hello", "eve')
    with pytest.raises(LedgerError):
        Ledger(project.path)


def test_pushes_the_attempt_before_sending(project, tmp_path_factory, monkeypatch):
    for k in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{k}_NAME", "t")
        monkeypatch.setenv(f"GIT_{k}_EMAIL", "t@example.com")
    remote = tmp_path_factory.mktemp("remote")
    approve(project)
    project.git("init", "-qb", "main")
    project.git("init", "-q", "--bare", str(remote))
    project.git("add", ".")
    project.git("commit", "-qm", "start")
    project.git("remote", "add", "origin", str(remote))
    project.git("push", "-qu", "origin", "main")

    seen = []

    class Watching(Server):
        def __call__(self, *a, publishes=False, **k):
            if publishes:
                seen.append(project.git("show", "origin/main:.vitrine/ledger.jsonl").splitlines()[-1])
            return super().__call__(*a, publishes=publishes, **k)

    engine.send(step(project), Ledger(project.path, push=True), ENV, Watching())
    assert json.loads(seen[0])["event"] == "started"
    assert json.loads(project.git("show", "origin/main:.vitrine/ledger.jsonl").splitlines()[-1])["event"] == "posted"


def test_sends_nothing_when_the_ledger_cannot_be_pushed(project):
    approve(project)
    project.git("init", "-qb", "main")
    server = Server()
    with pytest.raises(LedgerError):
        engine.send(step(project), Ledger(project.path, push=True), ENV, server)
    assert server.posts == 0
    assert step(project).state == ledger.FAILED
