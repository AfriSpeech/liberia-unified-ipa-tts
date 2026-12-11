__all__ = ["UnifiedTTS", "Translator", "to_ipa"]


def __getattr__(name):
    if name == "UnifiedTTS":
        from .tts import UnifiedTTS

        return UnifiedTTS
    if name == "Translator":
        from .translator import Translator

        return Translator
    if name == "to_ipa":
        from .g2p import to_ipa

        return to_ipa
    raise AttributeError(name)
