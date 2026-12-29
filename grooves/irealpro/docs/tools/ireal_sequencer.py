#!/usr/bin/env python3
"""Prototype mirror of iReal Pro's harmony-rhythm sequencer.

This implements the key grammar recovered from
``MidiGenerator_selectHarmonyRhythm`` (see
docs/sequencer-findings.md):

    [ "p" ] <duration> [ "A" | "B" ] [ "n" ] [ "tran" ]

The app's exact boolean inputs (pre-style, transition, A/B phrase,
normal/embellished) are not all recovered yet, so this prototype exposes
them explicitly and falls back through the families that actually exist
in each style's extracted rhythm dictionary.

Commands:
    python3 ireal_sequencer.py --audit
    python3 ireal_sequencer.py --list-keys BluesShout
    python3 ireal_sequencer.py --style BluesShout --bars 16 --seed 1
    python3 ireal_sequencer.py --style BluesShout --bars 16 --json trace.json
    python3 ireal_sequencer.py --style JazzBossaSwing --pre --tran --bars 8
    python3 ireal_sequencer.py --drum-audit
    python3 ireal_sequencer.py --bass-audit
    python3 ireal_sequencer.py --style BluesShout --drums --bars 8
    python3 ireal_sequencer.py --style BluesShout --bass --bars 8
"""
import argparse
import json
import os
import random
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(TOOLS)
STYLES_PATH = os.path.join(DOCS, "irealpro-styles.json")

DURATION_TOKENS = {
    0: ["0"],
    1: ["1"],
    1.5: ["151", "152"],
    2: ["2"],
    3: ["3"],
    4: ["4"],
}


def load_styles(path=STYLES_PATH):
    with open(path) as fh:
        data = json.load(fh)
    by_class = {}
    for pack in data["packs"]:
        for style in pack["styles"]:
            style = dict(style)
            style["pack"] = pack["name"]
            by_class[style["class"]] = style
    return data, by_class


PRE_WINDOWS_PATH = os.path.join(TOOLS, "pre_style_windows.json")


def load_pre_windows(path=PRE_WINDOWS_PATH):
    if not os.path.exists(path):
        return {}
    with open(path) as fh:
        return json.load(fh).get("styles", {})


def style_pre_windows(style_class, path=PRE_WINDOWS_PATH):
    return load_pre_windows(path).get(style_class, {})


def rhythms(style):
    return style.get("patterns", {}).get("harmony", {}).get("rhythms", {})


def drum_grooves(style):
    return style.get("patterns", {}).get("drums", {}).get("grooves", {})


def bass_groups(style):
    return style.get("patterns", {}).get("bass", {}).get("groups", {})


def bass_lines(style):
    return style.get("patterns", {}).get("bass", {}).get("lines", {})


BASS_DURATIONS = ("151", "152", "0", "1", "2", "3", "4")


def parse_bass_key(style, key):
    """Parse [p]<duration><group>[A|B].

    Line keys may use legacy group aliases that are not present in the
    style's current ``groups`` dictionary (e.g. ``root5`` in
    ``JazzBossaSwing``), so the parser accepts any non-empty group tail.
    """
    pre = key.startswith("p")
    rest = key[1:] if pre else key
    for duration in BASS_DURATIONS:
        if not rest.startswith(duration):
            continue
        tail = rest[len(duration):]
        variant = ""
        if len(tail) > 1 and tail.endswith(("A", "B")):
            variant, tail = tail[-1], tail[:-1]
        if tail or duration == "0":
            return {
                "key": key,
                "pre": pre,
                "duration": duration,
                "group": tail,
                "variant": variant,
            }
    raise ValueError(f"unparsed bass key: {key}")


def bass_candidates(style, duration, quality, pre=False, variant=""):
    """Try groups that contain the chord quality, then common fallbacks."""
    groups = bass_groups(style)
    lines = bass_lines(style)
    preferred = [g for g, qualities in groups.items() if quality in qualities]
    fallbacks = ["root", "root5", "rootb5", "major", "minor", "dominant",
                 "fifths", "n"]
    ordered = []
    for group in preferred + fallbacks:
        if group not in groups or group in ordered:
            continue
        ordered.append(group)
    durations = [duration]
    if duration in ("151", "152"):
        durations.append("152" if duration == "151" else "151")
    out = []
    for dur in durations:
        for group in ordered:
            for v in ([variant] if variant else []) + ["", "A", "B"]:
                key = ("p" if pre else "") + dur + group + v
                if key in lines and key not in out:
                    out.append(key)
    return out


