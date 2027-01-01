# Hepta WSP 实际权重研究与执行证据

本目录的当前结论以 [完整报告](WSP_CONTINUATION_REPORT_ZH.md) 和 [接受状态](CURRENT_EVIDENCE_STATUS.json) 为准；原始源码、协议、失败和历史结果保持原身份。本轮已经得到真实结果，生产采用仍为 **0**，真实下单为 **0**，全部 blocker 尚未闭合。

## 已完成的实际工作

| 对象 | 实际工作 | 结果与边界 |
| --- | --- | --- |
| HCSN 重建 checkpoint | 10 臂直接编辑、bias、随机、两类 Adam 对照 | direct 10% MSE 降 66.888%，仍为静音的 1.5313 倍；没有候选通过静音门 |
| Pocket4 父子模型 | 固定 85 行，170 次完整前向，参数与 RNG 检查 | 双方均 5/85，答案变化 0；raw Brier/NLL 略降，固定 consumer 后处理另行核对 |
| Posterior 联合字段 | 354 约束、1,536 条面板、实际 HIA shadow | 10/12 质量门；两项 high-hazard 失败，全部恢复，未采用 |
| 有限 HMM 全局策略矩库 | V8 与正常 Colab CPU 各一次固定实验 | 1,446 个完整策略树 × 4 初始 law，Colab 5,784 次双矩读出，独立原包复核通过 |
| HIA Q29 双矩核 | 原 F32 解码、整数读出、NDU 区间选择器完成编译冻结 | 源码传输 launch_unknown，原生科学执行 0，不能据编译声称成功 |

## 研究结果

已补充实际 48 维电路布局、联合状态 (p,s,t) 的充分性边界、全局 NDU 的 W2 误差迁移、First-Passage 截断/Reset 条件及随机策略与组合风险的区别。这些证明分别声明了信息、目标、成本、策略类和可实现性；有限已知 HMM 的全局最优没有冒充真实市场的未知最优。

新 HIA shadow 的原始结果与独立审查见 [Runtime PR #764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)。Pocket4 身份、170 次前向和不含逐行行情的聚合诊断见 [HeptaTrader PR #548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)。本仓研究提交见 [PR #8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)。

## 下一步的具体缺口

真实状态充分性、First-Passage/Reset 消费及尾部、真实 Call/Put/Continue 的收益/费用身份、两项 high-hazard 失败、完整固定校准、受预算约束的真实参数编译、正式 HIA owner/并发/崩溃恢复仍需闭合。旧 installed v9 UNKNOWN 和 v5 严格协议失败保留，后续成功不回填旧状态。

[完整清单](ARTIFACT_MANIFEST.json)为每个成员记录字节数、SHA-256 与 Git blob 身份，并排除清单自身哈希。Library 第 6 版证据包保存旧失败及私有逐行输出；public Git 仅含研究代码、合成实验与经筛选聚合证据。没有周期续研任务，也没有以长时间计算代替持续研究。
