import json
from functools import lru_cache
from pathlib import Path

from .g2p import normalize_lang

VOICE_DIR = Path(__file__).parent / "voice_prompts"


@lru_cache(maxsize=1)
def builtin_voices():
    path = VOICE_DIR / "voice_prompts.json"
    if not path.exists():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    grouped = {}
    for row in rows:
        grouped.setdefault(normalize_lang(row["language"]), []).append(row)
    return grouped


def builtin_voice_path(lang, voice_id=None):
    grouped = builtin_voices()
    rows = grouped.get(normalize_lang(lang), [])
    if voice_id:
        row = next((r for r in rows if r.get("id") == voice_id), None)
        if row is None:
            row = next(
                (
                    r
                    for group in grouped.values()
                    for r in group
                    if r.get("id") == voice_id
                ),
                None,
            )
    else:
        if not rows:
            return None
        row = next((r for r in rows if r.get("default")), rows[0])
    if not row:
        return None
    wav = VOICE_DIR / str(row.get("file") or Path(str(row.get("wav", ""))).name)
    return wav if wav.exists() else None
