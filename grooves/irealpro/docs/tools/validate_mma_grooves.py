#!/usr/bin/env python3
"""Render every generated style groove through a test song and check tracks."""
import glob
import os
import re
import struct
import subprocess
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(TOOLS)
BASE = os.path.dirname(DOCS)
MMA = '/home/kratib/src/infojunkie/musicxml-midi/mma/mma.py'
SKIP = {'crossroads.mma', 'irealpro.mma'}


def track_counts(path):
    d = open(path, 'rb').read()
    hlen = struct.unpack('>I', d[4:8])[0]
    _, ntrk, _ = struct.unpack('>HHH', d[8:14])
    pos = 8 + hlen
    out = {}
    for _ in range(ntrk):
        ln = struct.unpack('>I', d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + ln]
        pos += 8 + ln
        j = tick = 0
        run = None
        name = ''
        n = 0
        while j < len(body):
            v = 0
            while True:
                b = body[j]; j += 1; v = (v << 7) | (b & 0x7f)
                if not b & 0x80: break
            tick += v
            if j >= len(body): break
            b = body[j]
            if b == 0xFF:
                m = body[j + 1]; j += 2; l = 0
                while True:
                    x = body[j]; j += 1; l = (l << 7) | (x & 0x7f)
                    if not x & 0x80: break
                data = body[j:j + l]; j += l
                if m == 3: name = data.decode('latin1')
                continue
            if b in (0xF0, 0xF7):
                l = 0
                while True:
                    x = body[j + 1]; j += 1; l = (l << 7) | (x & 0x7f)
                    if not x & 0x80: break
                j += l; run = None; continue
            if b & 0x80:
                st = b; j += 1; run = st
            else:
                st = run
            hi = st & 0xF0
            if hi in (0xC0, 0xD0):
                j += 1
            else:
                vel = body[j + 1]; j += 2
                if hi == 0x90 and vel > 0:
                    n += 1
        out[name] = n
    return out


def main():
    rows = []
    for path in sorted(glob.glob(BASE + '/*.mma')):
        name = os.path.basename(path)
        if name in SKIP:
            continue
        text = open(path).read()
        m = re.search(r'^DefGroove\s+(\S+)', text, re.M)
        if not m:
            rows.append((name, 'NO_GROOVE', {}))
            continue
        groove = m.group(1)
        with tempfile.NamedTemporaryFile('w', suffix='.mma', delete=False) as f:
            f.write(f'Include {path}\nGroove {groove}\nTimeSig 4/4\nTempo 120\n')
            for bar in range(1, 9):
                f.write(f'{bar} C7\n')
            song = f.name
        mid = song + '.mid'
        r = subprocess.run(['python3', MMA, '-f', mid, song],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(mid):
            rows.append((name, 'MMA_ERROR', {'stderr': r.stderr[-200:]}))
        else:
            rows.append((name, groove, track_counts(mid)))
        for p in (song, mid):
            try: os.unlink(p)
            except OSError: pass

    bad = []
    for name, groove, counts in rows:
        if groove in ('NO_GROOVE', 'MMA_ERROR'):
            bad.append((name, groove, counts)); continue
        drums = counts.get('Drum', 0)
        bass = counts.get('Bass', 0)
        chord = counts.get('Chord-Piano', 0)
        if drums == 0 or bass == 0 or chord == 0:
            bad.append((name, groove, counts))
    print(f'validated {len(rows)} files; problems {len(bad)}')
    for b in bad[:40]:
        print(' ', b[0], b[1], b[2] if isinstance(b[2], str) else
              {k: v for k, v in b[2].items() if k in ('Drum', 'Bass', 'Chord-Piano', 'Chord-Guitar')})
    # summary ranges
    import statistics
    for key in ('Drum', 'Bass', 'Chord-Piano', 'Chord-Guitar'):
        vals = [c[key] for _, g, c in rows if isinstance(c, dict) and key in c]
        if vals:
            print(f'{key}: tracks={len(vals)} notes min/median/max '
                  f'{min(vals)}/{statistics.median(vals)}/{max(vals)}')


if __name__ == '__main__':
    main()
