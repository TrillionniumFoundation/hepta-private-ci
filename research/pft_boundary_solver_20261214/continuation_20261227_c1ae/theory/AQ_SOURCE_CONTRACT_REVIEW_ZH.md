# AQ 原始输入合同、已有标签目标与同预算步的查重审查

日期：2026-12-27（America/New_York）。范围：静态审读已固定的 study、AE/AQ、task-tail、matched-readout 源码与相关理论。未运行模型、softmax、梯度、候选、谱分解或科学实验；未打开、下载或哈希任何 validation 数据文件。这里没有宣称全仓逐行审计。

## 1. 直接结论

原 AQ 构造只使用 64 行训练 hidden 的未中心化二阶矩，**不使用这 64 行的训练标签或训练 logits**。它求固定 8 个目标端点、32 个有限保护 hidden 下的二次风险最小头。训练平方 logit 风险改善本身不提供训练或新文章 NLL 下降方向。

在本次具体读取的 AE/AQ、mean/tail CE solver、matched-readout SVD/L-BFGS 及有关理论中，没有发现“以实际 AQ 为起点、联合保留 40 个锚点、以 AQ 现有可行分量范数为球半径、做一次 CE 球投影梯度”的完全相同候选。这是有限来源内的查重结果，不是新算法的优先权证明；保护零空间、smooth CE、投影梯度和球投影均应按既有方法解释。

32 行保护数组必须使用 **AQ/AE 自己保存的字节**。旧 study/typed-feature 缓存虽同形、选择语义相同，字节已经不同，不能替代原 AQ 锚点。

## 2. 精确原始合同

冻结来源为 [AQ 源目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/covariance_head_fixed_endpoint_v1)。原协议 SHA256 为 ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50。本地恢复的 build_candidate、metric_core、boundary_core、prior_run_boundary、data_model 五源逐项摘要仍匹配该协议。详细身份见 [AQ_SOURCE_CONTRACT_INDEX.json](AQ_SOURCE_CONTRACT_INDEX.json)。

| 对象 | 原始数据流与约束 |
|---|---|
| 训练 hidden | build_candidate.run 从原 OBSERVATIONS 仅复制 train_hidden/train_task；要求 F32 [64,128]、恰好 32 个任务，每任务两行。 |
| 训练标签与 logits | 原 study 的 OBSERVATIONS 保存 train_y，FIT_INPUTS 保存 train_y/train_z；AQ 的 CONSTRUCTION_INPUTS 没有 train_y/train_z。 |
| 目标 hidden | AE 在一个预定训练文章、64-token prompt 后的正确前缀，抽 positions 63–70，得到 8 行 [8,128]。target_labels 必须等于 solution_tokens。 |
| 保护 hidden | AE 对原 48 篇训练文章最后 16 篇，各抽 positions 63/127，得到 [32,128]；保留这些状态全部 50304 个词表 logits。 |
| 固定目标 D | 来自 AE PATCH_FACTORS 的 [50304,8] 数组；AQ 不重新做 margin 端点搜索。 |
| AQ 度量 | C=XᵀX/64，epsilon=tr(C)/128；零或非有限 trace 拒绝，不换 ridge。 |
| 实际消费 | 父头为未绑定 embedding 的 [50304,128] F32；F64 求增量后，保存 float32(parent+delta_Q)，再实际写入 head。 |

metric_core.construct_fixed_endpoint 的精确目标为
\[
\min_{\Delta W}\tfrac12\operatorname{tr}\{\Delta W(C+\epsilon I)\Delta W^\top\},
\qquad \Delta W H=D,\quad\Delta W P=0.
\]
代码消去保护子空间，Cholesky 白化后 SVD；独立原坐标 KKT 核对不等于标签损失拟合。gradient_calls=0、optimizer_calls=0 只说明此二次构造的实现，不能推广为任意标签目标都无需梯度。

数据流直接见 [build_candidate.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/covariance_head_fixed_endpoint_v1/build_candidate.py) 的 fixed_original_inputs 阶段与 [metric_core.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/covariance_head_fixed_endpoint_v1/metric_core.py) 的 construct_fixed_endpoint。

## 3. 保护数组为何不能替换

原 [run_study.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/run_study.py) 以 seed 2026122201 选 48 篇，前 32 篇训练、后 16 篇保护；FrozenModel.observe 计算 hidden。AE 的 [run_boundary.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/direct_sequence_boundary_v1/run_boundary.py) 同样取 original[-16:]，但在另一次执行中调用 hidden_observation 重新生成保护 hidden，没有从旧 OBSERVATIONS 复制。AQ 再直接复制 AE 的 PREPATCH_INPUTS。

runtime 的独立只读字节索引给出：

| 数组 | raw SHA256 |
|---|---|
| AQ/AE protection_hidden | f0902f3a73dec9c9fb75accbb2a33137e1500a498383f2f9fb1bb8a3fd5204ad |
| 原 study protection_hidden | 75f3e67e964f5e2286298cbfada10593b85cdd8c8356dedf2ec0c78b3e268689 |
| 原 study 与 AQ train_hidden | 16d0695822efc1f7047426e016070c8943e40415bb4aa1444f5ad4dbfa1c73a0 |
| AQ target_hidden | 35bd11bd68cc028b7e895f891828f8796aa57fa2ef355b026546f82757973a13 |

