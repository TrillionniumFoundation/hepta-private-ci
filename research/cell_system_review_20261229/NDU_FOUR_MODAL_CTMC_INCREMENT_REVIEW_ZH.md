# 四模态实际 NDU 执行与 CTMC 理论的主线增量审阅

日期：2026-12-29。本报告固定读取提交 bfc68dca1fcaaab382506353f65592bcc42b906c，只覆盖本文列明的新增原件和关键源码。此前 db05/ef8 审阅保留为对应时点记录；本轮没有运行模型、求解器、训练、CTMC 采样或私人 Tensor 比较。

## 1. 应更新的总体判断

**研究路径已经接通真实模型适配器、共同持久 owner 与原生完整 NDU 计划，并完成正常执行、提交后崩溃、独立进程恢复和实际失败路径的资格。** 因此“尚无四模态真实联合执行”需要撤回或限定到尚未接入的具体生产路径。

这份证据的实际目标是四个独立历史请求的完成偏好与资源控制。当前最优路径完成文字、图像、语音，未生成视频；它没有验证共同语义上下文、自然联合随机律、内容质量学习或 encoder 控制充分性。[主线说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/README_ZH.md)明确保留了这些范围。

## 2. 直接核对的实际结果

| 项目 | 固定原件中的事实 | 本轮结论 |
|---|---|---|
| 正常路径 | H=36，终态 p=(32,2,2,0)，20 neural calls、2,532,864 dense MAC、171 events、19,536 逻辑输出字节，owner 操作 76/80 | 三个请求实际完成；video 的模型调用、原输入读取均为 0 |
| 新进程恢复 | native_launches=0，四模态 raw_attempts 全为 0，五份原始输入不存在；五成员 epoch=1；后缀 16 neural calls、304,128 MAC | 已提交前缀没有被重做，执行权与恢复身份确有共同 owner 约束 |
| 原生规划 | generation gap=1.9539925233402758e-14；完整 generation 区间为 [-0.29946342817202226,-0.2994634281720027] | 满足该图的原 1e-8 数值门；full_setup_value_audit_performed=false |
| 实际失败 | native 真正启动并返回 1；added_model_work=0，added_raw_reads=0；unknown_completed_operations 与 successful_utility 均为 null；扣除的一个 owner 操作未退款 | 未知失败工作没有伪装为零或成功效用 |
| 尚未覆盖 | tail_mode=false；独审保留 coverage_complete=false、tail_recovery_observed=false | 本轮不能宣称 TAIL/WAIT 分支恢复已闭合 |

上述数据直接取自 [NORMAL_RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/actual_rog_v1/results/NORMAL_RESULT.json)、[RESUME_RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/actual_rog_v1/results/resume/RESUME_RESULT.json)及 [FAILED_SETUP_RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/actual_rog_v1/results/FAILED_SETUP_RESULT.json)。

[独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/independent_review/INDEPENDENT_REVIEW_V1.json)记录实际崩溃在槽 3 的 image.initialize 已提交、bridge 尚未返回时发生，退出码 74；正常/恢复的私人 payload 与输出 bitwise 比较由原资格执行，独审核对其公开绑定。本轮没有重新反序列化私人状态。该独审的 727 项是一致性检查，不是 727 次科学实验。

ROG_RUN_RECEIPT 直接记载唯一科学作业 1a2c350a1c0-49c7-196bc 成功退出，整树 cgroup 内存上限前后均为 2 GiB、affinity=[0,1]、CPU 配额 200%，科学子树约 13.71 秒。运行位置是 ROG；不把它归入 Colab 成功执行。

## 3. 关键源码说明它究竟控制什么

已完整读取冻结 controller.py、portfolio.py 和 four_modal_joint_v1/functional_joint.py：

- controller 持久化完整计划，逐步核对模型报价与图中实际服务报价，通过 JointForward.execute 调用共同 owner；恢复路径使用已提交状态，不重新调用原生求解器。
- portfolio 的目标明确包含 generation_graph_only=true、no_output_quality_training=true、native_authority=DENY_ALL。其状态图围绕进度、预算和既有请求构造；控制动作由冻结计划、当前进度与剩余时域决定。
- functional_joint 是另一份固定功能轮次合同：32 轮、44 个模型动作，要求四种完成，同时明确 same_context_multimodal=false、semantic_quality_claim=false、native_solver_used=false。不能把它的四输出要求与本次 H36 单模型动作槽的数值最优性拼接成同一实验。

这些源码位于 [冻结研究快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/frozen_repo)。真实输出和持久恢复已经存在，但完成账本没有因此自动获得对内容参数敏感的质量目标。原“内容不反馈到目标则梯度为零”的条件性结论仍适用于这个完成/费用目标。

## 4. CTMC 已新增的理论与边界

[有限 CTMC 理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/finite_ctmc_ndu_continuum_v1/THEORY_SOURCE_ONLY_V1_ZH.md)和后续两份独审已提供固定有限状态、固定生成元 Q、有限合法动作、共同不变域下的连续时间值方程、可测最优反馈及完整策略误差。对 PΔ=I+ΔQ，精确关系保留
\[
\operatorname{Var}(Y)/\Delta=\Gamma-\Delta s^2,
\qquad
E_\Delta=K\Delta^2\frac{1-C_\Delta^H}{1-C_\Delta}=O(\Delta),
\]
并得到相应的 \(\min\{M,\gamma+2E_\Delta\}\) 策略损失界。

[置信度与可测反馈补充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/finite_ctmc_ndu_continuum_v1/CONFIDENCE_AND_MEASURABLE_FEEDBACK_ADDENDUM_V1_ZH.md)正确区分单网格固定置信度与序列收敛：依概率结论还要求失败概率趋零，以及该充分界所需的样本/步长标度；成功筛选不自动保留条件覆盖率。

本轮核对了原文与补充，不把这些结果继续列为缺少理论。其研究范围仍是 SOURCE ONLY：没有新 ODE 求解、CTMC 样本或自然跳跃率估计。现有确定性 H36 服务图不是保持 Q 固定的时间细化族，因此其 generation gap 不会自动变成连续时间误差，也不证明任意 HCSN reset 或一般连续状态 PDE 收敛。

## 5. 对七类细胞下一步的具体修正

| 角色 | 已有进展应计入 | 下一步仍需的证据 |
|---|---|---|
| CTRL / ACT | 真实报价、共同准入、原生计划驱动执行、失败扣账 | 另冻能自然进入 TAIL 的问题并覆盖该分支；保留完整 setup 与物理成本范围 |
| MEM / VERIFY | 五成员共同 fencing、持久状态与新进程恢复、旧前缀不重做 | 外部 delivery acknowledgement、多主机一致性及内容质量的独立评价仍不在本次结果内 |
| PERC / PRED | 真实适配器输入与明确的有限进度模型 | 共同语义信息边界、encoder 抽象误差、自然联合后继/速率标定 |
| LEARN | 现在已有可承载候选执行与恢复的研究路径 | 定义内容敏感外部效用、参数到输出/联合律的学习路径，并以匹配父代与独立最终样本评价改进 |

这些新增证据直接支持研究适配器路径，不能仅凭 frozen_repo 归档推断普通宿主或 Rust owner 已完成同样生产接线。应以这个真实执行基础推进质量与学习闭环，保留未覆盖分支和未识别误差，而不重做已完成的联合运行或把数值精度当成内容改进。
