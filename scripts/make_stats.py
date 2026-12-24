"""Writes stats.svg: GitHub statistics and top languages on one card. Standard library only."""
import json, os, sys, urllib.request
from html import escape

LOGIN = "Martymoose98"
TOP_LANGUAGES = 6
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
    rows = [("Stars earned", stars), ("Commits, past year", user["contributionsCollection"]["totalCommitContributions"]),
            ("Pull requests", user["pullRequests"]["totalCount"]), ("Issues", user["issues"]["totalCount"]),
            ("Public repos", repositories["totalCount"]), ("Followers", user["followers"]["totalCount"])]
    return rows, [(name, size, colours[name]) for name, size in sizes.items()]

def draw(rows, languages):
    languages = sorted(languages, key=lambda language: -language[1])[:TOP_LANGUAGES]
    total = sum(size for _, size, _ in languages) or 1
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="230" viewBox="0 0 760 230" role="img" aria-label="GitHub statistics and top languages">',
           "<style>text{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',sans-serif;font-size:14px;fill:#e6dccb}.title{font-size:18px;font-weight:600;fill:#ffc83d}.number{font-weight:600;fill:#3fd0c9}</style>",
           '<rect x="0.5" y="0.5" width="759" height="229" rx="8" fill="#15101b" stroke="#b8402f"/>',
           '<text class="title" x="28" y="40">GitHub statistics</text>', '<text class="title" x="404" y="40">Top languages</text>',
           '<line x1="376" y1="24" x2="376" y2="206" stroke="#b8402f"/>']
    for i, (label, number) in enumerate(rows):
        y = 72 + i * 26
        out.append(f'<text x="28" y="{y}">{escape(label)}</text><text class="number" x="348" y="{y}" text-anchor="end">{number:,}</text>')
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
