# Technical notes (English)

Condensed English version of the five notes in `docs/`. Every figure below was measured on the retail Dreamcast JP release; unless stated otherwise the disc is CD4 and the sample package is `SCENE\04\QKBT\QKBT.PKS` (`SNDDAT` block length 1204 bytes).

Chinese originals: [`case-study.md`](case-study.md), [`format-snddat.md`](format-snddat.md), [`format-dtpk.md`](format-dtpk.md), [`playback-size-limit.md`](playback-size-limit.md), [`prior-art.md`](prior-art.md).

---

## 1. `SNDDAT` / `SNDP` — the per-room reference table

A room does not own music. Its package contains an `SNDDAT` block whose magic is `SNDP`; the block lists which track is played at each playback slot.

```
SNDP
 +-- SMAP table #1 (0260A000)   <- 5 records
 +-- SMAP table #2 (0260A090)   <- 1 record
```

Record count varies per package. Of the 32 CD4 packages that carry `SNDDAT`, measured counts are 0/1/2/3/4/5/6/12/16 - two is the most common, six occurs only in `QKBT`. **Records live in more than one SMAP table and the game reads different tables in different situations**, so rewriting only one table leaves old tracks that come back on certain events.

### Header and SMAP table

```
0000  53 4e 44 50 b4 04 00 00 53 4d 41 50 30 32 36 30  SNDP....SMAP0260
0010  41 30 30 30 d0 00 00 00 00 00 03 00 73 79 73 74  A000........syst
0020  65 6d 31 2e 73 6e 64 00 00 00 00 00 00 00 00 00  em1.snd.........
...
00D8  53 42 54 53 30 32 36 30 41 30 30 30 40 02 00 00  SBTS0260A000@...
0118  (first record)
```

| Offset | Size | Content |
|---|---|---|
| `0x00` | 4 | `SNDP` |
| `0x04` | 4 | block length (whole `SNDDAT` block) |
| `0x08` | 4 | `SMAP` |
| `0x0C` | 8 | table name, e.g. `0260A000` |
| `0x14` | 4 | u32, points near this table's `SBTS` (here `0xD0`) |
| `0x18` | 4 | u16 + u16, here `0` and `3` |
| `0x1C` | - | source-file name list: variable-length ASCII (`system1.snd`, `QKBT_as0.snd`, `w_tiger.snd`, ...) with u16 counters interleaved - **not** fixed 16-byte slots. Not fully parsed; not needed for a track swap. **Leave untouched.** |

### SBTS block

| Offset | Size | Content |
|---|---|---|
| `+0x00` | 4 | `SBTS` |
| `+0x04` | 8 | name, same as the SMAP table name |
| `+0x0C` | 4 | u32 length: distance from the `SBTS` tag to the next `SMAP` (here `0x240`; `0xD8 + 0x240 = 0x318`, exactly the next table) |
| `+0x10` | 0x30 | nested `SBTS` header + alignment padding |
| `+0x40` | - | **first record** |

```
count = (length - 0x40) // 0x60
```

Here `(0x240 - 0x40) // 0x60 = 5` and `(0xC0 - 0x40) // 0x60 = 1`, six total.

### Record (96 bytes)

| Offset in record | Size | Content |
|---|---|---|
| `+0x00` ~ `+0x1F` | 32 | playback parameters (volume, pan, loop). Zero at rest, partly `0xFF` while playing. **Untouched.** |
| `+0x20` | 4 | block id |
| `+0x24` | 8 | track filename |
| `+0x2C` ~ `+0x5F` | 52 | reserved. **Untouched.** |

**Swapping one BGM therefore writes 12 bytes.**

### Block id encoding

Four bytes expand to eight nibbles, **left aligned, no byte-order swap**:

| Bytes | String | Note |
|---|---|---|
| `05 30 a0 00` | `0530A000` | usual form, short write `0530A` |
| `00 08 a0 00` | `0008A000` | short `0008A` |
| `02 60 a0 00` | `0260A000` | original table numbering |
| `02 60 a0 01` | `0260A001` | same prefix, incremented |

```python
decoded = raw.hex().upper().rstrip("0")        # '0530A'
encoded = bytes.fromhex(text.ljust(8, "0"))    # '0530A' -> b'\x05\x30\xa0\x00'
```

