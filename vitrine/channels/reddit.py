from vitrine.channel import PersonChannel, missing, too_long, with_query


class Reddit(PersonChannel):
    id = "reddit"
    name = "Reddit"
    reach = "Topic communities of every size. The subreddit matters far more than Reddit does."
    rules = (
        "Every subreddit has its own rules on self-promotion. Read them and name them in the manifest's `why`.",
        "Reddit takes no new API requests and closes public API access in March 2027, so the person submits.",
    )
    sources = ("https://ppc.land/reddit-to-halt-public-data-api-access-in-march-2027-as-14-000-apps-register/",)
    checked = "2026-12-29"
    options = {"subreddit": "name without r/"}
    required = ("subreddit",)

    def problems(self, post, options):
        return missing(post, "title") + too_long("title", len(post.title), 300)

    def open_url(self, post, options):
        return with_query(
            f"https://www.reddit.com/r/{options.get('subreddit')}/submit",
            title=post.title, url="" if post.body else post.link, text=post.body,
        )


CHANNEL = Reddit()
