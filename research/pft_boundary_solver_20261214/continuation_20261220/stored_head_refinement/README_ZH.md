# 新注册：存储头的连续保护误差纠偏

原 `case_03_margin_qp` 已生成全部 33 token，但 16 行保护的最大 logit 漂移 `1.1444091796875e-5` 超过原 `1e-5` 门。**原候选、原源码、原冻结和原失败结果均不修改。** 本目录是在看到该失败后单独注册的新修复实验，修复后的表现不能追溯计入原 QP 成功率。

## 文件和状态

| 文件 | 内容 |
|---|---|
| `INPUTS.json` | 原失败候选、结果、共享输入的文件及数组摘要 |
| `PROTOCOL.json` | 四次尝试、单位步长、固定 SVD 阈值、布局、停止与实际验收规则 |
| `THEORY_ZH.md` | 最小范数连续纠偏、F32 误差递推、能量和原 QP 约束的变化 |
| `refinement.py` | 无 torch 的连续纠偏、F32 存储和完整词表指标 |
| `run_model_experiment.py` | 冻结后执行实际完整头，提交选定候选，再独立验证完整模型 |
| `check_stored_head_refinement.py` | 小型合成数组、独立原坐标 KKT、停机及流式指标检查 |

准备阶段没有加载实际 checkpoint、执行实际存储头或执行实际模型。合成检查的实际头/模型调用数为零，不能据此称原失败已经修好。

## 固定流程

从 pinned safetensors 取完整父输出头并转换为 F32。读入原 NPZ 的 16×128 F32 保护特征，重建 `[:, -1, :]` 非连续视图，调用完整 50304 行 Torch linear。不能只计算 28 个可写 token，因为缩小头会改变 GEMM 的浮点行为。

对完整读出的可写误差 E，计算 `delta_U=-P†E`，再以 `RN32(RN64(current+delta_U.T))` 更新原 28 行。最多四次尝试，只依据原 16 行保护门停止。舍入不变、状态重复或数值秩不足都有明确失败状态；不声称必然收缩，不从历史迭代中选择最优。连续更新、有效存储更新、能量、P 残差及完整观察均保留。

选定行先写入 `selected_candidate.npz`，再写其摘要至 `SELECTION_COMMITTED.json`。释放独立头阶段的大权重副本后，才加载完整模型：核对真实 P、布局与完整 logits 等价性，复测原失败候选，再测固定新候选。新候选必须实际 greedy 生成全部 33 token，每一步 margin 至少为 0.5，并通过原 16 行保护门。64 行保留仅作事后观察，不反馈给选择或纠偏。

指标按最多 16 行分块；每行仍对完整词表归一化和求和，避免展开整个 64 行面板的多份 F64 完整矩阵。每次安装及最外层异常收尾都恢复完整父头，并核对全部参数和 named buffers。

## 如何解释结果

`HEAD_REFINEMENT.json` 是独立存储头的结果。`RESULTS.json.full_model_validation` 才包含完整模型验收，并分开给出 helper 等价、原失败复现、实际目标/保护通过及最终修复确认。形状和 stride 相同仍只是执行等价假设，不能以 helper 通过代替模型通过。

纠偏可能增加实数 P 残差和参数能量。新候选不沿用原 QP 最优性结论，也不声称仍是原精确线性约束的最优解。`P_RESIDUALS.npz`、原 F64 提议能量、原 F32 能量和最终 F32 能量明确保留这些变化。

最终源码经审阅和冻结后，可先运行不加载 torch 或模型的检查：

```sh
/workspace/scratch/4864fb75520e/.venv-pft/bin/python run_model_experiment.py \
  --model /workspace/scratch/4864fb75520e/model_cache/pythia-14m \
  --check-only
```

主任务发布冻结源码后，再用 `execute_registered.py` 执行一次，传入相同 checkpoint、新输出目录和实际发布 commit。当前准备任务没有执行这一步。
