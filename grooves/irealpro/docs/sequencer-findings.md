# Sequencer findings — Phase 1

Status: first-pass decompilation of `MidiGenerator`, its instrument
classes, and the harmony-rhythm selector. Coordinates are for the x86-64
slice of `iReal Pro 2025.10` (`x86-64-cpu0x3`, image base
`0x100000000`). Human names used below are defined in
[function-names.md](function-names.md); the Ghidra project has been
renamed to match.

Tools added for this phase:

* `tools/swift_class_dump.py` — parses Swift class metadata from the
  Mach-O slice: class descriptor, field names/offsets, and vtable slots.
* `tools/ghidra_scripts/FindOffsetUses.java`,
  `tools/ghidra_scripts/FindIndirectCalls.java`,
  `tools/ghidra_scripts/DisasmRange.java`,
  `tools/ghidra_scripts/DecompileSingletonUsers.java`.

Reproduce the layout dump with:

```bash
python3 tools/swift_class_dump.py \
  0x1008c1810 0x1008c0328 0x1008c05e0 0x1008c15d8 0x100882d90
```

---

## 1. Correction: `MidiGenerator` vtable

The earlier notes listed 17 method pointers. That list included
functions belonging to classes whose metadata follows `MidiGenerator` in
`__DATA`. The real layout is:

* class object / metadata base: `0x1008c1810`
* class descriptor: `0x1007561e0`
* `VTableOffset` = `0x32` words, `VTableSize` = **142** entries
* vtable: `0x1008c19a0` .. `0x1008c1e10`
* non-deleted slots: **11**
* singleton: `gMidiGeneratorShared` (`0x10098d3e8`); once token
  `gMidiGeneratorOnce` (`0x1007e6088`)

| Slot | Vtable address | Function | Role (inferred) |
|---:|---|---|---|
| 92 | `0x1008c1c80` | `MidiGenerator_generateMIDI` | async work-item / generation entry |
| 93 | `0x1008c1c88` | `MidiGenerator_resetPlayback` | reset/stop state |
| 94 | `0x1008c1c90` | `MidiGenerator_clearCaches` | clear caches/arrays |
| 96 | `0x1008c1ca0` | `MidiGenerator_generateArrangement` | main track/arrangement generation |
| 97 | `0x1008c1ca8` | `MidiGenerator_generateBassTrack` | bass track generation / MIDI data |
| 102 | `0x1008c1cd0` | `MidiGenerator_resetSequencerState` | reset saved random state |
| 109 | `0x1008c1d08` | `MidiGenerator_selectHarmonyRhythm` | **harmony/harmony2 rhythm selection** |
| 133 | `0x1008c1dc8` | `MidiGenerator_handleDrumBreak` | drum break / meter subdivision |
| 135 | `0x1008c1dd8` | `MidiGenerator_updateDrumBreakState` | drum-break array handling |
| 137 | `0x1008c1de8` | `MidiGenerator_isPreStyleContext` | style/pre-style predicate |
| 138 | `0x1008c1df0` | `MidiGenerator_mapBassPattern` | bass `Rxx` octave/limit mapping |

Swift method descriptors contain only flags and an implementation
pointer — no method names — and the binary carries no DWARF. Method
names therefore cannot be recovered statically; slots are identified by
behaviour. Call-site offsets are relative to the object's `isa`; for
`InstrumentHarmony`, the observed `+0x108`/`+0x120`/`+0x138`/`+0x1a0`
selectors resolve to `isTwoBarGroove`, `keepTwoBarPhraseTogether`,
`hasPreStyle` and `InstrumentHarmony_configureDefaults` if `isa` points at the class metadata
base. That mapping is inferred from the code behaviour, not from a
recovered call-site symbol.

## 2. `MidiGenerator` fields (confirmed)

Parsed from the field descriptor at `0x10076ca80` and the field-offset
vector at metadata `+0x50`.

