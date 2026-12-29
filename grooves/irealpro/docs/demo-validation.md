# Demo validation — Blues pack

Drum, bass and chord baseline. Demo bar 1 is shifted from tick 480 to 0; generated grooves start at 0. Demos carry no useful key-signature metadata, so each demo key is inferred by matching its piano pitch classes to transpositions of the Crossroads form; the wrapper chart is transposed accordingly.

Tolerance: drums/bass ±6 ticks; chords ±40 ticks. Drum and bass match on note number + onset; chord metrics match chord onsets and compare pitch-class sets. When a demo-derived plan exists, the generator uses it and Plan match compares to that plan; otherwise Plan match compares to the generic 8-bar plan.

**In-sample caveat:** the Blues drum plans in `tools/demo_drum_plans.json` are derived from these same demo MIDI files. High drum scores show the transcription matches the demos, not that it generalises to a different song with the same style.

## Drums

| Style | Key | Bars | Tempo | Demo | MMA | TP | FP | FN | Precision | Recall | F1 | Oracle F1 | Best fixed | Plan match | Velocity exact | Duration MAE (t) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Chicago Shuffle | A | 12 | 90 | 216 | 216 | 216 | 0 | 0 | 1.000 | 1.000 | 1.000 | 0.979 | 0.755 | 1.00 | 100% | 0.0 |
| Flat Tire | B | 12 | 120 | 244 | 233 | 233 | 0 | 11 | 1.000 | 0.955 | 0.977 | 0.977 | 0.839 | 1.00 | 69% | 81.0 |
| Funky | E | 12 | 105 | 219 | 207 | 207 | 0 | 12 | 1.000 | 0.945 | 0.972 | 0.972 | 0.965 | 1.00 | 100% | 102.7 |
| Gospel | F | 24 | 200 | 456 | 433 | 433 | 0 | 23 | 1.000 | 0.950 | 0.974 | 0.974 | 0.966 | 1.00 | 100% | 108.3 |
| Lucille | Bb | 12 | 75 | 232 | 223 | 223 | 0 | 9 | 1.000 | 0.961 | 0.980 | 0.980 | 0.697 | 1.00 | 96% | 33.9 |
| Mo-Slo | B | 12 | 40 | 198 | 187 | 187 | 0 | 11 | 1.000 | 0.944 | 0.971 | 0.971 | 0.714 | 1.00 | 100% | 9.4 |
| Muddy | D | 12 | 75 | 175 | 165 | 165 | 0 | 10 | 1.000 | 0.943 | 0.971 | 0.971 | 0.749 | 1.00 | 100% | 89.5 |
| Nola | G | 12 | 120 | 236 | 225 | 225 | 0 | 11 | 1.000 | 0.953 | 0.976 | 0.976 | 0.911 | 1.00 | 100% | 228.7 |
| Shout | Bb | 24 | 260 | 218 | 217 | 217 | 0 | 1 | 1.000 | 0.995 | 0.998 | 0.998 | 0.986 | 1.00 | 100% | 124.7 |
| Slo-Mo | A | 12 | 40 | 260 | 257 | 253 | 4 | 7 | 0.984 | 0.973 | 0.979 | 0.979 | 0.957 | 1.00 | 100% | 109.9 |
| Stax | Db | 12 | 90 | 180 | 168 | 168 | 0 | 12 | 1.000 | 0.933 | 0.966 | 0.966 | 0.937 | 1.00 | 100% | 104.3 |
| Texas Rock | A | 24 | 120 | 303 | 279 | 279 | 0 | 24 | 1.000 | 0.921 | 0.959 | 0.959 | 0.924 | 1.00 | 100% | 15.4 |

Mean actual F1: **0.977**; mean oracle F1: **0.975**; mean plan/variant match: **1.00** across 12 styles.

The generator now applies the demo-derived bar plan for these styles, so actual and oracle scores coincide. Precision is 1.0 for most styles; the remaining recall gap is demo notes absent from every single variant (or crossing bar boundaries), not a plan-selection issue.

