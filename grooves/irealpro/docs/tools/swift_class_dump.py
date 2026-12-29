#!/usr/bin/env python3
"""Dump Swift class metadata (fields, offsets, vtable slots) from the iReal Pro
x86_64 Mach-O slice.

The Swift runtime layout used here comes from include/swift/ABI/Metadata.h:

  TargetClassDescriptor (after TargetContextDescriptor + TargetTypeContextDescriptor)
    +0x14 SuperclassType
    +0x18 MetadataNegativeSizeInWords / ResilientMetadataBounds
    +0x1c MetadataPositiveSizeInWords / ExtraClassFlags
    +0x20 NumImmediateMembers
    +0x24 NumFields
    +0x28 FieldOffsetVectorOffset (words from metadata base)
    +0x2c VTableDescriptorHeader { VTableOffset, VTableSize } (words / count)

  TargetMethodDescriptor entries are two words: flags, relative Impl pointer.

Field records start 16 bytes into the field descriptor and are 12 bytes each:
flags, relative mangled-type-name pointer, relative field-name pointer.
"""
import argparse
import struct
import sys

BINARY = ("/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/"
          "iReal Pro.app/Contents/MacOS/iReal Pro")
X86_64 = 0x01000007


class MachO:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        magic, n = struct.unpack_from(">II", self.data, 0)
        if magic != 0xCAFEBABE:
            raise SystemExit("not a fat Mach-O")
        self.slice_off = None
        for i in range(n):
            cputype, _, off, size, _ = struct.unpack_from(">IIIII", self.data, 8 + i * 20)
            if cputype == X86_64:
                self.slice_off = off
        if self.slice_off is None:
            raise SystemExit("no x86_64 slice")
        self.segments = []
        self.sections = []
        self._parse_load_commands()

    def _parse_load_commands(self):
        d, s = self.data, self.slice_off
        ncmds = struct.unpack_from("<I", d, s + 16)[0]
        o = s + 32
        for _ in range(ncmds):
            cmd, cmdsize = struct.unpack_from("<II", d, o)
            if cmd == 0x19:  # LC_SEGMENT_64
                name = d[o + 8:o + 24].split(b"\0")[0].decode()
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", d, o + 24)
                self.segments.append((name, vmaddr, vmsize, fileoff, filesize))
                nsects = struct.unpack_from("<I", d, o + 64)[0]
                so = o + 72
                for _ in range(nsects):
                    sect = d[so:so + 16].split(b"\0")[0].decode()
                    seg = d[so + 16:so + 32].split(b"\0")[0].decode()
                    addr, size, off = struct.unpack_from("<QQI", d, so + 32)
                    self.sections.append((seg, sect, addr, size, off))
                    so += 80
            o += cmdsize

    def va2off(self, va):
        for _, vm, vs, fo, fs in self.segments:
            if vm <= va < vm + vs:
                return self.slice_off + fo + (va - vm)
        raise ValueError(f"VA {va:#x} not mapped")

    def get(self, va, n):
        o = self.va2off(va)
        return self.data[o:o + n]

    def u32(self, va):
        return struct.unpack("<I", self.get(va, 4))[0]

    def i32(self, va):
        return struct.unpack("<i", self.get(va, 4))[0]

    def u64(self, va):
        return struct.unpack("<Q", self.get(va, 8))[0]

    def rel(self, va):
        return (va + self.i32(va)) & 0xFFFFFFFFFFFFFFFF

    def cstr(self, va):
        b = self.get(va, 512)
        return b.split(b"\0")[0].decode("utf-8", "replace")


def dump(m, class_va):
    print(f"class object {class_va:#x}")
    print(f"  isa {m.u64(class_va):#x}  superclass {m.u64(class_va + 8):#x}")
    desc = m.u64(class_va + 0x40)
    print(f"  descriptor {desc:#x}  flags {m.u32(desc):#x}")
    print(f"  name {m.cstr(m.rel(desc + 0x08))!r}")
    field_desc = m.rel(desc + 0x10)
    print(f"  field descriptor {field_desc:#x}")
    num_fields = m.u32(desc + 0x24)
    field_off_vec = m.u32(desc + 0x28)
    print(f"  NumImmediateMembers {m.u32(desc + 0x20)}  NumFields {num_fields}  "
          f"FieldOffsetVectorOffset {field_off_vec:#x} words")
    print("  fields:")
    for i in range(num_fields):
        rec = field_desc + 0x10 + i * 12
        flags = m.u32(rec)
        type_va = m.rel(rec + 4)
        name_va = m.rel(rec + 8)
        off = m.u64(class_va + field_off_vec * 8 + i * 8)
        print(f"    {i:2} +{off:#04x}  {m.cstr(name_va):32}  flags={flags:#x}  "
              f"type={type_va:#x}")
    vto = m.u32(desc + 0x2c)
    vts = m.u32(desc + 0x30)
    print(f"  vtable offset {vto:#x} words  size {vts}")
    vbase = class_va + vto * 8
    real = []
    for i in range(vts):
        ptr = m.u64(vbase + i * 8)
        if ptr not in (0, 0x1009FB7E0):
            real.append((i, vbase + i * 8, ptr))
    print(f"  vtable {vbase:#x}..{vbase + vts * 8:#x}, {len(real)} non-deleted slots")
    for i, slot, ptr in real:
        print(f"    slot {i:3} {slot:#x} -> {ptr:#x}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("classes", nargs="+", help="Swift class-object virtual addresses")
    ap.add_argument("--binary", default=BINARY)
    args = ap.parse_args()
    m = MachO(args.binary)
    for spec in args.classes:
        dump(m, int(spec, 0))
        print()


if __name__ == "__main__":
    sys.exit(main())
