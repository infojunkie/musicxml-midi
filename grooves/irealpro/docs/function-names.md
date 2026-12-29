# Function names used in the sequencer findings

The Ghidra project has been renamed with these names; the canonical
machine-readable list is `tools/function_names.tsv`. Re-apply with
`ghidra_scripts/RenameFunctions.java` if the project is rebuilt.

Confidence: **confirmed** = the code or its strings directly establish
the role; **inferred** = the role fits the observed calls/fields but has
not been proven end-to-end.

## MidiGenerator

| Human name | Address | Confidence | Role / evidence |
|---|---|---:|---|
| `MidiGenerator_shared` | `0x10015d4a0` | confirmed | Lazy singleton allocator; stores the instance in `gMidiGeneratorShared`. |
| `MidiGenerator_init` | `0x10015d4e0` | confirmed | Initializer; sets the four saved-random optionals to `nil` and the subdivision strings to `3+2` / `4+3`. |
| `MidiGenerator_generateMIDI` | `0x10015d650` | inferred | Uses `DispatchWorkItemFlags`; asynchronous generation entry point. |
| `MidiGenerator_resetPlayback` | `0x10015dc60` | inferred | `objc_sync_enter` plus reset of playback fields (`+0x40`, `+0x50`, `+0x68`). |
| `MidiGenerator_clearCaches` | `0x10015e7f0` | inferred | Clears the arrays/dictionaries at `+0x98`, `+0xc0`, `+0xd8`. |
| `MidiGenerator_generateArrangement` | `0x10015ec60` | inferred | Reads `SongProxy.chordProgression`, builds track/MIDI data and localized messages. |
| `MidiGenerator_generateBassTrack` | `0x100160430` | inferred | Builds MIDI data; references the strings `chord for Bass for key:` and `cannot be played. Unrecognized chord for Bass...`. |
| `MidiGenerator_resetSequencerState` | `0x1001655a0` | confirmed | Resets `drumBreak`, `isFirstMeasureAfterDrumBreak`, all four saved randoms and `previousBar`. |
| `MidiGenerator_selectHarmonyRhythm` | `0x100168160` | confirmed | Builds `[p]<duration>[A|B][n][tran]`, looks up `InstrumentHarmony.rhythms`, picks a variant, expands `m1..m5`/`q1..q5`. |
| `MidiGenerator_handleDrumBreak` | `0x10016a570` | confirmed | Handles `break` style, `drumBreak`, and 5/8, 7/8, 5/4, 7/4 subdivisions. |
| `MidiGenerator_updateDrumBreakState` | `0x10016e5a0` | inferred | Updates the drum-break arrays at `+0x98`/`+0x68`; likely the measure-after-break bookkeeping. |
| `MidiGenerator_isPreStyleContext` | `0x10016ed40` | inferred | Checks style-name families (`Latin/Swing`, `Bossa/Swing`, `Swing To/Four`, `Jazz*`, `Latin*`, `Salsa*`, `Brazil*`, `Blues*`) plus chorus counters; feeds the `p`/`tran` decisions. |
| `MidiGenerator_mapBassPattern` | `0x10016f230` | confirmed | Splits a bass pattern on spaces, parses `Rxx` notes, applies `bassLowerLimit` and rebuilds the hex string. |
| `MidiGenerator_typeMetadata` | `0x10016f5b0` | confirmed | Returns the `MidiGenerator` type metadata via `_objc_opt_self`. |
| `orderHarmonyCandidates` | `0x10015d220` | inferred | Called on the candidate rhythm array immediately before duplicate/overlap filtering; probably orders/shuffles candidates. |

## Shared helpers

| Human name | Address | Confidence | Role / evidence |
|---|---|---:|---|
| `randomIndex` | `0x1001734c0` | confirmed | Returns `0` when `TEST_MODE` is set; otherwise Swift's random integer helper. |
| `selectDrumGroove` | `0x1001743b0` | confirmed | Builds `[p]<meter>[alt]<first|middle|last|stop>[A|B]` and calls `InstrumentDrums_lookupGroove`; logs `Using middle variant` / `Unrecognized rhythm for key`. |
| `hexStringToData` | `0x1001841a0` | inferred | Converts a hex byte string into `Foundation.Data`; used before `Data.append` throughout the MIDI writers. |

## Instruments

