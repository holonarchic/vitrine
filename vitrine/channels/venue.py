from vitrine.channel import PersonChannel


class Venue(PersonChannel):
    """Any place without its own file: a seminar, newsletter, mailing list, forum or directory."""

    id = "venue"
    name = "Other venue"
    reach = "Whatever the manifest says. Often the best channel for work that isn't software."
    rules = ("Say in `how` what the venue asks for and where that is written.",)
    options = {"name": "the venue", "url": "where to submit or join", "how": "what it asks for"}
    required = ("name", "url", "how")

    def problems(self, post, options):
        return [] if post.body else ["has no text"]

    def render(self, post, options):
        return f"{options.get('name')}: {options.get('how')}\n{super().render(post, options)}"

    def open_url(self, post, options):
        return options.get("url", "")


CHANNEL = Venue()
