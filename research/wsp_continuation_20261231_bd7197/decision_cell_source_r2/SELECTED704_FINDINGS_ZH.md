# Selected704：保存报告解释与下一目标

## 结论范围

这次执行闭合了一个此前缺失的环节：固定 F32 字段已经由原 NumPy `C.score` 真正消费，完整产生 704 个新分数。它没有证明新字段在跨来源样本上普遍更好，更没有评价 Pocket 的 ACT/ESCALATE 或经济 NDU。

本稿只读取已有 RESULT 的计数、分组、成对比较和持久化描述符；没有重新评分、读取原始预测行来复算指标、调用模型/solver/RNG，也没有另作显著性检验。外层成功状态来自 Root 留存的原 H 回复，不是本子任务的新 H 查询。下面的“为什么”区分已证实机制和仍待检验的解释。

## 原件与固定身份

- 原科学 job：`1a2d5d51260-2493-11c0`；Root 报告 succeeded / exit 0 / complete / durable / terminal confirmed。
- 原 RESULT：77,528 B，SHA256 `1e55eb2d56782e0060ac176c12719406a8c2d0c383820f8d25c0a52b0a8805b5`。
- 精确原文单件 Library：`libfile_fde3_f-eefaade9b4088191a9126f0ed8c45f8b_8da960a3c0b48191a74898256d846263`，版本 0；文件名 `Selected704_Actual_RESULT.private.json`。这是 RESULT 单件保全，不冒称整个科学运行归档。
- 固定 selected：384 B，SHA256 `7bf6f2e60462b968fec60f287e8fa0006353f5cf2fa8647264ea6d676afc588b`。
- 科学 source freeze：`7c3691bebaaa9251e1c83357b802949e543a3c096b74968a951eb76e45696798`。
- `C.score` 原字来源：private-ci blob `81c9e37872b6c35c30c14aeee74765163efffb63`；SHA256 `c622d4a235d88cbe28d86366063076ec5183e4ad1d126eccfd74b9c8a48129a0`。
- 评分语义：F32 两行字段转 F64，与 48 维 F64 特征作两行点积；返回 row1 减 row0。有限 score > 0 判 +1，否则判 −1。没有定义概率校准。

固定输入由 384 条原 TRAIN 与 64 条已暴露流的 5 个设计组成。64 流是 32 个独立镜像 seed 对，每族 16 对，不能按 64 个独立样本处理；新盲测数为 0。两个 IID 次要设计上相同的一对改善不能算成两次独立发现。

## 实际质量

### 原 TRAIN

| 分组 | Parent | Current | Mixed-sign | Selected |
|---|---:|---:|---:|---:|
| 全部 384 | 324 | 346 | 348 | 348 |
| 受保护 354 | 324 | 332 | 332 | 332 |
| 未保护 30 | 0 | 14 | 16 | 16 |
| 保护角色：correct_static_old_sign，90 | 90 | 90 | 90 | 90 |
| 保护角色：dynamic_old_sign，256 | 234 | 234 | 234 | 234 |
| 保护角色：selected_static_truth，8 | 0 | 8 | 8 | 8 |

Selected 对 current 修复 2 行、退化 0 行，全部位于未保护的 30 条 TRAIN。对 mixed-sign 总正确数打平，但动作并不相同：2 次修复与 2 次退化相抵。对 parent 多 24 条正确不能全部归功于本次 selected 编辑，因为 current 已经完成其中 22 条。

354 个动作保护检查全部通过，仍有 22 个原错误被保护。对满足这些最终动作保护条件的同域字段，正确数最多为 332 + 30 = 362；这是上界，不是可达性证明。Selected 的 348 不是分类正确率的全域最优证明。

### 已暴露流

下表全部是每族 32 条依赖流的正确数；每族只有 16 个独立 seed 对。