**Do not use `int(x, 16)`.** That treats the left-aligned value as an integer's high digits, the bytes written back no longer match the disc, and the game silently plays nothing.

### Track name encoding

Eight bytes of ASCII, zero padded. A short name left unpadded keeps the tail of the previous name:

```
'08BG18C'  ->  b'08BG18C\x00'   correct
'08BG18C'  ->  b'08BG18C'       wrong: the next byte is still the old name
```

Same symptom: silence.

### Original vs rewritten

`QKBT` ships six records pointing at four different tracks:

```
[0] @0x0118  id=0260A000  track=0035_011
[1] @0x0178  id=0260A001  track=0035_012
[2] @0x01D8  id=0260E020  track=0002_016
[3] @0x0238  id=0260A070  track=0035_013
[4] @0x0298  id=0260A080  track=0035_013
[5] @0x0428  id=0260A090  track=0035_013
```

After the "one dedicated track per room" pass all six point at one track:

```
[0] @0x0118  id=0122E000  track=0035_022
...
[5] @0x0428  id=0122E000  track=0035_022
```

That is what `--all` means: overwrite regardless of context.

---

## 2. `DTPK` header and the `bank` byte

`DTPK` is AM2's track container (Dreamcast Track Package). This repository only reads the header and rewrites the `bank` field; sample parsing and injection belong to community tools.

Measured on `08BG18C.SND` (Shenmue I, 497,448 bytes).

| Offset | Size | Content |
|---|---|---|
| `0x00` | 4 | `DTPK` |
| `0x04` | 4 | u32 track id |
| `0x08` | 4 | u32 file size |
| `0x20` | 4 | u32 comb |
| `0x24` | 4 | u32 prog |
| `0x28` | 4 | u32 unnamed |
| `0x2C` | 4 | u32 **seq** (sequence-region offset) |
| `0x30` | 4 | u32 spi |
| `0x34` | 4 | u32 ics |
| `0x38` | 4 | u32 effects |
| `0x3C` | 4 | u32 samples |

Section offsets are absolute from the start of the file, not relative to the header length.

### Sequence region (`seq`)

For `08BG18C`, `seq = 0xD08`:

```
0xD08  00 00 00 00 08 00 07 a8 ...
       ^^^^^^^^^^^  ^^ ^^ ^^
       groups-1    offset bank type
```

| Offset in seq | Size | Content |
|---|---|---|
| `+0` | 4 | u32 = group count - 1 |
| `+4+i*4` | 2 | u16 group offset (relative to `seq`) |
| `+6+i*4` | 1 | u8 **bank** |
| `+7+i*4` | 1 | u8 type |

`type`: `0xA8` SONG, `0xA9`/`0xAA`/`0xAB` SFX1/2/3, `0xAC`/`0xAD` mixed.

### What `bank` means

`bank` is the AICA sample-bank number. A room prepares one bank when it loads; a track that references another bank produces no sound.

The whole difference between the two games is one byte:

```
Shenmue I:   08 00 07 a8     bank = 0x07
Shenmue II:  08 00 20 a8     bank = 0x20
```

Shenmue II rooms only prepare `0x20`, so a Shenmue I track dropped in as-is is silent.

Byte comparison of `08BG18C.SND` before and after: **exactly one byte differs**, `0xD0E` `0x07 -> 0x20`, and `0xD0E = seq(0xD08) + 6` is the bank byte of the single group. An independent render of both versions has identical RMS (10823), so not a single sample or sequence byte moved.

Multi-group tracks are patched per group; `shenmue2bgm bank` writes the same value to all of them.

### The `MOTN` block

`MOTN` was suspected of carrying bank information. It does not: moving the same silent track into different packages and block combinations stayed silent, moving the same working track stayed audible, and a cross-disc sweep of ten block combinations gave 9 audible / 1 silent - the one silent case turned out to be the 512 KB limit below, unrelated to the package. `MOTN` holds `RYOM_RYO_<block>_<action>` performance tables.

**`MOTN` content does not affect playback.** One independent condition remains: the block-id prefix in a record must exist as a block inside the package, so cross-package swaps usually require moving that block too.

---

