# iReal Pro styles → MMA: reverse-engineering notes

Target: iReal Pro 2025.10 (macOS), bundle `com.massimobiolcati.irealbookmac`.
Goal: reconstruct each iReal Pro style as an MMA groove, ideally one `.mma` file
per style under `mma/lib/irealpro/`.

This is a simplified overview of what the app actually contains and how a
chord chart is turned into accompaniment. Details we have proven are marked
**[confirmed]**; reasonable inferences are marked **[inferred]**; open
questions are at the end.

---

## 1. Where the styles live

The built-in styles are **not** data files. They are Swift classes compiled
into the main executable (`Contents/MacOS/iReal Pro`). **[confirmed]**

Each style is a family of classes:

```
PlayerStyle subclass        e.g. JazzMediumSwing
    ├── harmonyVar          InstrumentHarmony instance
    ├── bassVar             InstrumentBass instance
    └── drumsVar            InstrumentDrums instance
```

and each instrument has its own style-specific subclass:

```
JazzMediumSwingBass      : InstrumentBass
JazzMediumSwingHarmony   : InstrumentHarmony
JazzMediumSwingHarmony2  : InstrumentHarmony   (optional second harmony)
JazzMediumSwingDrums     : InstrumentDrums
```

The base classes store the pattern tables:

| Class | Fields | Meaning |
|---|---|---|
| `PlayerStyle` | `harmony, harmony2, bass, drums, defaultTempo, isSwing, realDrumsGain, realDrumsLowestTempo` | style metadata + instrument slots |
| `InstrumentHarmony` | `rhythms`, `embellishHarmoniesDefault` | rhythm-name → `[patternString]` |
| `InstrumentBass` | `groups`, `lines` | chord-quality/duration → `[patternString]` |
| `InstrumentDrums` | `cache`, `grooves`, `stop` | time-sig/position → `[patternString]` |

Style-specific instrument classes are mostly *empty* in Swift terms: their
`init()` populates those dictionaries with dictionary literals. **[confirmed]**

There are 561 `iRealPro.*` Swift classes in the 2025.10 binary, covering the
Jazz, Blues, Brazilian, Salsa/Latin, Pop and RnB style packs. **[confirmed]**

### Tempo variants

A display style name does not map 1:1 to a class. A factory
(`FUN_10016fee0` in the x86-64 slice) compares the style name and a tempo and
returns different classes for different tempo bands. Example **[confirmed for
"Jazz-Medium Swing"]**:

```
"Jazz-Medium Swing"
    tempo > 219   → FUN_1000e81a0 class
    140..219      → FUN_1000b0610 class
    100..139      → JazzMediumSwing
```

So one `.mma` file per display style may need several tempo-dependent grooves
or a single representative one.

### Non-style resources

* `Resources/*.mid` — demo songs for the Blues/Brazilian/Salsa packs. These
  are full arrangements (Piano/Harmony/Bass/Drums/Click), **not** the style
  definitions. Useful as ground truth for listening/validation.
  The only song-identifying metadata is the track-0 name: all Blues demos
  are **“Crossroads (a.k.a. Cross Road Blues)”** (some with `v2`/`v3`
  arrangement suffixes); the Brazilian and Salsa demos only say
  `"Brazilian Demos"` / `"Salsa Demos"` — no markers, lyrics or chord text
  are embedded. The app binary contains no demo chart data either, so the
  Brazilian/Salsa demo progressions would have to be inferred from the
  rendered bass/piano tracks if needed.
* `Resources/*.m4a` — “Real Drums” previews/loops.
* `Resources/encrypt_drums.py` + `iRealProDrums2024!` — the drum samples are
  XOR-obfuscated with that key. Not needed for the pattern work.
* `ChordStructures.plist` — chord quality → degree list. Example:
  `maj: 1-3-5`, `^7: 1-3-5-7`, `-7: 1-b3-5-b7`, `7b9: 1-3-b7-b9`.
  This is the voicing vocabulary the harmony engine uses. **[confirmed]**
