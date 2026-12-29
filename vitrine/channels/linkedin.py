from vitrine.channel import PersonChannel, missing, too_long, with_query


class LinkedIn(PersonChannel):
    id = "linkedin"
    name = "LinkedIn"
    reach = "Employers, colleagues and industry contacts of the person posting."
    rules = (
        "3,000 characters. The share link carries only the URL, so paste the text in.",
        "Posting to your own profile by API is open to all developers, so this can become automatic later.",
    )
    sources = ("https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access",)
    checked = "2026-12-29"

    def problems(self, post, options):
        return missing(post, "body", "link") + too_long("text", len(post.body), 3000)

    def open_url(self, post, options):
        return with_query("https://www.linkedin.com/sharing/share-offsite/", url=post.link)


CHANNEL = LinkedIn()
