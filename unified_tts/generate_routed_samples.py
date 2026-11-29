import argparse
import html
import json
import math
import shutil
from collections import defaultdict
from pathlib import Path

from .cli import DEFAULT_BASE_CONFIG, DEFAULT_CHECKPOINT, DEFAULT_TOKENIZER
from .routing import (
    PUBLIC_LANGS,
    codeswitch_for,
    g2p_lang_for,
    model_lang_for,
    public_lang_for_source,
    voices_for,
)
from .tts import UnifiedTTS
from .voices import builtin_voice_path

DEFAULT_STANDARD_PROMPTS = Path("training/data/cer_ood_all.jsonl")
DEFAULT_CODESWITCH_PROMPTS = Path("training/data/cer_ood_codeswitch.jsonl")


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


def load_prompts(path, kind, seen):
    rows = []
    for row in read_jsonl(path):
        source_id = str(row.get("source_id", row.get("id", len(rows) + 1)))
        if source_id in seen:
            source_id = f"{source_id}_{kind}"
        seen.add(source_id)
        rows.append(
            {
                "id": source_id,
                "kind": kind,
                "source_language": str(row.get("language", "")).strip().lower(),
                "text": str(row.get("text", "")).strip(),
                "source": row.get("source", kind),
                "source_id": source_id,
            }
        )
    return rows


def summarize(metadata, cer_rows):
    grouped = defaultdict(list)
    for row in metadata["samples"]:
        grouped[row["language"]].append(row)
    cer_by_id = {row["id"]: row for row in cer_rows}
    result = {"counts": {}, "cer": {}}
    for lang in PUBLIC_LANGS:
        rows = grouped.get(lang, [])
        result["counts"][lang] = len(rows)
        scored = [cer_by_id[row["id"]] for row in rows if row["id"] in cer_by_id]
        if scored:
            edits = sum(row["edits"] for row in scored)
            chars = sum(row["ref_chars"] for row in scored)
            result["cer"][lang] = {
                "count": len(scored),
                "micro_cer": edits / chars if chars else math.nan,
                "macro_cer": sum(row["cer"] for row in scored) / len(scored),
            }
    return result


def write_gallery(out_dir, metadata, cer_rows):
    cer_by_id = {row["id"]: row for row in cer_rows}
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Liberia Unified IPA TTS Samples</title><style>",
        "body{font-family:system-ui,sans-serif;max-width:1040px;margin:2rem auto;padding:0 1rem;line-height:1.5}",
        "section{border:1px solid #ddd;border-radius:12px;padding:1rem 1.25rem;margin-bottom:1.25rem}",
        "h2{margin-top:0;text-transform:capitalize}.item{padding:.75rem 0;border-top:1px solid #eee}",
        ".item:first-of-type{border-top:none}audio{width:100%;margin:.35rem 0}",
        "code{font-size:.92rem;white-space:pre-wrap;word-break:break-word}",
        ".meta{color:#666;font-size:.85rem}.voice{background:#f7f7f7;padding:.75rem;border-radius:8px;margin:.5rem 0}",
        ".sub{color:#555;margin-bottom:2rem}.score{color:#3730a3}</style></head><body>",
        "<h1>Liberia Unified IPA TTS Samples</h1>",
        '<div class="sub">Kolokwa is routed through the Kpelle tag; text is phonemized with Africa G2P as Kpelle for kp_2 and as Loma for lo_1. Loma/Kpelle embedded English uses the Africa TTS code-switch lexicon.</div>',
    ]
    by_lang = defaultdict(list)
    for sample in metadata["samples"]:
        by_lang[sample["language"]].append(sample)
    for lang in PUBLIC_LANGS:
        samples = by_lang.get(lang, [])
        if not samples:
            continue
        parts.append(f"<section><h2>{html.escape(lang)}</h2>")
        voice_paths = {}
        for sample in samples:
            voice_paths.setdefault(sample["voice_id"], sample["voice_rel"])
        for voice_id, voice_rel in voice_paths.items():
            parts.append(
                f'<div class="voice"><strong>{html.escape(voice_id)} voice prompt</strong><audio controls preload="none" src="{html.escape(voice_rel)}"></audio></div>'
            )
        for sample in samples:
            parts.append('<div class="item">')
            parts.append(
                f'<audio controls preload="none" src="{html.escape(sample["wav_rel"])}"></audio>'
            )
            parts.append(
                f"<div><strong>Input:</strong> {html.escape(sample.get('input_text', sample['text']))}</div>"
            )
            parts.append(
                f"<div><strong>Model text:</strong> <code>{html.escape(sample['text'])}</code></div>"
            )
            parts.append(
                f'<div class="meta">{html.escape(sample.get("kind", ""))} · voice: {html.escape(sample["voice_id"])} · {html.escape(str(sample.get("source_id", "")))}</div>'
            )

            cer_row = cer_by_id.get(sample["id"])
            if cer_row:
                parts.append(
                    f'<div class="score"><strong>Recognized:</strong> {html.escape(cer_row["hyp"])} · CER {cer_row["cer"]:.3f}</div>'
                )
            parts.append("</div>")
        parts.append("</section>")
    parts.append("</body></html>")
    (out_dir / "index.html").write_text("\n".join(parts), encoding="utf-8")


