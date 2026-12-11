---
title: Liberia Unified Speech Studio
emoji: 🎙️
colorFrom: blue
colorTo: purple
sdk: static
pinned: true
license: cc-by-nc-4.0
short_description: Bundled TTS frontend for Kpelle and Liberian English
---

# Liberia Unified Speech Studio

Bundled frontend for the public `michsethowusu/liberia-unified-ipa-tts` checkpoint.

The deployment API exposes Kpelle and Liberian English. Liberian English has two baked-in voices:

- `le_1` — **Liberian English 1 (Kolokwa accent)**: routed through the internal `<lang:kolokwa>` tag with transcript text.
- `le_2` — **Liberian English 2**: routed through `<lang:liberian_english>` with transcript text.

There is no separate public `kolokwa` language. Users can supply a custom mono WAV for voice cloning.

Loma is not exposed by the deployment API.

Pre-generated samples: https://huggingface.co/spaces/michsethowusu/liberia-unified-ipa-tts-samples