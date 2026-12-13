"""Rewrite the auto-generated open-source section of README.md.

Lists pull requests opened by the profile owner in repositories they don't
own, newest first, with a merged/open count per organisation. Runs daily from
.github/workflows/readme.yml; can also be run locally with GITHUB_TOKEN set.
"""
import json
import os
import re
import urllib.parse
import urllib.request
from collections import Counter

USER = os.environ.get("GH_USER", "mani6409")
README = os.path.join(os.path.dirname(__file__), "..", "README.md")
START, END = "<!-- OSS:START -->", "<!-- OSS:END -->"
MAX_ROWS = 10
# Course and coursework orgs: class assignments, not open-source contributions.
EXCLUDE_ORGS = {"cps2026-sem5"}


def search_prs():
    query = f"author:{USER} type:pr -user:{USER} -is:draft"
    items, page = [], 1
    while page <= 3:
        url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
            {"q": query, "sort": "created", "order": "desc", "per_page": 100, "page": page})
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(req, timeout=30) as resp:
            batch = json.load(resp)["items"]
        items += batch
        if len(batch) < 100:
            break
        page += 1
    return items


def status(item):
    if item["pull_request"].get("merged_at"):
        return "merged"
    return "open" if item["state"] == "open" else "closed"


def render(items):
    prs = [(i["repository_url"].split("/repos/")[1], i, status(i)) for i in items]
    prs = [p for p in prs if p[2] != "closed"  # closed without merging: leave out
           and p[0].split("/")[0] not in EXCLUDE_ORGS]
    merged = Counter(repo.split("/")[0] for repo, _, s in prs if s == "merged")
    total_merged = sum(merged.values())
    total_open = sum(1 for p in prs if p[2] == "open")
    orgs = Counter(repo.split("/")[0] for repo, _, _ in prs)

    badge = {"merged": "🟣 merged", "open": "🟢 open"}
    lines = [
        f"**{total_merged} merged** and **{total_open} open** pull requests across "
        f"**{len(orgs)} organisations**.",
        "",
        "<p>",
    ]
    open_count = Counter(repo.split("/")[0] for repo, _, s in prs if s == "open")
    for org in sorted(orgs, key=lambda o: (-merged.get(o, 0), -orgs[o])):
        parts = []
        if merged.get(org):
            parts.append(f"{merged[org]} merged")
        if open_count.get(org):
            parts.append(f"{open_count[org]} open")
        label = urllib.parse.quote(" · ".join(parts))
        color = "8957e5" if merged.get(org) else "2da44e"
        lines.append(
            f'  <a href="https://github.com/{org}"><img src="https://img.shields.io/badge/'
            f'{urllib.parse.quote(org.replace("-", "--"))}-{label}'
            f'-{color}?style=flat-square&logo=github" alt="{org}: {" · ".join(parts)}" /></a>')
    lines += ["</p>", "", "| | Pull request | Repository | Date |", "|:-:|---|---|---|"]
    for repo, item, s in prs[:MAX_ROWS]:
        title = item["title"].replace("|", "\\|")
        date = (item["pull_request"].get("merged_at") or item["created_at"])[:10]
        lines.append(f"| {badge[s]} | [{title}]({item['html_url']}) | "
                     f"[{repo}](https://github.com/{repo}) | {date} |")
    lines += ["", f"<sub>Updated automatically every day. "
              f"[All my pull requests →](https://github.com/pulls?q=is%3Apr+author%3A{USER}+-user%3A{USER})</sub>"]
    return "\n".join(lines)


def main():
    with open(README, encoding="utf-8") as f:
        text = f.read()
    section = f"{START}\n{render(search_prs())}\n{END}"
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: section, text, flags=re.S)
    if new != text:
        with open(README, "w", encoding="utf-8") as f:
            f.write(new)
        print("README updated")
    else:
        print("README unchanged")


if __name__ == "__main__":
    main()
