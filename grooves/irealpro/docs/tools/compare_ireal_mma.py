#!/usr/bin/env python3
"""Compare an iReal Pro demo MIDI with an MMA render of the same chart.

The bundled iReal Pro demos are 480 PPQ and start bar 1 at tick 480
(one beat of count-in).  MMA renders at 192 PPQ starting at tick 0.
This tool converts both to beats, aligns bar 1, and compares the
accompaniment tracks.

Usage:
    python3 compare_ireal_mma.py DEMO.mid MMA.mid
"""
import struct
import sys
from collections import defaultdict


def parse_midi(path):
    d = open(path, 'rb').read()
    if d[:4] != b'MThd':
        raise ValueError('not a MIDI file: ' + path)
    hlen = struct.unpack('>I', d[4:8])[0]
    fmt, ntrk, ppq = struct.unpack('>HHH', d[8:14])
    pos = 8 + hlen
    tracks = []
    for _ in range(ntrk):
        ln = struct.unpack('>I', d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + ln]
        pos += 8 + ln
        j = tick = 0
        run = None
        name = ''
        tempo = None
        notes = []
        while j < len(body):
            dt, j = _vlq(body, j)
            tick += dt
            if j >= len(body):
                break
            b = body[j]
            if b == 0xFF:
                meta = body[j + 1]
                j += 2
                l, j = _vlq(body, j)
                data = body[j:j + l]
                j += l
                if meta == 0x03:
                    name = data.decode('latin-1')
                elif meta == 0x51:
                    tempo = round(60_000_000 / int.from_bytes(data, 'big'), 2)
                continue
            if b in (0xF0, 0xF7):
                l, j = _vlq(body, j + 1)
                j += l
                run = None
                continue
            if b & 0x80:
                st = b
                j += 1
                run = st
            else:
                st = run
                if st is None:
                    break
            hi = st & 0xF0
            if hi in (0xC0, 0xD0):
                if j >= len(body):
                    break
                j += 1
            else:
                if j + 1 >= len(body):
                    break
                note, vel = body[j], body[j + 1]
                j += 2
                if hi == 0x90 and vel > 0:
                    notes.append((tick, note, vel))
        tracks.append({'name': name, 'tempo': tempo, 'notes': notes, 'ppq': ppq})
    return {'format': fmt, 'ppq': ppq, 'tracks': tracks}


def _vlq(data, i):
    value = 0
    while True:
        b = data[i]
        i += 1
        value = (value << 7) | (b & 0x7F)
        if not b & 0x80:
            return value, i


def to_beats(track, offset_ticks=0):
    ppq = track['ppq']
    return [((tick - offset_ticks) / ppq, note, vel)
            for tick, note, vel in track['notes']]


def find_track(midi, name):
    for t in midi['tracks']:
        if t['name'] == name:
            return t
    return None


def group_onsets(events, quantum=1 / 48):
    """Group note events by quantised onset beat."""
    groups = defaultdict(list)
    for beat, note, vel in events:
        key = round(beat / quantum) * quantum
        groups[round(key, 6)].append((note, vel))
    return groups


def compare_exact(label, demo_ev, mma_ev, tol=1 / 48):
    """Match (beat, note, velocity) triples within a time tolerance."""
    demo = sorted(demo_ev)
    mma = sorted(mma_ev)
    used = [False] * len(mma)
    matches = 0
    time_mismatch = []
    pitch_mismatch = []
    for beat, note, vel in demo:
        best = None
        for i, (b2, n2, v2) in enumerate(mma):
            if used[i]:
                continue
            if abs(b2 - beat) <= tol:
                best = i
                if n2 == note and v2 == vel:
                    break
        if best is None:
            time_mismatch.append((beat, note, vel))
            continue
        used[best] = True
        b2, n2, v2 = mma[best]
        if n2 == note and v2 == vel:
            matches += 1
        else:
            pitch_mismatch.append(((beat, note, vel), mma[best]))
    unmatched_mma = [mma[i] for i, u in enumerate(used) if not u]
    return {
        'label': label,
        'demo': len(demo),
        'mma': len(mma),
        'matched': matches,
        'demo_unmatched': time_mismatch,
        'pitch_or_velocity_diff': pitch_mismatch,
        'mma_unmatched': unmatched_mma,
    }


