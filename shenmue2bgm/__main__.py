# -*- coding: utf-8 -*-
"""命令行入口：python -m shenmue2bgm ..."""
import argparse
import os
import sys

from . import apply as apply_mod
from . import dtpk, pks, snddat


def _auto_int(text):
    return int(text, 0)


def _parse_index(text):
    if not text:
        return None
    return [int(x, 0) for x in text.split(",")]


def cmd_records(args):
    blocks = pks.read_blocks(args.pks)
    found = False
    for blk in blocks:
        if not blk.name.startswith("SNDDAT"):
            continue
        found = True
        print("[%s] %d 字节" % (blk.name, len(blk.data)))
        print(snddat.describe(blk.data))
    if not found:
        print("这个包里没有 SNDDAT 块")
        return 1
    return 0


def cmd_set(args):
    blocks = pks.read_blocks(args.pks)
    total = 0
    for blk in blocks:
        if not blk.name.startswith("SNDDAT"):
            continue
        blk.data, hits = snddat.rewrite(
            blk.data, args.id, args.song,
            only_song=args.from_song, only_id=args.from_id,
            index=_parse_index(args.index), all_records=args.all)
        total += hits
    if total == 0:
        print("没有记录被改写，检查 --from-song / --from-id / --index")
        return 1
    out = args.out or args.pks
    pks.write_pks(blocks, out)
    print("改写 %d 条记录 -> %s（%d 字节）" % (total, out, os.path.getsize(out)))
    return 0


def cmd_dtpk(args):
    data = open(args.snd, "rb").read()
    if not dtpk.is_dtpk(data):
        print("不是 DTPK 文件")
        return 1
    info = dtpk.header_info(data)
    print("文件 %s（%d 字节）" % (args.snd, info["file_size"]))
    print("  id=0x%08X  size=%d  seq=0x%X  samples=0x%X" % (
        info["id"], info["size"], info["seq"], info["samples"]))
    for grp in dtpk.groups(data):
        print("  " + repr(grp))
    return 0


def cmd_bank(args):
    data = open(args.snd, "rb").read()
    new_data, hits = dtpk.set_bank(data, args.bank)
    out = args.out or args.snd
    with open(out, "wb") as fh:
        fh.write(new_data)
    print("bank 改成 0x%02X，动了 %d 字节 -> %s" % (args.bank, hits, out))
    return 0


def cmd_room(args):
    res = apply_mod.set_room_bgm(
        args.tree, args.scene, args.room,
        song_id=args.id, song_name=args.song,
        pks_name=args.pks,
        from_song=args.from_song, from_id=args.from_id,
        index=_parse_index(args.index), all_records=args.all,
        song_file=args.song_file, backup=args.backup)
    print("房间 %s：改写 %d 条记录" % (args.room, res["records"]))
    print("  包 -> %s" % res["pks"])
    if res["song_copied"]:
        print("  曲 -> %s" % res["song_copied"])
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="shenmue2bgm",
        description="莎木2 Dreamcast 房间 BGM 引用修改工具")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("records", help="列出 PKS 里的 SNDDAT 记录")
    a.add_argument("pks")
    a.set_defaults(func=cmd_records)

    a = sub.add_parser("set", help="改 PKS 里记录的曲目引用")
    a.add_argument("pks")
    a.add_argument("--id", required=True, help="目标块 id，5 位 hex，如 0530A")
    a.add_argument("--song", required=True, help="目标曲名，<=8 字节，如 08BG18C")
    a.add_argument("--from-song", help="只改原本指向这首的记录")
    a.add_argument("--from-id", help="只改原本用这个 id 的记录")
    a.add_argument("--index", help="只改指定序号，逗号分隔，如 0,1（配合 records 看）")
    a.add_argument("--all", action="store_true", help="改全部记录（整包只有一首曲子时用）")
    a.add_argument("--out", help="输出路径（默认就地改写）")
    a.set_defaults(func=cmd_set)

    a = sub.add_parser("dtpk", help="查看 DTPK 头部与 group")
    a.add_argument("snd")
    a.set_defaults(func=cmd_dtpk)

    a = sub.add_parser("bank", help="改 DTPK 的 bank 字节")
    a.add_argument("snd")
    a.add_argument("--bank", type=_auto_int, required=True, help="新 bank，如 0x20")
    a.add_argument("--out", help="输出路径（默认就地改写）")
    a.set_defaults(func=cmd_bank)

    a = sub.add_parser("room", help="解包树里直接改一个房间并放曲子")
    a.add_argument("tree", help="解包出来的根目录")
    a.add_argument("--scene", type=int, default=4)
    a.add_argument("--room", required=True, help="房间目录名，如 Q100")
    a.add_argument("--pks", help="包名，默认先找 <房间名>.PKS，再退回 QKBT.PKS")
    a.add_argument("--id", required=True)
    a.add_argument("--song", required=True)
    a.add_argument("--from-song")
    a.add_argument("--from-id")
    a.add_argument("--index")
    a.add_argument("--all", action="store_true")
    a.add_argument("--song-file", help="要拷进 SOUND 的 .SND")
    a.add_argument("--backup", action="store_true", help="改写前留一份 .bak")
    a.set_defaults(func=cmd_room)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
