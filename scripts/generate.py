#!/usr/bin/env python3
"""Generates the README SVGs (invoice + server rack) and README.md.

No dependencies: Python 3.9+ only.
Usage: python scripts/generate.py   (GITHUB_TOKEN optional, recommended in CI)
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
W = 840
FONT = "ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,'Liberation Mono',monospace"

THEMES = {
    "dark": {
        "paper": "#161b22", "panel": "#1c2128", "line": "#30363d", "text": "#e6edf3",
        "muted": "#8b949e", "accent": "#2bbcd4", "accent_soft": "#12323a", "on_accent": "#0d1117",
        "rail": "#21262d", "hole": "#0d1117", "screw": "#484f58",
        "led_on": "#3fb950", "led_warn": "#d29922", "led_off": "#30363d",
    },
    "light": {
        "paper": "#ffffff", "panel": "#f6f8fa", "line": "#d0d7de", "text": "#1f2328",
        "muted": "#59636e", "accent": "#0b7a91", "accent_soft": "#e0f3f6", "on_accent": "#ffffff",
        "rail": "#d8dee4", "hole": "#ffffff", "screw": "#8c959f",
        "led_on": "#1a7f37", "led_warn": "#9a6700", "led_off": "#d0d7de",
    },
}


def e(s) -> str:
    return escape(str(s))


def svg(h: int, body: str, title: str, css: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
        f'role="img" aria-label="{e(title)}"><title>{e(title)}</title>'
        f"<style>text{{font-family:{FONT}}}{css}</style>{body}</svg>\n"
    )


def t(x, y, s, size=14, fill="#000", weight=400, anchor="start", extra="") -> str:
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="{anchor}" {extra}>{e(s)}</text>'
    )


# ---------------------------------------------------------------- invoice
def invoice(cfg: dict, th: dict, now: datetime) -> str:
    c = th
    x0, x1 = 20, W - 20
    number = f"No. {cfg['prefix']}-{now:%Y}-{now.timetuple().tm_yday:03d}"
    b = []

    rows_y = 300
    row_h = 32
    n = len(cfg["lines"])
    total_y = rows_y + n * row_h + 22
    notes_y = total_y + 84
    paper_bottom = notes_y + len(cfg["notes"]) * 20 + 18
    h = paper_bottom + 16

    # paper with a torn receipt edge
    zig, step = [], 16
    xs = list(range(x1, x0 - 1, -step))
    for i, x in enumerate(xs):
        zig.append(f"L{x},{paper_bottom + (8 if i % 2 else 0)}")
    b.append(
        f'<path d="M{x0},20 L{x1},20 L{x1},{paper_bottom} {" ".join(zig)} L{x0},{paper_bottom} Z" '
        f'fill="{c["paper"]}" stroke="{c["line"]}" stroke-width="1"/>'
    )
    b.append(f'<rect x="{x0}" y="20" width="{x1 - x0}" height="6" fill="{c["accent"]}"/>')

    # header
    b.append(t(48, 82, cfg["title"], 34, c["text"], 700, extra='letter-spacing="6"'))
    b.append(t(W - 48, 62, number, 15, c["accent"], 700, "end"))
    b.append(t(W - 48, 84, f"Date: {now:%Y-%m-%d}", 13, c["muted"], 400, "end"))
    b.append(t(W - 48, 104, f"Due: {cfg['due']}", 13, c["muted"], 400, "end"))
    b.append(f'<line x1="48" y1="122" x2="{W - 48}" y2="122" stroke="{c["line"]}"/>')

    # parties
    for x, label, lines in ((48, "FROM", cfg["issuer"]), (440, "BILL TO", cfg["client"])):
        b.append(t(x, 152, label, 11, c["muted"], 700, extra='letter-spacing="2"'))
        for i, line in enumerate(lines):
            b.append(t(x, 176 + i * 20, line, 14, c["text"], 700 if i == 0 else 400))

    # table
    cols = [(64, "start"), (600, "middle"), (680, "middle"), (W - 64, "end")]
    hy = rows_y - 34
    b.append(f'<rect x="48" y="{hy}" width="{W - 96}" height="30" rx="3" fill="{c["accent_soft"]}"/>')
    for (x, a), label in zip(cols, cfg["columns"]):
        b.append(t(x, hy + 20, label.upper(), 11, c["accent"], 700, a, 'letter-spacing="1.5"'))
    for i, row in enumerate(cfg["lines"]):
        y = rows_y + i * row_h
        for j, ((x, a), val) in enumerate(zip(cols, row)):
            b.append(t(x, y + 20, val, 13.5, c["text"] if j in (0, 3) else c["muted"], 400, a))
        b.append(
            f'<line x1="48" y1="{y + row_h}" x2="{W - 48}" y2="{y + row_h}" '
            f'stroke="{c["line"]}" stroke-dasharray="3 4"/>'
        )

    # total
    b.append(f'<rect x="452" y="{total_y}" width="{W - 500}" height="46" rx="4" fill="{c["accent"]}"/>')
    b.append(t(472, total_y + 29, cfg["total_label"], 13, c["on_accent"], 700, extra='letter-spacing="2"'))
    b.append(t(W - 66, total_y + 30, cfg["total"], 17, c["on_accent"], 700, "end"))

    # stamp
    sw = len(cfg["stamp"]) * 13.2 + 36
    b.append(
        f'<g class="stamp" transform="rotate(-9 {64 + sw / 2} {total_y + 22})">'
        f'<rect x="64" y="{total_y - 2}" width="{sw}" height="48" rx="6" fill="none" '
        f'stroke="{c["accent"]}" stroke-width="3"/>'
        f'<rect x="70" y="{total_y + 4}" width="{sw - 12}" height="36" rx="3" fill="none" '
        f'stroke="{c["accent"]}" stroke-width="1"/>'
        + t(64 + sw / 2, total_y + 29, cfg["stamp"], 20, c["accent"], 800, "middle", 'letter-spacing="2"')
        + "</g>"
    )

    for i, note in enumerate(cfg["notes"]):
        b.append(t(48, notes_y + i * 20, note, 12, c["muted"]))

    css = (
        ".stamp{transform-box:fill-box;transform-origin:center;"
        "animation:pan .55s cubic-bezier(.2,1.6,.4,1) .4s both}"
        "@keyframes pan{from{opacity:0;transform:scale(1.8) rotate(-9deg)}to{opacity:.9;transform:scale(1) rotate(-9deg)}}"
        ".stamp{opacity:.9}"
    )
    return svg(h, "".join(b), f"Invoice {number}: Roméo Chevrier, fullstack and DevOps developer", css)


# ---------------------------------------------------------------- rack
RAIL_L, RAIL_R = 20, W - 20
EAR = 36


def rails(th: dict, h: int) -> str:
    out = []
    for x in (RAIL_L, RAIL_R - EAR):
        out.append(f'<rect x="{x}" y="0" width="{EAR}" height="{h}" rx="3" fill="{th["rail"]}"/>')
        for y in range(8, h - 6, 16):
            out.append(f'<rect x="{x + 14}" y="{y}" width="8" height="8" rx="1" fill="{th["hole"]}"/>')
    return "".join(out)


def rack_top(cfg: dict, th: dict, count: int) -> str:
    h = 52
    b = [rails(th, h)]
    b.append(f'<rect x="{RAIL_L + EAR}" y="8" width="{W - 2 * (RAIL_L + EAR)}" height="36" rx="3" fill="{th["panel"]}" stroke="{th["line"]}"/>')
    b.append(t(RAIL_L + EAR + 18, 31, cfg["title"], 14, th["text"], 700))
    b.append(t(RAIL_R - EAR - 18, 31, f"{count} U · click to open", 12, th["muted"], 400, "end"))
    return svg(h, "".join(b), cfg["title"])


def age_days(pushed: str | None, now: datetime) -> int | None:
    if not pushed:
        return None
    return (now - datetime.fromisoformat(pushed.replace("Z", "+00:00"))).days


def led_state(days: int | None) -> tuple[str, str]:
    if days is None:
        return "led_off", ""
    if days < 7:
        return "led_on", "fast"
    if days < 30:
        return "led_on", "slow"
    if days < 90:
        return "led_warn", "slow"
    return "led_off", ""


def human(days: int | None) -> str:
    if days is None:
        return "push: ?"
    if days == 0:
        return "push: today"
    if days < 60:
        return f"push: {days}d ago"
    return f"push: {days // 30}mo ago"


def stars(n) -> str:
    if n is None:
        return "★ ?"
    return f"★ {n / 1000:.1f}k" if n >= 1000 else f"★ {n}"


def rack_unit(unit: dict, info: dict, th: dict, now: datetime) -> str:
    h = 64
    x0, x1 = RAIL_L + EAR, RAIL_R - EAR
    days = age_days(info.get("pushed_at"), now)
    led, blink = led_state(days)
    b = [rails(th, h)]
    b.append(f'<rect x="{x0 - 10}" y="6" width="{x1 - x0 + 20}" height="52" rx="4" fill="{th["panel"]}" stroke="{th["line"]}"/>')
    for sx in (x0 + 2, x1 - 2):
        b.append(f'<circle cx="{sx}" cy="32" r="4" fill="{th["screw"]}"/>')
        b.append(f'<line x1="{sx - 2.5}" y1="32" x2="{sx + 2.5}" y2="32" stroke="{th["panel"]}" stroke-width="1.2"/>')
    cls = f' class="{blink}"' if blink else ""
    b.append(f'<circle cx="{x0 + 26}" cy="26" r="5" fill="{th[led]}"{cls}/>')
    b.append(f'<circle cx="{x0 + 26}" cy="42" r="3" fill="{th["led_on"] if days is not None else th["led_off"]}"/>')
    b.append(t(x0 + 44, 30, unit["label"], 15, th["text"], 700))
    b.append(t(x0 + 44, 48, unit["desc"], 12, th["muted"]))
    for i in range(14):
        vx = 470 + i * 7
        b.append(f'<rect x="{vx}" y="18" width="3" height="28" rx="1.5" fill="{th["line"]}"/>')
    b.append(t(x1 - 18, 30, stars(info.get("stars")), 13, th["text"], 700, "end"))
    b.append(t(x1 - 18, 48, human(days), 12, th["muted"], 400, "end"))
    css = (
        "@keyframes bl{0%,100%{opacity:1}50%{opacity:.2}}"
        ".fast{animation:bl .9s steps(2,jump-none) infinite}"
        ".slow{animation:bl 2.6s ease-in-out infinite}"
    )
    return svg(h, "".join(b), f"{unit['label']}: {unit['desc']}", css)


def rack_bottom(th: dict, now: datetime) -> str:
    h = 58
    b = [rails(th, h)]
    x = RAIL_L + EAR + 8
    legend = [("led_on", "fast", "push < 7d"), ("led_on", "slow", "< 30d"), ("led_warn", "", "< 90d"), ("led_off", "", "idle")]
    for key, blink, label in legend:
        cls = f' class="{blink}"' if blink else ""
        b.append(f'<circle cx="{x + 6}" cy="20" r="4.5" fill="{th[key]}"{cls}/>')
        b.append(t(x + 18, 24, label, 12, th["muted"]))
        x += 26 + len(label) * 7.6
    b.append(t(RAIL_R - EAR - 8, 24, f"updated {now:%Y-%m-%d %H:%M} UTC", 12, th["muted"], 400, "end"))
    b.append(f'<rect x="{RAIL_L}" y="{h - 12}" width="{RAIL_R - RAIL_L}" height="12" rx="3" fill="{th["rail"]}"/>')
    css = (
        "@keyframes bl{0%,100%{opacity:1}50%{opacity:.2}}"
        ".fast{animation:bl .9s steps(2,jump-none) infinite}"
        ".slow{animation:bl 2.6s ease-in-out infinite}"
    )
    return svg(h, "".join(b), "LED legend", css)


# ---------------------------------------------------------------- data
def fetch(repo: str) -> dict:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "impre-visible-readme"},
    )
    if tok := os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.load(r)
        return {"stars": d.get("stargazers_count"), "pushed_at": d.get("pushed_at"), "url": d.get("html_url")}
    except Exception as exc:  # private or renamed repo, network...
        print(f"[warn] {repo}: {exc}")
        return {}


def picture(name: str, alt: str, href: str | None = None) -> str:
    pic = (
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg">'
        f'<img src="./assets/{name}-light.svg" width="100%" alt="{e(alt)}"></picture>'
    )
    return f'<a href="{href}">{pic}</a>' if href else pic


def main() -> None:
    cfg = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    ASSETS.mkdir(exist_ok=True)
    units = cfg["rack"]["units"]
    infos = {u["repo"]: fetch(u["repo"]) for u in units}

    for mode, th in THEMES.items():
        (ASSETS / f"invoice-{mode}.svg").write_text(invoice(cfg["invoice"], th, now), encoding="utf-8")
        (ASSETS / f"rack-top-{mode}.svg").write_text(rack_top(cfg["rack"], th, len(units)), encoding="utf-8")
        (ASSETS / f"rack-bottom-{mode}.svg").write_text(rack_bottom(th, now), encoding="utf-8")
        for u in units:
            (ASSETS / f"unit-{u['label']}-{mode}.svg").write_text(rack_unit(u, infos[u["repo"]], th, now), encoding="utf-8")

    lines = [
        "<!-- Generated by scripts/generate.py: edit profile.json, not this file. -->",
        '<div align="center">',
        "",
        picture("invoice", "Invoice: Roméo Chevrier, fullstack and DevOps developer, open to freelance work", "https://www.malt.fr/profile/romeochevrier"),
        "",
        "<br>",
        "",
        picture("rack-top", cfg["rack"]["title"]) + "<br>",
    ]
    for u in units:
        href = infos[u["repo"]].get("url") or f"https://github.com/{u['repo']}"
        lines.append(picture(f"unit-{u['label']}", f"{u['label']}: {u['desc']}", href) + "<br>")
    lines += [
        picture("rack-bottom", "Legend: blinking green LED = pushed in the last 7 days"),
        "",
        "<br>",
        "",
        " · ".join(f"[{label}]({url})" for label, url in cfg.get("links", [])),
        "",
        "</div>",
        "",
    ]
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print("OK", now.isoformat())


if __name__ == "__main__":
    main()
