# -*- coding: utf-8 -*-
"""房间级封装：改一个房间的 BGM 引用，并把曲子放进 SOUND 目录。

这一步对应实际流程：解包出来的树 -> 改 QKBT.PKS 里的 SNDDAT -> 把 .SND 拷进
SCENE/0X/SOUND -> 交给 buildgdi 出盘。
"""
import os
import shutil

from . import pks, snddat

DEFAULT_PKS = "QKBT.PKS"


def room_pks(tree, scene, room, pks_name=None):
    """定位房间包。

    不给 pks_name 时先找 <房间名>.PKS（零售盘普通房间的命名），
    找不到再退回 QKBT.PKS（武馆格斗房读的就是这个名）。
    """
    base = os.path.join(tree, "SCENE", "%02d" % scene, room)
    if pks_name:
        return os.path.join(base, pks_name)
    for cand in (room + ".PKS", DEFAULT_PKS):
        p = os.path.join(base, cand)
        if os.path.exists(p):
            return p
    raise FileNotFoundError("找不到房间包：%s（试过 %s.PKS / %s）" % (base, room, DEFAULT_PKS))


def sound_dir(tree, scene):
    return os.path.join(tree, "SCENE", "%02d" % scene, "SOUND")


def list_room_bgm(tree, scene, room, pks_name=None):
    blocks = pks.read_blocks(room_pks(tree, scene, room, pks_name))
    out = []
    for blk in pks.find_prefix(blocks, "SNDDAT"):
        out.extend(snddat.parse_records(blk.data))
    return out


def set_room_bgm(tree, scene, room, song_id, song_name,
                 pks_name=None, from_song=None, from_id=None,
                 index=None, all_records=False,
                 song_file=None, backup=False):
    """改一个房间的 BGM 引用。

    song_id     目标块 id（5 位 hex 如 '0530A'，或 8 位如 '0260A001'）
    song_name   目标曲名（<=8 字节，如 '08BG18C'）
    from_song   只改原本指向这首的记录
    from_id     只改原本用这个 id 的记录
    index       只改指定序号
    all_records 整包只有一首曲子时，改全部
    song_file   给了就把这个 .SND 拷进 SOUND/<song_name>.SND
    """
    path = room_pks(tree, scene, room, pks_name)
    blocks = pks.read_blocks(path)
    total = 0
    for blk in blocks:
        if not blk.name.startswith("SNDDAT"):
            continue
        if backup:
            with open(path + ".bak", "wb") as fh:
                fh.write(open(path, "rb").read())
            backup = False
        new_data, hits = snddat.rewrite(
            blk.data, song_id, song_name,
            only_song=from_song, only_id=from_id,
            index=index, all_records=all_records)
        blk.data = new_data
        total += hits
    if total == 0:
        raise RuntimeError("没有记录被改写：检查 from_song / from_id / index 是否写对")
    pks.write_pks(blocks, path)

    copied = None
    if song_file:
        dst_dir = sound_dir(tree, scene)
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, song_name + ".SND")
        shutil.copyfile(song_file, dst)
        copied = dst
    return {"pks": path, "records": total, "song_copied": copied}
