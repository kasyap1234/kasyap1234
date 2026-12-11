"""Build the generated parts of the profile README.

Writes, under assets/:
  header-light.svg, header-dark.svg   terminal header that types itself out
  cards/<repo>-light.svg, -dark.svg   one card per project in PROJECTS
and rewrites the recent pull requests table in README.md between the
recent_prs markers, with the date it last ran. The date changes once a day,
so the repository gets a commit at least daily and GitHub keeps the schedule
enabled.

Needs the gh CLI with a token that can read public repositories.
"""

import datetime
import json
import os
import pathlib
import re
import subprocess
from xml.sax.saxutils import escape

OWNER = os.environ.get("PROFILE_OWNER", "kasyap1234")
SKIP_OWNERS = {o.strip().lower() for o in os.environ.get("SKIP_OWNERS", "").split(",") if o.strip()} | {OWNER.lower()}
PR_LIMIT = int(os.environ.get("LIMIT", "8"))

# (repository, description shown on the card)
PROJECTS = [
    ("kasyap1234/webx", "Web search, scraping, crawling and a local search index for AI coding agents, in one Go binary."),
    ("kasyap1234/job-radar", "Finds company job boards and tracks postings as they open, change and close."),
    ("edduhub/edduhub", "Multi-tenant college management platform with Ory Kratos and Keto for auth."),
    ("kasyap1234/fastbrew", "A faster Homebrew frontend: fuzzy search, parallel downloads and a terminal UI."),
]

# (command, output) pairs the header types out, in order.
HEADER_LINES = [
    ("whoami", "kasyap dharanikota, backend engineer (go, python)"),
    ("cat now.txt", "building webx, sending fixes upstream, hyderabad"),
]

THEMES = {
    "light": dict(bg="#ffffff", border="#d0d7de", fg="#1f2328", muted="#59636e", accent="#0969da",
                  prompt="#1a7f37", chip_bg="#ddf4ff", chip_fg="#0969da", bar="#f6f8fa"),
    "dark": dict(bg="#0d1117", border="#30363d", fg="#e6edf3", muted="#9198a1", accent="#4493f8",
                 prompt="#3fb950", chip_bg="#121d2f", chip_fg="#4493f8", bar="#161b22"),
}

LANG_COLORS = {"Go": "#00ADD8", "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a",
               "Rust": "#dea584", "Svelte": "#ff3e00", "Ruby": "#701516", "Shell": "#89e051"}

MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
CHAR_W = 8.6  # advance of one 14px monospace character


def gh_json(*args):
    out = subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def header_svg(t):
    width, line_h, top = 840, 26, 58
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{top + line_h * (2 * len(HEADER_LINES) + 1)}" '
        f'viewBox="0 0 {width} {top + line_h * (2 * len(HEADER_LINES) + 1)}" role="img" '
        f'aria-label="{escape(" / ".join(o for _, o in HEADER_LINES))}">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{top + line_h * (2 * len(HEADER_LINES) + 1) - 1}" rx="10" '
        f'fill="{t["bg"]}" stroke="{t["border"]}"/>',
        f'<path d="M0.5 30 V10.5 a10 10 0 0 1 10 -10 H{width - 10.5} a10 10 0 0 1 10 10 V30 Z" fill="{t["bar"]}" stroke="{t["border"]}"/>',
        '<circle cx="22" cy="15.5" r="5.5" fill="#ff5f57"/><circle cx="40" cy="15.5" r="5.5" fill="#febc2e"/>'
        '<circle cx="58" cy="15.5" r="5.5" fill="#28c840"/>',
        f'<text x="{width / 2}" y="20" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{t["muted"]}">~/kasyap1234</text>',
    ]
    begin, y = 0.4, top
    for i, (cmd, out) in enumerate(HEADER_LINES):
        typed = len(cmd) * 0.07
        cmd_x = 24 + 2 * CHAR_W
        parts += [
            f'<clipPath id="c{i}"><rect x="{cmd_x}" y="{y - 16}" width="0" height="22">'
            f'<animate attributeName="width" from="0" to="{len(cmd) * CHAR_W + 2}" begin="{begin:.2f}s" dur="{typed:.2f}s" fill="freeze"/>'
            f'</rect></clipPath>',
            f'<text x="24" y="{y}" font-family="{MONO}" font-size="14" fill="{t["prompt"]}">$</text>',
            f'<text x="{cmd_x}" y="{y}" font-family="{MONO}" font-size="14" fill="{t["fg"]}" clip-path="url(#c{i})">{escape(cmd)}</text>',
            f'<text x="24" y="{y + line_h}" font-family="{MONO}" font-size="14" fill="{t["muted"]}" opacity="0">{escape(out)}'
            f'<animate attributeName="opacity" from="0" to="1" begin="{begin + typed + 0.25:.2f}s" dur="0.2s" fill="freeze"/></text>',
        ]
        begin += typed + 0.8
        y += 2 * line_h
    parts += [
        f'<text x="24" y="{y}" font-family="{MONO}" font-size="14" fill="{t["prompt"]}" opacity="0">$'
        f'<animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur="0.01s" fill="freeze"/></text>',
        f'<rect x="{24 + 2 * CHAR_W}" y="{y - 13}" width="8" height="16" fill="{t["accent"]}" opacity="0">'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1.1s" begin="{begin:.2f}s" repeatCount="indefinite"/></rect>',
        "</svg>",
    ]
    return "\n".join(parts)


