import re

from vitrine.channel import DRAFTED, Channel, Delivery, missing


class DevTo(Channel):
    id = "devto"
    name = "DEV (dev.to)"
    outcome = DRAFTED
    reach = "Working developers, many early in their career, looking for tutorials and write-ups."
    rules = (
        "AI-assisted articles must say so, and must not promote your own business, program or course.",
        "So write something useful without the project, or have the person write it. Never a launch post.",
        "Up to 4 tags, letters and digits only.",
        "The engine only creates a private draft. The person sets the AI disclosure and publishes.",
    )
    sources = (
        "https://dev.to/guidelines-for-ai-assisted-articles-on-dev",
        "https://developers.forem.com/api/v1",
    )
    checked = "2026-12-29"
    secrets = ("DEVTO_API_KEY",)

    def problems(self, post, options):
        found = missing(post, "title", "body")
        if len(post.tags) > 4:
            found.append(f"has {len(post.tags)} tags; the limit is 4")
        found += [f"tag `{t}` may only use lowercase letters and digits" for t in post.tags if not re.fullmatch(r"[a-z0-9]+", t)]
        return found

    def render(self, post, options):
        head = [f"Private draft: {post.title}", f"Tags: {', '.join(post.tags) or 'none'}"]
        if post.description:
            head.append(f"Description: {post.description}")
        if post.link:
            head.append(f"Canonical link: {post.link}")
        return "\n".join(head) + f"\n\n{post.body}"

    def deliver(self, post, options, secrets, key, request):
        article = {
            "title": post.title, "body_markdown": post.body, "published": False,
            "tags": list(post.tags), "description": post.description,
        }
        if post.link:
            article["canonical_url"] = post.link
        request(
            "POST", "https://dev.to/api/articles",
            headers={"api-key": secrets["DEVTO_API_KEY"], "Accept": "application/vnd.forem.api-v1+json"},
            data={"article": article},
            publishes=True,
        )
        return Delivery(url="https://dev.to/dashboard", note="Draft saved. Set the AI disclosure, then publish.")


CHANNEL = DevTo()
