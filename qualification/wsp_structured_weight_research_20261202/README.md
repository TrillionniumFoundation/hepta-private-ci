# Structured Weight-Space Programming — 2026-12-02

本目录承接真实 pocket4 Laya checkpoint、cce6/fit11 Hepta Neuron 有限任务图和公开 WeightCode 模型的研究。三者的参数身份、任务和证据范围分别绑定，不能互相替代。

当前提交先保全新增数学推导和实际环境故障的恢复账本。实验原件、复核、后续恢复执行和完整研究报告将以明确身份继续追加；本目录不是全部 blocker 已关闭的声明。

- [固定递归 NDU 的安全权重程序与最优性边界](THEOREM_MONOTONE_NDU_WEIGHT_PROGRAMS_ZH.md)：将共同价值 floor 与线性读出约束连接起来，证明有限 DAG 单调算子的适用条件；区分最小范数分支、全局目标和未来泛化。
- [临时执行环境故障与恢复规则](RECOVERY_LEDGER_ZH.md)：列出已逐字恢复的原输入，记录未持久化候选的实际限制，禁止用新计算冒充旧证据。

本轮已经推送的原生改动为 [hepta-runtime PR285](https://github.com/TrillionniumFoundation/hepta-runtime/pull/285)，commit `5d00635a7e2ebac7b840bd242adaf6ea1180f499`：按第一层完整参数字相等复用同一次事务的隐藏前向；两条 head、动作和完整价值 gate 仍保留。原 20 次实际事务证据在持久目录，完整回复的数值与原实现一致；源码、测试和事务回滚证据可在该 PR 查阅。该 PR 不构成真实市场收益、当前生产连接器已暴露新接口或一般神经电路全局最优的声明。

所有新候选均属于研究。固定的前件、目标、状态与数值合同，完整参数保护，价值与保留任务检查，以及失败回滚，是权重程序的组成部分。不能因代理损失改善、解析算子正确或作者论文结果而自动采用模型。
