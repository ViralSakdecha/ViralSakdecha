"""Refresh the public contribution summary in the profile README."""

import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER = "ViralSakdecha"
START = "<!-- OSS:START -->"
END = "<!-- OSS:END -->"
README = Path(__file__).resolve().parents[1] / "README.md"


def search():
    token = os.environ["GITHUB_TOKEN"]
    items = {}
    for page in range(1, 11):
        params = urlencode({
            "q": f"author:{USER} is:public",
            "sort": "created",
            "order": "desc",
            "per_page": 100,
            "page": page,
        })
        request = Request(f"https://api.github.com/search/issues?{params}", headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result["incomplete_results"] or result["total_count"] > 1000:
            raise RuntimeError("GitHub returned an incomplete search")
        if page == 1:
            expected = result["total_count"]
        if result["total_count"] != expected:
            raise RuntimeError("Search results changed during pagination")
        for item in result["items"]:
            items[item["id"]] = item
        if len(items) == expected:
            return items.values()
    raise RuntimeError("Could not retrieve all contributions")


def summary(items):
    merged = opened = issues = 0
    repos = set()
    recent = []
    for item in sorted(items, key=lambda entry: entry["created_at"], reverse=True):
        owner, name = item["repository_url"].rsplit("/", 2)[-2:]
        if owner.casefold() == USER.casefold():
            continue
        repo = f"{owner}/{name}"
        if "pull_request" not in item:
            issues += 1
        else:
            if item["pull_request"]["merged_at"]:
                merged += 1
                status = "Merged"
            elif item["state"] == "open":
                opened += 1
                status = "Open"
            else:
                continue
            if len(recent) < 4:
                title = " ".join(item["title"].split())
                title = re.sub(r"([\\`*_[\]<>~&|])", r"\\\1", title)
                label = f"{name} #{item['number']}"
                badge = f'<img src="assets/pr-{status.lower()}.svg" alt="{status}" width="80">'
                recent.append(f"{badge} **[{label}]({item['html_url']})** · {title}")
        repos.add(repo.casefold())

    if not repos:
        return "My first public contributions will appear here."

    stats = [
        ("merged", "Merged PRs", merged),
        ("open", "Open PRs", opened),
        ("issues", "Issues opened", issues),
        ("repos", "Repos", len(repos)),
    ]
    cells = [
        f'<td align="center" valign="top" width="25%"><img src="assets/stat-{key}.svg" '
        f'alt="" width="172"><br><strong>{count}</strong><br>{label}</td>'
        for key, label, count in stats
    ]
    panel = "\n".join(["<table><tr>", *cells, "</tr></table>"])
    if not recent:
        return panel
    return "\n\n".join([panel, "![Recent pull requests](assets/recent.svg)", *recent])


def update(content, text):
    if content.count(START) != 1 or content.count(END) != 1:
        raise ValueError("Expected one pair of OSS markers")
    before, tail = content.split(START)
    _, after = tail.split(END)
    return f"{before}{START}\n{text}\n{END}{after}"


if __name__ == "__main__":
    original = README.read_bytes().decode("utf-8")
    updated = update(original, summary(search()))
    if original != updated:
        README.write_bytes(updated.encode("utf-8"))
