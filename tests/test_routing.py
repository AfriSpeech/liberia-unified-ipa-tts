import pytest

from unified_tts.routing import (
    PUBLIC_LANGS,
    default_voice_for,
    g2p_mode_for,
    model_lang_for,
    normalize_public_lang,
    public_voice_rows,
    voices_for,
)


def test_public_languages_are_only_working_languages():
    assert PUBLIC_LANGS == ("kpelle", "liberian_english")


def test_frontend_modes():
    assert g2p_mode_for("kpelle") == "mixed"
    assert g2p_mode_for("liberian_english") == "transcript"
    assert g2p_mode_for("liberian_english", "le_1") == "transcript"
    assert g2p_mode_for("liberian_english", "le_2") == "transcript"


def test_liberian_english_voices_route_to_expected_model_tags():
    assert model_lang_for("liberian_english", "le_1") == "kolokwa"
    assert model_lang_for("liberian_english", "le_2") == "liberian_english"
    assert model_lang_for("kpelle", "kp_1") == "kpelle"
    assert model_lang_for("liberian_english") == "liberian_english"


def test_default_voices():
    assert default_voice_for("kpelle") == "kp_1"
    assert default_voice_for("liberian_english") == "le_2"
    assert voices_for("kpelle") == ("kp_1",)
    assert voices_for("liberian_english") == ("le_1", "le_2")


def test_unsupported_languages_are_rejected():
    for lang in ("kolokwa", "loma"):
        with pytest.raises(ValueError, match="unsupported"):
            normalize_public_lang(lang)


def test_invalid_voice_is_rejected():
    with pytest.raises(ValueError, match="voice_id"):
        model_lang_for("liberian_english", "le_3")


def test_public_voice_rows_exposes_three_voices():
    metadata = [
        {"id": voice_id, "wav": f"voice_prompts/{voice_id}.wav"}
        for voice_id in ("kp_1", "le_1", "le_2")
    ]
    rows = public_voice_rows(metadata)
    assert len(rows) == 3
    assert {row["language"] for row in rows} == set(PUBLIC_LANGS)
    assert {row["id"] for row in rows} == {"kp_1", "le_1", "le_2"}
    assert {row["label"] for row in rows} == {
        "Kpelle voice",
        "Liberian English 1 (Kolokwa accent)",
        "Liberian English 2",
    }
    assert [row["id"] for row in rows if row["default"]] == ["kp_1", "le_2"]
