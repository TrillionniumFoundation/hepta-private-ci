# 固定 full400 模型的联合风险约束有限政策恢复包

**导出、完整数学求解和实际 lazy 执行均通过恢复资格。** 118100 行候选表及选中政策重新得到与原首次回执相同的完整文件哈希。新导出器、部署接口和恢复 wrapper 使用自己的版本身份；没有将新的运行记录改写为丢失的原件。

先阅读 [`RESULTS_ZH.md`](RESULTS_ZH.md) 查看全部关键指标，再阅读 [`RECOVERY_SCOPE_ZH.md`](RECOVERY_SCOPE_ZH.md) 查看来源、约束和观察范围。历史回执摘要单独保存在 `ORIGINAL_EXECUTION_RECEIPTS.json`。

## 目录与复核

本目录与 `weighted_root_control_20261225`、`weighted_hcsn_integration_20261225` 必须保持同级。完整 ZIP 包含这三个目录、全部原模型、原 law、科学输入和结果。源码与每个阶段的 manifest 使用相对路径核对 SHA-256，源不符会拒绝执行。

| 阶段 | 源入口 | 冻结与输出 |
|---|---|---|
| 真实模型导出 | `export_model.py` | `EXPORT_SOURCE_MANIFEST.json`、`exports/recovery_v2/` |
| 118100 候选恢复 | `math_solver/recover_math.py`，调用三件逐字恢复的原数学源 | `math_solver/RECOVERY_SOURCE_MANIFEST.json`、`math_solver/results/recovery_v2/` |
| 实际部署资格 | `verify_execution.py` | `RUNTIME_SOURCE_MANIFEST.json`、`results/recovery_v2/` |

在完整包解压后，以下命令使用已封存的数学输入和所选政策，将另一执行写入新目录：

```bash
python verify_execution.py --output results/independent_reproduction
```

输出目录必须不存在。该复算不能覆盖本包的恢复资格，也不能被误记为第一次执行。导出与数学 wrapper 同样接受新的 `--output` 目录；其固定输入身份保持原样。使用 NumPy 2.3.5、Python 3.12.16 可匹配本恢复环境。

Git 的较小交付可以包含源、协议、数学资格、`RUNTIME_QUALIFICATION_SUMMARY.json` 和全部来源/结果 manifest。完整 `MODEL_EXPORT.json`、完整候选 CSV、Decimal context/subtree 记录、详细运行回执和 NPZ 保存在完整归档；摘要中的哈希允许核对相应原件。只有摘要不足以复算科学结果，应使用完整包。

## 有限模型的求解含义

每个模型有两个已知上下文，每个上下文有五个不同的非终端公开状态。三个 floor 顶点各有一个动作占 `14/16`、其余动作占 `1/16`。两个模型各自枚举 `243²` 个完整政策对，再显式纳入两个原完整政策，共 118100 个有身份的候选。没有混合不同模型的两个上下文，也没有按数值近似去重。

对当前节点，Emit 值为原联合终端 CE 减 3 单位费用。每个 refinement 动作先以自己的可见结果概率和父偏好求原 weighted implicit continuation，再减当前 18 单位费用；其后进行 actor action 的 eta=4 entropic 混合。根节点对两个 context 再作 entropic 混合并计 initial 1 单位。子节点已包含自己的费用，不能移出或重复扣除。

外部约束使用真正执行的路径概率 `π·p`，将每条路径的完整费用计入终端回报，再合并两个 context 的指数矩。它与递归 NDU 是两个不同量。baseline 永远是原 anchor 的完整政策；非 baseline 保持 `1e-12` 保守准入 guard。

Pareto pruning 只比较续值和外部指数矩：续值严格提高且指数矩严格降低才允许删点。原 implicit 核在声明区间单调，actor entropic 对各动作值单调；外部指数矩由正概率和正费用乘子传播。所以在固定物理树、无共享决策 DAG 时，子树的这类支配关系会保留到父节点。共享公开状态会耦合两个子树的政策，不能直接沿用独立树证明；本 solver 的严格树准入明确拒绝这种情况。

除 Pareto DP 外，三件原数学源还进行完整未剪枝枚举和两套独立 Decimal 90/120 位检查。完整候选、被删除点与支配见证、独立 context/subtree 值和每个 root 的可行标志都保留。该交叉核验确认本固定有限模型的数值选择，没有把普通高精度计算称作向外舍入证明。

## 实际部署边界

查表键仅由公开 masked observed64、generation、剩余预算和完整实际 state400 构成。采用精确 N=1 状态字节，没有量化或私有历史字段。未知键在已经付费的实际执行点拒绝，并保留支出。controller lookup 的一个单位是本 profile 的抽象 tariff；它不证明与原神经 actor 相同的硬件成本。

所选政策是两个 context 均偏向立即 Emit 的顶点，且该点的外部风险约束不活跃。这说明当前固定模型中的费用/效用取舍，并不证明非平凡反馈收益。有限神经 actor 的实际近似实现另在 `finite_actor_realization_20261225` 发布；本枚举没有把该新神经模型加入候选，也没有在看到结果后扩大本候选集。自然媒体、未见输入上的收益、真实反馈学习和连续时间收敛属于不同的后续问题。
