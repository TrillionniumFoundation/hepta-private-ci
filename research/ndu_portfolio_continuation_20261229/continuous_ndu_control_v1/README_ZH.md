# 连续时间有限状态 NDU 控制：已审数学源码

本目录保存连续时间有限状态控制稿、17 件冻结依据、完整独立数学审阅与 ROOT 接受记录。状态为 **SOURCE_ONLY**：本次没有数值资格、求根、候选导入、模型前向、训练更新或实际控制实验。

## 阅读入口与结论范围

首先阅读 [CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md](CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md)。它在有限状态、有限非空动作集、已知且时间不变的跳率和费用、充分状态、固定偏好与闭值域的条件下，证明：

- 隐式一步算子的闭盒保持、单调性和收缩，以及连续有限维最优方程的全局唯一解。
- 对稿中明确定义的递归 ODE 值，可测 Markov 反馈逐状态取得最优值；在声明的有限时间网格上，后退归纳覆盖全部符合条件的非预见历史策略。
- Euler 概率行下的显式全局值误差上界 `D*T*d`，以及非均匀合法网格的 `D*T*d_max` 界。该结论针对精确实数算子，实际数值误差须另行计入。
- 共同状态、动作、偏好及费用合同下，跳率与费用误差的连续传播界，以及估计模型最优反馈共同可行时的条件性 `2E(T)` 策略损失界。

一般状态的 HJB、reset 边界和 Merton 二次控制公式只具有正文分别声明的局部或附加条件范围。连续部分的反馈取得定理没有宣称覆盖一切连续时间历史策略；网格部分的历史策略结论也不能自动推广到一般连续自然过程。

## 风险族和时钟必须保留

本稿采用未额外按步长缩放的风险项 `beta*(sqrt(1+Var)-1)`。当条件方差为 `O(d)` 时，其一阶极限为 `beta*Gamma/2`。

既存稿的另一族 `beta*d*(sqrt(1+Var/d)-1)` 具有不同极限。两族仅在 `d=1` 时一致，本稿没有改写旧族、旧实验的 `8` 个 generation 槽加 `1` 个独立 setup 层、原成本、失败和负结果。固定非退化终端分布不能被反复重标为越来越小的时间步。

稿中费用率须乘真实持续时间；耗时 setup、恢复和失败费用仍需其原时点、后继和联合律。真正瞬时 reset 也不能凭空增加一次折现或风险层。

## 独立审阅和冻结历史

[INDEPENDENT_MATH_REVIEW_V1.json](reviews/INDEPENDENT_MATH_REVIEW_V1.json) 保存 General 的 29 项全文数学核对，状态为 `PASS_SOURCE_MATH_WITH_SCOPE`，无阻塞项。其边界说明保留：一般状态的边界传递式使用 `max` 时，需要有限动作或另外证明最大值取得。

[ROOT_SOURCE_ACCEPTANCE_V1.json](reviews/ROOT_SOURCE_ACCEPTANCE_V1.json) 保存 ROOT 的全文接受记录与 17 件本地字节身份核对，明确 `publication_authorized=true`、`numerical_execution_authorized=false`。它没有声称重新读取当前 ROG 上的全部依据。

原 [SOURCE_CANDIDATE_V1.json](SOURCE_CANDIDATE_V1.json) 的 `independent_peer_pending` 和原 `SOURCE_ONLY_AWAITING_INDEPENDENT_MATH_REVIEW` 是冻结时的历史状态，原字节不改。上述两份后来审阅给出当前数学审阅状态；作者 `SELF_CHECK_V1.json` 的 30 项自核与 General 的 29 项独审分别保留。

`basis/` 是原冻结的 12 件依据副本；其中源码只供来源追溯，本次没有导入或执行。`AUTHOR_INPUT_V1.json`、`FREEZE_SOURCE_ONLY_V1.py` 和原冻结/读回记录保留作者生成过程，不作为新的实验结果。发布清单给出每个原件的 SHA256、Git blob、精确来源及提交分组。

## 尚需实际建立的条件

实际应用仍需证明 encoder 状态对动作、费用、终值和转移充分，或给出兼容的 lumpability 条件；建立真实跳率、条件联合律与误差界；保留资源、版本、已付费用和失败状态；并单独处理数值向外误差、事件梯度及完整图执行。

本目录没有证明自然总体校准、HCSN 连续动力学识别、一般扩散的全局 PDE 适定性、神经网络参数全局最优或自然模态质量提升。未知物理费用、统计误差和舍入界保持未知。既有实际结果与未知任务状态不因本数学发表而改变。

## 发布身份

全部 17 件科学冻结依据逐字符合 `SOURCE_FREEZE_V1.json`。另保留作者元数据、独审和 ROOT 门，共 23 件原件；本 README、`PUBLICATION_PROVENANCE_V1.json` 和 `PUBLICATION_MANIFEST_V1.json` 是本次公开导航与身份映射。发布只新增本目录，使用保留并发上游的普通快进提交；没有更新生产控制器或重新运行资格。