def wrap(text, width):
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = [lines[0], lines[1].rstrip(".,") + "…"]
    return lines


def card_svg(repo, desc, t):
    w, h = 410, 126
    name = repo.split("/")[1] if repo.startswith(OWNER + "/") else repo
    lang = repo_meta[repo]["language"]
    stars = repo_meta[repo]["stars"]
    updated = datetime.date.fromisoformat(repo_meta[repo]["pushed"]).strftime("%b %Y")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(name)}: {escape(desc)}">',
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="8" fill="{t["bg"]}" stroke="{t["border"]}"/>',
        f'<g transform="translate(20 22)" fill="{t["muted"]}"><path d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"/></g>',
        f'<text x="44" y="35" font-family="{SANS}" font-size="15" font-weight="600" fill="{t["accent"]}">{escape(name)}</text>',
    ]
    for i, line in enumerate(wrap(desc, 52)):
        parts.append(f'<text x="20" y="{62 + i * 19}" font-family="{SANS}" font-size="13" fill="{t["muted"]}">{escape(line)}</text>')
    x = 20
    if lang:
        parts.append(f'<circle cx="{x + 6}" cy="{h - 22}" r="6" fill="{LANG_COLORS.get(lang, t["muted"])}"/>')
        parts.append(f'<text x="{x + 17}" y="{h - 18}" font-family="{SANS}" font-size="12" fill="{t["muted"]}">{escape(lang)}</text>')
        x += 30 + len(lang) * 7
    if stars:
        parts.append(f'<text x="{x}" y="{h - 18}" font-family="{SANS}" font-size="12" fill="{t["muted"]}">★ {stars}</text>')
        x += 40
    parts.append(f'<text x="{x}" y="{h - 18}" font-family="{SANS}" font-size="12" fill="{t["muted"]}">Updated {updated}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def pr_table():
    prs = gh_json("search", "prs", "--author", OWNER, "--merged", "--limit", "100",
                  "--json", "repository,title,url,closedAt")
    prs = [p for p in prs if p["repository"]["nameWithOwner"].split("/")[0].lower() not in SKIP_OWNERS]
    prs.sort(key=lambda p: p["closedAt"], reverse=True)
    rows = ["| Project | Pull request | Merged |", "|:--|:--|:--|"]
    for p in prs[:PR_LIMIT]:
        repo = p["repository"]["nameWithOwner"]
        org = repo.split("/")[0]
        title = " ".join(p["title"].split()).replace("|", "\\|")
        merged = datetime.date.fromisoformat(p["closedAt"][:10]).strftime("%b&nbsp;%Y")
        rows.append(
            f'| <img src="https://github.com/{org}.png?size=40" width="20" height="20" align="center" alt="" /> '
            f'[{repo.split("/")[1]}](https://github.com/{repo}) | [{title}]({p["url"]}) | {merged} |'
        )
    return "\n".join(rows)


repo_meta = {}
for repo, _ in PROJECTS:
    r = gh_json("api", f"repos/{repo}")
    repo_meta[repo] = {"language": r.get("language"), "stars": r.get("stargazers_count", 0), "pushed": r["pushed_at"][:10]}

assets = pathlib.Path("assets")
(assets / "cards").mkdir(parents=True, exist_ok=True)
for theme, colors in THEMES.items():
    (assets / f"header-{theme}.svg").write_text(header_svg(colors))
    for repo, desc in PROJECTS:
        (assets / "cards" / f"{repo.split('/')[1]}-{theme}.svg").write_text(card_svg(repo, desc, colors))

readme = pathlib.Path("README.md")
text = readme.read_text()
search = f"https://github.com/search?q=is%3Apr+is%3Amerged+author%3A{OWNER}+-user%3A{OWNER}&type=pullrequests"
today = datetime.datetime.now(datetime.timezone.utc).strftime("%-d %b %Y")
block = (
    "<!-- recent_prs starts -->\n" + pr_table() + "\n\n"
    + f'<sub>Checked {today} against my <a href="{search}">merged pull requests</a>.</sub>\n'
    + "<!-- recent_prs ends -->"
)
readme.write_text(re.sub(r"<!-- recent_prs starts -->.*?<!-- recent_prs ends -->", lambda _: block, text, flags=re.S))
