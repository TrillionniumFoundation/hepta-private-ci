# Encoder 状态抽象与完整 NDU 策略界

本目录归档已审阅的有限状态抽象推导及在线信息补充。它说明哪些明确条件足以让 encoder 状态支撑后续最优控制，并给出近似误差传播和信息丢失反例。本阶段没有模型调用、采样、训练或自然数据校准；现有四个 encoder 尚未因这份理论获得充分性或质量资格。原 SOURCE ONLY 与首次待审文字保留为历史。

## 可证明的范围

使用 [已发表的特定有限 NDU 算子](../ndu_kernel_error_v1/THEORY_ZH.md)，固定共同不变域 \([-M,0]\)、\(\Delta>0,\rho>\lambda\ge0,\beta\ge0,\beta M\le1\)。完整状态 \(x\) 经确定映射 \(z=\phi_t(x)\) 形成控制状态；该状态可以包含学得的语义表示与精确保留的预算、时间、进度、RNG、epoch 和 outbox 字段。

当同一抽象状态的全部完整状态具有完全相同的合法动作和操作语义、相同 rate/终端效用，以及相同的完整联合后继推前分布时，有限后向归纳给出最优值与每个固定抽象策略值的精确拉回。相同模态边际分布不足以替代联合推前条件；只保留动作集交集则改变了原优化问题。

若终端、rate 与联合核的统一误差分别为 \(\varepsilon_T,\varepsilon_{r,t},\eta_t\)，令

\[
C=[1+\Delta(\rho-\lambda)]^{-1},\qquad L_P=M+\frac12\beta M^2,\qquad
E_H=\varepsilon_T,\qquad
E_t=C(E_{t+1}+L_P\eta_t+\Delta\varepsilon_{r,t}).
\]

在相应初值或统一全域的完整策略数值误差为 \(\gamma\) 时，真实策略损失不超过 \(\min\{M,\gamma+2E_0\}\)。根初值的 \(\gamma\) 只支撑根初值结论。平均后继拟合、重建 MSE 或参数摘要相同，不能作为每个隐藏状态的统一 \(\eta_t\) 证据。

## 部署时的信息与费用

[在线信息补充](DEPLOYMENT_INFORMATION_ADDENDUM_V1_ZH.md)要求实际 encoder 仅由截至当前可访问的观测、历史、模型及 owner 状态计算。数学完整状态中可能包含不可见的环境真值；存在抽象映射不等于在线能够计算它，未来目标或隐藏真值不能被当作推理输入。

新增表征计算、观察获取及其延迟须进入同一资源与转移合同；已经在初始化报价中扣除的费用也不能重复计费。预算、quota、epoch 和未确认输出等精确控制字段不能任意有损压缩。加入成本或改变可行性后，应重新检查定理前提。

同一确定 latent 混合需要不同最优动作的两个状态时，后续求解精度无法恢复已经丢失的信息。原随机化反例仅随机化该 latent 下的控制器，并明确将动作随机性纳入该步联合后继风险。它不宣称任意随机 encoder 的输出分布稍有重叠，就具有同一个无条件损失下界。

## 原件、审阅与尚未验证事项

[理论全文](THEORY_SOURCE_ONLY_V1_ZH.md)、[原协议](REVIEW_PROTOCOL_V1_ZH.md)、[候选身份](SOURCE_CANDIDATE_V1.json)、[首次独立审阅](ENCODER_NDU_ABSTRACTION_REVIEW_V1.json)及 [补充身份](DEPLOYMENT_INFORMATION_ADDENDUM_SOURCE_V1.json)均按原字节保留。[补充独立审阅](ENCODER_DEPLOYMENT_ADDENDUM_REVIEW_V1.json)确认在线信息、成本记账与策略类别的澄清已闭合；这不构成对当前自然 encoder 的经验资格。

以上是特定有限模型中的充分条件与反例，不替代一般 NDU 定义，不证明网络训练可找到所需映射或达到全局最优。真实共同语义任务、联合后继数据、统一抽象误差、在线可计算性及独立质量评估仍需另行证据；旧实验和不利质量结果保持原样。