| Offset | Field |
|---:|---|
| `+0x10` | `songProxy` |
| `+0x18` | `style` |
| `+0x28` | `realDrumsStyle` |
| `+0x38` | `tempo` |
| `+0x40` | `choruses` |
| `+0x48` | `keySignatureDiff` |
| `+0x50` | `songStart` |
| `+0x58` | `loopStart` |
| `+0x60` | `loopStop` |
| `+0x68` | `loopTimes` |
| `+0x70` | `practiceTransposition` |
| `+0x78` | `practiceTempo` |
| `+0x80` | `introEnd` |
| `+0x88` | `outroStart` |
| `+0x90` | `endSymbolBarNumber` |
| `+0x98` | `singleChorusMeasures` |
| `+0xa0` | `wholeSongMeasures` |
| `+0xa8` | `barMarkers` |
| `+0xb0` | `countInMarkers` |
| `+0xb8` | `keySignatureDifferenceForPractice` |
| `+0xc0` | `primitiveBarNumbersDict` |
| `+0xc8` | `countInBeats` |
| `+0xcc` | `isUsingRealDrums` |
| `+0xd0` | `barMarkersForChordFont` |
| `+0xd8` | `barMarkerPointsDict` |
| `+0xe0` | `coda` |
| `+0xe8` | `chorusCounter` |
| `+0xf0` | `bassLowerLimit` |
| `+0xf8` | `previousChordName` (String) |
| `+0x108` | `previousBar` (Int) |
| `+0x110` | `savedBassRandomNumber` (Int?) |
| `+0x120` | `savedHarmonyRandomNumber` (Int?) |
| `+0x130` | `savedHarmony2RandomNumber` (Int?) |
| `+0x140` | `fiveFourSubdivision` (String, default «3+2») |
| `+0x150` | `fiveEightSubdivision` (String, default «3+2») |
| `+0x160` | `sevenFourSubdivision` (String, default «4+3») |
| `+0x170` | `sevenEightSubdivision` (String, default «4+3») |
| `+0x180` | `drumBreak` (Bool) |
| `+0x181` | `isFirstMeasureAfterDrumBreak` (Bool) |
| `+0x188` | `savedDrumsRandomNumber` (Int?) |

Each `saved*RandomNumber` is an `Int?`: value word followed by a
one-byte validity flag at `+8` (`+0x118`, `+0x128`, `+0x138`, `+0x190`).
The initializer `MidiGenerator_init` sets all four to `nil`.

## 3. Instrument classes

`Instrument` (base class, `0x100883680`) has 8 fields:

| Offset | Field |
|---:|---|
| `+0x10` | `defaultInstrument` |
| `+0x18` | `allInstruments` |
| `+0x20` | `patch` |
| `+0x30` | `volume` |
| `+0x40` | `pickupBeat` |
| `+0x50` | `isTwoBarGroove` |
| `+0x51` | `keepTwoBarPhraseTogether` |
| `+0x52` | `hasPreStyle` |

Inherited getters relevant to the selector:

* `Instrument_isTwoBarGroove` returns `+0x50` (`isTwoBarGroove`).
* `Instrument_keepTwoBarPhraseTogether` returns `+0x51` (`keepTwoBarPhraseTogether`).
* `Instrument_hasPreStyle` returns `+0x52` (`hasPreStyle`).
* `Instrument_userDefaultSetting` reads an `NSUserDefaults` value for the instrument
  type (an instrument setting, not a pattern toggle).

Subclasses:

* `InstrumentHarmony` (`0x1008c05e0`): fields `rhythms` (`+0x58`),
  `embellishHarmoniesDefault` (`+0x60`). Own methods:
  `InstrumentHarmony_configureDefaults`,
  `InstrumentHarmony_defaultPatch`,
  `InstrumentHarmony_userDefaultSetting`,
  `InstrumentHarmony_setUserDefaultSetting`,
  `InstrumentHarmony_embellishHarmoniesDefault`,
  `InstrumentHarmony_normalRhythmFallback`.
  The last one is the fallback mapper for keys containing `n`
  (e.g. `1n`, `151n`).
* `InstrumentBass` (`0x100882d90`): `groups` (`+0x58`), `lines`
  (`+0x60`); own method `InstrumentBass_defaultPatch`.
* `InstrumentDrums` (`0x1008c15d8`): `cache` (`+0x58`),
  `grooves` (`+0x60`), `stop` (`+0x68`); own methods
  `InstrumentDrums_lookupGroove` (dictionary lookup with cache) and
  `InstrumentDrums_stopPattern`.
