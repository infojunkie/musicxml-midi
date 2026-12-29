# iReal Pro → MMA

Working root for reverse-engineering **iReal Pro 2025.10 (macOS)** styles
into **MMA** grooves and songs.

**Current direction (2026-11-27):** stop relying on probabilistic or
demo-derived drum plans. Reverse-engineer the actual iReal Pro sequencer
and mirror its pattern-selection logic in code. The mirror will emit a
**per-song `.mma`** with an explicit **per-bar `Sequence`** built from the
selected style's atomic Drum/Chord/Bass patterns. MMA renders the result;
MMA does not choose the sequence. Demos then validate the mirror
**probabilistically**, not as exact templates.

**Start here:**
1. This README for state and layout.
2. [TODO.md](TODO.md) for the current task list and next-session checklist.
3. [sequencer-reverse-engineering-plan.md](sequencer-reverse-engineering-plan.md)
   for the sequencer plan and Phase 0 findings.
4. [sequencer-findings.md](sequencer-findings.md) for the Phase 1
   decompilation: corrected vtable, field map, instrument classes and
   the harmony-key grammar.
5. [function-names.md](function-names.md) for the human names assigned
   to the reverse-engineered functions, globals and jump tables (the
   Ghidra project has been renamed to match).
6. [irealpro-reverse-engineering.md](irealpro-reverse-engineering.md)
   for the pattern format and style architecture.
7. [demo-validation.md](demo-validation.md) and its Brazilian/Salsa
   siblings for the style-groove fidelity baseline.
8. [song-validation.md](song-validation.md) and
   [song-validation-blues.md](song-validation-blues.md) for the
   per-song Crossroads/Blues-demo comparisons.
9. [pattern-prefix-investigation.md](pattern-prefix-investigation.md)
   for the bass-pattern prefix finding (header, not octave data).
10. [bass-register-investigation.md](bass-register-investigation.md) for
    the root/line interaction behind the bass octave.
11. [bass-selector-investigation.md](bass-selector-investigation.md) for
    the bass-selector search (not in the MIDI-export path).
12. [harmony-sequencing-investigation.md](harmony-sequencing-investigation.md)
    for the harmony parameter map and open caller question.
13. [demo-harmony-inference-blues.md](demo-harmony-inference-blues.md),
    [demo-harmony-inference-brazilian.md](demo-harmony-inference-brazilian.md),
    and [demo-harmony-inference-salsa.md](demo-harmony-inference-salsa.md)
    for per-bar harmony-key inference from the demo chord tracks.

---

## Current status

### Done

* Extracted every style's pattern dictionaries into
  [irealpro-styles.json](irealpro-styles.json):
  7 packs, 100 styles, 25,545 pattern variants and 6,352 bass
  chord-quality selectors.
* Decoded the pattern byte streams and key grammar:
  * harmony: duration/position keys (`0`, `1`, `151`, `2`, `3`, `4`,
    `p*`, `tran`, `A/B`);
  * bass: chord-quality selectors (`groups`) and line variants
    (`lines`);
  * drums: `[p|alt]<meter>[alt]<first|middle|last><variant>`.
* Generated **100 interim per-style `.mma` grooves** plus
  `blues-chicago-shuffle.mma` (hand-tuned, exact against the demo) and
  `crossroads.mma`. All render through MMA.
* Built a demo-validation harness and reports:
  * Blues drums, bass and chords;
  * Brazilian/Salsa drums;
  * 40/100 styles have a bundled MIDI demo.
* Located the likely sequencer in the app: **`MidiGenerator`**, with
  `savedBass/Harmony/Harmony2/DrumsRandomNumber` fields, `previousBar`,
  `previousChordName`, subdivision flags, `drumBreak`, and
  `isFirstMeasureAfterDrumBreak`.
* Phase 1 (2026-11-27): corrected the `MidiGenerator` vtable to 142
  slots / **11 real methods**, mapped all 40 fields and their offsets,
  parsed the instrument classes, and recovered the harmony-key grammar
  from `MidiGenerator_selectHarmonyRhythm`:
  `[p]<duration>[A|B][n][tran]` (43 distinct keys across 100 styles).
  Drum selection is `selectDrumGroove`:
  `[p]<meter>[alt]<first|middle|last|stop>[A|B]` (79 distinct keys).
  Bass lines use `[p]<duration><group>[A|B]` (388 distinct keys,
  3,407 entries; grammar validated, app selector still unidentified).
  A prototype selector and audits live in
  [tools/ireal_sequencer.py](tools/ireal_sequencer.py); the per-song
  `.mma` emitter is
  [tools/emit_song_mma.py](tools/emit_song_mma.py); it now emits
  separate Harmony and Harmony2 sequences, with provisional per-style
  pre-style windows in `tools/pre_style_windows.json`. Details:
  [sequencer-findings.md](sequencer-findings.md).
