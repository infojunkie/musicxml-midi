# Bass register investigation

Question: how does iReal choose the octave of bass notes, and can the
mirror reproduce it without per-style manual octave settings?

## App-side machinery

`MidiGenerator_generateArrangement` sets `MidiGenerator.bassLowerLimit`
(`+0xf0`) from `InstrumentBass_defaultPatch()` (`FUN_100030aa0`).

`InstrumentBass_defaultPatch` returns one of:

```
24, 26, 28, 31   (table at 0x1004966a8; default fallback 28)
```

`MidiGenerator_mapBassPattern` (`FUN_10016f230`) takes a raw bass line
and, for every `Rxx` token, computes a MIDI note from the token plus an
offset. If the note is below `bassLowerLimit`, it adds 12 and retries.
It only **raises** notes; it does not choose a lower octave.

So register depends on two upstream choices:

1. the **root/bass note** supplied for the chord;
2. which bass line/variant was selected, because the first `R` value can
   be `R18` (root), `R1F` (fifth below), `R24` (root+12), etc.

## Demo evidence

For each Blues demo, compare the first bass note with the first `R`
value of the line our prototype selected for bar 1. The inferred root
is `demoFirstNote - (Rvalue - 0x18)`.

| Style | Key | Prototype line | First R | Demo first | Inferred root |
|---|---|---:|---:|---:|---:|
| Chicago Shuffle | A | `4dominant` | 0 | 33 | **33** |
| Flat Tire | B | `4dominant` | 0 | 35 | **35** |
| Funky | E | `4dominant` | +12 | 40 | **28** |
| Gospel | F | `4root5` | +12 | 41 | **29** |
| Lucille | Bb | `4major` | 0 | 34 | **34** |
| Muddy | D | `4dominant` | 0 | 38 | **38** |
| Nola | G | `4dominant` | 0 | 31 | **31** |
| Shout | Bb | `4root` | +12 | 34 | 22 |
| Stax | Db | `4dominantA` | +12 | 37 | 25 |
| Slo-Mo | A | `4root5` | +12 | 33 | 21 |
| Mo-Slo | B | `4root5` | +12 | 35 | 23 |
| Texas Rock | A | `4dominant` | +12 | 33 | 21 |

Observations:

* Lines whose first `R` is `R18` give valid roots in **31–38**
  (G1–D2). This is consistent with a `bassLowerLimit` around 28–31.
* Lines whose first `R` is `R24` (root+12) infer roots **below 28** for
  Shout/Stax/Slo-Mo/Mo-Slo/Texas. The app likely selects a different
  line/variant for those styles (one starting at `R18`), or uses a
  different bass note for the bar.
* For Funky/Gospel, `R24` with inferred root 28/29 is plausible: the
  app can place the root at E1/F1, then `R24` lands at E2/F2, matching
  the demo’s first note.

## What this means

The register is not a global style octave and not a property of the
32-character prefix. It is a consequence of the **selected bass line
plus the chord’s bass note**, constrained by `bassLowerLimit` (28/31).

A faithful mirror therefore needs one of:

1. the app-side bass selector (quality → group → line → variant), so we
   know the line’s first `R` value; or
2. a deterministic bass-note rule that chooses the root octave from the
   selected line and `bassLowerLimit`.

The current prototype keeps `--bass-octave` as a validation override.
The `4root`/`4root5`-style lines that start on `R18` are the best
candidates for a register-independent first pass.
