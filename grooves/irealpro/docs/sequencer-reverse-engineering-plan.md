# Reverse-engineering the iReal Pro sequencer

## Goal

Replace the demo-derived and probabilistic groove plans with a faithful
implementation of iReal Pro's **pattern-selection and sequencing logic**.

Patterns extracted from the app remain the atomic building blocks. A code
mirror decides which pattern/role/variant plays in each bar; MMA is used
to render the result, not to make the decisions.

## Confirmed output model

* **Per-song `.mma`** — the mirror reads a chart and emits a concrete
  arrangement, not a single reusable per-style groove.
* **Per-bar `Sequence`** — the mirror defines the selected groove's
  patterns once (Drum/Chord/Bass primitives) and emits an explicit bar
  sequence. No `SeqRnd`, weights, or MMA-side selection.
* **Probabilistic validation** — a bundled demo is one sampled
  performance. The mirror is not required to reproduce its exact
  per-bar choices. Validation must compare the mirror's distribution /
  likelihood against the demo, not demand deterministic equality.

If a literal no-`Sequence` representation is required later, the
alternative is fully expanded per-bar patterns or direct MIDI output;
the sequencing logic still lives in the mirror, not in MMA.

### Probabilistic validation metrics

1. **Role agreement (deterministic skeleton):** does the mirror choose
   the same role (first/middle/last/fill/family) at each bar?
2. **Observed-choice likelihood:** probability the mirror model assigns
   to the demo's inferred variant in each bar; report mean
   log-likelihood / perplexity.
3. **Monte Carlo distribution:** run the mirror with many seeds and
   compare distributions of drum events (per note, bar position,
   subdivision), velocities and durations against the demo. Single demo
   samples are noisy, so use coverage/likelihood rather than exact F1.
4. **Oracle coverage:** is the demo's inferred variant in the mirror's
   supported set at all? A low score here is a data/model gap, not just
   randomness.
5. **Sensitivity:** how much does the score vary across seeds? A mirror
   that only matches one hand-picked sequence is not a style model.

## What we know already

### Data layer (identified)

* `PlayerStyle` subclasses hold `harmonyVar`, `harmony2Var`, `bassVar`,
  `drumsVar`.
* `InstrumentHarmony` has `rhythms`,
  `embellishHarmoniesDefault`; `InstrumentBass` has `groups`, `lines`;
  `InstrumentDrums` has `cache`, `grooves`, `stop`.
* Style initializers only populate pattern dictionaries/arrays.
* Key grammar:
  * harmony: duration/position keys (`0`, `1`, `151`, `152`, `2`,
    `2A/2B`, `3`, `4`, `p*`, `tran`);
  * bass: chord-quality selectors (`groups`) and line variants
    (`lines`);
  * drums: `[p|alt]<meter>[alt]<first|middle|last><variant>`.

### Candidate sequencing layer (symbols found in the app)

* `_TtC8iRealPro13DrumSequencer` — drum-specific sequencer, with a
  private `CancelFlag` (suggesting asynchronous/precomputed generation).
* `_TtC8iRealPro13MidiGenerator`,
  `_TtC8iRealPro19MidiGeneratorHelper` — embedded source path
  `iRealPro/MidiGenerator.swift`; likely the top-level arrangement
  generator.
* `iRealPro/DrumTrack.swift` — drum-track model/glue.
* `PlayerStyle` / `PlayerStyles` — style selection/state.
* `InstrumentDrums` / `InstrumentHarmony` / `InstrumentBass` — pattern
  lookup by key; random choice inside a pool could live here.
* `MidiPlayer` / `AudioPlayback` — playback; less likely to choose
  patterns.

### Empirical evidence

* Demos show strong phrase structure: fills at phrase ends, family
  changes, first/middle/last roles.
* This is too structured to be independent random choice per bar.
* Multiple array variants and A/B keys mean randomness likely exists
  **inside a role pool**, not across the whole bar.
* Open question: is the inner choice uniform random, weighted,
  no-repeat, or a deterministic cycle?

## Architecture of the mirror

```
Chart + style
      │
      ▼
Sequencer state
  bar, beat, phrase, section, chord duration/quality,
  previous choices, RNG state
      │
      ▼
Rule engine
  chooses pattern key + array index for each instrument
  (and fill/stop/transition roles)
      │
      ├──► trace JSON: decisions per bar/beat
      │
      ▼
MMA emitter
  atomic pattern definitions
  + explicit per-bar sequence
  (or expanded per-bar patterns/MIDI)
```

