# 候选参数更新的成对风险准入

本目录已经实现确定性的 proper-kernel 区间计算、顺序 confidence gate、一次性 alpha slot、失败保留 incumbent 的调用接口，并给出完整数学条件。尚未对新的神经候选执行准入实验，也没有把它嵌入正在冻结的 raw/CV 训练比较。

## 文件

- `PROOF_AND_INTERFACE.zh-CN.md`：目标、独立性、成对 range、Hoeffding/empirical Bernstein、全程 alpha、数值区间、资源与限制。
- `proper_kernel.py`：以真实完整多模态交付和完整外部 Q 计算四粒子风险差；`parent_native_kernel` 连接现有已审 native kernel interval 实现。
- `admission.py`：冻结后产生新的随机 case、顺序检查、保留原模型、一次性候选序号和 stale comparison 检查。
- `verify.py` 与 `DETERMINISTIC_VERIFICATION_V2.json`：256 个耦合世界的精确无偏系数、16 个区间顶点、40 个精确 fixed-look coverage 例子、顺序停止和角色/序号/目标绑定检查。
- `sample_budget.py` 与 `SAMPLE_BUDGET.json`：明确支付候选数和 repeated looks 后的样本/物理路径预算。`DETERMINISTIC_VERIFICATION.json` 保留独立审查指出 objective binding 缺口前的首次组件结果，V2 是修复后的最终组件结果。

## 接入形式

下面是接入现有 native generation worker 的真实 API 形状。`evaluate_block` 是运行方必须提供的有来源校验的实际生成器，不是根据希望的结论返回一个数字的 score callback。

```python
from fractions import Fraction
from admission import GatePlan, Proposal, run_gate, verify_current_incumbent
from proper_kernel import PairedBlock, parent_native_kernel

plan = GatePlan(
    family_alpha=Fraction(1, 100),
    minimum_improvement=Fraction(0),
    method="empirical_bernstein",
    looks=(32, 64, 128, 256),
    maximum_candidates=8,
)
proposal = Proposal(
    candidate_index=next_unused_family_index,
    incumbent_model_sha256=incumbent_digest,
    candidate_model_sha256=candidate_digest,
    population_sha256=fit_qualification_population_digest,
    objective_sha256=registered_native_proper_objective_digest,
    proposer_history_sha256=history_digest,
)

def evaluate_block(case, directory):
    # This call runs only after the proposal and alpha slot have been written.
    # Freeze/checkpoint validation and population selection use existing owners.
    public, mask, input_receipt = draw_registered_qualification_input(case)
    old_outputs, old_receipts = deliver_four_complete_paths(
        frozen_incumbent, public, mask, case["particles"], directory / "incumbent"
    )
    new_outputs, new_receipts = deliver_four_complete_paths(
        frozen_candidate, public, mask, case["particles"], directory / "candidate"
    )
    targets, weights, target_receipt = read_complete_external_target_law(
        public, mask, old_receipts, new_receipts
    )
    verify_frozen_model_and_execution_identities()
    return PairedBlock(
        incumbent_students=tuple(old_outputs),
        candidate_students=tuple(new_outputs),
        targets=tuple(targets), target_weights=tuple(weights),
        incumbent_public_sha256=input_receipt["public_sha256"],
        candidate_public_sha256=input_receipt["public_sha256"],
        incumbent_model_sha256=incumbent_digest,
        candidate_model_sha256=candidate_digest,
        population_sha256=fit_qualification_population_digest,
        objective_sha256=registered_native_proper_objective_digest,
        role="fit_qualification",
        evidence={"input": input_receipt, "incumbent": old_receipts,
                  "candidate": new_receipts, "targets": target_receipt},
    )

receipt = run_gate(
    plan, proposal, evaluate_block, parent_native_kernel,
    output=new_candidate_run_directory,
    family_directory=one_retained_directory_for_the_whole_alpha_family,
)
selected_digest = verify_current_incumbent(
    receipt, current_incumbent_digest, current_population_digest, current_objective_digest
)
```

上述 256-block 示例是明确的资源上限，不是宣称足以证明微小改进。若所有检查都不确定，最终 selected digest 就是 incumbent。外部训练管理器只在有效 `admitted_improvement` 时采用事先冻结的完整 model/optimizer 候选副本；这个模块不会修改 live model。

输入 law 必须固定。若按 15 个 mask 做分层评价，不能把轮流不同 mask 的块误当成同分布样本直接套本 EB 实现。可在每一块中完整运行所有注册 strata 并按固定权重组合成一个独立块，另行登记相应 bounds 和工作量；或每块独立从注册 mask law 抽取一个 mask。当前 `run_gate` 的工作量字段只适用于每块一个输入、两臂各四路径的后者。

## 复算

```bash
python -B verify.py NEW_COMPONENT_RESULT.json
python -B sample_budget.py NEW_BUDGET_RESULT.json
```

这两条命令只做解析/有限精确计算，零 neural、零 optimizer；不能用它们的通过状态宣称实际候选已经改善。

## 新的实质限制

在示例 family alpha=0.01、32 个候选、每候选 10 个检查点下，要让 radius 小于已经观察到的 0.01 收益，零 paired sample variance 的保守 EB 仍需 23,802 块，即 190,416 条完整路径。paired variance 为 0.01 时需 34,656 块。与把所有不确定步骤都直接采用相比，这是真实统计支出；不能为了省成本删去该项或把 16 次重复称为足够。

同一目标下的有证据风险下降链，与能找到新改善步骤和全局神经最优是不同结论。这个实现处理前者，并如实保留后者未解决的状态。
