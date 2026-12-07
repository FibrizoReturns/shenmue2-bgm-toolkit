# shenmue2bgm

给《莎木 II》Dreamcast 版换房间 BGM 的一小组工具：解析房间包里的 `SNDDAT` 引用表，把某个房间改指向另一首曲子，并处理跨碟、跨代搬曲时必需的 DTPK `bank` 字节。

它只做**引用层**这一件事。

DTPK 曲目文件本身的解析和采样注入，社区已经有成熟工具（见[与已有工作的关系](docs/prior-art.md)），本仓库不重复实现，也不与之冲突——本仓库处理的是它们没覆盖的一层：**房间指向哪首曲**。

---

## 它做什么 / 不做什么

做：

- 读 `PAKS` 包，列出房间 `SNDDAT` 里每条曲目引用（表名、偏移、块 id、曲名）
- 把指定记录改指向新的 `块 id + 曲名`，只动 12 个字节，其余原样
- 把曲文件放进 `SCENE/0X/SOUND`
- 改 DTPK 的 `bank` 字节，让莎木 1 的曲子能在莎木 2 里出声

不做：

- 不生成、不解析音频采样（用 DTPKUtil / DTPKDump / dsfdtpk）
- 不改贴图、模型、剧情
- 不附带任何游戏文件

---

## 背景：莎木 2 的 BGM 是「曲库 + 引用」

曲文件放在 `SCENE/0X/SOUND/*.SND` 里，整碟共用。房间不直接持有曲子，房间包里有一个 `SNDDAT` 块（`SNDP` 容器），用 96 字节一条的记录说明「这个位置放哪首」。包名跟着房间走：普通房间是 `<房间名>.PKS`（如 `QSFA.PKS`），武馆格斗房读的是 `QKBT.PKS`。

所以换 BGM 有两条完全不同的路：

1. 换曲子的**内容**——把 DTPK 里的采样换成你做的音乐。这条路 DTPKDump 已经做完了。
2. 换曲子的**指向**——让房间去读另一首现成的曲。这条路本仓库处理。

第 2 条不需要重采样、不需要重编码、不带音质损失，还能跨碟甚至跨代搬曲。

一个包里有几条记录不固定：武馆格斗房用的 `QKBT.PKS` 是 **6 条**，普通房间的包多是 **1~2 条**（CD4 的 32 个带 `SNDDAT` 的包实测为 0/1/2/3/4/5/6/12/16 条不等，2 条最常见）。这些记录原本分别指向不同的曲子（系统音、战斗曲、环境曲等）。把记录**全改成同一首**，就是「进房间任何情境都放这首新 BGM」——本仓库的默认姿势。

---

## 三条实测结论

### 1. 换 BGM 只需要改 12 个字节

每条记录里，块 id（4 字节，`+0x20`）和曲名（8 字节，`+0x24`）决定放哪首；剩下 84 字节是音量、声像这类播放参数，改曲时原样保留。

块 id 是 **5~8 位 hex 按 nibble 左对齐**，不是小端整数：

```
b'\x05\x30\xa0\x00'  ->  '0530A000'   （常用 5 位形式 0530A）
b'\x02\x60\xa0\x01'  ->  '0260A001'   （原版表内编号也是这个字段）
```

用 `int(x, 16)` 解析会丢掉左对齐信息，一定对不上。曲名必须补零到 8 字节——7 字符的短名不补齐会残留旧字节，游戏按名找不到文件，**表现为静音但不报错**。

### 2. 改 12 个字节之外，块 id 还得在包里有同名块

`MOTN` 里是 `RYOM_RYO_<块名>_动作名` 这类演出动作表，本身不含音频——同一首曲子换到不同房间，哑不哑跟着曲子走，与包无关。

但**同房间换曲**还有第二个条件：记录里的块 id 前缀，必须在包内有同名的块。12 个格斗房的实测分布是这样的：

- 只有第 6、7 格是纯改 12 字节做完的——它们的目标 id 前缀是 `0260A`，而每个包里本来就有 `0260A` 块。
- 其余各格都把源包里与目标 id 前缀同名的块（`0258A`／`0217A`／`0187E`／`0188E`／`0008A`／`0067E`／`0259A`）搬进目标包，同时删掉原来的 `0260A` + `0260E` 两块，才出声。
- 反例：全格统一成包里已存在的 `0260A000`、不动块结构，第 8 格直接 SH4 崩溃、第 2 格静音。

