import re

from vitrine.channel import POSTED, Channel, Delivery, too_long, unsafe_server


class Mastodon(Channel):
    id = "mastodon"
    name = "Mastodon"
    outcome = POSTED
    reach = "Open source, academic and privacy-minded communities, grouped by server. Found through hashtags."
    rules = (
        "500 characters by default; every link counts as 23.",
        "Each server has its own rules on promotion and automated posts. Read them before choosing it.",
    )
    sources = (
        "https://docs.joinmastodon.org/methods/statuses/",
        "https://docs.joinmastodon.org/user/posting/",
    )
    checked = "2026-12-29"
    options = {
        "server": "such as https://mastodon.social",
        "limit": "the server's character limit, if it isn't 500",
        "visibility": "public (default) or unlisted",
        "language": "two-letter code, default en",
    }
    required = ("server",)
    secrets = ("MASTODON_ACCESS_TOKEN",)

    def text(self, post):
        return post.body if not post.link or post.link in post.body else f"{post.body}\n\n{post.link}".strip()

    def problems(self, post, options):
        text = self.text(post)
        counted = re.sub(r"https?://\S+", "x" * 23, text)
        limit = options.get("limit", 500)
        if not isinstance(limit, int):
            return [f"limit `{limit}` must be a number"]
        found = too_long("text", len(counted), limit) + unsafe_server(options.get("server", ""))
        if not text:
            found.append("has no text")
        if options.get("visibility", "public") not in ("public", "unlisted"):
            found.append("visibility must be public or unlisted")
        return found

    def render(self, post, options):
        return f"On {options.get('server')} ({options.get('visibility', 'public')}):\n\n{self.text(post)}"

    def deliver(self, post, options, secrets, key, request):
        reply = request(
            "POST", f"{options['server'].rstrip('/')}/api/v1/statuses",
            headers={"Authorization": f"Bearer {secrets['MASTODON_ACCESS_TOKEN']}", "Idempotency-Key": key},
            form={
                "status": self.text(post),
                "visibility": options.get("visibility", "public"),
                "language": options.get("language", "en"),
            },
            publishes=True,
        )
        return Delivery(url=reply.get("url") or "")


CHANNEL = Mastodon()
