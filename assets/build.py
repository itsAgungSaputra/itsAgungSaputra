"""Builds the SVGs used by the profile README.

    pip install uharfbuzz
    curl -Lo Anybody.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/anybody/Anybody%5Bwdth,wght%5D.ttf"
    python assets/build.py Anybody.ttf

The name is laid out like a flexbox: each row is always exactly 840 px wide, so
when one letter grows the others shrink. The letters are outlines of a variable
font at different widths, morphed with SMIL, because READMEs cannot run scripts
or load fonts. Edit the content in PROJECTS, JOBS and stack(), then run again.
"""
import re
import sys
from pathlib import Path

import uharfbuzz as hb

OUT = Path(__file__).parent
W = 840

THEMES = {
    "dark": dict(fg="#F2F5F8", dim="#9BA7B4", line="#30363D", hover="#1F6FEB", tip="#F2F5F8", tipfg="#0D1117", bar="#59636E", live="#4C9BFF"),
    "light": dict(fg="#14181D", dim="#57606A", line="#D1D9E0", hover="#86BCFF", tip="#14181D", tipfg="#FFFFFF", bar="#7D8894", live="#1F6FEB"),
}
# the colours browsers use for the box model, turned up
MARGIN, BORDER, PADDING, CONTENT, INK = "#FF9F5A", "#FFD84F", "#A5DB6B", "#6DB4FF", "#10151B"

FONT = None


# ------------------------------------------------------------------ lettering
def shape(s, wdth, wght):
    FONT.set_variations({"wdth": wdth, "wght": wght})
    buf = hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(FONT, buf)
    return buf


def advance(s, wdth, wght):
    return sum(p.x_advance for p in shape(s, wdth, wght).glyph_positions) / FONT.face.upem


def outline(s, size, wdth, wght, x=0.0, y=0.0):
    buf, k, d, pen_x = shape(s, wdth, wght), size / FONT.face.upem, [], 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        ox = pen_x

        def pt(a, b):
            return f"{x + (ox + a) * k:.1f} {y - b * k:.1f}"

        pen = hb.DrawFuncs()
        pen.set_move_to_func(lambda a, b, _: d.append("M" + pt(a, b)))
        pen.set_line_to_func(lambda a, b, _: d.append("L" + pt(a, b)))
        pen.set_quadratic_to_func(lambda a, b, c, e, _: d.append(f"Q{pt(a, b)} {pt(c, e)}"))
        pen.set_cubic_to_func(lambda a, b, c, e, f, g, _: d.append(f"C{pt(a, b)} {pt(c, e)} {pt(f, g)}"))
        pen.set_close_path_func(lambda _: d.append("Z"))
        FONT.draw_glyph(info.codepoint, pen, None)
        pen_x += pos.x_advance
    return "".join(d), pen_x * k


def text(s, x, y, size, fill, wdth=88, wght=500, anchor="start"):
    w = advance(s, wdth, wght) * size
    x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
    return f'<path fill="{fill}" d="{outline(s, size, wdth, wght, x, y)[0]}"/>'


def solve(fn, target, lo=50.0, hi=150.0):
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fn(mid) < target else (lo, mid)
    return (lo + hi) / 2


def justified(s, size, width, x, y, fill, wght=800):
    """One line whose letter widths are chosen so that it fills `width`."""
    wdth = solve(lambda w: advance(s, w, wght) * size, width)
    d, w = outline(s, size, wdth, wght, x, y)
    assert abs(w - width) < 3, (s, round(w), width)
    return f'<path fill="{fill}" d="{d}"/>'


def save(name, h, title, body, css="", w=W):
    style = f"<style>{css}</style>" if css else ""
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">'
        f"<title>{title}</title>{style}{body}</svg>\n")


# ----------------------------------------------------------------------- name
ROWS = ["AGUNG", "SAPUTRA"]
SIZE, CAP = 250, 169
STOPS = [(0, 1), (0, 3), (1, 5), (1, 2), (1, 0), (0, 4)]  # (row, letter) the cursor visits
MOVE, HOLD, REST = .6, 1.0, .9


def row_state(word, y, hovered=None):
    """Outlines and boxes of one row; the hovered letter takes the space."""
    if hovered is None:
        even = solve(lambda w: sum(advance(c, w, 800) for c in word) * SIZE, W)
        axes = [(even, 800)] * len(word)
    else:
        big = (150, 900)
        room = W - advance(word[hovered], *big) * SIZE
        rest = solve(lambda w: sum(advance(c, w, 780) for i, c in enumerate(word) if i != hovered) * SIZE, room)
        axes = [big if i == hovered else (rest, 780) for i in range(len(word))]
    x, out = 0.0, []
    for c, (wd, wg) in zip(word, axes):
        d, w = outline(c, SIZE, wd, wg, x, y)
        out.append((d, x, w))
        x += w
    assert abs(x - W) < 1, (word, hovered, x)
    return out


