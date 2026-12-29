# Bass pattern prefix investigation

Question: does the fixed prefix before the MIDI body encode the bass
octave/register (or other playback information)?

Short answer: **no evidence for octave or register data**. The prefix is
a fixed 32-character header/continuation area whose content varies and
which does not decode as the start of the body stream.

## Measurements

Across all extracted pattern variants:

| Body start | Count |
|---|---:|
| character 32 | 24,599 |
| character 28 | 477 |
| character 26 | 40 |
| character 31 | 39 |
| no NUL | 390 |

For the normal case the pattern string is exactly:

```
[32-character prefix/header] [NUL padding] [MIDI body]
```

The body always starts at character 32 when the NUL run ends there, so
the prefix is a fixed-width **textual header**, not a 32-byte MIDI
prelude. (Token widths vary because of placeholders such as `R18` and
`m1`.)

## What the prefix contains

Examples:

```
BluesFunky bass 0      : 'q5 40 00 90 30 00 78 80 30 40'
BluesFlatTire bass 0   : '0 m2 40 00 m3 40 00 m4 40'
BluesChicagoShuffle 0  : ' 28 81 70 89 2A 00'
BluesGospel bass 0     : '3 40 00 m4 40 00 m5 40'
```

Observations:

* The tokens look like MIDI fragments (`status`, `data`, delta bytes)
  plus `m1..m5`/`q1..q5` placeholder tokens.
* The **same prefix can occur in different instruments of the same
  style**. `BluesFunky` bass `0` and harmony `4B` both start with
  `q5 40 00 90 30 00 78 80 30 40`. The prefix is therefore not
  instrument-specific and cannot be a bass octave field.
* Prefixes do not separate the demo octave groups. Styles that need
  MMA octave 2 (Funky, Gospel, Shout, Slo-Mo, Stax, Texas Rock) and
  octave 3 (Chicago, Flat Tire, Lucille, Mo-Slo, Muddy, Nola) both use
  a mix of 16/19/22/25/28-character prefixes with the same token kinds.

## Decoding tests

* Decoding the prefix alone usually produces no events or a single
  orphan event; it is not a clean standalone MIDI fragment.
* Replacing NULs with `00` and decoding prefix+body as one stream
  fails; the prefix is not the beginning of the body stream.
* The body alone decodes cleanly (with the existing status-first
  fallback), which is why `decode()` skips the prefix.

## Consequence for the mirror

The prefix should **not** be composed with the body. The correct
treatment is:

* ignore the prefix for playback;
* treat patterns whose body is empty/short as fragments and use the
  existing fallback paths;
* model bass register from the app's bass-limit logic (lowest root
  around C1, with `bassLowerLimit`/`MidiGenerator_mapBassPattern`), not
  from the prefix.

This closes the “32-byte prefix encodes a tail/continuation” hypothesis
for bass. The register gap remains a separate problem, documented in
[song-validation.md](song-validation.md).
