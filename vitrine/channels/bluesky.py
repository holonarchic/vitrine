import re
from datetime import datetime, timezone

from vitrine.channel import POSTED, Channel, Delivery, too_long, unsafe_server

HOME = "https://bsky.social"
LINK = re.compile(r"https?://[^\s<>]+[^\s<>.,;:!?)\"']")
TAG = re.compile(r"(?<!\S)#([^\s#.,;:!?)]*[^\W\d_][^\s#.,;:!?)]*)")


class Bluesky(Channel):
    id = "bluesky"
    name = "Bluesky"
    outcome = POSTED
    reach = "Developers, researchers, journalists, artists. Friendly to small open projects."
    rules = (
        "300 characters. Links inside the text count; a `link` in the front matter becomes a card and doesn't.",
    )
    sources = ("https://atproto.com/blog/create-post",)
    checked = "2026-12-29"
    options = {"handle": "account, such as you.bsky.social", "server": "default https://bsky.social"}
    required = ("handle",)
    secrets = ("BLUESKY_APP_PASSWORD",)

    def problems(self, post, options):
        # The real limit is 300 graphemes. Counting code points is never too lenient.
        found = too_long("text", len(post.body), 300) + unsafe_server(options.get("server", HOME))
        if not post.body:
            found.append("has no text")
        if post.link and not post.title:
            found.append("needs `title` in the front matter for the link card")
        return found

    def render(self, post, options):
        card = f"\n\n[card] {post.title}\n{post.description}\n{post.link}" if post.link else ""
        return f"As {options.get('handle')} on {options.get('server', HOME)}:\n\n{post.body}{card}"

    def deliver(self, post, options, secrets, key, request):
        server = options.get("server", HOME).rstrip("/")
        session = request(
            "POST", f"{server}/xrpc/com.atproto.server.createSession",
            data={"identifier": options["handle"], "password": secrets["BLUESKY_APP_PASSWORD"]},
        )
        record = {
            "$type": "app.bsky.feed.post",
            "text": post.body,
            "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "facets": facets(post.body),
        }
        if post.link:
            record["embed"] = {
                "$type": "app.bsky.embed.external",
                "external": {"uri": post.link, "title": post.title, "description": post.description},
            }
        reply = request(
            "POST", f"{server}/xrpc/com.atproto.repo.createRecord",
            headers={"Authorization": f"Bearer {session['accessJwt']}"},
            data={"repo": session["did"], "collection": "app.bsky.feed.post", "record": record},
            publishes=True,
        )
        return Delivery(url=f"https://bsky.app/profile/{session['did']}/post/{reply['uri'].rsplit('/', 1)[-1]}")


def facets(text: str) -> list[dict]:
    """Bluesky doesn't detect links or tags; each needs its UTF-8 byte range."""
    def facet(match, feature):
        start = len(text[: match.start()].encode())
        return {
            "index": {"byteStart": start, "byteEnd": start + len(match.group(0).encode())},
            "features": [feature],
        }

    links = list(LINK.finditer(text))
    found = [facet(m, {"$type": "app.bsky.richtext.facet#link", "uri": m.group(0)}) for m in links]
    found += [facet(m, {"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1)}) for m in TAG.finditer(text)]
    return found


CHANNEL = Bluesky()
