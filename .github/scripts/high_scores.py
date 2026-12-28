"""Draw the HIGH SCORES card for the profile README.

Usage: GITHUB_TOKEN=... python3 high_scores.py OUTPUT.svg LOGIN [LOGIN ...]

Totals are combined across every login given. Standard library only.
"""

import json
import os
import sys
import urllib.request
from collections import Counter
from html import escape

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes { primaryLanguage { name color } }
    }
  }
}
"""

SEGMENTS = 20
TOP_LANGUAGES = 5
MARKUP = {"HTML", "CSS"}


def fetch_user(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        raise RuntimeError(f"GitHub returned no data for {login}: {payload.get('errors')}")
    return payload["data"]["user"]


def summarize(users):
    contributions = pull_requests = repos = 0
    active_days = set()
    languages, colors = Counter(), {}
    for user in users:
        collection = user["contributionsCollection"]
        calendar = collection["contributionCalendar"]
        contributions += calendar["totalContributions"]
        pull_requests += collection["totalPullRequestContributions"]
        repos += user["repositories"]["totalCount"]
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                if day["contributionCount"]:
                    active_days.add(day["date"])
        for repo in user["repositories"]["nodes"]:
            language = repo["primaryLanguage"]
            if language and language["name"] not in MARKUP:
                languages[language["name"]] += 1
                colors[language["name"]] = language["color"] or "#8b949e"
    # Ties are broken by name so the card doesn't reshuffle between runs.
    ranked = sorted(languages.items(), key=lambda item: (-item[1], item[0]))
    return {
        "scores": [
            ("CONTRIBUTIONS", contributions),
            ("ACTIVE DAYS", len(active_days)),
            ("PULL REQUESTS", pull_requests),
            ("PUBLIC REPOS", repos),
        ],
        "languages": [(name, count, colors[name]) for name, count in ranked[:TOP_LANGUAGES]],
    }


def render(stats):
    width, bars_top, row = 720, 142, 24
    languages = stats["languages"]
    height = bars_top + row * len(languages) + 14
    score_colors = ["#39ff14", "#ffcc00", "#00ffff", "#ff6ac1"]
    label = "; ".join(
        [f"{name.lower()}: {value}" for name, value in stats["scores"]]
        + [f"{name}: {count} repos" for name, count, _ in languages]
    )
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{escape(label, quote=True)}">',
        "<style>"
        "text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace}"
        ".n{font-size:34px;font-weight:700}.l{font-size:11px;fill:#9da7b3;letter-spacing:1px}"
        ".b{font-size:13px;fill:#e6edf3}"
        ".s{animation:on .01s both}@keyframes on{from{opacity:.12}to{opacity:1}}"
        "@media(prefers-reduced-motion:reduce){.s{animation:none}}"
        "</style>",
        f'<rect width="{width}" height="{height}" rx="6" fill="#0d1117"/>',
    ]
    for index, ((name, value), color) in enumerate(zip(stats["scores"], score_colors)):
        x = 90 + index * 180
        out.append(f'<text class="n" x="{x}" y="54" text-anchor="middle" fill="{color}">{value:,}</text>')
        out.append(f'<text class="l" x="{x}" y="76" text-anchor="middle">{name}</text>')
    out.append(f'<path d="M20 98H{width - 20}" stroke="#30363d" stroke-dasharray="4 4"/>')
    out.append('<text class="l" x="20" y="122">MAIN PROGRAMMING LANGUAGE, BY REPO</text>')
    most = languages[0][1] if languages else 1
    for line, (name, count, color) in enumerate(languages):
        y = bars_top + line * row
        lit = max(1, round(SEGMENTS * count / most))
        out.append(f'<text class="b" x="20" y="{y + 12}">{escape(name)}</text>')
        for segment in range(SEGMENTS):
            box = f'x="{170 + segment * 24}" y="{y}" width="20" height="14"'
            if segment < lit:
                delay = 0.3 + line * 0.15 + segment * 0.05
                out.append(
                    f'<rect class="s" {box} fill="{escape(color, quote=True)}" '
                    f'style="animation-delay:{delay:.2f}s"/>'
                )
            else:
                out.append(f'<rect {box} fill="#161b22"/>')
        out.append(f'<text class="b" x="{width - 20}" y="{y + 12}" text-anchor="end">{count}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    output, *logins = sys.argv[1:]
    token = os.environ["GITHUB_TOKEN"]
    stats = summarize([fetch_user(login, token) for login in logins])
    print(json.dumps(stats))
    with open(output, "w", encoding="utf-8") as file:
        file.write(render(stats))


if __name__ == "__main__":
    main()
