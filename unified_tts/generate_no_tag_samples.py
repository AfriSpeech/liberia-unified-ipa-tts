import html
import json
from collections import defaultdict
from pathlib import Path

import soundfile as sf
import torch

from unified_tts.generate_listening_samples import (
    FRONTEND_CODES,
    convert_text,
    install_g2p_rules,
    load_prompts,
    safe_name,
)
from unified_tts.config import (
    DEFAULT_BASE_CONFIG,
    DEFAULT_CHECKPOINT,
    DEFAULT_TOKENIZER,
)
from unified_tts.tts import UnifiedTTS
from unified_tts.voices import builtin_voice_path

DEFAULT_PROMPTS = Path("training/data/cer_ood_all.jsonl")


def generate(args):
    install_g2p_rules()
    args.out.mkdir(parents=True, exist_ok=True)
    prompts = load_prompts(args.prompts, args.limit_per_lang)
    tts = UnifiedTTS.load(
        checkpoint=args.checkpoint,
        tokenizer=args.tokenizer,
        base_config=args.base_config,
        cfg=args.cfg,
        temperature=args.temperature,
        eos_threshold=args.eos_threshold,
    )
    modes = ["ipa", "universal"] if args.mode == "both" else [args.mode]
    rows = []
    for mode in modes:
        audio_dir = args.out / mode / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        for index, prompt in enumerate(prompts):
            lang = prompt["language"]
            code = FRONTEND_CODES[lang]
            converted = convert_text(prompt["text"], code, mode)
            model_text = converted
            voice_id = {
                "kpelle": "kp_1",
                "kolokwa": "le_1",
                "liberian_english": "le_2",
                "loma": "lo_1",
            }[lang]
            voice = builtin_voice_path(lang, voice_id)
            if voice is None:
                raise RuntimeError(f"missing voice prompt: {voice_id}")
            torch.manual_seed(args.seed + index)
            audio = tts.model.generate_audio(
                tts._state(voice), model_text, max_tokens=250
            )
            wav_path = audio_dir / f"{safe_name(prompt['id'])}_{voice_id}.wav"
            sf.write(
                wav_path,
                audio.detach().cpu().numpy().astype("float32"),
                tts.sample_rate,
            )
            rows.append(
                {
                    "id": prompt["id"],
                    "mode": mode,
                    "language": lang,
                    "voice_id": voice_id,
                    "input_text": prompt["text"],
                    "converted": converted,
                    "model_text": model_text,
                    "wav": str(wav_path),
                    "wav_rel": f"{mode}/audio/{wav_path.name}",
                }
            )
            print(f"{mode} {prompt['id']} {lang}: {model_text}", flush=True)
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["mode"], row["language"])].append(row)
    parts = [
        "<!doctype html>",
        "<html><head><meta charset='utf-8'>",
        "<title>No-code-switch, no lang-tag listening samples</title>",
        "<style>body{font-family:system-ui,sans-serif;margin:24px;color:#17202a;background:#f7f8fa}"
        "h1{font-size:24px}h2{margin-top:28px;font-size:19px}.sub{color:#5c6773;margin-bottom:18px}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px}"
        ".card{background:white;border:1px solid #dde2e8;border-radius:12px;padding:14px}"
        ".meta{font-size:12px;color:#5c6773;margin:6px 0}.text{font-size:13px;line-height:1.45}"
        "code{font-size:12px;word-break:break-word}audio{width:100%;margin-top:8px}</style></head><body>",
        "<h1>No-code-switch, no lang-tag listening samples</h1>",
        "<div class='sub'>Same frontends as listening_nocs but WITHOUT the <lang:...> prefix.</div>",
    ]
    for (mode, lang), items in sorted(grouped.items()):
        parts.append(f"<h2>{html.escape(mode)} · {html.escape(lang)}</h2>")
        parts.append("<div class='grid'>")
        for row in items:
            parts.append("<div class='card'>")
            parts.append(
                f"<div class='meta'>{html.escape(row['id'])} · {html.escape(row['voice_id'])}</div>"
            )
            parts.append(
                f"<div class='text'>Source: {html.escape(row['input_text'])}</div>"
            )
            parts.append(
                f"<div class='text'>Frontend: <code>{html.escape(row['converted'])}</code></div>"
            )
            parts.append(
                f"<div class='text'>Model: <code>{html.escape(row['model_text'])}</code></div>"
            )
            parts.append(
                f"<audio controls preload='none' src='{html.escape(row['wav_rel'])}'></audio>"
            )
            parts.append("</div>")
        parts.append("</div>")
    parts.append("</body></html>")
    (args.out / "index.html").write_text("\n".join(parts), encoding="utf-8")
    meta = {
        "checkpoint": str(args.checkpoint),
        "cfg": args.cfg,
        "temperature": args.temperature,
        "eos_threshold": args.eos_threshold,
        "codeswitch": False,
        "lang_tag": False,
        "modes": modes,
        "samples": rows,
    }
    (args.out / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"done: {len(rows)} samples in {args.out}", flush=True)


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate no-code-switch, no lang-tag samples"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--prompts", type=Path, default=DEFAULT_PROMPTS)
    parser.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT)
    parser.add_argument("--tokenizer", default=DEFAULT_TOKENIZER)
    parser.add_argument("--base-config", default=DEFAULT_BASE_CONFIG)
    parser.add_argument("--mode", choices=["ipa", "universal", "both"], default="both")
    parser.add_argument("--limit-per-lang", type=int, default=0)
    parser.add_argument("--cfg", type=float, default=1.0)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--eos-threshold", type=float, default=-1.0)
    parser.add_argument("--seed", type=int, default=2026)
    generate(parser.parse_args())


if __name__ == "__main__":
    main()
