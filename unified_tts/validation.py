import re

MAX_TEXT_CHARS = 500
MIN_WORDS = 2

_WORD_RE = re.compile(r"[^\W\d_]+(?:['\u2019\-][^\W\d_]+)*", re.UNICODE)


def word_count(text):
    return len(_WORD_RE.findall(str(text)))


def validate_tts_text(text):
    normalized = " ".join(str(text).split())
    if not normalized:
        raise ValueError("text must not be empty")
    if len(normalized) > MAX_TEXT_CHARS:
        raise ValueError(f"text must be at most {MAX_TEXT_CHARS} characters")
    if word_count(normalized) < MIN_WORDS:
        raise ValueError(
            "text must contain at least two words; single-word synthesis is "
            "disabled because this model is unpredictable on very short inputs"
        )
    return normalized