| Human name | Address | Confidence | Role / evidence |
|---|---|---:|---|
| `Instrument_isTwoBarGroove` | `0x10005d140` | confirmed | Returns `Instrument +0x50`. |
| `Instrument_keepTwoBarPhraseTogether` | `0x10005d150` | confirmed | Returns `Instrument +0x51`; likely the saved-random reuse gate. |
| `Instrument_hasPreStyle` | `0x10005d160` | confirmed | Returns `Instrument +0x52`; likely the `p`-family gate. |
| `Instrument_userDefaultSetting` | `0x10005d170` | inferred | Reads an `NSUserDefaults` value keyed by the instrument type name. |
| `InstrumentHarmony_configureDefaults` | `0x1001271f0` | inferred | Selects default instrument/setup variants based on the instrument type. |
| `InstrumentHarmony_defaultPatch` | `0x100127260` | inferred | Returns default value `0x32` or a table entry keyed by the instrument setting; analogous to `InstrumentBass_defaultPatch`. |
| `InstrumentHarmony_userDefaultSetting` | `0x100127290` | inferred | Reads a user-default string for the harmony instrument. |
| `InstrumentHarmony_setUserDefaultSetting` | `0x100127440` | confirmed | Writes/removes an `NSUserDefaults` value (`YES`/`NO`/remove) for the harmony instrument. |
| `InstrumentHarmony_embellishHarmoniesDefault` | `0x1001275d0` | confirmed | Returns `InstrumentHarmony +0x60` (`embellishHarmoniesDefault`). |
| `InstrumentHarmony_normalRhythmFallback` | `0x1001275e0` | confirmed | Handles `n` harmony keys (`n1`, `n151`, `p1n`, ...) and returns fallback rhythm strings; asserts on unknown `n` keys. |
| `InstrumentDrums_lookupGroove` | `0x10015c3e0` | confirmed | Dictionary lookup for drum keys with a cache layer. |
| `InstrumentDrums_stopPattern` | `0x10015c660` | confirmed | Returns the `stop` field (`+0x68`/`+0x70`). |
| `InstrumentDrums_drumBreakPattern` | `0x10015c6f0` | inferred | Meter-indexed jump table for drum-break patterns. |
| `InstrumentBass_defaultPatch` | `0x100030aa0` | inferred | Returns `0x1c` or a per-instrument default patch value. |

## Globals and jump tables

Named with `ghidra_scripts/RenameData.java`; canonical list:
`tools/data_names.tsv`.

| Human name | Address | Confidence | Role / evidence |
|---|---|---:|---|
| `gMidiGeneratorShared` | `0x10098d3e8` | confirmed | The `MidiGenerator` singleton instance. |
| `gMidiGeneratorOnce` | `0x1007e6088` | confirmed | `swift_once` token for `MidiGenerator_shared`. |
| `gDrumSampleLibraryShared` | `0x10098d398` | confirmed | Lazy singleton for `DrumSampleLibrary` (used by `InstrumentDrums`). |
| `gDrumSampleLibraryOnce` | `0x1007e6020` | confirmed | `swift_once` token for the drum sample library. |
| `drumBreakJumpTable` | `0x10016e3e8` | confirmed | Meter-indexed dispatch inside `MidiGenerator_handleDrumBreak`. |
| `drumBreakFallbackJumpTable` | `0x10016e3f8` | confirmed | Secondary dispatch in `MidiGenerator_handleDrumBreak`. |
| `drumRoleJumpTable` | `0x100174ce0` | confirmed | Role dispatch (`first`/`middle`/`last`/`stop`) in `selectDrumGroove`. |
| `generateArrangementJumpTable` | `0x10016041c` | inferred | Dispatch indexed by a chord/meter byte in `MidiGenerator_generateArrangement`. |
| `resetSequencerJumpTable` | `0x100168078` | inferred | Dispatch indexed by an instrument byte in `MidiGenerator_resetSequencerState`. |
| `updateDrumBreakJumpTable` | `0x10016ece8` | inferred | Dispatch in `MidiGenerator_updateDrumBreakState`. |

Deliberately left as `DAT_*`:

* Swift once-token cells for unrelated notification/controller singletons.
* Lazy type-metadata cache cells such as `DAT_100883240` and
  `DAT_100882f70` (passed to `swift_getTypeByMangledNameInContext`).
* Generic constants such as `DAT_1004941c8` (the float `1.0`), which
  are not specific to the sequencer.
* String/pattern storage in `__TEXT,__cstring`.

## Still unnamed

These functions are deliberately left as `FUN_*` until their role is
understood: `FUN_10015d3d0` (a pattern-cache reset helper called during
song setup) and the many Swift runtime/dictionary helpers. If a new
function is identified, add it to `function_names.tsv` and re-run
`RenameFunctions.java`; do the same with `data_names.tsv` and
`RenameData.java` for globals.
