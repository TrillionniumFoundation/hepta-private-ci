# task_edit：有限 F32 与转换前实数合同的最小后继

## 固定父与原发现

父提交：`70f93f43c4935dae9f8cd9477c18f974f9a02642`。
独立审计：`753100df25a6cf6e9cf1ac39cd3ddbba9859f3e4` 下
`research/decentralized_cell_continual_20261229_b949/audits/main70f_hcsn_20261230/INDEPENDENT_HCSN_AUDIT_ZH.md`。
原两个生产源：
model.py blob `f63d119e01a013e5ccc1db40a2bc39ee0de0bb77`；
editing.py blob `bb3991c994b8518ba04f5b30341dd4db05e3c8bd`。

本次只有两类合同问题：有限 float64 可能在 F32 materialization 后变成 infinity；部分入口会先将 complex 数组转为实数、再执行下游逻辑，丢失虚部。此前注册任务生成器只提供有限实数，审计没有证明原 5 个机械控制/58 次 core calls 已受影响。原结果均保留。

## 生产差量：两文件、六个局部门、12 新增行

- `frozen_field` 在真实 immutable F32 转换后复验有限性，位于返回和归档前。
- `score` 对 field/design 做 complex 前验。
- `field_hash` 在 materialization/摘要前拒绝 complex，避免直接调用这一 helper 越过实数边界。
- `fit_candidates` 在 design/labels 的 float64 转换前拒绝 complex。
- `exact_stored_rank_witness` 在 dyadic 矩阵转换前拒绝 complex。
- `retention_geometry` 在 SVD 之前拒绝 complex，避免 wrapper 先做无效分解、最后才经 rank witness 拒绝。

所有原语句及其相对顺序保留。没有修改四候选、训练 RMS、目标、正则、校准门、heldout 生成、原 source dependencies、已有 test_protocol 或 PRE_RUN_CHECK。静态文本检查确认只有12新增行；AST移除六个新增门后与原文件结构完全相同，三份Python语法均可解析、测试名恰八项。这是静态来源/语法核验，不是已执行的数值等价或控制通过证明。

## 八个定向零拟合控制（源码已准备，未执行）

新独立文件为 `tools/hcsn/task_edit_20261230_r2/test_input_contract.py`。

1. 中心化 float64 \(\pm10^{100}\) 在 F32 后必须拒绝，不能返回 field 或调用 archive writer。
2. 最大有限 F32 的边界值仍可保存、不可变、与调用者数组解耦，并按完整 binding 冷解码为相同字节。
3. score 对 complex64/complex128 field/design（包括 complex dtype 的零虚部）在转换前拒绝，不能产生丢虚部警告。
4. field hash 的 complex 输入在转换前拒绝。
5. 两行合法形状的 training fixture，仅将 design 或 label 改成 complex，必须在任何拟合 primitive 前拒绝。
6. 秩 witness 对含虚部的矩阵拒绝。
7. protected wrapper 在 SVD 之前拒绝 complex。
8. 有限实数 score 的独立标量预期与 3×3 精确整数消元 witness 保持。

每个测试都用 `unittest.mock` 将实际 `CLOCK.load_cells`、`Stem.step`、`ObservationBank`、leaf/merge/transport/ridge_recover/objective、SVD 设为禁止调用，并在 tearDown 核 0 次调用。这些 mock 用来**拒绝计算**，不供应替代模型/隐藏特征/拟合结果。有效正例只涉及小数组、F32 编解码、直接 score 和整数消元，不跑拟合。overflow 负控只在测试范围抑制预期转换 overflow warning，仍要求实际 ValueError；complex 控制要求完全没有转换警告。

## 执行状态与界限

本提交先冻结源码、补丁、执行意图和静态逐行检查。源码准备期间执行器曾 offline；本提交按冻结意图**尚未运行这八项、未 import 新模块、未模型 forward、未 QR/ridge/SVD、未执行原 5 项机械前检或完整 science qualification**，也没有启动 CI。八项是计划数量。

正常候选命令见 EXECUTION_INTENT.json；待根指定执行环境/时机后，只能针对这个新的固定源执行，并保留实际 stdout/stderr/退出码、源前后身份与任何失败。不能把本次前验修复改写成原科学任务通过，也不能据它改变原 task_edit 0 个注册面板 seed 的历史状态。

没有新依赖、Rust、owner、权限或训练质量变更。仓库 formatter 未在 offline 环境执行；后续同源格式门由根协调，不借任何历史运行宣称完成。
