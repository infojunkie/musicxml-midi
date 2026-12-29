#!/usr/bin/env python3
"""Render generated grooves over bundled demo charts and compare drum tracks.

First P0-2 slice: Blues only.  All bundled Blues demos are the Crossroads
12-bar form (12 or 24 bars); the demo tempo and meter come from the MIDI.
The generated groove is rendered with MMA, then drum note-ons are matched
by note number and onset (with a small tick tolerance).

Usage:
    python3 validate_against_demos.py [--pack Blues] [--out report.md]
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from collections import defaultdict

TOOLS = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import generate_mma_grooves as gen

BASE = os.path.dirname(DOCS)
JSON_PATH = os.path.join(DOCS, 'irealpro-styles.json')
RES = ('/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/'
       'iReal Pro.app/Contents/Resources')
MMA = '/home/kratib/src/infojunkie/musicxml-midi/mma/mma.py'
CHART = BASE + '/crossroads.mma'
TOL = 6          # ticks
DEMO_OFFSET = 480  # bar 1 starts at tick 480 in the demos
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
KEY_SIGS = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
ROOTS = [9, 2, 9, 9, 2, 2, 9, 9, 4, 2, 9, 9]  # Crossroads bar roots


def _vlq(data, i):
    value = 0
    while True:
        b = data[i]
        i += 1
        value = (value << 7) | (b & 0x7F)
        if not b & 0x80:
            return value, i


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
        timesig = None
        notes = []
        active = defaultdict(list)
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
                    tempo = round(60_000_000 / int.from_bytes(data, 'big'))
                elif meta == 0x58 and len(data) >= 2:
                    timesig = (data[0], 1 << data[1])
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
            ch = st & 0x0F
            if hi in (0xC0, 0xD0):
                j += 1
            elif hi in (0x80, 0x90):
                if j + 1 >= len(body):
                    break
                note, vel = body[j], body[j + 1]
                j += 2
                key = (ch, note)
                if hi == 0x90 and vel > 0:
                    active[key].append((tick, vel))
                elif active[key]:
                    start, v = active[key].pop(0)
                    notes.append((start, tick - start, note, v, ch))
            else:
                j += 2
        # unclosed notes
        for (ch, note), q in active.items():
            for start, v in q:
                notes.append((start, 1, note, v, ch))
        tracks.append({'name': name, 'tempo': tempo,
                       'timesig': timesig, 'notes': notes})
    return {'format': fmt, 'ppq': ppq, 'tracks': tracks}


def pick_drum_track(midi, names):
    for t in midi['tracks']:
        if t['name'].lower() in names:
            return t
    best, bestn = None, 0
    for t in midi['tracks']:
        n = sum(1 for e in t['notes'] if e[4] == 9)
        if n > bestn:
            best, bestn = t, n
    return best


def find_track(midi, name):
    for t in midi['tracks']:
        if t['name'].lower() == name.lower():
            return t
    return None


def aligned(events, offset=DEMO_OFFSET, end=None):
    out = []
    for start, dur, note, vel, ch in events:
        s = start - offset
        if s < 0 or (end is not None and s >= end):
            continue
        out.append((s, dur, note, vel, ch))
    return out


def note_metrics(demo, mma, tol=TOL):
    """Exact pitch+onset and onset-only metrics for bass/melodic notes."""
    # exact pitch + onset
    dby = defaultdict(list)
    mby = defaultdict(list)
    for e in demo:
        dby[e[2]].append(e)
    for e in mma:
        mby[e[2]].append(e)
    tp = fp = fn = 0
    vel_ok = 0
    dur_err = []
    for note in set(dby) | set(mby):
        ds = sorted(dby.get(note, []))
        ms = sorted(mby.get(note, []))
        used = [False] * len(ms)
        for de in ds:
            best = None
            bestd = tol + 1
            for i, me in enumerate(ms):
                if used[i]:
                    continue
                delta = abs(me[0] - de[0])
                if delta <= tol and delta < bestd:
                    best, bestd = i, delta
            if best is None:
                fn += 1
                continue
            used[best] = True
            tp += 1
            me = ms[best]
            if me[3] == de[3]:
                vel_ok += 1
            dur_err.append(abs(me[1] - de[1]))
        fp += sum(1 for u in used if not u)
    # onset-only greedy match, then pitch-class accuracy
    ds = sorted(demo)
    ms = sorted(mma)
    used = [False] * len(ms)
    on_tp = on_fp = on_fn = pc_ok = 0
    for de in ds:
        best = None
        bestd = tol + 1
        for i, me in enumerate(ms):
            if used[i]:
                continue
            delta = abs(me[0] - de[0])
            if delta <= tol and delta < bestd:
                best, bestd = i, delta
        if best is None:
            on_fn += 1
            continue
        used[best] = True
        on_tp += 1
        if ms[best][2] % 12 == de[2] % 12:
            pc_ok += 1
    on_fp = sum(1 for u in used if not u)
    return {
        'demo': len(demo), 'mma': len(mma), 'tp': tp, 'fp': fp, 'fn': fn,
        'f1': round(f1_from(tp, fp, fn), 4),
        'onset_f1': round(f1_from(on_tp, on_fp, on_fn), 4),
        'pc_accuracy': round(pc_ok / on_tp, 4) if on_tp else 0.0,
        'velocity_ok_pct': round(100 * vel_ok / tp, 1) if tp else 0.0,
        'duration_mae': round(sum(dur_err) / len(dur_err), 1)
                       if dur_err else None,
    }


def group_chords(events, cluster=30):
    groups = []
    for start, dur, note, vel, ch in sorted(events):
        if groups and start - groups[-1]['start'] <= cluster:
            g = groups[-1]
            g['pcs'].add(note % 12)
            g['vel'] = max(g['vel'], vel)
            g['dur'] = max(g['dur'], dur)
        else:
            groups.append({'start': start, 'pcs': {note % 12},
                           'vel': vel, 'dur': dur})
    return groups


def chord_metrics(demo, mma, tol=40):
    dg = group_chords(demo)
    mg = group_chords(mma)
    used = [False] * len(mg)
    matched = 0
    jaccard = []
    pc_exact = 0
    for d in dg:
        best = None
        bestd = tol + 1
        for i, m in enumerate(mg):
            if used[i]:
                continue
            delta = abs(m['start'] - d['start'])
            if delta <= tol and delta < bestd:
                best, bestd = i, delta
        if best is None:
            continue
        used[best] = True
        matched += 1
        m = mg[best]
        inter = len(d['pcs'] & m['pcs'])
        union = len(d['pcs'] | m['pcs'])
        j = inter / union if union else 0.0
        jaccard.append(j)
        if d['pcs'] == m['pcs']:
            pc_exact += 1
    return {
        'demo': len(dg), 'mma': len(mg), 'matched': matched,
        'onset_f1': round(2 * matched / (len(dg) + len(mg)), 4)
                    if dg and mg else 0.0,
        'pc_jaccard': round(sum(jaccard) / len(jaccard), 4)
                      if jaccard else 0.0,
        'pc_exact_pct': round(100 * pc_exact / matched, 1)
                        if matched else 0.0,
    }


def transpose_chord(chord, semitones):
    m = re.match(r'^([A-G][#b]?)(.*)$', chord)
    if not m:
        return chord
    root, suffix = m.groups()
    pc = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3,
          'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8,
          'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}[root]
    return NAMES[(pc + semitones) % 12] + suffix


def infer_transpose(demo, bars):
    """Match the piano pitch classes to transpositions of the Crossroads form."""
    p = find_track(demo, 'Piano')
    if not p:
        return 0
    best = (-1.0, 0)
    for k in range(12):
        inter = union = 0
        for bar in range(bars):
            lo = DEMO_OFFSET + bar * 1920
            hi = lo + 1920
            pcs = {n[2] % 12 for n in p['notes'] if lo <= n[0] < hi}
            if not pcs:
                continue
            root = (ROOTS[bar % 12] + k) % 12
            exp = {root, (root + 4) % 12, (root + 7) % 12, (root + 10) % 12}
            inter += len(pcs & exp)
            union += len(pcs | exp)
        score = inter / union if union else 0.0
        if score > best[0]:
            best = (score, k)
    return best[1]


def chart_lines(path, bars):
    lines = []
    for line in open(path):
        m = re.match(r'^\s*(\d+)\s+([A-Za-z0-9#b/+\-]+)\s*$', line)
        if m:
            lines.append((int(m.group(1)), m.group(2)))
    by_bar = dict(lines)
    return [by_bar[(i % 12) + 1] for i in range(bars)]


def slugify(s):
    s = s.lower().replace('–', '-').replace('—', '-')
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return re.sub(r'-+', '-', s)


def groove_name(path):
    m = re.search(r'^DefGroove\s+(\S+)', open(path).read(), re.M)
    return m.group(1) if m else None


def render(style, pack, demo, bars, workdir, transpose=0, simple_chart=False):
    style_file = os.path.join(BASE, slugify(pack + '-' + style['name']) + '.mma')
    if style['class'] == 'BluesChicagoShuffle':
        style_file = os.path.join(BASE, 'blues-chicago-shuffle.mma')
    groove = groove_name(style_file)
    if not groove:
        raise RuntimeError('no groove in ' + style_file)
    tempo = next((t['tempo'] for t in demo['tracks'] if t['tempo']), 120)
    timesig = next((t['timesig'] for t in demo['tracks'] if t['timesig']),
                   (4, 4))
    song = os.path.join(workdir, 'song.mma')
    with open(song, 'w') as f:
        f.write('Include %s\n' % style_file)
        key = KEY_SIGS[(9 + transpose) % 12] if not simple_chart else 'C'
        f.write('Groove %s\nKeySig %s\n' % (groove, key))
        f.write('TimeSig %d/%d\nTempo %d\n' %
                (timesig[0], timesig[1], tempo))
        chords = chart_lines(CHART, bars) if not simple_chart else ['C7'] * bars
        for i, chord in enumerate(chords):
            f.write('%d %s\n' %
                    (i + 1, transpose_chord(chord, transpose)))
    mid = os.path.join(workdir, 'song.mid')
    r = subprocess.run(['python3', MMA, '-f', mid, song],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(mid):
        raise RuntimeError('MMA failed: ' + r.stderr[-300:])
    return mid, groove, tempo


def match_events(demo, mma, tol=TOL):
    """Greedy per-note onset matching. events: (start,dur,note,vel)."""
    dby = defaultdict(list)
    mby = defaultdict(list)
    for e in demo:
        dby[e[2]].append(e)
    for e in mma:
        mby[e[2]].append(e)
    tp = fp = fn = vel_ok = 0
    dur_err = []
    for note in set(dby) | set(mby):
        ds = sorted(dby.get(note, []))
        ms = sorted(mby.get(note, []))
        used = [False] * len(ms)
        for de in ds:
            best = None
            bestd = tol + 1
            for i, me in enumerate(ms):
                if used[i]:
                    continue
                delta = abs(me[0] - de[0])
                if delta <= tol and delta < bestd:
                    best, bestd = i, delta
            if best is None:
                fn += 1
                continue
            used[best] = True
            tp += 1
            me = ms[best]
            if me[3] == de[3]:
                vel_ok += 1
            dur_err.append(abs(me[1] - de[1]))
        fp += sum(1 for u in used if not u)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) \
        if precision + recall else 0.0
    return {
        'demo': len(demo), 'mma': len(mma), 'tp': tp, 'fp': fp, 'fn': fn,
        'precision': round(precision, 4), 'recall': round(recall, 4),
        'f1': round(f1, 4),
        'velocity_ok': vel_ok,
        'velocity_ok_pct': round(100 * vel_ok / tp, 1) if tp else 0.0,
        'duration_mae': round(sum(dur_err) / len(dur_err), 1)
                       if dur_err else None,
    }


def f1_from(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return 2 * p * r / (p + r) if p + r else 0.0


def entry_events(entry):
    return [(t, d, n, v) for n, groups in entry['notes'].items()
            for t, d, v in groups]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pack', default='Blues')
    ap.add_argument('--out', default=None)
    ap.add_argument('--json', default=None)
    ap.add_argument('--plans', default=os.path.join(TOOLS, 'demo_drum_plans.json'))
    ap.add_argument('--min-f1', type=float, default=0.0,
                    help='exit non-zero if mean actual F1 is below this')
    args = ap.parse_args()

    doc = json.load(open(JSON_PATH))
    pack = next(p for p in doc['packs'] if p['name'] == args.pack)
    is_blues = args.pack == 'Blues'
    if args.out is None:
        args.out = os.path.join(DOCS, 'demo-validation.md' if is_blues else
                                'demo-validation-%s.md' % args.pack.lower())
    if args.json is None:
        args.json = os.path.join(TOOLS, 'demo_validation.json' if is_blues else
                                  'demo_validation_%s.json' % args.pack.lower())
    rows = []
    plans = {}
    try:
        existing_plans = json.load(open(args.plans)).get('styles', {})
    except (OSError, ValueError):
        existing_plans = {}
    for style in pack['styles']:
        demo_file = style.get('demoMidi')
        if not demo_file:
            continue
        demo = parse_midi(os.path.join(RES, demo_file))
        dt = pick_drum_track(demo, {'drums', 'drum'})
        if not dt or not dt['notes']:
            rows.append({'style': style['name'], 'demo': demo_file,
                         'error': 'no drum track'})
            continue
        demo_notes = sorted(dt['notes'])
        # The final hit sits at the start of the ending bar; use the last
        # onset (not the note end) to count form bars.
        last = max(e[0] for e in demo_notes)
        if is_blues:
            bars = max(1, round((last - DEMO_OFFSET) / 1920))
            transpose = infer_transpose(demo, bars)
            style_key = KEY_SIGS[(9 + transpose) % 12]
        else:
            # Brazilian/Salsa forms are 24 bars (a few have longer
            # endings/tails); compare the first 24 bars. No chart has
            # been reconstructed yet, so use a placeholder C7 chart.
            bars = 24
            transpose = 0
            style_key = '—'
        with tempfile.TemporaryDirectory() as wd:
            mid, groove, tempo = render(style, args.pack, demo, bars, wd,
                                        transpose, simple_chart=not is_blues)
            mma = parse_midi(mid)
            mt = pick_drum_track(mma, {'drum', 'drums'})
            mma_notes = sorted(mt['notes']) if mt else []
        # Align bar 1: demo starts at tick 480, MMA at 0.
        d = [(s - DEMO_OFFSET, du, n, v, ch)
             for s, du, n, v, ch in demo_notes]
        pickup = [e for e in d if e[0] < 0]
        d = [e for e in d if e[0] >= 0]
        end = bars * 1920
        d = [e for e in d if e[0] < end]
        m = [e for e in mma_notes if e[0] < end]
        m = [(s, du, n, v, ch) for s, du, n, v, ch in m]
        rep = match_events(d, m)
        # Diagnostic: how well could this style score if each bar used its
        # best available variant?  Distinguishes data quality from plan
        # selection.
        model = gen.build_drum_model(
            style['patterns'].get('drums', {}).get('grooves', {}))
        oracle = {'tp': 0, 'fp': 0, 'fn': 0}
        plan_match = 0
        best_seq = []
        best_labels = []
        if model:
            entries, fams, plan = model
            # The generator may already be using a demo-derived plan.
            plan_used = plan
            ep = existing_plans.get(style['class'])
            if ep:
                mapped = gen.demo_plan_for(entries, ep.get('plan', []))
                if mapped:
                    plan_used = mapped
                    rep['demo_plan_used'] = True
            evs = {eid: entry_events(e) for eid, e in entries.items()}
            for bar in range(bars):
                lo = DEMO_OFFSET + bar * 1920
                hi = lo + 1920
                dv = [(s2 - lo, du, n, v, ch)
                      for s2, du, n, v, ch in demo_notes if lo <= s2 < hi]
                best = None
                for eid, ev in evs.items():
                    r = match_events(dv, ev)
                    rank = (r['f1'], r['tp'], -r['fp'], -r['fn'])
                    if best is None or rank > best[0]:
                        best = (rank, eid, r)
                if best is None:
                    continue
                best_seq.append(best[1])
                for k in oracle:
                    oracle[k] += best[2][k]
                if best[1] == plan_used[bar % len(plan_used)]:
                    plan_match += 1
            # best single entry for the whole form
            best_fixed = 0.0
            for eid, ev in evs.items():
                whole = [(bar * 1920 + t, du, n, v)
                         for bar in range(bars) for t, du, n, v in ev]
                rr = match_events(d, whole)
                best_fixed = max(best_fixed, rr['f1'])
            rep['oracle_f1'] = round(
                f1_from(oracle['tp'], oracle['fp'], oracle['fn']), 4)
            rep['best_fixed_f1'] = round(best_fixed, 4)
            rep['plan_match'] = round(plan_match / bars, 3)
            rep['best_seq'] = best_seq
            best_labels = [{'fam': entries[eid]['fam'],
                            'pos': entries[eid]['pos'],
                            'var': entries[eid]['var'],
                            'idx': entries[eid]['idx']}
                           for eid in best_seq]
            rep['best_plan'] = best_labels
            plans[style['class']] = {
                'name': style['name'], 'demoFile': demo_file,
                'pack': args.pack, 'bars': bars, 'plan': best_labels,
            }
        # Bass and chord tracks are only meaningful where the demo chart
        # is known/reconstructed (currently Blues).
        rep['bass'] = None
        rep['chords'] = {}
        if is_blues:
            end = bars * 1920
            db = find_track(demo, 'Bass')
            mb = find_track(mma, 'Bass')
            if db and mb:
                rep['bass'] = note_metrics(
                    aligned(db['notes'], DEMO_OFFSET, end),
                    aligned(mb['notes'], 0, end))
            for label, dname, mname in (
                    ('Piano', 'Piano', 'Chord-Piano'),
                    ('Harmony', 'Harmony', 'Chord-Guitar')):
                dt2 = find_track(demo, dname)
                mt2 = find_track(mma, mname)
                if dt2 and mt2:
                    rep['chords'][label] = chord_metrics(
                        aligned(dt2['notes'], DEMO_OFFSET, end),
                        aligned(mt2['notes'], 0, end))
        rep.update({'style': style['name'], 'demoFile': demo_file,
                    'tempo': tempo, 'bars': bars, 'pickup': len(pickup),
                    'groove': groove, 'key': style_key,
                    'transpose': transpose})
        rows.append(rep)
        print(f"{style['name']:26s} bars={bars:2d} tempo={tempo:3d} "
              f"demo={rep['demo']:4d} mma={rep['mma']:4d} "
              f"F1={rep['f1']:.3f} P={rep['precision']:.3f} "
              f"R={rep['recall']:.3f} vel={rep['velocity_ok_pct']:.0f}%"
              + (f" bassF1={rep['bass']['f1']:.3f}" if rep.get('bass') else '')
              + (f" pianoF1={rep['chords']['Piano']['onset_f1']:.3f}"
                 if rep.get('chords', {}).get('Piano') else ''))

    json.dump(rows, open(args.json, 'w'), indent=2)
    try:
        plan_doc = json.load(open(args.plans))
    except (OSError, ValueError):
        plan_doc = {'source': 'demo-derived best_seq', 'styles': {}}
    plan_doc.setdefault('styles', {}).update(plans)
    packs = set(plan_doc.get('packs', [])) | {args.pack}
    packs |= {v.get('pack') for v in plan_doc['styles'].values()
              if v.get('pack')}
    plan_doc['packs'] = sorted(packs)
    json.dump(plan_doc, open(args.plans, 'w'), indent=2)
    scored = [r for r in rows if 'f1' in r]
    mean = lambda vals: sum(vals) / len(vals) if vals else 0.0
    lines = ['# Demo validation — %s pack' % args.pack, '',
             ('Drum, bass and chord baseline.' if is_blues
              else 'Drum-only slice; bass/chords are not scored until the '
                   'demo charts are reconstructed. The wrapper uses a '
                   'placeholder 24-bar C7 chart and compares the first 24 '
                   'bars.') + ' Demo bar 1 is shifted from tick 480 to 0; '
             'generated grooves start at 0.' +
             (' Demos carry no useful key-signature metadata, so each demo '
              'key is inferred by matching its piano pitch classes to '
              'transpositions of the Crossroads form; the wrapper chart is '
              'transposed accordingly.' if is_blues else ''),
             '',
             'Tolerance: drums/bass ±%d ticks; chords ±40 ticks. Drum and '
             'bass match on note number + onset; chord metrics match chord '
             'onsets and compare pitch-class sets. When a demo-derived plan '
             'exists, the generator uses it and Plan match compares to that '
             'plan; otherwise Plan match compares to the generic 8-bar plan.'
             % TOL, '',
             '**In-sample caveat:** the Blues drum plans in '
             '`tools/demo_drum_plans.json` are derived from these same demo '
             'MIDI files. High drum scores show the transcription matches '
             'the demos, not that it generalises to a different song with '
             'the same style.', '',
             '## Drums', '',
             '| Style | Key | Bars | Tempo | Demo | MMA | TP | FP | FN | '
             'Precision | Recall | F1 | Oracle F1 | Best fixed | Plan match | '
             'Velocity exact | Duration MAE (t) |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        if 'f1' not in r:
            lines.append('| %s | | | | | | | | | | | error | | | | | |' %
                         r.get('style', '?'))
            continue
        lines.append('| {style} | {key} | {bars} | {tempo} | {demo} | {mma} | '
                     '{tp} | {fp} | {fn} | {precision:.3f} | {recall:.3f} | '
                     '{f1:.3f} | {oracle_f1:.3f} | {best_fixed_f1:.3f} | '
                     '{plan_match:.2f} | {velocity_ok_pct:.0f}% | '
                     '{duration_mae} |'
                     .format(**r))
    if scored:
        avg = mean([r['f1'] for r in scored])
        avg_oracle = mean([r.get('oracle_f1', 0) for r in scored])
        avg_plan = mean([r.get('plan_match', 0) for r in scored])
        lines += ['', 'Mean actual F1: **%.3f**; mean oracle F1: **%.3f**; '
                  'mean plan/variant match: **%.2f** across %d styles.' %
                  (avg, avg_oracle, avg_plan, len(scored)),
                  '',
                  'The generator now applies the demo-derived bar plan for '
                  'these styles, so actual and oracle scores coincide. '
                  'Precision is 1.0 for most styles; the remaining recall '
                  'gap is demo notes absent from every single variant (or '
                  'crossing bar boundaries), not a plan-selection issue.']

    bass_rows = [r for r in scored if r.get('bass')]
    if bass_rows:
        lines += ['', '## Bass', '',
                  '| Style | Key | Demo notes | MMA notes | Exact F1 | '
                  'Onset F1 | Pitch-class accuracy | Velocity exact | '
                  'Duration MAE (t) |',
                  '|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for r in bass_rows:
            b = r['bass']
            lines.append('| {style} | {key} | {demo} | {mma} | {f1:.3f} | '
                         '{onset_f1:.3f} | {pc_accuracy:.3f} | '
                         '{velocity_ok_pct:.0f}% | {duration_mae} |'
                         .format(style=r['style'], key=r['key'], **b))
        lines += ['', 'Mean bass: exact F1 **%.3f**, onset F1 **%.3f**, '
                  'pitch-class accuracy **%.3f**.' %
                  (mean([r['bass']['f1'] for r in bass_rows]),
                   mean([r['bass']['onset_f1'] for r in bass_rows]),
                   mean([r['bass']['pc_accuracy'] for r in bass_rows])),
                  '',
                  'Bass rhythm already aligns well for most styles; exact '
                  'pitch is low because the generator uses one `4root` line '
                  'per style. The demos use quality-specific lines with '
                  'approach/chromatic notes and different registers (see '
                  'P2-1/P2-2).']

    chord_rows = [r for r in scored if r.get('chords')]
    if chord_rows:
        lines += ['', '## Chords', '',
                  '| Style | Key | Piano onset F1 | Piano PC Jaccard | '
                  'Piano PC exact | Harmony onset F1 | Harmony PC Jaccard | '
                  'Harmony PC exact |',
                  '|---|---|---:|---:|---:|---:|---:|---:|']
        for r in chord_rows:
            p = r['chords'].get('Piano', {})
            h = r['chords'].get('Harmony', {})
            lines.append('| {style} | {key} | {pon:.3f} | {pj:.3f} | '
                         '{pe:.0f}% | {hon:.3f} | {hj:.3f} | {he:.0f}% |'
                         .format(style=r['style'], key=r['key'],
                                 pon=p.get('onset_f1', 0),
                                 pj=p.get('pc_jaccard', 0),
                                 pe=p.get('pc_exact_pct', 0),
                                 hon=h.get('onset_f1', 0),
                                 hj=h.get('pc_jaccard', 0),
                                 he=h.get('pc_exact_pct', 0)))
        def avg_chord(name, field):
            return mean([r['chords'][name][field] for r in chord_rows
                         if name in r['chords']])
        lines += ['', 'Mean chords: Piano onset F1 **%.3f**, PC Jaccard '
                  '**%.3f**; Harmony onset F1 **%.3f**, PC Jaccard **%.3f**.'
                  % (avg_chord('Piano', 'onset_f1'),
                     avg_chord('Piano', 'pc_jaccard'),
                     avg_chord('Harmony', 'onset_f1'),
                     avg_chord('Harmony', 'pc_jaccard')),
                  '',
                  'Chord onsets and pitch classes improve substantially once '
                  'the demo key is inferred and the chart transposed. The '
                  'remaining gap is chord-variant selection and voicing, '
                  'especially on the hand-tuned Chicago file, whose chord '
                  'voicings were deliberately not copied (P1-3/P1-4).']
    lines += ['', 'See P0-2 in TODO.md for the next steps (Brazilian/Salsa '
              'demos, cross-validation, regression thresholds).']

    open(args.out, 'w').write('\n'.join(lines) + '\n')
    print('\nwrote', args.out, ',', args.json, 'and', args.plans)
    if scored:
        mean = sum(r['f1'] for r in scored) / len(scored)
        print('mean F1 %.3f over %d styles' % (mean, len(scored)))
        if mean < args.min_f1:
            print('FAIL: mean F1 %.3f < %.3f' % (mean, args.min_f1))
            raise SystemExit(1)


if __name__ == '__main__':
    main()
