"""Visual components for the app. Pure HTML/CSS strings, no Streamlit import (easy to test).

Theme-agnostic: text inherits Streamlit's colour, and surfaces use translucent grey, so
the same CSS works in Light and Dark mode.
  local base = teal | remote relative = slate | stress = amber
Headings use a serif (Source Serif 4 / Georgia), body a humanist sans (Source Sans 3 / system).
Meaning never depends on colour alone: every bar and tile also carries text.
"""
from __future__ import annotations

import html as _html
from typing import Dict, List, Optional, Sequence

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600&family=Source+Serif+4:wght@500;600&display=swap');
:root{--line:rgba(128,128,128,.38);--wash:rgba(128,128,128,.13);--primary:#3D63D6;
--local:#14A39B;--remote:#8793AD;--stress:#F0A202;--stress-soft:rgba(240,162,2,.42);--against:#D2604F;}
html,body,[class*="css"]{font-family:'Source Sans 3',system-ui,'Segoe UI',Roboto,sans-serif;}
.block-container{max-width:1080px;padding-top:2.2rem;padding-bottom:4rem;}
h1,h2,h3{font-family:'Source Serif 4',Georgia,serif!important;letter-spacing:-0.01em;}
p,li,label{font-size:1.02rem;line-height:1.6;}
footer{visibility:hidden;}
button[data-baseweb="tab"]{font-size:1.02rem;padding:0.7rem 1rem;}
div[data-baseweb="tab-highlight"]{background-color:var(--primary)!important;}
button[kind="primary"]{background-color:var(--primary)!important;border-color:var(--primary)!important;color:#fff!important;}
[data-testid="stSidebar"]{border-right:1px solid var(--line);}
.vbx-hero{padding:0.2rem 0 1.4rem 0;border-bottom:1px solid var(--line);margin-bottom:1.2rem;}
.vbx-hero h1{font-size:2.3rem;margin:0 0 .35rem 0;font-weight:600;}
.vbx-hero p{opacity:.72;font-size:1.12rem;max-width:62ch;margin:0 0 1rem 0;}
.vbx-strip-wrap{margin:.4rem 0 1rem 0;}
.vbx-strip-label{font-family:'Source Serif 4',Georgia,serif;font-size:1.25rem;margin-bottom:.5rem;}
.vbx-strip{display:flex;flex-wrap:wrap;gap:10px;}
.vbx-tile{position:relative;width:92px;height:112px;border:1.5px solid var(--line);border-radius:12px;
overflow:hidden;text-align:center;}
.vbx-tile .fill{position:absolute;left:0;right:0;bottom:0;background:rgba(128,128,128,.26);}
.vbx-tile.top{border-color:var(--stress);border-width:2.5px;}
.vbx-tile.top .fill{background:var(--stress-soft);}
.vbx-tile .txt{position:relative;padding-top:12px;}
.vbx-tile .pct{font-size:1.55rem;font-weight:600;line-height:1.1;}
.vbx-tile .sub{font-size:.82rem;opacity:.72;margin-top:4px;}
.vbx-tile .tag{position:absolute;left:0;right:0;bottom:7px;font-size:.78rem;font-weight:600;}
.vbx-tile.dim{background:var(--wash);border-style:dashed;}
.vbx-legend{display:flex;gap:18px;flex-wrap:wrap;font-size:.92rem;opacity:.8;margin:.2rem 0 1rem 0;}
.vbx-legend i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px;}
.vbx-note{border-left:4px solid var(--primary);background:var(--wash);padding:.75rem 1rem;border-radius:4px;margin:.6rem 0 1rem 0;}
.vbx-note b{display:block;margin-bottom:.15rem;}
.vbx-note.warn{border-left-color:#E0A100;background:rgba(240,162,2,.15);}
.vbx-note.ok{border-left-color:#1C9C63;background:rgba(28,156,99,.15);}
.vbx-note.err{border-left-color:var(--against);background:rgba(210,96,79,.16);}
.vbx-chip{display:inline-block;padding:.18rem .7rem;border-radius:999px;font-size:.95rem;margin:0 .35rem .4rem 0;
border:1.5px solid var(--line);}
.vbx-chip.local{border-color:var(--local);border-width:2px;font-weight:600;}
.vbx-chip.remote{border-color:var(--remote);}
.vbx-chip small{opacity:.7;margin-left:.35rem;font-weight:400;}
.vbx-step{display:flex;gap:14px;align-items:flex-start;margin:1.6rem 0 .5rem 0;}
.vbx-step .n{flex:0 0 32px;height:32px;border-radius:50%;background:var(--primary);color:#fff;font-weight:600;
display:flex;align-items:center;justify-content:center;}
.vbx-step .t{font-family:'Source Serif 4',Georgia,serif;font-size:1.3rem;font-weight:600;line-height:1.2;}
.vbx-step .h{opacity:.72;font-size:.98rem;margin-top:2px;}
.vbx-headline{font-family:'Source Serif 4',Georgia,serif;font-size:1.6rem;line-height:1.3;margin:.2rem 0 .3rem 0;}
.vbx-sub{opacity:.72;margin-bottom:.8rem;}
.vbx-status{display:flex;gap:10px;align-items:flex-start;margin:.35rem 0;font-size:.95rem;line-height:1.35;}
.vbx-status i{flex:0 0 10px;height:10px;border-radius:50%;margin-top:6px;}
.vbx-status i.ok{background:#1C9C63;} .vbx-status i.warn{background:#E0A100;} .vbx-status i.off{background:#8793AD;}
.vbx-power{max-width:860px;display:grid;grid-template-columns:minmax(110px,170px) 1fr 190px;gap:10px;align-items:center;margin:.35rem 0;}
.vbx-power .w{font-weight:600;overflow:hidden;text-overflow:ellipsis;}
.vbx-power .bar{height:14px;background:var(--wash);border-radius:7px;overflow:hidden;}
.vbx-power .bar span{display:block;height:100%;border-radius:7px;}
.vbx-power .v{font-size:.92rem;opacity:.75;}
.vbx-badge{display:inline-block;background:var(--stress-soft);font-size:.78rem;font-weight:600;
padding:1px 8px;border-radius:999px;margin-left:6px;}
.vbx-path{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:.3rem 0 .8rem 0;}
.vbx-path .node{border:1.5px solid var(--line);border-radius:10px;padding:.35rem .7rem;}
.vbx-path .node small{display:block;opacity:.7;font-size:.8rem;}
.vbx-path .sep{opacity:.6;font-size:1.2rem;}
.vbx-verdict{border:1.5px solid var(--line);border-radius:12px;padding:1rem 1.2rem;margin:.6rem 0 1rem 0;}
.vbx-verdict .big{font-family:'Source Serif 4',Georgia,serif;font-size:1.35rem;margin-bottom:.2rem;}
.vbx-meanings{margin:.2rem 0 .8rem 0;padding-left:1.3rem;}
.vbx-meanings li{margin:.25rem 0;}
.vbx-pos{display:inline-block;font-size:.85rem;font-style:italic;opacity:.75;margin-left:.4rem;}
@media (max-width:640px){.vbx-power{grid-template-columns:1fr;}.vbx-tile{width:76px;}}
"""


def esc(x) -> str:
    return _html.escape(str(x), quote=True)


def hero(title: str, tagline: str, strip_html: str = "") -> str:
    return f'<div class="vbx-hero"><h1>{esc(title)}</h1><p>{esc(tagline)}</p>{strip_html}</div>'


def legend() -> str:
    return ('<div class="vbx-legend">'
            '<span><i style="background:var(--local)"></i>local base (the word it is built from)</span>'
            '<span><i style="background:var(--remote)"></i>other relative</span>'
            '<span><i style="background:var(--stress)"></i>stressed syllable</span></div>')


def stress_strip(label: str, probs: Dict[int, float], n_syllables: int, top: Optional[int]) -> str:
    """One tile per syllable; the tile fills to the probability that it carries the stress."""
    tiles = []
    for k in range(1, max(1, n_syllables) + 1):
        p = probs.get(k)
        if p is None:
            tiles.append(f'<div class="vbx-tile dim"><div class="txt"><div class="pct">-</div>'
                         f'<div class="sub">syllable {k}</div></div></div>')
            continue
        cls = "vbx-tile top" if k == top else "vbx-tile"
        tag = '<div class="tag">most likely</div>' if k == top else ""
        tiles.append(f'<div class="{cls}"><div class="fill" style="height:{p * 100:.0f}%"></div>'
                     f'<div class="txt"><div class="pct">{p:.0%}</div><div class="sub">syllable {k}</div></div>{tag}</div>')
    return (f'<div class="vbx-strip-wrap"><div class="vbx-strip-label">{esc(label)}</div>'
            f'<div class="vbx-strip">{"".join(tiles)}</div></div>')


def stress_pattern(digits: Sequence[int], label: str = "") -> str:
    """Tiles for a known pronunciation: 1 = main stress, 2 = secondary, 0 = none."""
    names = {1: "main stress", 2: "secondary", 0: "unstressed"}
    tiles = []
    for k, d in enumerate(digits, 1):
        h = {1: 100, 2: 45, 0: 0}.get(d, 0)
        cls = "vbx-tile top" if d == 1 else "vbx-tile"
        tiles.append(f'<div class="{cls}"><div class="fill" style="height:{h}%"></div>'
                     f'<div class="txt"><div class="pct">{k}</div><div class="sub">{names.get(d, "?")}</div></div></div>')
    head = f'<div class="vbx-strip-label">{esc(label)}</div>' if label else ""
    return f'<div class="vbx-strip-wrap">{head}<div class="vbx-strip">{"".join(tiles)}</div></div>'


def note(kind: str, title: str, text: str = "") -> str:
    cls = {"info": "", "warn": " warn", "ok": " ok", "err": " err"}.get(kind, "")
    body = f"<span>{esc(text)}</span>" if text else ""
    return f'<div class="vbx-note{cls}"><b>{esc(title)}</b>{body}</div>'


def chips(items: Sequence[dict]) -> str:
    """items: {word, kind ('local'|'remote'), value (optional)}."""
    out = []
    for it in items:
        v = f'<small>stress {esc(it["value"])}</small>' if it.get("value") is not None else ""
        t = f'<small>{esc(it["tag"])}</small>' if it.get("tag") else ""
        out.append(f'<span class="vbx-chip {esc(it.get("kind", "remote"))}">{esc(it["word"])}{v}{t}</span>')
    return "".join(out)


def step(n: int, title: str, hint: str = "") -> str:
    h = f'<div class="h">{esc(hint)}</div>' if hint else ""
    return f'<div class="vbx-step"><div class="n">{n}</div><div><div class="t">{esc(title)}</div>{h}</div></div>'


def headline(text: str, sub: str = "") -> str:
    s = f'<div class="vbx-sub">{esc(sub)}</div>' if sub else ""
    return f'<div class="vbx-headline">{esc(text)}</div>{s}'


def status(items: Sequence[tuple]) -> str:
    """items: (state 'ok'|'warn'|'off', text)."""
    return "".join(f'<div class="vbx-status"><i class="{esc(s)}"></i><span>{esc(t)}</span></div>' for s, t in items)


def power_bars(rows: Sequence[dict]) -> str:
    """rows: word, shapley, flips_if_removed. Bar length = share of the decision."""
    out = []
    for r in rows:
        sh = float(r["shapley"])
        w = min(100.0, abs(sh) * 100)
        color = "var(--local)" if sh >= 0 else "var(--against)"
        txt = (f"{sh:+.0%} pushes toward the result" if sh >= 0 else f"{sh:+.0%} pushes against it")
        badge = '<span class="vbx-badge">decisive</span>' if r.get("flips_if_removed") else ""
        out.append(f'<div class="vbx-power"><div class="w">{esc(r["word"])}{badge}</div>'
                   f'<div class="bar"><span style="width:{w:.0f}%;background:{color}"></span></div>'
                   f'<div class="v">{esc(txt)}</div></div>')
    return "".join(out)


def origin_path(nodes: Sequence[dict]) -> str:
    """nodes: lang, word (oldest last is fine). Rendered left to right as given."""
    parts = []
    for i, n in enumerate(nodes):
        if i:
            parts.append('<span class="sep">&rsaquo;</span>')
        parts.append(f'<span class="node">{esc(n["word"])}<small>{esc(n["lang"])}</small></span>')
    return f'<div class="vbx-path">{"".join(parts)}</div>'


def verdict(big: str, small: str) -> str:
    return f'<div class="vbx-verdict"><div class="big">{esc(big)}</div><div class="vbx-sub">{esc(small)}</div></div>'


def meanings(senses: Sequence[str], pos: str = "", limit: int = 6) -> str:
    """Numbered list of meanings."""
    if not senses:
        return ""
    items = "".join(f"<li>{esc(m)}</li>" for m in list(senses)[:limit])
    p = f'<span class="vbx-pos">{esc(pos)}</span>' if pos else ""
    return f'{p}<ol class="vbx-meanings">{items}</ol>'