def generate(args):
    args.out.mkdir(parents=True, exist_ok=True)
    audio_dir = args.out / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    seen = set()
    rows = []
    rows.extend(load_prompts(args.standard_prompts, "ood", seen))
    rows.extend(load_prompts(args.codeswitch_prompts, "code-switch", seen))

    tts = UnifiedTTS.load(
        checkpoint=args.checkpoint,
        tokenizer=args.tokenizer,
        base_config=args.base_config,
        cfg=args.cfg,
        temperature=args.temperature,
        eos_threshold=args.eos_threshold,
    )
    voice_paths = {}
    for public_lang in PUBLIC_LANGS:
        for voice_id in voices_for(public_lang):
            source = builtin_voice_path(public_lang, voice_id)
            if not source:
                raise RuntimeError(f"missing voice prompt: {voice_id}")
            voice_rel = f"audio/{voice_id}_voice.wav"
            shutil.copyfile(source, audio_dir / f"{voice_id}_voice.wav")
            voice_paths[voice_id] = (source, voice_rel)

    counters = defaultdict(int)
    samples = []
    for index, row in enumerate(rows):
        public_lang = public_lang_for_source(row["source_language"])
        model_lang = model_lang_for(public_lang)
        voice_id = voices_for(public_lang)[
            counters[public_lang] % len(voices_for(public_lang))
        ]
        counters[public_lang] += 1
        voice_path, voice_rel = voice_paths[voice_id]
        g2p_lang = g2p_lang_for(public_lang, voice_id)
        codeswitch = codeswitch_for(public_lang)
        wav_path = audio_dir / f"{safe_name(row['id'])}_{voice_id}.wav"
        result = tts.generate(
            row["text"],
            model_lang,
            voice=voice_path,
            out=wav_path,
            seed=args.seed + index,
            style=model_lang,
            g2p_lang=g2p_lang,
            codeswitch=codeswitch,
        )
        samples.append(
            {
                "id": row["id"],
                "kind": row["kind"],
                "language": public_lang,
                "source_language": row["source_language"],
                "input_text": row["text"],
                "text": result["text"],
                "condition_prefix": result["condition_prefix"],
                "frontend": result["frontend"],
                "g2p_lang": g2p_lang,
                "codeswitch": codeswitch,
                "wav": str(wav_path),
                "wav_rel": f"audio/{wav_path.name}",
                "voice": str(voice_path),
                "voice_rel": voice_rel,
                "voice_id": voice_id,
                "source": row["source"],
                "source_id": row["source_id"],
            }
        )
        print(
            f"{row['id']} -> {public_lang}/{model_lang}/{voice_id}: {result['text']}",
            flush=True,
        )

    metadata = {
        "checkpoint": str(args.checkpoint),
        "cfg": args.cfg,
        "temperature": args.temperature,
        "frontend": "per-sample",
        "standard_prompts": str(args.standard_prompts),
        "codeswitch_prompts": str(args.codeswitch_prompts),
        "samples": samples,
    }
    (args.out / "meta.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_gallery(args.out, metadata, [])
    print(f"done: {len(samples)} samples in {args.out}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--standard-prompts", type=Path, default=DEFAULT_STANDARD_PROMPTS
    )
    parser.add_argument(
        "--codeswitch-prompts", type=Path, default=DEFAULT_CODESWITCH_PROMPTS
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT)
    parser.add_argument("--tokenizer", type=Path, default=DEFAULT_TOKENIZER)
    parser.add_argument("--base-config", default=DEFAULT_BASE_CONFIG)
    parser.add_argument("--cfg", type=float, default=1.0)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--eos-threshold", type=float)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--build-html-only", action="store_true")
    parser.add_argument("--cer-details", type=Path)
    args = parser.parse_args()

    if args.build_html_only:
        metadata = json.loads((args.out / "meta.json").read_text(encoding="utf-8"))
        cer_rows = read_jsonl(args.cer_details) if args.cer_details else []
        write_gallery(args.out, metadata, cer_rows)
        summary = summarize(metadata, cer_rows)
        (args.out / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
        return
    generate(args)


if __name__ == "__main__":
    main()
