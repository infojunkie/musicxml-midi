#!/usr/bin/env python3
"""Generate one MMA groove per iReal Pro style from irealpro-styles.json.

Fidelity notes (first automatic pass):
  * Drums: exact iReal Pro note/onset/velocity/duration data, split by
    MIDI note into separate Drum tracks. Every usable 4/4 variant is
    defined; an 8-bar plan uses first/middle/last and switches the
    p/plain family at the second phrase when both exist.
  * Bass: exact rhythm/durations, Rxx semitone offsets mapped to MMA bass
    scale degrees. One 4-beat line per style (MMA cannot switch bass
    patterns by chord quality inside a groove).
  * Chord: exact comping rhythm/velocities. MMA voices the chord itself;
    iReal's per-bar generated voicings and m/q slot selection cannot be
    reproduced exactly by a Chord pattern.
  * Only 4/4 is generated in this pass; every style provides 4/4 data.
"""
import argparse
import json
import os
import re
import struct
import sys
from collections import defaultdict, deque

TOOLS = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import extract_ireal_patterns as ex

BASE = os.path.dirname(DOCS)
JSON_PATH = os.path.join(DOCS, 'irealpro-styles.json')
DEMO_PLANS_PATH = os.path.join(TOOLS, 'demo_drum_plans.json')
RES = ('/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/'
       'iReal Pro.app/Contents/Resources')
OUT_DIR = BASE
PRESERVE = {os.path.join(OUT_DIR, 'blues-chicago-shuffle.mma')}
PPQ = 480
BEATS = 4
BAR_TICKS = BEATS * PPQ
CLUSTER_TICKS = 24


def slugify(s):
    s = s.lower().replace('–', '-').replace('—', '-')
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return re.sub(r'-+', '-', s)


def safe_name(s):
    s = re.sub(r'[^A-Za-z0-9]+', '', s)
    return s or 'Style'


def fmt_pos(tick):
    pos = 1.0 + tick / PPQ
    txt = f'{pos:.4f}'.rstrip('0').rstrip('.')
    return txt


def dur_token(ticks):
    return f'{max(1, int(round(ticks)))}t'


def note_events(pattern):
    """Parse a raw pattern into (start, duration, token, velocity) notes."""
    events = ex.decode(pattern.encode('latin-1'))
    active = defaultdict(deque)
    notes = []
    for tick, kind, status, note, vel in events:
        try:
            v = int(vel, 16)
        except (TypeError, ValueError):
            v = 0
        key = (status & 0xF, note)
        if kind == 'on' and v > 0:
            active[key].append((tick, v, note))
        elif kind in ('off', 'on'):
            if note == '00' or v == 0:
                if active[key]:
                    start, velocity, ntok = active[key].popleft()
                    notes.append((start, tick - start, ntok, velocity))
    # unclosed notes last until the end of the pattern
    last = max((e[0] for e in events), default=0)
    for key, q in active.items():
        while q:
            start, velocity, ntok = q.popleft()
            notes.append((start, max(1, last - start), ntok, velocity))
    return sorted(notes)


def chord_groups(pattern):
    """Group near-simultaneous note onsets into chord hits."""
    notes = note_events(pattern)
    groups = []
    for start, dur, tok, vel in sorted(notes):
        if groups and start - groups[-1][0] <= CLUSTER_TICKS:
            g = groups[-1]
            g[0] = min(g[0], start)
            g[1] = max(g[1], dur)
            g[2] = max(g[2], vel)
        else:
            groups.append([start, dur, vel])
    return groups


def clamp_groups(groups, beats=BEATS):
    out = []
    end = beats * PPQ
    for start, dur, vel in groups:
        if start >= end:
            continue
        dur = min(dur, end - start)
        if dur <= 0:
            dur = 1
        vel = max(1, min(127, int(vel)))
        out.append((start, dur, vel))
    return out


def chord_pattern(groups):
    return ' ; '.join(f'{fmt_pos(t)} {dur_token(d)} {v}' for t, d, v in groups)


# interval (semitones above root) -> MMA bass scale degree token.
# The mapping is scale-spelled for a dominant/mixolydian-ish context;
# root/fifth/octave patterns are quality-independent.
BASIC = {0: '1', 1: '2b', 2: '2', 3: '3b', 4: '3', 5: '4',
         6: '5b', 7: '5', 8: '6b', 9: '6', 10: '7b', 11: '7'}


def bass_offset(interval):
    octave, semi = divmod(interval, 12)
    return BASIC[semi] + '+' * octave


