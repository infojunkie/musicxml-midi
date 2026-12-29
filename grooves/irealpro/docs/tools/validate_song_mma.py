#!/usr/bin/env python3
"""Generate a per-song .mma and compare its render with a bundled demo.

This is the per-song counterpart to ``validate_against_demos.py`` (which
renders a style groove over a wrapper chart). It:
  1. builds the plan and emits a self-contained .mma;
  2. renders it with MMA;
  3. aligns the demo at its 480-tick bar-1 offset;
  4. reports drum event F1, bass note metrics, and chord onset/PC metrics.

Usage:
    python3 validate_song_mma.py --style BluesChicagoShuffle \
      --chart ../../crossroads.mma --bars 12 --tempo 90 --key A \
      --demo ".../Resources/Blues-Chicago Shuffle.mid"
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

import emit_song_mma
import ireal_sequencer as seq
import validate_against_demos as val

MMA = "/home/kratib/src/infojunkie/musicxml-midi/mma/mma.py"


def repeat_chart(chart, bars):
    """Repeat the chart form to the requested bar count."""
    if bars <= len(chart):
        return chart[:bars]
    out = []
    for i in range(bars):
        src = chart[i % len(chart)]
        bar = {
            "bar": i + 1,
            "segments": [dict(seg) for seg in src["segments"]],
        }
        out.append(bar)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", required=True, metavar="CLASS")
    ap.add_argument("--chart", required=True, metavar="PATH")
    ap.add_argument("--demo", required=True, metavar="PATH")
    ap.add_argument("--bars", type=int, default=None)
    ap.add_argument("--meter", default="44")
    ap.add_argument("--tempo", type=int, default=120)
    ap.add_argument("--key", default=None)
    ap.add_argument("--transpose", type=int, default=0,
                    help="semitones to transpose the chart")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--bass-octave", type=int, default=3)
    ap.add_argument("--pre-bars", type=int, default=None)
    ap.add_argument("--h2-pre-bars", type=int, default=None)
    ap.add_argument("--test-mode", action="store_true")
    ap.add_argument("--json", metavar="PATH")
    args = ap.parse_args()

    _, styles = seq.load_styles()
    style = styles.get(args.style)
    if style is None:
        raise SystemExit(f"unknown style class: {args.style}")
    chart = seq.parse_chart(args.chart, args.bars)
    if args.bars:
        chart = repeat_chart(chart, args.bars)
    if args.transpose:
        for bar in chart:
            for seg in bar["segments"]:
                seg["chord"] = val.transpose_chord(
                    seg["chord"], args.transpose)
    key = args.key
    if key is None:
        key = val.KEY_SIGS[(9 + args.transpose) % 12]
    windows = seq.style_pre_windows(style["class"])
    pre_bars = args.pre_bars
    h2_pre_bars = args.h2_pre_bars
    if pre_bars is None:
        pre_bars = windows.get("harmony", 0)
    if h2_pre_bars is None:
        h2_pre_bars = windows.get("harmony2", 0)
    plan = seq.build_plan(style, chart, args.meter, args.seed,
                          args.test_mode, pre_bars, h2_pre_bars)

    workdir = tempfile.mkdtemp(prefix="ireal-song-")
    mma_path = os.path.join(workdir, "song.mma")
    mid_path = os.path.join(workdir, "song.mid")
    emit_song_mma.emit(
        style, plan, mma_path, args.tempo, key,
        "4/4" if args.meter == "44" else args.meter,
        args.bass_octave)
    r = subprocess.run(["python3", MMA, "-f", mid_path, mma_path],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        raise SystemExit("MMA render failed")

    demo = val.parse_midi(args.demo)
    rendered = val.parse_midi(mid_path)

    d_drums = val.pick_drum_track(demo, {"drums"})
    g_drums = val.pick_drum_track(rendered, {"drum", "drums"})
    drum = val.match_events(val.aligned(d_drums["notes"]),
                            g_drums["notes"]) if d_drums and g_drums else {}

    d_bass = val.find_track(demo, "Bass")
    g_bass = val.find_track(rendered, "Bass")
    bass = val.note_metrics(
        val.aligned(d_bass["notes"]), g_bass["notes"]) \
        if d_bass and g_bass else {}

    demo_chords = []
    for name in ("Piano", "Harmony"):
        track = val.find_track(demo, name)
        if track:
            demo_chords += val.aligned(track["notes"])
    gen_chords = []
    for name in ("Chord-Piano", "Chord-Guitar"):
        track = val.find_track(rendered, name)
        if track:
            gen_chords += track["notes"]
    chords = val.chord_metrics(demo_chords, gen_chords) if gen_chords else {}

    result = {
        "style": args.style,
        "chart": args.chart,
        "demo": args.demo,
        "bars": len(plan),
        "tempo": args.tempo,
        "key": key,
        "transpose": args.transpose,
        "drums": drum,
        "bass": bass,
        "chords": chords,
    }
    print(f"style={args.style} bars={len(plan)} tempo={args.tempo} "
          f"key={key} transpose={args.transpose}")
    if drum:
        print(f"drums  F1={drum['f1']:.4f}  "
              f"precision={drum['precision']:.4f}  "
              f"recall={drum['recall']:.4f}  "
              f"velocity_ok={drum['velocity_ok_pct']}%")
    if bass:
        print(f"bass   exact F1={bass['f1']:.4f}  "
              f"onset F1={bass['onset_f1']:.4f}  "
              f"PC accuracy={bass['pc_accuracy']:.4f}")
    if chords:
        print(f"chords onset F1={chords['onset_f1']:.4f}  "
              f"PC Jaccard={chords['pc_jaccard']:.4f}  "
              f"exact PC={chords['pc_exact_pct']}%")
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(result, fh, indent=1)
        print(f"wrote {args.json}")


if __name__ == "__main__":
    main()
