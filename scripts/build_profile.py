#!/usr/bin/env python3
"""Gera os SVGs dinâmicos do perfil (estatísticas e gráfico 3D de contribuições).

Uso:
  GH_TOKEN=... python scripts/build_profile.py            # dados reais (GitHub GraphQL)
  GH_REPOS_TOKEN=...                                      # opcional: outro token só para repositórios
  python scripts/build_profile.py --sample                # dados de exemplo, para testar o visual

Só usa a biblioteca padrão do Python, então roda no GitHub Actions sem instalar nada.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "camileile")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

# Paleta do perfil (mesma do hero e dos cards de projeto)
BG = "#110b22"
GLOW = "#3b2470"
ACCENT = "#c0a1fd"
TEXT = "#f3edff"
MUTED = "#9a8cc4"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
LEVELS = ["#2a1f4a", "#5b3fa6", "#8565d6", "#b493fb", "#dccbff"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


# ---------------------------------------------------------------- dados

def query(token: str) -> dict:
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"Erro da API do GitHub: {data['errors']}")
    return data["data"]["user"]


def fetch(token: str, repos_token: str | None = None) -> dict:
    """Contribuições vêm de `token`; repositórios e linguagens de `repos_token`, se houver.

    Um token fine-grained enxerga os repositórios privados, mas esconde as contribuições
    feitas em organizações. Por isso o calendário usa o outro token.
    """
    cal_user = query(token)
    u = query(repos_token) if repos_token else cal_user
    cal = cal_user["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    langs: dict[str, list] = {}
    stars = 0
    for repo in u["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for e in repo["languages"]["edges"]:
            n = e["node"]
            langs.setdefault(n["name"], [0, n["color"] or ACCENT])[0] += e["size"]
    return {"days": days, "total": cal["totalContributions"], "repos": u["repositories"]["totalCount"],
            "stars": stars, "langs": langs}


def sample() -> dict:
    rnd = random.Random(7)
    end = dt.date.today()
    start = end - dt.timedelta(days=364 + (end.weekday() + 1) % 7)
    days = []
    d = start
    while d <= end:
        busy = 0.35 + 0.5 * (d - start).days / 365
        c = 0 if rnd.random() > busy else rnd.choice([1, 1, 2, 3, 4, 6, 9, 14])
        days.append((d.isoformat(), c))
        d += dt.timedelta(days=1)
    langs = {"TypeScript": [520_000, "#3178c6"], "Python": [180_000, "#3572A5"], "JavaScript": [90_000, "#f1e05a"],
             "Java": [60_000, "#b07219"], "CSS": [45_000, "#663399"], "HTML": [20_000, "#e34c26"]}
    return {"days": days, "total": sum(c for _, c in days), "repos": 8, "stars": 3, "langs": langs}


def streaks(days: list[tuple[str, int]]) -> tuple[int, int]:
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    seq = [c for _, c in days]
    if seq and seq[-1] == 0:  # hoje ainda pode não ter commit
        seq = seq[:-1]
    for c in reversed(seq):
        if not c:
            break
        current += 1
    return current, longest


# ---------------------------------------------------------------- peças comuns

def frame(w: int, h: int, label: str, inner: str, extra_style: str = "") -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>
<defs><clipPath id="c"><rect width="{w}" height="{h}" rx="28"/></clipPath>
<radialGradient id="g1" cx="0" cy="0" r=".75"><stop stop-color="{GLOW}"/><stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></radialGradient>
<radialGradient id="g2" cx="1" cy="1" r=".7"><stop stop-color="{GLOW}"/><stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></radialGradient></defs>
<style>text{{font-family:{FONT}}}.tw{{transform-box:fill-box;transform-origin:center;animation:tw 3.6s ease-in-out infinite}}@keyframes tw{{50%{{transform:scale(.45) rotate(36deg);opacity:.35}}}}
.in{{animation:in .8s cubic-bezier(.2,.8,.2,1) backwards}}@keyframes in{{from{{opacity:0;transform:translateY(14px)}}}}{extra_style}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{BG}"/><rect width="{w}" height="{h}" fill="url(#g1)"/><rect width="{w}" height="{h}" fill="url(#g2)"/>
{inner}</g></svg>
"""


