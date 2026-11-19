# Hidden Secrets: Nostradamus — reverse-engineering notes

Install: `C:\Program Files (x86)\GameTop.com\Hidden Secrets Nostradamus`
Developer: **DayTerium** (Russian studio; `_sCompany=DayTerium`, v1.05, 2011 build). Distributor wrapper: GameTop.

Tooling: [REA](https://github.com/morluto/rea) v6.8.0 (`rea-agents`), built-in PE/CLI inspectors (no decompiler
engine was installed), plus custom Python parsers in this folder.

## 1. Executables

| File | What it is | Evidence (REA) |
|---|---|---|
| `gtlauncher.exe` | Native C++ (MSVC 2010) stub. It runs `CreateProcessW` / `ShellExecuteW` on the next exe | `inspect-pe-imports`: KERNEL32 (20 fns), MSVCP100/MSVCR100 |
| `game-shell.exe` | **.NET 2.0 WinForms** ad launcher, assembly `GameLauncher` 1.0.0.0 | `inspect-managed-artifact`: CLI header, il-only, 32-bit |
| `desktop.exe` | Native stub like gtlauncher, unsigned | no security directory |
| `nostradamus.exe` | **The actual game.** 32-bit MSVC C++, PopCap **SexyApp Framework** | RTTI `Sexy::SexyAppBase`, `Sexy::ResourceManager`, `DDInterface`, `D3DInterface` |
| `bass.dll` | BASS audio (2009) loaded dynamically | `Can't find bass.dll.` and `BASS_*` names |

`gtlauncher`, `game-shell` and `nostradamus` are Authenticode-signed (Sectigo RSA Code Signing CA). File
entropy is 6.5 for the game, which is normal; no packer was found. A few high-entropy runs near
0x1DA000 to 0x1EB000 are resources/zlib tables.

### Launch chain
`gtlauncher.exe` → `game-shell.exe` (a GameTop "Play / Free games" window, `game-shell-data/data.xml`) → `nostradamus.exe`
(`wrap-links.txt` line 1). `game-shell` classes: `Form1`, `cLauncherData`, `cLauncherDataWeb` (it downloads a game
list with `WebClient.DownloadFile` and has an `m_isOffline` fallback), `cGameData`. The stats/ad URLs are in `wrap-links.txt`
and `site.url`.

### Game engine (`nostradamus.exe`)
- Graphics: DirectDraw and Direct3D 7 (`DDInterface`, `D3DInterface`, `D3DTester`), 800×600, windowed or fullscreen.
- Audio: `BassMusicInterface` (OGG music `data/sound/music*.ogg`). An FMOD path is also compiled in.
- Images: libjpeg 6 (Thomas G. Lane), libpng (`%d.png` screenshots), zlib 1.1.3, GIF.
- Game-specific RTTI: `Scene::Entity`, `Scene::ObjEntity`, `sObj`, `sObjSprite`, `PakInterface`.
- Save data: `profile.dat`, plus registry settings under `SOFTWARE\...` (`RegCreateKeyExA` and related).
- Imports `WSOCK32` / `HTTPTransfer`: the stock SexyApp crash-report uploader (`popcap.dmo` form post).

## 2. Data files

| Path | Format |
|---|---|
| `data/data.xml` | Standard SexyApp `<ResourceManifest>` (fonts and sounds only) |
| **`data/data.dtm`** | DayTerium scene database. Custom binary; the full spec is below |
| `data/data.txt` | UTF-16LE, `key<TAB>English text`, 1,622 lines (object names such as `axe1 → Axe`) |
| `data/dialog.txt` | UTF-16LE, `key<TAB>text`, 901 story dialogue lines |
| `data/dialogs/*.dtxt` | ASCII cut-scene script: `personage()`, `init_by_ani()`, `center()`, `wait_time()`, `play_ani()`, `who_n=dialog_key` |
| `data/tutorial/*.txt` | Tutorial script: `show()`, `arrow_show()`, `wait_event_btn_pressed()` |
| `data/animations/*.atxt` | Key-frame anims: `keys=`, `rate=`, `type=PING_PONG`, `key_N=icos(..);r(..);pp(x,y);` |
| `data/effect/*.eff` | Binary particle effects, magic `EFFECT`. They embed the developer's path `D:\ProjectVC++\ProjVS2005\Dayterium\...` |
| `data/images/**` | `name.jpg/gif` colour, plus `_name.gif` 8-bit alpha mask (SexyApp convention) |
| `settings.ini` | CP1251; maps each level to a music track |

