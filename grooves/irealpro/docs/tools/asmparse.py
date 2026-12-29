import re

CALL_STATIC = 0x100491560     # _swift_initStaticObject in the x86-64 slice
CALL_DICT_ALLOC = 0x10049155a

REG64 = ['RAX','RBX','RCX','RDX','RSI','RDI','RBP','RSP',
         'R8','R9','R10','R11','R12','R13','R14','R15']
REG32_TO_64 = {'EAX':'RAX','EBX':'RBX','ECX':'RCX','EDX':'RDX','ESI':'RSI',
               'EDI':'RDI','EBP':'RBP','ESP':'RSP'}
for i in range(8,16):
    REG32_TO_64[f'R{i}D'] = f'R{i}'

def u64(v):
    return v & ((1 << 64) - 1)

def imm(s):
    s = s.strip()
    neg = s.startswith('-')
    if neg: s = s[1:]
    v = int(s, 16)
    return u64(-v) if neg else u64(v)

def parse_functions(path):
    funcs = {}
    name = None; lines = []
    for line in open(path):
        m = re.match(r'### (FUN_[0-9a-f]+)', line)
        if m:
            if name: funcs[name] = lines
            name = m.group(1); lines = []
        elif name:
            lines.append(line.rstrip('\n'))
    if name: funcs[name] = lines
    return funcs

STORE = re.compile(r'MOV (qword|byte|word|dword) ptr \[(R[A-Z0-9]+)(?: \+ (-?0x[0-9a-f]+))?\],(.+)$')
MOVI = re.compile(r'MOV (R[A-Z0-9]+),(.+)$')
LEA = re.compile(r'LEA (R[A-Z0-9]+),\[(0x[0-9a-f]+)\]')
LEA_REG = re.compile(r'LEA (R[A-Z0-9]+),\[(R[A-Z0-9]+)(?: \+ (0x[0-9a-f]+))?\]')
CALL = re.compile(r'CALL (0x[0-9a-f]+)')
ADD = re.compile(r'(ADD|SUB) (R[A-Z0-9]+),(0x[0-9a-f]+)')
INCDEC = re.compile(r'(INC|DEC) (R[A-Z0-9]+)')
BITWISE = re.compile(r'(OR|AND|XOR) (R[A-Z0-9]+),(0x[0-9a-f]+)')
MEM = re.compile(r'qword ptr \[(0x[0-9a-f]+)\]')

def norm_reg(r):
    return REG32_TO_64.get(r, r)