def compare_chords(label, demo_ev, mma_ev, tol=1 / 48):
    """Compare chord onsets by time and pitch-class set."""
    dg = group_onsets(demo_ev)
    mg = group_onsets(mma_ev)
    d_times = sorted(dg)
    m_times = sorted(mg)
    used = set()
    rows = []
    for bt in d_times:
        match = None
        for mt in m_times:
            if mt in used:
                continue
            if abs(mt - bt) <= tol:
                match = mt
                break
        demos = {(n % 12, v) for n, v in dg[bt]}
        if match is None:
            rows.append((bt, 'missing', sorted(demos), []))
            continue
        used.add(match)
        mmas = {(n % 12, v) for n, v in mg[match]}
        status = 'ok' if demos == mmas else 'diff'
        rows.append((bt, status, sorted(demos), sorted(mmas)))
    for mt in m_times:
        if mt not in used:
            rows.append((mt, 'extra', [], sorted({(n % 12, v) for n, v in mg[mt]})))
    ok = sum(1 for r in rows if r[1] == 'ok')
    return {'label': label, 'demo_onsets': len(d_times), 'mma_onsets': len(m_times),
            'matched_onsets': ok, 'rows': rows}


def main():
    demo_path, mma_path = sys.argv[1:3]
    demo = parse_midi(demo_path)
    mma = parse_midi(mma_path)
    print(f'demo: {demo_path}  ppq={demo["ppq"]}')
    print(f'mma : {mma_path}  ppq={mma["ppq"]}')
    print()

    # iReal Pro demos start bar 1 with a one-beat count-in.
    demo_offset = 480

    pairs = [
        ('Drums', 'Drums', 'Drum', 'exact'),
        ('Bass', 'Bass', 'Bass', 'exact'),
        ('Piano', 'Piano', 'Chord-Piano', 'chord'),
        ('Harmony', 'Harmony', 'Chord-Guitar', 'chord'),
    ]
    reports = []
    for label, dname, mname, kind in pairs:
        dt = find_track(demo, dname)
        mt = find_track(mma, mname)
        if dt is None or mt is None:
            print(f'{label}: track missing (demo={dt is not None}, mma={mt is not None})')
            continue
        dev = to_beats(dt, demo_offset)
        mev = to_beats(mt, 0)
        # Skip the demo's count-in: bar 1 = beat 1 after shifting.
        dev = [e for e in dev if e[0] >= 0]
        if kind == 'exact':
            rep = compare_exact(label, dev, mev)
            print(f'== {label} (exact note/velocity)')
            print(f'   demo notes={rep["demo"]}  mma notes={rep["mma"]}  '
                  f'matched={rep["matched"]}')
            if rep['demo_unmatched']:
                print(f'   demo-only (first 10): {rep["demo_unmatched"][:10]}')
            if rep['pitch_or_velocity_diff']:
                print(f'   pitch/velocity diffs (first 10): {rep["pitch_or_velocity_diff"][:10]}')
            if rep['mma_unmatched']:
                print(f'   mma-only (first 10): {rep["mma_unmatched"][:10]}')
        else:
            rep = compare_chords(label, dev, mev)
            print(f'== {label} (onsets + pitch classes/velocities)')
            print(f'   demo onsets={rep["demo_onsets"]}  mma onsets={rep["mma_onsets"]}  '
                  f'identical={rep["matched_onsets"]}')
            bad = [r for r in rep['rows'] if r[1] != 'ok']
            for r in bad[:10]:
                print(f'   {r[1]:8s} beat={r[0]:.3f} demo={r[2]} mma={r[3]}')
        reports.append(rep)
        print()

    # A compact bar-by-bar drum/bass summary for the first 4 bars.
    print('== bar-by-bar (beats are 0-based from bar 1)')
    for label, dname, mname, kind in pairs[:2]:
        dt = find_track(demo, dname)
        mt = find_track(mma, mname)
        dev = [e for e in to_beats(dt, demo_offset) if e[0] >= 0]
        mev = to_beats(mt, 0)
        print(f'-- {label}')
        for bar in range(4):
            d = sorted((round(b - bar * 4, 3), n, v) for b, n, v in dev
                       if bar * 4 <= b < (bar + 1) * 4)
            m = sorted((round(b - bar * 4, 3), n, v) for b, n, v in mev
                       if bar * 4 <= b < (bar + 1) * 4)
            print(f'   bar {bar + 1}: demo={d}')
            print(f'           mma ={m}')


if __name__ == '__main__':
    main()
