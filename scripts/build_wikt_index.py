"""Turn the big Kaikki JSONL file into a small searchable SQLite index (run once)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vbx import config  # noqa: E402
from vbx.wiktionary import build_index  # noqa: E402

if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else config.WIKT_JSONL
    try:
        stats = build_index(src, config.WIKT_DB, progress=lambda n: print(f"\r{n:,} lines", end="", flush=True))
    except FileNotFoundError as e:
        sys.exit(f"{e}. Run: python scripts/download_data.py --wiktionary")
    print(f"\nDone: {stats['kept']:,} English entries kept, {stats['bad']} bad lines skipped.")
    print(f"Index written to {config.WIKT_DB}")
