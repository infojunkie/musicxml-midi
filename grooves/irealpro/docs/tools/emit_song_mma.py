#!/usr/bin/env python3
"""Emit a per-song MMA arrangement from the prototype sequencer plan.

Unlike ``generate_mma_grooves.py`` (one groove per style), this emits one
``.mma`` per song: the selected style's pattern definitions plus an
explicit per-bar ``Sequence`` for harmony, drums and bass. MMA renders the
result; it does not choose the sequence.

Usage:
    python3 emit_song_mma.py --style BluesShout \
        --chart ../../crossroads.mma --bars 12 --out /tmp/crossroads.mma
"""
import argparse
import os
import sys
from collections import defaultdict

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

import generate_mma_grooves as gen
import ireal_sequencer as seq


def raw_harmony(style, key, index):
    return style["patterns"]["harmony"]["rhythms"][key][index]


def raw_harmony2(style, key, index):
    return style["patterns"]["harmony2"]["rhythms"][key][index]


def raw_bass(style, key, index):
    return style["patterns"]["bass"]["lines"][key][index]


def raw_drums(style, key, index):
    return style["patterns"]["drums"]["grooves"][key][index]


def harmony_definition(raw):
    groups = gen.clamp_groups(gen.chord_groups(raw))
    if not groups:
        return "1 1920t 80"
    return gen.chord_pattern(groups)


# With MMA's "Octave 3", the chord-root pitch for E/F/F# is one octave
# above iReal's bassLowerLimit=28 register; those roots need a "-"
# modifier on every degree.
LOWER_OCTAVE_PCS = {4, 5, 6}
NOTE_PC = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
    "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}


def bass_definition(raw, lower_octave=False):
    groups = gen.bass_groups(raw)
    if not groups:
        return "1 1920t 1 80"
    if lower_octave:
        groups = [(t, d, tok + "-", v) for t, d, tok, v in groups]
    return gen.bass_pattern(groups)


def drum_definitions(raw):
    """Return note -> MMA pattern body for one drum groove."""
    out = {}
    for note, events in gen.drum_groups(raw).items():
        body = []
        for start, dur, vel in events:
            body.append(f"{gen.fmt_pos(start)} {gen.dur_token(dur)} {vel}")
        if body:
            out[note] = " ; ".join(body)
    return out


