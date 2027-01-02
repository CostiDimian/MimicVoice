---
version: 1
slug: "mimicvoice-web-index-html"
primary_target: "mimicvoice/web/index.html"
related_targets: []
---

Scope: the whole MimicVoice page. Mode: operate. Audience: people who installed it from GitHub, often on a modest laptop.
Job: pick a voice, write, hear it, keep the best clip. Constraints: plain HTML/CSS/JS, offline, strict CSP, existing colours, Romanian and English.
Motion source: the user asked for animations like github.com/jamiepine/voicebox, rebuilt without its libraries.

## Direction contract
- **THESIS:** One sound panel under the text is the only waveform on stage: it grows while the voice is made and then plays it. Refuses the separate progress bar plus floating player.
- **OWN-WORLD:** Existing blue-black or cool grey grounds, coral accent, thin rounded bars, a thick coral cursor, five-bar icons that pulse while making and sway while playing.
- **STORY:** Choose a voice, write, press Speak, watch the sound rise, hear it, find it on the right.
- **FIRST VIEWPORT:** Three columns: voices 216px (name and real waveform), a panel with large text, settings, Speak and the sound below, clips 320px on the right. Speak sits bottom right of the writing area.
- **FORM:** seed: none (pinned) "the voices should be on the left in the middle the text with the audion down and on the right takes"; "make the animations similar to this apps"; "A: Voicebox bars".
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
