"""Writes stats.svg: GitHub statistics and top languages on one card. Standard library only."""
import json, math, os, re, sys, time, urllib.request
from html import escape

LOGIN = "Martymoose98"
TOP_LANGUAGES = 6

# The workflow's token only sees public work. This card runs on a token that sees the private
# repositories too, so the commits and pull requests come from it.
PRIVATE_CARD = f"https://github-readme-stats-pagefault.vercel.app/api?username={LOGIN}"
CARD_TRIES = 3
CARD_RETRY_SECONDS = 10

# The grade, from calculateRank.js in github-readme-stats as that card runs it (MIT License,
# Copyright (c) 2020 Anurag Hazra, https://github.com/anuraghazra/github-readme-stats).
# Each entry is the median and the weight.
COMMITS_RANK = (250, 2)
PULL_REQUESTS_RANK = (50, 3)
ISSUES_RANK = (25, 1)
STARS_RANK = (50, 4)
FOLLOWERS_RANK = (10, 1)
GRADES = [(1, "S"), (12.5, "A+"), (25, "A"), (37.5, "A-"), (50, "B+"), (62.5, "B"), (75, "B-"), (87.5, "C+"), (100, "C")]

# Where the grade's ring goes on the card, in pixels
NUMBERS_RIGHT = 232
RING_X, RING_Y, RING_RADIUS, RING_WIDTH = 304, 127, 38, 6
QUERY = """query($login: String!, $after: String) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection { totalCommitContributions }
    repositories(first: 100, after: $after, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { stargazerCount languages(first: 20, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
  }
}"""

def ask(after):
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN, "after": after}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        answer = json.load(reply)
    if answer.get("errors"):
        sys.exit(f"GitHub answered with errors: {answer['errors']}")
    return answer["data"]["user"]

def number(text):
    """The card shortens thousands: "9.5k" is 9500."""
    return round(float(text[:-1]) * 1000) if text.endswith("k") else int(text)

def private_counts():
    """Commits and pull requests with the private ones, as the card writes them."""
    problem = None

    for attempt in range(CARD_TRIES):
        if attempt:
            time.sleep(CARD_RETRY_SECONDS)

        try:
            request = urllib.request.Request(PRIVATE_CARD, headers={"User-Agent": "profile-stats"})
            with urllib.request.urlopen(request, timeout=30) as reply:
                card = reply.read().decode("utf-8")
        except OSError as error:
            problem = error
            continue

        found = [re.search(rf'data-testid="{field}"[^>]*>\s*([\d.]+k?)\s*<', card) for field in ("commits", "prs")]

        if all(found):
            return [match.group(1) for match in found]

        problem = "no numbers on it"

    # Stop here and keep the last stats.svg: public numbers alone would give another grade
    sys.exit(f"Could not read {PRIVATE_CARD}: {problem}")

def grade(commits, pull_requests, issues, stars, followers):
    """The grade and its percentile, where 0 is the best."""
    exponential = lambda value: 1 - 2 ** -value
    log_normal = lambda value: value / (1 + value)

    parts = [(exponential, commits, COMMITS_RANK), (exponential, pull_requests, PULL_REQUESTS_RANK),
             (exponential, issues, ISSUES_RANK), (log_normal, stars, STARS_RANK), (log_normal, followers, FOLLOWERS_RANK)]
    score = sum(weight * curve(value / median) for curve, value, (median, weight) in parts)
    percentile = 100 * (1 - score / sum(weight for _, _, (_, weight) in parts))

    return next(level for limit, level in GRADES if percentile <= limit), percentile

def fetch():
    stars, sizes, colours, after = 0, {}, {}, None
    while True:
        user = ask(after)
        repositories = user["repositories"]
        for repository in repositories["nodes"]:
            stars += repository["stargazerCount"]
            for edge in repository["languages"]["edges"]:
                name = edge["node"]["name"]
                sizes[name] = sizes.get(name, 0) + edge["size"]
                colours[name] = edge["node"]["color"] or "#8b949e"
        if not repositories["pageInfo"]["hasNextPage"]:
            break
        after = repositories["pageInfo"]["endCursor"]

    commits, pull_requests = private_counts()
    issues, followers = user["issues"]["totalCount"], user["followers"]["totalCount"]
    rows = [("Stars earned", f"{stars:,}"), ("Commits, past year", commits), ("Pull requests", pull_requests),
            ("Issues", f"{issues:,}"), ("Public repos", f"{repositories['totalCount']:,}"), ("Followers", f"{followers:,}")]
    rating = grade(number(commits), number(pull_requests), issues, stars, followers)

    return rows, rating, [(name, size, colours[name]) for name, size in sizes.items()]

def draw_ring(level, percentile):
    length = 2 * math.pi * RING_RADIUS
    filled = length * (1 - percentile / 100)
    ring = f'cx="{RING_X}" cy="{RING_Y}" r="{RING_RADIUS}" fill="none" stroke-width="{RING_WIDTH}"'

    return (f'<circle {ring} stroke="#b8402f" stroke-opacity="0.3"/>'
            f'<circle {ring} stroke="#ffc83d" stroke-linecap="round" stroke-dasharray="{filled:.1f} {length:.1f}" '
            f'transform="rotate(-90 {RING_X} {RING_Y})"/>'
            f'<text class="grade" x="{RING_X}" y="{RING_Y}" dy="0.35em" text-anchor="middle">{level}</text>')

def draw(rows, rating, languages):
    languages = sorted(languages, key=lambda language: -language[1])[:TOP_LANGUAGES]
    total = sum(size for _, size, _ in languages) or 1
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="230" viewBox="0 0 760 230" role="img" aria-label="GitHub statistics, grade ' + rating[0] + ', and top languages">',
           "<style>text{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',sans-serif;font-size:14px;fill:#e6dccb}.title{font-size:18px;font-weight:600;fill:#ffc83d}.number{font-weight:600;fill:#3fd0c9}.grade{font-size:26px;font-weight:700;fill:#ffc83d}</style>",
           '<rect x="0.5" y="0.5" width="759" height="229" rx="8" fill="#15101b" stroke="#b8402f"/>',
           '<text class="title" x="28" y="40">GitHub statistics</text>', '<text class="title" x="404" y="40">Top languages</text>',
           '<line x1="376" y1="24" x2="376" y2="206" stroke="#b8402f"/>']
    for i, (label, count) in enumerate(rows):
        y = 72 + i * 26
        out.append(f'<text x="28" y="{y}">{escape(label)}</text><text class="number" x="{NUMBERS_RIGHT}" y="{y}" text-anchor="end">{escape(count)}</text>')
    out.append(draw_ring(*rating))
    out.append('<clipPath id="bar"><rect x="404" y="58" width="328" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">')
    x = 404.0
    for _, size, colour in languages:
        width = 328 * size / total
        out.append(f'<rect x="{x:.2f}" y="58" width="{width + 0.5:.2f}" height="10" fill="{escape(colour)}"/>')
        x += width
    out.append("</g>")
    for i, (name, size, colour) in enumerate(languages):
        cx, y = 410 + (i % 2) * 168, 102 + (i // 2) * 34
        out.append(f'<circle cx="{cx}" cy="{y - 5}" r="5" fill="{escape(colour)}"/><text x="{cx + 14}" y="{y}">{escape(name)} {100 * size / total:.1f}%</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    with open("stats.svg", "w", encoding="utf-8", newline="\n") as file:
        file.write(draw(*fetch()))
