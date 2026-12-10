# 原生接线、训练资格与尚待确认的任务收益

本增量整理于 2026-12-09 15:26 EST 后（20:26 UTC 后）。这是持续工作的中间记录；[19:20 UTC 快照](PROGRESS_1920UTC.zh-CN.md)保持原样。

**原 12 个 PRED1 模型通过冻结核验器的 36,452 项检查，确认实验尚未执行，任务效用仍未知。** 原 campaign 因取件超时失败，后续完整回收和训练核验不改变这个历史状态。[完整压缩报告](pred1-training-review-v1/TRAINING_INDEPENDENT_REVIEW.json.gz)、[逐类摘要](pred1-training-review-v1/TRAINING_REVIEW_SUMMARY.json)、[根独立复核](pred1-training-review-v1/ROOT_TRAINING_COMPLETE_REVIEW.v1.json)。

## 1. 原生工程进展

| 路径 | 实际结果 | 保留边界 |
|---|---|---|
| A：Neuron 历史输入 | 候选 7/7、完整包 468/468 | 历史统计正确不等于策略梯度正确 |
| B1a：原 committed input | 同树实际 CLI 构建后，原三个缺 executable 目标 3/3 | 原完整包仍为 412P/3F；不是新完整包 |
| B2a：规范 prefix/suffix | 基线 5/5、候选 10/10、完整 Intelligence 92/92 | 新数值影响选择的 B2b 另验 |
| B3A：真实 ledger | 窄门 4/4、完整包 175/175，另有原忽略项 | 不代替运行时 writer/currentness 接线 |
| 动态 NDU/Neuron 作用域 | 基线 5/5；首次候选编译错误；只修 import 后 8/8 | 326 项被过滤；完整 Agentd 另排队 |
| signed mutation 组合 | 完整包 136/136，限定 fix 与最终 fmt 均退出 0 | 属于精确 `3ade…` 组合，不迁移为主线通过 |

B1a 新 JUnit UUID 为 `137c0d5c-9f3a-4ae0-953f-24b16ff0a6f7`。同树 CLI 为 1,447,086,488 字节，SHA-256 `8ee9818298d4436b3c661c0113c7e01843aed7a8100e3053012e994ef3717674`；Cargo package/target/source、完整二进制和独占副本均已核验。该原生树不包含另行发布的 Python CI 修复。[原件清单](checkpoint-v2/manifests/native-b1a-input.json)、[根复核](checkpoint-v2/readable/b1a-cli-prerequisite-results-v1/ROOT_COMPLETE_REVIEW.v1.json)。

动态 V1 缺失 `pretty_assertions` import，不是业务断言失败。V2 只改标准库 import，没有修改依赖或断言；56 原件、XML、四源码及 13 封存输入已独立核对。[清单](checkpoint-v2/manifests/native-dynamic-scope.json)、[根复核](checkpoint-v2/readable/dynamic-scope-native-results-v2/ROOT_COMPLETE_REVIEW.v1.json)。

signed 收尾 24 原件已核验。`fix` 121.178 秒且源码不变，`fmt` 0.372 秒只对两个文件产生六处换行/尾逗号差分。最终 16 源码重建后与原生 SHA 相符，格式后未重跑行为测试。主线四文件移植必须另验。[根收尾复核](checkpoint-v2/readable/delivery-plan-v1/ROOT_FINALIZATION_REVIEW.v1.json)、[差分](checkpoint-v2/readable/postfmt-static-review-v1/FMT_ONLY.diff)、[全部执行原件](checkpoint-v2/manifests/signed-execution.json)。

## 2. 尚未闭合的接线和时间问题

B3B 绑定原 learning writer Arc、真实 NDU/Neuron 作用域、当前时钟与 verifier。首次准备 UNKNOWN 保留；官方未来启动 fence 后的服务、目录和 cgroup 缺失观察不证明历史零执行。独立新 prepare 成功后，四项行为门之前发现磁盘仅约 1.45 GB 空闲，共享 Cargo target 约 43.29 GB。正在核对可重建旧缓存，保留源码、原件和独占 CLI；没有把资源不足记作业务失败。[计划与历史](checkpoint-v2/manifests/native-pending-plans.json)。

B2b 的 13 文件候选及执行器已完整审阅。实际 Neural 输出形成完整双候选分布后才消费一次 draw，新 Q 同时进入原 Intuition 和独立 Evaluation，并绑定原 PRED 来源。原生验证仍待前一共享 target 释放。

