# Hidden Secrets: Nostradamus: reverse engineering

These are notes and tools from reverse engineering the 2011 hidden-object game *Hidden Secrets: Nostradamus*
(DayTerium, PopCap SexyApp Framework), done with [REA](https://github.com/morluto/rea) and Ghidra 12.1.4.

The full write-up, including the executable layout, file formats and decompiled save code, is in
**[REVERSE_ENGINEERING.md](REVERSE_ENGINEERING.md)**.

No game files are included. The scripts read them from your own install.

## Tools

| Script | Needs | What it does |
|---|---|---|
| `dtm_parser.py <data.dtm> [out.json]` | stdlib | Decodes the `data/data.dtm` scene database: node tree, image table and screen index |
| `export_assets.py <game_dir> <json> <out> [--all-levels \| --levels A,B] [--no-sprites]` | Pillow | Exports sprites as transparent PNGs, and renders level maps with every hidden object outlined |
| `profile_parser.py [profile.dat] [--json]` | stdlib | Reads the save file (`C:\ProgramData\DayTerium\Nostradamus\profile.dat`) |
| `dat_parsers.py <file> [--kind data\|highscore]` | stdlib | Reads the vestigial `data.dat` / `highscore.dat` containers |
| `capture_game.py <out.png> [--window] [--focus]` | Pillow, Windows | Captures the game window at native resolution (DPI-aware) |

## Quick start

```bash
python dtm_parser.py "C:/Program Files (x86)/GameTop.com/Hidden Secrets Nostradamus/data/data.dtm" output/data_dtm.json
python export_assets.py "C:/Program Files (x86)/GameTop.com/Hidden Secrets Nostradamus" output/data_dtm.json output --levels Level_1_1
python profile_parser.py
```

## Running it on a modern PC

The game draws at a fixed 800×600 through DirectDraw/D3D7. Putting [dgVoodoo2](https://github.com/dege-diosg/dgVoodoo2)'s
32-bit `DDraw.dll` and `D3DImm.dll` next to `nostradamus.exe` makes it run through Direct3D 11. Then set these in `dgVoodoo.conf`:
`FullScreenMode = true`, `AppControlledScreenMode = false`, `ScalingMode = stretched_ar`, `Resampling = lanczos-3`.
That gives clean full-screen scaling. On a display with Windows scaling above 100%, also mark the exe as high-DPI aware.
