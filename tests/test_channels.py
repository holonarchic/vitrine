"""What each automatic channel puts on the wire, and the rules worth a test of their own."""

from vitrine import channels
from vitrine.channel import Post
from vitrine.channels.bluesky import facets

ALL = channels.load()


class Recorder:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.replies.pop(0)


def test_bluesky_sends_text_card_and_byte_ranges():
    r = Recorder({"accessJwt": "jwt", "did": "did:plc:me"}, {"uri": "at://did:plc:me/app.bsky.feed.post/3k"})
    post = Post(body="Héllo #demo https://example.com/x.", title="T", link="https://example.com")
    done = ALL["bluesky"].deliver(post, {"handle": "me.bsky.social"}, {"BLUESKY_APP_PASSWORD": "pw"}, "k", r)
    assert done.url == "https://bsky.app/profile/did:plc:me/post/3k"
    login, create = r.calls
    assert not login[2].get("publishes") and create[2]["publishes"]
    record = create[2]["data"]["record"]
    assert record["embed"]["external"]["uri"] == "https://example.com"
    raw = record["text"].encode()
    assert [raw[f["index"]["byteStart"]:f["index"]["byteEnd"]] for f in record["facets"]] == [b"https://example.com/x", b"#demo"]


def test_bluesky_ignores_numbers_and_url_fragments():
    assert [f["features"][0]["$type"][-4:] for f in facets("We're #1 at https://example.com/#top")] == ["link"]


def test_bluesky_limit():
    assert not ALL["bluesky"].problems(Post(body="x" * 300), {})
    assert ALL["bluesky"].problems(Post(body="x" * 301), {})


def test_mastodon_counts_links_as_23_and_adds_the_link():
    m, r = ALL["mastodon"], Recorder({"url": "https://m.example/@me/1"})
    long_link = "https://example.com/" + "a" * 400
    post = Post(body="x" * 470, link=long_link)
    assert not m.problems(post, {"server": "https://m.example"})
    m.deliver(post, {"server": "https://m.example/"}, {"MASTODON_ACCESS_TOKEN": "t"}, "key-1", r)
    method, url, sent = r.calls[0]
    assert (method, url) == ("POST", "https://m.example/api/v1/statuses")
    assert sent["form"]["status"].endswith(long_link)
    assert sent["headers"]["Idempotency-Key"] == "key-1"


def test_devto_only_ever_makes_a_draft():
    r = Recorder({})
    ALL["devto"].deliver(Post(body="B", title="T"), {}, {"DEVTO_API_KEY": "k"}, "k", r)
    assert r.calls[0][2]["data"]["article"]["published"] is False


def test_hackernews_takes_no_text():
    post = Post(body="We built this.", title="Show HN: Demo", link="https://example.com")
    assert any("generated text" in p for p in ALL["hackernews"].problems(post, {}))


def test_github_profile_keeps_what_it_replaced():
    r = Recorder({"description": "old", "homepage": "", "topics": ["a"]}, {}, {})
    post = Post(body="", description="new", tags=("b",))
    done = ALL["github-profile"].deliver(post, {"repo": "o/r"}, {"VITRINE_GITHUB_TOKEN": "t"}, "k", r)
    assert "old" in done.note
    assert [c[0] for c in r.calls] == ["GET", "PATCH", "PUT"]
    assert "homepage" not in r.calls[1][2]["data"]


def test_passwords_only_go_to_encrypted_servers():
    post = Post(body="Hi")
    for channel, server in (("bluesky", "http://evil.example"), ("mastodon", "http://evil.example"), ("mastodon", "evil.example")):
        assert ALL[channel].problems(post, {"server": server}) == [f"server `{server}` must start with https://"]
    assert "https://evil.example" in ALL["bluesky"].render(post, {"handle": "me", "server": "https://evil.example"})