### `data.dtm` spec (verified: parses byte-exact to EOF)
```
Header @0 (28 bytes, little-endian)
  char[4] "DATA"; u32 ?; u32 tree_off(=0x1C); u32 index_off; u32 index_count; u32 res_off; u32 res_size

Node (recursive, starting at tree_off — single root "Main")
  char[21] name (CP1251, NUL then 0xFD padding)
  u8[3]    unknown/flags
  f32[8]   quad: 4 corner points in 800x600 screen space
  u32      type
  u16      prop_count
  u16      child_count
  prop_count × { u16 klen; u16 vlen; char key[klen]; char val[vlen] }   // all values are strings
  child_count × Node

Image table @res_off
  60 zero bytes; u16 fields(=5); u16 count(=2568)
  count × 5 props: key, path, preload, column, row

Screen index @index_off
  index_count × { char[21] name; u8[3]; u32 offset; u32 size }
```

Node types: 0 root · 1 menu screen · 2 dialog · 3 image · 4 button · 5 text · 6 progress bar · **7 hidden object** ·
8 edit box · 9 water/akva element · 10 list · 11 checkbox/level button · 12 stage bar · 13 cloud/tooltip · 15 particle
effect · 16 character · 17 sound emitter · 18 hit-rect.

Property prefixes follow Hungarian notation: `_s` string, `_i` int, `_f` float, `_col` RGB as decimal, `_key*` resource id.
Hidden objects carry `_keyImg`, `_keyText` (the lookup into `data.txt`) and `_iGroup` (1 or 2 = alternate item set).

### Content
- 9,192 nodes, 2,568 images, 187 screens: 160 levels (40 chapters × 4) plus menus and dialogs.
- Each level node has `type_game`, `_iTimeMinut`, `_iNumObjFind`, `music`, and other settings.
- Mini-game mix: find_ident 20, find_list_text 20, find_list_mask 20, find_diff 19, pict_rotate 10, pict_move 8,
  cards 7, puzzle 6, roketmania 5, pairs 5, dusk 5, towers 4, assoc 4, starmap 4, circlepuzzle 4, lamps 4, jumper 3,
  akva 3, trubo_game 3, find_list_object 2, seif 2, balance 2.

## 3. Save data: `profile.dat` (decompiled)

Ghidra 12.1.4 (`C:\Users\alone\tools\ghidra_12.1.4_PUBLIC`, SHA-256 verified) analysed `nostradamus.exe` through REA:
7,740 functions, and `rea decompile-all` dumped the pseudocode.

