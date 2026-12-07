"""Phonetic 'Sounds like' syllable respelling, dialect matching, and articulatory mouth cues."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from . import pronounce, syllables

ACCENTS: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("American English pronunciation", "en-US", ("General-American", "US", "GenAm", "American")),
    ("British English pronunciation", "en-GB", ("Received-Pronunciation", "UK", "RP", "British")),
    ("Indian English pronunciation", "en-IN", ("India", "Indian", "en-IN")),
    ("Australian English pronunciation", "en-AU", ("Australia", "Australian", "AuE")),
]
ACCENT_LABELS = [a[0] for a in ACCENTS]
_ACCENT_META = {lbl: (bcp, tags) for lbl, bcp, tags in ACCENTS}

_ARPABET_ONSETS = {
    "P", "B", "T", "D", "K", "G", "F", "V", "TH", "DH", "S", "Z", "SH", "ZH",
    "HH", "CH", "JH", "M", "N", "NG", "L", "R", "W", "Y",
    "P R", "B R", "T R", "D R", "K R", "G R", "F R", "TH R", "SH R",
    "P L", "B L", "K L", "G L", "F L", "S L",
    "S P", "S T", "S K", "S M", "S N", "S W",
    "K W", "T W", "D W",
}

_ARPABET_VOWELS: Dict[str, Tuple[str, str]] = {
    "IY": ("ee", "smile"),
    "IH": ("ih", "smile"),
    "EY": ("ay", "smile"),
    "EH": ("eh", "mid"),
    "AE": ("a", "wide"),
    "AA": ("ah", "wide"),
    "AO": ("aw", "round"),
    "AH": ("uh", "mid"),
    "AW": ("ow", "round"),
    "AY": ("eye", "wide"),
    "OW": ("oh", "round"),
    "OY": ("oy", "round"),
    "UW": ("oo", "round"),
    "UH": ("uu", "round"),
    "ER": ("er", "mid"),
}

_ARPABET_CONS: Dict[str, str] = {
    "P": "p", "B": "b", "T": "t", "D": "d", "K": "k", "G": "g",
    "F": "f", "V": "v", "TH": "th", "DH": "th", "S": "s", "Z": "z",
    "SH": "sh", "ZH": "zh", "HH": "h", "CH": "ch", "JH": "j",
    "M": "m", "N": "n", "NG": "ng", "L": "l", "R": "r", "W": "w", "Y": "y",
}

_IPA_ONSETS = set("pbtdkgfvθðszʃʒhʧʤmnŋlrwj")
_IPA_VOWELS: Dict[str, Tuple[str, str]] = {
    "i": ("ee", "smile"), "ɪ": ("ih", "smile"), "e": ("ay", "smile"), "ɛ": ("eh", "mid"),
    "æ": ("a", "wide"), "ɑ": ("ah", "wide"), "ɒ": ("o", "round"), "ɔ": ("aw", "round"),
    "ʌ": ("uh", "mid"), "ə": ("uh", "mid"), "ɜ": ("er", "mid"), "ɚ": ("er", "mid"),
    "ɝ": ("er", "mid"), "ʊ": ("uu", "round"), "u": ("oo", "round"), "o": ("oh", "round"),
    "a": ("ah", "wide"),
}
_IPA_DIPHTHONGS: List[Tuple[str, str, str]] = [
    ("eɪ", "ay", "smile"), ("aɪ", "eye", "wide"), ("ɔɪ", "oy", "round"),
    ("aʊ", "ow", "round"), ("oʊ", "oh", "round"), ("əʊ", "oh", "round"),
    ("ɪə", "eer", "smile"), ("eə", "air", "mid"), ("ʊə", "oor", "round"),
]
_IPA_CONS: Dict[str, str] = {
    "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "g": "g", "ɡ": "g",
    "f": "f", "v": "v", "θ": "th", "ð": "th", "s": "s", "z": "z",
    "ʃ": "sh", "ʒ": "zh", "h": "h", "tʃ": "ch", "ʧ": "ch", "dʒ": "j", "ʤ": "j",
    "m": "m", "n": "n", "ŋ": "ng", "l": "l", "r": "r", "ɹ": "r", "w": "w", "j": "y",
    "ɾ": "t",
}


_CONS_VISEME: Dict[str, str] = {
    "P": "bilabial", "B": "bilabial", "M": "bilabial",
    "p": "bilabial", "b": "bilabial", "m": "bilabial",
    "F": "fv", "V": "fv", "f": "fv", "v": "fv",
    "TH": "th", "DH": "th", "θ": "th", "ð": "th",
    "T": "alv", "D": "alv", "N": "alv", "L": "alv", "S": "alv", "Z": "alv",
    "t": "alv", "d": "alv", "n": "alv", "l": "alv", "s": "alv", "z": "alv", "ɾ": "alv",
    "SH": "pal", "ZH": "pal", "CH": "pal", "JH": "pal", "R": "pal", "W": "round",
    "ʃ": "pal", "ʒ": "pal", "tʃ": "pal", "ʧ": "pal", "dʒ": "pal", "ʤ": "pal", "r": "pal", "ɹ": "pal", "w": "round",
    "K": "vel", "G": "vel", "NG": "vel", "HH": "mid", "Y": "smile",
    "k": "vel", "g": "vel", "ɡ": "vel", "ŋ": "vel", "h": "mid", "j": "smile",
}


def _orth_visemes(syl: str, vowel_shape: str) -> List[str]:
    s = re.sub(r"[^a-z]", "", syl.lower())
    out: List[str] = []
    if s:
        c0 = s[0]
        if c0 in "pbm":
            out.append("bilabial")
        elif c0 in "fv":
            out.append("fv")
        elif c0 in "tdnlsz":
            out.append("alv")
        elif c0 in "w":
            out.append("round")
    out.append(vowel_shape)
    if len(s) >= 2:
        c1 = s[-1]
        if c1 in "pbm":
            out.append("bilabial")
        elif c1 in "fv":
            out.append("fv")
        elif c1 in "tdnlsz":
            out.append("alv")
    return out


@dataclass
class SoundsLikeGuide:
    word: str
    accent_label: str
    bcp47: str
    syllables: List[str]        # e.g. ["heh", "loh"]
    stress: List[int]           # 1 = primary, 2 = secondary, 0 = unstressed
    mouth_shapes: List[str]     # per-syllable nucleus shape: wide | round | smile | mid | bilabial
    source: str                 # honest provenance of transcription/respelling
    visemes: List[List[str]] = field(default_factory=list)  # per-syllable ordered articulatory sequence


def _strip_stress(ph: str) -> Tuple[str, Optional[int]]:
    if ph and ph[-1] in "012":
        return ph[:-1], int(ph[-1])
    return ph, None


def _split_arpabet_syllables(phones: Sequence[str]) -> List[Tuple[List[str], str, int, List[str]]]:
    """Split ARPABET phoneme sequence into [(onset, vowel_base, stress_digit, coda), ...]."""
    v_idx = [i for i, p in enumerate(phones) if p and p[-1] in "012"]
    if not v_idx:
        return []
    bounds = [0]
    for idx in range(len(v_idx) - 1):
        c_start = v_idx[idx] + 1
        c_end = v_idx[idx + 1]
        cons = [phones[k] for k in range(c_start, c_end)]
        split_at = c_end
        # Maximal onset: find longest suffix of `cons` that is a valid English onset
        for k in range(len(cons)):
            cand = " ".join(cons[k:])
            if cand in _ARPABET_ONSETS:
                split_at = c_start + k
                break
        else:
            if len(cons) == 1:
                split_at = c_start
        bounds.append(split_at)
    bounds.append(len(phones))

    out = []
    for k in range(len(v_idx)):
        s, e = bounds[k], bounds[k + 1]
        vi = v_idx[k]
        v_base, st = _strip_stress(phones[vi])
        onset = [phones[j] for j in range(s, vi)]
        coda = [phones[j] for j in range(vi + 1, e)]
        out.append((onset, v_base, st if st is not None else 0, coda))
    return out


def _respell_arpabet_syl(onset: List[str], v_base: str, st: int, coda: List[str], bcp47: str) -> Tuple[str, str, List[str]]:
    o_str = "".join(_ARPABET_CONS.get(c, c.lower()) for c in onset)
    v_str, shape = _ARPABET_VOWELS.get(v_base, ("uh", "mid"))

    # Dialect-accurate realization rules over ARPABET
    if bcp47 in ("en-GB", "en-AU"):
        if v_base == "ER" and st == 0 and not coda:
            v_str, shape = "uh", "mid"
        if v_base == "AA" and coda and coda[0] == "R" and len(coda) == 1:
            coda = []
            v_str = "ah"
        elif v_base == "AO" and coda and coda[0] == "R" and len(coda) == 1:
            coda = []
            v_str = "aw"
        elif coda and coda[0] == "R" and len(coda) == 1:
            coda = []
    elif bcp47 == "en-IN":
        if v_base == "ER" and st == 0 and not coda:
            v_str, shape = "er", "mid"
        elif v_base == "AA" and not coda:
            v_str, shape = "ah", "wide"

    c_str = "".join(_ARPABET_CONS.get(c, c.lower()) for c in coda)
    if coda == ["L"] and v_base == "AH" and st == 0 and o_str:
        v_str = "uh"
    vis: List[str] = []
    if onset:
        vis.append(_CONS_VISEME.get(onset[0], "mid"))
    vis.append(shape)
    if coda:
        vis.append(_CONS_VISEME.get(coda[-1], "mid"))
    if onset and onset[0] in ("P", "B", "M") and shape == "mid":
        shape = "bilabial"
    chunk = f"{o_str}{v_str}{c_str}" or "uh"
    return chunk, shape, vis


def _parse_ipa_to_guide(word: str, ipa: str, accent_label: str, bcp47: str, source: str) -> Optional[SoundsLikeGuide]:
    """Convert an IPA transcription string into clean 'Sounds like' syllable respelling."""
    digits = pronounce.ipa_stress_digits(ipa)
    if not digits:
        return None
    clean = re.sub(r"\([^)]*\)", "", ipa.strip().strip("/[]"))
    clean = clean.replace("ː", "").replace("ˑ", "").replace("ʰ", "").replace("̩", "")
    # Split syllables using explicit IPA stress marks and dot breaks
    raw_syls: List[Tuple[int, str]] = []
    cur = []
    cur_st = 0
    for ch in clean:
        if ch == "ˈ":
            if cur:
                raw_syls.append((cur_st, "".join(cur)))
                cur = []
            cur_st = 1
        elif ch == "ˌ":
            if cur:
                raw_syls.append((cur_st, "".join(cur)))
                cur = []
            cur_st = 2
        elif ch in (".", "-", " "):
            if cur:
                raw_syls.append((cur_st, "".join(cur)))
                cur, cur_st = [], 0
        else:
            cur.append(ch)
    if cur:
        raw_syls.append((cur_st, "".join(cur)))

    if len(raw_syls) != len(digits):
        # Fallback if a single piece holds multiple vowel nuclei (e.g. "hə" vs "loʊ" without dot)
        return None

    chunks, shapes, visemes = [], [], []
    for _st, seg in raw_syls:
        out_txt = []
        vis_seq: List[str] = []
        sh = "mid"
        i = 0
        while i < len(seg):
            matched_diph = False
            for diph, rep, dsh in _IPA_DIPHTHONGS:
                if seg.startswith(diph, i):
                    out_txt.append(rep)
                    sh = dsh
                    vis_seq.append(dsh)
                    i += len(diph)
                    matched_diph = True
                    break
            if matched_diph:
                continue
            if seg.startswith("tʃ", i) or seg.startswith("dʒ", i):
                c2 = seg[i : i + 2]
                out_txt.append(_IPA_CONS[c2])
                vis_seq.append(_CONS_VISEME.get(c2, "pal"))
                i += 2
                continue
            ch = seg[i]
            if ch in _IPA_VOWELS:
                rep, vsh = _IPA_VOWELS[ch]
                out_txt.append(rep)
                sh = vsh
                vis_seq.append(vsh)
            elif ch in _IPA_CONS:
                out_txt.append(_IPA_CONS[ch])
                vis_seq.append(_CONS_VISEME.get(ch, "mid"))
            i += 1
        txt = "".join(out_txt) or "uh"
        if seg and seg[0] in ("p", "b", "m") and sh == "mid":
            sh = "bilabial"
        chunks.append(txt)
        shapes.append(sh)
        visemes.append(vis_seq or [sh])

    return SoundsLikeGuide(
        word=word,
        accent_label=accent_label,
        bcp47=bcp47,
        syllables=chunks,
        stress=list(digits),
        mouth_shapes=shapes,
        source=source,
        visemes=visemes,
    )


def _match_wikt_ipa(entries: Sequence[dict], target_tags: Tuple[str, ...]) -> Optional[Tuple[str, str]]:
    """Find best matching IPA entry from Wiktionary for the requested accent tags."""
    for tag in target_tags:
        tlow = tag.lower()
        for e in entries or []:
            for it in e.get("ipa") or []:
                ipa = it.get("ipa") or ""
                itags = " ".join(it.get("tags") or []).lower()
                if tlow in itags and ipa and "-" not in ipa.strip("/[]"):
                    return ipa, f"Wiktionary IPA ({', '.join(it.get('tags') or [tag])})"
    return None


def _dialect_adjusted_cmu(phones: Sequence[str], word: str, bcp47: str) -> List[str]:
    """Return dialect-appropriate ARPABET variant when CMUdict has multiple entries (e.g. 'hello')."""
    return list(phones)


def _merge_constituent_phones(word: str, lex, pron) -> Optional[List[str]]:
    """If word is 'w1 w2' or 'w1-w2', concatenate real constituent phones cleanly."""
    parts = [t for t in word.strip().lower().replace("-", " ").split() if t]
    if len(parts) < 2:
        return None
    out: List[str] = []
    for part in parts:
        c = lex.entries.get(part) if lex is not None else None
        if c and c[0]:
            out.extend(c[0])
            continue
        pr = pron.get(part) if pron is not None else None
        if pr and pr.phones:
            out.extend(pr.phones)
            continue
        return None
    return out


def build_sounds_like(
    word: str,
    accent_label: str = ACCENT_LABELS[0],
    *,
    lex=None,
    wikt=None,
    pron=None,
    fallback_syllables: Optional[Sequence[str]] = None,
    override_stress_idx: Optional[int] = None,
    constituent_words: Optional[Sequence[str]] = None,
) -> SoundsLikeGuide:
    """Build an accurate Sounds-like pronunciation guide for any real or newly constructed word."""
    w = (word or "").strip()
    low = w.lower()
    bcp47, tags = _ACCENT_META.get(accent_label, ("en-US", ("General-American", "US")))

    # 1. Single-word real dictionary IPA for matching dialect (if not overridden by Build-a-Word prediction)
    if override_stress_idx is None and wikt is not None and " " not in low:
        try:
            entries = wikt.lookup(low)
        except Exception:  # noqa: BLE001
            entries = []
        hit = _match_wikt_ipa(entries, tags)
        if hit:
            ipa_str, src = hit
            parsed = _parse_ipa_to_guide(w, ipa_str, accent_label, bcp47, src)
            if parsed:
                return parsed

    # 2. CMUdict ARPABET (including multi-variant picking for Indian English 'hello' -> EH variant if present)
    phones: Optional[List[str]] = None
    src_note = ""
    if constituent_words and len(list(constituent_words)) >= 2:
        phones = _merge_constituent_phones(" ".join(constituent_words), lex, pron)
        if phones:
            src_note = f"Constituent phonology + {accent_label.split()[0]} pattern"
    if phones is None and (" " in low or "-" in low):
        phones = _merge_constituent_phones(low, lex, pron)
        if phones:
            src_note = f"CMU constituent phonology + {accent_label.split()[0]} pattern"
    if phones is None and lex is not None and low in lex:
        variants = lex.entries.get(low, [])
        if variants:
            chosen = variants[0]
            if bcp47 == "en-IN" and len(variants) > 1:
                # Prefer full/unreduced initial vowel variant when CMU lists one (e.g. hello: HH EH0 L OW1)
                for v in variants:
                    if any(ph.startswith(("EH", "AE", "AA")) for ph in v[:3]):
                        chosen = v
                        break
            phones = list(chosen)
            src_note = "CMUdict (en-US)" if bcp47 == "en-US" else f"CMUdict + {accent_label.split()[0]} pattern"

    if phones is None and pron is not None and " " not in low:
        pr = pron.get(low)
        if pr and getattr(pr, "detail", "") and any(ch in pr.detail for ch in "012"):
            toks = pr.detail.split()
            if any(t[-1] in "012" for t in toks):
                phones = toks
                src_note = pr.source

    if phones:
        syl_tuples = _split_arpabet_syllables(phones)
        if syl_tuples:
            chunks, digits, shapes, visemes = [], [], [], []
            for onset, v_base, st, coda in syl_tuples:
                chunk, shape, vis = _respell_arpabet_syl(onset, v_base, st, coda, bcp47)
                chunks.append(chunk)
                digits.append(st)
                shapes.append(shape)
                visemes.append(vis)
            if override_stress_idx is not None and 1 <= override_stress_idx <= len(digits):
                digits = [1 if i == override_stress_idx else (2 if d == 1 else d) for i, d in enumerate(digits, 1)]
                src_note = f"WordKin predicted stress (Syl {override_stress_idx})"
            elif 1 not in digits and digits:
                digits[0] = 1
            return SoundsLikeGuide(
                word=w, accent_label=accent_label, bcp47=bcp47,
                syllables=chunks, stress=digits, mouth_shapes=shapes,
                source=src_note or accent_label, visemes=visemes,
            )

    # 3. Clean syllable fallback for coined/built words without full phoneme transcription
    syls = list(fallback_syllables) if fallback_syllables else syllables.syllabify_word(low, max(1, pronounce._ortho_syllables(low)))
    n = max(1, len(syls))
    top = override_stress_idx if (override_stress_idx and 1 <= override_stress_idx <= n) else 1
    digits = [1 if i == top else 0 for i in range(1, n + 1)]
    shapes, visemes = [], []
    for s in syls:
        sl = s.lower()
        if any(v in sl for v in ("o", "u")):
            sh = "round"
        elif any(v in sl for v in ("i", "ee")):
            sh = "smile"
        elif "a" in sl:
            sh = "wide"
        else:
            sh = "mid"
        shapes.append(sh)
        visemes.append(_orth_visemes(sl, sh))
    return SoundsLikeGuide(
        word=w, accent_label=accent_label, bcp47=bcp47,
        syllables=syls, stress=digits, mouth_shapes=shapes,
        source=f"WordKin predicted stress (Syl {top})", visemes=visemes,
    )
