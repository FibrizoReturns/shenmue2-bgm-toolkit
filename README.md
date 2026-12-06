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

曲文件放在 `SCENE/0X/SOUND/*.SND` 里，整碟共用。房间不直接持有曲子，房间包 `QKBT.PKS` 里有一个 `SNDDAT` 块（`SNDP` 容器），用 96 字节一条的记录说明「这个位置放哪首」。

所以换 BGM 有两条完全不同的路：

1. 换曲子的**内容**——把 DTPK 里的采样换成你做的音乐。这条路 DTPKDump 已经做完了。
2. 换曲子的**指向**——让房间去读另一首现成的曲。这条路本仓库处理。

第 2 条不需要重采样、不需要重编码、不带音质损失，还能跨碟甚至跨代搬曲。

一个房间里通常有 **6 条**记录，原本分别指向不同的曲子（系统音、战斗曲、环境曲等）。把这些记录**全改成同一首**，就是「进房间任何情境都放这首新 BGM」——本仓库的默认姿势。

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

### 2. 出声与否和 MOTN 曲块无关

一度以为房间包里的 `MOTN` 动作表带着音色库信息，所以跨包搬曲会哑。交叉实验否掉了这个假设：同一首哑曲搬到哪个房间都哑，同一首响曲搬到哪个包都响，跨三张碟、十种不同块组合都没有影响。`MOTN` 里是 `RYOM_RYO_<块名>_动作名` 这类演出动作表，和音频无关。

结论：**只需要关注曲文件本身和引用记录，不必迁就房间的包结构。**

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

这不是多余的谨慎：原版一个房间的 6 条记录指向 4~5 首**不同**的曲子，无条件全改会把系统音、战斗曲一并覆盖。要「进房间就响这首」才用 `--all`，要精细替换就按序号或按原曲名挑。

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
- **容量**：`SOUND` 目录是总量限制。实测 30MB、80MB 可以出盘，100MB 起 `buildgdi` 崩。按单曲 250~570KB 估算，在已有 232 个文件的基础上大约还能再加 150~300 首。
- **只到引用层**：房间是否播放某条记录、什么时机播放，由脚本控制，本仓库不做干预。
- 记录数按 `SBTS` 长度推导（`(len - 0x40) // 0x60`），目前见到的包都是 5 + 1 的分布，若遇到异常包请先 `records` 看一眼再改。

---

## 免责

仓库内不含任何 Sega 的游戏数据、音频或镜像，也不提供下载。代码用于对**你自行合法拥有的游戏副本**做个人修改。曲目版权归原权利人所有。

示例中出现的曲名、块 id 仅用于说明格式。

---

## English

`shenmue2bgm` is a small toolkit for changing per-room BGM references in the Dreamcast version of *Shenmue II*.

Shenmue II keeps its soundtrack in a shared pool (`SCENE/0X/SOUND`); rooms do not own music, they reference it through a `SNDDAT` (`SNDP`) table inside each room package. This toolkit edits that table — 12 bytes per record — instead of re-encoding audio, which makes cross-disc and cross-game track reuse possible without quality loss.

Notable findings documented here: the block id is nibble-aligned hex (not a little-endian integer); BGM playback is independent of the room's `MOTN` blocks; and Shenmue 1 tracks can be ported to Shenmue II by changing a single `bank` byte in the DTPK sequence header (`0x07` → `0x20`).

Sample injection into DTPK files is already well covered by [DTPKDump](https://zachd.com/dtpk/) and is out of scope.

## 更新：512KB 上限（2026-12 实测）

判断「哑曲」的规律已经找到。2026-12 用两个房间对换同一对曲子做交叉实验：`0005_011`（520,256 B）换到哪都响，`0033_024`（524,492 B）换到哪都哑。房间、id 槽位、`MOTN` 块全部排除，唯一变量是文件体积。

- 门槛：**`.SND` 超过 524,288 字节（512KB）必静音**
- 全库 792 首里 717 首合格，75 首超限
- 之前那三例哑曲全部超限：`0004_015` 766,376 / `0006_020` 574,080 / `0034_005` 540,288
- 超限曲想用，只能重编码采样压进限内，属于另一条工序

细节与全部实测数据见 [docs/playback-size-limit.md](docs/playback-size-limit.md)。

**Measured 2026-12: per-track 512KB cap.** Any `.SND` above 524,288 bytes is silent in a room — independent of the room package, id slot and `MOTN` blocks. Swapping the same two tracks between two rooms kept the outcome with the track, not the room. 717 of 792 tracks in the retail pool qualify; the three previously unexplained "silent tracks" all exceed the cap.

MIT licensed. No game data included.