**Location:** `C:\ProgramData\DayTerium\Nostradamus\profile.dat`. `SexyAppBase::Init` (`FUN_00492150`) calls
`SHGetFolderPathA(CSIDL_COMMON_APPDATA)` and appends `\DayTerium\Nostradamus\`.
Startup (`FUN_0053e2f0`) loads `data.dat` (32-byte records, `FUN_005602f0`), then `profile.dat`, then `highscore.dat`.
If there is no profile, the defaults are fullscreen on, custom cursors on, music 0.5 and sound 0.7.

| Function | Role |
|---|---|
| `FUN_0055fd70` | Load: read the whole file, copy the 0x30-byte header, require `record_size == 0x100`, build a linked list of 256-byte records |
| `FUN_0055f850` | Save: `fopen "wb"`, `fwrite(header,0x30)`, then `fwrite(record,0x100)` for each player |
| `FUN_00560020` | Create player: `memset 0`, name (max 19 wchar), volumes 0.5 / 0.7, current screen and cursor flags |
| `FUN_0055f520` | Delete player |
| `FUN_0055f350` | Find a player by name (UTF-16 compare) |

```
Header 0x30:  u32 player_count | wchar[20] current_player | u32 record_size (=0x100)
Record 0x100:
  +00 wchar[20] name           +28 u8 fullscreen      +29 u8 custom cursors
  +2C f32 music volume         +30 f32 sound volume   (vtable +F0/+F4, i.e. SetMusicVolume / SetSfxVolume)
  +34 u32 difficulty 0=easy(timer bar) 1=hard ("btnHard")   +38 u8 difficulty chosen
  +3C u32 current chapter 0..39 (40 = finished)   +40 u32 highest chapter unlocked
  +44 u32 current level in chapter 0..3           +48 u32[40] best level per chapter (0-based)
  +FC u8  all level buttons selectable            everything else is zero
```
Progression (`FUN_00597600`): when a level is cleared, `level++`. Once `level > 3`, the chapter advances and `level = 0`.
At chapter 40 the game is complete.

The format was checked against the real 560-byte save on this machine (2 players). Every byte outside the mapped
fields is zero.

### `data.dat` and `highscore.dat`: loaded, never used

Both files are opened once by startup (`FUN_0053e2f0`). This build never writes either file, and never reads the
loaded data again. That explains why neither file ships with the game or appears in ProgramData after playing.
The evidence covers all 7,503 decompiled functions; the other 237 entries are DLL imports.
- Each filename string has exactly one code reference: the startup call.
- The only caller of the game's `fwrite` helper (`FUN_005503a0`) is the profile saver `FUN_0055f850`.
- No other function touches the globals the data is loaded into.

These are leftovers of DayTerium's shared engine. Only the container layout is recoverable, because no code ever
reads a field.

| File | Loader | Layout |
|---|---|---|
| `data.dat` (relative to the working dir) | `FUN_005602f0` → `FUN_005602a0` | `size >> 5` records of 32 bytes (8 dwords, zero-initialised) copied raw into a vector at `DAT_00611e84`; leftover bytes are ignored |
| `highscore.dat` | `FUN_00562770` | `u32 count` + `count × 24-byte` entries (6 dwords) copied into table 0 of a vector of tables at `DAT_00611fc8` |

### `data.dtm` loader (confirmed in code)
`FUN_00555620` opens `data\data.dtm`, reads the 0x1C-byte header and the screen index. `FUN_005551e0` loads
one screen with the index entry's `offset` and `size`, which matches the layout in section 2.

## 4. Tools in this folder
- `dtm_parser.py <data.dtm> [out.json]`: full decoder that prints stats and dumps JSON. Standard library only.
- `export_assets.py <game_dir> <json> <out> [--all-levels | --levels A,B] [--no-sprites]`: needs Pillow. It writes
  masked PNG sprites, and level maps with every hidden object boxed and labelled (red = group 1, blue = group 2).
- `profile_parser.py [profile.dat] [--json]`: save-file reader. Standard library only. It reads by default from the ProgramData path.
- `dat_parsers.py <file> [--kind data|highscore]`: reader for the `data.dat` / `highscore.dat` containers, checked on synthetic files.

## 5. Not done / next steps
- Each REA query re-imports the exe into Ghidra (about 1m45s), so the bulk pseudocode dump is the faster way to explore.
  It is in the session scratchpad and is regenerated with `rea decompile-all`.
- Still undecoded: the `.eff` particle layout and the 3 node flag bytes in `.dtm`. The `data.dat` / `highscore.dat` field
  meanings cannot be recovered from this build, because no code reads them.
- The volume slots (+2C music, +30 sound) are inferred from SexyApp's virtual order and not proven.
