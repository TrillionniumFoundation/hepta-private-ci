# 全局 NDU 的训练、权重编辑与推理接口

## 1. 目标与已有结果的接合

可实现的主线是：encoder 将已观察到的文字、声音、图片、视频及缺失模态标记变成初始信息状态；Hepta neuron/cell 的受控 forward process 逐步产生候选输出；控制器共同选择生成动作、模态资源分配、继续或停止及最终交付；全局 NDU 评价整个任务的终值收益。

本文件把仓库已有的终值 NDU 辅助参数表示、信息集 sequence DP、参数域覆盖误差界，以及 encoder/模型误差传递界接到训练接口。辅助参数表示已存在于旧 V2；这里推导它对梯度、直接权重编辑和策略蒸馏的具体含义。[1][2][3]

固定任务分布、评价规则和版本，令实际终值收益满足共同支持 \(Y_\theta\in[L,U]\)，\(D=U-L\)，并固定 \(\beta\ge0,\delta>0\)：

\[
J(\theta)=\mu_\theta-\beta\delta
\left(\sqrt{1+v_\theta/\delta}-1\right),\qquad
\mu_\theta=E[Y_\theta],\quad v_\theta=\operatorname{Var}(Y_\theta).
\]

终值应包含跨模态任务质量、同步与一致性和实际发生的资源费用。实际费用尚未测量时，应保留未测量状态；质量代理的 NDU 只能按质量代理解释。当前整数视频交付验证使用原来的 34 个观察窗口，实际费用仍未测量。[4]

## 2. 从初值到受控生成过程

初始状态可写作 \(z_0=E_\phi(x_{\mathrm{observed}},M)\)，但控制器状态还需保留可观察历史、各模态输出前缀、时钟、剩余预算、累计实际费用、未决外部动作及模型版本。用有限向量替代完整历史，需要相应的充分统计量或近似误差条件。隐藏环境状态不因其存在于模拟器而自动成为 actor 可读输入。

生成动作 \(a_t\) 可包含 cell 路由、计算分配、decoder 继续步数、某模态的提交、撤回允许的草稿以及停止。实际可行动作集合同时落实预算与输出约束。任务质量一般是联合函数：

\[
Y=Q_{\rm joint}(o_{\rm text},o_{\rm audio},o_{\rm image},o_{\rm video};x)
-C_{\rm actual}(\hbox{完整执行路径}).
\]

因此，多模态组合通常是动作与资源的组合。文字 token、图像内容和音频片段的有效组合由各自 decoder 与联合评价定义；视频像素的凸组合是其中一个已明确规定的特例。

在采用受控扩散与 reset 的建模层，形式上的生成元为

\[
{\cal L}^{a}V
=b^a\cdot\nabla V+\tfrac12\operatorname{Tr}
(\sigma^a(\sigma^a)^\top\nabla^2V)
+\int[V(R^a(s,\xi))-V(s)]\,\nu^a(d\xi).
\]

在 Markov 化、可测选择及相应动态规划条件成立时，固定终值效用对应
\(\partial_tV+\sup_{a\in A(s)}{\cal L}^{a}V=0\)。
累计费用放入状态后，终端边界即可使用净终值。这个结构给出与 Merton 动态控制的对应位置；具体漂移、噪声、reset、信息与费用模型仍须由 Hepta 的真实执行过程确定。仓库当前的精确求解实现针对显式有限树，尚未建立该连续神经生成模型的完整 HJB 适定性与求解误差定理。

## 3. 同一 NDU 下的辅助参数与训练梯度

当 \(\beta>0\)，定义

\[
F_\theta(\lambda,m)=
E_\theta[(1+2\lambda m)Y_\theta-\lambda Y_\theta^2]
+\beta\delta-\lambda(m^2+\delta)-\frac{\beta^2\delta}{4\lambda},
\qquad \lambda>0.
\]

已有表示及其精确剩余项为

\[
J(\theta)=\sup_{\lambda>0,m}F_\theta(\lambda,m),\quad
m_\theta^*=\mu_\theta,\quad
\lambda_\theta^*=\frac{\beta}{2\sqrt{1+v_\theta/\delta}},
\]

\[
J(\theta)-F_\theta(\lambda,m)
=\lambda(m-\mu_\theta)^2+
\frac{\delta+v_\theta}{\lambda}(\lambda-\lambda_\theta^*)^2.
\tag{1}
\]

这一式子同时给出辅助参数误差和权重编辑的验收余量。支持有界时，接触参数位于已证明的紧矩形中。[2]

若 \(Y_\theta(\omega)\) 对固定基础噪声可微，且有足以交换微分与期望的可积支配，则

\[
\nabla_\theta J
=E\!\left[
\{1-2\lambda_\theta^*(Y_\theta-\mu_\theta)\}
\nabla_\theta Y_\theta
\right].
\tag{2}
\]

推导只用 \(\nabla v=\nabla E[Y^2]-2\mu\nabla\mu\) 和
\(\frac{d}{dv}\beta\delta(\sqrt{1+v/\delta}-1)=\lambda_\theta^*\)。
encoder、forward dynamics、decoder 以及费用函数对参数的影响均须计入相应导数。

