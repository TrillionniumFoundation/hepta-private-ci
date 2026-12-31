# B04 官方 alignment ZIP 与固定 800 条元数据的只读核对

状态：`PEER_READY_METADATA_OBSERVED`。这是实际下载和元数据解析结果，尚无独立 peer 通过声明。0 音视频下载、0 媒体解码、0 模型、0 训练、0 科学求根；旧 M0 的 17 GET、RUN、key 和访问缺口完全保留。

## 1. 结论

已取得官方 Zenodo alignment 原 ZIP，实际 2,532,345 B，MD5 与公开文件表一致；已保存到 Library。ZIP 有 5,361 个 JSON。固定八位说话人的文件名集合有 788 个成员，但按 800 条原记录的 `(SPKR,COND,UTTERANCE)` 逐字匹配，只命中 785 行，另有 15 行缺名和 3 个额外文件。**788 个成员不能写成 800 条 take 已完整对齐。**

所有 781 条 `CORRECT` 行均有同名 alignment；19 条 `WRONG` 中 4 条有同 prompt 名，15 条缺名。对 WRONG 改用 TRANSCRIPTION 的简单 fallback 也不可接受：s3 的 10 个替代名均已是另一个元数据行的 prompt 名，其中 8 个属于另一个 CORRECT 行、2 个属于另一个 WRONG 行。相同内容码不能证明相同录音 take。

读取的 788 个 JSON 共 16,361 个 segment，字段确为 `duration`、`offset`、`phone`。这些文件的首 offset 都是 0，正 duration、递增 offset、相邻边界精确连续，32,722 个时间数值都在原十进制 0.01 格点。但文件没有单位、时钟原点、采样率、frame index 或音视频容器 PTS 字段。**0.01 的数字格点不能独自证明 10 ms，更不能证明和视频帧号一一对应。**

本轮只闭合官方 metadata 文件内容和可见命名关系。单位/时钟映射、WRONG take 消歧和实际音视频 member 身份仍待解决；没有把未知量填成 0 或自动删除缺失样本。

## 2. 原件、来源与许可

| 原件 | bytes | SHA256 |
|---|---:|---|
| 新 alignment ZIP | 2,532,345 | `2205fa509c74c9d5d74ece299af7da530d76f651e38391d2b364a7417b0d6309` |
| 已审 metadata ZIP | 64,938 | `1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6` |
| 本次 acquisition receipt | 2,523 | `fbbf18f64a01844cebbf5d57372a2d8e0d89ab1e1dcec74dc5129f01e0c7de2f` |
| 执行前 source/input freeze | 1,560 | `dbb91cea52b602867bd222507bf723436c54de747752e4d8482c4ccd3110b25c` |

