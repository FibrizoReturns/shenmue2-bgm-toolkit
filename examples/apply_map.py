# -*- coding: utf-8 -*-
"""按 JSON 映射批量改房间 BGM。

用法：
    python examples/apply_map.py <解包树> examples/rooms.json [--songs <曲目录>]

曲目录里按 <曲名>.SND 找文件，找到就一并拷进 SOUND。
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shenmue2bgm import apply as apply_mod  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tree")
    ap.add_argument("map")
    ap.add_argument("--songs", help="曲目录，按 <曲名>.SND 查找")
    ap.add_argument("--backup", action="store_true")
    args = ap.parse_args()

    with open(args.map, encoding="utf-8") as fh:
        cfg = json.load(fh)

    scene = cfg.get("scene", 4)
    pks_name = cfg.get("pks", "QKBT.PKS")
    for room, item in cfg["rooms"].items():
        song_file = None
        if args.songs:
            cand = os.path.join(args.songs, item["song"] + ".SND")
            if os.path.exists(cand):
                song_file = cand
        try:
            res = apply_mod.set_room_bgm(
                args.tree, scene, room,
                song_id=item["id"], song_name=item["song"],
                pks_name=pks_name, all_records=True,
                song_file=song_file, backup=args.backup)
            print("%-6s %-9s %s  %d 条" % (room, item["song"], res["pks"], res["records"]))
        except Exception as exc:
            print("%-6s 失败：%s" % (room, exc))


if __name__ == "__main__":
    main()