def hero(theme, mobile):
    t = THEMES[theme]
    tip = 34 if mobile else 19
    gap, edge = 16, tip * 2 + 8
    base = [edge + CAP, edge + CAP * 2 + gap]
    H = base[1] + edge
    states = [None] + STOPS + [None]

    times, clock = [], 0.0  # every state is held, then eased into the next one
    for i, s in enumerate(states):
        hold = REST if s is None else HOLD
        times += [clock, clock + hold]
        clock += hold + (MOVE if i < len(states) - 1 else 0)
    keys = ";".join(f"{x / clock:.4f}" for x in times)
    splines = ";".join(["0 0 1 1", ".7 0 .15 1"] * (len(states) - 1) + ["0 0 1 1"])
    anim = f'dur="{clock:.2f}s" repeatCount="indefinite" calcMode="spline" keyTimes="{keys}" keySplines="{splines}"'

    rows = [[row_state(w, base[r], s[1] if s and s[0] == r else None) for s in states] for r, w in enumerate(ROWS)]

    def inspect(r, i, cell, extra=""):
        _, x, w = cell
        top = base[r] - CAP
        label, dims = ROWS[r][i], f"{w:.0f} × {CAP}"
        lw, dw = advance(label, 100, 800) * tip, advance(dims, 88, 500) * tip
        tw = lw + dw + tip * 1.75
        tx = min(max(x, 0), W - tw)
        ty = top - tip * 2 if r == 0 else base[r] + tip * .35
        return (f'<g{extra}><rect x="{x:.1f}" y="{top - 3}" width="{w:.1f}" height="{CAP + 6}" fill="{t["hover"]}"/>'
                f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{tw:.1f}" height="{tip * 1.65:.1f}" rx="{tip * .3:.1f}" fill="{t["tip"]}"/>'
                + text(label, tx + tip * .6, ty + tip * 1.17, tip, t["tipfg"], 100, 800)
                + text(dims, tx + lw + tip * 1.15, ty + tip * 1.17, tip, t["tipfg"]) + "%s</g>")

    live = ""
    for n, (r, i) in enumerate(STOPS, 1):
        on, off = times[2 * n] / clock, times[2 * n + 1] / clock
        a = (f'<animate attributeName="opacity" dur="{clock:.2f}s" repeatCount="indefinite" calcMode="discrete" '
             f'keyTimes="0;{on:.4f};{off:.4f}" values="0;1;0"/>')
        live += inspect(r, i, rows[r][n][i], ' opacity="0"') % a
    for r, word in enumerate(ROWS):
        for i in range(len(word)):
            ds = [rows[r][n][i][0] for n in range(len(states))]
            assert len({re.sub(r"[-\d. ]+", "", d) for d in ds}) == 1, "outlines must be compatible to morph"
            live += (f'<path fill="{t["fg"]}" d="{ds[0]}"><animate attributeName="d" {anim} values="'
                     + ";".join(d for d in ds for _ in (0, 1)) + '"/></path>')
    spots = []
    for n, s in enumerate(states):
        if s is None:
            spots.append(f"{W * .5:.0f} {base[0] + gap / 2:.0f}")
        else:
            _, x, w = rows[s[0]][n][s[1]]
            spots.append(f"{x + w * .56:.0f} {base[s[0]] - CAP * .34:.0f}")
    scale = 2.1 if mobile else 1.5
    arrow = (f'<path transform="scale({scale})" d="M0 0V17.5L4.6 13.4L7.6 20.2L10.8 18.8L7.9 12.2H14Z" fill="#fff" stroke="#10151B" stroke-width="1.5" stroke-linejoin="round"/>')
    live += (f'<g transform="translate({spots[0]})"><animateTransform attributeName="transform" type="translate" {anim} values="'
             + ";".join(p for p in spots for _ in (0, 1)) + f'"/>{arrow}</g>')

    r, i = STOPS[0]
    still = inspect(r, i, rows[r][1][i]) % ""
    still += "".join(f'<path fill="{t["fg"]}" d="{cell[0]}"/>' for row in rows for cell in row[1])
    still += f'<g transform="translate({spots[1]})">{arrow}</g>'
    css = ".still{display:none}@media (prefers-reduced-motion:reduce){.live{display:none}.still{display:inline}}"
    save(f"name-{theme}{'-mobile' if mobile else ''}", H, "Agung Saputra",
         f'<g class="live">{live}</g><g class="still">{still}</g>', css)