两项开放点不能隐藏：读出系数和实现尚未完整绑定 `policy_digest`；独立 Evaluation 不证明 Bounded/capture/reservation。现 selected-software-policy Bounded 入口只接受确定性、唯一非 veto 胜者及原 PRED 对应 utility。随机策略需要匹配的新 typed 资格和测试，不能放松旧检查来接通。

原 dense handoff 曾超过 2 秒 currentness 门。加入诊断的原三场景本轮通过，但完整现场和原因仍在分析，单次通过不关闭旧失败。不同诊断模块的 monotonic 原点不能直接对齐；解锁发生在释放前/后记录之间，日志和内存压力的扰动也必须保留。

## 3. PRED1 原件、资格与费用

原训练只提交一次，Kaggle kernel `150847586`、version `1`。三种公开 seed（41、67、89）乘 N4/W8/C8/DE8 共 12 个模型，未重选。383 payload 加 manifest 共 384 文件、21,005,912 字节；原逐文件下载超过固定 180 秒子调用期限，按规则停止。后来一次同身份完整取件成功，再由原标准 router 验证完整缓存。provider 的 384 项显示 size 冲突及名称歧义警告保留；依据固定 session/version、原 manifest、实际 HTTP 长度和完整 SHA 核验。[失败及回收原件](checkpoint-v2/manifests/pred1-original-failure.json)。

原 collector 解开 361 成员、14,334,012 字节。训练 verifier 完整报告 4,075,304 字节，SHA-256 `44753be25d55ca3e505d730034c9480b9b19653bd5a0cf08034dfb585ccc1728`，无损 gzip 39,195 字节。根逐项重数 36,452 个通过项、分组数量和 12 模型身份。资格包括 D/E 映射、72 组 logits 与 72 组 state 克隆检查、2,880 次 fit 意图/返回及逻辑费用；没有重放 forward、import simulator 或生成新数据。该结果核查保存的执行证据，不是任意不可信机器的执行证明。[完整原件](pred1-training-review-v1/originals.tar.gz)、[清单](pred1-training-review-v1/MANIFEST.json)。

| 实际过程 | 完整子进程 CPU | 完整子进程 wall |
|---|---:|---:|
| 原 Kaggle source train | 29.531899001 s | 50.580037868 s |
| 同身份完整取件 | 3.412951 s | 491.425338338 s |
| 标准 router rebind | 0.827508 s | 11.636812555 s |
| 冻结 collector | 0.156073 s | 0.926879217 s |
| 训练 verifier 外层 | 0.610026 s | 0.744382979 s |

嵌套 span 不重复相加；wall 不直接相加为全机延迟。失败取件、inspect、环境准备和 observer 费用也未归零。原预算和 campaign 失败状态不重置；补充确认须在揭示原种子前独立冻结费用及规则。

运输修订保留原 v3 payload/core、12 模型、协议、原未揭示 seal、4096 条确认历史和三比较门槛，仅改变独立登记的外层归档布局。运输工程有 10 项真实文件系统退出场景、8 项目录布局和 7 项字节/AST 组合检查，未执行确认。[运输原件](checkpoint-v2/manifests/pred1-transport-v4.json)。

## 4. 对研究方向的判断及归档范围

建议仍为共同 Cell 合同、两类初始可训练模板、七个职责。新增证据支持重整输入、owner、期限、动态作用域与 ledger，不证明持续净收益的 RSI。行为来源、反馈归属、更新目标语义和未见任务收益要分别验证。[精确局部信用分析](../followup-local-credit-20261209/ANALYSIS.zh-CN.md)、[最新神经科学机制](../followup-local-credit-20261209/LATEST_MECHANISM_DECISIONS.zh-CN.md)、[最新 RSI 研究](../followup-rsi-december-20261209/RESEARCH_UPDATE.zh-CN.md)、[七职责计划](../SEVEN_CELL_DEVELOPMENT.zh-CN.md)。

checkpoint 含 13 组、1,646 原成员、22,492,931 原字节，归档 4,879,765 字节；全部成员解压核 SHA，分片顺序和整包 SHA 见 manifest。监督器 53,695,153 字节完整内容包及 PRED1 全部原数组仍留原 Rog/工作区，本增量保存其清单、复核及完整训练报告。当时正在写入的 B3B/timing 结果未作为完成项封存。[范围与排除项](checkpoint-v2/CURATION.json)。

重新读取 main 仍为 `7b19b2269f57776d464d0f5364dd601a2765ba2b`。[PR #8307](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8307)三条 CI 仍排队；[审计 PR #8293](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8293)继续追加，未合并。本增量尚未达到要求的 20 小时，没有每小时续研任务或人为拉长实验；后续推导、实现和实验继续。