## 3. The 512 KB playback limit

Any SND file referenced by a room that exceeds **524,288 bytes (512 KB)** is silent in fight rooms, regardless of package structure, id slot or `MOTN` content. Filter by size before choosing a track.

| Track | Bytes | Result |
|---|---|---|
| 0021_002 | 519,600 | audible |
| 0005_011 | 520,256 | audible |
| 0033_024 | 524,492 | silent |
| 0020_003 | 539,136 | silent |
| 0036_001 | 563,584 | silent |
| 0002_015 | 572,260 | silent |
| 0004_020 | 581,016 | silent |

520,256 and 524,492 are 4 KB apart and straddle 512 KB. Swapping the two between rooms makes the outcome follow the track, not the room: 520,256 is audible anywhere, 524,492 is silent anywhere. Room, id slot and `MOTN` are all excluded; the only variable is file size.

This rule explains the three "dead tracks" listed under Known limits in the README - `0004_015` (766,376), `0006_020` (574,080), `0034_005` (540,288) - all over the line, none structurally broken.

Use:

- Pick only SND files <= 524,288 bytes.
- Of the **363 DTPK tracks in the whole library** (unique filenames across `SCENE\0X\SOUND` on four discs; 365 by content), `296 / 67` are inside / over the limit (297 / 68 by content).
- The rest of the directory is not music and cannot be used as BGM: `SGTS` banks 320, `AMSS` 99, `AMBS` 10 (unique filenames). Counting them inflates the library past 700.
- Over-limit tracks can only be brought inside by re-encoding samples (downsampling, lower bitrate) - a different pipeline, out of scope here.
- The retail game itself does not guarantee staying inside the limit: on CD4 at least KRC1 -> `0004_015` and WEG0 -> `0036_001` point at over-limit tracks. Whether those are ever actually played was not verified.

---

## 4. Case study: eleven fight rooms on CD4

CD4 has eleven dojo fight rooms (`AB00`, `QSFA`, `QTB1`, `Q100`, `QSFD`, `QSFC`, `QSFB`, `QGBT`, `QJBT`, `QLBT`, `QKBT`); each reads the `QKBT.PKS` in its own directory and originally plays shared, generic music. The goal was one dedicated track per room. The twelfth fight room `QFRR` (final boss) is **on CD3**, untouched and unverified.

| Room | Dir | Track | Block id | In-game |
|---|---|---|---|---|
| 1 | AB00 | `0014_004` | `0258A000` | audible |
| 2 | QSFA | `0024_007` | `0217A000` | audible |
| 3 | QTB1 | `0013_024` | `0008A000` | audible |
| 4 | Q100 | `0036_002` | `0188E000` | audible |
| 5 | QSFD | `0036_003` | `0187E020` | audible |
| 6 | QSFC | `0009_008` | `0260A000` | audible |
| 7 | QSFB | `0021_002` | `0260A000` | audible |
| 8 | QGBT | `0033_018` | `0258A000` | audible |
| 9 | QJBT | `0001_002` | `0067E010` | audible |
| 10 | QLBT | `0011_020` | `0259A000` | audible |
| 11 | QKBT | `0002_016` | original | original |
| 12 | QFRR | - | - | untouched |

All tracks were moved from CD1-CD3 `SOUND` into CD4; most of them also exist on several discs, and which copy is used does not change the result.

Library size across the four discs: 1,267 files, 792 unique filenames, of which 615 are DTPK and **365 unique tracks after MD5 dedup** (171 duplicate groups, mostly the same track stored per disc). CD4's `SOUND` holds 222 files: 89 DTPK, 85 `SGTS`, 45 `AMSS`, 3 `AMBS`.

### Five pitfalls hit along the way