* `ScalesForChord.plist`, `ScaleStructures.plist` — scale tables for
  solo/scale material, not accompaniment.

---

## 2. The pattern model

All three instruments store dictionaries of the form:

```
[name: String] -> [patternString]
```

The list is a set of **variants**. At playback time the engine picks one
(often at random, with the last-used variant remembered). This is why the
resource previews are named with indices and why drum fills vary.

### 2.1 Harmony (`rhythms`)

Keys are chord-duration categories **[inferred; key set confirmed]**:

```
"0", "1", "151", "251", "2A", "2B", "3A", "3B", "4A", "4B"
```

Reading: the number is the chord duration in beats (`1`, `1.5`, `2.5`, `2`,
`3`, `4`), `A`/`B` are alternative rhythms. `"0"` is the sustained/whole-bar
case. The engine chooses a key from how long the current chord lasts (and
possibly its position in the bar), then picks one of the variants.

Pattern notes use placeholders:

* `m1` … `m5` — chord-tone slots 1..5 (the first five entries of the chord
  quality’s structure from `ChordStructures.plist`, with octave/doubling
  handled by the voicing code).
* `q1` … `q5` — a second 5-note voicing, used in denser rhythms (seen from
  `2B` onward). Most likely the `harmony2`/upper voicing. **[inferred]**

Example, first Salsa `"4A"` variant, decoded note-on times (480 PPQ):

```
t=1     m2       t=240   m4,m5,m3
t=481   m1,m2    t=961   m1,m2
t=1201  m3,m4,m5 ...
```

so a bar of 4/4 comping with chord stabs on the beat and off-beat.

### 2.2 Bass (`groups`, `lines`)

Two dictionaries:

* `groups` — chord-quality families.
  Jazz example (JazzMediumSwingBass) **[confirmed key set]**: `root`, `maj6`,
  `maj7`, `maj7#11`, `min6`, `min7`, `-`, `7b9`, `7sus`, `7susb9`, `h7`,
  `o7`, `add2`, `dom7`, `dom7#5`, `dom7#11`, `dom7alt`, plus one more
  `min7…` key.
* `lines` — duration/quality variants. JazzMediumSwing uses `0`, `4dom7`,
  `4dom7#11`; Salsa uses the more explicit duration scheme below.

Salsa bass keys **[confirmed]**:

```
0
1root   151root  251root  2root  3root  4root
        2root#5  2root5   2rootb5
        3root#5  3root5   3rootb5
        4root#5  4root5   4rootb5
```

Number = chord duration in beats (`151` = 1.5, `251` = 2.5), suffix =
bass-note colour (`root`, `root5`, `root#5`, `rootb5`).

Bass notes are written as `R<hex>`: a **semitone offset relative to the chord
root**, in absolute MIDI pitch numbers. Examples **[confirmed]**:

