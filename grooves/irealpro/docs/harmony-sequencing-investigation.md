# Harmony sequencing investigation

Status: the **key grammar and low-level selection steps** are mapped; the
**chart-context parameters** and the caller are not.

Function: `MidiGenerator_selectHarmonyRhythm` (`0x100168160`, vtable
slot 109).

## Parameter map

| Param | Likely type / role | Evidence | Confidence |
|---|---|---|---|
| `param_1` | unused label/debug id | stored in `local_130`, never read | low |
| `param_2` | `InstrumentHarmony` object | `rhythms` at `+0x58`, owns `+0x108/+0x120/+0x138/+0x1a0` methods | high |
| `param_3` | meter/`TimeSignature` object | `+0x10` meter string compared with `44`/`22`; `+0x18` array | high |
| `param_4` | chord object | name `+0x10/+0x18`, quality `+0x20/+0x28`, bass/inversion `+0x30/+0x38`, duration `+0x40` | high |
| `param_5` | dictionary (override/cache) | looked up with `param_6` via `FUN_1001409b0` before falling back to the style `rhythms` dictionary | medium |
| `param_6` | string key into `param_5` | dictionary lookup key | medium |
| `param_7` | context flag | gates `tran` for Latin/Bossa styles together with `param_8` and duration > 0 | medium |
| `param_8` | context flag | passed to `MidiGenerator_isPreStyleContext`; also drives chorus-counter comparison | medium |
| `param_9` | A/B parity | `B`/`A` = `0x42 - (param_9 & 1)` | high |
| `param_10` | reuse-saved-random flag | if 0, always draw; if 1, reuse a valid saved index | high |
| `param_11` | slash-bass/inversion flag | uses chord `+0x30/+0x38`, SongProxy string at `keySignature`, suffixes `-` | medium |
| `param_12` | normal-rhythm/embellishment flag | passed to `InstrumentHarmony_normalRhythmFallback`; key `contains("n")` branch | medium |
| `param_13` | inout error/log flag | checked `*param_13 == 0`, set to 1 after logging | high |
| `param_14` | error context value | passed to `FUN_1000737d0` on failure | low |
| `param_15` | early-return flag | immediate `return nil` when set | high |
| `param_16` | range end | overlap test `event < param_16`, `param_17 <= event` | high |
| `param_17` | range start | same overlap test; used as the base for the 3/4 midpoint calculation | high |
| `param_18` | position/offset flag | shifts event positions by `+9` or `-3` depending on bar position | medium |
| `param_19` | `SongProxy` | accesses `keySignature` and other fields | high |
| `param_20` | harmony vs harmony2 | selects saved-random pair `+0x120/+0x128` vs `+0x130/+0x138` | high |

## Decision flow (confirmed)

1. If `param_15` → return nil.
2. Detect Latin/Bossa style (for `p`/`tran`) and `"Puerto Rico: Plena"`.
3. Decide `p` prefix:
   - requires `InstrumentHarmony` flag (`+0x138`), duration ≥ 1, and
     `MidiGenerator_isPreStyleContext(param_8)`.
4. Decide `tran`:
   - requires the same instrument flag, `param_7`, Latin/Bossa style,
     duration > 0, and chorus-counter logic with `param_8`.
5. Decide A/B:
   - requires instrument flag (`+0x108`) and duration in range;
   - `param_9` flips B→A.
6. Build the key and look up `param_5[param_6]` first, then the style
   `InstrumentHarmony.rhythms` dictionary.
7. For 4/4 or 2/2 with a 2-beat chord, special `2A` handling.
8. If the key contains `n`, call `InstrumentHarmony_normalRhythmFallback`
   with `param_12`.
9. Filter candidates overlapping `[param_17, param_16)`, using the
   3/4-midpoint calculation and optional `param_18` shift.
10. Reuse or draw a random variant (`param_10`, `param_20`) and store the
    index in both harmony saved-random pairs.
11. Expand the chosen pattern and append MIDI data.

## References

* vtable slot 109: `0x1008c1d08` → `0x100168160`.
* `__LINKEDIT` data reference: `0x1009c292a` (dyld/rebind metadata,
  not a callable table).
* No direct `CALL 0x100168160` and no constant vtable-slot load/call
  site was found (`0x4e0`, `0x4e8`, `0x4f0`, `0x4f8`, `0x500`,
  `0x508`).

## Demo inference results (Blues)

`infer_demo_harmony_keys.py` matches each demo bar's chord onsets
against every rhythm variant.

* Piano → `harmony`, Harmony → `harmony2` consistently.
* 22/24 style-track rows match the prototype exactly.
* A/B alternates **every bar** (`4A 4B 4A 4B ...`), not every two bars.
* `p` is an **initial phrase** in Chicago/Lucille/Muddy (bars 1–4) and
  covers all 24 bars in Shout. This is the main remaining Piano
  mismatch.
* Harmony2 is a separate role; with role-specific comparison, most
  styles are 100% exact. Nola harmony2 is **low confidence** (its onsets
  do not match any extracted variant); Texas Rock harmony2 is
  **family-exact but A/B-ambiguous**.

Implementation now has:

* explicit pre-style windows (`build_plan(pre_bars=...,
  harmony2_pre_bars=...)`) with provisional values in
  `tools/pre_style_windows.json`;
* a separate Harmony2 sequence in the emitter (`Chord-Guitar`).

The same inference now runs over Brazilian and Salsa demos, with
multi-bar pattern offsets. Family coverage is high for many styles, but
exact-key agreement is exploratory because those packs still use
placeholder charts and uncalibrated pre-style windows.

Reports:
[demo-harmony-inference-blues.md](demo-harmony-inference-blues.md),
[demo-harmony-inference-brazilian.md](demo-harmony-inference-brazilian.md),
[demo-harmony-inference-salsa.md](demo-harmony-inference-salsa.md).

## Still open

* The caller of `selectHarmonyRhythm`. Dynamic dispatch through vtable
  slot 109 is the only known route.
* Exact semantics of `param_7`, `param_8`, `param_15`, `param_18`.
* How `param_5`/`param_6` are prepared and whether they are the primary
  lookup path or an override.
* How chart sections, intros/outros and chorus counters become
  `param_7`/`param_8`.
* Demo-level validation of selected keys per bar.

## Next probes

1. Search high-level generation/playback code for the caller (same
   bottleneck as the bass selector).
2. Dynamic trace on macOS of `selectHarmonyRhythm` at 0x100168160 to
   capture argument values for known bars.
3. Infer observed keys from demo chord tracks and compare with the
   prototype's per-segment choices.