The mirror should expose:

* `Sequencer(chart, style, seed)` → bar-by-bar decisions;
* `trace` for comparison with demos;
* `to_mma()` → `.mma` output;
* deterministic seeding for reproducible tests.

## Phase 0 findings (read in Ghidra decompiler)

### The sequencer state lives in `MidiGenerator`

`MidiGenerator` (`_TtC8iRealPro13MidiGenerator`, class object
`0x1008c1810`) has a reflection field list at `0x1007aed40` containing:

* `previousChordName`, `previousBar`
* `savedBassRandomNumber`
* `savedHarmonyRandomNumber`
* `savedHarmony2RandomNumber`
* `savedDrumsRandomNumber`
* `fiveFourSubdivision`, `fiveEightSubdivision`,
  `sevenFourSubdivision`, `sevenEightSubdivision`
* `drumBreak`, `isFirstMeasureAfterDrumBreak`

That is the state of a stateful bar-by-bar sequencer: previous chord
context, saved random draws per instrument, meter subdivisions, and drum
break state.

### MidiGenerator vtable (corrected in Phase 1)

The earlier list mixed `MidiGenerator` with adjacent classes. The real
vtable is 142 entries at `0x1008c19a0`..`0x1008c1e10`, with **11**
non-deleted methods:

| Slot | Address | Function |
|---:|---|---|
| 92 | `0x1008c1c80` | `MidiGenerator_generateMIDI` |
| 93 | `0x1008c1c88` | `MidiGenerator_resetPlayback` |
| 94 | `0x1008c1c90` | `MidiGenerator_clearCaches` |
| 96 | `0x1008c1ca0` | `MidiGenerator_generateArrangement` |
| 97 | `0x1008c1ca8` | `MidiGenerator_generateBassTrack` |
| 102 | `0x1008c1cd0` | `MidiGenerator_resetSequencerState` |
| 109 | `0x1008c1d08` | `MidiGenerator_selectHarmonyRhythm` |
| 133 | `0x1008c1dc8` | `MidiGenerator_handleDrumBreak` |
| 135 | `0x1008c1dd8` | `MidiGenerator_updateDrumBreakState` |
| 137 | `0x1008c1de8` | `MidiGenerator_isPreStyleContext` |
| 138 | `0x1008c1df0` | `MidiGenerator_mapBassPattern` |

`MidiGenerator_resetSequencerState` initializes/resets state fields at offsets
`+0x110/+0x118`, `+0x120/+0x128`, `+0x130/+0x138` and
`+0x188/+0x190` (random-number value + validity flag pairs).

See [sequencer-findings.md](sequencer-findings.md) for the field map,
instrument classes and the first-pass `MidiGenerator_selectHarmonyRhythm` decompilation.

### Random selection path

`MidiGenerator_selectHarmonyRhythm` (`0x100168160`) is a core generation method. It:

* calls the random helper `randomIndex` (`0x1001734c0`);
* also calls Swift's random runtime directly;
* stores selected indices and validity flags at `+0x120/+0x128` and
  `+0x130/+0x138`;
* compares style strings including `"Latin/Swing"` and `"Bossa/Swing"`;
* handles the `"tran"` transition marker;
* selects A/B variants using random index parity
  (`random * 2` / `random * 2 + 1`) in some branches.

`randomIndex` checks an environment variable `TEST_MODE` and returns 0
when it is set; otherwise it calls Swift's random integer helper. This is
a useful deterministic-test hook and may explain how some app tests are
made reproducible.

### What is not the sequencer

`DrumSequencer` (`_TtC8iRealPro13DrumSequencer`) contains strings such as
"Generating region", "Splitting first region ... bars into smaller" and
"bars per region"; its methods schedule async region work. It appears to
handle drum-track/audio regions, not style-pattern selection.

`InstrumentDrums`/`InstrumentHarmony`/`InstrumentBass` mostly hold
pattern dictionaries and lookup/fallback methods. `InstrumentDrums`'
lookup method `InstrumentDrums_lookupGroove` returns the array for a key from the
`grooves`/cache dictionaries; the caller (`MidiGenerator`) performs the
selection.

`DrumTrack` contains file/PCM/audio handling, not the pattern
sequencer.

## Phase 1 findings (first pass)

`MidiGenerator_selectHarmonyRhythm` is the **harmony/harmony2 rhythm selector**. It builds
a key in this order and looks it up in `InstrumentHarmony.rhythms`:

