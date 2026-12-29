# Demo validation — Salsa pack

Drum-only slice; bass/chords are not scored until the demo charts are reconstructed. The wrapper uses a placeholder 24-bar C7 chart and compares the first 24 bars. Demo bar 1 is shifted from tick 480 to 0; generated grooves start at 0.

Tolerance: drums/bass ±6 ticks; chords ±40 ticks. Drum and bass match on note number + onset; chord metrics match chord onsets and compare pitch-class sets. When a demo-derived plan exists, the generator uses it and Plan match compares to that plan; otherwise Plan match compares to the generic 8-bar plan.

**In-sample caveat:** the Blues drum plans in `tools/demo_drum_plans.json` are derived from these same demo MIDI files. High drum scores show the transcription matches the demos, not that it generalises to a different song with the same style.

## Drums

| Style | Key | Bars | Tempo | Demo | MMA | TP | FP | FN | Precision | Recall | F1 | Oracle F1 | Best fixed | Plan match | Velocity exact | Duration MAE (t) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cuba: Afro 6/8 | — | 24 | 110 | 1075 | 1073 | 1073 | 0 | 2 | 1.000 | 0.998 | 0.999 | 0.999 | 0.626 | 1.00 | 55% | 5.8 |
| Cuba: Bolero | — | 24 | 90 | 834 | 834 | 834 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.714 | 1.00 | 100% | 10.7 |
| Cuba: Cha Cha Cha | — | 24 | 110 | 488 | 473 | 473 | 0 | 15 | 1.000 | 0.969 | 0.984 | 0.984 | 0.665 | 1.00 | 65% | 17.2 |
| Cuba: Comparsa | — | 24 | 270 | 604 | 604 | 604 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.570 | 1.00 | 100% | 24.6 |
| Cuba: Danzon | — | 24 | 110 | 431 | 424 | 424 | 0 | 7 | 1.000 | 0.984 | 0.992 | 0.992 | 0.567 | 1.00 | 100% | 28.7 |
| Cuba: Guajira | — | 24 | 90 | 838 | 838 | 838 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.894 | 1.00 | 100% | 11.1 |
| Cuba: Guaracha | — | 24 | 220 | 807 | 807 | 779 | 28 | 28 | 0.965 | 0.965 | 0.965 | 0.965 | 0.532 | 1.00 | 97% | 9.6 |
| Cuba: Mambo | — | 24 | 180 | 580 | 580 | 568 | 12 | 12 | 0.979 | 0.979 | 0.979 | 0.979 | 0.644 | 1.00 | 77% | 21.3 |
| Cuba: Mozambique | — | 24 | 220 | 600 | 600 | 600 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.526 | 1.00 | 100% | 11.1 |
| Cuba: Rumba Guaguanco | — | 24 | 210 | 425 | 425 | 425 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.534 | 1.00 | 94% | 34.4 |
| Cuba: Son Montuno 2–3 | — | 24 | 180 | 804 | 804 | 776 | 28 | 28 | 0.965 | 0.965 | 0.965 | 0.965 | 0.580 | 1.00 | 97% | 9.0 |
| Cuba: Son Montuno 3–2 | — | 24 | 180 | 819 | 819 | 791 | 28 | 28 | 0.966 | 0.966 | 0.966 | 0.966 | 0.539 | 1.00 | 98% | 10.2 |
| Cuba: Songo | — | 24 | 200 | 580 | 579 | 579 | 0 | 1 | 1.000 | 0.998 | 0.999 | 0.999 | 0.493 | 1.00 | 100% | 55.1 |
| Cuba: Timba | — | 24 | 200 | 831 | 831 | 831 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.465 | 1.00 | 100% | 7.0 |
| Dominican Republic: Merengue | — | 24 | 260 | 423 | 418 | 418 | 0 | 5 | 1.000 | 0.988 | 0.994 | 0.994 | 0.466 | 1.00 | 100% | 24.7 |
| Puerto Rico: Bomba | — | 24 | 200 | 645 | 624 | 624 | 0 | 21 | 1.000 | 0.967 | 0.984 | 0.984 | 0.591 | 1.00 | 56% | 8.6 |
| Puerto Rico: Plena | — | 24 | 260 | 450 | 432 | 432 | 0 | 18 | 1.000 | 0.960 | 0.980 | 0.980 | 0.538 | 1.00 | 82% | 10.1 |

Mean actual F1: **0.989**; mean oracle F1: **0.989**; mean plan/variant match: **1.00** across 17 styles.

The generator now applies the demo-derived bar plan for these styles, so actual and oracle scores coincide. Precision is 1.0 for most styles; the remaining recall gap is demo notes absent from every single variant (or crossing bar boundaries), not a plan-selection issue.

See P0-2 in TODO.md for the next steps (Brazilian/Salsa demos, cross-validation, regression thresholds).
