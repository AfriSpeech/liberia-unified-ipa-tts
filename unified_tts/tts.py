from pathlib import Path

import soundfile as sf
import torch
import yaml
from pocket_tts import TTSModel
from pocket_tts.utils.utils import download_if_necessary

from .g2p import normalize_lang, phonemize_text
from .guidance import GuidedTTSModel
from .tags import condition_prefix
from .voices import builtin_voice_path

TERMINAL_PUNCTUATION = set(".!?…")


def ensure_terminal_punctuation(text):
    text = text.strip()
    if not text or text[-1] in TERMINAL_PUNCTUATION:
        return text
    return f"{text}."


class UnifiedTTS:
    def __init__(self, model, device, cfg, temperature):
        self.model = model
        self.device = device
        self.cfg = cfg
        self.temperature = temperature
        self.sample_rate = model.sample_rate
        self._states = {}

    @classmethod
    def load(
        cls,
        checkpoint,
        tokenizer,
        base_config,
        device=None,
        cfg=1.0,
        temperature=0.3,
        eos_threshold=None,
    ):
        device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        config_path = Path(download_if_necessary(str(base_config)))
        weights_path = Path(download_if_necessary(str(checkpoint)))
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        config["weights_path"] = str(weights_path)
        config["replace_characters"] = {}
        config["capitalize_first_letter"] = False
        config["flow_lm"]["lookup_table"]["tokenizer"] = "tokenizers"
        config["flow_lm"]["lookup_table"]["tokenizer_path"] = str(tokenizer)
        config["flow_lm"]["lookup_table"]["n_bins"] = 4000
        config_path = weights_path.with_name("unified_inference_config.yaml")
        config_path.write_text(
            yaml.safe_dump(config, sort_keys=False), encoding="utf-8"
        )
        model = TTSModel.load_model(
            config=str(config_path), temp=temperature, eos_threshold=eos_threshold
        ).to(device)
        if cfg != 1.0:
            model = GuidedTTSModel.wrap(model, cfg)
        return cls(model, device, cfg, temperature)

    def phonemize(self, text, lang, style=None, g2p_mode="ipa"):
        lang = normalize_lang(lang)
        clean = ensure_terminal_punctuation(text)
        if g2p_mode == "mixed":
            from .g2p import to_mixed

            model_text = to_mixed(clean, lang)
            frontend = "mixed"
        elif g2p_mode == "transcript":
            model_text = clean
            frontend = "transcript"
        else:
            model_text, frontend = phonemize_text(clean, lang, codeswitch=True)
        prefix = condition_prefix(lang, style)
        return {
            "text": f"{prefix} {model_text}",
            "condition_prefix": prefix,
            "translated_text": None,
            "frontend": frontend,
        }

    def _state(self, voice):
        key = str(voice)
        if key not in self._states:
            self._states[key] = self.model.get_state_for_audio_prompt(voice)
        return self._states[key]

    def generate(
        self,
        text,
        lang,
        voice=None,
        out=None,
        seed=None,
        style=None,
        g2p_mode="ipa",
    ):
        voice = voice or builtin_voice_path(lang)
        if voice is None:
            raise ValueError(f"no built-in voice prompt for language: {lang}")
        model_input = self.phonemize(text, lang, style, g2p_mode=g2p_mode)
        if seed is not None:
            torch.manual_seed(seed)
        audio = self.model.generate_audio(
            self._state(voice), model_input["text"], max_tokens=250
        )
        audio = audio.detach().cpu().numpy().astype("float32")
        result = {**model_input, "audio": audio, "voice": str(voice)}
        if out is not None:
            sf.write(out, audio, self.sample_rate)
            result["wav"] = str(out)
        return result