def bass_groups(pattern):
    notes = note_events(pattern)
    out = []
    for start, dur, tok, vel in notes:
        if not tok or not tok.startswith('R'):
            continue
        try:
            raw = int(tok[1:], 16)
        except ValueError:
            continue
        interval = raw - 0x18          # R18 = root
        out.append((start, dur, bass_offset(interval), vel))
    return out


def bass_pattern(groups):
    return ' ; '.join(f'{fmt_pos(t)} {dur_token(d)} {o} {max(1,min(127,int(v)))}'
                      for t, d, o, v in clamp_bass(groups))


def clamp_bass(groups):
    end = BEATS * PPQ
    out = []
    for t, d, o, v in groups:
        if t >= end:
            continue
        d = min(d, end - t) or 1
        out.append((t, d, o, v))
    return out


def drum_groups(pattern):
    """note number (int) -> [(tick,duration,velocity)]"""
    by_note = defaultdict(list)
    for start, dur, tok, vel in note_events(pattern):
        try:
            # Drum patterns normally use literal hex notes.  A few styles
            # (e.g. PopBluegrass, BrazilianChoro) use Rxx for the drum note.
            note = int(tok[1:] if tok.startswith('R') else tok, 16)
        except (TypeError, ValueError):
            continue
        if start >= BAR_TICKS:
            continue
        dur = min(dur, BAR_TICKS - start) or 1
        by_note[note].append((start, dur, max(1, min(127, int(vel)))))
    return by_note


# ---------------------------------------------------------------- selection

def ordered_keys(keys, priorities):
    keys = list(keys)
    out = []
    for p in priorities:
        if p in keys and p not in out:
            out.append(p)
    for p in priorities:
        for k in keys:
            if k.startswith(p) and k not in out:
                out.append(k)
    for k in keys:
        if k not in out:
            out.append(k)
    return out


HARMONY_PRIORITIES = ['4', '4A', '4B', '4n', '4tran',
                      'p4', 'p4A', 'p4B', 'p4n', '4Atran', '4Btran']
BASS_PRIORITIES = [
    '4root', '4root5', '4root#5', '4rootb5', '4rootA', '4rootB',
    '4sus4', 'p4root', 'p4root5', '4dom7', '4maj7', '4min7',
    '4maj', '4min', '4-', '4', 'p4', '0']
def select_variant(arr, extractor):
    for i, pattern in enumerate(arr):
        value = extractor(pattern)
        if value:
            return i, pattern, value
    return None


def select_harmony(arr, priorities=HARMONY_PRIORITIES):
    for key in ordered_keys(arr, priorities):
        hit = select_variant(arr[key], lambda p: clamp_groups(chord_groups(p)))
        if hit:
            return key, hit[0], hit[2]
    return None


def select_bass(arr):
    for key in ordered_keys(arr, BASS_PRIORITIES):
        hit = select_variant(arr[key], lambda p: clamp_bass(bass_groups(p)))
        if hit:
            return key, hit[0], hit[2]
    return None


# ------------------------------------------------------------------- tempo

def demo_tempo(filename):
    path = os.path.join(RES, filename)
    try:
        d = open(path, 'rb').read()
    except OSError:
        return None
    hlen = struct.unpack('>I', d[4:8])[0]
    _, ntrk, _ = struct.unpack('>HHH', d[8:14])
    pos = 8 + hlen
    for _ in range(ntrk):
        ln = struct.unpack('>I', d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + ln]
        pos += 8 + ln
        j = 0
        while j < len(body):
            v = 0
            while True:
                b = body[j]; j += 1; v = (v << 7) | (b & 0x7f)
                if not b & 0x80: break
            if j >= len(body): break
            b = body[j]
            if b == 0xFF and j + 1 < len(body) and body[j + 1] == 0x51:
                j += 2
                l, j = _vlq(body, j)
                us = int.from_bytes(body[j:j + l], 'big')
                return round(60_000_000 / us)
            if b in (0xF0, 0xF7):
                l, j = _vlq(body, j + 1); j += l; continue
            if b & 0x80:
                st = b; j += 1
            hi = st & 0xF0
            j += 1 if hi in (0xC0, 0xD0) else 2
    return None


def _vlq(d, i):
    v = 0
    while True:
        b = d[i]; i += 1; v = (v << 7) | (b & 0x7f)
        if not b & 0x80: return v, i


