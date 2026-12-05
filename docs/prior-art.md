# 与已有工作的关系（检索记录）

写下这份记录，是为了把「我们做了什么」和「别人已经做了什么」分清。开源项目最有价值的不是宣称首创，而是让后来的人知道从哪儿接着走。

检索时间：2026 年 12 月。

---

## 已经有的

### DTPK 采样注入

[DTPKDump](https://zachd.com/dtpk/)（Preppy / Zach Robinson，2024）是目前最直接的对照物。

- 功能：检查 DTPK 内部结构、提取采样、把某个采样槽替换成新的 WAV
- 明确测试过的游戏列表里**包含 Shenmue II (JPN DC)**
- 源码在 GitHub，许可清晰
- 作者自陈站在 KingShriek、Sappharad、LemonHaze、VincentNL 等人的工作上

换句话说：**「改一个 DTPK 里的音频内容」这件事，公开且成熟。**

同一份文档也交代了本仓库用到的知识来源：Sappharad 与 LemonHaze 的 DTPKUtil、以及那份 *AM2 DTPK file format documentation*。DTPK 头里各段偏移、group/bank 字段能读懂，靠的是这份文档。

### 提取与试听链

[Shenmue Translation Pack](https://shenmuesubs.sourceforge.net/download/)（SHENTRAD）提供了一整套：SND2WAV（DTPK → DSF → 可播放音频）、AFS Utils、IPAC Browser、SPR Utils。

本项目的验证流程就用 SND2WAV 那条链渲染音频，确认改动没有动到采样数据。

### DTPK 是什么

[sega-dreamcast-info](https://www.sega-dreamcast-info.com/en/shenmue-2-game-jam-japanese-prototype-release) 对莎木 II 的 Game Jam 原型做过拆解，原话大意是：SND 是 AM2 自制、在莎木里使用的 MIDI 式音序文件。这份说明印证了「SND 是音序 + 采样包，不是流式音频」。

### 其它社区实践

Marvel vs Capcom 2 的 Dreamcast 社区早就在做自定义音乐，并且总结了硬件约束：AICA 只有 2MB 音频内存，单场战斗加载的角色音频文件要控制在约 156KB、单文件超过 240KB 开始爆音。这类经验对任何 DC 改曲项目都适用。

---

## 没有找到的

针对下面这些点，检索过中英文、社区论坛、GitHub、格式文档站，没有找到公开记录：

1. **`SNDDAT` / `SNDP` 容器的结构说明。** SHENTRAD 的格式页只列了 AFS、PKS、SPR、IDX、SRF，没有 SNDDAT。DTPKDump 关注的是 DTPK 内部，不涉及房间包里的引用表。
2. **任何针对莎木 II 的「换整首 BGM」项目。** 能找到的是采样替换、语音替换、贴图与翻译，没有把房间 BGM 指向另一首曲子的。
3. **跨碟 / 跨代搬曲。** 没有找到把 CD1~3 的曲子搬进 CD4 房间、或把莎木 1 曲库搬进莎木 2 的记录。
4. **`bank` 字段在跨代移植中的作用。** DTPK 的 bank 字段本身是已知的（AM2 文档有），但「莎木 1 是 `0x07`、莎木 2 房间只准备 `0x20`，所以搬曲要改这一字节」这个具体结论，没有检索到。

---

## 所以这个仓库的定位

- **不是**「首次实现莎木 II 换 BGM」——那是错的，DTPK 层早有工具。
- **是**「在 DTPK 工具之上，补一层房间引用表的读写，并记录跨碟/跨代搬曲时需要处理的差异」。
- 复用前人的格式知识，明确致谢；本仓库只补他们没覆盖的那一层。

如果上面第 1、3、4 条其实早有人写过而我没搜到，请开 issue 指路，我会把链接补进这份文档。
