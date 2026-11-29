import gzip
import re
from functools import lru_cache
from pathlib import Path

TEXT_LANGS = {"kolokwa", "liberian_english"}
AFRICA_G2P_CODES = {
    "loma": "lom",
    "kpelle": "xpe",
}
CODE_SWITCH_LANGS = set(AFRICA_G2P_CODES)
T5_LANGS = set()
SUPPORTED_LANGS = TEXT_LANGS | CODE_SWITCH_LANGS

_DATA_DIR = Path(__file__).resolve().parent / "data"
_LEXICON_PATH = _DATA_DIR / "codeswitch_en.tsv.gz"
_PUNCT = re.compile(r"^(\W*)(.*?)(\W*)$", re.DOTALL)
LANG_TAG_RE = re.compile(r"<lang:[a-z_]+>")
_LOOKALIKES = str.maketrans(
    {
        "ͻ": "ɔ",
        "Ͻ": "Ɔ",
        "ԑ": "ɛ",
        "Ԑ": "Ɛ",
        "ε": "ɛ",
        "Ε": "Ɛ",
        "Γ": "Ɣ",
        "γ": "ɣ",
        "ῖ": "ĩ",
    }
)


def normalize_lang(lang):
    key = str(lang).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "english": "liberian_english",
        "liberian": "liberian_english",
        "liberian_english": "liberian_english",
        "lir": "liberian_english",
        "kpe": "kpelle",
        "xpe": "kpelle",
        "kpelle": "kpelle",
        "loi": "loma",
        "lom": "loma",
        "loma": "loma",
        "kolokwa": "kolokwa",
    }
    key = aliases.get(key, key)
    if key not in SUPPORTED_LANGS:
        raise ValueError(f"unsupported language: {lang}")
    return key


def normalize_text(text):
    return " ".join(str(text).strip().split())


def strip_lang_tags(text):
    return normalize_text(LANG_TAG_RE.sub(" ", str(text)))


@lru_cache(maxsize=2)
def _load_codeswitch_lexicon():
    if _LEXICON_PATH.exists():
        lexicon = {}
        with gzip.open(_LEXICON_PATH, "rt", encoding="utf-8") as handle:
            for line in handle:
                parts = line.strip().split("\t")
                if len(parts) >= 2:
                    lexicon[parts[0].lower()] = parts[1]
        return lexicon
    try:
        from africa_g2p.codeswitch import load_codeswitch_dict
    except ImportError:
        return {}
    return {key.lower(): value for key, value in load_codeswitch_dict().items()}


def _africa_g2p(text, lang_code):
    from africa_g2p import g2p as africa_g2p

    return africa_g2p(text, lang=lang_code, output="ipa").strip()


def _convert_codeswitch(text, lang_code, lexicon):
    words = text.split()
    out = []
    index = 0
    while index < len(words):
        matched = False
        for size in (5, 4, 3, 2, 1):
            if index + size > len(words):
                continue
            window = words[index : index + size]
            lead, first_core, _ = _PUNCT.match(window[0]).groups()
            _, last_core, trail = _PUNCT.match(window[-1]).groups()
            if size == 1:
                phrase = first_core.lower()
            else:
                middle = [
                    _PUNCT.match(word).groups()[1].lower() for word in window[1:-1]
                ]
                phrase = " ".join([first_core.lower(), *middle, last_core.lower()])
            if phrase in lexicon:
                out.append(lead + lexicon[phrase] + trail)
                index += size
                matched = True
                break
        if not matched:
            lead, core, trail = _PUNCT.match(words[index]).groups()
            if core:
                out.append(lead + _africa_g2p(core, lang_code) + trail)
            else:
                out.append(words[index])
            index += 1
    return " ".join(out)


def _convert_mixed(text, lang_code, lexicon):
    words = text.split()
    out = []
    index = 0
    while index < len(words):
        matched = False
        for size in (5, 4, 3, 2, 1):
            if index + size > len(words):
                continue
            window = words[index : index + size]
            lead, first_core, _ = _PUNCT.match(window[0]).groups()
            _, last_core, trail = _PUNCT.match(window[-1]).groups()
            if size == 1:
                phrase = first_core.lower()
                original_core = first_core
            else:
                middle_cores = [_PUNCT.match(word).groups()[1] for word in window[1:-1]]
                middle_lower = [c.lower() for c in middle_cores]
                phrase = " ".join(
                    [first_core.lower(), *middle_lower, last_core.lower()]
                )
                original_cores = [first_core] + middle_cores + [last_core]
            if phrase in lexicon:
                if size == 1:
                    out.append(lead + original_core + trail)
                else:
                    reconstructed = lead + " ".join(original_cores) + trail
                    out.append(reconstructed)
                index += size
                matched = True
                break
        if not matched:
            lead, core, trail = _PUNCT.match(words[index]).groups()
            if core:
                out.append(lead + _africa_g2p(core, lang_code) + trail)
            else:
                out.append(words[index])
            index += 1
    return " ".join(out)


def to_mixed(text, lang):
    lang = normalize_lang(lang)
    if lang in TEXT_LANGS:
        raise ValueError(f"{lang} uses transcript text, not mixed frontend")
    clean = strip_lang_tags(text).translate(_LOOKALIKES)
    if not clean:
        return ""
    lexicon = _load_codeswitch_lexicon()
    if lexicon:
        return _convert_mixed(clean, AFRICA_G2P_CODES[lang], lexicon)
    return _africa_g2p(clean, AFRICA_G2P_CODES[lang])


def to_ipa(text, lang, codeswitch=True):
    lang = normalize_lang(lang)
    if lang in TEXT_LANGS:
        raise ValueError(f"{lang} uses transcript text, not africa-g2p")
    clean = strip_lang_tags(text).translate(_LOOKALIKES)
    if not clean:
        return ""
    lang_code = AFRICA_G2P_CODES[lang]
    if codeswitch and lang in CODE_SWITCH_LANGS:
        lexicon = _load_codeswitch_lexicon()
        if lexicon:
            return _convert_codeswitch(clean, lang_code, lexicon)
    return _africa_g2p(clean, lang_code)


def phonemize_text(text, lang, codeswitch=True):
    lang = normalize_lang(lang)
    raw = strip_lang_tags(text)
    frontend = "africa-g2p-codeswitch" if codeswitch else "africa-g2p"
    if not raw:
        return "", "transcript" if lang in TEXT_LANGS else frontend
    if lang in TEXT_LANGS:
        return raw, "transcript"
    return to_ipa(raw, lang, codeswitch=codeswitch), frontend


phonemize_segments = phonemize_text