def kicker(x: int, y: int, text: str) -> str:
    return (f'<circle class="tw" cx="{x}" cy="{y - 6}" r="6" fill="{ACCENT}"/>'
            f'<text x="{x + 20}" y="{y}" fill="{ACCENT}" font-size="17" font-weight="700" letter-spacing="3">{escape(text)}</text>')


def fmt(n: int) -> str:
    return f"{n:,}"


# ---------------------------------------------------------------- card de estatísticas

def stats_svg(d: dict, updated: str) -> str:
    cur, best = streaks(d["days"])
    tiles = [(fmt(d["total"]), "contributions in the last year"), (str(cur), "day streak right now"),
             (str(best), "longest streak (days)"), (str(d["repos"]), "repositories I own")]
    out = [kicker(60, 78, "MY GITHUB IN NUMBERS"),
           f'<text x="1220" y="78" text-anchor="end" fill="{MUTED}" font-size="15">updated {updated}</text>']
    tw, gap, x0, y0 = 272, 24, 60, 112
    for i, (num, lab) in enumerate(tiles):
        x = x0 + i * (tw + gap)
        out.append(f'<g class="in" style="animation-delay:{.1 + i * .12:.2f}s">'
                   f'<rect x="{x}" y="{y0}" width="{tw}" height="132" rx="20" fill="#1a1233" stroke="#2f2457"/>'
                   f'<text x="{x + 28}" y="{y0 + 72}" fill="{TEXT}" font-size="52" font-weight="700">{num}</text>'
                   f'<text x="{x + 28}" y="{y0 + 106}" fill="{MUTED}" font-size="17">{escape(lab)}</text></g>')
    # barra de linguagens
    langs = sorted(d["langs"].items(), key=lambda kv: -kv[1][0])
    total = sum(v[0] for _, v in langs) or 1
    top = langs[:6]
    rest = total - sum(v[0] for _, v in top)
    if rest / total > 0.01:
        top.append(("Other", [rest, "#4a3d73"]))
    y = 300
    out.append(f'<text x="60" y="{y}" fill="{TEXT}" font-size="20" font-weight="700">Languages I use the most</text>')
    bx, bw, by = 60, 1160, y + 22
    out.append(f'<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="18" rx="9"/></clipPath><g clip-path="url(#bar)" class="grow">')
    cx = bx
    for name, (size, color) in top:
        w = bw * size / total
        out.append(f'<rect x="{cx:.1f}" y="{by}" width="{w + .6:.1f}" height="18" fill="{color}"/>')
        cx += w
    out.append("</g>")
    lx, ly = 60, by + 56
    for i, (name, (size, color)) in enumerate(top):
        col, row = i % 4, i // 4
        x, yy = lx + col * 290, ly + row * 34
        out.append(f'<circle cx="{x + 7}" cy="{yy - 6}" r="7" fill="{color}"/>'
                   f'<text x="{x + 24}" y="{yy}" fill="{TEXT}" font-size="17">{escape(name)} '
                   f'<tspan fill="{MUTED}">{size / total * 100:.1f}%</tspan></text>')
    h = ly + (len(top) - 1) // 4 * 34 + 44
    style = ".grow{transform-box:fill-box;transform-origin:left;animation:gr 1.2s .5s cubic-bezier(.2,.8,.2,1) backwards}@keyframes gr{from{transform:scaleX(0)}}"
    return frame(1280, h, f"GitHub stats for {USER}", "\n".join(out), style)


# ---------------------------------------------------------------- gráfico 3D

def shade(hex_color: str, k: float) -> str:
    """Escurece misturando com um roxo bem escuro (não fica cinza nas cores claras)."""
    dark = (22, 12, 48)
    c = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(d + (x - d) * k) for x, d in zip(c, dark))


