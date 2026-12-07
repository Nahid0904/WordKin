"""Visual components for the app. Pure HTML/CSS/SVG strings, no Streamlit import (easy to test).

Theme-agnostic: text inherits Streamlit's colour, and surfaces use translucent grey, so
the same CSS works in Light and Dark mode.
  local base = teal | remote relative = slate/indigo | stress = amber
Headings use a serif (Source Serif 4 / Georgia), body a humanist sans (Source Sans 3 / system).
Meaning never depends on colour alone: every bar, node, and tile also carries text.
"""
from __future__ import annotations

import html as _html
import math
from typing import Dict, List, Optional, Sequence

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600;700&family=Source+Serif+4:wght@500;600;700&display=swap');
:root{--line:rgba(128,128,128,.28);--wash:rgba(128,128,128,.09);--wash-hi:rgba(128,128,128,.16);
--primary:#3D63D6;--primary-soft:rgba(61,99,214,.14);--local:#14A39B;--local-soft:rgba(20,163,155,.16);
--remote:#7C89A6;--remote-soft:rgba(124,137,166,.16);--stress:#F0A202;--stress-soft:rgba(240,162,2,.26);--against:#D2604F;}
html,body,[class*="css"]{font-family:'Source Sans 3',system-ui,'Segoe UI',Roboto,sans-serif;}
.block-container{max-width:1140px;padding-top:1.7rem;padding-bottom:4rem;}
h1,h2,h3{font-family:'Source Serif 4',Georgia,serif!important;letter-spacing:-0.01em;}
p,li,label{font-size:1.01rem;line-height:1.58;}
footer{visibility:hidden;}
button[data-baseweb="tab"]{font-size:1rem;font-weight:600;padding:0.75rem 1.15rem;border-radius:10px 10px 0 0;transition:background-color .15s ease;}
div[data-baseweb="tab-highlight"]{background-color:var(--primary)!important;height:3px!important;border-radius:3px;}
button[kind="primary"]{background-color:var(--primary)!important;border-color:var(--primary)!important;color:#fff!important;border-radius:10px!important;font-weight:600!important;}
[data-testid="stSidebar"]{border-right:1px solid var(--line);}
.vbx-hero{padding:1.4rem 1.7rem;border:1px solid var(--line);border-left:5px solid var(--primary);border-radius:18px;
background:linear-gradient(125deg,var(--primary-soft) 0%,var(--local-soft) 58%,var(--wash) 100%);margin-bottom:1.3rem;}
.vbx-hero h1{font-size:2.5rem;margin:0 0 .35rem 0;font-weight:700;letter-spacing:-0.025em;}
.vbx-hero p{opacity:.84;font-size:1.08rem;max-width:64ch;margin:0;}
.vbx-kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px;margin:.8rem 0 1.2rem 0;}
.vbx-kpi{border:1px solid var(--line);border-radius:14px;padding:.9rem 1.05rem;background:var(--wash);
box-shadow:0 2px 8px rgba(0,0,0,.03);}
.vbx-kpi .kval{font-family:'Source Serif 4',Georgia,serif;font-size:1.5rem;font-weight:700;line-height:1.15;}
.vbx-kpi .klbl{font-size:.86rem;opacity:.74;margin-top:.22rem;}
.vbx-card-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:.8rem 0 1.35rem 0;}
.vbx-card{border:1px solid var(--line);border-top:3px solid var(--primary);border-radius:14px;padding:1.05rem 1.15rem;background:var(--wash);
transition:transform .16s ease,border-color .16s ease;}
.vbx-card:hover{transform:translateY(-2px);border-color:var(--local);}
.vbx-card .cicon{display:inline-block;font-size:.74rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;
padding:2px 9px;border-radius:999px;background:var(--primary-soft);color:var(--primary);margin-bottom:.5rem;}
.vbx-card .ctitle{font-family:'Source Serif 4',Georgia,serif;font-size:1.14rem;font-weight:600;margin-bottom:.25rem;}
.vbx-card .cdesc{font-size:.93rem;opacity:.78;line-height:1.45;}
.vbx-eq{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:.85rem 1.1rem;border:1px solid var(--line);
border-radius:16px;background:linear-gradient(135deg,var(--wash) 0%,var(--primary-soft) 100%);margin:.5rem 0 1rem 0;}
.vbx-eq .eq-part{padding:.38rem .8rem;border-radius:10px;border:1.5px solid var(--local);background:var(--local-soft);font-weight:600;font-size:1.05rem;}
.vbx-eq .eq-aff{padding:.38rem .8rem;border-radius:10px;border:1.5px solid var(--primary);background:var(--primary-soft);font-weight:600;font-size:1.05rem;}
.vbx-eq .eq-op{font-size:1.25rem;font-weight:700;opacity:.6;}
.vbx-eq .eq-res{display:flex;flex-wrap:wrap;align-items:center;gap:5px;padding:.32rem .75rem;border-radius:12px;
border:2px solid var(--stress);background:var(--wash);}
.vbx-eq .eq-word{font-family:'Source Serif 4',Georgia,serif;font-size:1.2rem;font-weight:700;margin-right:6px;}
.vbx-syl-pill{display:inline-flex;flex-direction:column;align-items:center;padding:2px 8px;border-radius:8px;
border:1px solid var(--line);background:var(--wash);font-size:.9rem;line-height:1.15;}
.vbx-syl-pill.hit{border-color:var(--stress);background:var(--stress-soft);font-weight:700;}
.vbx-syl-pill small{font-size:.68rem;opacity:.72;font-weight:400;}
.vbx-strip-wrap{margin:.4rem 0 1rem 0;}
.vbx-strip-label{font-family:'Source Serif 4',Georgia,serif;font-size:1.16rem;font-weight:600;margin-bottom:.5rem;}
.vbx-strip{display:flex;flex-wrap:wrap;gap:10px;}
.vbx-tile{position:relative;min-width:96px;padding:0 8px;height:122px;border:1.5px solid var(--line);border-radius:14px;
overflow:hidden;text-align:center;background:var(--wash);}
.vbx-tile .fill{position:absolute;left:0;right:0;bottom:0;background:rgba(128,128,128,.22);}
.vbx-tile.top{border-color:var(--stress);border-width:2.5px;box-shadow:0 4px 16px rgba(240,162,2,.2);}
.vbx-tile.top .fill{background:var(--stress-soft);}
.vbx-tile .txt{position:relative;padding-top:10px;}
.vbx-tile .syl{font-family:'Source Serif 4',Georgia,serif;font-size:1.18rem;font-weight:700;line-height:1.15;margin-bottom:2px;}
.vbx-tile .pct{font-size:1.35rem;font-weight:700;line-height:1.1;}
.vbx-tile .sub{font-size:.78rem;opacity:.76;margin-top:3px;}
.vbx-tile .tag{position:absolute;left:0;right:0;bottom:6px;font-size:.74rem;font-weight:700;}
.vbx-tile.dim{background:var(--wash);border-style:dashed;}
.vbx-legend{display:flex;gap:18px;flex-wrap:wrap;font-size:.9rem;opacity:.82;margin:.2rem 0 1rem 0;}
.vbx-legend i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px;}
.vbx-note{border-left:4px solid var(--primary);background:var(--wash);padding:.75rem 1rem;border-radius:8px;margin:.6rem 0 1rem 0;}
.vbx-note b{display:block;margin-bottom:.15rem;}
.vbx-note.warn{border-left-color:#E0A100;background:rgba(240,162,2,.15);}
.vbx-note.ok{border-left-color:#1C9C63;background:rgba(28,156,99,.15);}
.vbx-note.err{border-left-color:var(--against);background:rgba(210,96,79,.16);}
.vbx-chip{display:inline-block;padding:.24rem .75rem;border-radius:999px;font-size:.95rem;margin:0 .38rem .45rem 0;
border:1.5px solid var(--line);background:var(--wash);}
.vbx-chip.local{border-color:var(--local);background:var(--local-soft);border-width:2px;font-weight:600;}
.vbx-chip.remote{border-color:var(--remote);}
.vbx-chip small{opacity:.72;margin-left:.38rem;font-weight:400;}
.vbx-step{display:flex;gap:14px;align-items:flex-start;margin:1.3rem 0 .6rem 0;}
.vbx-step .n{flex:0 0 32px;height:32px;border-radius:50%;background:var(--primary);color:#fff;font-weight:700;
display:flex;align-items:center;justify-content:center;}
.vbx-step .t{font-family:'Source Serif 4',Georgia,serif;font-size:1.25rem;font-weight:600;line-height:1.2;}
.vbx-step .h{opacity:.74;font-size:.96rem;margin-top:2px;}
.vbx-headline{font-family:'Source Serif 4',Georgia,serif;font-size:1.55rem;font-weight:600;line-height:1.3;margin:.2rem 0 .35rem 0;}
.vbx-sub{opacity:.76;margin-bottom:.8rem;}
.vbx-status{display:flex;gap:10px;align-items:flex-start;margin:.35rem 0;font-size:.92rem;line-height:1.35;}
.vbx-status i{flex:0 0 10px;height:10px;border-radius:50%;margin-top:5px;}
.vbx-status i.ok{background:#1C9C63;} .vbx-status i.warn{background:#E0A100;} .vbx-status i.off{background:#8793AD;}
.vbx-power{max-width:860px;display:grid;grid-template-columns:minmax(110px,170px) 1fr 190px;gap:10px;align-items:center;margin:.35rem 0;}
.vbx-power .w{font-weight:600;overflow:hidden;text-overflow:ellipsis;}
.vbx-power .bar{height:14px;background:var(--wash);border-radius:7px;overflow:hidden;}
.vbx-power .bar span{display:block;height:100%;border-radius:7px;}
.vbx-power .v{font-size:.92rem;opacity:.75;}
.vbx-badge{display:inline-block;background:var(--stress-soft);font-size:.78rem;font-weight:600;
padding:1px 8px;border-radius:999px;margin-left:6px;}
.vbx-path{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:.4rem 0 .9rem 0;}
.vbx-path .node{border:1.5px solid var(--line);border-radius:12px;padding:.45rem .8rem;background:var(--wash);}
.vbx-path .node small{display:block;opacity:.72;font-size:.78rem;}
.vbx-path .sep{opacity:.6;font-size:1.2rem;}
.vbx-verdict{border:1.5px solid var(--primary);border-radius:14px;padding:1rem 1.25rem;margin:.6rem 0 1rem 0;background:var(--primary-soft);}
.vbx-verdict .big{font-family:'Source Serif 4',Georgia,serif;font-size:1.32rem;font-weight:600;margin-bottom:.2rem;}
.vbx-meanings{margin:.2rem 0 .8rem 0;padding-left:1.3rem;}
.vbx-meanings li{margin:.25rem 0;}
.vbx-pos{display:inline-block;font-size:.82rem;font-weight:600;text-transform:uppercase;letter-spacing:.04em;
padding:.16rem .6rem;border-radius:999px;background:var(--primary-soft);border:1px solid var(--line);margin:.3rem 0 .45rem 0;}
.vbx-meaning-card{border:1px solid var(--line);border-radius:12px;padding:.75rem 1rem;margin:.4rem 0;background:var(--wash);}
.vbx-meaning-card .m-ex{font-style:italic;opacity:.78;margin-top:.25rem;font-size:.94rem;}
.vbx-meaning-card .m-syn{opacity:.8;margin-top:.2rem;font-size:.9rem;}
.vbx-puzzle{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:.5rem 0 1rem 0;}
.vbx-piece{border:1.5px solid var(--local);background:var(--local-soft);border-radius:12px;padding:.45rem .85rem;text-align:center;}
.vbx-piece.aff{border-color:var(--primary);background:var(--primary-soft);}
.vbx-piece b{display:block;font-size:1.05rem;}
.vbx-piece small{display:block;font-size:.8rem;opacity:.78;}
.vbx-svg-box{border:1px solid var(--line);border-radius:16px;padding:.75rem;background:var(--wash);margin:.5rem 0 1rem 0;overflow-x:auto;}
.vbx-svg-box svg{display:block;max-width:100%;height:auto;margin:0 auto;}
@keyframes vbxStripes{0%{background-position:0 0;}100%{background-position:40px 0;}}
.vbx-prog{border:1px solid var(--line);border-radius:14px;padding:.85rem 1.05rem;background:var(--wash);margin:.6rem 0 1rem 0;}
.vbx-prog-top{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:.45rem;gap:12px;}
.vbx-prog-lbl{font-weight:600;font-size:.98rem;}
.vbx-prog-pct{font-family:'Source Serif 4',Georgia,serif;font-weight:700;font-size:1.15rem;color:var(--primary);}
.vbx-prog-track{height:12px;border-radius:999px;background:var(--wash-hi);overflow:hidden;border:1px solid var(--line);}
.vbx-prog-fill{height:100%;border-radius:999px;transition:width .22s ease;
background-image:linear-gradient(45deg,rgba(255,255,255,.22) 25%,transparent 25%,transparent 50%,rgba(255,255,255,.22) 50%,rgba(255,255,255,.22) 75%,transparent 75%,transparent),linear-gradient(90deg,var(--primary),var(--local));
background-size:40px 40px,100% 100%;animation:vbxStripes 1.1s linear infinite;}
.vbx-prog-det{font-size:.86rem;opacity:.75;margin-top:.35rem;}
.vbx-boot{max-width:680px;margin:2.2rem auto;padding:1.8rem 2rem;border:1px solid var(--line);border-top:4px solid var(--primary);
border-radius:20px;background:linear-gradient(145deg,var(--primary-soft) 0%,var(--wash) 60%,var(--local-soft) 100%);}
.vbx-boot-title{font-family:'Source Serif 4',Georgia,serif;font-size:2rem;font-weight:700;margin:0 0 .25rem 0;}
.vbx-boot-sub{opacity:.78;font-size:1.02rem;margin:0 0 1.1rem 0;}
.vbx-boot-steps{display:grid;gap:.55rem;margin-top:.9rem;}
.vbx-boot-step{display:flex;align-items:center;gap:10px;padding:.48rem .75rem;border-radius:10px;
border:1px solid var(--line);background:var(--wash);font-size:.94rem;}
.vbx-boot-step.active{border-color:var(--primary);background:var(--primary-soft);font-weight:600;}
.vbx-boot-step.done{border-color:#1C9C63;background:rgba(28,156,99,.12);}
.vbx-boot-dot{width:10px;height:10px;border-radius:50%;flex:0 0 10px;background:var(--remote);}
.vbx-boot-step.active .vbx-boot-dot{background:var(--primary);box-shadow:0 0 0 4px var(--primary-soft);}
.vbx-boot-step.done .vbx-boot-dot{background:#1C9C63;}
.vbx-guide-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin:.4rem 0 1rem 0;}
.vbx-guide-pill{border:1px solid var(--line);border-radius:12px;padding:.65rem .9rem;background:var(--wash);font-size:.92rem;}
.vbx-guide-pill b{display:block;font-size:.82rem;text-transform:uppercase;letter-spacing:.05em;color:var(--primary);margin-bottom:2px;}
@media (max-width:640px){.vbx-power{grid-template-columns:1fr;}.vbx-tile{min-width:78px;}}
"""


def esc(x) -> str:
    return _html.escape(str(x), quote=True)


def hero(title: str, tagline: str, strip_html: str = "") -> str:
    return f'<div class="vbx-hero"><h1>{esc(title)}</h1><p>{esc(tagline)}</p>{strip_html}</div>'


def kpi_row(items: Sequence[tuple]) -> str:
    """items: (value, label)."""
    cards = "".join(
        f'<div class="vbx-kpi"><div class="kval">{esc(v)}</div><div class="klbl">{esc(lbl)}</div></div>'
        for v, lbl in items
    )
    return f'<div class="vbx-kpi-grid">{cards}</div>'


def feature_cards(items: Sequence[tuple]) -> str:
    """items: (badge, title, desc)."""
    cards = "".join(
        f'<div class="vbx-card"><div class="cicon">{esc(ic)}</div>'
        f'<div class="ctitle">{esc(t)}</div><div class="cdesc">{esc(d)}</div></div>'
        for ic, t, d in items
    )
    return f'<div class="vbx-card-grid">{cards}</div>'


def word_equation(base: str, affix: str, combined: str, syl_parts: Optional[Sequence[str]] = None,
                  stress_idx: Optional[int] = None) -> str:
    """Visual equation: base + -affix = combined (with split syllables and stressed highlight)."""
    pills = ""
    if syl_parts:
        items = []
        for i, s in enumerate(syl_parts, 1):
            hit = (i == stress_idx)
            cls = "vbx-syl-pill hit" if hit else "vbx-syl-pill"
            txt = s.upper() if hit else s
            items.append(f'<span class="{cls}"><span>{esc(txt)}</span><small>syl {i}</small></span>')
        pills = "".join(items)
    return (
        f'<div class="vbx-eq">'
        f'<span class="eq-part">{esc(base)}</span>'
        f'<span class="eq-op">+</span>'
        f'<span class="eq-aff">-{esc(affix)}</span>'
        f'<span class="eq-op">=</span>'
        f'<div class="vbx-eq-res eq-res"><span class="eq-word">{esc(combined)}</span>{pills}</div>'
        f'</div>'
    )


def legend() -> str:
    return ('<div class="vbx-legend">'
            '<span><i style="background:var(--local)"></i>starting word (base)</span>'
            '<span><i style="background:var(--remote)"></i>related word</span>'
            '<span><i style="background:var(--stress)"></i>stressed syllable</span></div>')


def stress_strip(label: str, probs: Dict[int, float], n_syllables: int, top: Optional[int],
                 syllables: Optional[Sequence[str]] = None) -> str:
    """One tile per syllable; shows syllable chunk, probability fill, and winner tag."""
    tiles = []
    for k in range(1, max(1, n_syllables) + 1):
        p = probs.get(k)
        chunk = syllables[k - 1] if (syllables and k - 1 < len(syllables)) else ""
        if p is None:
            syl_html = f'<div class="syl">{esc(chunk)}</div>' if chunk else ""
            tiles.append(f'<div class="vbx-tile dim"><div class="txt">{syl_html}<div class="pct">-</div>'
                         f'<div class="sub">syllable {k}</div></div></div>')
            continue
        cls = "vbx-tile top" if k == top else "vbx-tile"
        tag = '<div class="tag">most likely</div>' if k == top else ""
        syl_disp = chunk.upper() if (chunk and k == top) else chunk
        syl_html = f'<div class="syl">{esc(syl_disp)}</div>' if chunk else ""
        tiles.append(f'<div class="{cls}"><div class="fill" style="height:{p * 100:.0f}%"></div>'
                     f'<div class="txt">{syl_html}<div class="pct">{p:.0%}</div>'
                     f'<div class="sub">syllable {k}</div></div>{tag}</div>')
    return (f'<div class="vbx-strip-wrap"><div class="vbx-strip-label">{esc(label)}</div>'
            f'<div class="vbx-strip">{"".join(tiles)}</div></div>')


def stress_pattern(digits: Sequence[int], label: str = "",
                   syllables: Optional[Sequence[str]] = None) -> str:
    """Tiles for a known pronunciation: 1 = main stress, 2 = secondary, 0 = none."""
    names = {1: "LOUDEST", 2: "medium", 0: "soft"}
    tiles = []
    for k, d in enumerate(digits, 1):
        h = {1: 100, 2: 48, 0: 12}.get(d, 0)
        cls = "vbx-tile top" if d == 1 else "vbx-tile"
        tag = '<div class="tag">stressed</div>' if d == 1 else ""
        chunk = syllables[k - 1] if (syllables and k - 1 < len(syllables)) else ""
        syl_disp = chunk.upper() if (chunk and d == 1) else chunk
        syl_html = f'<div class="syl">{esc(syl_disp)}</div>' if chunk else ""
        pct_or_idx = f"syl {k}" if chunk else str(k)
        tiles.append(f'<div class="{cls}"><div class="fill" style="height:{h}%"></div>'
                     f'<div class="txt">{syl_html}<div class="pct">{pct_or_idx}</div>'
                     f'<div class="sub">{names.get(d, "?")}</div></div>{tag}</div>')
    head = f'<div class="vbx-strip-label">{esc(label)}</div>' if label else ""
    return f'<div class="vbx-strip-wrap">{head}<div class="vbx-strip">{"".join(tiles)}</div></div>'


def stress_wave_svg(digits: Sequence[int], word: str = "",
                    syllables: Optional[Sequence[str]] = None) -> str:
    """Clean SVG rhythm/stress contour diagram with gradient fill and syllable labels."""
    if not digits:
        return ""
    n = len(digits)
    w = max(380, min(780, n * 108 + 90))
    h = 152
    pad_x = 58
    step_x = (w - 2 * pad_x) / max(1, n - 1) if n > 1 else 0
    xs = [w / 2] if n == 1 else [pad_x + i * step_x for i in range(n)]
    ys = [{1: 36, 2: 72, 0: 102}.get(d, 102) for d in digits]

    path_d = f"M {xs[0]:.1f} {ys[0]:.1f}"
    for i in range(1, n):
        cx = (xs[i - 1] + xs[i]) / 2
        path_d += f" C {cx:.1f} {ys[i - 1]:.1f}, {cx:.1f} {ys[i]:.1f}, {xs[i]:.1f} {ys[i]:.1f}"
    area_d = path_d + f" L {xs[-1]:.1f} 116 L {xs[0]:.1f} 116 Z"

    nodes = []
    for i, (x, y, d) in enumerate(zip(xs, ys, digits), 1):
        r = 16 if d == 1 else (12 if d == 2 else 9)
        fill = "#F0A202" if d == 1 else ("#3D63D6" if d == 2 else "#8793AD")
        chunk = syllables[i - 1] if (syllables and i - 1 < len(syllables)) else f"syl {i}"
        lbl = chunk.upper() if d == 1 else chunk
        glow = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="23" fill="rgba(240,162,2,0.22)"/>' if d == 1 else ""
        nodes.append(
            f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x:.1f}" y2="116" stroke="rgba(128,128,128,0.32)" stroke-dasharray="3 3"/>'
            f'{glow}<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"/>'
            f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" fill="#ffffff" font-size="11" font-weight="700">{i}</text>'
            f'<text x="{x:.1f}" y="136" text-anchor="middle" fill="currentColor" opacity="0.9" font-size="13" font-weight="{"700" if d == 1 else "600"}">{esc(lbl)}</text>'
        )
    title = f'<text x="14" y="18" fill="currentColor" opacity="0.72" font-size="12" font-weight="600">Syllable Rhythm Curve — {esc(word)}</text>' if word else ""
    defs = ('<defs><linearGradient id="waveGrad" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#F0A202" stop-opacity="0.28"/>'
            '<stop offset="100%" stop-color="#F0A202" stop-opacity="0.02"/>'
            '</linearGradient></defs>')
    svg = (f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">{defs}{title}'
           f'<path d="{area_d}" fill="url(#waveGrad)"/>'
           f'<path d="{path_d}" fill="none" stroke="#F0A202" stroke-width="3" stroke-linecap="round"/>'
           f'{"".join(nodes)}</svg>')
    return f'<div class="vbx-svg-box">{svg}</div>'


def morpheme_blocks(parts: Sequence[dict], result_word: str = "") -> str:
    """Visual puzzle-piece blocks showing word parts and their meanings."""
    if not parts:
        return ""
    blocks = []
    for i, p in enumerate(parts):
        if i:
            blocks.append('<span style="font-size:1.3rem;opacity:.65;font-weight:700;">+</span>')
        txt = p.get("text", "")
        is_aff = txt.startswith("-") or txt.endswith("-")
        cls = "vbx-piece aff" if is_aff else "vbx-piece"
        meaning = p.get("meaning") or p.get("gloss") or "word part"
        blocks.append(f'<div class="{cls}"><b>{esc(txt)}</b><small>{esc(meaning)}</small></div>')
    if result_word:
        blocks.append('<span style="font-size:1.3rem;opacity:.65;font-weight:700;">=</span>')
        blocks.append(f'<div class="vbx-piece" style="border-color:var(--stress);background:var(--stress-soft);">'
                      f'<b>{esc(result_word)}</b><small>combined word</small></div>')
    return f'<div class="vbx-puzzle">{"".join(blocks)}</div>'


def voting_graph_svg(target_label: str, top_syl: int, voters: Sequence[dict],
                     target_word: str = "", stress_syl_text: str = "") -> str:
    """Crisp, theme-agnostic SVG diagram showing relatives voting on the new word."""
    items = list(voters)[:10]
    n = len(items)
    w = 800
    h = max(250, n * 44 + 64)
    tx, ty = 590, h / 2

    edges, nodes = [], []
    for i, v in enumerate(items):
        y = 38 + i * ((h - 76) / max(1, n - 1)) if n > 1 else h / 2
        x = 135
        is_local = v.get("kind") == "local"
        matches = (v.get("value") == top_syl)
        stroke = "#14A39B" if is_local else ("#F0A202" if matches else "#8793AD")
        sw = max(1.6, min(5.2, 1.5 + float(v.get("weight", 0.6)) * 2.1))
        mx = (x + 100 + tx - 110) / 2
        edges.append(
            f'<path d="M {x + 100} {y:.1f} C {mx:.1f} {y:.1f}, {mx:.1f} {ty:.1f}, {tx - 115} {ty:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-width="{sw:.1f}" opacity="0.72" marker-end="url(#vbxArrow)"/>'
        )
        pill_fill = "rgba(20,163,155,0.2)" if is_local else "rgba(128,128,128,0.14)"
        role = "BASE" if is_local else "COUSIN"
        nodes.append(
            f'<rect x="16" y="{y - 17:.1f}" width="220" height="34" rx="17" fill="{pill_fill}" stroke="{stroke}" stroke-width="1.8"/>'
            f'<text x="30" y="{y + 4:.1f}" fill="currentColor" font-size="13" font-weight="600">{esc(v["word"][:15])}</text>'
            f'<text x="224" y="{y + 4:.1f}" text-anchor="end" fill="{stroke}" font-size="11" font-weight="700">{role} · syl {esc(v.get("value", "?"))}</text>'
        )

    main_title = target_word or target_label
    sub_eq = target_label if target_word and target_word != target_label else ""
    syl_note = f"Syl {top_syl}: {stress_syl_text.upper()}" if stress_syl_text else f"Likely: Syllable {top_syl}"
    target_box = (
        f'<rect x="{tx - 110}" y="{ty - 44:.1f}" width="220" height="88" rx="20" '
        f'fill="rgba(240,162,2,0.22)" stroke="#F0A202" stroke-width="2.5"/>'
        f'<text x="{tx}" y="{ty - 12:.1f}" text-anchor="middle" fill="currentColor" font-size="16" font-weight="700">{esc(main_title[:21])}</text>'
        f'<text x="{tx}" y="{ty + 8:.1f}" text-anchor="middle" fill="currentColor" opacity="0.7" font-size="11.5">{esc(sub_eq[:26])}</text>'
        f'<text x="{tx}" y="{ty + 28:.1f}" text-anchor="middle" fill="#F0A202" font-size="13" font-weight="700">{esc(syl_note)}</text>'
    )
    defs = ('<defs><marker id="vbxArrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            '<path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="rgba(128,128,128,0.6)"/></marker></defs>')
    svg = (f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
           f'{defs}{"".join(edges)}{"".join(nodes)}{target_box}</svg>')
    return f'<div class="vbx-svg-box">{svg}</div>'


def family_hub_svg(center_word: str, relatives: Sequence[str]) -> str:
    """Radial hub diagram connecting a word to its closest family relatives."""
    rels = [r for r in relatives if r != center_word][:10]
    if not rels:
        return ""
    w, h = 680, 320
    cx, cy = w / 2, h / 2
    rx, ry = 235, 118
    lines, nodes = [], []
    orbit = f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="rgba(128,128,128,0.2)" stroke-dasharray="4 4"/>'
    for i, r in enumerate(rels):
        ang = (2 * math.pi * i) / len(rels) - math.pi / 2
        nx = cx + rx * math.cos(ang)
        ny = cy + ry * math.sin(ang)
        lines.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="rgba(128,128,128,0.42)" stroke-width="1.8"/>')
        nodes.append(
            f'<rect x="{nx - 64:.1f}" y="{ny - 15:.1f}" width="128" height="30" rx="15" fill="rgba(61,99,214,0.14)" stroke="#7C89A6" stroke-width="1.5"/>'
            f'<text x="{nx:.1f}" y="{ny + 4:.1f}" text-anchor="middle" fill="currentColor" font-size="12.5" font-weight="600">{esc(r[:15])}</text>'
        )
    hub = (
        f'<rect x="{cx - 80:.1f}" y="{cy - 24:.1f}" width="160" height="48" rx="24" fill="rgba(20,163,155,0.24)" stroke="#14A39B" stroke-width="2.5"/>'
        f'<text x="{cx:.1f}" y="{cy + 5:.1f}" text-anchor="middle" fill="currentColor" font-size="15" font-weight="700">{esc(center_word[:16])}</text>'
    )
    svg = f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">{orbit}{"".join(lines)}{"".join(nodes)}{hub}</svg>'
    return f'<div class="vbx-svg-box">{svg}</div>'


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


def progress_bar(frac: float, label: str, detail: str = "") -> str:
    """Animated real-percentage progress bar (frac in [0, 1])."""
    pct = max(0.0, min(100.0, float(frac) * 100.0))
    det = f'<div class="vbx-prog-det">{esc(detail)}</div>' if detail else ""
    return (
        f'<div class="vbx-prog">'
        f'<div class="vbx-prog-top"><span class="vbx-prog-lbl">{esc(label)}</span>'
        f'<span class="vbx-prog-pct">{pct:.0f}%</span></div>'
        f'<div class="vbx-prog-track"><div class="vbx-prog-fill" style="width:{pct:.1f}%"></div></div>'
        f'{det}</div>'
    )


def loading_screen(frac: float, stage: str, steps: Sequence[tuple], title: str = "WordKin",
                   subtitle: str = "Preparing dictionaries, word families, and pronunciation models...") -> str:
    """Full-canvas interactive loading page with real step progress. steps: (state 'pending'|'active'|'done', text)."""
    rows = "".join(
        f'<div class="vbx-boot-step {esc(st_)}"><span class="vbx-boot-dot"></span><span>{esc(txt)}</span></div>'
        for st_, txt in steps
    )
    bar = progress_bar(frac, stage)
    return (
        f'<div class="vbx-boot">'
        f'<div class="vbx-boot-title">{esc(title)}</div>'
        f'<div class="vbx-boot-sub">{esc(subtitle)}</div>'
        f'{bar}'
        f'<div class="vbx-boot-steps">{rows}</div>'
        f'</div>'
    )


def guide_strip(items: Sequence[tuple]) -> str:
    """Compact 3-step visual guide: (kicker, description)."""
    pills = "".join(f'<div class="vbx-guide-pill"><b>{esc(k)}</b><span>{esc(v)}</span></div>' for k, v in items)
    return f'<div class="vbx-guide-row">{pills}</div>'