所以「只改引用、不必迁就包结构」这个说法过于绝对。**当前 CLI 只做引用改写，不搬块**；目标 id 前缀与包内已有块不一致时，需要自己把源包那块整块搬过来再写引用（这是本仓库还没封装的一步，见[已知限制](#已知限制)）。

### 3. 莎木 1 的曲库可以移植，代价是 1 个字节

莎木 1 的曲子直接搬进莎木 2 会静音，原因不在音频数据，而在 DTPK 头部 `seq` 区每个 group 的 `bank` 字节：

- 莎木 2：`08 00 20 a8`（bank `0x20`），进房间只准备 `0x20` 音色区
- 莎木 1：`08 00 07 a8`（bank `0x07`）

把 `0x07` 改成 `0x20` 就能响。改前改后独立渲染的 RMS 完全相同，音频数据一个字节没动。

实测：`08BG18C.SND`（497,448 字节）全文件只有 1 个字节不同（`0xD0E`，即 `seq+6`）。

---

## 用法

只需要 Python 3，无第三方依赖。在仓库根目录：

列出一个房间的所有曲目引用：

```
python -m shenmue2bgm records "SCENE\04\QKBT\QKBT.PKS"
```

```
[SNDDAT] 1204 字节
  [0] 0260A000   @0x0118  id=0260A000  曲名=0035_011
  [1] 0260A000   @0x0178  id=0260A001  曲名=0035_012
  [2] 0260A000   @0x01D8  id=0260E020  曲名=0002_016
  [3] 0260A000   @0x0238  id=0260A070  曲名=0035_013
  [4] 0260A000   @0x0298  id=0260A080  曲名=0035_013
  [5] 0260A090   @0x0428  id=0260A090  曲名=0035_013
```

把整个房间改指向一首曲（六条一起改）：

```
python -m shenmue2bgm set "SCENE\04\QKBT\QKBT.PKS" --id 0122E --song 0035_022 --all
```

只改其中一条：

```
python -m shenmue2bgm set "SCENE\04\QKBT\QKBT.PKS" --id 0530A --song 08BG18C --index 0
```

在解包树上一步到位（改引用 + 把曲子拷进 SOUND）：

```
python -m shenmue2bgm room "D:\tree" --scene 4 --room QKBT ^
    --id 0122E --song 0035_022 --song-file "D:\songs\0035_022.SND" --all --backup
```

`--room` 给目录名，包名会自动找：先试 `<房间名>.PKS`（零售盘普通房间的命名，如 `QSFA.PKS`），找不到再退回 `QKBT.PKS`（武馆格斗房读的是这个名字）。要指定别的包名用 `--pks`。

看一首曲子的 DTPK 头：

```
python -m shenmue2bgm dtpk "08BG18C.SND"
```

```
文件 08BG18C.SND（497448 字节）
  id=0x00000001  size=497448  seq=0xD08  samples=0x51AC
  Group(0, off=0x0008, bank=0x07, SONG)
```

把莎木 1 的曲子改成莎木 2 的 bank：

```
python -m shenmue2bgm bank "08BG18C.SND" --bank 0x20 --out "08BG18C_sm2.SND"
```

改完把树交给 `buildgdi -rebuild` 出盘。`buildgdi` 支持往 `SOUND` 目录追加新文件而不影响原盘其他曲子，所以跨碟搬曲是安全的。

---

## 换曲选择条件是强制的

`set` / `room` 必须明确给 `--all`、`--from-song`、`--from-id` 或 `--index` 之一。

这不是多余的谨慎：原版一个包里常有多条记录指向**不同**的曲子（`QKBT.PKS` 的 6 条就指向 4 首，含系统音、战斗曲、环境曲），无条件全改会把这些一并覆盖。要「进房间就响这首」才用 `--all`，要精细替换就按序号或按原曲名挑。

---


## 视频演示

实机演示见 B 站（作者 FibrizoReturns）：[DC莎木2格斗强化版发布 格斗场被我们重做了 13 处，和官方版逐项对比](https://www.bilibili.com/video/BV1zHkSz8E3c)

片中十二个格斗房的专属 BGM 正是用本仓库改写引用做出来的。仅演示 mod 效果，不附带游戏文件。

---

## 与已有工作的关系

| 项目 | 覆盖范围 | 与本仓库的关系 |
|---|---|---|
| [DTPKDump](https://zachd.com/dtpk/)（Preppy） | DTPK 检查 / 采样注入 / 提取，测试列表含 Shenmue II (JPN DC) | 下一层的成熟实现；本仓库不碰采样 |
| DTPKUtil（Sappharad、LemonHaze） | 从 DTPK 提取采样 | 提取链的上游 |
| AM2 DTPK file format documentation | DTPK 头与音序结构 | `bank` 字段的知识来源 |
| [SND2WAV](https://shenmuesubs.sourceforge.net/download/)（SHENTRAD / FamilyGuy） | DTPK → DSF → 可播放 | 试听与验证链 |
| dsfdtpk / htcore | DTPK 渲染 | 复现验证用 |

关于「有没有人做过同样的事」的检索过程与结论，见 [docs/prior-art.md](docs/prior-art.md)。简单说：DTPK 采样注入是公开成熟领域；`SNDDAT` 引用表的结构、跨碟搬曲、莎木 1 → 莎木 2 的 bank 修正，我们没有检索到公开记录。

---

## 已知限制

- **有哑曲，规律已查明**：个别 DTPK 结构完整、独立渲染有声，但放进任何房间都静音。已确认三例（`0004_015` 766,376 / `0034_005` 540,288 / `0006_020` 574,080），共同点是**体积都超过 512KB**。实测门槛：520,256 字节能响，524,492 字节就哑，且结果跟着曲子走、不跟房间走。选曲先按体积筛，详见 [docs/playback-size-limit.md](docs/playback-size-limit.md)。
- **容量**：`SOUND` 目录是总量限制。实测 30MB、80MB 可以出盘，100MB 起 `buildgdi` 崩（精确边界在 80~100MB 之间）。按单曲 250~570KB 估算，大约还能再加 150~300 首。
- **只到引用层**：房间是否播放某条记录、什么时机播放，由脚本控制，本仓库不做干预。
- **不搬块**：记录里的块 id 前缀需要在包内有同名块，跨包换曲时通常要把源包那块整块搬进来（见「三条实测结论 · 2」）。这一步目前没有封装成命令，CLI 只改 12 字节引用。
- 记录数按 `SBTS` 长度推导（`(len - 0x40) // 0x60`）。各包差异很大（CD4 实测 0~16 条），改之前先 `records` 看一眼，别假设固定 6 条。

---

## 免责

仓库内不含任何 Sega 的游戏数据、音频或镜像，也不提供下载。代码用于对**你自行合法拥有的游戏副本**做个人修改。曲目版权归原权利人所有。

示例中出现的曲名、块 id 仅用于说明格式。

---

## English

`shenmue2bgm` is a small toolkit for changing per-room BGM references in the Dreamcast version of *Shenmue II*.

Shenmue II keeps its soundtrack in a shared pool (`SCENE/0X/SOUND`); rooms do not own music, they reference it through a `SNDDAT` (`SNDP`) table inside each room package. This toolkit edits that table — 12 bytes per record — instead of re-encoding audio, which makes cross-disc and cross-game track reuse possible without quality loss.

Notable findings documented here: the block id is nibble-aligned hex (not a little-endian integer); the reference alone is not always enough — the id prefix must match a block that exists in the room package; and Shenmue 1 tracks can be ported to Shenmue II by changing a single `bank` byte in the DTPK sequence header (`0x07` → `0x20`).

Sample injection into DTPK files is already well covered by [DTPKDump](https://zachd.com/dtpk/) and is out of scope.


Video showcase (Bilibili, by FibrizoReturns): [DC Shenmue II fight-mode release — 13 changes compared with the official version](https://www.bilibili.com/video/BV1zHkSz8E3c). All twelve fight-room BGM swaps shown in the video were made with this toolkit. Mod demonstration only; no game files included.

## 更新：512KB 上限（2026-12 实测）

判断「哑曲」的规律已经找到。2026-12 用两个房间对换同一对曲子做交叉实验：`0005_011`（520,256 B）换到哪都响，`0033_024`（524,492 B）换到哪都哑。房间、id 槽位、`MOTN` 块全部排除，唯一变量是文件体积。

- 门槛：**`.SND` 超过 524,288 字节（512KB）必静音**
- 全库 363 首 DTPK（唯一文件名；按内容去重是 365 首）里，**296 首在限内、67 首超限**（按内容 297 / 68）
- 之前那三例哑曲全部超限：`0004_015` 766,376 / `0006_020` 574,080 / `0034_005` 540,288
- 原版并不是「所有曲子都在限内」——CD4 至少有两处原版 `SNDDAT` 直接引用了超限曲（KRC1 → `0004_015`，WEG0 → `0036_001`），这些槽位是否真的播到，没有单独验证
- 超限曲想用，只能重编码采样压进限内，属于另一条工序

细节与全部实测数据见 [docs/playback-size-limit.md](docs/playback-size-limit.md)。

**Measured 2026-12: per-track 512KB cap.** Any `.SND` above 524,288 bytes is silent in a room — independent of the room package and id slot. Swapping the same two tracks between two rooms kept the outcome with the track, not the room. 296 of 363 retail DTPK tracks (unique filenames) qualify; the three previously unexplained "silent tracks" all exceed the cap. Note that changing the reference alone is not always enough: the block id prefix must match a block that exists in the package.

MIT licensed. No game data included.

---

## 更新记录

- **0.2.1**（2026-12）修正统计口径：曲库只数 DTPK（363 首唯一文件名 / 365 首唯一内容，296 在限内、67 超限），不再把 `SGTS`／`AMSS`／`AMBS` 算成曲；更正「只改 12 字节就够」的说法——块 id 前缀必须在包内有同名块；更正房间包命名、记录数分布、`QFRR` 在 CD3；`room` 支持自动定位包名并新增 `--pks`；`examples/rooms.json` 换成最终成品映射。
- **0.2.0** 512KB 上限实测文档（`docs/playback-size-limit.md`）。
- **0.1.0** 首个版本：引用表读写、DTPK `bank` 修正。