def contrib_svg(d: dict) -> str:
    days = d["days"]
    first = dt.date.fromisoformat(days[0][0])
    offset = (first.weekday() + 1) % 7  # coluna começa no domingo, como no GitHub
    counts = [c for _, c in days if c]
    qs = sorted(counts)
    cuts = [qs[int(len(qs) * p)] for p in (.25, .5, .75)] if qs else [1, 2, 3]
    peak = max(counts) if counts else 1

    def level(c: int) -> int:
        if c == 0:
            return 0
        return 1 + sum(c > q for q in cuts)

    ax, ay = 19.5, 2.2     # vetor "semana" na tela
    bx_, by_ = -9.0, 7.2   # vetor "dia" na tela
    ox, oy = 118, 262
    fill = .78
    bars = []
    for i, (date, c) in enumerate(days):
        idx = i + offset
        w, dd = divmod(idx, 7)
        h = 4 + (c / peak) ** .6 * 78 if c else 2.5
        bars.append((dd, w, c, h, date))
    bars.sort()
    out = []
    for dd, w, c, h, date in bars:
        x = ox + w * ax + dd * bx_
        y = oy + w * ay + dd * by_
        a = (ax * fill, ay * fill)
        b = (bx_ * fill, by_ * fill)
        top = [(x, y - h), (x + a[0], y - h + a[1]), (x + a[0] + b[0], y - h + a[1] + b[1]), (x + b[0], y - h + b[1])]
        col = LEVELS[level(c)]
        right = [top[1], top[2], (top[2][0], top[2][1] + h), (top[1][0], top[1][1] + h)]
        front = [top[3], top[2], (top[2][0], top[2][1] + h), (top[3][0], top[3][1] + h)]
        p = lambda pts: " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        delay = w * .018 + dd * .01
        out.append(f'<g class="b" style="animation-delay:{delay:.2f}s"><title>{date}: {c} contributions</title>'
                   f'<polygon points="{p(front)}" fill="{shade(col, .55)}"/>'
                   f'<polygon points="{p(right)}" fill="{shade(col, .75)}"/>'
                   f'<polygon points="{p(top)}" fill="{col}"/></g>')
    # rótulos dos meses, na borda de trás
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    labels, seen = [], None
    for i, (date, _) in enumerate(days):
        dte = dt.date.fromisoformat(date)
        w = (i + offset) // 7
        if dte.day <= 7 and dte.month != seen and w > 0:
            seen = dte.month
            lx, ly = ox + w * ax + 7 * bx_, oy + w * ay + 7 * by_ + 24
            labels.append(f'<text x="{lx:.0f}" y="{ly:.0f}" fill="{MUTED}" font-size="14" transform="rotate(6.4 {lx:.0f} {ly:.0f})">{months[dte.month - 1]}</text>')
    legend = [f'<text x="1004" y="{500 - 30}" fill="{MUTED}" font-size="14">less</text>']
    for i, col in enumerate(LEVELS):
        legend.append(f'<rect x="{1050 + i * 22}" y="{500 - 43}" width="16" height="16" rx="4" fill="{col}"/>')
    legend.append(f'<text x="{1050 + 5 * 22 + 6}" y="{500 - 30}" fill="{MUTED}" font-size="14">more</text>')
    head = [kicker(60, 78, "A YEAR OF BUILDING"),
            f'<text x="60" y="122" fill="{TEXT}" font-size="34" font-weight="700">{fmt(d["total"])} contributions</text>',
            f'<text x="60" y="152" fill="{MUTED}" font-size="17">every bar is one day of the last 12 months</text>']
    style = ".b{transform-box:fill-box;transform-origin:bottom;animation:up .7s cubic-bezier(.2,.8,.2,1) backwards}@keyframes up{from{transform:scaleY(0)}}"
    inner = "\n".join(head + out + labels + legend)
    return frame(1280, 500, f"3D chart of {USER}'s contributions in the last year", inner, style)


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true", help="usa dados de exemplo (sem token)")
    args = ap.parse_args()
    if args.sample:
        data = sample()
    else:
        token = os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("Defina GH_TOKEN ou use --sample")
        data = fetch(token, os.environ.get("GH_REPOS_TOKEN") or None)
    today = dt.date.today().strftime("%b %d, %Y")
    OUT.mkdir(exist_ok=True)
    (OUT / "stats.svg").write_text(stats_svg(data, today), encoding="utf-8")
    (OUT / "contributions-3d.svg").write_text(contrib_svg(data), encoding="utf-8")
    print("assets/stats.svg e assets/contributions-3d.svg gerados")


if __name__ == "__main__":
    main()