* `DrumSequencer` (`0x1008c0328`) is **audio-region scheduling**, not
  MIDI pattern selection. Its fields are `samplesCache`, `library`,
  `measures`, `isLoopingSelection`, `style`, `tempo`,
  `practiceTempoIncrement`, `countIn`, `choruses`, `bundle`,
  `cancel`, `measuresPerChorus`, `drumTrack`,
  `previousRegionFillVariationNumber`.

## 4. Harmony rhythm selection (`MidiGenerator_selectHarmonyRhythm`)

This method selects a harmony rhythm pattern and expands its
`m1..m5`/`q1..q5` placeholders into MIDI notes. It is called for both
`Harmony` and `Harmony2`; `param_20` chooses which saved random pair
(`+0x120` / `+0x130`) is used.

### 4.1 Recovered key grammar

The concatenation order observed in the code and validated against
`irealpro-styles.json` is:

```
[ "p" ] <duration> [ "A" | "B" ] [ "n" ] [ "tran" ]
```

* `p` — pre-style rhythm family. The style predicate
  `MidiGenerator_isPreStyleContext` checks names containing `Latin/Swing`,
  `Bossa/Swing`, `Swing To/Four`, or starting with `Blues`, `Jazz`,
  `Latin`, `Salsa`, `Brazil`, together with chorus counters.
* `<duration>` — `0`, `1`, `151`, `152`, `2`, `3`, `4`.
  `151`/`152` are the two 1.5-beat variants.
* `A`/`B` — alternating phrase alternatives, only present in the data
  for durations `2`, `3`, `4`. The selector consults an instrument flag
  before adding a letter; the low bit of `param_9` flips `B`→`A`.
  Demo inference shows the harmony A/B choice alternating **every bar**
  for the Blues styles (e.g. Funky/Gospel `4A 4B 4A 4B ...`), not every
  two bars.
* `n` — normal/embellishment variant used by the seven `RnBSoul*`
  styles. `InstrumentHarmony_normalRhythmFallback` resolves these keys.
* `tran` — transition variant, present only in `JazzBossaSwing` and
  `JazzLatinSwing` (which contain *only* `p<duration>tran` keys and
  therefore act as pre-/transition styles), and selected when the
  chorus counter indicates a transition.

The full key inventory in the extracted styles is 43 keys:

```
0 1 151 152 2 3 4
2A 2B 3A 3B 4A 4B
1n 151n 152n 2n 3n 4n
p0 p1 p151 p152 p2 p3 p4
p2A p2B p3A p3B p4A p4B
p1n p151n p152n p2n p3n p4n
p1tran p151tran p2tran p3tran p4tran
```

`0` appears in 98/100 styles and `1`/`151`/`152` in 94; the `p` family
and A/B splits are style-dependent. Raw family coverage across the 100
styles: plain 98, pre 40, `tran` 2, `n` 7, A/B 45.

`tools/ireal_sequencer.py --coverage` enumerates the grammar and checks
it against every extracted key: it produces 168 spellings (the grammar
over-generates) and **all 43 extracted keys are producible**, so the
grammar is complete for the current catalogue.

### 4.2 Selection algorithm

1. Decide whether to use the pre-style family (`p`), based on
   `MidiGenerator_isPreStyleContext` and instrument flags.
2. Decide whether the key includes `tran`, based on
   `chorusCounter` (`+0xe8`) vs `choruses` (`+0x40`) and instrument
   flags.
3. Choose `A`/`B` when `keepTwoBarPhraseTogether` is set and the
   duration is 2–4 beats.
4. Add `n` for normal-quality chords in RnB styles.
5. Look up the resulting key in `InstrumentHarmony.rhythms`
   (`+0x58`). If the key contains `n`, `InstrumentHarmony_normalRhythmFallback` maps it to a
   concrete rhythm key.
6. Filter the rhythm array to variants whose event positions overlap
   the requested bar/beat range. `param_18` applies an offset
   adjustment (`+9` or `-3`, inferred as swing/subdivision) depending
   on the bar position.
7. Choose an index:
   * reuse `savedHarmonyRandomNumber` / `savedHarmony2RandomNumber`
     when valid and in range;
   * otherwise draw with `randomIndex(count)` and store the index in
     **both** saved pairs.
