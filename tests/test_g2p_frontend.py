from unified_tts.g2p import phonemize_text


def test_kolokwa_and_liberian_english_use_raw_transcript():
    text = "Let us plant the pepper this evening."
    assert phonemize_text(text, "kolokwa") == (text, "transcript")
    assert phonemize_text(text, "liberian_english") == (text, "transcript")
