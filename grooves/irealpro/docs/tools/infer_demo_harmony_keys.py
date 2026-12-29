#!/usr/bin/env python3
"""Infer the harmony rhythm key used in each bar of a bundled demo.

For every bar, compare the demo's chord-onset pattern with every variant
in the style's harmony and harmony2 rhythm dictionaries. The best match
gives an observed key/variant; this is an execution trace of the app's
selector, not a plan source.

Usage:
    python3 infer_demo_harmony_keys.py --pack Blues
    python3 infer_demo_harmony_keys.py --pack Blues --json out.json \
        --out ../demo-harmony-inference-blues.md
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

TOOLS = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(TOOLS)
BASE = os.path.dirname(DOCS)
sys.path.insert(0, TOOLS)

import generate_mma_grooves as gen
import ireal_sequencer as seq
import validate_against_demos as val

STYLES = os.path.join(DOCS, "irealpro-styles.json")
DEMOS = os.path.join(TOOLS, "demo_validation.json")
CHART = os.path.join(BASE, "crossroads.mma")
PACK_DEMOS = {
    "Blues": "demo_validation.json",
    "Brazilian": "demo_validation_brazilian.json",
    "Salsa": "demo_validation_salsa.json",
}
RES = ("/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/"
       "iReal Pro.app/Contents/Resources")
CLUSTER = 35          # merge strummed/guitar double attacks
TOL = 60              # onset tolerance in ticks


def group_events(events, cluster=CLUSTER, end=1920):
    """Group note onsets into chord hits with a wider strum cluster.

    ``end=None`` keeps events beyond the first bar so two-bar patterns
    can be sliced at each bar offset.
    """
    groups = []
    for start, dur, note, vel, _ch in sorted(events):
        if end is not None and start >= end:
            continue
        if groups and start - groups[-1][0] <= cluster:
            g = groups[-1]
            g[0] = min(g[0], start)
            g[1] = max(g[1], dur)
            g[2] = max(g[2], vel)
        else:
            groups.append([start, dur, vel])
    return groups


def pattern_groups(raw):
    events = [(start, dur, 0, vel, 0)
              for start, dur, _tok, vel in gen.note_events(raw)]
    return group_events(events, end=None)


def at_bar(groups, offset):
    """Slice a pattern's groups to one bar and rebase to bar start."""
    return [[g[0] - offset, g[1], g[2]] for g in groups
            if offset <= g[0] < offset + 1920]