1. Parsing the block id with `int(x, 16)` - loses the left alignment, silent, no error. Use `bytes.fromhex(text.ljust(8, "0"))`.
2. Not padding the track name to 8 bytes - the old name's tail survives, the game cannot find the file, silent.
3. Rewriting only one record - a package can hold records in two SMAP tables; one table alone plays on entry but reverts to the old track on certain events. Use `--all` or check `records` output.
4. Not moving the block - the record's block-id prefix must exist in the package. Only `0260A` is guaranteed to be there; other prefixes require moving the whole block from the source package and deleting the old `0260A` / `0260E` blocks. Rewriting references alone crashed room 8 with `SH4 exception when blocked` and left room 2 silent. The move is a **whole-block replacement, not a rename** - `AB00`'s `0258A` is 479,064 bytes while the original `0260A` is 662,828 bytes, entirely different content.
5. `buildgdi` silently failing when the target drive has 0 free space - it writes half of `track03.bin` (about 843 MB instead of 1,185,760,800 bytes) with no error on the last line. Check free space; one build needs about 1.3 GB. Also, a stale package left in the build tree shadows the one you think is read: room 8 once played room 11's `0002_016` because of an extra `QKBT.PKS`.

### Capacity

Filling the overlay `SOUND` with placeholder files (`DTPK` header + zero padding) and rebuilding:

| Added | Result |
|---|---|
| 30 MB | builds fine |
| 80 MB | builds fine |
| 100 / 120 / 150 MB | `buildgdi` crashes, no `track03` |
| 3 x 40 MB (120 MB) | crashes |

The limit is **total size**, not per-file. `track03` is the GD-ROM high-density area with a fixed length and the tool only fills existing gaps. Roughly 80 MB can still be added (exact edge between 80 and 100 MB), about 150-300 tracks at 250-570 KB each.

A separate limit applies to slots inside a single room package (largest package used was 1.24 MB, ceiling around 1.73 MB). Cross-package track moves are not bound by it because tracks live in `SOUND` and the package only stores references.

**Audition every room after swapping; a structurally valid file is not proof of sound.**

---

## 5. Prior art (search record, December 2026)

### What already exists

- [DTPKDump](https://zachd.com/dtpk/) (Preppy / Zach Robinson, 2024) - inspect DTPK internals, extract samples, replace a sample slot with a new WAV. Its tested-game list explicitly includes **Shenmue II (JPN DC)**. The author builds on KingShriek, Sappharad, LemonHaze and VincentNL. So "replace audio content inside a DTPK" is public and mature.
- Sappharad's and LemonHaze's DTPKUtil plus the *AM2 DTPK file format documentation* supply the header knowledge used here (section offsets, group/bank fields).
- [Shenmue Translation Pack](https://shenmuesubs.sourceforge.net/download/) (SHENTRAD) provides SND2WAV (DTPK -> DSF -> playable), AFS Utils, IPAC Browser, SPR Utils. The verification pipeline here renders through SND2WAV to confirm that sample data was not touched.
- [sega-dreamcast-info](https://www.sega-dreamcast-info.com/en/shenmue-2-game-jam-japanese-prototype-release) describes Shenmue II's Game Jam prototype and confirms that SND is an AM2-authored MIDI-style sequence format, i.e. sequence plus sample bank, not streaming audio.
- The Marvel vs Capcom 2 Dreamcast scene has long done custom music and documented the hardware constraints: AICA has 2 MB of audio memory, a per-fight character audio file should stay near 156 KB, and single files past 240 KB start clicking.

### What was not found

Searched in English and Chinese, forums, GitHub and format sites:

1. Any structural description of the `SNDDAT` / `SNDP` container. SHENTRAD's format page covers AFS, PKS, SPR, IDX and SRF only; DTPKDump stays inside DTPK and never touches the per-room reference table.
2. Any Shenmue II "swap a whole BGM track" project. What exists is sample replacement, voice replacement, texture work and translation.
3. Cross-disc or cross-game track moves - moving CD1-3 tracks into a CD4 room, or Shenmue I tracks into Shenmue II.
4. The role of the `bank` field in cross-generation porting. The field itself is documented (AM2), but the specific conclusion "Shenmue I is `0x07`, Shenmue II rooms only prepare `0x20`, so one byte must be changed" was not found anywhere.

### Positioning

- **Not** "the first Shenmue II BGM swapper" - the DTPK layer has had tools for years.
- **Rather** "one layer above those tools: read/write the per-room reference table, plus the notes needed for cross-disc and cross-game moves".
- Format knowledge is reused with explicit credit; this repository only covers what those tools do not.

If items 1, 3 or 4 above have in fact been published and the search missed them, please open an issue and the link will be added here.