# ------------------------------------------------------------------ box model
def stack(mobile):
    s = 30 if mobile else 19                 # label size
    side = 24 if mobile else 40
    strip = 104 if mobile else 52            # room for a ring's own text
    rings = [("margin", "Git, GitHub, GitLab, Notion, Postman", MARGIN),
             ("border", "Figma, Photoshop, Canva", BORDER),
             ("padding", "Laravel, PHP", PADDING)]
    lines = ["REACT NEXT.JS", "TYPESCRIPT", "TAILWIND VITE"]
    size, lead = (104, 86) if mobile else (100, 84)
    inner = len(lines) * lead + (150 if mobile else 88)
    H = strip * 3 + inner + side * 3
    body = ""
    for i, (label, items, color) in enumerate(rings):
        x, y = i * side, i * strip
        body += f'<rect x="{x}" y="{y}" width="{W - 2 * x}" height="{H - y - i * side}" fill="{color}"/>'
        tx = x + side * .6
        if mobile:
            body += text(label, tx, y + 43, s, INK, 100, 800) + text(items, tx, y + 83, s, INK)
        else:
            body += text(label, tx, y + 33, s, INK, 100, 800) + text(items, tx + 104, y + 33, s, INK)
    x, y = 3 * side, 3 * strip
    w = W - 2 * x
    body += f'<rect x="{x}" y="{y}" width="{w}" height="{inner}" fill="{CONTENT}"/>'
    for i, line in enumerate(lines):
        body += justified(line, size, w - 40, x + 20, y + 20 + size * .675 + i * lead, INK)
    foot = y + 20 + len(lines) * lead
    if mobile:
        body += text("content", x + 22, foot + 42, s, INK, 100, 800) + text("JavaScript, HTML, CSS, Bootstrap", x + 22, foot + 84, s, INK)
    else:
        body += text("content", x + 22, foot + 36, s, INK, 100, 800) + text("JavaScript, HTML, CSS, Bootstrap", x + 126, foot + 36, s, INK)
    save(f"stack{'-mobile' if mobile else ''}", H,
         "My stack as a CSS box model. Content: React, Next.js, TypeScript, Tailwind, Vite, JavaScript, HTML, CSS, Bootstrap. "
         "Padding: Laravel, PHP. Border: Figma, Photoshop, Canva. Margin: Git, GitHub, GitLab, Notion, Postman.", body)


# ------------------------------------------------------------------- projects
PROJECTS = [
    ("ummul-jannah", "UMMUL JANNAH", "Hajj and Umrah savings app, React and Laravel", "2024"),
    ("geolocation-gorut", "GEOLOCATION GORUT", "Geographic information system, Laravel", "2023"),
    ("simikom", "SIMIKOM", "School fee management for SD Lab UNG, Laravel", "2023"),
    ("ksl-ung", "KSL UNG", "Website of the campus Linux study group", "2022"),
]


def project(theme, mobile, slug, name, what, year):
    t, s = THEMES[theme], 30 if mobile else 19
    H = 166 if mobile else 142
    body = justified(name, 123, W, 0, 93, t["fg"])
    body += text(what, 9, 93 + s * 1.6, s, t["dim"]) + text(year, W - 9, 93 + s * 1.6, s, t["dim"], anchor="end")
    save(f"{slug}-{theme}{'-mobile' if mobile else ''}", H, f"{name.title()}: {what}, {year}", body)


# ------------------------------------------------------------------ waterfall
JOBS = [  # role, place, first month, last month (None = still going)
    ("Front-end intern", "Smart Data Integrasi", (2020, 1), (2020, 3)),
    ("Freelance front-end", "Self-employed", (2020, 4), None),
    ("Information Systems degree", "Universitas Negeri Gorontalo", (2021, 8), (2025, 12)),
    ("Front-end intern", "Sekawan Media", (2024, 9), (2024, 12)),
    ("Coding mentor", "Timedoor Academy", (2025, 4), (2026, 9)),
    ("Computer specialist intern", "Kantor Bahasa Gorontalo", (2026, 9), None),
]


def waterfall(theme, mobile):
    t = THEMES[theme]
    x0, s, pitch, top = (9, 30, 122, 64) if mobile else (330, 19, 62, 48)
    H = top + pitch * len(JOBS) + 6
    X = lambda y, m: x0 + (y - 2020 + m / 12) / 7 * (W - 9 - x0)
    body = "".join(f'<path d="M{X(y, 0):.1f} {top - 8}V{H}" stroke="{t["line"]}" stroke-width="1.5"/>' for y in range(2020, 2028))
    for y in range(2020, 2027):
        body += text(str(y), X(y, 6), s * 1.25, s * .95, t["dim"], anchor="middle")
    for i, (role, place, a, b) in enumerate(JOBS):
        y = top + i * pitch
        xa, xb = X(a[0], a[1] - 1), X(*(b or (2026, 12)))
        if mobile:
            w = advance(role, 100, 750) * s
            body += text(role, x0, y + 38, s, t["fg"], 100, 750) + text(place, x0 + w + 16, y + 38, s * .87, t["dim"], 80)
            by, bh = y + 56, 34
        else:
            body += text(role, x0 - 321, y + 24, s, t["fg"], 100, 750) + text(place, x0 - 321, y + 46, 16.5, t["dim"])
            by, bh = y + 12, 30
        body += f'<rect x="{xa:.1f}" y="{by}" width="{xb - xa:.1f}" height="{bh}" fill="{t["bar"] if b else t["live"]}"/>'
    save(f"path-{theme}{'-mobile' if mobile else ''}", H, "Work and study from 2020 to 2026, drawn as a network waterfall", body)


if __name__ == "__main__":
    FONT = hb.Font(hb.Face(hb.Blob.from_file_path(sys.argv[1])))
    for m in (False, True):
        stack(m)
        for th in THEMES:
            hero(th, m)
            waterfall(th, m)
            for p in PROJECTS:
                project(th, m, *p)