对离散生成路径，若路径分布有可微密度 \(p_\theta(\tau)\)、满足通常的支配与支持条件，而 \(Y(\tau)\) 在固定路径上不显含参数，则

\[
\nabla_\theta J=
E_\theta\!\left[
\{(1+2\lambda_\theta^*\mu_\theta)Y-\lambda_\theta^*Y^2\}
\nabla_\theta\log p_\theta(\tau)
\right].
\tag{3}
\]

若收益在固定路径上还显含参数，应再加上
\(E_\theta[(1+2\lambda_\theta^*\mu_\theta-2\lambda_\theta^*Y_\theta)
\partial_\theta Y_\theta]\)。
完整重参数化的总路径导数与同一随机机制的 score 项不能重复计入。

式 (2) 与 (3) 使用当前真实分布的接触参数。对固定辅助参数，独立新样本可以无偏估计相应 \(F\) 的梯度；将同一小批样本的均值、方差和平方根代入，并不自动得到总体 \(J\) 的无偏梯度。学习方案应明确是在优化经验目标、固定参数的期望效用，还是使用有误差控制的总体接触参数。对于 \(\beta=0\)，上述关系退化为均值目标，无需除以正 \(\lambda\)。

## 4. 无需梯度的权重编辑验收条件

令 \(\theta_0\) 为已绑定的旧版本，\(\theta_1\) 为新权重候选。选择同一对 \((\lambda,m)\)，并令
\(g_0=J(\theta_0)-F_{\theta_0}(\lambda,m)\ge0\)。
由 (1) 直接得到

\[
J(\theta_1)-J(\theta_0)
\ge F_{\theta_1}(\lambda,m)-F_{\theta_0}(\lambda,m)-g_0.
\tag{4}
\]

因此，在旧版本的精确接触参数处，固定二次终值效用的改善即可保证全局 NDU 不下降。该结论不要求生成候选权重的方法可微，适用于 WSP 直接编辑、局部搜索或闭式候选构造。

当只能获得有效上下界时，两个可用验收量是

\[
F_{1,\mathrm{lo}}-F_{0,\mathrm{hi}}-g_{0,\mathrm{hi}},
\qquad
F_{1,\mathrm{lo}}-J_{0,\mathrm{hi}}.
\tag{5}
\]

任一量严格为正即可给出相同评价分布下的正改善下界。它们是两种独立计算方式，不能把旧值的误差重复扣除或将未测量误差填成零。候选生成、实际评价分布、终值定义及版本都属于验收记录；修改 encoder 或生成器时，已有模型误差界也要按新的对象重新接合。

### 有界独立评价样本的一个具体门槛

固定 \((\lambda,m)\)，记
\(u(y)=(1+2\lambda m)y-\lambda y^2\)，
\(W=\max_{[L,U]}u-\min_{[L,U]}u\)。
这个范围可以由两个端点及区间内的抛物线顶点精确求得。对任意实数 \(m\)，令 \(M=\max(|m-L|,|m-U|)\)，则 \(D(1+2\lambda M)\) 是有效的较宽上界；当 \(m\in[L,U]\) 时可进一步使用 \(D(1+2\lambda D)\)。

条件于已经冻结候选和辅助参数的历史，取得来自同一声明评价分布的 \(n\) 对独立同分布评价任务；每一对允许使用共同随机数。令
\(Z_i=u(Y_{1,i})-u(Y_{0,i})\in[-W,W]\)。
有界独立变量的指数矩估计给出

\[
\Pr\!\left(
E[Z]<\bar Z-W\sqrt{2\log(1/\alpha)/n}
\right)\le\alpha.
\tag{6}
\]

具体地，Hoeffding 引理给出
\(E e^{t(EZ_i-Z_i)}\le e^{t^2(2W)^2/8}\)；
独立相乘后对 \(t>0\) 最小化即可得到 (6)。
将该下界减去有效的 \(g_{0,\mathrm{hi}}\)，得到式 (4) 的统计版本。
若 \(g_{0,\mathrm{hi}}\) 本身只以概率 \(1-\alpha_0\) 有效，则联合失败概率至多 \(\alpha+\alpha_0\)。

连续选择许多候选时，可以预先分配满足
\(\sum_k\alpha_k\le\alpha_{\rm total}\) 的失败预算，
并为每次基于既有历史选择的候选使用新的独立评价样本。
重复查看同一保留集并择优，会改变这个保证的条件。上述是可执行的统计验收合同，本文件尚未报告其真实模型训练实验。

## 5. 从精确教师到可部署策略

令教师策略 \(\hat\pi\) 与学生策略 \(\pi_\theta\) 使用相同的物理初始分布、条件转移、终值函数及合法动作集合。在每个匹配的可观察历史上，假设第 \(t\) 步条件动作分布的总变差距离一致地不超过 \(\epsilon_t\)，其中 \(0\le\epsilon_t\le1\)。通过逐步最大耦合，

