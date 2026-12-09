# 更低成本的一侧候选更新检验

本实现保留同一真实 proper kernel 风险及四粒子成对生成，只把统计决策从 repeated-look 区间改为预定 betting e-process。代码可以接实际 native evaluator；本目录目前只有精确组件和样本规划结果，没有启动新的神经候选资格实验。

主要文件：

- `betting.py`：冻结计划、single/mixture capital、逐块一侧检验、一次性 alpha slots、失败/资源上限时保留 incumbent。
- `proper_kernel.py`、`base_admission.py`：原 v1 的实际核区间、Proposal、fresh seeds、身份/stale 检查，按原字节复制。
- `COPIED_SOURCE.json`：复用来源与 SHA256。
- `PROOF_AND_LIMITS.zh-CN.md`：完整证明、样本成本与不能推广的结论。
- `EXACT_COMPONENT_RESULT.json`、`SAMPLE_BUDGET.json`：已实际完成的零神经精确复算。

## 实际接入

沿用 v1 README 中返回 `PairedBlock` 的 evaluator，并选择一种预登记方法：

```python
from fractions import Fraction as F
from betting import BettingPlan, run_betting_gate
from base_admission import Proposal, verify_current_incumbent
from proper_kernel import parent_native_kernel

plan = BettingPlan(
    family_alpha=F(1, 100),
    minimum_improvement=F(0),
    bet_fractions=(F(1), F(1, 2), F(1, 4), F(1, 8), F(1, 16)),
    mixture_weights=(F(1, 5),) * 5,
    maximum_blocks=4096,
    maximum_candidates=32,
)
receipt = run_betting_gate(
    plan, frozen_proposal, actual_native_evaluate_block, parent_native_kernel,
    new_candidate_output_directory, one_retained_family_directory,
)
selected_digest = verify_current_incumbent(
    receipt, current_model_digest, current_population_digest, current_objective_digest
)
```

如果需要 single-max，事先把 `bet_fractions` 与 `mixture_weights` 都设为 `(F(1),)`。不能先看结果再从两种方法中挑先成功的一种、却不支付组合错误预算。

上面的 4096 是资源上限，不保证通过。每个新 block 都从冻结方案指定的同一输入 law 独立抽取，不能用按顺序遍历 15 个 mask 替代 IID。callback 必须实际交付两臂各四条完整路径，核实相同公开输入、候选参数、目标和人口身份，并保留原始媒体与目标证据。

用真正的模型/optimizer 副本提出候选，gate 自身不写 live model。失败、不确定、zero capital 或当前 incumbent 已改变时，保留当前参数。后续采用仍服从现有模型版本、数据与证据契约。

## 复算

```bash
python -B verify_betting.py NEW_EXACT_COMPONENT_RESULT.json
python -B sample_budget.py NEW_SAMPLE_BUDGET.json
```

常值观测 D=−0.01 的 single-max 规划从旧 EB 的 23,802 blocks 降到 2,426；它仍需 19,408 条物理路径，并不是只用 16 次重复证明改善。这是有效界更紧带来的规划节省，尚不是实际训练端点上测得的预算节省或质量收益。
