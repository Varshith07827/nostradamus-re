"""Reader for Hidden Secrets: Nostradamus save files (profile.dat).

Default location: C:\\ProgramData\\DayTerium\\Nostradamus\\profile.dat
(SexyAppBase::Init: SHGetFolderPath(CSIDL_COMMON_APPDATA) + "\\DayTerium\\Nostradamus\\").

Format recovered from nostradamus.exe with Ghidra 12.1.4 via REA:
  load   FUN_0055fd70   reads the whole file, copies a 0x30-byte header, then one
                        0x100-byte record per player into a linked list
  save   FUN_0055f850   fwrite(header, 0x30) then fwrite(record, 0x100) per player
  create FUN_00560020   fills the default record (see the defaults below)
  delete FUN_0055f520

Header (0x30 bytes, little-endian)
  +0x00 u32        player_count
  +0x04 wchar[20]  current player name (UTF-16LE, NUL-terminated, max 19 chars)
  +0x2C u32        record_size, must be 0x100 (otherwise the file is ignored)

Player record (0x100 bytes)                                default   evidence
  +0x00 wchar[20]  name                                    -         FUN_0055f350 name compare
  +0x28 u8         fullscreen                              global    -> SwitchScreenMode(!fs)
  +0x29 u8         custom cursors                          global    options checkbox
  +0x2C f32        music volume                            0.5       vtable+0xF0 (SetMusicVolume)
  +0x30 f32        sound volume                            0.7       vtable+0xF4 (SetSfxVolume)
  +0x34 u32        difficulty 0=easy (timer bar) 1=hard    0         FUN_005390b0 "btnHard", FUN_005981d0
  +0x38 u8         difficulty chosen                       0         FUN_005390b0
  +0x3C u32        current chapter (0..39, 40 = finished)  0         "level_story_%i_%i", FUN_00597600
  +0x40 u32        highest chapter unlocked                0         FUN_00544bc0 / FUN_00597600
  +0x44 u32        current level in chapter (0..3)         0         FUN_00597600 (>3 -> next chapter)
  +0x48 u32[40]    best level reached per chapter, 0-based 0         FUN_00542c60 level buttons
  +0xE8 ...        unused (zero)
  +0xFC u8         all levels selectable                   0         FUN_00542c60
Volume slots +0x2C/+0x30 follow SexyAppBase's virtual order, so they are inferred
rather than proven.

Usage: python profile_parser.py [profile.dat] [--json]
"""
import json
import struct
import sys

DEFAULT = r"C:\ProgramData\DayTerium\Nostradamus\profile.dat"
HDR = 0x30
REC = 0x100


def wstr(b):
    s = b.decode("utf-16-le", "replace")
    return s.split("\x00", 1)[0]


def parse(data):
    if len(data) < HDR:
        raise ValueError("file shorter than header")
    count = struct.unpack_from("<I", data, 0)[0]
    current = wstr(data[4:0x2C])
    rec_size = struct.unpack_from("<I", data, 0x2C)[0]
    out = {"player_count": count, "current_player": current, "record_size": rec_size, "players": []}
    if rec_size != REC:
        out["warning"] = "record_size != 0x100: the game would ignore this file"
        return out
    for i in range(count):
        o = HDR + i * REC
        r = data[o:o + REC]
        if len(r) < REC:
            out["warning"] = f"truncated at player {i}"
            break
        music, sfx = struct.unpack_from("<ff", r, 0x2C)
        diff = struct.unpack_from("<I", r, 0x34)[0]
        chapter, unlocked, level = struct.unpack_from("<III", r, 0x3C)
        per_chapter = list(struct.unpack_from("<40I", r, 0x48))
        out["players"].append({
            "name": wstr(r[0:0x28]),
            "fullscreen": bool(r[0x28]),
            "custom_cursors": bool(r[0x29]),
            "music_volume": round(music, 3),
            "sound_volume": round(sfx, 3),
            "difficulty": {0: "easy", 1: "hard"}.get(diff, diff),
            "difficulty_chosen": bool(r[0x38]),
            "current_chapter": chapter + 1,
            "current_level": level + 1,
            "position": f"Level_{chapter + 1}_{level + 1}" if chapter < 40 else "game finished",
            "highest_chapter_unlocked": unlocked + 1,
            # stored 0-based: level button i is enabled when i <= value
            "best_level_per_chapter": {c + 1: v + 1 for c, v in enumerate(per_chapter) if v or c <= unlocked},
            "all_levels_selectable": bool(r[0xFC]),
            "unknown_nonzero": {hex(k): r[k] for k in list(range(0x2A, 0x2C)) + list(range(0x39, 0x3C))
                                + list(range(0xE8, 0xFC)) + list(range(0xFD, 0x100)) if r[k]},
        })
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else DEFAULT
    doc = parse(open(path, "rb").read())
    if "--json" in sys.argv:
        print(json.dumps(doc, ensure_ascii=False, indent=2))
        return
    print(f"{path}: {doc['player_count']} player(s), current = {doc['current_player']!r}")
    for p in doc["players"]:
        print(f"\n  {p['name']!r}")
        for k, v in p.items():
            if k != "name":
                print(f"    {k:26} {v}")
    if "warning" in doc:
        print("WARNING:", doc["warning"])


if __name__ == "__main__":
    main()
