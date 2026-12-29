# Demo validation — Brazilian pack

Drum-only slice; bass/chords are not scored until the demo charts are reconstructed. The wrapper uses a placeholder 24-bar C7 chart and compares the first 24 bars. Demo bar 1 is shifted from tick 480 to 0; generated grooves start at 0.

Tolerance: drums/bass ±6 ticks; chords ±40 ticks. Drum and bass match on note number + onset; chord metrics match chord onsets and compare pitch-class sets. When a demo-derived plan exists, the generator uses it and Plan match compares to that plan; otherwise Plan match compares to the generic 8-bar plan.

**In-sample caveat:** the Blues drum plans in `tools/demo_drum_plans.json` are derived from these same demo MIDI files. High drum scores show the transcription matches the demos, not that it generalises to a different song with the same style.

## Drums

| Style | Key | Bars | Tempo | Demo | MMA | TP | FP | FN | Precision | Recall | F1 | Oracle F1 | Best fixed | Plan match | Velocity exact | Duration MAE (t) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Afoxe | — | 24 | 200 | 582 | 567 | 567 | 0 | 15 | 1.000 | 0.974 | 0.987 | 0.987 | 0.577 | 1.00 | 100% | 29.5 |
| Baiao | — | 24 | 200 | 560 | 556 | 556 | 0 | 4 | 1.000 | 0.993 | 0.996 | 0.996 | 0.674 | 1.00 | 100% | 15.9 |
| Bossa Ballad | — | 24 | 80 | 508 | 486 | 486 | 0 | 22 | 1.000 | 0.957 | 0.978 | 0.978 | 0.774 | 1.00 | 97% | 129.3 |
| Bossa Cha | — | 24 | 140 | 300 | 279 | 279 | 0 | 21 | 1.000 | 0.930 | 0.964 | 0.964 | 0.925 | 1.00 | 94% | 69.1 |
| Bossa Nova | — | 24 | 140 | 504 | 480 | 480 | 0 | 24 | 1.000 | 0.952 | 0.976 | 0.976 | 0.686 | 1.00 | 95% | 14.7 |
| Maracatu | — | 24 | 180 | 915 | 855 | 843 | 12 | 72 | 0.986 | 0.921 | 0.953 | 0.953 | 0.768 | 1.00 | 60% | 12.8 |
| Partido Alto | — | 24 | 180 | 391 | 417 | 288 | 129 | 103 | 0.691 | 0.737 | 0.713 | 0.713 | 0.411 | 1.00 | 89% | 60.0 |
| Samba | — | 24 | 180 | 365 | 358 | 358 | 0 | 7 | 1.000 | 0.981 | 0.990 | 0.990 | 0.728 | 1.00 | 97% | 41.8 |
| Samba Brush | — | 24 | 180 | 384 | 384 | 384 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.654 | 1.00 | 99% | 56.5 |
| Samba Fast | — | 24 | 250 | 360 | 356 | 354 | 2 | 6 | 0.994 | 0.983 | 0.989 | 0.989 | 0.725 | 1.00 | 92% | 47.7 |
| Samba Percussion | — | 24 | 200 | 1118 | 1115 | 1115 | 0 | 3 | 1.000 | 0.997 | 0.999 | 0.999 | 0.687 | 1.00 | 100% | 17.3 |

Mean actual F1: **0.959**; mean oracle F1: **0.959**; mean plan/variant match: **1.00** across 11 styles.

The generator now applies the demo-derived bar plan for these styles, so actual and oracle scores coincide. Precision is 1.0 for most styles; the remaining recall gap is demo notes absent from every single variant (or crossing bar boundaries), not a plan-selection issue.

See P0-2 in TODO.md for the next steps (Brazilian/Salsa demos, cross-validation, regression thresholds).
