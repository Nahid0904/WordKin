"""Download the CMU Pronouncing Dictionary (small). Optionally the Wiktionary file (huge).

    python scripts/download_data.py              # CMU only
    python scripts/download_data.py --wiktionary # also Kaikki English JSONL (several GB)

If a URL fails, download the file by hand and put it in data/ with the same name.
"""
import argparse
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vbx import config  # noqa: E402

CMU_URL = "https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict"
WIKT_URL = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl"


def fetch(url: str, dest: Path, min_bytes: int) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"Downloading {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "vbx-research-prototype/0.1"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            total, done = int(r.headers.get("Content-Length") or 0), 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if total:
                    print(f"\r  {done / 1e6:.0f} / {total / 1e6:.0f} MB", end="", flush=True)
        print()
    except Exception as e:  # noqa: BLE001
        print(f"  FAILED: {e}\n  Download it manually from {url} and save as {dest}")
        tmp.unlink(missing_ok=True)
        return False
    if tmp.stat().st_size < min_bytes:
        print(f"  File looks too small ({tmp.stat().st_size} bytes); discarded.")
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(dest)
    print(f"  Saved to {dest}")
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiktionary", action="store_true")
    args = ap.parse_args()
    ok = fetch(CMU_URL, config.CMU_PATH, 1_000_000)
    if args.wiktionary:
        ok = fetch(WIKT_URL, config.WIKT_JSONL, 100_000_000) and ok
        print("Next: python scripts/build_wikt_index.py")
    sys.exit(0 if ok else 1)