## Bass

| Style | Key | Demo notes | MMA notes | Exact F1 | Onset F1 | Pitch-class accuracy | Velocity exact | Duration MAE (t) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Chicago Shuffle | A | 84 | 84 | 1.000 | 1.000 | 1.000 | 100% | 0.0 |
| Flat Tire | B | 96 | 84 | 0.267 | 0.933 | 0.286 | 0% | 300.0 |
| Funky | E | 96 | 84 | 0.267 | 0.933 | 0.571 | 100% | 80.0 |
| Gospel | F | 53 | 48 | 0.000 | 0.951 | 0.500 | 0% | None |
| Lucille | Bb | 60 | 48 | 0.222 | 0.889 | 0.250 | 100% | 0.0 |
| Mo-Slo | B | 66 | 48 | 0.842 | 0.842 | 1.000 | 100% | 25.7 |
| Muddy | D | 80 | 72 | 0.263 | 0.737 | 0.357 | 80% | 40.0 |
| Nola | G | 60 | 48 | 0.204 | 0.889 | 0.229 | 100% | 600.0 |
| Shout | Bb | 72 | 72 | 0.000 | 0.333 | 0.917 | 0% | None |
| Slo-Mo | A | 52 | 24 | 0.316 | 0.368 | 0.857 | 100% | 306.7 |
| Stax | Db | 66 | 48 | 0.175 | 0.842 | 0.250 | 100% | 51.0 |
| Texas Rock | A | 96 | 72 | 0.262 | 0.857 | 0.306 | 100% | 40.0 |

Mean bass: exact F1 **0.318**, onset F1 **0.798**, pitch-class accuracy **0.544**.

Bass rhythm already aligns well for most styles; exact pitch is low because the generator uses one `4root` line per style. The demos use quality-specific lines with approach/chromatic notes and different registers (see P2-1/P2-2).

## Chords

| Style | Key | Piano onset F1 | Piano PC Jaccard | Piano PC exact | Harmony onset F1 | Harmony PC Jaccard | Harmony PC exact |
|---|---|---:|---:|---:|---:|---:|---:|
| Chicago Shuffle | A | 0.525 | 0.524 | 10% | 0.804 | 0.388 | 19% |
| Flat Tire | B | 0.800 | 0.950 | 80% | 1.000 | 0.812 | 25% |
| Funky | E | 0.667 | 0.979 | 92% | 1.000 | 0.398 | 9% |
| Gospel | F | 0.600 | 0.778 | 44% | 0.600 | 0.958 | 83% |
| Lucille | Bb | 1.000 | 0.979 | 92% | 0.750 | 0.535 | 14% |
| Mo-Slo | B | 1.000 | 0.979 | 92% | 0.727 | 0.896 | 58% |
| Muddy | D | 0.594 | 0.676 | 53% | 0.673 | 0.431 | 5% |
| Nola | G | 1.000 | 0.829 | 54% | 0.250 | 0.847 | 58% |
| Shout | Bb | 0.286 | 0.795 | 58% | 0.923 | 0.815 | 46% |
| Slo-Mo | A | 0.667 | 0.979 | 92% | 0.454 | 0.830 | 64% |
| Stax | Db | 1.000 | 0.887 | 75% | 1.000 | 0.804 | 42% |
| Texas Rock | A | 1.000 | 0.908 | 83% | 0.875 | 0.805 | 39% |

Mean chords: Piano onset F1 **0.762**, PC Jaccard **0.855**; Harmony onset F1 **0.755**, PC Jaccard **0.710**.

Chord onsets and pitch classes improve substantially once the demo key is inferred and the chart transposed. The remaining gap is chord-variant selection and voicing, especially on the hand-tuned Chicago file, whose chord voicings were deliberately not copied (P1-3/P1-4).

See P0-2 in TODO.md for the next steps (Brazilian/Salsa demos, cross-validation, regression thresholds).
