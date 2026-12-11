import pytest

from unified_tts.routing import (
    PUBLIC_LANGS,
    default_voice_for,
    g2p_mode_for,
    normalize_public_lang,
    public_voice_rows,
    voices_for,
)


def test_public_languages_are_only_working_languages():
    assert PUBLIC_LANGS == ("kpelle", "kolokwa", "liberian_english")


def test_frontend_modes():
    assert g2p_mode_for("kpelle") == "mixed"
    assert g2p_mode_for("kolokwa") == "transcript"
    assert g2p_mode_for("liberian_english") == "transcript"


def test_default_voices():
    assert default_voice_for("kpelle") == "kp_2"
    assert default_voice_for("kolokwa") == "ko_2"
    assert default_voice_for("liberian_english") == "le_1"
    assert voices_for("kpelle") == ("kp_2", "kp_1")


def test_loma_is_rejected():
    with pytest.raises(ValueError, match="unsupported"):
        normalize_public_lang("loma")


def test_public_voice_rows_exposes_six_voices():
    metadata = [
        {"id": voice_id, "wav": f"voice_prompts/{voice_id}.wav"}
        for voice_id in ("kp_2", "kp_1", "ko_2", "ko_1", "le_1", "le_2")
    ]
    rows = public_voice_rows(metadata)
    assert len(rows) == 6
    assert {row["language"] for row in rows} == set(PUBLIC_LANGS)
