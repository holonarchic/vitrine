import re

from vitrine.channel import POSTED, Channel, Delivery, missing, too_long


class GitHubProfile(Channel):
    id = "github-profile"
    name = "GitHub repository profile"
    outcome = POSTED
    reach = "People who find the repo through GitHub search, topic pages or a shared link."
    rules = (
        "Sets the repo's description, website (`link`) and topics (`tags`). It replaces what is there.",
        "Up to 20 topics: lowercase letters, digits and hyphens, 50 characters each.",
    )
    sources = ("https://docs.github.com/en/rest/repos/repos",)
    options = {"repo": "owner/name"}
    required = ("repo",)
    secrets = ("VITRINE_GITHUB_TOKEN",)

    def problems(self, post, options):
        found = missing(post, "description", "tags") + too_long("description", len(post.description), 350)
        if len(post.tags) > 20:
            found.append(f"has {len(post.tags)} topics; the limit is 20")
        found += [f"topic `{t}` isn't valid" for t in post.tags if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,49}", t)]
        if post.body:
            found.append("has body text, which this channel can't show")
        return found

    def render(self, post, options):
        return (
            f"On github.com/{options.get('repo')}, replacing what is there:\n\nDescription: {post.description}\n"
            f"Website: {post.link or '(unchanged)'}\nTopics: {', '.join(post.tags)}"
        )

    def deliver(self, post, options, secrets, key, request):
        api = f"https://api.github.com/repos/{options['repo']}"
        headers = {"Authorization": f"Bearer {secrets['VITRINE_GITHUB_TOKEN']}"}
        old = request("GET", api, headers=headers)
        changes = {"description": post.description, **({"homepage": post.link} if post.link else {})}
        request("PATCH", api, headers=headers, data=changes, publishes=True)
        request("PUT", f"{api}/topics", headers=headers, data={"names": list(post.tags)}, publishes=True)
        before = {k: old.get(k) for k in ("description", "homepage", "topics")}
        return Delivery(url=f"https://github.com/{options['repo']}", note=f"Before: {before}")


CHANNEL = GitHubProfile()