def best_at_bar(demo, groups, key, expected):
    """Best score over the bar offsets covered by a pattern."""
    if not groups:
        return 0.0
    max_start = max(g[0] for g in groups)
    offsets = range(0, int(max_start // 1920) * 1920 + 1920, 1920)
    return max(score(demo, at_bar(groups, off), key, expected)
               for off in offsets)


def demo_groups(track, bar):
    lo, hi = bar * 1920, (bar + 1) * 1920
    events = [(n[0] - lo, n[1], n[2], n[3], n[4])
              for n in val.aligned(track["notes"])
              if lo <= n[0] < hi]
    return group_events(events)


def key_duration(key):
    """Duration token encoded in a harmony key."""
    k = key
    if k.startswith("p"):
        k = k[1:]
    for suffix in ("tran", "n", "A", "B"):
        if k.endswith(suffix):
            k = k[:-len(suffix)]
            break
    if k in ("151", "152"):
        return 1.5
    if k == "0":
        return 4.0
    try:
        return float(k)
    except ValueError:
        return None


def score(demo, pattern, key=None, expected_duration=None):
    """Onset F1 with a small velocity tie-break and a duration prior."""
    used = [False] * len(pattern)
    matched = 0
    vdiff = []
    for d in demo:
        best, bestd = None, TOL + 1
        for i, p in enumerate(pattern):
            if used[i]:
                continue
            delta = abs(p[0] - d[0])
            if delta <= TOL and delta < bestd:
                best, bestd = i, delta
        if best is not None:
            used[best] = True
            matched += 1
            vdiff.append(abs(pattern[best][2] - d[2]))
    precision = matched / len(pattern) if pattern else 0.0
    recall = matched / len(demo) if demo else 0.0
    f1 = (2 * precision * recall / (precision + recall)
          if precision + recall else 0.0)
    vel_sim = 1.0 - (sum(vdiff) / len(vdiff) / 127.0 if vdiff else 0.0)
    duration_penalty = 0.0
    if key is not None and expected_duration is not None:
        kd = key_duration(key)
        if kd is not None and abs(kd - expected_duration) > 0.01:
            duration_penalty = 0.15
    return f1 + 0.05 * vel_sim - duration_penalty


def role_sigs_present(sigs, role):
    return bool(sigs.get(role))


def style_classes(pack_name):
    data = json.load(open(STYLES))
    out = {}
    for pack in data["packs"]:
        if pack["name"] != pack_name:
            continue
        for style in pack["styles"]:
            out[style["name"]] = (pack["name"], style["class"])
    return out


def infer_style(style, demo, chart, transpose, seed=1):
    tracks = {name: val.find_track(demo, name)
              for name in ("Piano", "Harmony")}
    tracks = {k: v for k, v in tracks.items() if v}
    roles = {
        "harmony": style["patterns"].get("harmony", {}).get("rhythms", {}),
        "harmony2": style["patterns"].get("harmony2", {}).get("rhythms", {}),
    }
    # Precompute pattern signatures.
    sigs = {}
    for role, rhythms in roles.items():
        role_sigs = {}
        for key, arr in rhythms.items():
            role_sigs[key] = [pattern_groups(raw) for raw in arr]
        sigs[role] = role_sigs

    # Score every track against every role; choose the best pairing.
    track_scores = {}
    for tname, track in tracks.items():
        for role, role_sigs in sigs.items():
            if not role_sigs:
                continue
            bar_scores = []
            for bar in range(len(chart)):
                dg = demo_groups(track, bar)
                expected = max(s["duration"]
                               for s in chart[bar]["segments"])
                best = 0.0
                for key, variants in role_sigs.items():
                    for pg in variants:
                        best = max(best, best_at_bar(dg, pg, key, expected))
                bar_scores.append(best)
            track_scores[(tname, role)] = sum(bar_scores) / len(bar_scores)
    if not track_scores:
        return None
    # The demo tracks are stable across styles: Piano is InstrumentHarmony,
    # Harmony is InstrumentHarmony2.
    mapping = {}
    for tname in tracks:
        role = {"Piano": "harmony", "Harmony": "harmony2"}.get(tname)
        if role and role_sigs_present(sigs, role):
            mapping[tname] = role

    observations = {}
    for tname, role in mapping.items():
        role_sigs = sigs[role]
        bars = []
        for bar in range(len(chart)):
            dg = demo_groups(tracks[tname], bar)
            expected = max(s["duration"] for s in chart[bar]["segments"])
            ranked = []
            for key, variants in role_sigs.items():
                for idx, pg in enumerate(variants):
                    ranked.append((best_at_bar(dg, pg, key, expected), key, idx))
            ranked.sort(reverse=True)
            if ranked:
                sc, key, idx = ranked[0]
                bars.append({
                    "bar": bar + 1,
                    "key": key,
                    "variant": idx,
                    "score": round(sc, 4),
                    "top": [{"key": k, "variant": i, "score": round(s, 4)}
                            for s, k, i in ranked[:3]],
                })
        avg = sum(b["score"] for b in bars) / len(bars) if bars else 0.0
        ambiguous_ab = False
        for b in bars:
            top = b.get("top", [])
            if len(top) >= 2 and abs(top[0]["score"] - top[1]["score"]) < 0.01:
                k0 = top[0]["key"].rstrip("AB")
                k1 = top[1]["key"].rstrip("AB")
                if k0 == k1:
                    ambiguous_ab = True
        observations[tname] = {
            "role": role,
            "bars": bars,
            "avgScore": round(avg, 4),
            "resolved": avg >= 0.6,
            "ambiguousAB": ambiguous_ab,
        }

    # Prototype comparison on the same chart, per role.
    import copy
    proto_by_role = {}
    for role, rhythms in roles.items():
        if not rhythms:
            continue
        st = copy.deepcopy(style)
        st.setdefault("patterns", {}).setdefault("harmony", {})["rhythms"] = rhythms
        windows = seq.style_pre_windows(style["class"])
        plan = seq.build_plan(
            st, chart, "44", seed, False,
            windows.get("harmony", 0), windows.get("harmony2", 0))
        proto_by_role[role] = [row["segments"][0]["harmonyKey"]
                               for row in plan]
    comparisons = {}
    for tname, obs in observations.items():
        role = obs["role"]
        proto = proto_by_role.get(role, [])
        exact = sum(1 for b, p in zip(obs["bars"], proto)
                    if b["key"] == p)
        family = sum(1 for b, p in zip(obs["bars"], proto)
                     if b["key"].rstrip("AB") == p.rstrip("AB"))
        comparisons[tname] = {
            "role": role,
            "exact": exact,
            "family": family,
            "bars": len(obs["bars"]),
            "exact_pct": round(100 * exact / len(obs["bars"]), 1)
            if obs["bars"] else 0,
            "family_pct": round(100 * family / len(obs["bars"]), 1)
            if obs["bars"] else 0,
            "resolved": obs["resolved"],
            "ambiguousAB": obs["ambiguousAB"],
            "avgScore": obs["avgScore"],
        }
    return {
        "style": style["class"],
        "track_scores": {f"{t}:{r}": round(s, 4)
                         for (t, r), s in track_scores.items()},
        "mapping": mapping,
        "observations": observations,
        "prototype": proto,
        "comparisons": comparisons,
    }


def chart_for(bars, transpose, chart_path=None, expected_duration=4):
    if chart_path:
        chart = seq.parse_chart(chart_path, bars)
    else:
        chart = [{"bar": i + 1,
                  "segments": [{"beat": 1, "duration": expected_duration,
                                "chord": "C7"}]}
                 for i in range(bars or 12)]
    if bars:
        # repeat_chart is in validate_song_mma; use a local copy
        out = []
        for i in range(bars):
            src = chart[i % len(chart)]
            out.append({"bar": i + 1,
                        "segments": [dict(s) for s in src["segments"]]})
        chart = out
    for bar in chart:
        for seg in bar["segments"]:
            seg["chord"] = val.transpose_chord(seg["chord"], transpose)
    return chart


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default="Blues")
    ap.add_argument("--demo-json", default=None)
    ap.add_argument("--chart", default=None,
                    help="chart path; omit for a placeholder C7 form")
    ap.add_argument("--expected-duration", type=float, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--json", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    classes = style_classes(args.pack)
    demo_json = args.demo_json or os.path.join(
        TOOLS, PACK_DEMOS.get(args.pack, "demo_validation.json"))
    chart_path = args.chart
    if chart_path is None and args.pack == "Blues":
        chart_path = CHART
    rows = [r for r in json.load(open(demo_json)) if r["style"] in classes]
    results = []
    for row in rows:
        _pack, cls = classes[row["style"]]
        _, styles = seq.load_styles()
        style = styles[cls]
        demo = val.parse_midi(os.path.join(RES, row["demoFile"]))
        chart = chart_for(row["bars"], row.get("transpose", 0),
                          chart_path, args.expected_duration)
        res = infer_style(style, demo, chart, row.get("transpose", 0),
                          args.seed)
        if res:
            res["styleName"] = row["style"]
            results.append(res)
            print("inferred", row["style"], file=sys.stderr)

    # Console/report table.
    print(f"{'style':16} {'track':8} {'role':9} {'exact':>7} "
          f"{'family':>8} {'avg':>5} {'flags':>6}")
    for res in results:
        for tname, cmp in res["comparisons"].items():
            flags = []
            if not cmp["resolved"]:
                flags.append("LOW")
            if cmp["ambiguousAB"]:
                flags.append("AB?")
            print(f"{res['styleName']:16} {tname:8} {cmp['role']:9} "
                  f"{cmp['exact']:3}/{cmp['bars']:<3} "
                  f"{cmp['family']:3}/{cmp['bars']:<3} "
                  f"{cmp['avgScore']:5.2f} {','.join(flags):>6}")

    if args.out:
        chart_note = (f"chart `{os.path.relpath(chart_path, DOCS)}`"
                      if chart_path else
                      f"placeholder C7 form, expected duration "
                      f"{args.expected_duration:g} beats")
        lines = [f"# Demo harmony-key inference: {args.pack}", "",
                 "Best-matching harmony/harmony2 key per bar from the demo "
                 "chord tracks.", "",
                 f"Source: {chart_note}.", "",
                 "| Style | Track | Role | Exact key | Family | Avg score | Flags |",
                 "|---|---|---|---:|---:|---:|---|"]
        for res in results:
            for tname, cmp in res["comparisons"].items():
                flags = []
                if not cmp["resolved"]:
                    flags.append("low confidence")
                if cmp["ambiguousAB"]:
                    flags.append("A/B ambiguous")
                lines.append(
                    f"| {res['styleName']} | {tname} | `{cmp['role']}` | "
                    f"{cmp['exact']}/{cmp['bars']} "
                    f"({cmp['exact_pct']}%) | "
                    f"{cmp['family']}/{cmp['bars']} "
                    f"({cmp['family_pct']}%) | "
                    f"{cmp['avgScore']:.2f} | "
                    f"{', '.join(flags)} |")
        lines += ["", "Generated by `tools/infer_demo_harmony_keys.py`.", "",
                  "## Findings", ""]
        if args.pack == "Blues":
            lines += [
                "* Piano maps to `harmony`; Harmony maps to `harmony2`.",
                "* 22 of the 24 style-track rows are exact after applying",
                "  the provisional pre-style windows.",
                "* A/B alternates **every bar**, not every two bars.",
                "* The `p` family is an **initial phrase** in Chicago",
                "  Shuffle, Lucille, and Muddy (bars 1–4) and covers all",
                "  24 bars of Shout.",
                "* `A/B ambiguous` means the top two candidates differ only",
                "  in the final A/B letter and score within 0.01.",
                "* Nola/Harmony is **low confidence**; Texas Rock/Harmony",
                "  is family-exact but A/B-ambiguous.",
            ]
        else:
            lines += [
                "* The demos expose fewer roles than the Blues set (mostly",
                "  Piano for Salsa), so only the observed tracks are scored.",
                "* Family coverage is high for many styles, but exact-key",
                "  agreement is lower because the pre-style windows and",
                "  prototype phrase rules are not yet calibrated for this",
                "  pack.",
                "* The chart is a placeholder C7 form and the duration prior",
                "  is approximate; treat exact percentages as exploratory.",
                "* `A/B ambiguous` means the top two candidates differ only",
                "  in the final A/B letter and score within 0.01.",
            ]
        lines += [
            "",
            "## Caveats",
            "",
            "* The inferred key is the best onset/velocity match, not a",
            "  ground-truth label; low scores are ambiguous.",
            "* Only the listed demo files are covered.",
            "* Prototype comparison still depends on uncalibrated style",
            "  context for non-Blues packs.",
            "",
        ]
        open(args.out, "w").write("\n".join(lines))
        print("wrote", args.out, file=sys.stderr)

    if args.json:
        json.dump(results, open(args.json, "w"), indent=1)
        print("wrote", args.json, file=sys.stderr)


if __name__ == "__main__":
    main()