8. `randomIndex` returns `0` when the environment variable
   `TEST_MODE` is set; otherwise it calls Swift's random runtime.
   `TEST_MODE` therefore selects the first variant deterministically.
9. If no candidates exist, emit an error/log string
   (`n't find Harmony rhythm`, `Problem parsing this chord
   progression`) and return.
10. Expand `m1..m5`/`q1..q5` to pitches by substituting uppercase hex
    note numbers into the pattern string, convert the string to
    `Data`, and append it to the MIDI track.

### 4.3 Harmony2 and pre-style windows (demo inference)

The demo tracks map consistently: Piano → `harmony`, Harmony →
`harmony2`. They are independent sequences and are now emitted as
separate `Chord-Piano` and `Chord-Guitar` tracks.

Blues demo inference found:

* Harmony A/B alternates **every bar**.
* The `p` family is an initial phrase: bars 1–4 in Chicago/Lucille/Muddy,
  and all 24 bars in Shout.
* `tools/pre_style_windows.json` carries these provisional windows; the
  app-side rule is still unknown.
* Nola harmony2 is low-confidence (no matching extracted variant);
  Texas Rock harmony2 is family-exact but A/B-ambiguous.

### 4.4 Not yet recovered

* Exact mapping from chart position to `param_7`..`param_12`,
  `param_15`..`param_20`. A first parameter map and decision-flow
  description are in
  [harmony-sequencing-investigation.md](harmony-sequencing-investigation.md).
* The candidate-ordering helper `orderHarmonyCandidates`.
* The full `InstrumentHarmony_normalRhythmFallback` fallback table for `n` keys.
* Where bass and drum **selection** happens. `savedBassRandomNumber`
  and `savedDrumsRandomNumber` are initialized but no direct
  reads/uses were found in the decompiled methods; the bass helper
  `MidiGenerator_mapBassPattern` only adjusts `Rxx` octaves, and the drum helper
  `MidiGenerator_handleDrumBreak` only handles breaks/subdivisions. The selection is
  likely in `MidiGenerator_generateBassTrack` or in a not-yet-decompiled caller.

## 5. Drum key selection (`selectDrumGroove`)

`selectDrumGroove` is the drum-groove key builder and lookup. It is the
only caller of `InstrumentDrums`'s lookup `InstrumentDrums_lookupGroove`. It builds:

```
[ "p" ] <meter> [ "alt" ] <first|middle|last|stop> [ "A" | "B" ]
```

and looks the key up in `InstrumentDrums.grooves` (`+0x60`). If the
first lookup is empty and the `alt` family was requested, it retries
without `alt`; then it logs `" - Using middle variant."` and tries a
middle variant, and finally logs
`"Unrecognized rhythm for key: "` and dispatches on the role
(`first`/`middle`/`last`/`stop`) to a fallback table.

The extracted catalogue contains **79 distinct drum keys / 2,266
entries**; all of them parse with the grammar above. In this build the
data only uses `first`, `middle` and `last` (no `stop`), and only
`middle` has `A`/`B` variants. `p` is again the pre-style family and
`alt` is the alternate meter subdivision family.

The prototype mirrors the role/phrase plan:

```
bar 1  first     bars 2-3 middle (A/B per two-bar phrase)
bar 4  last      ...
```

and falls back `role → middle → first → last → stop`, using the style's
own key set.

## 6. Bass line keys

The bass dictionaries use the same two-level structure as harmony:

* `groups` maps a **group name** to the chord qualities it covers
  (e.g. `root`, `root5`, `rootb5`, `dom7`, `min7`, `maj7`, `h7`).
* `lines` is keyed by

```
[ "p" ] <duration> <group> [ "A" | "B" ]
```

with the same duration tokens (`0`, `1`, `151`, `152`, `2`, `3`, `4`)
and optional `p` pre-style family. A/B variants exist only for
durations 2–4.

The extracted catalogue contains **388 distinct bass line keys /
3,407 entries**; all parse with this grammar. Some line keys use legacy
group aliases that are not present in that style's current `groups`
dictionary (for example `JazzBossaSwing` has `root5` lines but only a
`root` group), so the prototype accepts any non-empty group tail and
falls back through the style's groups for selection.

The mirror's bass prototype:

1. find groups whose quality list contains the chord quality;
2. try `<duration><group>[A|B]` for those groups;
3. fall back through `root`, `root5`, `rootb5`, `major`, `minor`,
   `dominant`, `fifths`, `n`;
