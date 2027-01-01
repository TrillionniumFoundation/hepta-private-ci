# Hepta WSP 实际权重研究与执行证据

当前结论见 [完整报告](WSP_CONTINUATION_REPORT_ZH.md) 和 [接受状态](CURRENT_EVIDENCE_STATUS.json)。原始源码、协议、失败和历史结果保持原身份。生产采用 **0**，真实下单 **0**，全部 blocker 尚未闭合。

## 已完成的实际工作

| 对象 | 实际工作 | 结果与边界 |
| --- | --- | --- |
| HCSN 重建 checkpoint | 10 臂直接编辑、bias、随机、两类 Adam 对照 | direct 10% MSE 降 66.888%，仍为静音的 1.5313 倍；没有候选通过静音门 |
| Pocket4 父子模型 | 85 行、170 次完整前向及固定 consumer 后处理 | raw 均 5/85；匹配后均 16/85，子 Brier 略差；没有权重质量增益 |
| Posterior 联合字段 | 354 约束、1,536 条面板、实际 HIA shadow | 10/12 质量门；两项 high-hazard 失败，全部恢复，未采用 |
| 有限 HMM 策略矩库 | V8 与正常 Colab CPU 各一次固定实验 | 1,446 个完整策略树 × 4 初始 law，Colab 5,784 次双矩读出，独立原包复核通过 |
| HIA Q29 双矩核 | 四个固定 law 的真实原生调用及独立保存输出复核 | 5,784 双矩读出、11,568 保存字精确相等；5784 整数根区间通过；仅固定域 |

[固定 consumer 的实际报告及独审](pocket4/fixed_consumer_v3/README_ZH.md) 区分子模型与父模型历史匹配比较器；父模型自己的 ACT profile 仍未知。85 行均为 ESCALATE，不代表金融 Call/Put。

[Q29 完整实际证据](moment_bank_hia_native_v1/actual_complete_v1/README_ZH.md) 保留原冻结、首次派发、外层终态和四个输出。旧云端 source 暂存与 retirement 仍 UNKNOWN；本地实际首次科学运行没有重放它，也不把它改写为成功。

[消费层容量与已有资格](pocket4/CAPACITY_AND_EXISTING_QUALIFICATION_ZH.md)新增目标限定的 Agent inspect：固定 profiles 下5类不能成为 PRICE argmax，Brier/NDU 仍需分别分析。原32行 A14/A15 已有完整 encoder 和六因子/Adam 回滚的有限资格；本轮只读复核原件。最新 Pocket 快照为等待成熟标签、0 running。

## 数学与上游研究

已补充实际 48 维电路、联合状态 (p,s,t) 的充分性边界、全局 NDU 的 W2 迁移、离散与连续 First-Passage 截断、Reset 计数和随机策略与组合收益的区别。[连续时间 r2](new_math_supplements/continuous_first_passage_v2/) 保留 r1 原缺口及拒绝审查，明确区分简单点过程与批量 Reset。

[主分支定域更新](read_only_main_increment_v2/LATEST_MAIN_SCOPED_REVIEW_ZH.md) 固定 main 997da698，逐字核对 56 份原文，更新 Gap22 有限实际资格。compare 300 文件截断，不能据此声称完整全仓审计。真实法则、物理费用、内容质量与全动态全局 gap 仍需闭合。

新增[条件矩 F32 可行性投影](new_math_supplements/f32_moment_projection_v1/)和[有符号组合交叉矩](new_math_supplements/signed_joint_moments_v2/)均已独立审查，明确各自支持域与误差界。新 C=1 HIA guard 尚未科学执行。最新原始论文与官方 REA 工具见[文献更新](literature_refresh_v2/LATEST_PRIMARY_AND_REA_ZH.md)。

## 提交与保存

- [Runtime PR #764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)：原生字段 shadow 与完整 Q29 实际，已推 23bc28d。
- [HeptaTrader PR #548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)：完整 170 次前向、固定 consumer 实际与独审，已推 b939d51。
- [本仓 PR #8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)：研究、证明、复现和聚合证据。

[完整清单](ARTIFACT_MANIFEST.json) 记录其余成员的字节数、SHA256 与 Git blob。Library 第 7 版私有证据包保存旧失败和原始逐行输出，25,098,494 字节、561 外层成员。public Git 仅含研究代码、合成实验与筛选后的聚合证据。

真实状态充分性、停止/Reset 与费用身份、真实 Call/Put/Continue、两个 high-hazard 门、固定 consumer 之外的目标可达性、预算约束真实权重编译、正式 HIA owner/并发/崩溃恢复仍需闭合。没有周期续研任务或用长实验时长代替研究；连续 20 小时目标尚未完成。
