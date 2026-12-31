# B04：官方 alignment 与固定 800 行元数据的实际核对

本包保存已经完成并经独立复核的元数据审计。原作者报告、两份审计源码、全部统计原件、获取回执和 ROOT 的 8,610 项核对均保留原字节。归档整理没有重新下载、打开 ZIP 或运行审计器。

## 已观察结果

固定八位说话人的官方 alignment 目录有 788 个 JSON。按原 `(SPKR, COND, UTTERANCE)` 字面值匹配 800 条元数据，实际命中 785 行、缺失 15 行，另有三个额外文件。所有 781 条 `CORRECT` 行均有同名文件；19 条 `WRONG` 中仅四条有 prompt 同名文件。

不能自动用 `TRANSCRIPTION` 补齐缺名：s3 的十个候选名已属于另一个元数据行，其中八个是另一个 `CORRECT` 行。相同内容码尚不足以确认相同物理录音。原 15 个缺名、三个额外文件、全部冲突和 `WRONG` 标志都保留。

788 个已读取 JSON 共含 16,361 段，32,722 个时间数字位于原十进制 0.01 格点，15,573 个相邻边界精确连续。文件字段仅为 `duration`、`offset`、`phone`；时间单位、时钟原点、实际 sample/PTS 映射和物理音视频同步仍未核实。没有把 0.01 直接解释成 10 ms。

固定 split 的字面匹配为 train 387/400、dev 198/200、test 200/200。test 文本元数据已经检查，不能再称未接触的 pristine metadata test。原 399 对 plain/Lombard 中，386 对两侧存在 prompt 同名 alignment，382 对还同时为 `CORRECT`；这是元数据关联结果，未据此执行新的媒体筛选或模型评价。

## 原件与独立审阅

- `author/`：16 个作者 payload 和原 `MANIFEST_V1.json`。原作者 `PEER_READY_METADATA_OBSERVED`、`independent_peer_completed=false` 是封存时状态，未回写；后续独立接受见 ROOT 原报告。
- `reviews/root/`：独立只读核验源码与 `ROOT_ALIGNMENT_METADATA_REVIEW_V1.json`，状态为 `PASS_FIXED_METADATA_SCOPE`，8,610 项通过。
- `acquisition/ACQUISITION_RECEIPT_V1.json`：实际获取来源与 Library 身份。原 alignment ZIP 2,532,345 B、SHA256 `2205fa509c74c9d5d74ece299af7da530d76f651e38391d2b364a7417b0d6309`；ZIP 持续保留在 Library，本目录只存其身份引用。
- `PUBLICATION_MANIFEST_V1.json`：全部待提交原件、来源路径、SHA256/Git blob 身份和逻辑分组。提交仍须核当前远端 HEAD，再正常 fast-forward 并逐字回读。

正式作者审计读取 788 个 alignment body 和八个 metadata body；更早 schema 勘查另读过一个 body，阶段历史不能简写为总共只读了 788 次。原 ZIP 其余 4,573 个说话人 body 未在该审计中解析，不声称它们的 CRC/JSON 也已核验。

原作者论文和官方 Zenodo 来源的链接、许可与引用在 `author/REPORT_V1_ZH.md` 和 acquisition 回执中保留。论文描述的同步方法属于来源背景，不替代当前每个 take 的实测时钟证据。

## 范围

本包闭合固定元数据的名字、字段、段序列、原始身份和缺失/冲突关系。真实音视频 take 关联、时间映射、actor/scorer 可见边界、联合评分与自然条件律校准仍需各自具体实验。没有新模型、训练、NDU 根或质量提升结论；此前语音及 NDU/mean 的负结果保持。

本地准备已完成不等于 GitHub 已提交。此前 API 限流仍单独记录，未通过重复请求或替换身份推进此包。