官方来源为 Najwa Alghamdi、Steve Maddock、Ricard Marxer、Jon Barker、Guy J Brown 的 [The Grid Audio-Visual Lombard Speech Corpus，Zenodo record 3736465](https://zenodo.org/records/3736465)，DOI `10.5281/zenodo.3736465`。页面实际显示 CC BY 4.0。只使用该记录已经观察到的 alignment 文件链接：`https://zenodo.org/records/3736465/files/lombardgrid_alignment.zip?download=1`。公开行显示 2.5 MB 和 MD5 `0cd68f258d1dbf15f05c3681f8715bab`，完整下载字节与该 MD5 匹配。引用和授权信息保留，不把数据许可扩大到文章本身。

Sheffield 原索引显示 Alignment 2 MB；其链接经浏览检索未能取得，不能据此编造 HTTP 404。浏览器曾有超时/renderer crash，本轮按文档作一次 reload 后恢复。预览提示 ZIP 内文件太多；实际只点击 alignment 下载链接。未点击 audio/front/side。仅观察到一次完成下载事件，浏览器内部 HTTP 次数、重定向和响应头未暴露，receipt 中保持 null。

原 ZIP 保存在 `/workspace/shared/b04_zenodo_alignment_acquisition_v1/lombardgrid_alignment.zip`。Library 原件已保存为版本 0，返回身份已附加和核验；附加文件属性没有改变 ZIP bytes。此报告及源码属于既有 Git 项目的新本地研究目录，未写 Git refs；发布由 Runtime 统一处理。

## 3. 固定 800 条记录的完整匹配

train 固定 s2、s3、s6、s7；dev 固定 s4、s8；test 固定 s5、s10。每人 100 条，原条目顺序和全部八个字段均保留。完整 take key 是 `(SPKR,BLOCK,INDEX,SUBINDEX)`，不是把同一 prompt 的两次条件录音合并。

唯一字面匹配规则：`lombardgrid/alignment/{SPKR}_{COND}_{UTTERANCE}.json`。原值不大小写转换、不改字、不 trim、不补 `TRANSCRIPTION`。下面的“命中”只是 member 存在和顶层 key 与 basename 一致，不等同实物 take 已核验。

| speaker / split | 原行 | 该 speaker 的 alignment 成员 | prompt 同名命中 | 缺名 | 命中中的 CORRECT / WRONG |
|---|---:|---:|---:|---:|---:|
| s2 / train | 100 | 100 | 100 | 0 | 100 / 0 |
| s3 / train | 100 | 92 | 92 | 8 | 90 / 2 |
| s6 / train | 100 | 96 | 96 | 4 | 96 / 0 |
| s7 / train | 100 | 100 | 99 | 1 | 99 / 0 |
| s4 / dev | 100 | 100 | 100 | 0 | 99 / 1 |
| s8 / dev | 100 | 100 | 98 | 2 | 98 / 0 |
| s5 / test | 100 | 100 | 100 | 0 | 99 / 1 |
| s10 / test | 100 | 100 | 100 | 0 | 100 / 0 |
| 合计 | 800 | 788 | 785 | 15 | 781 / 4 |

按 split：train 387/400 命中，dev 198/200，test 200/200。缺名全部来自原 `WRONG` 行；本轮没有更改 STATUS。test 的文本元数据现已检查，不再称未看过元数据的 pristine test；媒体和模型评价仍未发生。

以下给出全部 15 个缺名。行号是原 speaker JSON 的 zero-based 行号，完整 BLOCK/INDEX/SUBINDEX 已在 `ROW_MATCHES_V1.json`。表中 TRANSCRIPTION 仍为原字面值。

| speaker | row0 | COND | UTTERANCE | TRANSCRIPTION |
|---|---:|---|---|---|
| s3 | 40 | l | srwjza | sgbx4p |
| s3 | 41 | l | lrwl8a | lriy4a |
| s3 | 43 | l | lwwu7p | bbif8a |
| s3 | 44 | l | swwp8s | brag2n |
| s3 | 45 | l | lgia9a | pwbk7a |
| s3 | 46 | l | pridzs | swip9a |
| s3 | 48 | l | bwbc3n | lwia1n |
| s3 | 49 | l | bwwb8n | prwg3s |
| s6 | 16 | p | lwiz4s | #lwi(zee)4s |
| s6 | 18 | p | pgbz3p | #pgb(zee)3p |
| s6 | 23 | l | pgbz3p | #pgb(zee)3p |
| s6 | 30 | l | lwiz4s | #lwi(zee)4s |
| s7 | 79 | p | pbiczs | pbiczn |
| s8 | 52 | l | pwix5s | pwwx5s |
| s8 | 72 | p | lrwizp | lrbizp |

额外三个实际文件是 `s7_p_pbiczn.json`、`s8_l_pwwx5s.json`、`s8_p_lrbizp.json`。它们恰与对应三条 WRONG 的原 TRANSCRIPTION 命名一致；这是一条可审的候选关联，仍未自动代替原 prompt 或宣称已找到同一物理 take。

## 4. 为什么 TRANSCRIPTION fallback 仍不能自动接入

19 条 WRONG 中，15 条 TRANSCRIPTION 恰为六字符且同条件候选文件均存在；另 4 条 s6 含 `#`/`(zee)`，未改写成标准 utterance 码。

15 个六字符候选可分为：2 个和原 prompt 同名、3 个不属于任何原 prompt 名的额外文件、10 个已经属于另一个元数据 prompt 行。10 个复用全部在 s3。完整双向 owner 表在 `FILENAME_AMBIGUITIES_V1.json`。

| s3 源 WRONG row0 | TRANSCRIPTION 候选 | 候选名在元数据的另一个 prompt row0 | 另一个行状态 |
|---:|---|---:|---|
| 40 | sgbx4p | 47 | WRONG |
| 41 | lriy4a | 64 | CORRECT |
| 42 | bbam2p | 67 | CORRECT |
| 43 | bbif8a | 83 | CORRECT |
| 44 | brag2n | 88 | CORRECT |
| 45 | pwbk7a | 24 | CORRECT |
| 46 | swip9a | 4 | CORRECT |
| 47 | bgad2s | 81 | CORRECT |
| 48 | lwia1n | 42 | WRONG |
| 49 | prwg3s | 62 | CORRECT |

例如 row40 的真实转写字段为 `sgbx4p`，但同名 alignment 也是 row47 的 prompt 名；row47 的转写又是 `bgad2s`。仅凭 basename 既不能决定文件对应哪个 take，也不能判定这是重录、顺序标注问题或其他原因。这些原因全部未知。本报告不恢复缺失录音信息。

有 prompt 同名 alignment 的四个 WRONG 行也必须保留原标记：s3 row42 (`lwia1n`→`bbam2p`)、s3 row47 (`sgbx4p`→`bgad2s`)、s4 row66 (`lbbh2a`→同码)、s5 row20 (`pbae8p`→同码)。后两项不能因为两码相等就擅自改为 CORRECT。

原 metadata 有 399 个完整 p/l prompt 对和 2 个 s6 单例；386 对的两侧都有 prompt 同名 alignment，382 对还同时是 CORRECT。若未来采用“双方 CORRECT 且有 alignment”的资格规则，382 仅是可供冻结的一组元数据候选数，尚不是本轮实际筛选或媒体资格通过。

## 5. 实际时间和 phone schema

所读每个 JSON 的顶层恰为一个 key，等于文件 basename；值为非空 segment list。每段恰有三个字段：`duration` 数字、`offset` 数字、`phone` 字符串。全部数字按原 token 的精确十进制值统计，保留原 literal；没有将数字二进制 float 的误差当成时间间隙。

| 核对项 | 实际结果 |
|---|---:|
| 完整读取并检查 CRC/SHA 的 alignment JSON | 788 |
| segment 总数 | 16,361 |
| 每文件 segment 数 | 15–26 |
| 不同 phone 标签 | 62 |
| offset/duration 数字 token | 32,722 |
| 处于精确 0.01 数字格点的 token | 32,722 |
| 首 offset 恰为 0 的文件 | 788 |
| duration 全正的文件 | 788 |
| offset 严格递增的文件 | 788 |
| 相邻段 `next.offset = offset + duration` | 15,573 / 15,573 |
| 最后 `offset + duration` 范围 | 1.49–3.86，单位未从 JSON 证明 |

JSON 数字的词法形态为 900 个整数 token 和 31,822 个带小数点/指数的 token。首 phone 为 `SIL_S` 的有 761 条、`SIL` 的有 27 条；尾 phone 分别为 786 和 2 条。`_B/_I/_E/_S` 后缀原样保留，本报告不在缺少对应字典时把它们转成确定的 word boundary 或文字标签。

作者 [2018 年论文的 accepted version](https://eprints.whiterose.ac.uk/id/eprint/131924/1/jasa-el-slash-8.pdf) §2.3–2.4 描述了前视可变帧率、以视频内音轨和桌面麦克风音轨估计偏移、自动 endpoint/强制对齐及加入 200 ms 提取边缘。这支持“原作者设计了同录音音视频同步流程”，不等于本轮已核验每个文件的时钟参数。尤其不能用名义 24 fps 代替真实 PTS，也不能未经依据把 JSON 的 0 点自行加/减 200 ms。

本轮 `time_units`、`time_origin`、`physical_audio_video_sync`、`physical_take_resolution` 均为 null/未核验。未访问音视频，没有测量 sample rate、frame count、PTS、起止时刻或容器 stream 映射；不会把论文描述写成这些实际观测。

## 6. 实际工作量和完整性范围

正式审计一次退出 0，回执 elapsed 为 2.344806566000443 秒。读 8 个原 metadata body（171,553 B）和 788 个 alignment body（1,118,338 B），检查 16,361 段。ZIP 未解包到文件系统。所有选中 body 经 Python ZIP 完整读取触发 CRC 核验并另算 SHA；两个 ZIP 和审计器前后身份一致。

新 ZIP 的全目录为 5,362 entries/5,361 JSON/1 directory，中央目录声明解压合计 7,574,471 B、最大成员 1,836 B。全 ZIP bytes 的 MD5/SHA 已核验，但其余说话人的 4,573 个 alignment body 未读取，不能写成其 CRC/JSON 也已通过。

执行前单独的 schema 勘查读过 1 个 alignment body，因此本阶段累计为 789 次 alignment body read，而非全历史仅 788。正式审计后的命名歧义脚本只读已保留 JSON 输出，新增 ZIP body read 为 0。source/input freeze 在正式审计前保存；歧义派生源码及其输入 pins 另由最终 manifest 绑定。

预声明上限及实际读数在协议/回执中；60 秒是审计器的 monotonic 检查预算，未以独立 cgroup/AS 观测证明物理内存或硬整树时限。本轮不把元数据解析的退出 0 扩大成模型、训练、生成质量或自然统计标定通过。

## 7. 交付、剩余门与旧结果

`audit_alignment.py` 为 283 行，执行前冻结。`derive_filename_ambiguities.py` 是随后从已保留输出作只读关联的短脚本，不接触 ZIP 或媒体。结果保留全目录、788 个完整字段序列和逐体身份、800 条原行与匹配、全部缺名/额外/复用关系、实际工作量及 source before/after。最终 `MANIFEST_V1.json` 绑定所有交付件；原 acquisition receipt 和 ZIP 以准确路径和身份引用。

下一阶段必须先冻结：具体 audio/front 成员到完整 take key 的映射；标签只给 scorer 还是 actor 可见；alignment 时间到实际 sample/PTS 的映射；WRONG/缺失/跨 take 命名歧义的处理；以及保持原 split 的联合任务评分。静态帧必须来自同一实际前视 clip，不能算作另一个独立样本。plain/Lombard 是不同 take，不能当同刻的两个 modality。

可以保留每个缺失行或采用预声明的排除规则，但不能按模型结果换行，不能在本报告中补回不存在的 time/target 信息。只有这种实际共同输入/目标链闭合后，才谈 input→初态和联合 NDU；不能把独立模态边际混池视为同 utterance 的联合收益。

旧四臂 speech 对 silence 的负结果、同架构 NDU 未优于 mean 的结果均保留。未来完整联合 loss 与每个必需模态的固定 baseline（特别是 silence）都应同时报告，避免总分改善掩盖语音退化。本次没有新训练或质量比较。

本报告由作者整理为 peer-ready；独立 reviewer 需核两份只读脚本、固定 800 行原件关联、名字复用与时间 null 边界。未把作者自核称作独立 peer，也未提交 Git refs。
