# -*- coding: utf-8 -*-
"""PKS (PAKS) 容器读写。

莎木的 PKS 是一个 gzip 压缩的 PAKS 包：
    'PAKS' | u32 @0x04 | u32 0 @0x08 | u32 0 @0x0C
    u32 data_len @0x14 | u32 block_count @0x18 | 'IPAC'
    u32 0 | u32 block_count | u32 0
    <数据区>
    <目录区：每块 20 字节>

目录项 20 字节：
    0x00  8B  块名（不足补 \\0）
    0x08  4B  块类型（'SNDP' / 'IPAC' / 'PAKF' / ...）
    0x0C  u32 块偏移（相对 0x10）
    0x10  u32 块长度

块真实地址 = 偏移 + 0x10。
"""
import gzip
import struct

PAKS_MAGIC = b"PAKS"
TOC_ENTRY = 20
TOC_FIXED = 16          # 目录区前 16 字节是 'PAKS' + version 等
PAYLOAD_BIAS = 0x10     # 目录项偏移需要加这个基数才是文件内偏移


class Block(object):
    __slots__ = ("name", "type", "data")

    def __init__(self, name, type_, data):
        self.name = name
        self.type = type_
        self.data = data

    def __repr__(self):
        return "Block(%r, %r, %d bytes)" % (self.name, self.type, len(self.data))


def _decompress(raw):
    if raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw)
    return raw


def read_blocks(path):
    """读 PKS，返回 Block 列表（保持盘内原始顺序）。"""
    with open(path, "rb") as fh:
        blob = _decompress(fh.read())
    if blob[:4] != PAKS_MAGIC:
        raise ValueError("%s 不是 PAKS 包（magic=%r）" % (path, blob[:4]))
    data_len = struct.unpack_from("<I", blob, 0x14)[0]
    count = struct.unpack_from("<I", blob, 0x18)[0]
    toc = TOC_FIXED + data_len
    out = []
    for i in range(count):
        o = toc + i * TOC_ENTRY
        name = blob[o:o + 8].split(b"\x00")[0].decode("latin1")
        type_ = blob[o + 8:o + 12]
        off, ln = struct.unpack_from("<II", blob, o + 12)
        start = off + PAYLOAD_BIAS
        out.append(Block(name, type_, blob[start:start + ln]))
    return out


def build(blocks, sort_by_name=False):
    """把 Block 列表压回 PKS 字节流。

    默认保持传入顺序——盘内原始数据区顺序不会被改写，偏移变化最小。
    """
    order = sorted(blocks, key=lambda b: b.name) if sort_by_name else list(blocks)
    data = bytearray()
    toc = bytearray()
    off = PAYLOAD_BIAS
    for blk in order:
        data += blk.data
        toc += blk.name.encode("latin1").ljust(8, b"\x00")
        toc += blk.type
        toc += struct.pack("<II", off, len(blk.data))
        off += len(blk.data)

    head = bytearray(b"PAKS")
    head += struct.pack("<I", PAYLOAD_BIAS)
    head += b"\x00" * 4
    head += struct.pack("<I", len(order))
    head += b"IPAC"
    head += struct.pack("<I", 0)
    head += struct.pack("<I", len(order))
    head += struct.pack("<I", 0)

    data_len = PAYLOAD_BIAS + len(data)
    head[0x14:0x18] = struct.pack("<I", data_len)
    head[0x1C:0x20] = struct.pack("<I", data_len)

    blob = bytes(head) + bytes(data) + bytes(toc)
    assert TOC_FIXED + data_len + len(order) * TOC_ENTRY == len(blob)
    return blob


def write_pks(blocks, path, sort_by_name=False, level=9):
    blob = build(blocks, sort_by_name=sort_by_name)
    with open(path, "wb") as fh:
        fh.write(gzip.compress(blob, compresslevel=level, mtime=0))
    return len(blob)


def find(blocks, name):
    for blk in blocks:
        if blk.name == name:
            return blk
    return None


def find_prefix(blocks, prefix):
    return [blk for blk in blocks if blk.name.startswith(prefix)]