def parse_stores(lines):
    regs = {}
    stores = []   # (base_token, off, value_or_None, kind)
    last_lea = {}
    rax_kind = None
    ptr_token = {}
    token_counter = [0]

    def token(reg):
        if reg not in ptr_token:
            token_counter[0] += 1
            ptr_token[reg] = 'T%d' % token_counter[0]
        return ptr_token[reg]

    def clear_token(reg):
        ptr_token.pop(reg, None)
    for line in lines:
        line = re.sub(r'^[0-9a-f]{6,}\s+', '', line.strip())
        m = CALL.match(line)
        if m:
            target = int(m.group(1), 16)
            # clobber caller-saved regs
            for r in ('RAX','RCX','RDX','RSI','RDI','R8','R9','R10','R11'):
                regs.pop(r, None)
                clear_token(r)
            if target == CALL_STATIC:
                # object argument is in RSI (second argument)
                addr = last_lea.get('RSI')
                rax_kind = ('static', addr) if addr is not None else None
            else:
                rax_kind = None
            last_lea = {}
            continue
        m = LEA.match(line)
        if m:
            r, a = m.group(1), int(m.group(2), 16)
            regs[r] = ('addr', a)
            last_lea[r] = a
            clear_token(r)
            if r == 'RAX': rax_kind = None
            continue
        m = LEA_REG.match(line)
        if m:
            dst, base, offs = m.group(1), m.group(2), m.group(3)
            off = int(offs, 16) if offs else 0
            if base in regs and regs[base][0] in ('imm', 'addr'):
                kind, v = regs[base]
                regs[dst] = (kind, u64(v + off))
                clear_token(dst)
            else:
                regs[dst] = ('unknown', None)
                ptr_token[dst] = token(base)
            if dst == 'RAX': rax_kind = regs[dst] if regs[dst][0] == 'static' else None
            continue
        m = ADD.match(line)
        if m:
            op, r, v = m.group(1), m.group(2), int(m.group(3), 16)
            if r in regs and regs[r][0] == 'imm':
                regs[r] = ('imm', u64(regs[r][1] + v if op == 'ADD' else regs[r][1] - v))
            else:
                regs.pop(r, None)
                clear_token(r)
            continue
        m = INCDEC.match(line)
        if m:
            op, r = m.group(1), m.group(2)
            if r in regs and regs[r][0] == 'imm':
                regs[r] = ('imm', u64(regs[r][1] + (1 if op == 'INC' else -1)))
            else:
                regs.pop(r, None); clear_token(r)
            continue
        m = BITWISE.match(line)
        if m:
            op, r, v = m.group(1), m.group(2), int(m.group(3), 16)
            if r in regs and regs[r][0] == 'imm':
                a = regs[r][1]
                regs[r] = ('imm', u64(a | v if op == 'OR' else (a & v if op == 'AND' else a ^ v)))
            else:
                regs.pop(r, None); clear_token(r)
            continue
        m = STORE.match(line)
        if m:
            size, base, offs, src = m.groups()
            off = int(offs, 16) if offs else 0
            if off < 0: off += 1 << 64
            src = src.strip()
            val = None; kind = None
            if src.startswith('0x') or src.startswith('-0x'):
                val = ('imm', imm(src))
            elif src in ('RAX','EAX'):
                if rax_kind is not None:
                    val = rax_kind
                elif 'RAX' in regs:
                    val = regs['RAX']
            elif norm_reg(src) in regs:
                val = regs[norm_reg(src)]
            mm = MEM.match(src)
            if mm and val is None:
                val = ('mem', int(mm.group(1), 16))
            stores.append((token(base), off, size, val))
            continue
        m = MOVI.match(line)
        if m:
            dst, src = m.group(1), m.group(2).strip()
            d64 = norm_reg(dst)
            if src.startswith('0x') or src.startswith('-0x'):
                regs[d64] = ('imm', imm(src))
                clear_token(d64)
            elif norm_reg(src) in regs:
                regs[d64] = regs[norm_reg(src)]
                if regs[d64][0] in ('imm', 'addr', 'static', 'mem'):
                    clear_token(d64)
                else:
                    ptr_token[d64] = token(norm_reg(src))
            else:
                mm = MEM.match(src)
                regs[d64] = ('mem', int(mm.group(1), 16)) if mm else ('unknown', None)
                if not mm:
                    ptr_token[d64] = token(norm_reg(src))
                else:
                    clear_token(d64)
            if d64 == 'RAX':
                rax_kind = regs[d64] if regs[d64][0] == 'static' else None
            continue
    return stores

def decode_small(w1, w2):
    if w1 is None or w2 is None: return None
    if (w2 >> 56) & 0xF0 != 0xE0: return None
    length = (w2 >> 56) & 0x0F
    if length == 0 or length > 15: return None
    raw = w1.to_bytes(8, 'little') + w2.to_bytes(8, 'little')
    try: s = raw[:length].decode('ascii')
    except UnicodeDecodeError: return None
    if not all(32 <= ord(c) < 127 for c in s): return None
    return s

def dictionaries(stores):
    bybase = {}
    for base, off, size, val in stores:
        if size != 'qword': continue
        bybase.setdefault(base, {})[off] = val
    out = []
    for base, st in bybase.items():
        keys = {}
        for off in sorted(st):
            if off < 0x20: continue
            v1 = st.get(off); v2 = st.get(off + 8)
            if not v1 or not v2 or v1[0] != 'imm' or v2[0] != 'imm': continue
            s = decode_small(v1[1], v2[1])
            if s is None: continue
            v = st.get(off + 0x10)
            keys[s] = v[1] if v and v[0] == 'static' else None
        if keys:
            out.append((base, keys))
    return out
