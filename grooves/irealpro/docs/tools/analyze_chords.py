#!/usr/bin/env python3
"""Analyze iReal Pro vs MMA chord/accompaniment differences.

Produces:
  * the full Harmony (piano) and Harmony2 (guitar) variant catalogue
    extracted from the BluesChicagoShuffle Swift classes;
  * which variant each demo bar appears to use;
  * onset-by-onset pitch-class comparison between the demo and the MMA
    render;
  * the inferred iReal Pro m1..m5 voicing for each chord.
"""
import os
import struct
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare_ireal_mma as cm
import extract_ireal_patterns as ex

# Harmony dictionary entries from FUN_1000bea90 (BluesChicagoShuffleHarmony)
HARMONY = {
    '0': 0x10086d760, 'p1': 0x10086d798, 'p151': 0x10086d7d0,
    'p251': 0x10086d808, 'p2': 0x10086d840, 'p3': 0x10086d898,
    'p4': 0x10086d940, '1': 0x10086d9e8, '151': 0x10086da20,
    '251': 0x10086da68, '2': 0x10086daa0, '3': 0x10086db08,
    '4': 0x10086db90,
}
# Harmony2 dictionary from FUN_1000d37f0
HARMONY2 = {
    '0': 0x10087dda8, '1': 0x10087dde0, '151': 0x10087de18,
    '251': 0x10087de60, '2': 0x10087dea8, '3': 0x10087df00,
    '4': 0x10087df48,
}

APP = ('/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/'
       'iReal Pro.app')
DEMO = APP + '/Contents/Resources/Blues-Chicago Shuffle.mid'
MMA = '/tmp/crossroads-mma.mid'

# Demo chart inferred from the bass roots in the demo.
CHART = ['A7', 'D7', 'A7', 'A7', 'D7', 'D7', 'A7', 'A7',
         'E7', 'D7', 'A7', 'A7', 'A7']

QUANT = 160  # iReal grid: eighth-note triplet / 1/3 beat at 480 PPQ


def quant(tick):
    return int(round(tick / QUANT) * QUANT)


def variant_catalogue(sl, table):
    out = {}
    for key, addr in table.items():
        variants = []
        for pat in sl.array_strings(addr):
            groups = defaultdict(list)
            for tick, kind, status, note, vel in ex.decode(pat):
                if kind != 'on':
                    continue
                groups[quant(tick)].append((note, vel))
            variants.append({
                'onsets': sorted(groups),
                'groups': {k: sorted(v) for k, v in groups.items()},
                'ticks': sorted(groups),
            })
        out[key] = variants
    return out


def demo_groups(midi, track_name, offset=480):
    track = cm.find_track(midi, track_name)
    if track is None:
        return {}
    groups = defaultdict(list)
    for tick, note, vel in track['notes']:
        if tick < offset:
            continue
        groups[quant(tick - offset)].append((note, vel))
    return {k: sorted(v) for k, v in groups.items()}


def bar_groups(groups, bar):
    lo, hi = bar * 1920, (bar + 1) * 1920
    return {k: v for k, v in groups.items() if lo <= k < hi}


def rel_groups(groups, bar):
    """Normalise absolute bar ticks to pattern-relative ticks."""
    return {k - bar * 1920: v for k, v in groups.items()}


def variant_for_bar(groups, catalogue):
    """Find catalogue variants whose onset set matches the bar's onsets."""
    onsets = frozenset(groups)
    matches = []
    for key, variants in catalogue.items():
        for i, v in enumerate(variants):
            if frozenset(v['ticks']) == onsets:
                matches.append((key, i, v))
    return matches


def classify(matches, groups):
    """Pick the best match: same onsets, and (if possible) same group sizes."""
    best = []
    for key, i, v in matches:
        score = 0
        for onset, notes in groups.items():
            if len(notes) == len(v['groups'].get(onset, [])):
                score += 1
        best.append((score, key, i, v))
    best.sort(reverse=True, key=lambda x: x[0])
    return best


def pcs(notes):
    return sorted({n % 12 for n, _ in notes})


def describe_group(notes):
    return [(n, v) for n, v in sorted(notes)]