| 族 | 设计 | Parent | Current | Mixed-sign | Selected |
|---|---|---:|---:|---:|---:|
| High-hazard | ORIGINAL_JOINT（primary） | 24 | 22 | 24 | 22 |
| High-hazard | ORIGINAL_INDEPENDENT | 24 | 26 | 22 | 26 |
| High-hazard | GAUSSIAN_MARGINAL_ONLY | 24 | 26 | 16 | 26 |
| High-hazard | GAUSSIAN_INDEPENDENT | 24 | 26 | 14 | 26 |
| High-hazard | GAUSSIAN_JOINT_PUSHFORWARD | 24 | 26 | 22 | 26 |
| IID | ORIGINAL_JOINT（primary） | 20 | 22 | 22 | 22 |
| IID | ORIGINAL_INDEPENDENT | 20 | 22 | 20 | 22 |
| IID | GAUSSIAN_MARGINAL_ONLY | 20 | 22 | 20 | 22 |
| IID | GAUSSIAN_INDEPENDENT | 20 | 20 | 20 | 22 |
| IID | GAUSSIAN_JOINT_PUSHFORWARD | 20 | 20 | 20 | 22 |

两族 ORIGINAL_JOINT 上 selected 与 current 均为零动作变化。High-hazard 的全部五设计也都与 current 零动作变化。IID 的 GAUSSIAN_INDEPENDENT 和 GAUSSIAN_JOINT_PUSHFORWARD 各修复两个镜像成员，保存的 pair_delta 向量均只有第 13 个位置为 +2（分母 2）；这两个设计使用同一 seed 对，不能视作重复独立证据。

Primary 在 high-hazard 上，selected 比 parent 和 mixed-sign 各少 2 条正确；该阴性结果必须保留。其他设计的描述性优势不替换预声明 primary。报告未计算置信区间、未作显著性声明，也不允许依据这批已暴露数据再选设计、阈值或权重。

## 为什么更精确地优化 12 维平方代理仍可能不改变跨来源动作

1. **最优化的量不是最终动作正确率。** 已有 gap 结果约束的是原 384 TRAIN 上固定正则化平方目标在原 379 约束域中的最优性误差。本次没有重算该 gap。这个误差很小只说明继续优化同一目标的余量很小；它不约束新来源风险，不保证 0–1 最优，也不约束 NDU。
2. **动作阈值是离散的。** 分数和 margin 可以改变而符号不变；本次两族 primary 的零动作变化就是直接保存证据。将 raw score 的幅值变化称作 Brier、置信度或价值改善都不成立。
3. **保护域主动锁住一部分错误。** 这不是优化器不收敛；保留 old48、12 个非负 posterior 系数、原 parent 预算和 354 个动作约束就是本轮任务的定义。后续若改变保护规则，必须另立域，不应悄悄删掉错误约束。
4. **来源分布与表示的作用没有被同一个经验目标识别。** 拟合原 TRAIN 的 joint 特征，不自动等价于对另一滤波器的边际 lift 或 joint pushforward 有效。当前五设计表只能定位这种交互，不能从一次观察推出“joint 必需”或“joint 无效”。
5. **当前二元 Z 的 Bayes 决策只需其边际。** 全 joint 可以帮助未来预测、信息价值、停止和 reset；对只问当前 Z 的 0–1 决策，它不是必需信息。现有受限 head 未达到 Bayes 最优与 full joint 在该目标上的信息充分性是两件事。
6. **原 head 分数尚不是真实控制价值。** 本次明确 `ACT_or_ESCALATE_evaluated=false`、`financial_payoff_or_NDU_evaluated=false`。把这个 score 直接命名 Q 或 NDU 只是改名，不会补上完整收益链。

这些因素中，1–3 与本次源码/输出直接相符；来源因果归因、状态缺失是否决定性仍需要新的预声明比较。不能宣称已证明“所有 12 维权重都无跨来源收益”。

## 成本与完整性

实际 entered=returned=704；复用 2,112 个旧分数/回报；旧 1,920 次 parity 未重执行；新旧全分数 parity 也没有新增。共有 448 个唯一标签、704 个新回报、2,816 个新旧回报。384+64 条预测全部先封存，之后才语义解码标签。

原 RESULT 的阶段计时把评分循环与表写入/持久化一起记录：`fixed_original_C_score` 22.0116 s wall，但 0.021995 s CPU。TRAIN 预测表的 checkpoint publication 为 18.0122 s、table fsync 为 3.9602 s。它不是 22 秒纯点积时间，不能据此比较模型计算效率。全部四表都报告完整 fsync 前缀、无未封尾；这是内部报告字段，完整外层归档仍由 Root 保全链闭合。

本次只完成固定消费者诊断，不生成新候选，不采用到线上。后续目标见 `FULL_TRAJECTORY_VALUE_ROUTE_ZH.md`。