def emit(style, plan, out_path, tempo=120, key_sig=None, meter="4/4",
         bass_octave=3):
    if key_sig is None:
        key_sig = plan[0]["segments"][0]["root"] or "C"
    bars = len(plan)

    chord_names = {}
    chord_bodies = {}
    guitar_names = {}
    guitar_bodies = {}
    bass_names = {}
    bass_bodies = {}
    drum_names = {}          # (key, variant, note) -> name
    drum_bodies = {}         # name -> body
    drum_tracks = defaultdict(lambda: [None] * bars)
    chord_seq = []
    guitar_seq = []
    bass_seq = []
    all_drum_notes = set()

    for i, row in enumerate(plan):
        # Harmony: one pattern per bar; choose the longest chord segment.
        seg = max(row["segments"], key=lambda s: (s["duration"], -s["beat"]))
        hkey, hidx = seg["harmonyKey"], seg["harmonyVariantIndex"]
        if hkey is None:
            chord_seq.append("z")
        else:
            tag = (hkey, hidx)
            if tag not in chord_names:
                name = "H%d" % (len(chord_names) + 1)
                chord_names[tag] = name
                chord_bodies[name] = harmony_definition(
                    raw_harmony(style, hkey, hidx))
            chord_seq.append(chord_names[tag])

        # Harmony2 / guitar: separate sequence when the style has one.
        gkey, gidx = seg.get("harmony2Key"), seg.get("harmony2VariantIndex")
        if gkey is None:
            guitar_seq.append("z")
        else:
            tag = (gkey, gidx)
            if tag not in guitar_names:
                name = "G%d" % (len(guitar_names) + 1)
                guitar_names[tag] = name
                guitar_bodies[name] = harmony_definition(
                    raw_harmony2(style, gkey, gidx))
            guitar_seq.append(guitar_names[tag])

        # Bass: one pattern per bar; choose the longest chord segment.
        bkey, bidx = seg["bassKey"], seg["bassVariantIndex"]
        if bkey is None:
            bass_seq.append("z")
        else:
            lower = NOTE_PC.get(seg["root"], 0) in LOWER_OCTAVE_PCS
            tag = (bkey, bidx, lower)
            if tag not in bass_names:
                name = "B%d" % (len(bass_names) + 1)
                bass_names[tag] = name
                bass_bodies[name] = bass_definition(
                    raw_bass(style, bkey, bidx), lower)
            bass_seq.append(bass_names[tag])

        # Drums ---------------------------------------------------------
        dkey, didx = row["drumKey"], row["drumVariantIndex"]
        if dkey is None:
            for note in all_drum_notes:
                drum_tracks[note][i] = "z"
            continue
        per_note = drum_definitions(raw_drums(style, dkey, didx))
        for note, body in per_note.items():
            all_drum_notes.add(note)
            tag = (dkey, didx, note)
            if tag not in drum_names:
                name = "D%d_N%d" % (len(drum_names) + 1, note)
                drum_names[tag] = name
                drum_bodies[name] = body
            drum_tracks[note][i] = drum_names[tag]
    # fill gaps
    for note in all_drum_notes:
        drum_tracks[note] = [x if x else "z" for x in drum_tracks[note]]

    lines = []
    lines.append(f"// iReal Pro song: {style['class']}")
    lines.append(f"// Style: {style['pack']} / {style['name']}")
    lines.append("// Generated by docs/tools/emit_song_mma.py")
    lines.append("// Explicit per-bar Sequence; MMA does not select patterns.")
    lines.append("// Bars with several chords use the longest chord's "
                 "harmony/bass variant.")
    lines.append("")
    lines.append("SeqClear")
    lines.append(f"SeqSize {bars}")
    lines.append("TimeSig " + meter)
    lines.append("Time 4")
    lines.append(f"Tempo {tempo}")
    lines.append(f"KeySig {key_sig}")
    lines.append("")

    for name, body in drum_bodies.items():
        lines.append(f"Drum Define {name} {body}")
    for name, body in chord_bodies.items():
        lines.append(f"Chord Define {name} {body}")
    for name, body in guitar_bodies.items():
        lines.append(f"Chord Define {name} {body}")
    for name, body in bass_bodies.items():
        lines.append(f"Bass Define {name} {body}")
    lines.append("")

    for note in sorted(all_drum_notes):
        lines.append(f"Begin Drum-N{note}")
        lines.append(f"    Tone {note}")
        lines.append("    Articulate 100")
        lines.append("    Sequence " + " ".join(drum_tracks[note]))
        lines.append("End")
        lines.append("")

    lines.append("Begin Chord-Piano")
    lines.append("    Voice Piano1")
    lines.append("    Octave 5")
    lines.append("    Voicing Mode=Optimal")
    lines.append("    Articulate 100")
    lines.append("    Sequence " + " ".join(chord_seq))
    lines.append("End")
    lines.append("")

    if any(x != "z" for x in guitar_seq):
        lines.append("Begin Chord-Guitar")
        lines.append("    Voice JazzGuitar")
        lines.append("    Octave 5")
        lines.append("    Voicing Mode=Optimal")
        lines.append("    Articulate 100")
        lines.append("    Sequence " + " ".join(guitar_seq))
        lines.append("End")
        lines.append("")

    lines.append("Begin Bass")
    lines.append("    Voice AcousticBass")
    lines.append(f"    Octave {bass_octave}")
    lines.append("    Articulate 100")
    lines.append("    Sequence " + " ".join(bass_seq))
    lines.append("End")
    lines.append("")

    for row in plan:
        tokens = []
        for seg in row["segments"]:
            tokens.append(seg["chord"])
            # MMA fills each token for one beat; repeat with "/" for a
            # longer chord. 1.5-beat chords are approximated as 2 beats.
            repeats = int(round(seg["duration"])) - 1
            tokens.extend(["/"] * max(0, repeats))
        lines.append(f"{row['bar']} " + " ".join(tokens))
    lines.append("")

    with open(out_path, "w") as fh:
        fh.write("\n".join(lines))
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", required=True, metavar="CLASS")
    ap.add_argument("--chart", required=True, metavar="PATH")
    ap.add_argument("--out", required=True, metavar="PATH")
    ap.add_argument("--bars", type=int, default=None)
    ap.add_argument("--meter", default="44")
    ap.add_argument("--tempo", type=int, default=120)
    ap.add_argument("--key", default=None)
    ap.add_argument("--bass-octave", type=int, default=3)
    ap.add_argument("--pre-bars", type=int, default=None,
                    help="bars 1..N use the pre-style harmony family")
    ap.add_argument("--h2-pre-bars", type=int, default=None,
                    help="same for Harmony2")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--test-mode", action="store_true")
    args = ap.parse_args()

    _, styles = seq.load_styles()
    style = styles.get(args.style)
    if style is None:
        raise SystemExit(f"unknown style class: {args.style}")
    chart = seq.parse_chart(args.chart, args.bars)
    windows = seq.style_pre_windows(style["class"])
    pre_bars = args.pre_bars
    h2_pre_bars = args.h2_pre_bars
    if pre_bars is None:
        pre_bars = windows.get("harmony", 0)
    if h2_pre_bars is None:
        h2_pre_bars = windows.get("harmony2", 0)
    plan = seq.build_plan(style, chart, args.meter, args.seed,
                          args.test_mode, pre_bars, h2_pre_bars)
    emit(style, plan, args.out, args.tempo, args.key,
         "4/4" if args.meter == "44" else args.meter, args.bass_octave)
    print(f"wrote {args.out} ({len(plan)} bars)")


if __name__ == "__main__":
    main()
