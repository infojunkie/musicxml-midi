#!/usr/bin/env python3
"""Add all instrument pattern dictionaries/variants to irealpro-styles.json.

Inputs produced by the Ghidra scripts in ghidra_scripts/:
  * class_refs.tsv        class -> accessor -> style init callers
  * instrument_inits.json instrument class -> initializer function
  * disasm.txt            disassembly of initializers + helper closure
"""
import json
import os
import re
import sys
from collections import deque

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import asmparse as ap
import extract_ireal_patterns as ex

BASE = TOOLS + '/'
JSON_PATH = os.path.join(TOOLS, '..', 'irealpro-styles.json')
APP = ('/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/'
       'iReal Pro.app/Contents/MacOS/iReal Pro')
TEXT_LO, TEXT_HI = 0x100002370, 0x10048ff9a
CALL_SWIFT_ONCE = 0x10049158a

funcs = ap.parse_functions(BASE + 'disasm.txt')
instr_map = json.load(open(BASE + 'instrument_map.json'))['instr']
inits = json.load(open(BASE + 'instrument_inits.json'))
sl = ex.Slice(APP)

_dict_cache = {}
_call_cache = {}


def dicts_for(func):
    if func not in _dict_cache:
        _dict_cache[func] = ap.dictionaries(ap.parse_stores(funcs.get(func, [])))
    return _dict_cache[func]


def calls_for(func):
    if func not in _call_cache:
        out = []
        for line in funcs.get(func, []):
            m = re.search(r'CALL (0x[0-9a-f]+)', line)
            if m:
                t = int(m.group(1), 16)
                if TEXT_LO <= t < TEXT_HI:
                    out.append(f'FUN_{t:09x}')
        _call_cache[func] = out
    return _call_cache[func]


def swift_once_targets(func):
    """LEA RSI,[func] followed (within a few instructions) by CALL swift_once."""
    out = []
    lines = funcs.get(func, [])
    for i, line in enumerate(lines):
        m = re.search(r'LEA RSI,\[(0x[0-9a-f]+)\]', line)
        if not m:
            continue
        t = int(m.group(1), 16)
        if not (TEXT_LO <= t < TEXT_HI):
            continue
        for l2 in lines[i + 1:i + 6]:
            if f'CALL 0x{CALL_SWIFT_ONCE:x}' in l2:
                out.append(f'FUN_{t:09x}')
                break
    return out


def call_tree_dicts(root):
    """Collect all dictionaries in the call tree rooted at `root`."""
    seen = set()
    out = []
    q = deque([root])
    while q:
        f = q.popleft()
        if f in seen:
            continue
        seen.add(f)
        out.extend((f, base, keys) for base, keys in dicts_for(f))
        q.extend(calls_for(f))
    return out


def read_array(addr):
    """Read a Swift static array of Strings; returns list or None."""
    if addr is None:
        return None
    try:
        strings = sl.array_strings(addr)
    except Exception:
        return None
    if any(s is None for s in strings):
        return None
    try:
        return [s.decode('latin-1') for s in strings]
    except Exception:
        return None


def materialise(dictionary):
    """key -> list of pattern strings, plus unresolved address info."""
    out = {}
    unresolved = {}
    for key, addr in dictionary.items():
        arr = read_array(addr)
        if arr is None:
            unresolved[key] = f'{addr:x}' if addr is not None else None
            out[key] = None
        else:
            out[key] = arr
    return out, unresolved


def best_keys(entries):
    """entries: (func, base, keys) or (base, keys); return the largest key dict."""
    if not entries:
        return None
    e = max(entries, key=lambda x: len(x[-1]))
    return e[-1]


