# -*- coding: utf-8 -*-
"""DTPK（Dreamcast Track Package）头部解析与 bank 修正。

莎木 1 0x07 -> 莎木 2 0x20 的移植，只需要改每个 group 的 1 个字节。

头部：
    0x00  'DTPK'
    0x04  u32  id
    0x08  u32  文件长度
    0x20  u32  comb
    0x24  u32  prog
    0x28  u32  unk
    0x2C  u32  seq   <- 音序区
    0x30  u32  spi
    0x34  u32  ics
    0x38  u32  effects
    0x3C  u32  samples

音序区（seq 处）：
    +0     u32   group_count - 1
    +4+i*4 u16   group 相对偏移（相对 seq）
    +6+i*4 u8    bank   <- 音色库编号，Shenmue II 房间只准备 0x20
    +7+i*4 u8    type   0xA8 = SONG
"""
import struct

DTPK_MAGIC = b"DTPK"

TYPE_NAMES = {
    0xA8: "SONG",
    0xA9: "SFX1",
    0xAA: "SFX2",
    0xAB: "SFX3",
    0xAC: "SFX/SONG1",
    0xAD: "SFX/SONG2",
}

HDR_SEQ = 0x2C


class Group(object):
    __slots__ = ("index", "offset", "bank", "type")

    def __init__(self, index, offset, bank, type_):
        self.index = index
        self.offset = offset
        self.bank = bank
        self.type = type_

    @property
    def type_name(self):
        return TYPE_NAMES.get(self.type, "0x%02X" % self.type)

    def __repr__(self):
        return "Group(%d, off=0x%04X, bank=0x%02X, %s)" % (
            self.index, self.offset, self.bank, self.type_name)


def is_dtpk(data):
    return data[:4] == DTPK_MAGIC


def seq_offset(data):
    if not is_dtpk(data):
        raise ValueError("不是 DTPK 文件")
    return struct.unpack_from("<I", data, HDR_SEQ)[0]


def groups(data):
    seq = seq_offset(data)
    count = struct.unpack_from("<I", data, seq)[0] + 1
    out = []
    for i in range(count):
        p = seq + 4 + i * 4
        out.append(Group(
            index=i,
            offset=struct.unpack_from("<H", data, p)[0],
            bank=data[p + 2],
            type_=data[p + 3],
        ))
    return out


def header_info(data):
    return {
        "id": struct.unpack_from("<I", data, 0x04)[0],
        "size": struct.unpack_from("<I", data, 0x08)[0],
        "file_size": len(data),
        "seq": struct.unpack_from("<I", data, 0x2C)[0],
        "samples": struct.unpack_from("<I", data, 0x3C)[0],
    }


def set_bank(data, bank):
    """把所有 group 的 bank 改成新值，返回 (新 bytes, 改了多少字节)。

    只动 bank 字节，音序与采样数据一个字节不动。
    """
    if not 0 <= bank <= 0xFF:
        raise ValueError("bank 必须是 0..255")
    buf = bytearray(data)
    seq = seq_offset(bytes(buf))
    count = struct.unpack_from("<I", buf, seq)[0] + 1
    hits = 0
    for i in range(count):
        p = seq + 4 + i * 4 + 2
        if buf[p] != bank:
            buf[p] = bank
            hits += 1
    return bytes(buf), hits
