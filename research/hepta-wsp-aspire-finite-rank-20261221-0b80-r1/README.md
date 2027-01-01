# ASPIRE 闭式接口映射与固定门的精确秩诊断

本目录包含2026-12-21的论文/官方源码可用性核验、Hepta有限状态保护空间推导，以及一项保存响应诊断。它没有新模型前向、梯度训练、价值DP或新增权重。

## 已完成结果

固定原86字ReLU方向，只调整一个WAIT输出系数；保护`old33_00_old_00`全部368个状态的Q读出，目标为`exposed128_iid_00`的11、14、17、20。保护集中9个响应为正，4个目标响应也均为正。精确一列秩为：

`rank(Phi_C)=1, rank(Phi_T)=1, rank([Phi_C;Phi_T])=1, dim ker(Phi_C)=0, k_eff=0`。

因此在固定门、指定Q读出完全保持的合同下，只能选择零输出修正。原算子允许的非零alpha为2^k、k>=0；保存的alpha=1已使一个保护Q字严格增大，单调有限乘加保证更大合法alpha也不能恢复此字。

**这不是动作保护或整个模型族不可能修复的结论。** 对9个保护正响应逐项核对：WAIT均合法，父动作本来也是WAIT，因此Q漂移没有造成该子集的动作退化。改变门方向、增加独立响应或使用有限漂移合同仍属不同问题。

## 文件

- `ASPIRE_Hepta_Finite_Protection_and_Reachable_Rank_ZH.md`：完整定义、推导、精度边界、根暴露/NDU关系和HIA接口映射。
- `ASPIRE_Source_Status_20261221.json`：官方tree核验；当前仓库只有项目页和媒体，没有公开可执行G-Schur实现。
- `diagnose_saved_gate.py`：本次执行的原脚本，保留执行时源码以便审计；Python3.12标准库。
- `onegate_saved_diagnostic/PROTOCOL.json`：精确保护/目标范围、父checkpoint和输入hash、数据已曝光性质。
- `onegate_saved_diagnostic/RESULT.json`：精确秩、原u64/hex/有理数witness、成本及结论边界。
- `onegate_saved_diagnostic/WITNESS_ACTION_CONTEXT.json`：补充的掩码和父动作上下文。

主诊断0.104553 CPU秒、0.104632 wall秒，峰值RSS17,292 KiB。它检查保存数组，不重新运行门；没有把基础线性代数或作者程序称为本轮Agent新发现。

## 复现

需恢复原`residual_all177`资格目录及其`PROTOCOL.json`/输入输出清单引用的已绑定资产。模型和大数组没有重复提交；仅本目录不足以重建这些私有输入。使用全新的输出目录：

```bash
python diagnose_saved_gate.py \
  --qualification /path/to/residual_all177 \
  --parameters /path/to/residual_parameters.f64le \
  --out /tmp/onegate-rank-new-run
```

完整Q读出合同必须保留。若改为仅保护合法动作，需用原掩码与tie规则建立不等式，再验证候选的完整价值；不可继续套用零空间结论。

## 来源

[ASPIRE论文](https://arxiv.org/html/2612.29914v1)、[官方项目页](https://nju3dv-humanoidgroup.github.io/ASPIRE/)、[核验的官方tree](https://github.com/NJU3DV-HumanoidGroup/ASPIRE/tree/c9a1ca50a6ac16796e4503f48a6d6ab2a266f78f)。仅采用严格固定响应的闭式子集；原论文还包含数值迭代、梯度与蒸馏，不能统称无梯度结果。