def main():
    sl = ex.Slice(APP + '/Contents/MacOS/iReal Pro')
    harm = variant_catalogue(sl, HARMONY)
    harm2 = variant_catalogue(sl, HARMONY2)

    print('# iReal Pro Chicago Shuffle — chord/accompaniment differences\n')
    print('Grid: 480 PPQ; onsets quantised to 160 ticks (1/3 beat).\n')

    print('## Harmony (piano) variant catalogue\n')
    for key in sorted(harm):
        print(f'### rhythm `{key}` — {len(harm[key])} variant(s)')
        for i, v in enumerate(harm[key]):
            parts = []
            for t in v['ticks']:
                parts.append(f'{t/480 + 1:.3f}b:' +
                             ','.join(f'{n}@{ve}' for n, ve in v['groups'][t]))
            print(f'- v{i}: ' + ' | '.join(parts))
        print()

    print('## Harmony2 (guitar) variant catalogue\n')
    for key in sorted(harm2):
        print(f'### rhythm `{key}` — {len(harm2[key])} variant(s)')
        for i, v in enumerate(harm2[key]):
            parts = []
            for t in v['ticks']:
                parts.append(f'{t/480 + 1:.3f}b:' +
                             ','.join(f'{n}@{ve}' for n, ve in v['groups'][t]))
            print(f'- v{i}: ' + ' | '.join(parts))
        print()

    demo = cm.parse_midi(DEMO)
    mma = cm.parse_midi(MMA)
    dp = demo_groups(demo, 'Piano')
    dh = demo_groups(demo, 'Harmony')
    mp = demo_groups(mma, 'Chord-Piano', offset=0)
    mh = demo_groups(mma, 'Chord-Guitar', offset=0)

    print('## Demo bar assignment (piano / harmony)\n')
    print('| bar | chord | demo piano onsets (beats) | best harmony variant '
          '| demo guitar onsets | best harmony2 variant |')
    print('|---|---|---|---|---|---|')
    for bar, chord in enumerate(CHART):
        d = bar_groups(dp, bar)
        h = bar_groups(dh, bar)
        dr, hr = rel_groups(d, bar), rel_groups(h, bar)
        best_p = classify(variant_for_bar(dr, harm), dr)
        best_h = classify(variant_for_bar(hr, harm2), hr)
        p_desc = ', '.join(f'{(t - bar*1920)/480 + 1:.2f}' for t in sorted(d))
        h_desc = ', '.join(f'{(t - bar*1920)/480 + 1:.2f}' for t in sorted(h))
        bp = f'{best_p[0][1]} v{best_p[0][2]}' if best_p else '—'
        bh = f'{best_h[0][1]} v{best_h[0][2]}' if best_h else '—'
        print(f'| {bar+1} | {chord} | {p_desc} | {bp} | {h_desc} | {bh} |')
    print()

    print('## MMA bar contents\n')
    print('| bar | chord | MMA piano onsets | MMA guitar onsets |')
    print('|---|---|---|---|')
    for bar, chord in enumerate(CHART):
        d = bar_groups(mp, bar)
        h = bar_groups(mh, bar)
        pd = ', '.join(f'{(t - bar*1920)/480 + 1:.2f}' for t in sorted(d))
        hd = ', '.join(f'{(t - bar*1920)/480 + 1:.2f}' for t in sorted(h))
        print(f'| {bar+1} | {chord} | {pd} | {hd} |')
    print()

    # Inference of the iReal m1..m5 voicing per chord.
    print('## Inferred iReal Pro m1..m5 voicing\n')
    voicing = defaultdict(lambda: defaultdict(list))
    for bar, chord in enumerate(CHART):
        d = bar_groups(dp, bar)
        if not d:
            continue
        dr = rel_groups(d, bar)
        matches = classify(variant_for_bar(dr, harm), dr)
        if not matches:
            continue
        _, key, vi, var = matches[0]
        for onset, notes in dr.items():
            slots = var['groups'].get(onset)
            if slots is None or len(slots) != len(notes):
                continue
            # slot order corresponds to ascending pitch within the group
            for (slot_note, _), (pitch, _) in zip(sorted(slots), sorted(notes)):
                voicing[chord][slot_note].append(pitch)
    for chord in ('A7', 'D7', 'E7'):
        print(f'### {chord}')
        for slot in ('m1', 'm2', 'm3', 'm4', 'm5'):
            vals = sorted(set(voicing[chord].get(slot, [])))
            if vals:
                print(f'- {slot}: MIDI {vals} (pitch class '
                      f'{[v % 12 for v in vals]})')
        print()

    # Onset comparison: demo vs MMA by time.
    def compare_onsets(label, demo_g, mma_g, chord_of_bar):
        exact_vel = 0
        same_pcs = 0
        diff = 0
        missing = 0
        extra = 0
        mma_used = set()
        rows = []
        for bar, chord in enumerate(CHART):
            d = bar_groups(demo_g, bar)
            m = bar_groups(mma_g, bar)
            for onset in sorted(d):
                candidates = [o for o in m if o not in mma_used and abs(o - onset) <= 40]
                if not candidates:
                    missing += 1
                    rows.append((bar + 1, chord, onset, d[onset], None))
                    continue
                cand = min(candidates, key=lambda o: abs(o - onset))
                mma_used.add(cand)
                dset = {(n % 12, v) for n, v in d[onset]}
                mset = {(n % 12, v) for n, v in m[cand]}
                if dset == mset:
                    exact_vel += 1
                elif pcs(d[onset]) == pcs(m[cand]):
                    same_pcs += 1
                    rows.append((bar + 1, chord, onset, d[onset], m[cand]))
                else:
                    diff += 1
                    rows.append((bar + 1, chord, onset, d[onset], m[cand]))
            for o in sorted(m):
                if o not in mma_used and bar * 1920 <= o < (bar + 1) * 1920:
                    extra += 1
                    rows.append((bar + 1, chord, o, None, m[o]))
        print(f'### {label}')
        print(f'- onsets identical including velocities: {exact_vel}')
        print(f'- same pitch classes, different velocities/octaves: {same_pcs}')
        print(f'- different pitch classes or voicing: {diff}')
        print(f'- missing in MMA: {missing}')
        print(f'- extra in MMA: {extra}')
        print()
        print('| bar | chord | onset (beat) | demo notes | MMA notes |')
        print('|---|---|---|---|---|')
        for bar, chord, onset, dn, mn in rows[:40]:
            beat = (onset - (bar - 1) * 1920) / 480 + 1
            ds = ', '.join(f'{n}@{v}' for n, v in sorted(dn)) if dn else '—'
            ms = ', '.join(f'{n}@{v}' for n, v in sorted(mn)) if mn else '—'
            print(f'| {bar} | {chord} | {beat:.2f} | {ds} | {ms} |')
        print()

    compare_onsets('Piano onsets: demo vs MMA', dp, mp, CHART)
    compare_onsets('Guitar/harmony2 onsets: demo vs MMA', dh, mh, CHART)


if __name__ == '__main__':
    main()
