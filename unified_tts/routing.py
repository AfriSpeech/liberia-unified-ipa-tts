PUBLIC_LANGS = ("kpelle", "kolokwa", "liberian_english")

MODEL_LANG = {
    "kpelle": "kpelle",
    "kolokwa": "kolokwa",
    "liberian_english": "liberian_english",
}

VOICE_CHOICES = {
    "kpelle": ("kp_2", "kp_1"),
    "kolokwa": ("ko_2", "ko_1"),
    "liberian_english": ("le_1", "le_2"),
}

VOICE_LABELS = {
    "kp_2": "Kpelle voice",
    "kp_1": "Kpelle voice 1",
    "ko_2": "Kolokwa voice",
    "ko_1": "Kolokwa voice 1",
    "le_1": "Liberian English voice",
    "le_2": "Liberian English voice 1",
}

SOURCE_TO_PUBLIC = {
    "kpelle": "kpelle",
    "kolokwa": "kolokwa",
    "liberian_english": "liberian_english",
}


def normalize_public_lang(lang):
    key = str(lang or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key not in MODEL_LANG:
        raise ValueError(f"unsupported demo language: {lang}")
    return key


def model_lang_for(lang):
    return MODEL_LANG[normalize_public_lang(lang)]


def voices_for(lang):
    return VOICE_CHOICES[normalize_public_lang(lang)]


def default_voice_for(lang):
    return voices_for(lang)[0]


def g2p_mode_for(lang):
    public_lang = normalize_public_lang(lang)
    if public_lang == "kpelle":
        return "mixed"
    return "transcript"


def public_lang_for_source(lang):
    key = str(lang or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key not in SOURCE_TO_PUBLIC:
        raise ValueError(f"unsupported source language: {lang}")
    return SOURCE_TO_PUBLIC[key]


def public_voice_rows(voice_metadata):
    by_id = {row.get("id"): row for row in voice_metadata}
    rows = []
    for public_lang in PUBLIC_LANGS:
        for index, voice_id in enumerate(VOICE_CHOICES[public_lang]):
            source = by_id.get(voice_id, {})
            rows.append(
                {
                    "language": public_lang,
                    "id": voice_id,
                    "label": VOICE_LABELS.get(voice_id, voice_id),
                    "default": index == 0,
                    "wav": source.get("wav", ""),
                }
            )
    return rows