```
[ "p" ] <duration> [ "A" | "B" ] [ "n" ] [ "tran" ]
```

* `p` is the **pre-style** family, not a generic prefix.
* `<duration>` ∈ `0`, `1`, `151`, `152`, `2`, `3`, `4`
  (`151`/`152` are the two 1.5-beat variants).
* `A`/`B` are two-bar phrase alternatives, present for durations 2–4.
* `n` is the normal/embellishment variant used by the seven
  `RnBSoul*` styles; `InstrumentHarmony_normalRhythmFallback` maps it.
* `tran` is the transition variant. `JazzBossaSwing` and
  `JazzLatinSwing` contain only `p<duration>tran` keys and therefore
  act as pre-/transition styles.

The selector filters the rhythm array to variants overlapping the
requested bar range, then reuses a saved random index or draws a new
one with `randomIndex`. `TEST_MODE` makes that helper return 0.

The extracted catalogue contains 43 distinct harmony keys; the
per-style key set tells us which families are available, so the mirror
can fall back through `full key → no tran → no n → no A/B → plain
duration key`.

Drum selection is `selectDrumGroove`, which builds
`[p]<meter>[alt]<first|middle|last|stop>[A|B]` and calls the
`InstrumentDrums` lookup `InstrumentDrums_lookupGroove`. The catalogue has 79 distinct
drum keys / 2,266 entries; all parse, with A/B only on `middle`.

Bass line keys follow `[p]<duration><group>[A|B]`; the catalogue has
388 distinct keys / 3,407 entries, all parseable. `groups` maps group
names to chord qualities, so the mirror can select a line by
quality then duration, with legacy aliases (`root5`, etc.) as
fallbacks.

Open: exact parameter meanings for `MidiGenerator_selectHarmonyRhythm`,
the `InstrumentHarmony_normalRhythmFallback` fallback table, and the
app-side **bass selector** function. `savedBassRandomNumber` exists but
was not observed being read in the decompiled methods;
`MidiGenerator_mapBassPattern` only adjusts `Rxx` octaves and
`InstrumentBass_defaultPatch` only returns a default patch.

## Research phases

### Phase 0 — Locate and map the code

1. Build a class/method inventory for `DrumSequencer`,
   `MidiGenerator`, `MidiGeneratorHelper`, `DrumTrack`, `PlayerStyle`,
   `PlayerStyles` and the instrument classes.
2. Dump class metadata/vtables/reflection metadata in Ghidra; identify
   methods vs initializers.
3. Find callers/callees: `MidiGenerator` ↔ `DrumSequencer` ↔
   instrument pattern lookups.
4. Search for random primitives (`arc4random`, Swift `Int.random`,
   `shuffle`, `randomElement`) and weights.

**Deliverable:** call graph and method inventory with addresses.

### Phase 1 — Decompile the selection methods

1. Decompile `DrumSequencer` methods and `MidiGenerator`'s arrangement
   loop.
2. Look for construction of keys such as `44middleA`, `p44last`,
   `4root`, `151`, and dictionary lookups against the style data.
3. Identify state: phrase/bar counters, section markers, previous
   variant, chord duration/quality inputs.
4. Identify RNG use and whether it is seeded/testable.

**Deliverable:** pseudocode of the selection path for drums, harmony and
bass.

### Phase 2 — Extract the rules

Write a precise specification:

* bar/phrase/section → role (`first`/`middle`/`last`, fill, stop);
* chord duration → harmony rhythm key;
* chord quality → bass group/line;
* variant pool + selection rule (uniform/weighted/cycle/no-repeat);
* family selection (`p` vs `plain`, `alt`);
* count-in/ending behavior;
* state reset between sections/repeats.

**Deliverable:** `sequencer-rules.md` with rule tables and open questions.

### Phase 3 — Implement the mirror

Create `docs/tools/ireal_sequencer.py`:

* pattern registry loaded from `irealpro-styles.json`;
* chart parser (bar/beat/chord/duration/section);
* state machine and rule tables;
* seedable RNG if needed;
* trace output;
* MMA emitter (definitions + explicit per-bar sequence, or expanded
  bars).

**Status (2026-11-28):** prototype loads the style registry, parses
MMA-style charts including multiple chords per bar, uses a seedable
RNG, and emits a per-segment harmony/bass plus per-bar drum plan and
JSON trace. Sections, intros/outros and per-segment MMA emission are
still pending.

**Deliverable:** deterministic engine that can render Crossroads and
emit a trace.

