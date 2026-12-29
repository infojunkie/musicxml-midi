# iReal Pro Blues: Chicago Shuffle (song style tag “Medium Blues”) → MMA: Crossroads comparison

Reference recording: `Blues-Chicago Shuffle.mid` from iReal Pro 2025.10
(480 PPQ, 90 bpm, 13 bars: 12-bar Crossroads + held ending).
MMA render: `crossroads.mma` using `Blues-ChicagoShuffle` / `Blues-ChicagoShuffleEnd`
(480 PPQ, 90 bpm, 13 bars).  MMA's default PPQ is 192; it was temporarily
changed to 480 for this experiment so iReal Pro tick values import 1:1 —
see FIXME §9 in `mma/docs/irealpro-reverse-engineering.md`.

The demo starts bar 1 at tick 480 (one beat of count-in); MMA starts at
tick 0. The comparison converts both to beats and shifts the demo by one
beat.

## Result summary

| Track | Demo notes | MMA notes | Exact matches |
|---|---|---|---|
| Drums | 218 | 218 | **218 / 218 including duration** |
| Bass | 85 | 85 | **85 / 85 including duration** |
| Piano (harmony) | 66 onsets | 25 onsets | 3 onsets identical; mean pitch-class Jaccard 0.55 |
| Harmony (guitar) | 48 onsets | 61 onsets | 9 onsets identical; mean pitch-class Jaccard 0.40 |

“Exact” means same MIDI note number, same velocity, same onset beat
(within 1/48 beat) and same note duration. Both drums and bass
reproduce the demo exactly, including the phrase-ending fills, the
open/closed hi-hat change, the crash, the bass pickup note and the
ending bar. The source patterns specify different note lengths per
position (for example, kick durations 260/160/240 ticks and open-hat
durations 480 ticks); those are encoded in the MMA patterns.

## What was transcribed

From the Swift binary (`BluesChicagoShuffleDrums/Bass/Harmony/…`):

* **Drums:** `p44middle` (closed hi-hat), `44middle` (open hi-hat),
  16th kick/snare fills (bars 4 and 12), crash at the second phrase,
  ending kick 36 + crash 57.
* **Bass:** `4dominant` — R18 root, R1F fifth, R21 (+9, sixth),
  R1F, R22 (+10, flat seventh), R21, plus the engine’s pickup R1F at
  beat 4⅔. Transposed to A this gives A E F# E G F# E, matching the demo
  note-for-note.
* **Harmony:** `p4` variant 0 (two chord-tone groups at beat 1 and
  1⅔) and `harmony2` variant 0.

## Why the chord tracks are not 100%

iReal Pro does not repeat one comping pattern every bar. It keeps
several variants and chooses one per bar (the `savedHarmonyRandomNumber`
/ `savedHarmony2RandomNumber` fields in `MidiGenerator`). The decoded
harmony dictionaries show:

* `p4` has **8 variants** (chord-tone groups at different beats),
* `4` has **8 variants** (including full-chord and arpeggiated versions),
* `harmony2` has **4 variants**.

The demo’s piano alternates between these, e.g. bar 1 uses `p4` v0,
bar 2 uses `p4` v1, bar 5 uses the full-chord `4` pattern, bar 7 uses an
arpeggiated `4` variant. A single MMA `Chord` pattern therefore matches
only the bars that happen to use that variant.

The pitch material is close but not identical: MMA’s `Voicing
Mode=Optimal` chooses its own inversion/register. For A7, the demo’s
`p4` voicing is G3–C#4 (then E4–G4–A4); MMA plays C#4–G4 (then
A4–E4–G4). The pitch classes match; the octave placement of G differs.

The same applies to the guitar/harmony2 track: its sparse single-note
groups are represented by volume-masked chord stabs in MMA.

See `blues-chicago-shuffle-chords.md` for the complete variant
catalogue, the per-bar variant choices, and the inferred `m1..m5`
voicings. In short: the *harmony* is correct (bar-level pitch classes
match the chord in every bar), but iReal Pro generates a fresh voicing
and picks a rhythm variant per bar, while MMA uses one pattern and its
own `Voicing Mode=Optimal`.

## Chart discrepancy

The iReal URL in `ireal-musicxml/test/data/blues50.txt` decodes to:

```
Crossroads (a.k.a. Cross Road Blues)
style field : "Medium Blues"
groove field: "Pop-Rock"
key A, bpm 108
A7 | D7 | A7 | A7 | D7 | D7 | A7 | A7 | E7 | A7 | A7 | A7
```

The bundled demo (and `crossroads.mma`) uses the classic Crossroads
form with **D7 in bar 10**:

```
A7 | D7 | A7 | A7 | D7 | D7 | A7 | A7 | E7 | D7 | A7 | A7 || A7
```

The URL has two separate fields:

* **style** = “Medium Blues” — the chart’s descriptive style label;
  ireal-musicxml writes it as `<words>Medium Blues</words>`.
* **groove** = “Pop-Rock” — the field the parser treats as the saved
  playback groove; ireal-musicxml writes it as
  `<other-play type="groove">Pop-Rock</other-play>`.

Neither field points at Chicago Shuffle, and the iReal Pro binary has no
playback style named Medium Blues. The Chicago Shuffle link comes from
the bundled demo instead: `Resources/Blues-Chicago Shuffle.mid` performs
this Crossroads chart (its track-0 name is “Crossroads (a.k.a. Cross
Road Blues)”), and the same chart is rendered once per Blues pack style.
The groove here was chosen from those demos (Chicago Shuffle, 90 bpm)
for the comparison — not derived from the song’s style/groove fields.

## Reproducing

```bash
# render the song
cd grooves/irealpro
python3 ../../mma/mma.py -f /tmp/crossroads-mma.mid crossroads.mma

# compare against the bundled demo
cd tools
python3 compare_ireal_mma.py \
  "/path/to/iReal Pro.app/Contents/Resources/Blues-Chicago Shuffle.mid" \
  /tmp/crossroads-mma.mid
```

The extraction tool used to decode the style is
`tools/extract_ireal_patterns.py`; the Ghidra helper scripts are in
`tools/ghidra_scripts/`.