| token | value | interval |
|---|---|---|
| `R18` | 24 | root |
| `R1E` | 30 | +6 (b5) |
| `R1F` | 31 | +7 (fifth) |
| `R20` | 32 | +8 (#5/b6) |
| `R24` | 36 | +12 (octave) |

At playback the engine adds the chord-root offset and, if needed, raises the
note into the bass register (`bassLowerLimit` in `MidiGenerator`).
Example Salsa `4root`:

```
t=0    R18  duration 480
t=720  R18  duration 180
t=960  R24  duration 360
t=1440 R18
```

### 2.3 Drums (`grooves`)

Keys combine time signature, position and variant **[confirmed]**:

```
<timeSig><position><variant>
timeSig : 44, 34, 24, 78, 58, 38
position: first | middle | last
variant : (none) | A | B
```

Examples: `44first`, `44middle`, `44last`, `34middleA`, `78middleB`,
`38middleA`. `first`/`middle`/`last` refer to the bar’s position in a
section; `last` patterns are fills/transitions. Some styles (e.g. Salsa) have
no `first` key.

Notes are mostly literal MIDI drum-note numbers (19, 20, 35, 44, 71, 74, 95,
117, … in the app’s drum map), plus occasional `m3`/`m4` placeholders for
kit-dependent sounds. The `.mid` demo files use the same note numbers, which
confirms this mapping. **[confirmed]**

Example, Salsa `44middleA` variant 0:

```
t=0      notes 19, 74, 95   velocities 104, 80, 67
t=116    off 19
t=193    off 95
t=235    note 20 (vel 107) ...
```

---

## 3. How a pattern string is encoded

Each pattern is a Swift string literal. Its layout is:

```
[ 32-byte header area, NUL-padded ][ hex byte stream, space-separated ]
                                     ^ often starts mid-token because the
                                       header is a raw 32-character slice
```

Example (`JazzMediumSwingDrums`, `44first`, one variant):

```
 69 80 m3 00 00 m4 00␀␀␀␀␀␀␀␀␀␀␀83 56 99 2C 44 0A 99 23 19 00 47 54 37 89 2C 00 ...
```

The stream parses as standard MIDI:

* delta time as a MIDI variable-length quantity,
* status byte, then 1 or 2 data bytes,
* running status is used heavily.

Resolution is **480 PPQ**: totals decode to 1920 (4/4), 1440 (3/4),
960 (2/4), 1680 (7/8-ish), 1200 (5/8), 720 (3/8), etc. **[confirmed]**

Placeholders occupy byte positions:

| token | type | meaning |
|---|---|---|
| `m1`…`m5` | 2 chars, 1 byte | chord-tone slot (harmony) / kit sound (drums) |
| `q1`…`q5` | 2 chars, 1 byte | second chord voicing (harmony) |
| `RXX` | 3 chars, 1 byte | root-relative note (bass) |

The 32-byte header is the remaining mystery: it contains hex/placeholder text
(e.g. `00 m3 00 00 m4 00 00 m5 00`) plus NUL padding, and is **not** part of
the playable stream we decode. **[inferred]** It may be a wrap-around/
look-back fragment or editor metadata. It can be ignored for a first
conversion.

Many short pattern strings are stored as **suffixes of longer string
literals** (compiler/linker suffix merging; e.g. `1root` and `151root` point
into the middle of other literals). This is a storage detail, not a semantic
one. **[confirmed]**

---

## 4. How a chord progression becomes playback

### 4.0 Decoding `ireal://` / `irealb://` URLs

The project’s own `ireal-musicxml` parser decodes these. For the current
(new) URL format the `=`-separated song fields are:

```
title | composer | (unused) | style | key | transpose | music | groove | bpm | repeats
```

Important: **`style` and `groove` are different fields.** `style` is the
descriptive label shown on the chart (“Medium Blues”, “Slow Blues”, …);
`groove` is the field `ireal-musicxml` names `groove` and emits as
`<other-play type="groove">` (“Pop-Rock”, “Jazz-Medium Swing”, …). In the
generated MusicXML the style becomes `<words>Medium Blues</words>` and
the groove becomes `<other-play type="groove">Pop-Rock</other-play>`.
The `music` field is unscrambled with the `1r34LbKcu7` key and then
parsed as rows of 16 cells.

Example — Crossroads (`blues50.txt`):

```
style  = "Medium Blues"
groove = "Pop-Rock"
key    = A, bpm = 108
chart  = A7 | D7 | A7 | A7 | D7 | D7 | A7 | A7 | E7 | A7 | A7 | A7
```

Neither field identifies Chicago Shuffle, and there is no internal
playback style named “Medium Blues” in the 2025.10 binary. The Chicago
Shuffle link comes from the bundled demos: each
`Resources/Blues-<style>.mid` renders this Crossroads chart (track-0
name “Crossroads (a.k.a. Cross Road Blues)”) in a different Blues pack
style. The comparison used the Chicago Shuffle rendition (90 bpm), a
choice made from those demos — not a mapping decoded from the song
metadata. The bundled demo also uses a different chart from the URL at
bar 10 (D7 instead of A7).

### 4.1 Chart model

iReal Pro sheets are rows of 16 cells. A cell carries a chord and/or barline/
repeat/time-signature annotation; a bar is not a fixed number of cells. The
sequencer expands repeats, endings, D.C./D.S./Fine, and produces a list of
measures like:

```
measure: timeSignature, [ (startBeat, durationBeats, chordRoot, chordQuality, bassNote) ]
```

### 4.2 Per-measure pattern selection

```
for each measure:
  drums:
    key = timeSig + position(first/middle/last)
    pick a variant, apply stop/fill rules
  harmony:
    key = chord duration category (1 / 151 / 251 / 2A|B / 3A|B / 4A|B)
    pick variant
    replace m1..m5 with the chord's voicing tones
    replace q1..q5 with the second voicing
  bass:
    key = chord duration + chord quality (jazz) or
          chord duration + bass colour (salsa)
    pick variant
    replace Rxx by chordRoot + interval, then octave-normalise
```

### 4.3 Pitch material

* Harmony voicings use `ChordStructures.plist` (quality → degree list) plus
  the song key and chord root. The `m1..m5` slots walk that list.
* Drums use the app’s internal drum map (the numbers in the patterns match
  the demo `.mid` files).
* Playback adds humanisation: small timing jitter, velocity randomisation,
  and per-style gain/swing settings.

---

## 5. Proposed MMA mapping

| iReal Pro | MMA representation |
|---|---|
| Style class family | one `.mma` file, with grooves for each time signature and, when needed, tempo feel |
| `InstrumentDrums.grooves` | one `Drum-<tone>` track per distinct MIDI note, `Tone <midiNote>`; pattern = `Position Duration Volume`; sequence = middle/first/last variants |
| `InstrumentHarmony.rhythms` | `Chord` tracks with `Position Duration Volume…`; `Voicing Mode=Optimal`, `Octave`/`Strum`/`Articulate` to approximate register/feel |
| `m1..m5` | MMA chord-note volumes/positions chosen so all 5 chord tones sound (MMA chord patterns take per-note volumes) |
| `q1..q5` | second `Chord` track (e.g. `Chord-Guitar`) at a different octave |
| `InstrumentBass.groups`/`lines` | `Bass` tracks, `Position Duration NoteOffset Volume`; R semitones → MMA scale degrees (`1`, `3`, `5`, `8`, `b5`, `#5`, …) |
| chord duration categories | MMA sequences per bar; the dominant duration (usually the whole bar) chooses the primary pattern |
| humanisation | `Rskip`, `Rvolume`, `Rtime`, `Range`, `Accent`, `Swing` |

Things MMA cannot mirror directly:

* MMA selects a pattern **per bar**, iReal Pro selects by **chord duration
  within the bar**. For bars with 2–4 chords we will choose one pattern per
  bar (the duration-4 or duration-2 variant) and document the approximation.
* MMA voices chords with its own algorithm; iReal Pro’s exact 5-note
  voicings/registers will differ unless we encode register constraints.

---

## 6. What is exact vs approximate

**Can be reproduced exactly (data extracted from the binary):**

* rhythm/timing of every style pattern (480 PPQ MIDI),
* velocities and note durations,
* drum note numbers and drum pattern variants,
* bass lines as root-relative semitone sequences,
* which patterns exist per style, and the selection key vocabulary.

**Approximate (engine behaviour or voicing choices):**

* exact chord voicings/octaves for `m1..m5`/`q1..q5`,
* bass chromatic notes as MMA scale degrees (MMA bass degrees are scale-based),
* iReal Pro’s drum-kit note mapping when rendered by MMA’s GM synth,
* humanisation and fill/stop decisions,
* per-chord pattern switching inside a bar.

**Open questions remaining:**

1. Purpose of the 32-byte header area in every pattern string.
2. Exact meaning/register of `q1..q5` (second voicing vs. harmony2).
3. Exact `m1..m5` → pitch algorithm (`ChordStructures` order is known; the
   octave/duplicate rule is not).
4. Full style-name/tempo → class table (the factory is extractable).
5. Drum kit placeholder mapping for `m3`/`m4`.
6. Repeat/ending/fill/stop state machine.

---

## 7. Artifacts / evidence

* App: `/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/iReal Pro.app`
* Main binary (x86-64 slice analysed): `Contents/MacOS/iReal Pro`
* Ghidra project used for decompilation: `iReal Pro SRE.rep`
* Key Ghidra addresses (x86-64 slice, image base `0x100000000`):
  * `FUN_10016fee0` — style name + tempo factory
  * `FUN_1000e47c0` — `JazzMediumSwing.init` (instruments at +0x48/0x50/0x58)
  * `FUN_1000b56a0` — harmony dictionary initialiser (rhythms)
  * `FUN_1000a0750` — drums dictionary initialiser (grooves)
  * `FUN_100088ef0` / `FUN_10002fd40` / `FUN_100089230` — bass groups/lines
  * `FUN_1000eff80` — `SalsaCubaChaChaCha.init`
  * `FUN_1000c1560` / `FUN_1000abfc0` / `FUN_1000971c0` — Salsa harmony/drums/bass initialisers
  * `FUN_1001841a0` — hex-string → MIDI `Data`
  * `FUN_100168160` — main MIDI generator (`MidiGenerator.swift`)
* Swift metadata sections used: `__swift5_fieldmd`, `__swift5_reflstr`,
  `__swift5_types`; class field names were recovered from the field
  descriptors.

---

## 8. Case study: Crossroads / “Medium Blues” → MMA

Files created:

* `grooves/irealpro/blues-chicago-shuffle.mma` — groove `Blues-ChicagoShuffle`
  (+ `Blues-ChicagoShuffleEnd`), transcribed from the
  `BluesChicagoShuffle` style.
* `grooves/irealpro/crossroads.mma` — 12-bar Crossroads song + ending,
  referencing the groove.
* `grooves/irealpro/docs/tools/extract_ireal_patterns.py` — pattern extractor.
* `grooves/irealpro/docs/tools/compare_ireal_mma.py` — demo-vs-MMA comparator.
* `grooves/irealpro/blues-chicago-shuffle-comparison.md` — full comparison report.
* `grooves/irealpro/blues-chicago-shuffle-chords.md` — chord/variant/voicing analysis.

Result against the bundled `Blues-Chicago Shuffle.mid` (90 bpm, 13 bars,
demo bar 1 at tick 480 / 480 PPQ):

| Track | Demo notes | MMA notes | Exact matches |
|---|---|---|---|
| Drums | 218 | 218 | **218 / 218 including durations** |
| Bass | 85 | 85 | **85 / 85 including durations** |
| Piano/harmony | 66 onsets | 25 onsets | 2 (variant-dependent) |
| Guitar/harmony2 | 48 onsets | 61 onsets | 6 (variant-dependent) |

“Exact” = same note, velocity and onset beat. The drum and bass tracks
therefore reproduce the iReal Pro demo exactly. The chord tracks differ
because iReal Pro randomly selects one of 8 `p4`/`4` comping variants per
bar (and one of 4 harmony2 variants), and because MMA chooses its own
chord voicings/registers.

The demo also revealed that iReal Pro’s engine adds a bass pickup note at
beat 4⅔ of every bar and alternates closed-hat and open-hat drum feels
per phrase — both are encoded in the MMA groove.

For this comparison MMA’s PPQ was temporarily set to 480 (from 192), so
iReal Pro ticks import 1:1; see the FIXME in §9 for the risk and the
robust alternatives.

---

## 9. FIXME / TODO — robustness items

### FIXME: MMA’s PPQ is hard-coded at 192

`MMA/gbl.py` sets `BperQ = 192` and `MMA/notelen.py` derives its whole
note-length table from it at import. iReal Pro patterns are authored at
**480 PPQ**, so any direct copy of iReal Pro tick values (e.g. `320t`,
`160t` in a groove) only lines up if MMA’s PPQ is also 480.

**Temporary experiment:** for the Crossroads/Chicago Shuffle work we
changed `gbl.BperQ` to 480 (and the plectrum fret-noise default from a
hard-coded 192 to `gbl.BperQ`). This makes iReal Pro ticks import 1:1
and removes the ×2.5 scaling. It is **not** a safe global change yet:
existing MMA songs and library grooves assume 192, and hard-coded tick
values elsewhere (and in users’ files) would shift.

**Robust alternatives to evaluate (later):**

1. Make the PPQ configurable without editing the source — e.g.
   `MMA_BPERQ` environment variable or an `MMARC`/`Set` setting —
   defaulting to 192, and derive `Bper128`, `barLen` and the note-length
   table from it after configuration.
2. A plugin that sets `gbl.BperQ` and rebuilds `noteLenTable` /
   `barLen` before pattern parsing, leaving the core default intact.
3. Keep MMA at 192 and express all imported durations in beat-relative
   notation (`3+3`, `3`, `8`, …) instead of MIDI ticks, so grooves are
   PPQ-independent.
4. Post-process generated MIDI: rescale divisions/deltas from 192 to
   480 (×2.5) at export time.
5. Per-project configuration: let `musicxml-midi` request 480 PPQ while
   the MMA library default remains 192.

Related: the `t` durations in `blues-chicago-shuffle.mma` are currently
raw iReal Pro ticks (480 PPQ). If the PPQ experiment is reverted, these
must be converted to beat-relative values or scaled by 0.4.


---

## 10. Machine-readable style catalogue

`grooves/irealpro/docs/irealpro-styles.json` lists every pack and playback
style found in the 2025.10 binary: **7 packs / 100 styles**, with each
style's internal Swift class, Bass/Harmony/Harmony2/Drums subclasses,
display-name provenance, and bundled demo MIDI file where one exists
(Blues/Brazilian/Salsa: 40 files). Pack store product IDs are included
for the three purchasable packs (Blues/Brazilian/Salsa).

Each style also carries its complete `patterns` data, extracted from the
Swift initializer dictionaries:

```
patterns
  harmony.rhythms   : key -> [raw pattern variant strings]
  harmony2.rhythms  : key -> [raw pattern variant strings]
  drums.grooves     : key -> [raw pattern variant strings]
  bass.lines        : key -> [raw pattern variant strings]
  bass.groups       : key -> [chord-quality selector tokens]   (metadata)
```

Totals: **25,545 pattern variants + 6,352 group selectors** (6.5 MB).
Pattern strings use the format documented in §3 (32-byte header/padding,
then space-separated 480-PPQ MIDI hex with `m`/`q`/`R` placeholders).
The file is self-describing via its top-level `patternFormat` field.
There are no unresolved values; the only styles with no explicit
dictionary of their own are two drums classes that delegate to a shared
initializer, and those are resolved through its call tree.

Generation order:

1. `grooves/irealpro/docs/tools/extract_style_catalog.py` — packs/styles,
   classes, display names, demo links.
2. `grooves/irealpro/docs/tools/build_pattern_catalog.py` — enriches the same
   JSON with pattern dictionaries using the Ghidra disassembly in
   `tools/ghidra_scripts/` (`class_refs.tsv`, `instrument_inits.json`,
   `disasm.txt`).

Ten style names are marked `displayNameSource: "derived"` because they
have no visible string in the 2025.10 binary: `JazzProSwingMediumUp`,
`JazzProSwingTwoFour`, `BrazilianChoro`, `BrazilianSambaFunk`,
`BrazilianSambaPop`, and the five `RnBSoul*` styles (the RnB pack name
itself is likewise inferred).
