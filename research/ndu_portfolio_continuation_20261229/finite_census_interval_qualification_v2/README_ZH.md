# 有限总体 NDU 区间求值 V2：48 例实际资格

这份公开包保存一次已完成的标准库资格：**48/48 记录通过，其中 38 个正例、10 个拒绝例；七项 Decimal110 异构实现对照通过。** 实际运行采用 V2 的原 binary64 参数位字和固定整数区间格。没有读取数据集、执行模型、调用 native 求解器或进行训练。

本包独立保存科学源码、V1 未执行历史、V2 修订、实际输出、运输与只读核验。它不替代其他实验，也不将旧负净收益或旧 UNKNOWN 请求改为通过。

## 阅读顺序

- [实际资格原件](public_actual/results/QUALIFICATION.json) 与 [同一原始 PARTIAL](public_actual/results/PARTIAL.json)。
- [实际安全摘要](readback_review/finite_census_interval_public_colab_actual_v2_r2/RESULT_SUMMARY_V1.json)。
- [V2 包含性证明](public_actual/source_root/CONTAINMENT_PROOF_V2_ZH.md)、[冻结资格协议](public_actual/source_root/QUALIFICATION_PROTOCOL_V2_ZH.md)。
- [V2 源审阅](public_actual/metadata/review_v2/DELTA_REVIEW_V2.json) 与 [ROOT 实际门](root_and_peer_reviews/root_interval48_actual_review_v1/ROOT_ACTUAL_GATE_V1.json)。
- [公开生命周期投影](public_actual/PUBLIC_LIFECYCLE_V1.json)、[原运输回执](public_actual/transport/RUN_RECEIPT.json)及 [归档清单](public_actual/delivery_manifest.json)。

源码 namespace 为 `finite_census_interval_v2`。这里的固定格为 (2^{256})，用于区间端点的整数表示。

## 实际验证了什么

原正例覆盖有理数包围、异号运算、整数平方根、binary64 正规/次正规值解释、七个 log-cosh 对照、八个已知逆像、六种固定权重矩情形、五种完整值评价以及四种有限目录遗憾情形。十个拒绝例保留实际错误类型与消息：NaN、Infinity、格式错误、零分母、反向区间、负根、跨零除法、域外逆像、权重不和为一及未知费用。

所有分数与费用的目标均由冻结的精确位字或已声明有理数定义。V1 的理想参数 (1/50,1/200,1/10) 与原部署 binary64 的精确实数不同；V1 原件与修订完整保留，本轮没有执行 V1。

V2 的六个原参数位字是：

| 参数 | 原 binary64 位字 |
| --- | --- |
| delta | `3ff0000000000000` |
| rho | `3f947ae147ae147b` |
| lambda | `3f747ae147ae147b` |
| beta | `3fb999999999999a` |
| M | `4010000000000000` |
| rate | `3fa0000000000000` |

有限总体值接口保留 **八个 generation 层加一个独立 setup 层**，终端风险只计一次。固定权重不得因失败或缺失 capture 而重新归一化，未知主机/失败费用仍保持未知。随机费用须另有联合因果递归，不能当成这里的条件确定费用。

包含性证明依赖原整数向外舍入、级数尾界、域与单调性条件。七个 Decimal110 点值是实现对照，**本身不承担外向舍入证明**。本资格没有执行实际自然总体校准、真实信息树控制、HIA 多字整数实现或在线输出策略优化；尚未调用的 payoff、随机费用拒绝路径与原生互操作不因这 48 例而获得执行证据。

## 实际工作计数

| 明确记录的操作 | 本轮实际 | 冻结上界 |
| --- | ---: | ---: |
| 整数平方根 | 12,288 | 109,596 |
| cosh 级数项 | 163,600 | 1,461,040 |
| log 级数项 | 261,760 | 2,337,664 |
| h 求值 | 2,040 | 18,256 |
| inverse 调用 | 72 | 72 |
| inverse 点端调用 | 130 | 142 |
| inverse 迭代 | 1,960 | 18,176 |

