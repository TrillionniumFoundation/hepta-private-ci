# B04：八位说话者的官方 Zenodo 元数据审计

本包保存一次已完成的元数据审计、全部统计和来源索引，以及 ROOT 的独立原件审阅。选定的八位说话者共 **800 条记录**，实际条件为 `p/l` 各 400 条；原始标注为 `CORRECT` 781 条、`WRONG` 19 条。原件没有经过拼写修正、标签替换、重新分配 split 或异常排除。[完整作者报告](author/REPORT_V1_ZH.md) 与 [ROOT 审阅](reviews/root/ROOT_METADATA_REVIEW_V1.json) 给出范围和原始证据。

## 已核实的结果

| 项目 | 原件结果 |
|---|---:|
| 选定 JSON 成员 / 记录 | 8 / 800 |
| 每位说话者记录数 | 100 |
| `p` / `l` | 400 / 400 |
| `CORRECT` / `WRONG` | 781 / 19 |
| 按 speaker 与完全相同提示串分组 | 401 组 |
| 具有一个 `p` 和一个 `l` 的提示对 | 399 对 |
| 两条都标为 `CORRECT` 的提示对 | 382 对 |
| 单独记录 | 2 条，均为 s6；原提示不同，不合并 |
| ROOT 独立核验 | 2,607 项通过 |

固定划分为 train=`s2,s3,s6,s7`，dev=`s4,s8`，test=`s5,s10`，分别有 400、200、200 条记录。三组之间的原始提示串和非占位转录串没有精确文本交集；原始转录集合的交集只有字面量 `-`。全部 28 个说话者对及 3 个 split 对的比较保存在 [统计原件](author/results/METADATA_STATISTICS_V1.json)。这次已经查看 test 元数据，不能再称它未被查看。

八个字段实际为 `SPKR,BLOCK,INDEX,SUBINDEX,COND,UTTERANCE,STATUS,TRANSCRIPTION`，800 行均为字符串。保留原字段名 `BLOCK`、`TRANSCRIPTION` 和实际 `p/l`，没有把旧网页中的其他字段或 `l/r` 静默映射到本版本。[401 组配对索引](author/results/PAIR_INDEX_V1.json) 保存每条原始记录的位置与身份，包括 s6 的 `pbak2p` 和 `pbwk2p` 两条单独记录，以及全部 19 条 `WRONG`。

## 来源、原件与审阅顺序

来源为 [Zenodo 记录 3736465](https://zenodo.org/records/3736465) 的 `lombardgrid_json.zip`，官方项目入口为 [AV Lombard Grid](https://spandh.dcs.shef.ac.uk/avlombard/)。[原始获取回执](acquisition/ACQUISITION_RECEIPT_V1.json) 保留下载时的真实状态；它早于解析，原有 `archive_opened=false` 等历史字段不改。

- 原 ZIP：64,938 B，SHA-256 `1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6`，官方 MD5 与实际值一致。
- 作者 canonical 审计：一次退出 0，完整读取选定的 8 个成员，共 171,553 解压后字节；输入前后身份相同。
- 前置查看历史：一次错误的 basename 假设在选定成员读取前失败，随后有两次各读八成员的查看。全部保留在 [INSPECTION_HISTORY_V1.json](author/INSPECTION_HISTORY_V1.json)。不能把本任务所有读取次数写成八次。
- ROOT 独立审阅：另外读取选定八成员并交叉核对 800 行、401 组、800 条来源引用及全部交集；2,607 项通过，没有重新运行作者审计器或模型。
- 原 ZIP 保留在 Library 和原始私有获取位置；本 Git 包保存已审核统计、源码、来源身份与审阅记录，不复制 ZIP。

作者报告和 manifest 的 `PEER_READY`、`independent_peer_passed=false` 是冻结时状态，原字节保留。后续通过状态见独立 ROOT 报告。本出版步骤只逐字复制已审核文件并核对身份，不重新读取 ZIP、下载、解码、运行审计器或调用模型。

## 仍未闭合的范围

这里的“配对”指同一说话者、同一原提示串在两个条件下的录制。它没有证明两次录制共享时间轴；同一 take 的音频、视频、派生帧仍需另行验证来源连接与时钟。元数据未给出本批媒体文件名解析、采样时钟、alignment 单位、起点或同步误差，相关未知值保持 `null`。

字面字符串没有交集也不能推出语义独立、自然总体 IID、音频不重复或校准覆盖。`-`、`#`、`(zee)` 与“提示和转录相同但 STATUS 为 WRONG”的原始标注均未清洗。此包没有新的模型、训练、NDU 求根、质量收益或物理成本结果；已有负质量结果不变。旧 M0 的 17 GET、旧 RUN 和未知作业没有被重放或据摘要重建。

## 文件组织与发布身份

`author/` 保存作者 manifest 列出的十份原件及 manifest；`reviews/root/` 保存独立检查器与完整报告；`acquisition/` 保存既有获取回执。`publication/BUILD_PUBLICATION_V1.py` 仅构造逐字快照，`PUBLICATION_MANIFEST_V1.json` 列每件源路径、大小、SHA-256、Git blob 身份与逻辑分组。

出版准备时 GitHub 曾对前一包发布后的附加回执请求返回 API 限流。本包的准备状态不能当作已推送状态。最终是否发布、实际完整 commit 和逐文件远端读回结果，以后续独立出版回执为准；不改本包冻结原件来更新历史状态。