* Per-song Crossroads baseline (2026-11-28): generated and rendered
  through MMA; drum F1 0.75–0.84 across seeds, bass onset F1 0.917,
  chord onset F1 0.52–0.69. See
  [song-validation.md](song-validation.md).
* Harmony-key demo inference (2026-11-28): **22/24** Blues style-track
  rows match the prototype exactly after applying provisional pre-style
  windows; A/B alternates per bar and Harmony2 is emitted as a separate
  track. Nola harmony2 remains low-confidence. See
  [demo-harmony-inference-blues.md](demo-harmony-inference-blues.md).

### Interim generated grooves

The `.mma` files in the parent folder are **interim**:

* Drums: all usable 4/4 variants are defined as atomic patterns; 40
  styles use demo-derived per-bar plans (`tools/demo_drum_plans.json`),
  the rest use a generic 8-bar plan.
* Bass: one representative 4-beat line per style (usually `4root`).
* Chords: one harmony rhythm variant per style; MMA chooses voicings.
* All files are 4/4; tempo comes from demos/previews or defaults to 120.

These are useful as reference material and as a fidelity baseline, but
they are **not** the target architecture. The target is a sequencer
mirror that reads a chart and emits a per-song `.mma`.

### Demo-validation baseline (interim)

Drums after applying demo-derived plans:

| Pack | Styles | Generic F1 | With demo plans | Plan match |
|---|---:|---:|---:|---:|
| Blues | 12 | 0.826 | 0.977 | 1.00 |
| Brazilian | 11 | 0.623 | 0.959 | 1.00 |
| Salsa | 17 | 0.565 | 0.989 | 1.00 |

Blues bass/chords: bass onset F1 **0.798** but exact-pitch F1
**0.318**; Piano chord onset F1 **0.762** / PC Jaccard **0.855**,
Harmony **0.755** / **0.710**.

**These scores are in-sample.** The plans were derived from the same
demos they are scored against. They measure transcription fidelity, not
generalisation, and they are not the mirror's validation target.

---

## Sequencer reverse-engineering (Phase 0 findings)

Read in the Ghidra decompiler; coordinates are for the x86-64 program
`x86-64-cpu0x3` in project `iReal Pro SRE/Contents/MacOS/iReal Pro`.

### `MidiGenerator` is the sequencer state

* Class object: `0x1008c1810`
* Reflection field list: `0x1007aed40`
* Descriptor: `0x1007561e0`
* Vtable: `0x1008c19a0`..`0x1008c1e10`, 142 slots, **11 real methods**
  (slot numbers include inherited slots; see
  [sequencer-findings.md](sequencer-findings.md))

Fields include:

* `previousChordName`, `previousBar`
* `savedBassRandomNumber`
* `savedHarmonyRandomNumber`
* `savedHarmony2RandomNumber`
* `savedDrumsRandomNumber`
* `fiveFourSubdivision`, `fiveEightSubdivision`,
  `sevenFourSubdivision`, `sevenEightSubdivision`
* `drumBreak`, `isFirstMeasureAfterDrumBreak`

### Random selection path

* Core generation/selection method: `MidiGenerator_selectHarmonyRhythm` @ `0x100168160`
* Random helper: `randomIndex` @ `0x1001734c0`
* `MidiGenerator_resetSequencerState` resets saved random fields at
  `+0x110/+0x118`, `+0x120/+0x128`, `+0x130/+0x138` and
  `+0x188/+0x190`.
* `MidiGenerator_selectHarmonyRhythm` uses those fields, calls `randomIndex` and Swift's
  random runtime, compares style strings such as `"Latin/Swing"` and
  `"Bossa/Swing"`, handles `"tran"` transitions, and selects A/B
  variants using random index parity in some branches.
* `randomIndex` checks the environment variable **`TEST_MODE`** and
  returns index 0 when set; otherwise it uses Swift's random helper.

### Harmony key grammar (Phase 1)

`MidiGenerator_selectHarmonyRhythm` builds a rhythm key and looks it up in
`InstrumentHarmony.rhythms`:

```
[ "p" ] <duration> [ "A" | "B" ] [ "n" ] [ "tran" ]
```

