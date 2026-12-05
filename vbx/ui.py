"""Visual components for the app. Pure HTML/CSS strings, no Streamlit import (easy to test).

Design tokens
  ink #172033 text | muted #5B6578 | wash #F2F4F9 | line #D9DEE9
  local base = teal #0F7B78 | remote relative = slate #6C7A96 | stress = amber #F0A202
Headings use a serif (Source Serif 4 / Georgia), body a humanist sans (Source Sans 3 / system).
Meaning never depends on colour alone: every bar and tile also carries text.
"""
from __future__ import annotations

import html as _html
from typing import Dict, List, Optional, Sequence

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600&family=Source+Serif+4:wght@500;600&display=swap');
:root{--ink:#172033;--muted:#5B6578;--wash:#F2F4F9;--line:#D9DEE9;--primary:#2748A6;
--local:#0F7B78;--remote:#6C7A96;--stress:#F0A202;--stress-soft:#FBE3A6;--against:#B5483A;}
html,body,[class*="css"]{font-family:'Source Sans 3',system-ui,'Segoe UI',Roboto,sans-serif;}
.block-container{max-width:1080px;padding-top:2.2rem;padding-bottom:4rem;}
h1,h2,h3{font-family:'Source Serif 4',Georgia,serif!important;color:var(--ink);letter-spacing:-0.01em;}
p,li,label{font-size:1.02rem;line-height:1.6;}
footer{visibility:hidden;}
button[data-baseweb="tab"]{font-size:1.02rem;padding:0.7rem 1rem;}
[data-testid="stSidebar"]{border-right:1px solid var(--line);}
.vbx-hero{padding:0.2rem 0 1.4rem 0;border-bottom:1px solid var(--line);margin-bottom:1.2rem;}
.vbx-hero h1{font-size:2.3rem;margin:0 0 .35rem 0;font-weight:600;}
.vbx-hero p{color:var(--muted);font-size:1.12rem;max-width:62ch;margin:0 0 1rem 0;}
.vbx-strip-wrap{margin:.4rem 0 1rem 0;}
.vbx-strip-label{font-family:'Source Serif 4',Georgia,serif;font-size:1.25rem;margin-bottom:.5rem;color:var(--ink);}
.vbx-strip{display:flex;flex-wrap:wrap;gap:10px;}
.vbx-tile{position:relative;width:92px;height:112px;border:1.5px solid var(--line);border-radius:12px;
background:#fff;overflow:hidden;text-align:center;}
.vbx-tile .fill{position:absolute;left:0;right:0;bottom:0;background:#E3E8F2;}
.vbx-tile.top{border-color:var(--stress);border-width:2.5px;}
.vbx-tile.top .fill{background:var(--stress-soft);}
.vbx-tile .txt{position:relative;padding-top:12px;}
.vbx-tile .pct{font-size:1.55rem;font-weight:600;color:var(--ink);line-height:1.1;}
.vbx-tile .sub{font-size:.82rem;color:var(--muted);margin-top:4px;}
.vbx-tile .tag{position:absolute;left:0;right:0;bottom:7px;font-size:.78rem;font-weight:600;color:var(--ink);}
.vbx-tile.dim{background:var(--wash);border-style:dashed;}
.vbx-legend{display:flex;gap:18px;flex-wrap:wrap;font-size:.92rem;color:var(--muted);margin:.2rem 0 1rem 0;}
.vbx-legend i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px;}
.vbx-note{border-left:4px solid var(--primary);background:var(--wash);padding:.75rem 1rem;border-radius:4px;margin:.6rem 0 1rem 0;}
.vbx-note b{display:block;margin-bottom:.15rem;}
.vbx-note.warn{border-left-color:#C98A00;background:#FFF6DB;}
.vbx-note.ok{border-left-color:#1C7C4D;background:#E8F5EE;}
.vbx-note.err{border-left-color:var(--against);background:#FBEAE7;}
.vbx-chip{display:inline-block;padding:.18rem .7rem;border-radius:999px;font-size:.95rem;margin:0 .35rem .4rem 0;
border:1.5px solid var(--line);background:#fff;}
.vbx-chip.local{border-color:var(--local);color:var(--local);font-weight:600;}
.vbx-chip.remote{border-color:var(--remote);color:#44506B;}
.vbx-chip small{color:var(--muted);margin-left:.35rem;}
.vbx-step{display:flex;gap:14px;align-items:flex-start;margin:1.6rem 0 .5rem 0;}
.vbx-step .n{flex:0 0 32px;height:32px;border-radius:50%;background:var(--primary);color:#fff;font-weight:600;
display:flex;align-items:center;justify-content:center;}
.vbx-step .t{font-family:'Source Serif 4',Georgia,serif;font-size:1.3rem;font-weight:600;line-height:1.2;}
.vbx-step .h{color:var(--muted);font-size:.98rem;margin-top:2px;}
.vbx-headline{font-family:'Source Serif 4',Georgia,serif;font-size:1.6rem;line-height:1.3;margin:.2rem 0 .3rem 0;}
.vbx-sub{color:var(--muted);margin-bottom:.8rem;}
.vbx-status{display:flex;gap:10px;align-items:flex-start;margin:.35rem 0;font-size:.95rem;line-height:1.35;}
.vbx-status i{flex:0 0 10px;height:10px;border-radius:50%;margin-top:6px;}
.vbx-status i.ok{background:#1C7C4D;} .vbx-status i.warn{background:#C98A00;} .vbx-status i.off{background:#9AA3B5;}
.vbx-power{max-width:860px;display:grid;grid-template-columns:minmax(110px,170px) 1fr 190px;gap:10px;align-items:center;margin:.35rem 0;}
.vbx-power .w{font-weight:600;overflow:hidden;text-overflow:ellipsis;}
.vbx-power .bar{height:14px;background:var(--wash);border-radius:7px;overflow:hidden;}
.vbx-power .bar span{display:block;height:100%;border-radius:7px;}
.vbx-power .v{font-size:.92rem;color:var(--muted);}
.vbx-badge{display:inline-block;background:var(--stress-soft);color:var(--ink);font-size:.78rem;font-weight:600;
padding:1px 8px;border-radius:999px;margin-left:6px;}
.vbx-path{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:.3rem 0 .8rem 0;}
.vbx-path .node{border:1.5px solid var(--line);border-radius:10px;padding:.35rem .7rem;background:#fff;}
.vbx-path .node small{display:block;color:var(--muted);font-size:.8rem;}
.vbx-path .sep{color:var(--muted);font-size:1.2rem;}
.vbx-verdict{border:1.5px solid var(--line);border-radius:12px;padding:1rem 1.2rem;margin:.6rem 0 1rem 0;}
.vbx-verdict .big{font-family:'Source Serif 4',Georgia,serif;font-size:1.35rem;margin-bottom:.2rem;}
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
        out.append(f'<span class="vbx-chip {esc(it.get("kind", "remote"))}">{esc(it["word"])}{v}</span>')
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
