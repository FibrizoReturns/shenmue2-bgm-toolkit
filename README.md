# shenmue2bgm

[English](README.md) | [中文](README.zh.md)

A small toolkit for changing per-room BGM in the Dreamcast version of *Shenmue II*: it parses the `SNDDAT` reference table inside a room package, points a room at a different track, and fixes the DTPK `bank` byte needed when moving tracks across discs or across games.

It only touches the **reference layer**.

Parsing DTPK files and injecting samples is already well covered by the community (see [Related work](docs/notes-en.md#5-prior-art-search-record-december-2026)); this repository does not reimplement that and does not conflict with it. It covers the one layer those tools do not: **which track a room points at**.

---

## What it does / does not do

Does:

- Read a `PAKS` package and list every track reference in the room `SNDDAT` (table name, offset, block id, track name)
- Rewrite a record to point at a new `block id + track name`, changing only 12 bytes and leaving everything else intact
- Copy a track file into `SCENE/0X/SOUND`
- Rewrite the DTPK `bank` byte so Shenmue 1 tracks play inside Shenmue II

Does not:

- Generate or parse audio samples (use DTPKUtil / DTPKDump / dsfdtpk)
- Touch textures, models or story
- Ship any game files

---

## Background: Shenmue II BGM is "pool + reference"

Tracks live in `SCENE/0X/SOUND/*.SND` and are shared across the whole disc. A room does not own music; its package contains an `SNDDAT` block (an `SNDP` container) with 96-byte records saying "play this track at this slot". Package names follow the room: normal rooms use `<room>.PKS` (e.g. `QSFA.PKS`), while the dojo fight rooms all read `QKBT.PKS`.

That leaves two completely different ways to change BGM:

1. Change the **content** of a track — replace the DTPK samples with your own music. DTPKDump already does this.
2. Change the **reference** — make the room read another track that already exists. This repository does that.

Option 2 needs no resampling, no re-encoding, and loses no quality; it also works across discs and even across games.

The number of records per package is not fixed: `QKBT.PKS` for the dojo fight rooms has **6**, most normal rooms have **1–2** (across the 32 packages on CD4 that carry `SNDDAT`, the measured counts are 0/1/2/3/4/5/6/12/16, with 2 being the most common). These records originally point at different tracks (system sound, battle theme, ambience…). Rewriting **all of them to one track** is "play this new BGM in any situation in this room" — the default posture of this toolkit.

---

## Three measured findings

### 1. Changing BGM only needs 12 bytes

In each record, the block id (4 bytes at `+0x20`) and the track name (8 bytes at `+0x24`) decide the track; the remaining 84 bytes are playback parameters (volume, pan, etc.) and are preserved.

The block id is **5–8 hex digits, nibble-aligned**, not a little-endian integer:

```
b'\x05\x30\xa0\x00'  ->  '0530A000'   (usually written as the 5-digit form 0530A)
b'\x02\x60\xa0\x01'  ->  '0260A001'   (the in-table numbering uses this field too)
```

Parsing it with `int(x, 16)` throws away the alignment and will never match. Track names must be zero-padded to 8 bytes — a 7-character short name that is not padded keeps stale bytes, the game cannot find the file by name, and **the result is silence with no error**.

### 2. Beyond those 12 bytes, the block id must exist inside the package

`MOTN` blocks hold `RYOM_RYO_<block>_<action>` style performance tables and contain no audio — move the same track to a different room and silence follows the track, not the package.

But **swapping a track inside one room** has a second condition: the block id prefix in the record must match a block that exists in the package. Measured across the twelve fight rooms:

- Only rooms 6 and 7 were done by editing 12 bytes alone — their target prefix is `0260A`, and every package already ships an `0260A` block.
- Every other room required moving the block with the matching prefix from the source package (`0258A` / `0217A` / `0187E` / `0188E` / `0008A` / `0067E` / `0259A`) into the target package, while deleting the original `0260A` + `0260E` blocks — only then did it play.
- Counter-example: forcing every room to the existing `0260A000` without touching block structure crashed room 8 with an SH4 exception and left room 2 silent.

So "you only need to edit the reference, never the package structure" is too absolute. **The current CLI only edits references; it does not move blocks.** When the target prefix has no matching block in the package, you must move the whole block yourself first (see [Known limits](#known-limits)).

### 3. Shenmue 1 tracks can be ported at the cost of 1 byte

Shenmue 1 tracks dropped into Shenmue II are silent, and the cause is not the audio data but the `bank` byte of each group in the DTPK `seq` area:

- Shenmue II: `08 00 20 a8` (bank `0x20`); the room only prepares the `0x20` sound bank
- Shenmue 1: `08 00 07 a8` (bank `0x07`)

Changing `0x07` to `0x20` makes it play. The RMS of an independent render is identical before and after — not a single byte of audio data changes.

Measured: `08BG18C.SND` (497,448 bytes) differs by exactly 1 byte in the whole file (`0xD0E`, i.e. `seq+6`).

---

## Usage

Python 3 only, no third-party dependencies. From the repository root:

List every track reference in a room:

```
python -m shenmue2bgm records "SCENE\04\QKBT\QKBT.PKS"
```

```
[SNDDAT] 1204 bytes
  [0] 0260A000   @0x0118  id=0260A000  track=0035_011
  [1] 0260A000   @0x0178  id=0260A001  track=0035_012
  [2] 0260A000   @0x01D8  id=0260E020  track=0002_016
  [3] 0260A000   @0x0238  id=0260A070  track=0035_013
  [4] 0260A000   @0x0298  id=0260A080  track=0035_013
  [5] 0260A090   @0x0428  id=0260A090  track=0035_013
```

Point the whole room at one track (all six records):

```
python -m shenmue2bgm set "SCENE\04\QKBT\QKBT.PKS" --id 0122E --song 0035_022 --all
```

Change just one record:

```
python -m shenmue2bgm set "SCENE\04\QKBT\QKBT.PKS" --id 0530A --song 08BG18C --index 0
```

One shot on an extracted tree (rewrite the reference and copy the track into SOUND):

```
python -m shenmue2bgm room "D:\tree" --scene 4 --room QKBT ^
    --id 0122E --song 0035_022 --song-file "D:\songs\0035_022.SND" --all --backup
```

`--room` takes the directory name and the package is located automatically: it tries `<room>.PKS` first (the retail naming for normal rooms, e.g. `QSFA.PKS`) and falls back to `QKBT.PKS` (what the dojo fight rooms actually read). Use `--pks` to force a different package name.

Inspect a DTPK header:

```
python -m shenmue2bgm dtpk "08BG18C.SND"
```

```
file 08BG18C.SND (497448 bytes)
  id=0x00000001  size=497448  seq=0xD08  samples=0x51AC
  Group(0, off=0x0008, bank=0x07, SONG)
```

Convert a Shenmue 1 track to the Shenmue II bank:

```
python -m shenmue2bgm bank "08BG18C.SND" --bank 0x20 --out "08BG18C_sm2.SND"
```

Then hand the tree to `buildgdi -rebuild`. `buildgdi` appends new files to `SOUND` without disturbing the rest of the disc, so cross-disc track moves are safe.

---

## Record selection is mandatory

`set` / `room` require one of `--all`, `--from-song`, `--from-id` or `--index`.

This is not excess caution: a retail package often has several records pointing at **different** tracks (`QKBT.PKS`'s six records point at four tracks — system sound, battle theme, ambience). Rewriting everything unconditionally overwrites them all. Use `--all` only when you want "this track for the whole room", otherwise pick by index or by original track name.

---

## Video showcase

In-game demonstration on Bilibili (by FibrizoReturns): [DC Shenmue II fight-mode release — 13 changes compared with the official version](https://www.bilibili.com/video/BV1zHkSz8E3c)

All twelve fight-room BGM swaps in that video were produced with this toolkit. Mod demonstration only; no game files included.

---

## Detailed notes

Format tables, measurements, the eleven-room case study and the prior-art search are collected in **[docs/notes-en.md](docs/notes-en.md)** (English). The longer Chinese originals stay in `docs/*.md`.

## Related work

| Project | Scope | Relation to this repository |
|---|---|---|
| [DTPKDump](https://zachd.com/dtpk/) (Preppy) | DTPK inspection / sample injection / extraction, test list includes Shenmue II (JPN DC) | Mature implementation of the layer below; this repo does not touch samples |
| DTPKUtil (Sappharad, LemonHaze) | Extract samples from DTPK | Upstream of the extraction chain |
| AM2 DTPK file format documentation | DTPK header and sequence structure | Source of the `bank` field knowledge |
| [SND2WAV](https://shenmuesubs.sourceforge.net/download/) (SHENTRAD / FamilyGuy) | DTPK → DSF → playable | Audition and verification chain |
| dsfdtpk / htcore | DTPK rendering | Used to reproduce and verify |

The search process and conclusions behind "has anyone done this before" are in [docs/notes-en.md](docs/notes-en.md). In short: DTPK sample injection is a mature public field; the structure of the `SNDDAT` reference table, cross-disc track moves, and the Shenmue 1 → Shenmue II bank fix have no public record we could find.

---

## Known limits

- **Silent tracks exist and the rule is known**: some DTPKs are structurally complete and render fine on their own, yet stay silent in any room. Three confirmed cases (`0004_015` 766,376 / `0034_005` 540,288 / `0006_020` 574,080) all **exceed 512 KB**. Measured threshold: 520,256 bytes plays, 524,492 bytes is silent, and the outcome follows the track, not the room. Filter by size before choosing, see [docs/notes-en.md](docs/notes-en.md#3-the-512-kb-playback-limit).
- **Capacity**: the `SOUND` directory has a total-size limit. Measured: 30 MB and 80 MB rebuild fine, 100 MB crashes `buildgdi` (the exact boundary is between 80 and 100 MB). At 250–570 KB per track that is roughly 150–300 more tracks.
- **Reference layer only**: whether a room actually plays a record, and when, is script-driven; this repository does not intervene.
- **No block moving**: the block id prefix in a record must exist in the package, so cross-package swaps usually require moving the source block in by hand (see "Three measured findings · 2"). That step is not packaged as a command; the CLI only edits the 12-byte reference.
- Record count is derived from the `SBTS` length (`(len - 0x40) // 0x60`). Packages vary widely (0–16 on CD4 measured); run `records` first, do not assume six.

---

## Disclaimer

This repository contains no Sega game data, audio or disc images, and offers no downloads. The code is for personal modification of **a game copy you legally own**. Track copyrights remain with their owners.

Track names and block ids in the examples are format illustrations only.

MIT licensed.

---

## Changelog

- **0.2.1** (2026-12) Corrected statistics: the library counts DTPK only (363 unique filenames / 365 unique contents; 296 under the limit, 67 over), no longer counting `SGTS`/`AMSS`/`AMBS` as music; corrected the "12 bytes is all you need" claim — the block id prefix must exist in the package; corrected room package naming, record-count distribution, and `QFRR` being on CD3; `room` now locates the package name automatically and gained `--pks`; `examples/rooms.json` replaced with the final mapping.
- **0.2.0** Measured 512 KB per-track cap (`docs/notes-en.md`).
- **0.1.0** First version: reference table read/write, DTPK `bank` fix.
