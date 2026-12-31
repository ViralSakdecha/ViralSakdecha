import json, os, textwrap, urllib.request
from html import escape
TOKEN = os.getenv("GITHUB_TOKEN")

def get(path):
    req = urllib.request.Request("https://api.github.com/repos/" + path,
                                 headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)

def text(x, y, s, size=15, fill="#c9d1d9", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{escape(s)}</text>'

def card(item):
    repo, stats, stars, level = item["repo"], "Size appears after the first Action run", "", 0
    if TOKEN:
        pr = get(f"{repo}/pulls/{item['pr']}")
        n = get(repo)["stargazers_count"]
        stars = f"★ {n/1000:.1f}k" if n >= 1000 else f"★ {n}"
        add, rem, files = pr["additions"], pr["deletions"], pr["changed_files"]
        stats = f"+{add}  −{rem}  in {files} file(s)"
        level = 1 + sum(add + rem > limit for limit in (10, 50, 200, 500))
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 170" width="800" font-family="Consolas,monospace">',
           '<style>.d{animation:p 1.6s steps(2) infinite}@keyframes p{50%{opacity:.3}}</style>',
           '<rect x="2" y="2" width="796" height="166" fill="#161b2e" stroke="#7c5cff" stroke-width="4"/>',
           '<rect class="d" x="24" y="24" width="12" height="12" fill="#a371f7"/>',
           text(48, 36, repo, 20, "#ffffff", 'font-weight="bold"'),
           text(680, 36, "MERGED", 16, "#a371f7", 'text-anchor="end"'),
           text(776, 36, stars, 16, "#f2cc60", 'text-anchor="end"'),
           text(24, 68, textwrap.shorten(item["title"], 85))]
    for i, line in enumerate(textwrap.wrap(item["impact"], 80)[:2]):
        out.append(text(24, 98 + i * 20, line, 16, "#56d4dd"))
    out.append(text(24, 148, stats, 14, "#8b949e"))
    if level:
        out.append(text(590, 148, ["XS", "S", "M", "L", "XL"][level-1], 14, "#8b949e"))
        out += [f'<rect x="{626+i*30}" y="136" width="24" height="14" fill="{"#3fb950" if i < level else "#30363d"}"/>' for i in range(5)]
    return "".join(out) + "</svg>"

items = json.load(open("oss-impact.json"))
cards = [card(i) for i in items]  # build all first, so an API error keeps old files
os.makedirs("assets/top", exist_ok=True)
for n, svg in enumerate(cards, 1):
    open(f"assets/top/{n}.svg", "w").write(svg)