* `p` = **pre-style** family (not a generic prefix).
* duration ∈ `0`, `1`, `151`, `152`, `2`, `3`, `4`
  (`151`/`152` are 1.5-beat variants).
* `A`/`B` = two-bar phrase alternatives for durations 2–4.
* `n` = normal/embellishment variants used by seven `RnBSoul*` styles.
* `tran` = transition variants; `JazzBossaSwing` and
  `JazzLatinSwing` contain only `p<duration>tran`.

That yields 43 distinct keys across the 100 styles. The style's own key
set is the safest guide to which families exist. See
[sequencer-findings.md](sequencer-findings.md) for the full field map,
instrument classes and selection algorithm.

### What is not the sequencer

* **`DrumSequencer`** (`_TtC8iRealPro13DrumSequencer`): strings such as
  "Generating region", "Splitting first region ... bars into smaller",
  "bars per region"; async region scheduling. Looks like drum/audio
  region handling, not pattern selection.
* **`DrumTrack`**: file/PCM/audio handling.
* **`InstrumentDrums` / `InstrumentHarmony` / `InstrumentBass`**: hold
  pattern dictionaries and lookup/fallback methods. For example
  `InstrumentDrums_lookupGroove` returns the array for a key from the
  `grooves`/cache dictionaries; `MidiGenerator` does the selection.

The full plan, vtable method addresses and open questions are in
[sequencer-reverse-engineering-plan.md](sequencer-reverse-engineering-plan.md).

---

## Repository layout

```
grooves/irealpro/
├── *.mma                     # 102 grooves/songs; root has NO docs
└── docs/
    ├── README.md             # this file
    ├── TODO.md               # current tasks and next-session checklist
    ├── sequencer-reverse-engineering-plan.md
    ├── sequencer-findings.md
    ├── function-names.md
    ├── irealpro-reverse-engineering.md
    ├── irealpro-styles.json
    ├── demo-validation*.md
    ├── song-validation.md
    ├── song-validation-blues.md
    ├── pattern-prefix-investigation.md
    ├── bass-register-investigation.md
    ├── bass-selector-investigation.md
    ├── harmony-sequencing-investigation.md
    ├── demo-harmony-inference-blues.md
    ├── demo-harmony-inference-brazilian.md
    ├── demo-harmony-inference-salsa.md
    ├── blues-chicago-shuffle-*.md
    └── tools/
        ├── extract_ireal_patterns.py
        ├── extract_style_catalog.py
        ├── build_pattern_catalog.py
        ├── generate_mma_grooves.py
        ├── validate_mma_grooves.py
        ├── validate_against_demos.py
        ├── validate_song_mma.py
        ├── validate_song_suite.py
        ├── infer_demo_harmony_keys.py
        ├── ireal_sequencer.py
        ├── emit_song_mma.py
        ├── swift_class_dump.py
        ├── function_names.tsv
        ├── data_names.tsv
        ├── pre_style_windows.json
        ├── compare_ireal_mma.py
        ├── analyze_chords.py
        ├── asmparse.py
        ├── demo_drum_plans.json
        ├── demo_validation*.json
        ├── ghidra_scripts/
        └── analysis artifacts (disasm, decomp, class refs, ...)
```

The app binary is at:

```
/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/iReal Pro.app
```

The Ghidra project is:

```
/home/kratib/src/music/irealpro-sre
project: iReal Pro SRE/Contents/MacOS/iReal Pro
program: x86-64-cpu0x3
```

---

## Commands

Run from `docs/tools`:

