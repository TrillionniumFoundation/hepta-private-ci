# 隐藏表示费用通道：完整保存结果诊断

主报告：`Hepta_Hidden_Alias_Cost_Channel_Diagnosis_20261221_0b80_ZH.md`。

本包保留分析所需的 30 个原输入、冻结协议与脚本、首次真实执行结果及回执、独立只读审阅。六组、13 成员、8 对的输入只在累计费用坐标不同；该坐标的隐藏权重全为零。所有组不可避免的最小最坏局部 teacher regret 均不超过 2^-54，因此不能据此认定主要收益瓶颈。原完整 152 MB 上游包已单独保存于 Library，本包无需重复包含它即可复核这一次分析。

`run_v1/` 和 `EXECUTE_ONCE.json` 是原事件，禁止在原目录覆盖重跑。复现应在新的隔离目录仅复制代码、PROTOCOL.zh.md、PREPARED_INPUTS.json、FROZEN_EVENT.json 与 inputs/，使用独立的新执行账本；新执行的结果应明确与这里的原事件区分。

`peer_review/` 是只读复核。完整模型、隐藏重构、输出头、Bellman DP、拟合与新任务环境均为 0；13 次 public43 和 384 个精确权重差分线性形式已计入成本。
