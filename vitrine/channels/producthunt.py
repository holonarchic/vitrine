from vitrine.channel import PersonChannel, missing, too_long


class ProductHunt(PersonChannel):
    id = "producthunt"
    name = "Product Hunt"
    reach = "Early adopters of finished products. Weak for libraries, research and unfinished tools."
    rules = (
        "Needs a usable product, images, and the maker there to answer all day.",
        "`title` is the name (40 characters) and `description` the tagline (60).",
    )

    def problems(self, post, options):
        return (
            missing(post, "title", "description", "link")
            + too_long("name", len(post.title), 40)
            + too_long("tagline", len(post.description), 60)
        )

    def render(self, post, options):
        return f"{super().render(post, options)}\n\nTagline: {post.description}"

    def open_url(self, post, options):
        return "https://www.producthunt.com/posts/new"


CHANNEL = ProductHunt()
