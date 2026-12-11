import json
import shutil
from pathlib import Path
from collections import defaultdict

import soundfile as sf
import torch

from .config import DEFAULT_BASE_CONFIG, DEFAULT_CHECKPOINT, DEFAULT_TOKENIZER
from .tags import condition_prefix
from .tts import UnifiedTTS
from .voices import builtin_voice_path
from .g2p import to_mixed, TEXT_LANGS

DEFAULT_PROMPTS = Path("training/data/cer_ood_all.jsonl")
DEFAULT_CODESWITCH = Path("training/data/cer_ood_codeswitch.jsonl")


def install_g2p_rules():
    import africa_g2p

    target = Path(africa_g2p.__file__).resolve().parent / "languages"
    target.mkdir(parents=True, exist_ok=True)
    source_dir = Path(__file__).resolve().parent.parent / "deploy/africa_g2p_rules"
    for source in source_dir.glob("*.json"):
        shutil.copy2(source, target / source.name)


def read_jsonl(path):
    return [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def safe_name(value):
    return "".join(
        char if char.isalnum() or char in "-_" else "_" for char in str(value)
    )


def load_prompts(standard_path, cs_path, limit):
    grouped = defaultdict(list)
    for row in read_jsonl(standard_path):
        lang = str(row.get("language", "")).strip().lower()
        if lang not in ("kpelle", "kolokwa", "liberian_english"):
            continue
        grouped[lang].append(
            {
                "id": str(row.get("source_id", row.get("id", len(grouped[lang]) + 1))),
                "language": lang,
                "text": str(row.get("text", "")).strip(),
                "source": row.get("source", ""),
            }
        )
    if cs_path:
        for row in read_jsonl(cs_path):
            lang = str(row.get("language", "")).strip().lower()
            if lang not in ("kpelle", "kolokwa", "liberian_english"):
                continue
            grouped[lang].append(
                {
                    "id": str(
                        row.get("source_id", row.get("id", len(grouped[lang]) + 1))
                    ),
                    "language": lang,
                    "text": str(row.get("text", "")).strip(),
                    "source": row.get("source", "code-switch"),
                }
            )
    rows = []
    for lang in ("kpelle", "kolokwa", "liberian_english"):
        selected = grouped[lang][:limit] if limit else grouped[lang]
        rows.extend(selected)
    return rows


def frontend_for(text, lang, mode):
    if lang in TEXT_LANGS:
        return text, "transcript"
    if mode == "mixed":
        return to_mixed(text, lang), "mixed"
    raise ValueError(f"unknown mode {mode}")


def generate(args):
    install_g2p_rules()
    args.out.mkdir(parents=True, exist_ok=True)
    prompts = load_prompts(args.standard, args.codeswitch, args.limit_per_lang)
    tts = UnifiedTTS.load(
        checkpoint=args.checkpoint,
        tokenizer=args.tokenizer,
        base_config=args.base_config,
        cfg=args.cfg,
        temperature=args.temperature,
        eos_threshold=args.eos_threshold,
    )
    rows = []
    for index, prompt in enumerate(prompts):
        lang = prompt["language"]
        text = prompt["text"]
        if lang == "kpelle":
            converted, frontend = frontend_for(text, lang, "mixed")
        else:
            converted, frontend = text, "transcript"
        model_text = f"{condition_prefix(lang, lang)} {converted}"
        voice_id = {
            "kpelle": "kp_1",
            "kolokwa": "le_1",
            "liberian_english": "le_2",
        }[lang]
        voice = builtin_voice_path(lang, voice_id)
        if voice is None:
            raise RuntimeError(f"missing voice prompt: {voice_id}")
        torch.manual_seed(args.seed + index)
        audio = tts.model.generate_audio(tts._state(voice), model_text, max_tokens=250)
        wav_path = args.out / "audio" / f"{safe_name(prompt['id'])}_{voice_id}.wav"
        wav_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(
            wav_path, audio.detach().cpu().numpy().astype("float32"), tts.sample_rate
        )
        rows.append(
            {
                "id": prompt["id"],
                "language": lang,
                "voice_id": voice_id,
                "input_text": prompt["text"],
                "converted": converted,
                "model_text": model_text,
                "frontend": frontend,
                "wav": str(wav_path),
                "wav_rel": f"audio/{wav_path.name}",
            }
        )
        print(f"{prompt['id']} {lang}: {model_text}", flush=True)
    metadata = {
        "checkpoint": str(args.checkpoint),
        "cfg": args.cfg,
        "temperature": args.temperature,
        "eos_threshold": args.eos_threshold,
        "codeswitch": False,
        "mixed_english": True,
        "samples": rows,
    }
    (args.out / "meta.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_gallery(args.out, rows)
    print(f"done: {len(rows)} samples in {args.out}", flush=True)


def write_gallery(out_dir, rows):
    import html
    from collections import defaultdict

    grouped = defaultdict(list)
    for row in rows:
        grouped[row["language"]].append(row)
    parts = [
        "<!doctype html>",
        "<html><head><meta charset='utf-8'>",
        "<title>Mixed English orthography + local IPA samples</title>",
        "<style>body{font-family:system-ui,sans-serif;margin:24px;color:#17202a;background:#f7f8fa}"
        "h1{font-size:24px}h2{margin-top:28px;font-size:19px}.sub{color:#5c6773;margin-bottom:18px}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px}"
        ".card{background:white;border:1px solid #dde2e8;border-radius:12px;padding:14px}"
        ".meta{font-size:12px;color:#5c6773;margin:6px 0}.text{font-size:13px;line-height:1.45}"
        "code{font-size:12px;word-break:break-word}audio{width:100%;margin-top:8px}</style></head><body>",
        "<h1>Mixed English orthography + local IPA samples</h1>",
        "<div class='sub'>Kpelle: English words kept as orthography, Kpelle words → IPA (Africa G2P). Kolokwa & Liberian English: raw transcript.</div>",
    ]
    for lang in ("kpelle", "kolokwa", "liberian_english"):
        items = grouped.get(lang, [])
        if not items:
            continue
        parts.append(f"<h2>{html.escape(lang)}</h2>")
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
    (out_dir / "index.html").write_text("\n".join(parts), encoding="utf-8")


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate mixed English orthography + local IPA samples"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--standard", type=Path, default=DEFAULT_PROMPTS)
    parser.add_argument("--codeswitch", type=Path, default=DEFAULT_CODESWITCH)
    parser.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT)
    parser.add_argument("--tokenizer", default=DEFAULT_TOKENIZER)
    parser.add_argument("--base-config", default=DEFAULT_BASE_CONFIG)
    parser.add_argument("--limit-per-lang", type=int, default=0)
    parser.add_argument("--cfg", type=float, default=1.0)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--eos-threshold", type=float, default=-1.0)
    parser.add_argument("--seed", type=int, default=2026)
    generate(parser.parse_args())


if __name__ == "__main__":
    main()
