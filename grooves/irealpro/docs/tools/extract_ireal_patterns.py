#!/usr/bin/env python3
"""Extract and decode iReal Pro style patterns from the Mach-O binary.

The format observed in iReal Pro 2025.10:
  * a Swift String in a static array holds a pattern
  * a short header/prefix area (typically padded to 32 bytes) holds
    editor/continuation data
  * the body starts after the first NUL run and is space-separated hex
    bytes
  * hex bytes decode as MIDI delta (VLQ) + status + data, running status
  * placeholder tokens:
      m1..m5  chord-tone slots (harmony) / kit sounds (drums)
      q1..q5  second chord voicing (harmony)
      RXX     root-relative note (bass)

This script is read-only analysis tooling; it does not modify the app.
"""
import argparse
import os
import re
import struct

BASE = 0x100000000


class Slice:
    def __init__(self, path):
        self.data = open(path, 'rb').read()
        # If this is a universal (fat) Mach-O, use the x86-64 slice.
        if self.data[:4] == b'\xca\xfe\xba\xbe':
            n = struct.unpack('>I', self.data[4:8])[0]
            off = 8
            for _ in range(n):
                cputype, _, slice_off, size, _ = struct.unpack(
                    '>iiIII', self.data[off:off + 20])
                off += 20
                if cputype == 0x1000007:          # CPU_TYPE_X86_64
                    self.data = self.data[slice_off:slice_off + size]
                    break
            else:
                raise ValueError('no x86-64 slice in ' + path)

    def read(self, va, n):
        return self.data[va - BASE:va - BASE + n]

    def qword(self, va):
        return struct.unpack('<Q', self.read(va, 8))[0]

    def string_at(self, va):
        """Read a Swift String pair at `va`, returning bytes or None."""
        count = self.qword(va)
        ptr = self.qword(va + 8)
        # Swift String: the second word is either an immortal literal
        # pointer (top byte 0x80) or, for a small string, the remaining
        # characters plus flags 0xE0|length in the top byte.
        if (ptr >> 56) & 0xF0 == 0xE0:    # small string: inline
            raw = struct.pack('<Q', count) + struct.pack('<Q', ptr)
            length = (ptr >> 56) & 0xF
            return raw[:length]
        if ptr >> 63:                     # immortal literal pointer
            return self.read(ptr & 0x7FFFFFFFFFFFFFFF, count & 0xFFFFFFFFFFFF)
        return None

    def array_strings(self, obj_va):
        """Read a Swift static array of Strings (count at +0x10, data at +0x20)."""
        count = self.qword(obj_va + 0x10)
        return [self.string_at(obj_va + 0x20 + i * 16) for i in range(count)]


def tokenize(pattern):
    """Split a pattern string into tokens; NULs and spaces are separators."""
    return [t.decode('latin-1') for t in re.split(rb'[ \x00]+', pattern) if t]


def vlq(bs, i):
    value = 0
    while True:
        b = bs[i]
        i += 1
        value = (value << 7) | (b & 0x7F)
        if not b & 0x80:
            return value, i


def decode(pattern, header=32):
    """Decode a pattern string into a list of events.

    Events are tuples:
      (tick, kind, status, note_token, velocity_token)
    where kind is 'on', 'off', 'cc', 'pc'.
    Placeholder tokens are returned verbatim so the caller can map them.
    Resolution is 480 PPQ (MIDI ticks).

    Two stream shapes occur:
      * normal delta-time-first MIDI;
      * short fragments that start directly with a status byte (the
        first delta is implicit zero).
    We try the standard parse first and fall back to status-first only
    if the standard parse is not clean.
    """
    if pattern is None:
        return []
    # Layout: [header/padding][first NUL run][MIDI byte stream].
    # The NUL run length varies; use its end as the body start.  Patterns
    # without a NUL run (short fragments) are decoded whole.
    z = pattern.find(b'\x00')
    if z >= 0:
        j = z
        while j < len(pattern) and pattern[j] == 0:
            j += 1
        body = pattern[j:] if j < len(pattern) else pattern
    else:
        body = pattern
    tokens = tokenize(body)
    vals = [int(t, 16) if re.fullmatch(r'[0-9A-Fa-f]{2}', t) else None
            for t in tokens]

    events, consumed, ok = _parse_stream(vals, tokens, False)
    if ok:
        return events
    events2, consumed2, ok2 = _parse_stream(vals, tokens, True)
    if ok2:
        return events2
    return events if consumed >= consumed2 else events2


def _parse_stream(vals, tokens, implicit_first):
    i = tick = 0
    run = None
    events = []
    while i < len(vals):
        if implicit_first and i == 0:
            dt = 0
        else:
            dt, i = vlq_any(vals, i)
            if dt is None:
                return events, i, False
        if i >= len(vals):
            return events, i, True
        tick += dt
        status = vals[i]
        if status == 0xFF:                # meta
            i += 1
            if i >= len(vals):
                return events, i, True
            ln, i = vlq_any(vals, i)
            if ln is None or i + ln > len(vals):
                return events, i, False
            i += ln
            continue
        # A byte >= 0x80 is a status; anything else (including placeholder
        # tokens, which are < 0x80 as bytes) is data under running status.
        if status is not None and status & 0x80:
            run = status
            i += 1
        else:
            status = run
            if status is None:
                return events, i, False
        hi = status & 0xF0
        if hi in (0xC0, 0xD0):
            if i >= len(vals):
                return events, i, False
            events.append((tick, 'pc', status, tokens[i], None))
            i += 1
        else:
            if i + 2 > len(vals):
                return events, i, False
            events.append((tick,
                           'on' if (hi == 0x90 and vals[i + 1]) else
                           ('off' if hi in (0x80, 0x90) else 'cc'),
                           status, tokens[i], tokens[i + 1]))
            i += 2
    return events, i, True


def vlq_any(vals, i):
    value = 0
    while i < len(vals):
        b = vals[i]
        if b is None:
            return None, i
        i += 1
        value = (value << 7) | (b & 0x7F)
        if not b & 0x80:
            return value, i
    return None, i


def summarize(pattern, header=32):
    events = decode(pattern, header)
    notes = [e for e in events if e[1] == 'on']
    return {
        'length': len(pattern) if pattern else 0,
        'tokens': len(tokenize(pattern[header:])) if pattern else 0,
        'events': len(events),
        'note_ons': len(notes),
        'last_tick': max((e[0] for e in events), default=0),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--slice',
                    default=os.path.join(os.path.dirname(__file__),
                                         'slices', 'iRealPro_x86_64.bin'),
                    help='thin Mach-O slice (default)')
    ap.add_argument('--app',
                    default='/home/kratib/src/music/irealpro-sre/'
                            'iReal Pro 2025.10/iReal Pro.app/Contents/MacOS/iReal Pro',
                    help='read the universal app binary directly (x86-64 slice)')
    ap.add_argument('--array', action='append', default=[],
                    help='label=address of a static string array')
    ap.add_argument('--show', type=int, default=1,
                    help='number of variants to print per array')
    args = ap.parse_args()

    sl = Slice(args.app if args.app else args.slice)
    for spec in args.array:
        label, addr = spec.split('=', 1)
        strings = sl.array_strings(int(addr, 0))
        print(f'=== {label} @ {addr}: {len(strings)} variant(s)')
        for n, s in enumerate(strings[:args.show]):
            info = summarize(s)
            print(f'  v{n}: {info}')
            for e in decode(s)[:40]:
                print('     ', e)
            print()


if __name__ == '__main__':
    main()
