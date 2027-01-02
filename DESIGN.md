---
name: MimicVoice
description: A local voice-cloning sound desk on blue-black or cool grey grounds with a coral accent.
colors:
  bg: "#12141d"
  panel: "#1a1d29"
  raised: "#232736"
  line: "#2d3244"
  wave: "#454c66"
  text: "#eceef5"
  soft: "#9fa6bb"
  accent: "#ff7a5c"
  on-accent: "#1d0f0b"
  bad: "#ff8d8d"
  ok: "#69d3a7"
  bg-light: "#eceef4"
  panel-light: "#fbfbfd"
  raised-light: "#eef0f6"
  line-light: "#d6dae6"
  wave-light: "#b9c0d2"
  hover-light: "#e1e4ed"
  text-light: "#1a1d2b"
  soft-light: "#5b6278"
  accent-light: "#e4553a"
  on-accent-light: "#ffffff"
  bad-light: "#b3261e"
  ok-light: "#1c8a5e"
typography:
  headline:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "1.1rem"
    fontWeight: 650
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 600
  compose:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: "-0.012em"
  action:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.4
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "0.84rem"
    fontWeight: 400
rounded:
  sm: "8px"
  md: "10px"
  lg: "12px"
  xl: "14px"
  card: "16px"
  panel: "20px"
  dialog: "22px"
  pill: "99px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  gutter: "26px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.lg}"
    padding: "10px 24px"
  button-speak:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    typography: "{typography.action}"
    rounded: "{rounded.xl}"
    padding: "11px 26px 12px 22px"
  button-quiet:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.text}"
    rounded: "{rounded.lg}"
    padding: "10px 24px"
  button-tool:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.soft}"
    rounded: "{rounded.pill}"
    padding: "7px 14px 7px 11px"
  button-round:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.text}"
    rounded: "50%"
    size: "42px"
  button-round-active:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
  voice-row:
    textColor: "{colors.soft}"
    rounded: "{rounded.lg}"
    padding: "8px 12px"
    height: "54px"
  voice-row-selected:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.text}"
  input:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.text}"
    rounded: "11px"
    padding: "10px 12px"
  status-chip:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.soft}"
    rounded: "{rounded.pill}"
    padding: "6px 14px"
---

# Design System: MimicVoice

## Overview

**Creative North Star: "The Sound Desk"**

One quiet desk for turning text into a voice. Voices sit on the left, the writing surface and its sound sit in the middle, finished takes sit on the right. The grounds are blue-black in dark and cool grey in light, and coral marks what is chosen, what acts and what is sounding. (The name is derived from the build and has not been separately confirmed by the user.)

The voice is the subject, so shape comes from real sound: thin rounded bars drawn from audio peaks. The one large motion moment is the sound panel under the text, which rises while a voice is made and then plays it. Everything else answers quickly and stays cheap, because the page shares the computer with a heavy model.

**Key Characteristics:**
- Three columns on a wide screen, one column with a docked sound panel on a narrow one.
- Tonal layers separate areas; shadows belong to floating layers only.
- Soft rounded rectangles, pills and circles.
- Five-bar icons that pulse while something is made and sway while it plays.
- Dark and light themes from the same token names; Romanian and English are equal.

## Colors

Cool, low-chroma grounds with a single warm coral accent and two status colors.

### Primary
- **Coral** (`accent`, `accent-light`): the primary action, the chosen voice's bars, playing controls, the played part of the sound, focus rings, carets and trim handles.

### Neutral
- **Ground** (`bg`, `bg-light`): the page.
- **Desk** (`panel`, `panel-light`): the writing panel, dialogs, the menu, the status chip.
- **Raised** (`raised`, `raised-light`): fields, segmented controls, quiet and round buttons on the desk.
- **Line** (`line`, `line-light`): the few borders, the pointer fill inside quiet controls, the unselected part of a trimmed sample.
- **Idle Wave** (`wave`, `wave-light`): unplayed bars in the sound panel and the underline of text links.
- **Text** (`text`, `text-light`) and **Soft Text** (`soft`, `soft-light`): content, then labels, metadata and resting controls.

Row hover and current-row fill use `panel` in dark and `hover-light` in light. Tiles that sit on the ground (the selected voice, controls in the clip list) use `raised` in dark and `panel-light` in light.

### Status
- **Alert** (`bad`, `bad-light`): errors and destructive actions.
- **Ready** (`ok`, `ok-light`): the ready dot in the status chip. Loading and starting use a blinking coral dot.

### Named Rules
**The Coral Means Live Rule.** Coral marks an action, a selection or sound in progress. Large resting surfaces stay neutral.

## Typography

**UI Font:** Segoe UI Variable Text (with Segoe UI, system-ui, sans-serif)

One local family for the whole interface, since the page works offline. Hierarchy comes from size, weight and the soft text color. There is no separate display face.

### Hierarchy
- **Headline** (650, 1.1rem, -0.01em): the product name.
- **Title** (600, 1.05rem, balanced wrap): column and dialog headings.
- **Compose** (400, 1.6rem, 1.4, -0.012em; 1.35rem at 940px and below): the text the voice will say.
- **Action** (700, 1.25rem): the Speak button.
- **Body** (400, 15px, 1.5): everything else.
- **Label** (400, 0.84rem to 0.9rem, soft): field labels, metadata, hints, in sentence case.

Times, percentages and selection lengths use tabular figures.

### Named Rules
**The Biggest Words Are Yours Rule.** The user's own text is the largest type on the page.

## Layout

