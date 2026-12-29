# Bass selector investigation

Goal: locate the function that maps a chord (quality/duration) to a bass
`groups`/`lines` entry and selects a variant.

## What was searched

* `PlayerStyle.bass` getter (`FUN_1001521b0`, vtable slot 6 / offset
  `+0xc0`).
* `InstrumentBass` fields `groups` (`+0x58`) and `lines` (`+0x60`).
* All functions that read both fields and call a dictionary lookup
  (`FindFuncsWithOffsets.java`, `FindFieldReaders.java`).
* Cold-call graph from `MidiGenerator_generateArrangement` and
  `MidiGenerator_generateBassTrack`.
* Bass pattern literal occurrences (`4root`, `4root5`, `2root`, …) in
  `__text`.

## Findings

### `MidiGenerator_generateBassTrack` is not the selector

It accesses only `self+0x98`, `+0xa8`, `+0xb0`, `+0xd0` (bar-marker /
measure arrays). It does **not** read `self.style` (`+0x18`) or any
`InstrumentBass` dictionaries. It writes MIDI data from bar/measure
state and the key signature. The `chord for Bass for key:` string is in
its error/log path, not a group/line lookup.

Its callers are known:

* direct call at `0x10015fe14` in `MidiGenerator_generateArrangement`;
* vtable slot 97 at `0x1008c1ca8` for dynamic dispatch;
* a `__LINKEDIT` data reference at `0x1009c2925` (dyld/rebind
  metadata, not another callable table).

At the direct call the arguments are:
`tempo` (`self+0x38`), `startMeasure`/loop start, the `keySignature`
String (two words), and `keySignatureDiff` (`self+0x48`).

### `PlayerStyle.bass` is used for one thing

In `MidiGenerator_generateArrangement` the only `+0xc0` call obtains
`style.bass`, calls `InstrumentBass_defaultPatch` (`+0x1b8`), stores the
result in `bassLowerLimit` (`+0xf0`), and releases the instrument. No
group/line lookup follows.

### The dictionary readers are initializers / fallback builders

The functions that read `InstrumentBass.groups`/`lines` are style data
initializers and a family of **fallback-map builders**:

| Function | Role |
|---|---|
| `FUN_100031ab0` | Builds a derived fallback map from a style dictionary and an instrument's `+0x58`. |
| `FUN_1000321d0` | Similar fallback-map builder; merges two instruments' dictionaries. |
| `FUN_100030ea0` | Dictionary merge helper used by the fallback builders. |
| `FUN_1000ca5b0`, `FUN_1000e5d70`, `FUN_1000bee40`, … | Static fallback maps with keys `0`, `1root`, `4root`, `4root5`, `p4minor`, `n1`, … |

These prepare maps; they do not choose a key for a chord. No function
was found that both reads `groups` + `lines` and builds a
`<duration><group>` key from chord quality.

### Literal search

Small-string immediates for `4root`/`2root` occur almost exclusively in
the fallback-map constructors. The many `1root` occurrences are style
dictionary initializers. No conditional selector using these literals
was found.

### Other cold-path candidates ruled out

| Function | Actual role |
|---|---|
| `FUN_1001704b0` | Measure/bar buffer construction (`self+0x98`, `+0x80`, `+0x90`). |
| `FUN_10016fee0` | Chooses harmony instrument variants by style name and tempo. |
| `FUN_100073cf0` | Chord-progression parsing/validation. |
| `FUN_100100110` | MIDI track/data writing. |
| `FUN_10018b1d0` | Loads a bundled plist. |
| `FUN_10015c8e0` | Called from style initializers; no chord input. |

None takes a chord quality/duration and returns a bass line.

## Interpretation

The MIDI-export path does not select style bass lines. Possibilities:

1. Bass lines are selected in the **live playback path**
   (`MidiPlayer`/sequencer) rather than `MidiGenerator` export.
2. The selector is a Swift extension/closure with no vtable method and
   no direct field-read pattern that Ghidra exposes.
3. At style initialization, the app builds a **merged bass dictionary**
   through the fallback builders, and selection is a simple dictionary
   lookup we have not matched to a caller.

The fallback builders are the strongest lead: they already build keys
such as `1root`, `4root5`, `p4minor`, `n1`, so the selector likely
looks up one of those merged maps.

## Next approaches

* Trace reads of `InstrumentBass+0x60` during playback on macOS
  (LLDB watchpoint or Frida) to get the selector's caller.
* Find the caller of `MidiGenerator_generateArrangement` and follow
  how the chord/bar data it consumes is prepared.
* Recover the merged-map caller (`FUN_1000321d0`) and the dictionary it
  returns; then search for lookups into that dictionary during
  generation.
* Until then, keep the data-driven bass selection in
  `ireal_sequencer.py` and treat `--bass-octave` as an explicit
  validation override.
