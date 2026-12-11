import pytest

from unified_tts.validation import MAX_TEXT_CHARS, validate_tts_text, word_count


def test_accepts_two_words():
    assert validate_tts_text("  The teacher  ") == "The teacher"


def test_accepts_kpelle_text():
    assert word_count("Bɛyɛi dɛŋ ka pɔn kɔw laa.") == 6


def test_rejects_empty_text():
    with pytest.raises(ValueError, match="must not be empty"):
        validate_tts_text("   ")


@pytest.mark.parametrize("text", ["Pepper", "Pepper!", "pɛpɛ.", "Yes?"])
def test_rejects_one_word(text):
    with pytest.raises(ValueError, match="at least two words"):
        validate_tts_text(text)


def test_rejects_long_text():
    with pytest.raises(ValueError, match=str(MAX_TEXT_CHARS)):
        validate_tts_text("word " * (MAX_TEXT_CHARS // 4))