def extract_for_class(icls, kind):
    init = inits[icls][0]
    sections = {}
    unresolved = {}

    if kind in ('harmony', 'harmony2'):
        best = best_keys(dicts_for(init))
        if best is None:
            best = best_keys(call_tree_dicts(init))
        if best is None:
            return None, {'error': 'no dictionary found'}
        data, unr = materialise(best)
        sections['rhythms'] = data
        if unr:
            sections['unresolved'] = unr

    elif kind == 'drums':
        best = best_keys(dicts_for(init))
        if best is None:
            best = best_keys(call_tree_dicts(init))
        if best is None:
            return None, {'error': 'no dictionary found'}
        data, unr = materialise(best)
        sections['grooves'] = data
        if unr:
            sections['unresolved'] = unr

    elif kind == 'bass':
        # groups: dictionary built by the swift_once initializer
        groups = None
        for target in swift_once_targets(init):
            keys = best_keys(call_tree_dicts(target))
            if keys is not None:
                groups = keys
                break
        if groups is None:
            groups = best_keys(dicts_for(init))
        if groups is not None:
            data, unr = materialise(groups)
            sections['groups'] = data
            sections['groupsType'] = 'chord-quality selectors'
            if unr:
                sections.setdefault('unresolved', {})['groups'] = unr

        # lines: dictionary/ies built by direct calls from the initializer
        line_dicts = []
        for target in calls_for(init):
            if target == init:
                continue
            line_dicts.extend(call_tree_dicts(target))
        merged = {}
        sources = []
        for f, base, d in line_dicts:
            for k, addr in d.items():
                merged[k] = addr
                sources.append(f)
        if merged:
            data, unr = materialise(merged)
            sections['lines'] = data
            sections['linesSources'] = sorted(set(sources))
            if unr:
                sections.setdefault('unresolved', {})['lines'] = unr

        if not sections:
            return None, {'error': 'no bass dictionaries found'}

    return sections, None


def main():
    doc = json.load(open(JSON_PATH))
    total = 0
    selectors = 0
    problems = []
    for pack in doc['packs']:
        for style in pack['styles']:
            patterns = {}
            for kind, icls in style['instruments'].items():
                sections, err = extract_for_class(icls, kind)
                if sections is None:
                    patterns[kind] = {'error': err}
                    problems.append((style['class'], kind, err))
                    continue
                patterns[kind] = sections
                for sec, data in sections.items():
                    if sec in ('unresolved', 'linesSources', 'groupsType'):
                        continue
                    n = sum(len(v) for v in data.values() if v)
                    if kind == 'bass' and sec == 'groups':
                        selectors += n
                    else:
                        total += n
            style['patterns'] = patterns
    doc['patternFormat'] = {
        'source': 'Swift String literals in the style initializer dictionaries',
        'encoding': ('first 32 bytes: header/padding (NUL-padded); remainder: '
                     'space-separated hex MIDI bytes; 480 PPQ; placeholders '
                     'm1..m5/q1..q5 (voice slots) and Rxx (root-relative note)'),
        'variants': 'each dictionary key maps to a list of alternative pattern strings',
        'groups': ('bass.groups is selection metadata: it maps a bass group '
                   'to the iReal Pro chord-quality tokens it covers; it is not '
                   'a pattern dictionary'),
        'lineSources': 'initializer functions that contributed bass lines dictionaries',
    }
    doc['patternVariantCount'] = total
    doc['groupSelectorCount'] = selectors
    doc['patternCount'] = total + selectors
    with open(JSON_PATH, 'w') as f:
        json.dump(doc, f, indent=2)
        f.write('\n')
    print(f'wrote {JSON_PATH}: {total} pattern variants, {selectors} group selectors')
    print('problems', len(problems), problems[:10])
    # per-section coverage
    from collections import Counter
    cov = Counter()
    for pack in doc['packs']:
        for style in pack['styles']:
            for kind, sec in style['patterns'].items():
                if 'error' in sec:
                    cov[kind + ':error'] += 1
                else:
                    for s in sec:
                        if s not in ('unresolved', 'linesSources'):
                            cov[kind + ':' + s] += 1
    print(dict(cov))


if __name__ == '__main__':
    main()