def preview_tempos():
    """jazz-<slug>-<timesig>-<bars>bars-<bpm>bpm-*.m4a -> {slug: bpm}"""
    out = defaultdict(list)
    try:
        names = os.listdir(RES)
    except OSError:
        return {}
    for n in names:
        m = re.match(r'jazz-(.+?)-(\d+)-(\d+)bars-(\d+)bpm', n)
        if m:
            out[m.group(1)].append(int(m.group(4)))
    return {k: sorted(v)[len(v) // 2] for k, v in out.items() if v}


def style_tempo(style, pack, previews):
    if style.get('demoMidi'):
        t = demo_tempo(style['demoMidi'])
        if t: return t
    slug = slugify(style['name'])
    if slug in previews:
        return previews[slug]
    return 120


# -------------------------------------------------------------------- emit

def parse_drum_key(key):
    """[p|alt]<sig>[alt]<first|middle|last><var> -> (family, sig, pos, var)."""
    m = re.match(r'^(p)?(\d{2})(alt)?(first|middle|last)([A-Za-z0-9]*)$', key)
    if m:
        fam = 'p' if m.group(1) else ('alt' if m.group(3) else 'plain')
        return fam, m.group(2), m.group(4), m.group(5)
    m = re.match(r'^(alt)(\d{2})(first|middle|last)([A-Za-z0-9]*)$', key)
    if m:
        return 'alt', m.group(2), m.group(3), m.group(4)
    return None


def build_drum_model(drums):
    """Collect every usable 4/4 drum variant and build an 8-bar phrase plan.

    Families: p (e.g. closed-hat/straight), plain, alt.  Phrase 1 uses the
    first family; phrase 2 switches to the next family when one exists.
    Each phrase: first, middle, middle (cycling A/B), last/fill.
    """
    entries = {}
    by = defaultdict(lambda: defaultdict(list))
    for key in sorted(drums):
        parsed = parse_drum_key(key)
        if not parsed or parsed[1] != '44':
            continue
        fam, _, pos, var = parsed
        for idx, pattern in enumerate(drums[key]):
            notes = drum_groups(pattern)
            if not notes:
                continue
            eid = 'D%d' % len(entries)
            entries[eid] = {'fam': fam, 'pos': pos, 'var': var,
                            'idx': idx, 'notes': notes}
            by[fam][pos].append(eid)
    if not entries:
        return None

    fams = [f for f in ('p', 'plain', 'alt') if f in by]
    plan = []
    for phrase in range(2):
        fam = fams[min(phrase, len(fams) - 1)]
        firsts = by[fam].get('first', [])
        middles = by[fam].get('middle', [])
        lasts = by[fam].get('last', [])
        fallback = (middles or firsts or lasts)[0]
        # Start of the groove gets a first/section hit; mid-groove only
        # when switching families.
        if phrase == 0 or fam != fams[0]:
            plan.append(firsts[0] if firsts else fallback)
        else:
            plan.append(fallback)
        # Use a different pair of middle variants in each phrase, so a
        # style with four or more variants exercises more than A/B.
        base = phrase * 2
        plan.append(middles[base % len(middles)] if middles else fallback)
        plan.append(middles[(base + 1) % len(middles)]
                    if middles else fallback)
        plan.append(lasts[phrase % len(lasts)] if lasts else fallback)
    return entries, fams, plan


def load_demo_plans():
    try:
        return json.load(open(DEMO_PLANS_PATH)).get('styles', {})
    except (OSError, ValueError):
        return {}


def demo_plan_for(entries, labels):
    """Map descriptive labels from demo_drum_plans.json to entry ids."""
    lookup = {(e['fam'], e['pos'], e['var'], e['idx']): eid
              for eid, e in entries.items()}
    out = []
    for lab in labels:
        key = (lab.get('fam'), lab.get('pos'), lab.get('var', ''),
               lab.get('idx', 0))
        if key not in lookup:
            return None
        out.append(lookup[key])
    return out


MADE = []


def generate(style, pack, previews, force=False, demo_plans=None):
    patterns = style['patterns']
    drums = patterns.get('drums', {}).get('grooves', {})
    harm = patterns.get('harmony', {}).get('rhythms', {})
    harm2 = patterns.get('harmony2', {}).get('rhythms', {})
    bass = patterns.get('bass', {}).get('lines', {})

    hsel = select_harmony(harm)
    bsel = select_bass(bass)
    drum_model = build_drum_model(drums)
    if not hsel or not drum_model:
        return None, 'missing a usable 4/4 harmony/drum pattern'

    hk, hi, hgroups = hsel
    entries, fams, plan = drum_model
    plan_source = 'generic'
    demo_plan = (demo_plans or {}).get(style['class'])
    if demo_plan:
        mapped = demo_plan_for(entries, demo_plan.get('plan', []))
        if mapped:
            plan = mapped
            plan_source = 'demo-derived'
    if bsel:
        bk, bi, bgroups = bsel
    else:
        bk, bi, bgroups = '4root(fallback)', None, [(0, BAR_TICKS, '1', 100)]

    groove = safe_name(pack) + '-' + safe_name(style['name'])
    slug = slugify(pack + '-' + style['name'])
    out_path = os.path.join(OUT_DIR, slug + '.mma')
    if os.path.exists(out_path) and (out_path in PRESERVE or not force):
        return None, f'exists: {slug}.mma'

    tempo = style_tempo(style, pack, previews)
    lines = []
    lines.append('// iReal Pro style: %s / %s' % (pack, style['name']))
    lines.append('// Internal class: %s' % style['class'])
    lines.append('// Auto-generated from the Swift style dictionaries.')
    lines.append('//')
    lines.append('// Harmony: %r variant %s.' % (hk, hi))
    lines.append('// Bass: %r variant %s.' % (bk, bi))
    plan_labels = []
    for eid in plan:
        e = entries[eid]
        plan_labels.append('%s:%s:%s:%d' % (
            e['fam'], e['pos'], e['var'] or '-', e['idx']))
    lines.append('// Drums: families %s; %d usable variants.' %
                 ('/'.join(fams), len(entries)))
    lines.append('// %d-bar plan (%s): %s' %
                 (len(plan), plan_source, ' '.join(plan_labels)))
    lines.append('//')
    lines.append('// Approximations: MMA cannot switch bass/chord patterns by chord')
    lines.append('// quality and uses its own chord voicings; drums are exact.')
    lines.append('')
    lines.append('SeqClear')
    lines.append('TimeSig 4/4')
    lines.append('Time 4')
    lines.append('SeqSize %d' % len(plan))
    lines.append('Tempo %d' % tempo)
    lines.append('')

    # ---- drums
    # Define every usable variant for every note, then sequence eight bars.
    entry_notes = {eid: set(e['notes']) for eid, e in entries.items()}
    for eid, e in entries.items():
        for note, groups in e['notes'].items():
            pname = 'N%dE%s' % (note, eid)
            text = ' ; '.join(f'{fmt_pos(t)} {dur_token(d)} {v}'
                              for t, d, v in groups)
            lines.append('Drum Define %s %s' % (pname, text))
    lines.append('')
    all_notes = sorted({n for e in entries.values() for n in e['notes']})
    for note in all_notes:
        seq = [('N%dE%s' % (note, eid)) if note in entry_notes[eid] else 'z'
               for eid in plan]
        if all(s == 'z' for s in seq):
            continue
        lines.append('Begin Drum-N%d' % note)
        lines.append('    Tone %d' % note)
        lines.append('    Articulate 100')
        lines.append('    Sequence %s' % ' '.join(seq))
        lines.append('End')
        lines.append('')

    # ---- harmony
    def emit_chord(track, groups, name, voice, octave):
        if not groups:
            return
        lines.append('Chord Define %s %s' % (name, chord_pattern(groups)))
        lines.append('Begin %s' % track)
        lines.append('    Voice %s' % voice)
        lines.append('    Octave %d' % octave)
        lines.append('    Voicing Mode=Optimal')
        lines.append('    Articulate 100')
        lines.append('    Sequence %s' % name)
        lines.append('End')
        lines.append('')

    emit_chord('Chord-Piano', hgroups, 'C1', 'Piano1', 5)
    if harm2:
        h2 = select_harmony(harm2)
        if h2:
            emit_chord('Chord-Guitar', h2[2], 'C2', 'JazzGuitar', 5)

    # ---- bass
    if bgroups:
        lines.append('Bass Define B1 %s' % bass_pattern(bgroups))
        lines.append('Begin Bass')
        lines.append('    Voice AcousticBass')
        lines.append('    Octave 3')
        lines.append('    Articulate 100')
        lines.append('    Sequence B1')
        lines.append('End')
        lines.append('')

    lines.append('DefGroove %s  iReal Pro %s: %s' %
                 (groove, pack, style['name']))
    lines.append('')

    with open(out_path, 'w') as f:
        f.write('\n'.join(lines))
    MADE.append(out_path)
    return out_path, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--force', action='store_true',
                    help='overwrite generated files (preserves the hand-made '
                         'Blues-ChicagoShuffle groove)')
    args = ap.parse_args()
    doc = json.load(open(JSON_PATH))
    previews = preview_tempos()
    demo_plans = load_demo_plans()
    made, skipped = [], []
    for pack in doc['packs']:
        for style in pack['styles']:
            path, err = generate(style, pack['name'], previews,
                                 args.force, demo_plans)
            if err:
                skipped.append((style['class'], err))
    print('generated', len(MADE), 'grooves')
    for s in skipped:
        print('skipped', s[0], '-', s[1])


if __name__ == '__main__':
    main()
