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


def banner(merged, opened, issues, repos):
    merged, opened = int(merged), int(opened)
    rows = [
        ("merged PRs", merged, "#3fb950"),
        ("open PRs", opened, "#2dd4bf"),
        ("issues opened", issues, "#e6edf3"),
        ("repos", repos, "#e6edf3"),
    ]
    cols = "".join(
        f'<g class="f" style="animation-delay:{i * 0.15}s"><rect x="{24 + i * 190}" y="84" width="182" height="68" rx="8" fill="#161b22" stroke="#30363d"/>'
        f'<text x="{40 + i * 190}" y="120" font-size="34" font-weight="bold" fill="{c}">{n}</text>'
        f'<text x="{40 + i * 190}" y="141" font-size="13" fill="#8b949e">{k}</text></g>'
        for i, (k, n, c) in enumerate(rows))
    done = round(752 * merged / max(merged + opened, 1))
    dots = "".join(f'<circle cx="{24 + i * 18}" cy="18" r="5" fill="{c}"/>' for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]))
    assets = README.parent / "assets"
    output = assets / f"oss-summary-{merged}-{opened}-{issues}-{repos}.svg"
    output.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 208" font-family="Consolas,Menlo,monospace">'
        '<style>.c{animation:b 1.2s steps(2) infinite}@keyframes b{50%{opacity:0}}.f{animation:f .6s ease-out both}@keyframes f{from{opacity:0;transform:translateY(8px)}}.g{animation:g 1.4s ease-out both;transform-origin:24px 0}@keyframes g{from{transform:scaleX(0)}}@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>'
        '<rect x="1" y="1" width="798" height="206" rx="10" fill="#0d1117" stroke="#30363d"/>'
        f'<path d="M1 36H799" stroke="#30363d"/>{dots}'
        '<text x="776" y="23" font-size="12" text-anchor="end" fill="#8b949e">open-source.log</text>'
        f'<text x="24" y="70" font-size="15" fill="#e6edf3"><tspan fill="#3fb950">$</tspan> git log --author={USER}<tspan class="c" fill="#3fb950"> _</tspan></text>'
        f'{cols}<rect x="24" y="184" width="752" height="6" rx="3" fill="#21262d"/>'
        f'<text x="24" y="174" font-size="12" fill="#8b949e">{merged} of {merged + opened} merged or open PRs have landed</text>'
        f'<rect class="g" x="24" y="184" width="{done}" height="6" rx="3" fill="#3fb950"/></svg>', encoding="utf-8")


    for previous in assets.glob("oss-summary-*.svg"):
        if previous != output and re.fullmatch(r"oss-summary-\d+-\d+-\d+-\d+\.svg", previous.name):
            previous.unlink()
    return output.name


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

    filename = banner(merged, opened, issues, len(repos))
    panel = f'<img src="assets/{filename}" alt="{merged} merged PRs, {opened} open PRs, issues opened: {issues}, repos: {len(repos)}" width="100%">'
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
