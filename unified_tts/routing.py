PUBLIC_LANGS = ("kpelle", "liberian_english")

VOICE_CHOICES = {
    "kpelle": ("kp_1",),
    "liberian_english": ("le_1", "le_2"),
}

DEFAULT_VOICE = {
    "kpelle": "kp_1",
    "liberian_english": "le_2",
}

# Public language, public voice ID -> model language, G2P mode, UI label.
VOICE_ROUTES = {
    ("kpelle", "kp_1"): ("kpelle", "mixed", "Kpelle voice"),
    ("liberian_english", "le_1"): (
        "kolokwa",
        "transcript",
        "Liberian English 1 (Kolokwa accent)",
    ),
    ("liberian_english", "le_2"): (
        "liberian_english",
        "transcript",
        "Liberian English 2",
    ),
}

VOICE_LABELS = {
    "kpelle": {"kp_1": VOICE_ROUTES[("kpelle", "kp_1")][2]},
    "liberian_english": {
        "le_1": VOICE_ROUTES[("liberian_english", "le_1")][2],
        "le_2": VOICE_ROUTES[("liberian_english", "le_2")][2],
    },
}

MODEL_LANG = {
    "kpelle": "kpelle",
    "liberian_english": "liberian_english",
}

SOURCE_TO_PUBLIC = {
    "kpelle": "kpelle",
    "kolokwa": "liberian_english",
    "liberian_english": "liberian_english",
}


def normalize_public_lang(lang):
    key = str(lang or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key not in PUBLIC_LANGS:
        raise ValueError(f"unsupported demo language: {lang}")
    return key


def _voice_route(public_lang, voice_id=None):
    public_lang = normalize_public_lang(public_lang)
    if voice_id is None:
        voice_id = DEFAULT_VOICE[public_lang]
    if voice_id not in VOICE_CHOICES[public_lang]:
        raise ValueError(f"voice_id {voice_id} is not available for {public_lang}")
    return public_lang, voice_id, VOICE_ROUTES[(public_lang, voice_id)]


def model_lang_for(lang, voice_id=None):
    return _voice_route(lang, voice_id)[2][0]


def voices_for(lang):
    return VOICE_CHOICES[normalize_public_lang(lang)]


def default_voice_for(lang):
    return DEFAULT_VOICE[normalize_public_lang(lang)]


def g2p_mode_for(lang, voice_id=None):
    return _voice_route(lang, voice_id)[2][1]


def public_lang_for_source(lang):
    key = str(lang or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key not in SOURCE_TO_PUBLIC:
        raise ValueError(f"unsupported source language: {lang}")
    return SOURCE_TO_PUBLIC[key]


def public_voice_rows(voice_metadata):
    by_id = {row.get("id"): row for row in voice_metadata}
    rows = []
    for public_lang in PUBLIC_LANGS:
        for voice_id in VOICE_CHOICES[public_lang]:
            source = by_id.get(voice_id, {})
            rows.append(
                {
                    "language": public_lang,
                    "id": voice_id,
                    "label": VOICE_LABELS.get(public_lang, {}).get(voice_id, voice_id),
                    "default": DEFAULT_VOICE[public_lang] == voice_id,
                    "wav": source.get("wav", ""),
                }
            )
    return rows
