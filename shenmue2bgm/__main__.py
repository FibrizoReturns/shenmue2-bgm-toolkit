# -*- coding: utf-8 -*-
"""Command line entry: python -m shenmue2bgm ..."""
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
        print("[%s] %d bytes" % (blk.name, len(blk.data)))
        print(snddat.describe(blk.data))
    if not found:
        print("no SNDDAT block in this package")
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
        print("no record rewritten; check --from-song / --from-id / --index")
        return 1
    out = args.out or args.pks
    pks.write_pks(blocks, out)
    print("rewrote %d record(s) -> %s (%d bytes)" % (total, out, os.path.getsize(out)))
    return 0


def cmd_dtpk(args):
    data = open(args.snd, "rb").read()
    if not dtpk.is_dtpk(data):
        print("not a DTPK file")
        return 1
    info = dtpk.header_info(data)
    print("file %s (%d bytes)" % (args.snd, info["file_size"]))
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
    print("bank set to 0x%02X, %d byte(s) changed -> %s" % (args.bank, hits, out))
    return 0


def cmd_room(args):
    res = apply_mod.set_room_bgm(
        args.tree, args.scene, args.room,
        song_id=args.id, song_name=args.song,
        pks_name=args.pks,
        from_song=args.from_song, from_id=args.from_id,
        index=_parse_index(args.index), all_records=args.all,
        song_file=args.song_file, backup=args.backup)
    print("room %s: %d record(s) rewritten" % (args.room, res["records"]))
    print("  package -> %s" % res["pks"])
    if res["song_copied"]:
        print("  track   -> %s" % res["song_copied"])
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="shenmue2bgm",
        description="Shenmue II (Dreamcast) per-room BGM reference editor")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("records", help="list SNDDAT records inside a PKS")
    a.add_argument("pks")
    a.set_defaults(func=cmd_records)

    a = sub.add_parser("set", help="rewrite track references in a PKS")
    a.add_argument("pks")
    a.add_argument("--id", required=True, help="target block id, 5+ hex digits, e.g. 0530A")
    a.add_argument("--song", required=True, help="target track name, <=8 bytes, e.g. 08BG18C")
    a.add_argument("--from-song", help="only records currently pointing at this track")
    a.add_argument("--from-id", help="only records currently using this block id")
    a.add_argument("--index", help="only these record indices, comma separated, e.g. 0,1")
    a.add_argument("--all", action="store_true", help="rewrite every record (one track per room)")
    a.add_argument("--out", help="output path (default: rewrite in place)")
    a.set_defaults(func=cmd_set)

    a = sub.add_parser("dtpk", help="dump DTPK header and groups")
    a.add_argument("snd")
    a.set_defaults(func=cmd_dtpk)

    a = sub.add_parser("bank", help="change the bank byte of a DTPK")
    a.add_argument("snd")
    a.add_argument("--bank", type=_auto_int, required=True, help="new bank, e.g. 0x20")
    a.add_argument("--out", help="output path (default: rewrite in place)")
    a.set_defaults(func=cmd_bank)

    a = sub.add_parser("room", help="rewrite one room in an extracted tree and drop the track in")
    a.add_argument("tree", help="root of the extracted tree")
    a.add_argument("--scene", type=int, default=4)
    a.add_argument("--room", required=True, help="room directory name, e.g. Q100")
    a.add_argument("--pks", help="package name; default tries <room>.PKS then QKBT.PKS")
    a.add_argument("--id", required=True)
    a.add_argument("--song", required=True)
    a.add_argument("--from-song")
    a.add_argument("--from-id")
    a.add_argument("--index")
    a.add_argument("--all", action="store_true")
    a.add_argument("--song-file", help=".SND file to copy into SOUND")
    a.add_argument("--backup", action="store_true", help="keep a .bak before rewriting")
    a.set_defaults(func=cmd_room)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
