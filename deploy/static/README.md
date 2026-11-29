---
title: Liberia Unified Speech Studio
emoji: 🎙️
colorFrom: blue
colorTo: purple
sdk: static
pinned: true
license: cc-by-nc-4.0
short_description: Live TTS demo for Loma, Kpelle and Kolokwa
---

# Liberia Unified Speech Studio

Live demo for the private `AfriSpeech/liberia-unified-ipa-tts` 110M checkpoint.

Language options are Loma, Kpelle, and Kolokwa. Loma uses the Loma tag and voices, Kpelle uses the Kpelle tag and voices, and Kolokwa uses the Kpelle tag with the Kpelle default voice plus the Loma voice as the alternate. Kolokwa bypasses the code-switch lexicon: text is phonemized with Africa G2P as Kpelle for `kp_2` and as Loma for `lo_1`. Embedded English in Loma/Kpelle selections still uses the Africa TTS code-switch lexicon.

Pre-generated samples: https://huggingface.co/spaces/AfriSpeech/liberia-unified-ipa-tts-samples
