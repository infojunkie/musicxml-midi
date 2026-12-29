# Per-song validation: Crossroads and the Blues demos

First end-to-end check of the per-song emitter against a bundled demo.

Command:

```bash
python3 tools/validate_song_mma.py \
  --style BluesChicagoShuffle \
  --chart ../../crossroads.mma --bars 12 \
  --tempo 90 --key A \
  --demo ".../Resources/Blues-Chicago Shuffle.mid" \
  --json /tmp/song-validation.json
```

The demo is aligned by dropping its 480-tick bar-1 offset. Drums use
event F1; bass uses exact/onset/pitch-class metrics; chords compare the
generated `Chord-Piano` track with the demo's Piano+Harmony events.

## Seed sensitivity (same chart/style)

| Seed | Drum F1 | Bass exact F1 | Bass onset F1 | Bass PC acc. | Chord onset F1 | Chord PC Jaccard |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.7763 | 0.7643 | 0.9172 | 0.8333 | 0.5152 | 0.6618 |
| 2 | 0.7573 | 0.7643 | 0.9172 | 0.8333 | 0.5860 | 0.5707 |
| 3 | 0.7475 | 0.7643 | 0.9172 | 0.8333 | 0.6846 | 0.6029 |
| 4 | 0.8157 | 0.7643 | 0.9172 | 0.8333 | 0.6923 | 0.6389 |
| 5 | 0.8449 | 0.7643 | 0.9172 | 0.8333 | 0.5621 | 0.5814 |

Observations:

* Drum F1 varies by seed (0.75–0.84) because the prototype draws a
  random drum variant from the selected key's array. This is the
  expected seed-sensitivity signal, not a stable deterministic score.
* Bass rhythm is stable: onset F1 0.917, because the selected line
  family/duration is deterministic for this chart. Exact pitch and
  pitch-class accuracy are lower (0.764 / 0.833), reflecting MMA's
  quality-independent `Rxx` mapping and register.
* Chords vary more (onset 0.52–0.69). The generated track plays full
  MMA voicings while the demo splits Piano and Harmony, so this is a
  role/voicing gap as well as a rhythm-selection gap.

## Blues demo suite (seed 1)

Reproduce with:

```bash
python3 tools/validate_song_suite.py --pack Blues --seed 1 \
  --out ../song-validation-blues.md
```

All Blues demos use the Crossroads form (repeated to 24 bars for the
24-bar songs) and are transposed to the demo key.

| Style | Drum F1 | Bass exact F1 | Bass onset F1 | Bass PC | Chord onset F1 | Chord PC |
|---|---:|---:|---:|---:|---:|---:|
| Chicago Shuffle | 0.806 | 0.701 | 0.917 | 0.833 | 0.738 | 0.618 |
| Flat Tire | 0.838 | 0.541 | 0.928 | 1.000 | 0.995 | 0.854 |
| Funky | 0.954 | 0.464 | 0.928 | 0.857 | 0.917 | 0.513 |
| Gospel | 0.945 | 0.345 | 0.909 | 0.700 | 0.995 | 0.683 |
| Lucille | 0.678 | 0.807 | 0.881 | 1.000 | 0.836 | 0.590 |
| Mo-Slo | 0.714 | 0.403 | 0.807 | 0.979 | 0.772 | 0.801 |
| Muddy | 0.736 | 0.521 | 0.824 | 0.632 | 0.792 | 0.587 |
| Nola | 0.861 | 0.807 | 0.881 | 0.917 | 0.796 | 0.881 |
| Shout | 0.365 | 0.000 | 0.331 | 0.708 | 0.997 | 0.698 |
| Slo-Mo | 0.927 | 0.135 | 0.674 | 0.967 | 0.759 | 0.756 |
| Stax | 0.920 | 0.221 | 0.945 | 0.650 | 0.995 | 0.887 |
| Texas Rock | 0.384 | 0.024 | 0.852 | 0.472 | 0.915 | 0.644 |

Observations:

* Drums are strong for most styles (0.71–0.95). Shout and Texas Rock are
  low; both are 24-bar demos, so the repeated Crossroads form is the
  first suspect, followed by variant selection.
* Bass onset rhythm is strong for Flat Tire/Funky/Gospel/Stax, but
  exact-pitch F1 collapses for several styles. At least part of this is
  a **register** issue: the Funky demo bass spans MIDI 28–40; the
  emitter's default `Octave 3` produces 40–52. Re-running Funky with
  `--bass-octave 2` gives the exact 28–40 range and raises bass exact
  F1 from 0.000 to 0.796. Chicago/Flat Tire/Lucille/Nola/Muddy instead
  need octave 3, so bass register is style-dependent and not yet
  modeled from the app data.
* A fixed “root in C1–B1” rule (octave 2 plus a +12 shift for G–B
  roots) was tested and rejected: it fixes Funky’s register but drops
  Flat Tire/Lucille by an octave. The 32-character pattern prefix was
  also ruled out; see `bass-register-investigation.md` and
  `pattern-prefix-investigation.md`.
* Chord onset F1 is now high for most styles (0.74–0.997) because the
  emitter produces separate `Chord-Piano` and `Chord-Guitar` tracks and
  the validator compares their combined onsets with the demo
  Piano+Harmony tracks. Pitch-class Jaccard is lower (0.51–0.89)
  because the two guitar/piano voicings differ from iReal's generated
  voicings.

## Caveats

* One chart (Crossroads), one pack (Blues); Brazilian/Salsa/Jazz/Pop
  charts are not reconstructed yet.
* The prototype uses the data-driven key grammars; the app's exact
  bass selector and the remaining harmony parameters are not fully
  reversed.
* Chord and bass patterns are one-per-bar in MMA, so multi-chord bars
  use the longest segment's variant.
* Bass register is fixed to MMA `Octave 3` by default; the demos show a
  style-dependent octave (Funky/Gospel/Stax/Texas benefit from octave
  2). `--bass-octave` exists for experiments, but the app rule is not
  modeled yet.
* The 480 PPQ patch is still in place.

This is a baseline for the mirror, not a generalisation score. The next
step is to run the same script over the other bundled demos and compare
role agreement/likelihood, not just exact F1.