4. try the other 1.5-beat token (`151`/`152`).

The actual app-side bass selector has not been located yet. A dedicated
search (`bass-selector-investigation.md`) showed that the MIDI-export
path does not read style bass dictionaries; the dictionary readers are
initializers and fallback-map builders. `savedBassRandomNumber` exists
and is the likely A/B/variant source, but unlike the harmony pair it
was not observed being read in the decompiled methods. `MidiGenerator_mapBassPattern` is only the later
`Rxx` octave/limit step.

The 32-character prefix before the MIDI body was investigated as a
possible register field and ruled out: it is a fixed textual header,
not a MIDI prelude, and it does not correlate with the demo bass
octave groups. See
[pattern-prefix-investigation.md](pattern-prefix-investigation.md).
Register appears to depend on the selected line’s first `R` value plus
the chord bass note, bounded by `bassLowerLimit`; see
[bass-register-investigation.md](bass-register-investigation.md).

## 7. Prototype

`tools/ireal_sequencer.py` implements the recovered grammar and the
saved-random index step:

```bash
python3 tools/ireal_sequencer.py --coverage       # grammar vs. all keys
python3 tools/ireal_sequencer.py --families       # per-style key families
python3 tools/ireal_sequencer.py --drum-audit     # drum key grammar
python3 tools/ireal_sequencer.py --bass-audit     # bass key grammar
python3 tools/ireal_sequencer.py --style BluesShout --bars 16 --seed 1
python3 tools/ireal_sequencer.py --style BluesShout --drums --bars 8
python3 tools/ireal_sequencer.py --style BluesShout --bass --bars 8
python3 tools/ireal_sequencer.py --style BluesShout --json trace.json
python3 tools/ireal_sequencer.py --style JazzBossaSwing --pre --tran

# end-to-end per-bar plan (supports multiple chords per bar)
python3 tools/ireal_sequencer.py --style BluesShout \
  --chart ../../crossroads.mma --bars 12 --json plan.json
```

The chart parser accepts MMA-style bars with multiple chords
(`N chord / chord ...`); `/` and `-` repeat the previous chord and the
last chord fills the remaining beats. The plan output has one row per
chord segment with beat, duration, quality, harmony key and bass key,
plus one drum key per bar.

`tools/emit_song_mma.py` consumes that plan and writes a self-contained
per-song `.mma`:

```bash
python3 tools/emit_song_mma.py --style BluesShout \
  --chart ../../crossroads.mma --bars 12 \
  --out /tmp/crossroads-shout.mma
```

It emits the selected style's Chord/Bass/Drum pattern definitions and an
explicit per-bar `Sequence` for each track, then the chart. MMA renders
the file; it does not select patterns. The first Crossroads render
passes MMA at 12 bars.

MMA has one Chord/Bass pattern per bar, so for a bar with several
chords the emitter uses the **longest segment's** harmony/bass variant
and writes the full chord line with `/` repeats. The plan itself keeps
the per-segment decisions, so a future expanded-pattern or MIDI emitter
can use them exactly.

`--coverage` reports 0 extracted keys that the grammar cannot produce.
The trace JSON is the intended comparison format for demo validation.

## 8. Practical implications for the mirror

* The style dictionary itself tells us which families exist. A
  data-driven fallback (try the full key, then drop `tran`, then drop
  `n`, then drop `A/B`, then use the plain duration key) is safer than
  guessing the app's boolean conditions.
* `p` must not be treated as a generic prefix: it is the **pre-style**
  family. For `JazzBossaSwing` and `JazzLatinSwing` the entire
  dictionary is `p...tran`, so those styles only play harmony during
  transitions.
* `TEST_MODE` gives a deterministic first-variant baseline; we can use
  it to compare against demos that may have been rendered in test mode.
* Harmony A/B choice alternates per bar in the Blues demos; drums still
  use a two-bar phrase plan. Neither is a per-bar random draw.
* Drum selection is located (`selectDrumGroove`). The bass key grammar
  is recovered from the catalogue, but the app-side bass selector
  function is still unidentified. After that, the remaining work is
  mapping chart positions to the selector parameters and emitting the
  per-song `Sequence`.