def bass_audit(styles):
    total = 0
    unparsed = []
    for cls, style in sorted(styles.items()):
        for key in bass_lines(style):
            total += 1
            try:
                parse_bass_key(style, key)
            except ValueError:
                unparsed.append((cls, key))
    print(f"Bass line keys: {total}; unparsed: {len(unparsed)}")
    for cls, key in unparsed[:20]:
        print(f"  {cls}: {key}")


def trace_bass(style, bars, seed=1, pre=False):
    rng = random.Random(seed)
    print(f"# bass {style['class']}")
    trace = []
    for bar in range(1, bars + 1):
        duration = "4" if bar % 4 else "2"
        quality = "7" if bar % 2 else "^7"
        candidates = bass_candidates(style, duration, quality, pre=pre)
        key = candidates[0] if candidates else None
        trace.append({"bar": bar, "duration": duration,
                      "quality": quality, "key": key})
        print(f"bar {bar:3}  dur={duration}  quality={quality:3}  key={key}")
    return trace


# Map common MMA/iReal chord suffixes to the quality strings used by the
# extracted style dictionaries.
QUALITY_MAP = {
    "": "maj",
    "maj": "maj",
    "M": "maj",
    "7": "7",
    "9": "9",
    "13": "13",
    "maj7": "^7",
    "^7": "^7",
    "M7": "^7",
    "m7": "-7",
    "-7": "-7",
    "min7": "-7",
    "m": "-",
    "-": "-",
    "min": "-",
    "m6": "-6",
    "-6": "-6",
    "m7b5": "h7",
    "h7": "h7",
    "dim": "o7",
    "o7": "o7",
    "aug": "+",
    "+": "+",
    "sus": "sus4",
    "sus4": "sus4",
    "6": "6",
}


def parse_chart(path, max_bars=None, beats=4):
    """Parse MMA-style ``N chord [chord ...]`` chart lines.

    A bar may contain multiple chords, one per beat, with ``/`` or ``-``
    repeating the previous chord. The last chord fills the remaining
    beats. Returns a list of bars, each with a list of
    ``{beat, duration, chord}`` segments.
    """
    import re
    raw = {}
    for line in open(path):
        m = re.match(r"^\s*(\d+)\s+(.+?)\s*$", line)
        if not m:
            continue
        tokens = m.group(2).split()
        if not tokens:
            continue
        # Ignore chart commands and prose; chord tokens start with A-G
        # or are the repeat markers.
        if not all(t in ("/", "-") or re.match(r"^[A-G][#b]?", t)
                   for t in tokens):
            continue
        raw[int(m.group(1))] = tokens
    if not raw:
        raise ValueError(f"no chord lines found in {path}")
    n = max(raw)
    if max_bars:
        n = min(n, max_bars)

    bars = []
    previous = None
    for bar in range(1, n + 1):
        tokens = raw.get(bar)
        if tokens is None:
            tokens = [previous or "C"]
        expanded = []
        for token in tokens:
            if token in ("/", "-"):
                chord = previous or "C"
            else:
                chord = token
                previous = chord
            expanded.append(chord)
        if len(expanded) > beats:
            raise ValueError(
                f"bar {bar} has {len(expanded)} chords for {beats} beats")
        segments = []
        for i, chord in enumerate(expanded):
            duration = 1 if i < len(expanded) - 1 else beats - i
            segments.append({"beat": i + 1, "duration": duration,
                             "chord": chord})
        bars.append({"bar": bar, "segments": segments})
    return bars


def chord_quality(chord):
    """Return (root, dictionary quality) for a simple chord spelling."""
    import re
    m = re.match(r"^([A-G][#b]?)(.*)$", chord)
    if not m:
        return None, None
    root, suffix = m.group(1), m.group(2)
    suffix = suffix.split("/")[0]
    quality = QUALITY_MAP.get(suffix)
    if quality is None:
        # Try the longest known prefix (e.g. 7b9, -7b6).
        for key in sorted(QUALITY_MAP, key=len, reverse=True):
            if key and suffix.startswith(key):
                quality = QUALITY_MAP[key]
                break
    return root, quality or "maj"


def bass_duration_token(duration):
    if duration == 1.5:
        return "151"
    return str(int(duration))


