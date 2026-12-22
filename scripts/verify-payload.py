"""Offline release checks. No files are modified by this program."""
import argparse, hashlib, json, mmap, os, struct, sys
from pathlib import Path

# Compiler-emitted strings present in the actual native runtime paths, not a
# version resource or an installer label. Match section bytes, not PE overlays.
NATIVE_MARKERS = (
    b"_ayuMessagePopupGlass",
    b"_ayuControlDiscoveryBoundary",
    "AyuGram.ChatProfileGlass.Desktop".encode("utf-16le"),
)

def require(condition, error):
    if not condition:
        raise ValueError(error)

def inspect(path, setup=False):
    with path.open("rb") as f:
        length = os.fstat(f.fileno()).st_size
        require(length >= 512, "no complete PE image")
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            u16 = lambda pos: struct.unpack_from("<H", data, pos)[0]
            u32 = lambda pos: struct.unpack_from("<I", data, pos)[0]
            pe = u32(60)
            require(data[:2] == b"MZ" and 64 <= pe <= length-24 and data[pe:pe+4] == b"PE\0\0", "not a PE executable")
            machine, count, opts, flags = u16(pe+4), u16(pe+6), u16(pe+20), u16(pe+22)
            require(machine in ((0x14c, 0x8664) if setup else (0x8664,)), "unexpected PE machine; payload must be AMD64")
            require(flags & 2 and not flags & 0x2000, "PE is not an executable application")
            opt = pe+24
            require(opts >= 96 and 1 <= count <= 96 and opt+opts+40*count <= length, "invalid PE section table")
            require(u16(opt) == (0x20b if machine == 0x8664 else 0x10b), "invalid PE optional header")
            require(u16(opt+68) == 2, "expected Windows GUI subsystem")
            ranges = []
            for n in range(count):
                hdr = opt+opts+40*n
                size, begin = u32(hdr+16), u32(hdr+20)
                if size:
                    require(begin > 0 and begin+size <= length, "invalid PE section")
                    if u32(hdr+36) & 0x40000000:
                        ranges.append((begin, begin+size))
            require(ranges, "no readable PE sections")
            if not setup:
                for marker in NATIVE_MARKERS:
                    require(any(data.find(marker, a, b) >= 0 for a,b in ranges), "not a ChatProfileGlass application with the isolation patch")
            digest = hashlib.sha256(data).hexdigest()
    return {"name":path.name, "bytes":length, "machine":f"0x{machine:04x}", "sha256":digest}

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("exe",type=Path)
    cli.add_argument("--setup-header",action="store_true",help="only check the newly compiled Inno loader; not proof of installed payload")
    args = cli.parse_args()
    try:
        print(json.dumps(inspect(args.exe,args.setup_header)))
    except (ValueError,OSError,struct.error) as error:
        print(f"Refusing input: {error}",file=sys.stderr)
        sys.exit(1)
