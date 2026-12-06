# -*- coding: utf-8 -*-
"""shenmue2bgm —— 莎木2 Dreamcast 版房间 BGM 引用修改工具。

只处理「曲目引用层」：SNDDAT 表 + DTPK 头部 bank 字节。
不做贴图、不做采样注入（那部分用 DTPKDump）。
"""

__version__ = "0.2.1"

from . import pks, snddat, dtpk, apply  # noqa: F401