这些计数只覆盖代码显式记录的运算，不是完整 CPU 指令数、全部 Fraction 操作数或实测经济成本。dataset/model/native/training 的实际计数均为 0，authority 保持 `DENY_ALL`。

## 唯一运行、资源与时间

普通 Colab request 为 `ndu-finite-census-interval48-ca8ebade3ce1-v2`。正式记录确认一次 submit、一次释放自有资源；没有科学重跑。原 H 执行 job 为 `1a2c789c649-49c7-23f85`，收取 job 为 `1a2c78caaeb-49c7-24030`，均权威 succeeded / exit 0。

实际 Python 为 3.13.18；affinity 为一个 CPU；AS soft/hard 均为 536,870,912 B，child FSIZE soft/hard 均为 2,097,152 B。本路线没有证明 aggregate memory 限制，不能把逐进程 AS 写成总内存帽。监督回执确认完整树静止后才读/hash/归档。

| 原记录的时间阶段 | 秒 |
| --- | ---: |
| scientific phase | 2.48944823 |
| entry 到报告前 | 2.49066851 |
| child | 2.54041919 |
| supervision | 2.63160411 |
| driver 到归档前 | 2.72214009 |

这些是各自阶段的原记录，不冒充平台分配、上传、下载与释放的端到端耗时。

## 完整性与容量

本轮保留 61 个 ZIP 成员和两份直接返回的 Q/PARTIAL 原件。46 个 packet 成员同时携带 13 个 V2 科学源与 11 个 V1 历史源；逐成员 CRC、大小、SHA 与 source before/after 均已核验。ROOT 独立核对 133 个原件、1,115 项检查，未新增模型、求根或资格执行。

| 容量范围 | 实际字节 |
| --- | ---: |
| worker 原件 + ZIP + manifest | 2,102,318 |
| 上传的 public source | 246,538 |
| 平台 stdout/stderr | 634 |
| 上述 worker + source + 平台流完整合计 | 2,349,490 |
| 用户返回 artifacts | 1,103,734 |
| 含平台流的 formal collect | 1,104,368 |

完整合计小于原 8 MiB 门。不能把仅返回 artifacts 的大小当成整个 worker 的占用。原 RUN_RECEIPT 在归档前写下 `artifact_collection_complete=false`，本包保留原值；后来的 delivery 与正式 COLLECTED 才证明收取完成。

## 原失败、来源与发布映射

V1 只读收集器曾把两行独立 JSON 当成一份 JSON 解析，产生 `Extra data`。原失败、完整旧 reader 和精确 V2 差异保存在 `readback_history/`；修正只重读既有输出，没有重跑科学。运输 V2 与 r2 原件也都保留。

`public_actual/` 对应原公开集合；`transport_history/`、`science_source_history/`、`readback_review/` 和 `root_and_peer_reviews/` 保存精确原件及来源。三个位置同字节的 1,132 行 `TRANSPORT_DERIVATION_V1.patch` 用一次共享的原字节分段表示：三个 `patch_original/part_*.patch` 顺序拼接即恢复完整原文件。映射文件列出原三个路径、完整 SHA、每段身份及原 packet 中的对应成员；`RECONSTRUCT_PATCH.py` 只做校验和新文件重建，不执行候选。这样保留全部差异字节，同时每个新增逻辑提交少于 500 行。

原源码内的 SOURCE_ONLY/待审状态是冻结历史，不回写为实际状态。最终实际事实由原 Q、生命周期、独立回读与 ROOT gate 绑定。发布清单逐文件记录 bytes、SHA256、Git blob 和来源；私有 provider 生命周期、endpoint、session、lease、nonce 不进入 Git。此发布不新增科学运行，也不覆盖其他已更新的 canonical 模型依赖。
