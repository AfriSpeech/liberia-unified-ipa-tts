import argparse
import json
from pathlib import Path

from .g2p import SUPPORTED_LANGS
from .routing import (
    PUBLIC_LANGS,
    codeswitch_for,
    default_voice_for,
    g2p_lang_for,
    model_lang_for,
    voices_for,
)
from .tts import UnifiedTTS
from .voices import builtin_voice_path

DEFAULT_CHECKPOINT = "hf://AfriSpeech/liberian-unified-ipa-tts/model.safetensors"
DEFAULT_TOKENIZER = "hf://AfriSpeech/liberian-unified-ipa-tts/tokenizer.json"
DEFAULT_BASE_CONFIG = "hf://AfriSpeech/liberian-unified-ipa-tts/config.yaml"


def build_parser():
    parser = argparse.ArgumentParser(description="Unified IPA TTS inference")
    parser.add_argument("--text")
    parser.add_argument("--lang", help="kolokwa, liberian_english, loma, or kpelle")
    parser.add_argument("--public-lang", choices=PUBLIC_LANGS, help="use the public demo routing")
    parser.add_argument("--style", help="kolokwa, liberian_english, loma, or kpelle")
    parser.add_argument("--voice", help="voice prompt path")
    parser.add_argument("--voice-id", help="bundled voice id for --public-lang")
    parser.add_argument("--g2p-lang", help="frontend language, for example loma or kpelle")
    parser.add_argument("--no-codeswitch", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--batch", type=Path, help="JSON list of inference objects")
    parser.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT)
    parser.add_argument("--tokenizer", default=DEFAULT_TOKENIZER)
    parser.add_argument("--base-config", default=DEFAULT_BASE_CONFIG)
    parser.add_argument("--device", default=None)
    parser.add_argument("--cfg", type=float, default=1.0)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--eos-threshold", type=float)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--list-langs", action="store_true")
    return parser


def resolve_request(args, item=None):
    item = item or {}
    public_lang = item.get("public_lang", args.public_lang)
    voice_id = item.get("voice_id", args.voice_id)
    voice = item.get("voice", args.voice)
    g2p_lang = item.get("g2p_lang", args.g2p_lang)
    no_codeswitch = bool(args.no_codeswitch or item.get("no_codeswitch"))
    style = item.get("style", item.get("text_style", args.style))

    if public_lang:
        lang = model_lang_for(public_lang)
        voice_id = voice_id or default_voice_for(public_lang)
        if voice_id not in voices_for(public_lang):
            raise SystemExit(f"voice_id {voice_id} is not available for {public_lang}")
        voice = voice or builtin_voice_path(lang, voice_id)
        g2p_lang = g2p_lang or g2p_lang_for(public_lang, voice_id)
        codeswitch = codeswitch_for(public_lang) and not no_codeswitch
    else:
        lang = item.get("lang", args.lang)
        if not lang:
            raise SystemExit("provide --lang --text, --public-lang --text, or --batch")
        voice = voice or builtin_voice_path(lang)
        codeswitch = not no_codeswitch and bool(item.get("codeswitch", True))

    if voice is None:
        raise SystemExit(f"no voice prompt available for {lang}")
    return lang, voice, style, g2p_lang, codeswitch


def main():
    args = build_parser().parse_args()
    if args.list_langs:
        print("\n".join(sorted(SUPPORTED_LANGS)))
        return
    if not args.batch and not args.text:
        raise SystemExit("provide --text with --lang or --public-lang, or --batch")

    tts = UnifiedTTS.load(
        checkpoint=args.checkpoint,
        tokenizer=args.tokenizer,
        base_config=args.base_config,
        device=args.device,
        cfg=args.cfg,
        temperature=args.temperature,
        eos_threshold=args.eos_threshold,
    )

    if args.batch:
        items = json.loads(args.batch.read_text(encoding="utf-8"))
        for index, item in enumerate(items):
            out = Path(item["out"])
            out.parent.mkdir(parents=True, exist_ok=True)
            lang, voice, style, g2p_lang, codeswitch = resolve_request(args, item)
            result = tts.generate(
                item["text"],
                lang,
                voice,
                out=out,
                seed=args.seed + index,
                style=style or lang,
                g2p_lang=g2p_lang,
                codeswitch=codeswitch,
            )
            print(
                json.dumps(
                    {k: v for k, v in result.items() if k != "audio"},
                    ensure_ascii=False,
                ),
                flush=True,
            )
        return

    if args.out is None:
        raise SystemExit("provide --out")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    lang, voice, style, g2p_lang, codeswitch = resolve_request(args)
    result = tts.generate(
        args.text,
        lang,
        voice,
        out=args.out,
        seed=args.seed,
        style=style or lang,
        g2p_lang=g2p_lang,
        codeswitch=codeswitch,
    )
    print(
        json.dumps(
            {k: v for k, v in result.items() if k != "audio"}, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
