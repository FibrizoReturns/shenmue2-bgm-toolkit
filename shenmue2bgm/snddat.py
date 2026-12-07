# -*- coding: utf-8 -*-
"""SNDDAT (SNDP container) parsing and rewriting.

Per-room BGM references live here. Structure (measured on Shenmue II DC JP):

    SNDP
      +- SMAP table 1: 'SMAP' + 8B name + u32 block offset + u16 ? + u16 count + path
      |    +- SBTS block: 'SBTS' + 8B name + u32 length + 0x30B header
      |         +- N records (96 bytes each)
      +- SMAP table 2: as above

Record (96 bytes):
    +0x00 ~ +0x1F  playback parameters (volume, pan, loop; untouched when swapping)
    +0x20  4B      block id, 5+ hex digits, nibble aligned
    +0x24  8B      track filename (8.3 style, zero padded)
    +0x2C ~ +0x5F  reserved (mostly 0x00, filled with 0xFF during playback)

So **changing one BGM only touches 12 bytes per record (id 4 + name 8)**;
the other 84 bytes stay as they are. A room package usually holds 6 records
(across 1-2 SMAP tables) and they have to be changed together - rewriting only
one of them has no effect.
"""
import struct

SNDP_MAGIC = b"SNDP"
SMAP_TAG = b"SMAP"
SBTS_TAG = b"SBTS"

RECORD_SIZE = 0x60
RECORD_LEAD = 0x40          # distance from the SBTS header to the first record
ID_OFF = 0x20
NAME_OFF = 0x24
NAME_LEN = 8


class Record(object):
    __slots__ = ("table", "index", "offset", "block_id", "block_id_raw", "song")

    def __init__(self, table, index, offset, block_id, block_id_raw, song):
        self.table = table
        self.index = index
        self.offset = offset
        self.block_id = block_id          # short form, trailing zeros stripped: '0530A'
        self.block_id_raw = block_id_raw  # all 8 nibbles: '0530A000'
        self.song = song

    def __repr__(self):
        return "Record(%s#%d @0x%04X id=%s song=%r)" % (
            self.table, self.index, self.offset, self.block_id, self.song)


def decode_block_id(raw):
    """4 bytes -> the 8-nibble hex string, exactly as stored.

    The block id is "hex left aligned, zero padded to 8 nibbles", not a
    little-endian integer:
        b'\\x05\\x30\\xa0\\x00' -> '0530A000'
        b'\\x02\\x60\\xa0\\x01' -> '0260A001'
    Passing it through int(x, 16) throws the alignment away and will never match.
    """
    if len(raw) != 4:
        raise ValueError("block id must be 4 bytes")
    return raw.hex().upper()


def short_id(raw_text):
    return raw_text.rstrip("0") or "0"


def encode_block_id(text):
    """hex string -> 4 bytes.

    The 5-digit form '0008A' is left padded to '0008A000'; the 8-digit form
    '0260A001' is used as-is.
    """
    text = text.strip().upper()
    if not 5 <= len(text) <= 8:
        raise ValueError("block id must be 5-8 hex digits, got %r" % text)
    try:
        return bytes.fromhex(text.ljust(8, "0"))
    except ValueError:
        raise ValueError("block id is not valid hex: %r" % text)


def encode_song_name(name):
    """Track name -> 8 bytes. **Zero padding is mandatory**: a 7-character short
    name left unpadded keeps stale bytes, the game then fails to find the file
    and plays silence."""
    raw = name.encode("latin1")
    if len(raw) > NAME_LEN:
        raise ValueError("track name must be <= 8 bytes, got %r" % name)
    return raw.ljust(NAME_LEN, b"\x00")


def is_snddat(block):
    return block.data[:4] == SNDP_MAGIC


def parse_records(data):
    """Walk every record of every SMAP table.

    The record count is derived from the SBTS length: n = (length - 0x40) // 0x60.
    Measured: table 1 length 0x240 -> 5 records, table 2 length 0xC0 -> 1, six total.
    """
    if data[:4] != SNDP_MAGIC:
        raise ValueError("not an SNDP container (magic=%r)" % data[:4])
    records = []
    pos = 0
    while True:
        i = data.find(SMAP_TAG, pos)
        if i < 0:
            break
        table = data[i + 4:i + 12].decode("latin1").rstrip("\x00")
        j = data.find(SBTS_TAG, i)
        if j < 0:
            break
        length = struct.unpack_from("<I", data, j + 12)[0]
        count = max(0, (length - RECORD_LEAD) // RECORD_SIZE)
        start = j + RECORD_LEAD
        for k in range(count):
            o = start + k * RECORD_SIZE
            if o + RECORD_SIZE > len(data):
                break
            raw_id = decode_block_id(data[o + ID_OFF:o + ID_OFF + 4])
            records.append(Record(
                table=table,
                index=len(records),
                offset=o,
                block_id=short_id(raw_id),
                block_id_raw=raw_id,
                song=data[o + NAME_OFF:o + NAME_OFF + NAME_LEN].rstrip(b"\x00").decode("latin1"),
            ))
        pos = j + 0x10
    return records


def rewrite(data, new_id, new_song, only_song=None, only_id=None, index=None, all_records=False):
    """Point the matching records at (new_id, new_song); returns (new bytes, hits).

    A selection condition is mandatory, so records in the same package that
    point at other tracks are left alone:
        only_song='0035_022'   only those currently pointing at this track
        only_id='0260A001'     only those currently using this block id
        index=[0, 1]           only the given indices
        all_records=True       every record (a package holding a single track)
    """
    if not (all_records or only_song is not None or only_id is not None or index is not None):
        raise ValueError("pass one of only_song / only_id / index, or all_records=True explicitly")

    buf = bytearray(data)
    ident = encode_block_id(new_id)
    name = encode_song_name(new_song)
    wanted = None if index is None else set(index)
    hits = 0
    for rec in parse_records(bytes(buf)):
        if only_song is not None and rec.song != only_song:
            continue
        if only_id is not None and rec.block_id != only_id.upper() and rec.block_id_raw != only_id.upper():
            continue
        if wanted is not None and rec.index not in wanted:
            continue
        o = rec.offset
        buf[o + ID_OFF:o + ID_OFF + 4] = ident
        buf[o + NAME_OFF:o + NAME_OFF + NAME_LEN] = name
        hits += 1
    return bytes(buf), hits


def describe(data):
    """Human readable summary for the CLI."""
    lines = []
    for rec in parse_records(data):
        lines.append("  [%d] %-10s @0x%04X  id=%-9s track=%s" % (
            rec.index, rec.table, rec.offset, rec.block_id_raw, rec.song))
    return "\n".join(lines)
