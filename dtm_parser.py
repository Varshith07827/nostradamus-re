"""Parser for DayTerium .dtm scene-tree files (Hidden Secrets: Nostradamus, data/data.dtm).

Format (reverse engineered, little-endian):

  Header (28 bytes)
    char[4]  magic        "DATA"
    u32      unknown0     (0x0000FD00)
    u32      root_offset  offset of first node (0x1C)
    u32      tree_end     offset where the node tree ends
    u32      node_count?  (count of top-level entries incl. root)
    u32      unknown1
    u32      unknown2

  Node (recursive)
    char[21] name         CP1251, NUL-terminated, padded with 0xFD
    u8[3]    flags        unknown (usually 0)
    f32[8]   quad         four corner points (x0,y0,x1,y1,x2,y2,x3,y3) in 800x600 screen space
    u32      type         node type id (0=root, 1=menu/container, 3=image, 6=progress bar, ...)
    u16      prop_count
    u16      child_count
    prop_count x { u16 key_len; u16 val_len; char key[key_len]; char val[val_len] }
    child_count x Node

Property names use Hungarian prefixes: _s string, _i int, _f float, _b bool,
_col colour (decimal RGB), _key resource id.

Usage:  python dtm_parser.py <data.dtm> [out.json]
"""
import json
import struct
import sys
from collections import Counter

ENC = "cp1251"


class Reader:
    def __init__(self, buf):
        self.b = buf
        self.p = 0

    def take(self, n):
        if self.p + n > len(self.b):
            raise EOFError(f"read past end at 0x{self.p:x}")
        v = self.b[self.p:self.p + n]
        self.p += n
        return v

    def u16(self):
        return struct.unpack("<H", self.take(2))[0]

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def floats(self, n):
        return list(struct.unpack(f"<{n}f", self.take(4 * n)))


def read_node(r, depth=0):
    off = r.p
    raw = r.take(21)
    name = raw.split(b"\x00", 1)[0].decode(ENC, "replace")
    flags = list(r.take(3))
    q = r.floats(8)
    ntype = r.u32()
    nprops = r.u16()
    nchild = r.u16()
    props = {}
    for _ in range(nprops):
        kl = r.u16()
        vl = r.u16()
        k = r.take(kl).decode(ENC, "replace")
        v = r.take(vl).decode(ENC, "replace")
        props[k] = v
    node = {
        "name": name,
        "offset": off,
        "type": ntype,
        "quad": [round(x, 2) for x in q],
        "props": props,
    }
    if any(flags):
        node["flags"] = flags
    node["children"] = [read_node(r, depth + 1) for _ in range(nchild)]
    return node


def read_props(r, n):
    out = {}
    for _ in range(n):
        kl = r.u16()
        vl = r.u16()
        k = r.take(kl).decode(ENC, "replace")
        out[k] = r.take(vl).decode(ENC, "replace")
    return out


def parse(path):
    buf = open(path, "rb").read()
    r = Reader(buf)
    magic = r.take(4)
    if magic != b"DATA":
        raise ValueError(f"bad magic {magic!r}")
    _unk, tree_off, index_off, index_count, res_off, res_size = [r.u32() for _ in range(6)]

    # 1. scene tree: a single root node ("Main")
    r.p = tree_off
    root = read_node(r)
    tree_end = r.p

    # 2. image resource table: 60-byte blank header, u16 fields/record, u16 record count
    r.p = res_off + 60
    fields = r.u16()
    count = r.u16()
    resources = [read_props(r, fields) for _ in range(count)]
    res_end = r.p

    # 3. index of top-level screens: {char[21] name; u8[3]; u32 offset; u32 size}
    r.p = index_off
    index = []
    for _ in range(index_count):
        name = r.take(21).split(b"\x00", 1)[0].decode(ENC, "replace")
        r.take(3)
        index.append({"name": name, "offset": r.u32(), "size": r.u32()})

    return {
        "header": {"tree_offset": tree_off, "index_offset": index_off, "index_count": index_count,
                   "resource_offset": res_off, "resource_size": res_size},
        "check": {"tree_end": tree_end, "resource_end": res_end, "file_end": r.p, "file_size": len(buf)},
        "root": root,
        "resources": resources,
        "index": index,
    }


def walk(n, d=0):
    yield n, d
    for c in n["children"]:
        yield from walk(c, d + 1)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    doc = parse(src)
    print("header:", {k: hex(v) for k, v in doc["header"].items()})
    print("check: ", {k: hex(v) for k, v in doc["check"].items()})
    nodes = list(walk(doc["root"]))
    print(f"total nodes: {len(nodes)}  image resources: {len(doc['resources'])}  index entries: {len(doc['index'])}")
    print("screens:", ", ".join(e["name"] for e in doc["index"]))
    types = Counter(n["type"] for n, _ in nodes)
    print("node types:", dict(sorted(types.items())))
    keys = Counter(k for n, _ in nodes for k in n["props"])
    print("top property keys:", keys.most_common(40))
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        print("wrote", out)


if __name__ == "__main__":
    main()
