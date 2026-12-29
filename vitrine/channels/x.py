import re

from vitrine.channel import PersonChannel, too_long, with_query


class X(PersonChannel):
    id = "x"
    name = "X"
    reach = "Broad tech and AI audience. Little reach for an account without followers."
    rules = (
        "280 characters; a link counts as 23.",
        "The API charges $0.015 a post and $0.20 a post with a link, so the person posts by hand for now.",
    )
    sources = ("https://ppc.land/a-link-on-x-now-costs-20-cents-if-software-posts-it/",)
    checked = "2026-12-29"

    def text(self, post):
        return post.body if not post.link or post.link in post.body else f"{post.body} {post.link}".strip()

    def problems(self, post, options):
        text = self.text(post)
        return too_long("text", len(re.sub(r"https?://\S+", "x" * 23, text)), 280) if text else ["has no text"]

    def open_url(self, post, options):
        return with_query("https://x.com/intent/post", text=self.text(post))


CHANNEL = X()