\[
q_{\rm dist}=1-\prod_{t=0}^{T-1}(1-\epsilon_t)
\]

上界两条完整路径不同的概率。停止动作可用相同的吸收状态补到固定 \(T\)。仓库已证明 NDU 对有共同支持的终值分布具有总变差界，故

\[
|J_{\rm physical}(\hat\pi)-J_{\rm physical}(\pi_\theta)|
\le Kq_{\rm dist},\qquad
K=D+\frac{\beta D^2}{2}.
\tag{7}
\]

结合教师 oracle 的完整数值误差 \(B\) 和对整个策略类一致成立的 encoder/模型误差界 \(E\)，得到

\[
J^*_{\rm physical,\Pi}-J_{\rm physical}(\pi_\theta)
\le B+2E+Kq_{\rm dist}.
\tag{8}
\]

若希望比较更大的物理策略类，还要加入此前桥接合同中的类缺口 \(A_{\rm class}\)。这些项各有不同来源：\(B\) 已包含教师求解的全部数值间隙；\(E\) 来自初值、联合条件转移及收益模型；\(q_{\rm dist}\) 来自同一物理动态下的策略近似。训练集上的平均分类准确率不能直接填写成一致的 \(\epsilon_t\)。若同时编辑 decoder、encoder 或环境转移模型，须先建立新的联合模型误差界，才能使用 (8)。[3]

## 6. 推理时保留原全局目标

全局均值—方差型 NDU 是从初始任务分布评价的 precommitment 目标。固定一对辅助参数后，内层是单一终值效用的条件期望控制，允许按新观察更新状态并选择动作。每一步重新计算当前条件分布自己的 NDU 接触参数，会定义另一个决策规则；旧 V2 已给出这种时间不一致的具体例子。[1]

因此，推理接口至少携带任务版本、初始评价分布标识、辅助参数、信息状态及剩余资源。可训练带 \((\lambda,m)\) 条件的 continuation value，也可用同一策略下的一阶与二阶终值矩组合固定效用。分别把两个矩各自优化后再拼接，不能代替同一策略的 continuation value。

当前有限树实现提供一个可审计的教师：先检查共同支持、合法信息分组和 perfect recall，再对每个参数中心求信息集 sequence DP，外层用完整矩形覆盖保持全局上下界。它为后续神经策略蒸馏和局部权重编辑提供目标与误差接口。共享网络参数、长期任务和未建模动作的可达性，需要独立的类缺口与评价证据。[2]

## 7. HIA 的实现位置与下一组实际验收

| 部件 | 数学与数据合同 | HIA 可承担的实现 |
| --- | --- | --- |
| encoder 初值 | 模态掩码、信息权限、版本、初值分布误差 | 编码算子、张量布局、设备调度与状态 ABI |
| neuron/cell forward | 已确定的转移、reset、时钟、费用及动作集合 | 原生状态更新、reset、预算检查、CPU/GPU/NPU 核调用 |
| portfolio controller | 固定效用 continuation、合法信息策略、全局误差界 | 小型精确 oracle、策略执行、整数或有向舍入算术 |
| WSP 编辑 | 固定旧版本、候选差分、式 (4)/(5) 验收量 | 编辑、执行、版本绑定及失败回滚 |
| 多模态交付 | 完整输出、同步、联合质量和实际费用 | decoder 接口、输出流、完整性与生命周期管理 |

HIA 的原生后端和 verifier 可落实执行层的具体语义与安全条件；数值内核一致性、模型误差、策略近似和任务质量仍须各自验收。当前整数视频内核的四个 64 位 limb 映射已给出设计方向，真实 HIA 核与参考实现的一致性尚待实际运行。[4]

下一组实现应将本文件中的量变成明确字段：固定目标与版本、辅助参数、教师上下界、模型误差、蒸馏动作误差、实际评价样本与费用、权重编辑差分、验收下界，以及失败回滚后的原版本身份。缺失的测量保留缺失；只有对应证明条件和实际记录同时接合，才将某项 blocker 标记闭合。

## 来源与本文件边界

1. 原终值 NDU Bellman V2，仓库原始对象 785842677cdc0da113c2728b07cd2aea7213e038；其全文已保存在 [新证明的原始来源包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c36d3775ecfbf85fcf625fd67b2aa2899dddcbd6/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/quadratic_sequence_control_v1/ORIGINAL_COMPLETE_PACKET.json)。
2. [二次坐标、perfect-recall sequence DP 与自适应覆盖证明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c36d3775ecfbf85fcf625fd67b2aa2899dddcbd6/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/quadratic_sequence_control_v1)。
3. [encoder、信息与联合模型误差桥接](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6bad372e72ef3a50fec4d0d214f9de0f120f1e65/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/encoder_information_bridge_v1)。
4. [整数视频交付源码、输入核验与预算合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c5e589f60e8d10c2da3f30af04e3facd34a12aee/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/integer_video_delivery_v1)。

式 (2)—(8) 是本文件对既有 NDU 表示和误差桥接的推导；本文件仅包含推导与实现合同，实际模型训练、蒸馏误差校准和 WSP 验收运行计数均为零。
