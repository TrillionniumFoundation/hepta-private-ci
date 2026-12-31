# B07：固定 30 序列的原始 JPEG 获取

本包记录一次已完成的有界获取：30 条固定序列各取窗口 0 的 8 个 JPEG，共 240 个。过去帧 0–3 与未来帧 4–7 分开保留。该执行仅获取并校验原压缩成员，没有解码 JPEG 像素、调用模型、评分或训练。[安全摘要](actual/SAFE_SUMMARY_V2.json)和[ROOT 实际门](reviews/root_actual/ROOT_ACTUAL_ACQUISITION_GATE_V2.json)记录收取与独立复核。

固定每条权重为 1/30，不按成功子集重新归一化。本轮不构成 IID 抽样、经验校准、条件分布识别或生成质量结果，也没有替换此前开发结果。

## 实际计数

| 项目 | 原记录 |
|---|---:|
| 完整序列 / JPEG | 30 / 30；240 / 240 |
| 过去成员与字节 | 120；17,702,447 B |
| 未来成员与字节 | 120；17,584,045 B |
| JPEG 总字节 | 35,286,492 B |
| 原文件 / 含根目录数 | 411 / 67 |
| 原目录文件字节 | 71,640,301 B |
| 外层 stdout / stderr | 540 B / 0 B |
| 原目录加外层流 | 71,640,841 B |
| 冻结保留上限 | 83,886,080 B（80 MiB） |
| 唯一获取 job | 1a2c74529ff-49c7-231dd，succeeded / exit 0 |
| 原终态墙钟秒数 | 253.79249775299104 |

[逐原件读回](actual/ACTUAL_DIRECTORY_READBACK_V1.json)保留 411 个私有原件的相对路径、大小和 SHA256，以及 1,236 项检查，没有 JPEG、响应正文或 HTTP 头内容。ROOT 另完成 1,625 项只读核验，检查目录、回执、两种角色、源码和元数据。[stdout](actual/ACQUISITION_STDOUT.log)、[stderr](actual/ACQUISITION_STDERR.log)与[收取源码](actual/COLLECT_READONLY_V1.py)均保留原字节。

## 网络与资源

实际 1 次 HEAD、30 次固定 Range GET，共 31 次逻辑打开；自动重试和自动重定向跟随均为 0。应用读取响应正文 35,219,964 B，渲染响应头 9,090 B，合计 35,229,054 B。该量不包含未知的 TLS 链路开销。冻结每响应 3 MiB、正文加渲染头总量 48 MiB。[协议](source_v2/PROTOCOL_V2_ZH.md)与[Range 计划](source_v2/RANGE_PLAN_V1.json)给出原预算及来源约束。

实际观察到单 CPU affinity [0]、Python 3.14.4、地址空间 soft/hard [268435456, -1]、文件大小 soft/hard [3145728, -1]。外层申请 256 MiB，但本轮未取得聚合内存限制生效证明。原 cgroup membership 观察继续保留，不把申请值或软限制写成整树硬帽。

**计数阶段说明：**SAFE_SUMMARY_V2.json 的 `zip_decompression_calls: 0` 描述随后纯只读收取阶段。实际获取程序对 ZIP 压缩成员做了规定解压以校验和保存 JPEG 原字节；这不是 JPEG 像素解码。SOURCE_REVISION 中的零网络、零解压描述源修订阶段。原件未改写，这里仅说明三个阶段的区别。

## 版本与异常保留

[source_v2](source_v2/SOURCE_FREEZE_V2.json)为实际执行冻结版本；[history/source_v1](history/source_v1/SOURCE_FREEZE_V1.json)保存完整 V1。V1 [独立源审](reviews/peer_v1/INDEPENDENT_SOURCE_REVIEW_V1.json)发现 `IncompleteRead` 的部分数据保留失败可能覆盖原异常，状态为 `SOURCE_BLOCKED_R1`。这是执行前源码发现，不是一次实际获取失败。

V2 仅修正该异常保留并更新独立版本路径、标识和协议。1 HEAD、30 GET、240 成员、Range 计划和预算保持不变，原 V1 未修改。[精确补丁](source_v2/REVISION_V2.patch)、[修订记录](source_v2/SOURCE_REVISION_V2.json)、[身份复核](source_v2/IDENTITY_REVIEW_V2.json)与[ROOT 执行门](reviews/root_source/ROOT_FINAL_EXECUTION_GATE_V2.json)可逐项追溯。WRITE_AND_FREEZE_V1.py 是作者历史文件，实际获取未调用它。

候选中 SOURCE_ONLY_PENDING_ROOT_GATE 等状态保留冻结时事实。后来的执行门、实际接收门分别保存，不回填历史状态。本次出版仅复制已经接受的材料，没有重新获取媒体或执行科学任务。

## 来源与公开边界

官方归档 README 的 Credits / Terms 存在 CC BY 4.0 / CC BY-NC 4.0 两种文字标注；SOURCES 文本没有闭合 30 条新序列的逐项归属。该差异及归属未闭合状态保留，不声称全部像素统一授权。来源元数据及完整 SHA 可从 SOURCE_PINS、SOURCE_REVISION 和 ROOT 门追溯。

JPEG、原 Range 响应、HTTP 头与正文、完整获取回执、PAST/FUTURE 私有清单继续保存在原私有目录。公开内容仅为源码、版本历史、检查记录、身份和安全统计，不含可重建像素的字节、模型权重或数据库。

[PUBLICATION_MANIFEST_V1.json](PUBLICATION_MANIFEST_V1.json)逐项绑定原来源、SHA256、Git blob、提交组及目标不存在的前置条件。所有旧结果保持原样。
