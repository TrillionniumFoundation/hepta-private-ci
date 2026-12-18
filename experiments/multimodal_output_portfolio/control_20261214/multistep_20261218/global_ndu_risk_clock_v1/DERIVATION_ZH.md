# 从全局折扣效用到可执行的风险状态递推

本模块落实一个精确的目标选择：给定初始风险偏好，对完整输出路径的实际折扣回报计算一次 entropic certainty equivalent（CE），再寻找最优生成策略。仓内事件控制推导已经指出累计折扣需要进入状态；这里补充有限路径证明、独立枚举实现、最优动作差异和折扣方向的完整导数。

现有逐状态重新指定风险的递归 NDU 仍有自己的明确定义。全局静态 CE 是其中一个可实施的目标 profile；是否作为产品的最终 NDU 偏好，需要由输出质量、成本和用户偏好共同确定。

## 1. 全路径目标与单位

设第 n 个决策历史为 H_n，预算为 B_n。一次动作产生同一条件联合律中的即时相对单位回报 r_n、物理成本 C_n、折扣 D_n∈[0,1] 和后继历史 H_(n+1)。回报可以包含效用成本及终端质量；物理成本单独更新预算 B_(n+1)=B_n-C_n，要求每条可达路径合法。

累计折扣 A_0=1，A_(n+1)=A_n D_n。对有限终止路径定义

\[
R=\sum_{n=0}^{N-1}A_n r_n,\qquad
J_{\eta_0}(\pi)=-\frac1{\eta_0}\log\mathbb E^\pi e^{-\eta_0R}.
\]

终端交付 G 已作为最后一条 r 计入；也可另加 A_N G，代数相同。eta_0=0 取期望。本文固定有限、有界回报；因此指数矩和以下有限和均存在。

将 D 设为 exp(-delta*tau) 时，tau 必须是目标定义中的实际时间。模型内部 u、实际 NFE、墙钟是不同量。本模块的有限参考直接使用联合原子的 D；没有把 MUNI 的模型时间当成实测时延。

到达 H_k 后，过去总回报 P_k 和 A_k 已知。剩余相对回报 R_k 满足 R=P_k+A_k R_k。若 A_k>0，则条件目标为

\[
\operatorname{CE}_{\eta_0}(R\mid H_k)
=P_k+A_k\operatorname{CE}_{\eta_0A_k}(R_k\mid H_k).
\]

这由直接提出 exp(-eta_0 P_k) 得到。前面的平移和正比例不改变续策略次序。因此有效风险状态是 eta_k=eta_0 A_k，每次必须更新 eta_(k+1)=eta_k D_k。A_k=0 时未来效用不再影响根目标，但已承诺的物理执行和合法交付条件仍有效。

## 2. 有限树 Bellman 等式

假定有限时域、有限动作和有限原子，每个非终端状态至少有一条所有后继都可合法完成的动作。状态 s 包含足够历史；本参考图的 root、fast、slow 分别表示不同已观察历史。设每个动作的原子为 p_i,r_i,D_i,C_i,s_i'。定义

