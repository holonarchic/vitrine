from vitrine.channel import PersonChannel, missing, too_long, with_query


class HackerNews(PersonChannel):
    id = "hackernews"
    name = "Hacker News"
    reach = "Engineers and founders. Large but one-shot, and quick to spot marketing."
    rules = (
        "No generated text in posts or comments. The engine supplies a title and link only; the person writes any comment.",
        "Show HN is for something people can try now. No landing pages, sign-up pages, lists or blog posts.",
        "Plain factual title. Never ask anyone for upvotes or comments.",
        "Not a place used mainly for promotion.",
    )
    sources = ("https://news.ycombinator.com/newsguidelines.html", "https://news.ycombinator.com/showhn.html")
    checked = "2026-12-29"

    def problems(self, post, options):
        found = missing(post, "title", "link") + too_long("title", len(post.title), 80)
        if post.body:
            found.append("has body text; Hacker News forbids generated text, so leave it empty")
        return found

    def open_url(self, post, options):
        return with_query("https://news.ycombinator.com/submitlink", u=post.link, t=post.title)


CHANNEL = HackerNews()