保护 labels 的字节相同，task 编号则因 study 跨集合 offset 与 AE 独立编号而不同；编号差异不能解释 hidden 的数值差异。此审查只确立**不同观测生成路径及字节不等**，没有用新计算判断具体的内核、库版本或硬件误差来源。

后续保护矩阵应显式堆叠 AQ 的 32 行 protection_hidden 与 8 行 target_hidden。只投影掉前 32 行，不能保证保留 8-token 目标。

## 4. 已有最强相关基线与不能混用的条件

| 已有实现 | 实际问题 | 与新 AQ 标签步的关系 |
|---|---|---|
| AE water-filling + SVD | 完整词表 margin 端点；给定 D 的最小 Frobenius 头，32 个保护等式。 | 同目标轨迹与保护来源的直接基线；不拟合 64 行训练 CE。 |
| AQ 白化 SVD + 独立 KKT | 同 D/H/P 的协方差二次目标，完整 [50304,128] 头。 | 原始起点和二次风险参考；不是标签感知优化器。 |
| study mean full/bias + Torch 参考 | 固定 9/1 维 phi 的训练 CE + parent KL + L2；SciPy L-BFGS-B / Torch LBFGS。 | 已有标签感知和解析梯度/自动微分比较，不能说过去完全没做 CE；没有 40 个硬锚点和 AQ 范数球。 |
| task_tail_fit_v1 full/bias | 32 个任务、最差 8 任务的平滑目标，mu=.1、gamma=1、eta=.01；每 family 一次固定 L-BFGS-B。 | 本次已读源内较强的标签/尾部优化对照，但参数为 [50304,9] 或 [50304,1]，保护是 soft KL，可行域不同。 |
| matched_readout 共享 SVD 预条件 L-BFGS | 同固定 H/P/R 的 log-odds 平方和与最小范数读出；主优化对照共享并支付相同 SVD。 | 保护消元和强公平基线的既有示范；不是 CE、AQ 任务或 AQ 半径球。 |

源码为 [study objective.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/objective.py)、[fit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/fit.py)、[tail_field.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/task_tail_fit_v1/tail_field.py)、[run_fit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/task_tail_fit_v1/run_fit.py) 和 [matched_readout THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261220/matched_readout_training/THEORY_ZH.md)。本审查不重跑旧基线，也不把源码中的 prepared 状态误当成本轮执行结果。

新一次步若比较求解质量，应在**同一 40-anchor 仿射空间、同一父头 Frobenius 球、同一 F64 标签 CE**上给标准投影梯度或更充分收敛的凸优化参考，分别报告相同调用预算与高精度参考成本。标准球投影梯度与所提一次步数学上是同一种更新，不能改名制造算法优势。旧 tail 或未预条件平方和 L-BFGS 不是该新问题的同条件强基线。

## 5. 已有推导与新候选的精确数值口径

旧 [COVARIANCE_WEIGHTED_PROTECTED_HEAD_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/COVARIANCE_WEIGHTED_PROTECTED_HEAD_ZH.md) §5.1 已证明 softmax Hessian≤I/2、KL≤||delta||²/4、带标签一阶项的 CE 上界，§5.2 已有协方差偏移条件。旧 [DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/381592a13f9d834dbf6aadf393692fa9af7f5a7d/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md) §3 已给全部可行增量的正交零空间分解，§7 已有 baseline-score、F32 写入、hidden 重算和 head 算术误差，以及 margin 大于两倍总误差的充分条件。本轮 [OUTPUT_RISK_AND_NLL_ZH.md](OUTPUT_RISK_AND_NLL_ZH.md) 又将有限 NLL 精确恒等式与 AQ 失败对齐；这些基础不能重复记为首次发现。

新合同以实际存储 AQ 头 W0 为起点，应先将**归档 F32 字节精确转成 F64**。父头 Wp 也须按实际装载 dtype/身份定义。联合锚点 A 固定后，保留的是 W0 Aᵀ；W0 经原始 F32 舍入，不能不经核对就将其锚点改写为理想 Wp H+D 与 Wp P。

训练 logits 同样要明定。原缓存 train_z 是 F32 native 头结果，不能直接当成 F64 Wp h 的精确同义物。根已指定后续纸面目标取 L(W)=64⁻¹Σ CE(W h_i,y_i)，梯度须对应归档 W0 与原 train_hidden 的同一个 F64 目标。使用 train_z+(W−Wp)h 会形成另一带固定 offset 的凸问题；其 smoothness 仍成立，但不能混淆两个目标或掩去 F32 消费误差。

在此合同内，Wc/N0 分解、R=||N0||F 的一次球投影可沿用既有 AQ 参数预算，避免另选任意 R。其下降界、F32 误差与分片费用由单独理论稿处理。本审查未计算 A 的秩、R、L、G、任何候选或训练损失，也未提出新面板大小。

原 AQ 已完成 fresh8 的 4/6 科学门，mean/worst2 未通过。源码澄清与新解析方向不修改该失败，原 8 篇已曝光队列也不能再次作为未见验收。