### Phase 4 — Validate against the demos

1. Run the mirror over each bundled demo chart/key/tempo.
2. Compare the mirror's selected pattern key/index per bar with the
   demo-inferred `best_seq` / oracle choices.
3. Compare rendered drums, then bass and chords.
4. Iterate on rule differences.
5. If the app is random and its seed is not recoverable, report:
   * deterministic-skeleton match (role/family agreement);
   * distribution match where variants differ.

**Status (2026-11-28):** `validate_song_mma.py` generates, renders and
compares a per-song `.mma` against a bundled demo.
`validate_song_suite.py` runs the whole Blues pack (12 demos, seed 1).
Drum F1 is 0.71–0.95 for most styles; Shout/Texas Rock are the outliers.
Bass onset rhythm is often strong but exact pitch collapses for several
styles. Harmony-key inference from the demo chord tracks
(`infer_demo_harmony_keys.py`) matches the prototype exactly for 22/24
Blues style-track rows; A/B alternates per bar, and `p` is an initial
phrase in several styles. The inference also runs over Brazilian and
Salsa demos with multi-bar pattern offsets; family coverage is high but
exact-key agreement is exploratory without reconstructed charts.
Reports: [song-validation.md](song-validation.md),
[song-validation-blues.md](song-validation-blues.md),
[demo-harmony-inference-blues.md](demo-harmony-inference-blues.md),
[demo-harmony-inference-brazilian.md](demo-harmony-inference-brazilian.md),
and [demo-harmony-inference-salsa.md](demo-harmony-inference-salsa.md).
Role-likelihood metrics are still pending.

**Deliverable:** sequencer validation report with per-bar choice
agreement and MIDI metrics.

### Phase 5 — Emit `.mma`

1. Emit atomic pattern definitions from the registry.
2. Emit an explicit per-bar sequence generated by the mirror.
3. Keep `SeqRnd`/weights off; no MMA-side selection.
4. Produce per-song `.mma` for test charts first.
5. Optionally produce a representative per-style groove once the
   chart-aware path is stable.

**Status (2026-11-28):** `tools/emit_song_mma.py` emits a
self-contained per-song `.mma` from the prototype plan, with pattern
definitions and explicit per-bar sequences for harmony, harmony2
(`Chord-Guitar`), drums and bass. Pre-style windows are explicit
(`tools/pre_style_windows.json`, provisional). Crossroads renders
through MMA at 12 bars, and multi-chord bars render using the longest
segment's harmony/bass pattern. Sections, non-4/4 meters and the final
demo validation are still open.

**Deliverable:** `.mma` generated by the mirror, not by demo plans.

### Phase 6 — Extend

* harmony2/guitar and bass quality selection;
* other meters (2/4, 3/4, 7/8, 5/8, 3/8);
* stops/transitions/endings;
* real-drum/audio styles;
* style defaults (tempo/swing).

## First milestone (harmony grammar) — reached

`MidiGenerator`'s vtable, fields and `MidiGenerator_selectHarmonyRhythm` are mapped far
enough to recover the harmony key grammar and the saved-random index
step. `tools/ireal_sequencer.py` implements the grammar; `--coverage`
shows that all 43 extracted keys are producible. The next milestone is
to locate **bass and drum selection** and then emit the per-song
`Sequence`.

Success criterion for the full milestone: the mirror reproduces the
supported role/family choices without using the demo plan, gives a
meaningful likelihood to the observed variants, and emits an explicit
per-bar Sequence from its own code.

## Open questions

* Is the inner variant choice random, weighted, no-repeat, or cyclic?
* Is randomness seeded once per playback or per bar?
* Where do section boundaries come from (chart markers, bar counts,
  repeated sections)?
* Does the generator precompute an entire arrangement (`cache`) before
  playback?
* Resolved: Swift method descriptors contain flags + implementation
  only; there is no method-name field and the binary has no DWARF.
  Slots are identified by behaviour instead (see
  [sequencer-findings.md](sequencer-findings.md)).
* How are the four saved random numbers seeded, reset, and reused across
  bars/sections? `MidiGenerator_init` sets them to `nil`;
  `MidiGenerator_resetSequencerState` resets them. The harmony pairs are reused across a
  two-bar phrase when `keepTwoBarPhraseTogether` is set. Bass/drum reuse
  is still unknown.
* Are the bundled demos generated with `TEST_MODE` (random index 0), or
  with normal randomness? Compare against the first-variant baseline to
  find out.