\[
V(s,B,\eta)=\max_{a\in\mathcal A(s,B)}
\operatorname{CE}_{\eta}
\left[r_i+D_iV(s_i',B-C_i,\eta D_i)\right].\tag{1}
\]

终端后继值为0；已知终端回报包含在 r_i。风险零的状态采用同一联合律的期望。

**固定策略的证明。** 从后向前归纳。给定第 i 个原子，续回报 R_i 满足

\[
e^{-\eta D_i V_i}=\mathbb E[e^{-\eta D_iR_i}\mid i],
\quad V_i=\operatorname{CE}_{\eta D_i}(R_i\mid i).
\]

D_i=0 时两侧都是1。于是

\[
\sum_i p_i e^{-\eta(r_i+D_iV_i)}
=\sum_i p_i e^{-\eta r_i}
  \mathbb E[e^{-\eta D_iR_i}\mid i]
=\mathbb E[e^{-\eta R_s}].
\]

取负对数并除以 eta，得完整路径 CE。eta=0 时用期望塔式性质得同样结论。联合分布无需将 D、成本和后继拆成独立因子。

**优化的证明。** 每条后继都可选择自己的可观察续策略。CE 对每个原子回报单调，D_i≥0，因而把各后继替成其最大可行值不会降低当前值。有限动作确保最大值取得；反向归纳得(1)与枚举全部可行历史策略的全局最大值相等。预算动作掩码检查每个正概率后继能否完成，平均预算不能替代该条件。无额外随机化约束时，一个动作混合的指数矩是动作指数矩的凸组合，最小值可取其端点，所以确定动作足够。

若同一压缩节点可能以不同 B、eta 或隐藏历史到达，这些量必须留在信息状态中。`clock.py` 的递推显式接收 B、eta；`enumerate_paths.py` 的节点查表策略用于本协议的三节点历史树，不宣称它已枚举任意合流图的全部历史策略。

## 3. 一个会改变输出选择的具体案例

冻结参考只有两种交付：safe 固定回报1/2、物理费用1；risky 的回报 -1、5/2 各概率1/2、物理费用2。观察动作产生 fast/slow 各概率1/2；即时回报分别 -1/8、-1/4，物理费用分别1、2，折扣分别1、1/8。初始预算4、eta_0=1。

fast 的有效风险是1，safe 的值高于 risky。slow 的有效风险是1/8；risky 的 CE 为

\[
\tfrac34-8\log\cosh(7/32)>\tfrac12.
\]

不等式可由 log cosh(x)≤x²/2 直接得到：右式至少3/4-49/256=143/256>1/2。fast 的 risky CE 小于1/2，例如指数均值至少 e/2>exp(-1/2)，故其负对数小于1/2。

因此全局目标在 fast 选 safe、slow 选 risky。若每次把风险重置为1，则两个历史都选 safe。这是另一个递归偏好的最优解；把它作为全局静态目标的解会损失效用。全路径 Decimal 枚举将报告该损失，包含 root 成本/折扣的原始相关结构，不在执行前填入测量值。

预算3时，slow 剩余1，只允许 safe；预算2连全部分支的合法交付都无法保证。D=0 的分支仍须支付物理费用。此例同时暴露了“折扣让效用消失”与“物理资源已经花掉”的区别。

## 4. 折扣方向不能丢掉风险坐标导数

固定当前 eta，分支值 Y=r+D V(s',B-C,eta D)。只改变 D、保持其余自变量固定，有

\[
\partial_DY=V+\eta D\partial_\eta V.\tag{2}
\]

若 D 与时长 tau、后状态、成本或 law 共同变化，仍须加上它们的相应链式项。例如 D=e^{-delta tau} 时，单独的折扣路径项为 -delta D (V+eta D V_eta)，另有 D V_t、状态/预算及 law 的导数。

对固定后续随机回报 X，直接求导给出

\[
\frac{d}{dD}\operatorname{CE}_\eta(DX)
=\frac{\mathbb E[Xe^{-\eta DX}]}{\mathbb E[e^{-\eta DX}]}.
\]

而 CE_eta(DX)=D CE_(eta D)(X)，其右侧导数正是(2)。参考程序同时核对递归导数、70位Decimal指数倾斜均值和三个步长的直接中心差分，并保存遗漏 V_eta 项的数值误差。

一般参数 theta 还会改变原子概率。沿用现有 full-law adjoint：风险倾斜权重乘各分支总导数，再加概率 law 项；eta 本身变化时还加 CE 的风险方向导数。将 eta 作为输入坐标并没有消除 encoder、生成器或 law 的求导任务。初始 eta_0 是指定偏好，训练过程不能通过任意改变它来冒充提高同一个目标。

## 5. 连续时间形式需要多一个状态漂移项

取实际折扣率 delta(t,s,a)≥0，A_t=exp(-∫delta du)，eta_t=eta_0 A_t，则 d eta_t=-delta eta_t dt。对于光滑测试值、既有短时生成元条件和有限强度 reset，继续区的相对单位形式为

\[
0=V_t+\sup_a\left\{
-c_U^a+b^a\cdot\nabla_sV-c_B^aV_B
+\tfrac12\mathrm{tr}(A^aD^2_{ss}V)
-\delta^a V-\delta^a\eta V_\eta
-\tfrac\eta2\| (\sigma^a)^\top\nabla_sV\|^2
+\int J_\eta(\Delta_e V)\nu^a(de)
\right\},\tag{3}
\]

其中矩阵 A^a=sigma^a(sigma^a)^T 是扩散协方差，与累计折扣标量 A_t 不同。J_eta(x)=(1-exp(-eta x))/eta，eta=0按连续延拓。本式仅对 reset 不另施加瞬时效用费、预算费或折扣跳跃的约定书写；有这些量时，原子分支必须完整替换。首次到达 reset 仍用其边界/renewal 条件。

(3)从已有局部生成元展开，再对新增有限变差坐标 eta 应用链式法则得到。额外的 -delta eta V_eta 来自累计折扣。若每步按外部状态重设风险，使用的是另一递归目标，其局部算子中无需加入这个累计状态。本文没有通过这个形式等式建立一般 HJB 比较原理或真实大模型最优解存在性。

## 6. 与当前 Hepta 路线的实作连接

第一步可采用 delta=0、固定 eta 的真实 NFE 目标：此时 eta 不变，现有指数矩 critic 的塔式关系完全适用。要研究随机墙钟目标，应在 HeptaRuntime 同一路径记录时间、实际成本、输出和后状态，critic 输入增加 eta，目标中的 child 使用 eta*D。

首次到达解析核把同一原子里的 tau、C、reset 和 child eta 一起积分。已有 full-law 导数中的 tau、折扣和后状态项需连接新的 eta 方向；仅把时长均值代入 critic 会丢失这些依赖。

HIA 可以将实际预算、模型时钟、实际时间、风险坐标定义为不同接口量。已通过的整数费用门只负责已验证的有限动作合法性与排序；浮点风险递推及训练参数链式项仍需各自实现和核对。

## 7. 冻结与验证范围

协议固定4种折扣 profile、5个风险值、2个物理预算；对所有可行固定策略比较递推与直接路径枚举，再核对全局最优值、风险零、折扣零、单位折扣、预算可行性、动作差异及折扣导数。算术验证不调用模型，不增加内容样本，也不产生训练收益结论。原始逐项记录与外层执行回执在运行后独立保存。

本参考原子的概率仅为1/2或1，精确归一。稳定CE的中心化写法在这一概率合约内使用；没有把接近归一的raw measure当作已归一概率。逐项CASES在每次比较后关闭文件写入，意外异常时保留已经完成的行，外层另记录真实退出；70位Decimal差值也在同精度上下文内计算。

来源：本仓 [event_control/DERIVATION_ZH.md](../event_control/DERIVATION_ZH.md) 的特殊塔式关系；[CONTINUOUS_CONTROL_DERIVATION.md](../CONTINUOUS_CONTROL_DERIVATION.md) 的联合CE生成元和完整law导数；[first_passage_sensitivities/DERIVATION_ZH.md](../first_passage_sensitivities/DERIVATION_ZH.md) 的时长、预算与风险敏感性。新增部分是本文件中的有限路径推导、风险状态参考实现及其直接枚举核对。
