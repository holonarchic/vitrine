"""Runs against every file in vitrine/channels/, so a new channel is covered as soon as it exists."""

import re

import pytest

from vitrine import channels
from vitrine.channel import DRAFTED, HANDED_OVER, POSTED, Channel, Delivery, Post

FOUND = channels.load()

# Enough for every channel to accept one of these. Add to the list if a new channel needs more.
POSTS = [
    Post(body="Some text.", title="A title", link="https://example.com/a", description="A line.", tags=("demo",)),
    Post(body="", title="A title", link="https://example.com/a", description="A line.", tags=("demo",)),
]


def options(channel):
    return {o: "https://example.com" if o in ("url", "server") else "demo/demo" for o in channel.required}


def fake_request(method, url, **kwargs):
    return {"accessJwt": "t", "did": "did:plc:x", "uri": "at://did:plc:x/app.bsky.feed.post/1", "url": "https://example.com/1"}


@pytest.fixture(params=FOUND.values(), ids=FOUND.keys())
def channel(request):
    return request.param


def test_describes_itself(channel):
    assert isinstance(channel, Channel)
    assert re.fullmatch(r"[a-z0-9][a-z0-9-]*", channel.id)
    assert channel.name and channel.reach and channel.rules
    assert channel.outcome in (POSTED, DRAFTED, HANDED_OVER)
    assert set(channel.required) <= set(channel.options)
    assert all(re.fullmatch(r"[A-Z][A-Z0-9_]+", s) for s in channel.secrets)


def test_refuses_an_empty_post(channel):
    assert channel.problems(Post(body=""), options(channel))


def test_checks_shows_and_delivers_a_good_post(channel):
    opts = options(channel)
    post = next((p for p in POSTS if not channel.problems(p, opts)), None)
    assert post, [channel.problems(p, opts) for p in POSTS]
    shown = channel.render(post, opts)
    for part in (post.body, *([post.link] if channel.outcome != HANDED_OVER else [])):
        assert part in shown
    delivery = channel.deliver(post, opts, {s: "secret" for s in channel.secrets}, "key", fake_request)
    assert isinstance(delivery, Delivery)
    assert delivery.url.startswith("https://")
    assert "secret" not in f"{shown}{delivery}"


def test_channels_that_need_no_account_send_nothing(channel):
    if channel.outcome == HANDED_OVER:
        def no_network(*a, **k):
            raise AssertionError("a hand-over must not call anything")
        post = next(p for p in POSTS if not channel.problems(p, options(channel)))
        channel.deliver(post, options(channel), {}, "key", no_network)
        assert not channel.secrets
