"""Readers for the two optional data files of Hidden Secrets: Nostradamus.

Both are loaded once at startup by FUN_0053e2f0 and are NEVER written or read
anywhere else in nostradamus.exe. This was verified over all 7,503 decompiled
functions: each filename string has exactly one code reference, the only fwrite
helper caller is the profile saver, and no other function touches the target
globals. They are leftovers of DayTerium's shared engine code, which is why
neither file ships with the game or appears after playing. The record fields
cannot be named, because no code ever reads them; only the container layout is
known.

data.dat       FUN_005602f0("data.dat"), path relative to the working directory
  The whole file is read; record_count = file_size >> 5.
  The vector of 32-byte zero-initialised records (FUN_005602a0) is resized and the
  bytes are memcpy'd in. Trailing bytes (size % 32) are ignored.
  Globals: vector DAT_00611e84..e98, filename DAT_00611c30.

highscore.dat  FUN_00562770("highscore.dat")
  u32 count
  count x 24-byte entries (6 dwords), memcpy'd into table 0 (outer vector
  DAT_00611fc8, resized to 1 table; inner std::vector of 0x18-byte elements).
  Globals: DAT_00611fbc..fd0, filename DAT_00611f38 (char[0x80]).

Usage: python dat_parsers.py <file> [--kind data|highscore]   (kind is guessed from the name)
"""
import struct
import sys


def parse_data_dat(buf):
    n = len(buf) >> 5
    recs = [list(struct.unpack_from("<8I", buf, i * 32)) for i in range(n)]
    return {"kind": "data.dat", "records": n, "ignored_tail_bytes": len(buf) & 31, "rows": recs}


def parse_highscore_dat(buf):
    if len(buf) < 4:
        raise ValueError("highscore.dat shorter than its 4-byte count")
    count = struct.unpack_from("<I", buf, 0)[0]
    avail = (len(buf) - 4) // 24
    if count > avail:
        raise ValueError(f"count {count} but only {avail} entries present (the game would read past its buffer)")
    rows = [list(struct.unpack_from("<6I", buf, 4 + i * 24)) for i in range(count)]
    return {"kind": "highscore.dat", "count": count, "extra_bytes": len(buf) - 4 - count * 24, "rows": rows}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path = sys.argv[1]
    kind = sys.argv[sys.argv.index("--kind") + 1] if "--kind" in sys.argv else (
        "highscore" if "highscore" in path.lower() else "data")
    buf = open(path, "rb").read()
    doc = parse_highscore_dat(buf) if kind == "highscore" else parse_data_dat(buf)
    for k, v in doc.items():
        if k != "rows":
            print(f"{k}: {v}")
    for i, r in enumerate(doc["rows"]):
        print(f"  [{i}] " + " ".join(f"{x:08x}" for x in r))


if __name__ == "__main__":
    main()