A full-height app shell (`100dvh`): a header row, then a grid of `216px minmax(0, 1fr) 320px` with a 20px gap and 20px side padding. Each column scrolls on its own. The desk stacks text, suggestion, settings, actions and then the sound panel; its inner gutter is 26px. Speak sits at the right end of the action row. The sound canvas is 112px tall, 76px when the window is 720px tall or less.

- **1260px and below:** columns become `184px / fluid / 272px` with a 14px gap.
- **940px and below:** one column, page scroll, voices as a horizontal strip of 150px cards, Speak full width, the sound panel fixed to the bottom with a 56px canvas, inner gutter 18px.
- **460px and below:** the header wraps and paired dialog fields stack.

## Elevation & Depth

Flat by default. Depth comes from stepping `bg`, `panel` and `raised`.

### Shadow Vocabulary
- **Float** (`0 18px 50px rgb(5 6 12 / .45)` in dark, `0 18px 50px rgb(40 48 80 / .16)` in light): dialogs, the clip menu and the docked sound panel on narrow screens.
- **Dialog backdrop** (`rgb(8 9 15 / .6)`): behind modal dialogs.

### Named Rules
**The Floating Only Rule.** A shadow means the layer floats above the page. Anything that sits in the layout is separated by tone, or by a single `line` border.

## Shapes

Rounded rectangles that grow softer with size: fields and small controls 8px to 11px, buttons and rows 12px to 14px, cards 16px, the desk 20px, dialogs 22px. Tool buttons and the status chip are pills; play and record controls are circles. Bars have fully rounded ends.

Solid 1px borders mark the take group, the menu and the top of the sound panel. A 1.5px dashed border marks a place where something can be added: the add-voice row and the sample drop zone.

## Components

### Buttons
Soft and springy: color flows in from where the pointer enters.
- **Primary:** coral fill, 600 weight, 12px corners, `10px 24px`.
- **Speak:** the larger primary, 14px corners, at least 178px wide so "Working…" fits without a jump, with five bars that sway on hover and pulse while working. Busy state is 0.8 opacity.
- **Quiet:** `raised` fill. **Danger:** `bad` fill with dark text in dark, white in light. **Tool:** pill, `raised`, soft text, 16px icon.
- **Round:** 42px circle (34px in takes and small players); turns coral on hover and while current. Play and pause cross-fade, and a ring expands once when playback starts. A playing clip shows swaying bars until hovered or focused.
- **Icon:** 8px padding, 10px corners, soft until hovered.
- **States:** hover fill only on hover-capable devices; press scales to 0.95, or 0.88 for round and icon buttons; disabled primary and quiet drop to 0.45 opacity; focus is a 2px coral outline offset 2px.

### Voice List
Name on the left, 58px voiceprint on the right, at least 54px tall. Selected rows get the tile fill, full-strength text and coral bars that rise in sequence. Edit and delete replace the voiceprint on hover or keyboard focus; on touch devices they are always shown.

### Sound Panel
The signature. A heading line (voice, text, time, close) above a canvas of 3px bars on a 5px pitch. Voice mode shows the chosen voiceprint in `wave`. Job mode colors the finished share coral and holds the rest at rest height. Clip mode colors the played share and adds a 3px coral cursor; it is a slider by pointer and arrow keys. Bars ease toward new targets and drawing stops once they arrive.

### Five Bars
Five 3px bars, 2px apart, 20px high. Pulse (0.6s, 80ms stagger) means making; sway (1.2s, 150ms stagger) means playing. A waiting line pairs them with words, progress and a cancel link.

### Clip List and Takes
A clip is a row of play button, two-line text with soft metadata, and a more button, 14px corners, no resting fill. Takes of one request share a bordered 16px group, each with "Keep this one". New rows unfold by height and opacity.

### Inputs and Fields
`raised` fill, 10px to 11px corners. Dialog fields and search carry a 1.5px transparent border that turns coral on focus; search rests on `panel`. The composing area has no box. Quality and takes are segmented switches whose thumb slides with a spring.

### Dialogs, Menu, Toast
Dialogs are `panel`, 22px corners, 26px padding, up to 520px wide (380px confirm, 560px pronunciations), scaling from 0.95. The menu is a 14px popover. The toast is an inverted pill-like bar (`text` fill, `bg` words) dropping from the top.

### Status Chip
A pill with an 8px dot and plain words; it wraps for errors and frees memory when pressed while ready.

### Reduced Motion
Movement and scaling stop; color and opacity still report changes, the sound bars jump to their values and the working indicator blinks.

## Do's and Don'ts

### Do:
- **Do** draw waveforms from real audio peaks, and show a flat resting line when there is no sound yet.
- **Do** keep the sound panel as the single large animated waveform of the main view; list voiceprints and five-bar icons stay small.
- **Do** say what the computer is doing in words, with progress, time left and cancel.
- **Do** add every color as a token with both a dark and a light value.
- **Do** keep keyboard access, the coral focus outline and the reduced-motion behavior on every new control.
- **Do** animate transform, opacity and color, on `cubic-bezier(.16, 1, .3, 1)` for entry and `cubic-bezier(.3, 1.3, .5, 1)` for controls.

### Don't:
- **Don't** add decorative waveforms that stand for no sound. The five bars are reserved for making and playing states and the Speak button.
- **Don't** add a second player or a separate progress bar beside the sound panel.
- **Don't** put a shadow on anything that sits in the layout.
- **Don't** load fonts, scripts or assets from outside the app; it must work offline under its own Content-Security-Policy.
- **Don't** invent testimonials or usage numbers.
