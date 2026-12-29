"""The interface every channel implements.

A channel is one file in vitrine/channels/ that ends with `CHANNEL = MyChannel()`.
Adding the file adds the channel and deleting it removes the channel; nothing else
lists them. tests/test_channel_contract.py runs against every file it finds there.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from urllib.parse import urlencode, urlsplit

POSTED = "posted"            # live, nothing left to do
DRAFTED = "drafted"          # waiting in the person's account for them to publish
HANDED_OVER = "handed_over"  # text and link prepared, the person submits it


@dataclass(frozen=True)
class Post:
    """One content file. `body` is the exact text; the rest is its front matter."""

    body: str
    title: str = ""
    link: str = ""
    description: str = ""
    tags: tuple[str, ...] = ()
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Delivery:
    url: str = ""
    note: str = ""


class Channel(ABC):
    id: str
    name: str
    outcome: str                      # POSTED, DRAFTED or HANDED_OVER
    reach: str                        # who is there, for choosing channels
    rules: tuple[str, ...] = ()       # what the platform allows, for writing posts
    sources: tuple[str, ...] = ()     # pages the rules came from
    checked: str = ""                 # date the rules were last read, YYYY-MM-DD
    options: dict[str, str] = {}      # settings allowed in the manifest: name -> meaning
    required: tuple[str, ...] = ()    # the options that must be set
    secrets: tuple[str, ...] = ()     # environment variables; never put these in a manifest

    @abstractmethod
    def problems(self, post: Post, options: dict) -> list[str]:
        """Reasons this post can't go to this channel. Empty when it can."""

    @abstractmethod
    def render(self, post: Post, options: dict) -> str:
        """Exactly what will be sent, for the person to approve."""

    @abstractmethod
    def deliver(self, post: Post, options: dict, secrets: dict, key: str, request) -> Delivery:
        """Send it, or prepare it when `outcome` is HANDED_OVER.

        `key` is stable for this action, for platforms that drop duplicates.
        `request` is vitrine.web.request; tests pass a fake.
        """


class PersonChannel(Channel):
    """A channel where the person submits. Subclasses only build the link to open."""

    outcome = HANDED_OVER

    @abstractmethod
    def open_url(self, post: Post, options: dict) -> str: ...

    def render(self, post, options):
        parts = [f"Open: {self.open_url(post, options)}"]
        parts += [f"{k}: {v}" for k, v in (("Title", post.title), ("Link", post.link)) if v]
        return "\n".join(parts) + (f"\n\n{post.body}" if post.body else "")

    def deliver(self, post, options, secrets, key, request):
        return Delivery(url=self.open_url(post, options), note="Ready for you to submit.")


def with_query(url: str, /, **params: str) -> str:
    return f"{url}?{urlencode({k: v for k, v in params.items() if v})}"


def missing(post: Post, *names: str) -> list[str]:
    return [f"needs `{n}` in the front matter" for n in names if not getattr(post, n)]


def too_long(what: str, length: int, limit: int) -> list[str]:
    return [f"{what} is {length} characters; the limit is {limit}"] if length > limit else []


def unsafe_server(url: str) -> list[str]:
    """A password is sent to this address, so it must be encrypted. This machine is exempt, for tests."""
    parts = urlsplit(url)
    if parts.hostname and (parts.scheme == "https" or parts.hostname == "127.0.0.1"):
        return []
    return [f"server `{url}` must start with https://"]