```bash
# regenerate interim grooves (preserves hand-tuned Chicago)
python3 generate_mma_grooves.py --force

# render all grooves through MMA
python3 validate_mma_grooves.py

# demo validation (interim baseline)
python3 validate_against_demos.py --pack Blues --min-f1 0.95
python3 validate_against_demos.py --pack Brazilian --min-f1 0.90
python3 validate_against_demos.py --pack Salsa --min-f1 0.95

# Phase 1 prototype: harmony-key grammar audit and sample trace
python3 ireal_sequencer.py --audit
python3 ireal_sequencer.py --coverage
python3 ireal_sequencer.py --drum-audit
python3 ireal_sequencer.py --bass-audit
python3 ireal_sequencer.py --style BluesShout --bars 16 --seed 1
python3 ireal_sequencer.py --style BluesShout --drums --bars 8
python3 ireal_sequencer.py --style BluesShout --bass --bars 8
python3 ireal_sequencer.py --style BluesShout \
  --chart ../../crossroads.mma --bars 12 --json plan.json
python3 ireal_sequencer.py --style JazzBossaSwing --pre --tran --bars 8

# emit a self-contained per-song .mma from the plan
python3 emit_song_mma.py --style BluesShout \
  --chart ../../crossroads.mma --bars 12 --out /tmp/crossroads-shout.mma
python3 /home/kratib/src/infojunkie/musicxml-midi/mma/mma.py \
  -f /tmp/crossroads-shout.mid /tmp/crossroads-shout.mma

# generate + render + compare a per-song .mma with a demo
python3 validate_song_mma.py --style BluesChicagoShuffle \
  --chart ../../crossroads.mma --bars 12 --tempo 90 --key A \
  --demo "/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/iReal Pro.app/Contents/Resources/Blues-Chicago Shuffle.mid"

# run the whole Blues demo pack
python3 validate_song_suite.py --pack Blues --seed 1 \
  --out ../song-validation-blues.md

# infer the actual harmony key per bar from the demo chord tracks
python3 infer_demo_harmony_keys.py --pack Blues \
  --out ../demo-harmony-inference-blues.md
python3 infer_demo_harmony_keys.py --pack Brazilian \
  --expected-duration 4 --out ../demo-harmony-inference-brazilian.md
python3 infer_demo_harmony_keys.py --pack Salsa \
  --expected-duration 4 --out ../demo-harmony-inference-salsa.md
```

Ghidra batch examples:

```bash
GHIDRA=/opt/ghidra_12.0.3_PUBLIC
SRE=/home/kratib/src/music/irealpro-sre
PROJ='iReal Pro SRE/Contents/MacOS/iReal Pro'
PROG=x86-64-cpu0x3
SCRIPTS="$PWD/ghidra_scripts"

$GHIDRA/support/analyzeHeadless "$SRE" "$PROJ" -process "$PROG" \
  -noanalysis -scriptPath "$SCRIPTS" \
  -postScript DecompileAt.java 0x100168160 0x1001734c0

# re-apply the human function names in the Ghidra project
$GHIDRA/support/analyzeHeadless "$SRE" "$PROJ" -process "$PROG" \
  -noanalysis -scriptPath "$SCRIPTS" -postScript RenameFunctions.java

# re-apply the human names for globals and jump tables
$GHIDRA/support/analyzeHeadless "$SRE" "$PROJ" -process "$PROG" \
  -noanalysis -scriptPath "$SCRIPTS" -postScript RenameData.java
```

Useful scripts: `FindClasses.java`, `RefsTo.java`, `DumpRange.java`,
`DecompileAt.java`, `DecompileMany.java`, `Disasm.java`,
`FindOffsetUses.java`, `DisasmRange.java`, `RenameFunctions.java`,
`RenameData.java`.

---

## Pattern/format notes

* Patterns are Swift static arrays of MIDI byte-stream strings.
* Layout: short header/padding, first NUL run, then space-separated hex
  bytes (delta/status/data, running status, 480 PPQ).
* Placeholders: `m1..m5`/`q1..q5` harmony voice slots; `Rxx` bass
  root-relative semitones (`R18` = root).
* The 32-byte prefix/header semantics are still partly unknown.
* MMA currently has a temporary global `BperQ = 480` patch in
  `mma/MMA/gbl.py` (see TODO P0-1); this must be made configurable or
  reverted.

---

## Known limitations / next actions

Full details in [TODO.md](TODO.md). Highest-priority items:

1. **Finish the sequencer mirror** — harmony and drum key grammars are
   recovered (Phase 1); next locate bass selection, resolve the
   remaining selector parameters, then implement the per-song mirror
   and explicit per-bar `Sequence` emitter.
2. **Probabilistic validation** — compare the mirror's role choices and
   variant distributions/likelihoods with the demos, not exact per-bar
   matches.
3. **PPQ configurability** — remove the temporary global 480 patch.
4. **Per-song charts** — reconstruct Brazilian/Salsa charts for bass and
   chord scoring.
5. Non-4/4 meters, chord voicing (`m1..m5`/`q1..q5`), bass quality
   selection, real-drum styles, style defaults.

When starting a fresh session: read this file, then
[TODO.md](TODO.md), then the sequencer plan and findings. The immediate
first task is locating the app-side **bass selector** (the key grammar
is known: `[p]<duration><group>[A|B]`) and resolving
`MidiGenerator_selectHarmonyRhythm`'s remaining parameter names.