def build_plan(style, chart, meter="44", seed=1, test_mode=False,
               pre_bars=0, harmony2_pre_bars=0):
    """Build a per-bar plan with one decision per chord segment.

    ``pre_bars`` / ``harmony2_pre_bars`` mark an explicit pre-style
    window: bars 1..N use the ``p`` family. The app-side rule that sets
    these windows is not yet recovered, so callers supply them.
    """
    rng = random.Random(seed)
    harmony_rhythms = rhythms(style)
    harmony2_rhythms = style.get("patterns", {}).get(
        "harmony2", {}).get("rhythms", {})
    normal = any(k.endswith("n") for k in harmony_rhythms)
    normal2 = any(k.endswith("n") for k in harmony2_rhythms)
    plan = []
    for bar_index, bar in enumerate(chart):
        bar_num = bar["bar"]
        phase = (bar_num - 1) % 4
        role = "first" if phase == 0 else "last" if phase == 3 else "middle"
        # Demos show harmony A/B alternating every bar; drums keep the
        # two-bar phrase alternation.
        harmony_ab = "A" if (bar_num - 1) % 2 == 0 else "B"
        drum_ab = "A" if ((bar_num - 1) // 2) % 2 == 0 else "B"
        pre_h = pre_bars > 0 and bar_num <= pre_bars
        pre_h2 = harmony2_pre_bars > 0 and bar_num <= harmony2_pre_bars
        drum_keys = drum_candidates(style, meter, role, variant=drum_ab)
        drum = drum_keys[0] if drum_keys else None
        drum_index, drum_count = (None, 0)
        if drum:
            arr = drum_grooves(style)[drum]
            drum_count = len(arr)
            drum_index = 0 if test_mode else rng.randrange(drum_count)
        segments = []
        for seg in bar["segments"]:
            root, quality = chord_quality(seg["chord"])
            duration = seg["duration"]
            harmony, _ = choose_key(
                style, duration, rng, pre=pre_h,
                ab=harmony_ab, normal=normal, rh=harmony_rhythms)
            harmony_index, harmony_count = (None, 0)
            if harmony:
                harmony_index, harmony_count = variant_index(
                    style, harmony, rng, test_mode=test_mode,
                    rh=harmony_rhythms)
            harmony2, _ = choose_key(
                style, duration, rng, pre=pre_h2,
                ab=harmony_ab, normal=normal2, rh=harmony2_rhythms) \
                if harmony2_rhythms else (None, [])
            harmony2_index, harmony2_count = (None, 0)
            if harmony2:
                harmony2_index, harmony2_count = variant_index(
                    style, harmony2, rng, test_mode=test_mode,
                    rh=harmony2_rhythms)
            bass_keys = bass_candidates(
                style, bass_duration_token(duration), quality)
            bass = bass_keys[0] if bass_keys else None
            bass_index, bass_count = (None, 0)
            if bass:
                arr = bass_lines(style)[bass]
                bass_count = len(arr)
                bass_index = 0 if test_mode else rng.randrange(bass_count)
            segments.append({
                "beat": seg["beat"],
                "duration": duration,
                "chord": seg["chord"],
                "root": root,
                "quality": quality,
                "harmonyKey": harmony,
                "harmonyVariantCount": harmony_count,
                "harmonyVariantIndex": harmony_index,
                "harmony2Key": harmony2,
                "harmony2VariantCount": harmony2_count,
                "harmony2VariantIndex": harmony2_index,
                "bassKey": bass,
                "bassVariantCount": bass_count,
                "bassVariantIndex": bass_index,
            })
        plan.append({
            "bar": bar_num,
            "segments": segments,
            "drumKey": drum,
            "drumVariantCount": drum_count,
            "drumVariantIndex": drum_index,
        })
    return plan


def print_plan(plan, style):
    print(f"# {style['class']} ({style['pack']} / {style['name']})")
    print(f"{'bar':>3}  {'beat':>4}  {'dur':>3}  {'chord':8} {'quality':8} "
          f"{'harmony':10} {'harmony2':10} {'drums':14} {'bass':12}")
    for row in plan:
        for seg in row["segments"]:
            print(f"{row['bar']:3}  {seg['beat']:4}  {seg['duration']:3}  "
                  f"{seg['chord']:8} {seg['quality']:8} "
                  f"{str(seg['harmonyKey']):10} "
                  f"{str(seg.get('harmony2Key')):10} "
                  f"{str(row['drumKey']):14} {str(seg['bassKey']):12}")


DRUM_ROLES = ("first", "middle", "last", "stop")


def parse_drum_key(key):
    """Parse [p]<meter>[alt]<role>[A|B] into its components."""
    pre = key.startswith("p")
    rest = key[1:] if pre else key
    meter = rest[:2]
    rest = rest[2:]
    alt = rest.startswith("alt")
    if alt:
        rest = rest[3:]
    role = next((r for r in DRUM_ROLES if rest.startswith(r)), None)
    if role is None:
        raise ValueError(f"unparsed drum key: {key}")
    variant = rest[len(role):]
    return {
        "key": key,
        "pre": pre,
        "meter": meter,
        "alt": alt,
        "role": role,
        "variant": variant,
    }


def drum_key(style, meter, role, pre=False, alt=False, variant=""):
    key = ("p" if pre else "") + meter
    if alt:
        key += "alt"
    key += role + variant
    return key


def drum_candidates(style, meter, role, pre=False, alt=False, variant=""):
    """Keys to try for a drum slot, following the app's role fallbacks."""
    grooves = drum_grooves(style)
    order = []
    for v in ([variant] if variant else []) + ["", "A", "B"]:
        for r in [role, "middle", "first", "last", "stop"]:
            k = drum_key(style, meter, r, pre=pre, alt=alt, variant=v)
            if k not in order:
                order.append(k)
    return [k for k in order if k in grooves]


def drum_audit(styles):
    total = 0
    unparsed = []
    for cls, style in sorted(styles.items()):
        for key in drum_grooves(style):
            total += 1
            try:
                parse_drum_key(key)
            except ValueError:
                unparsed.append((cls, key))
    print(f"Drum keys: {total}; unparsed: {len(unparsed)}")
    for cls, key in unparsed[:20]:
        print(f"  {cls}: {key}")


def trace_drums(style, bars, meter="44", seed=1, pre=False, alt=False):
    rng = random.Random(seed)
    print(f"# drums {style['class']} meter={meter}")
    trace = []
    for bar in range(1, bars + 1):
        phase = (bar - 1) % 4
        role = "first" if phase == 0 else "last" if phase == 3 else "middle"
        variant = "A" if ((bar - 1) // 2) % 2 == 0 else "B"
        candidates = drum_candidates(
            style, meter, role, pre=pre, alt=alt, variant=variant)
        if not candidates:
            candidates = drum_candidates(style, meter, role, pre=pre, alt=alt)
        if not candidates and alt:
            candidates = drum_candidates(style, meter, role, pre=pre,
                                         alt=False, variant=variant)
        if not candidates and pre:
            candidates = drum_candidates(style, meter, role, pre=False,
                                         alt=alt, variant=variant)
        key = candidates[0] if candidates else None
        trace.append({"bar": bar, "role": role, "key": key})
        print(f"bar {bar:3}  role={role:6}  key={key}")
    return trace


def duration_tokens(duration):
    key = round(duration * 2) / 2 if isinstance(duration, float) else duration
    if key not in DURATION_TOKENS:
        raise ValueError(f"unsupported chord duration: {duration!r}")
    return list(DURATION_TOKENS[key])


def key_candidates(duration, pre=False, tran=False, ab=None, normal=False):
    """Return key spellings in decreasing order of preference.

    The first token that exists in the style dictionary wins. This
    mirrors the app's single-key lookup plus its family fallbacks
    (``tran`` -> plain, ``n`` -> plain, A/B -> unsuffixed).
    """
    out = []
    for tok in duration_tokens(duration):
        bases = []
        if pre:
            bases.append("p" + tok)
        bases.append(tok)
        for base in bases:
            # Most specific first: AB + n + tran, then drop suffixes in
            # the same order the app concatenates them.
            suffix_sets = []
            if ab:
                suffix_sets.append([ab, "n", "tran"])
                suffix_sets.append([ab, "n"])
                suffix_sets.append([ab, "tran"])
                suffix_sets.append([ab])
            if normal:
                suffix_sets.append(["n", "tran"])
                suffix_sets.append(["n"])
            if tran:
                suffix_sets.append(["tran"])
            suffix_sets.append([])
            for suffixes in suffix_sets:
                key = base + "".join(suffixes)
                if key not in out:
                    out.append(key)
    return out


def existing_keys(style, duration, rh=None, **flags):
    rh = rhythms(style) if rh is None else rh
    return [k for k in key_candidates(duration, **flags) if k in rh]


def choose_key(style, duration, rng, pre=False, tran=False, ab=None,
               normal=False, rh=None):
    """Choose an existing key, or None if the style has no match."""
    candidates = existing_keys(
        style, duration, rh=rh, pre=pre, tran=tran, ab=ab, normal=normal)
    if not candidates:
        return None, []
    # If the style only has the plain token, fall through; if it has
    # both A and B and the caller did not decide, use the phrase bit.
    if ab is None:
        ab_keys = [k for k in candidates if k.endswith("A") or k.endswith("B")]
        if ab_keys:
            letter = "A" if rng.getrandbits(1) == 0 else "B"
            preferred = [k for k in ab_keys if k.endswith(letter)]
            if preferred:
                candidates = preferred + [k for k in candidates
                                          if k not in preferred]
    return candidates[0], candidates


def variant_index(style, key, rng, saved=None, test_mode=False, rh=None):
    """Mirror the saved-random/index step for a selected rhythm key."""
    rh = rhythms(style) if rh is None else rh
    count = len(rh[key])
    if test_mode:
        idx = 0
    elif saved is not None and 0 <= saved < count:
        idx = saved
    else:
        idx = rng.randrange(count)
    return idx, count


def audit(styles):
    durations = [0, 1, 1.5, 2, 3, 4]
    print(f"{'style':34} {'keys':>4}  " +
          " ".join(f"{d:>5}" for d in durations))
    missing = {d: [] for d in durations}
    for cls, style in sorted(styles.items()):
        rh = rhythms(style)
        if not rh:
            continue
        row = []
        for d in durations:
            cs = existing_keys(style, d)
            row.append("yes" if cs else "---")
            if not cs:
                missing[d].append(cls)
        print(f"{cls:34} {len(rh):4}  " + " ".join(f"{x:>5}" for x in row))
    print("\nStyles with no key for a duration "
          "(a style need not define every duration):")
    for d in durations:
        print(f"  {d:>4}: {len(missing[d]):3}  "
              + ", ".join(missing[d][:8])
              + (" ..." if len(missing[d]) > 8 else ""))


def grammar_coverage(styles):
    """Verify that every extracted style key is producible by the grammar."""
    generated = set()
    for d in DURATION_TOKENS:
        for pre in (False, True):
            for tran in (False, True):
                for ab in (None, "A", "B"):
                    for normal in (False, True):
                        generated.update(key_candidates(
                            d, pre=pre, tran=tran, ab=ab, normal=normal))
    missing = []
    for cls, style in sorted(styles.items()):
        for key in rhythms(style):
            if key not in generated:
                missing.append((cls, key))
    print(f"Grammar produces {len(generated)} spellings.")
    print(f"Extracted keys not producible by the grammar: {len(missing)}")
    for cls, key in missing:
        print(f"  {cls}: {key}")
    return missing


def check_families(styles):
    """Report which raw key families each style actually defines."""
    def has_ab(key):
        base = key
        if base.endswith("tran"):
            base = base[:-4]
        if base.endswith("n"):
            base = base[:-1]
        return base.endswith(("A", "B"))

    groups = {
        "plain": lambda k: not k.startswith("p") and "tran" not in k
                   and not k.endswith("n"),
        "pre": lambda k: k.startswith("p") and "tran" not in k
               and not k.endswith("n"),
        "tran": lambda k: k.endswith("tran"),
        "n": lambda k: k.endswith("n"),
        "A/B": has_ab,
    }
    print(f"\n{'style':34} " + " ".join(f"{k:>7}" for k in groups))
    counts = {k: 0 for k in groups}
    for cls, style in sorted(styles.items()):
        ks = rhythms(style)
        if not ks:
            continue
        row = []
        for name, pred in groups.items():
            ok = any(pred(k) for k in ks)
            row.append("yes" if ok else "---")
            counts[name] += ok
        print(f"{cls:34} " + " ".join(f"{x:>7}" for x in row))
    print("\nStyles defining each family:")
    for name, n in counts.items():
        print(f"  {name:>7}: {n}")


def trace_plan(style, bars, seed=1, pre=False, tran=False, normal=False,
               test_mode=False):
    rng = random.Random(seed)
    print(f"# {style['class']} ({style['pack']} / {style['name']})")
    print(f"# available keys: {', '.join(sorted(rhythms(style)))}")
    trace = []
    for bar in range(1, bars + 1):
        # A one-chord-per-bar prototype: duration is 4 beats, except
        # every fourth bar uses 2 beats to exercise A/B keys.
        duration = 4 if bar % 4 else 2
        ab = ("A", "B")[((bar - 1) // 2) % 2]
        key, candidates = choose_key(
            style, duration, rng, pre=pre, tran=tran,
            ab=ab if duration in (2, 3, 4) else None, normal=normal)
        if key is None:
            print(f"bar {bar:3}  dur={duration}  NO KEY")
            trace.append({"bar": bar, "duration": duration, "key": None})
            continue
        idx, count = variant_index(
            style, key, rng, test_mode=test_mode)
        trace.append({
            "bar": bar,
            "duration": duration,
            "key": key,
            "variantCount": count,
            "variantIndex": idx,
            "candidates": candidates,
        })
        print(f"bar {bar:3}  dur={duration}  key={key:10} "
              f"variants={count}  index={idx}  first={len(candidates)} candidates")
    return {
        "style": style["class"],
        "pack": style["pack"],
        "seed": seed,
        "pre": pre,
        "tran": tran,
        "normal": normal,
        "testMode": test_mode,
        "bars": trace,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--styles", default=STYLES_PATH)
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--families", action="store_true")
    ap.add_argument("--coverage", action="store_true")
    ap.add_argument("--drum-audit", action="store_true")
    ap.add_argument("--bass-audit", action="store_true")
    ap.add_argument("--list-keys", metavar="CLASS")
    ap.add_argument("--style", metavar="CLASS")
    ap.add_argument("--drums", action="store_true",
                    help="trace a prototype drum role plan")
    ap.add_argument("--bass", action="store_true",
                    help="trace a prototype bass line plan")
    ap.add_argument("--chart", metavar="PATH",
                    help="parse a one-chord-per-bar chart and build a plan")
    ap.add_argument("--plan", action="store_true",
                    help="with --chart, emit the per-bar plan")
    ap.add_argument("--meter", default="44")
    ap.add_argument("--alt", action="store_true",
                    help="use the alt drum family")
    ap.add_argument("--bars", type=int, default=12)
    ap.add_argument("--pre-bars", type=int, default=None,
                    help="bars 1..N use the pre-style harmony family")
    ap.add_argument("--h2-pre-bars", type=int, default=None,
                    help="same for Harmony2")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--pre", action="store_true")
    ap.add_argument("--tran", action="store_true")
    ap.add_argument("--normal", action="store_true")
    ap.add_argument("--test-mode", action="store_true")
    ap.add_argument("--json", metavar="PATH",
                    help="write the trace as JSON")
    args = ap.parse_args()

    _, styles = load_styles(args.styles)
    if args.audit:
        audit(styles)
    if args.families:
        check_families(styles)
    if args.coverage:
        grammar_coverage(styles)
    if args.drum_audit:
        drum_audit(styles)
    if args.bass_audit:
        bass_audit(styles)
    if args.list_keys:
        style = styles.get(args.list_keys)
        if not style:
            raise SystemExit(f"unknown style class: {args.list_keys}")
        print("\n".join(sorted(rhythms(style))))
    if args.style:
        style = styles.get(args.style)
        if not style:
            raise SystemExit(f"unknown style class: {args.style}")
        if args.chart:
            chart = parse_chart(args.chart, args.bars)
            windows = style_pre_windows(style["class"])
            pre_bars = args.pre_bars
            h2_pre_bars = args.h2_pre_bars
            if pre_bars is None:
                pre_bars = windows.get("harmony", 0)
            if h2_pre_bars is None:
                h2_pre_bars = windows.get("harmony2", 0)
            plan = build_plan(style, chart, args.meter, args.seed,
                              args.test_mode, pre_bars, h2_pre_bars)
            print_plan(plan, style)
            if args.json:
                with open(args.json, "w") as fh:
                    json.dump(plan, fh, indent=1)
                print(f"# wrote {args.json}")
        elif args.drums:
            trace = trace_drums(style, args.bars, args.meter, args.seed,
                                args.pre, args.alt)
        elif args.bass:
            trace = trace_bass(style, args.bars, args.seed, args.pre)
        else:
            trace = trace_plan(style, args.bars, args.seed, args.pre,
                               args.tran, args.normal, args.test_mode)
        if not args.chart and args.json:
            with open(args.json, "w") as fh:
                json.dump(trace, fh, indent=1)
            print(f"# wrote {args.json}")
    if not any([args.audit, args.families, args.coverage,
                args.drum_audit, args.bass_audit, args.list_keys,
                args.style]):
        ap.print_help()


if __name__ == "__main__":
    sys.exit(main())
