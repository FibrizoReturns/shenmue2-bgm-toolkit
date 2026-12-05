# -*- coding: utf-8 -*-
"""SNDDAT（SNDP 容器）解析与改写。

房间的 BGM 引用就藏在这里。结构（实测于 Shenmue II DC 日版）：

    SNDP
      ├─ SMAP 表 1：'SMAP' + 8B 表名 + u32 块偏移 + u16 ? + u16 记录数 + 路径串
      │    └─ SBTS 块：'SBTS' + 8B 名 + u32 长度 + 0x30B 头
      │         └─ 记录 × N（96 字节一条）
      └─ SMAP 表 2：同上

记录（96 字节）：
    +0x00 ~ +0x1F  播放参数（音量/声像/循环等，改曲时不动）
    +0x20  4B      块 id，5 位 hex 按 nibble 左对齐
    +0x24  8B      曲文件名（8.3 风格，不足补 \\0）
    +0x2C ~ +0x5F  保留（多为 0x00，播放中会填 0xFF）

换句话说：**改一段 BGM，只需要动每条记录的 12 个字节（id 4 + 名字 8）**，
其余 84 字节原样保留。一个房间包通常 6 条记录（分布在 1~2 张 SMAP 表里），
要一起改，只改其中一条不生效。
"""
import struct

SNDP_MAGIC = b"SNDP"
SMAP_TAG = b"SMAP"
SBTS_TAG = b"SBTS"

RECORD_SIZE = 0x60
RECORD_LEAD = 0x40          # SBTS 头之后到第一条记录的距离
ID_OFF = 0x20
NAME_OFF = 0x24
NAME_LEN = 8


class Record(object):
    __slots__ = ("table", "index", "offset", "block_id", "block_id_raw", "song")

    def __init__(self, table, index, offset, block_id, block_id_raw, song):
        self.table = table
        self.index = index
        self.offset = offset
        self.block_id = block_id          # 短形式，去掉尾部 0：'0530A'
        self.block_id_raw = block_id_raw  # 8 个 nibble 原样：'0530A000'
        self.song = song

    def __repr__(self):
        return "Record(%s#%d @0x%04X id=%s song=%r)" % (
            self.table, self.index, self.offset, self.block_id, self.song)


def decode_block_id(raw):
    """4 字节 -> 8 个 nibble 的字符串（原样，不做任何重排）。

    块 id 是「hex 左对齐补零成 8 个 nibble」，不是小端整数：
        b'\\x05\\x30\\xa0\\x00' -> '0530A000'
        b'\\x02\\x60\\xa0\\x01' -> '0260A001'
    用 int(x,16) 会把左对齐信息丢掉，必然对不上。
    """
    if len(raw) != 4:
        raise ValueError("块 id 必须是 4 字节")
    return raw.hex().upper()


def short_id(raw_text):
    return raw_text.rstrip("0") or "0"


def encode_block_id(text):
    """hex 字符串 -> 4 字节。

    5 位形式 '0008A' 左补零成 '0008A000'；
    8 位形式 '0260A001' 原样使用。
    """
    text = text.strip().upper()
    if not 5 <= len(text) <= 8:
        raise ValueError("块 id 需要 5~8 位 hex，收到 %r" % text)
    try:
        return bytes.fromhex(text.ljust(8, "0"))
    except ValueError:
        raise ValueError("块 id 不是合法 hex：%r" % text)


def encode_song_name(name):
    """曲名 -> 8 字节。**必须补零**，7 字符短名不补会残留旧字节，游戏按名找不到文件就静音。"""
    raw = name.encode("latin1")
    if len(raw) > NAME_LEN:
        raise ValueError("曲名最长 8 字节，收到 %r" % name)
    return raw.ljust(NAME_LEN, b"\x00")


def is_snddat(block):
    return block.data[:4] == SNDP_MAGIC


def parse_records(data):
    """遍历所有 SMAP 表里的记录。

    记录数由 SBTS 长度推出：n = (length - 0x40) // 0x60。
    实测表 1 长度 0x240 -> 5 条；表 2 长度 0xC0 -> 1 条，合计 6 条。
    """
    if data[:4] != SNDP_MAGIC:
        raise ValueError("不是 SNDP 容器（magic=%r）" % data[:4])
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
    """把符合条件的记录指向 (new_id, new_song)，返回 (新 bytes, 改了几条)。

    必须明确给一个选择条件，避免误伤同包里指向别的曲子的记录：
        only_song='0035_022'   只改原本指向这首的
        only_id='0260A001'     只改原本用这个 id 的
        index=[0, 1]           只改指定序号的
        all_records=True       改全部（整包只有一首曲子时用）
    """
    if not (all_records or only_song is not None or only_id is not None or index is not None):
        raise ValueError("必须指定 only_song / only_id / index 之一，或显式 all_records=True")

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
    """人读的摘要，CLI 用。"""
    lines = []
    for rec in parse_records(data):
        lines.append("  [%d] %-10s @0x%04X  id=%-9s 曲名=%s" % (
            rec.index, rec.table, rec.offset, rec.block_id_raw, rec.song))
    return "\n".join(lines)
