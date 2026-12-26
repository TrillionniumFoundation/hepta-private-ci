# Baseline 锚定左新/右旧：失败选择偏差、同 μ 预算与递归 NDU 运输
版本 v1；会话源码，尚未持久化；不改任何已冻结菜单、拆分、α、质量门或旧实际。无模型、H、宿主、Git 或候选执行。

## 1. 先固定实际比较对象

固定同一个经验/任务 law P、同一个任务 epoch、同一个根输入 I、同一个标签评估协议。μ 是预先固定的根权重，整条路径一直使用该 μ。baseline 的完整已付输出为 B=(L0,R0)，拟议成功输出为 A*=(L1,R0)。L1 是相同模型/停止状态/新头/算术顺序下的潜在成功结果；若某输入根本没有这个合法潜在结果，必须另用边界损失上界，不能从缺失样本推造它。

令 S 为可选新头成功且通过全部输出/身份检查的事件，F=S^c。第一层定理限于真正的 failure-inclusive 锚定域：
- S 上提交 (L1,R0)；
- F 上仍真实返回 (L0,R0)，而非只在内存/日志里曾拥有它；
- 标签与质量评分保持同一协议；不因失败把样本删掉或改成“只在成功条件下”评分；
- 这里先比较质量 reward，不把新头成本假设为零。

S 可依赖公开输入、计算值、机器状态及其历史。它不读标签不意味着它与质量改善独立。下面的恒等式不使用独立性。

若存在无法返回 baseline 的 crash/deadline/delivery 失败，记为 D，并保留真实 failure payoff/risk。它不属于 F 上的精确锚定合同；第 5 节另计。原 baseline 本身失败也要用原失败 payoff，与实际发生的共同前缀耦合，不能只抽出 baseline 成功的条件分布。

## 2. 失败选择的准确恒等式

对任一固定 μ，令 m0=exp(-η r0)、m1=exp(-η r1)、Δ=m1-m0。实际质量矩为
\[
m_A=m0+1_S\Delta,\qquad
\Delta M_A(\mu)=E_\mu[\Delta]-E_\mu[1_F\Delta]. \tag{F1}
\]
因此若理想成功候选已有上界 EμΔ≤Uμ，定义被失败移除的正收益
\[
B_M(\mu)=E_\mu[1_F(-\Delta)_+], \tag{F2}
\]
则
\[
\Delta M_A(\mu)\le U_\mu+B_M(\mu). \tag{F3}
\]
证明：把 -Δ 分成正部与负部，逐样本有 -1_FΔ≤1_F(-Δ)+，再取同一 μ 期望。若 F 只落在改善样本上，界取等；若 F 也消除了损害，忽略该好处只使上界保守。□

结论：对所有根顶点逐一证明 Uμ+B_M(μ)<0 即保留严格 joint-moment 改善；不能只核一个 uniform 平均失败率，也不能在每个内部节点另选最坏 μ。误差、失败与改善必须在同一 law/输入绑定上。若 Uμ 是向外区间上端，其方向不变；不能把区间下端当已知真实收益。

### 2.1 当前二输出 η=5 的精确因子

定义错误 eL0,eL1,eR∈{0,1}，dL=eL1-eL0，r=(correct_L+correct_R)/2，t=exp(-5/2)。右输出相同给
\[
\Delta=dL\,(1-t)t^{\,1-eR}. \tag{F4}
\]
逐一核 dL=-1,0,1 即得；不用假设左右错误独立。令 c0=t(1-t)、c1=1-t，0<c0<c1<1。于是
\[
B_M(\mu)=
c0\,P_\mu(F,dL=-1,eR=0)+
c1\,P_\mu(F,dL=-1,eR=1). \tag{F5}
\]
同一左错误变化若发生在原右已错的样本，其 joint-moment 权重更大。只用左错误净计数不能一般识别 joint moment。

左风险有
\[
E_\mu[dL_A]\le U_{L,\mu}
+P_\mu(F,dL=-1),\qquad dL_A=1_SdL. \tag{F6}
\]
右风险在精确锚定域上逐样本为 0。joint 改善与左风险不恶化是两道不同门；不以其中一个推另一个。

### 2.2 无新 exp/log 的粗预算

若已有统一 failure 上界 fμ≥Pμ(F)，则 B_M(μ)≤c1 fμ≤fμ，左风险损失≤fμ。给定已认证 Uμ≤-κμ<0、UL,μ≤-mL,μ：
\[
f_\mu<\kappa_\mu,\qquad f_\mu\le m_{L,\mu} \tag{F7}
\]
是不用新指数调用的充分条件。保守而非必要。若已有正确向外 t 区间，可用 c1 上端改善第一界；不能把一次未见故障当概率上界 0。

由于本质量 reward∈[0,1]，M0(μ)≤1。若 ΔM_A(μ)≤-κ'_μ<0，则
\[
CE_A(\mu)-CE_0(\mu)
=-\eta^{-1}\log(1+\Delta M_A/M0)
\ge \kappa'_\mu/(\eta M0)\ge\kappa'_\mu/5. \tag{F8}
\]
这是每个同 μ 的下界，不是把 uniform root_CE 改名为 worst-μ。若 utility 已包含费用而可能为负，则不能再用 M0≤1；需另给 M0≤Mbar，结论改为 κ'/(η Mbar)。

### 2.3 从 uniform 失败率到原根族

原根族为 μ_i=(1-ε)U_n+εδ_i，ε=1/512。令 f_j=P(F|I=j)。准确上界是
\[
\sup_{\mu\in W}P_\mu(F)
=(1-\varepsilon)\bar f+\varepsilon\max_j f_j
\le(1-\varepsilon)\bar f+\varepsilon. \tag{F9}
\]
不能把 uniform 的 \bar f 原样用于每个 μ。更精确地，对每行可证的 lost-benefit 上界 b_j，逐顶点用 (1-ε)mean(b)+εb_i 与同一个 U_i 相加，避免把两个不同顶点的极值称为同一精确值。

## 3. 固定有限数据上的精确 adversarial failure 预算

若潜在结果已逐字固定，每行 Δ_j 和费用/标签来源都不变，最多有 k 行可选新头失败，但失败可任意偏向改善行。定义 g_j=(-Δ_j)+。对顶点 μ_i：
\[
\sup_{F:\ |F|\le k}\Delta M_A(\mu_i)
=\sum_j\mu_{ij}\Delta_j+
\operatorname{TopKSum}_j(\mu_{ij}g_j). \tag{F10}
\]
证明：失败损失是 Σ_{j∈F}μij(-Δj)，最大化时不选负项，取最多 k 个最大正项。所有 F 与所有 μ 两个有限最大值可交换；这不是让运行时每节点更换 μ。若预算是 Σ f_j≤k、0≤f_j≤1，整数 k 的极点仍给同式；非整数 k 再取下一项的相应比例。□

若 Δ 只以共享指数的区间给出，TopK 用已证正收益上端仍给保守上界；要称紧界需按同一指数参数保留相关性和排序条件。单独对理想 Δ 和失败补偿取不同端点不保证紧，但只要方向正确仍安全。

### 3.1 最小严格反例：fallback 可以反转所有根门

三个等权公开输入，右均正确；dL=(-1,-1,+1)。可选新头仅在前两行失败并返回 baseline，即 S=(0,0,1)。所有变化都乘共同 c0>0。理想 uniform ΔM=-c0/3，实际却+c0/3。原ε=1/512根族的最坏顶点分别为
\[
\sup_\mu\Delta M_*=-127c0/384<0,\qquad
\sup_\mu\Delta M_A=257c0/768>0. \tag{F11}
\]
左风险也从改善反转为恶化；右仍相同。失败可以由与标签相关的公开运行分支触发，完全无需 policy 读取标签。故“失败就fallback”本身不保持平均改进。

### 3.2 Root 已给经验诊断的有限解释

Root 已独立报告固定 cal128 anchor：95 改善、4 损害、29 不变；改善中 12 行原右错、83 行原右对。其逐同μ顶点计算给出：最坏删除90条改善后，左风险上界 -383/65536，joint-moment 上界
\[
-383\,c0/65536<0;
\]
删除91条存在 +c0/512 的 witness。这里把这些数标作 Root 已提供的精确保存数据诊断，本作者没有重读大原件或执行它们。

这正是 (F10) 的一种有限预算，不是90/128的总体机器失败概率保证。它要求同一潜在输出、全部失败仍返回原 baseline pair、原 μ/标签/数据不变；没有控制真实故障和成本，更不能改写当前已暴露 test 的统计地位。允许的故障集合、deadline与恢复机制仍须实际实现和验证。

## 4. 一般递归 NDU：必须运输同一个失败损失

固定一个真实 root law；若要对多个 μ 的一般递归值作比较，逐个使用各自完整固定 law，绝不在内部换 μ。以下不是 terminal moment 等价声明。

在共同过滤/噪声/时间耦合下，把理想候选 I 与实际失败策略 A 的状态和已终止模式显式带入相应 driver。若结束时刻不同，只有在原合同允许以 absorbing mode 延伸到共同 T 后才能这样写；没有合法 lift/耦合时，下式的 driver 缺陷本身尚未建立。采用连续主文已明确的 usual filtration、无共同跳的正交 mark、完整表示、Lipschitz/不变盒及比较条件。两个 BSDE 为
\[
Y^j_t=\xi_j+\int_t^T\widetilde f^j(s,Y^j,Z^j,Q^j)ds-\text{对应共同鞅积分},\quad j=A,I.
\]
自然 reset 的 J 差必须在完整 \widetilde f 中；不能只比较裸 f。

沿实际 A 的 driver 线性化，定义
\[
d_t=\widetilde f^A(t,Y^I,Z^I,Q^I)-\widetilde f^I(t,Y^I,Z^I,Q^I).
\]
在单段中令 a,D,γ 为线性化系数，γ_r≥-1，并定义非负正运输
\[
d\Gamma_t=\Gamma_{t-}[a_tdt+D_t\,dW_t+\sum_r\gamma_{t,r}d\widetilde N^r_t],\quad\Gamma_0=1. \tag{F12}
\]
同一真正解的乘积公式给
\[
Y^A_0-Y^I_0
=E[\Gamma_T(\xi_A-\xi_I)+\int_0^T\Gamma_t d_tdt]. \tag{F13}
\]
若有有限个已对齐的显式 J 边界，Γ在其后乘实际 J 的非负差商，另加每个边界的 incoming Γ 乘边界差。这里“对齐”须通过同一可执行停止/边界合同或已证明的 lift；不能把不同 first-passage 几何直接当相同边界。

### 定理 F（failure-inclusive 递归改进门）

设理想候选相对 baseline 已有同任务的真实改进下界 g。若 terminal 损失、driver 缺陷及各显式边界缺陷满足
\[
B_{\rm NDU}\ge
E[\Gamma_T(\xi_I-\xi_A)_+
+\int_0^T\Gamma_t(d_t)_-dt
+\sum_e\Gamma_{\tau_e^-}(\delta J_e)_-], \tag{F14}
\]
则
\[
Y^A_0-Y^0_0\ge g-B_{\rm NDU}. \tag{F15}
\]
证明：式(F13)及其有限边界乘积式逐项删去有利项，再加理想候选下界 g。所有权重非负，所以方向保持。任何失败、费用或边界项未知时，不得记作 0。□

若质量差只在 F 上回到 baseline，则 terminal 部分为 E[Γ_T 1_F(\xi_I-\xi_0)+]。但 optional work 的时间、状态、fee 和失败标签可改变 d 或 J，即使返回同一个输出也未必只剩 terminal 部分。critic 对理想 g 的估计还需减旧/新 residual、模型、算术误差；“critic 自报正值”不是这里的 g。

### 4.1 什么时候失败概率能转成数值预算

单段或已展开真实时钟上，假设 L≥0、a≤L，|D|≤K_z，|γ_r|≤K_r，λ_r≤λbar_r，显式保序 J 的次数≤N、差商≤L*=max(1,max L_J)。则局部化后 Itô(Γ²)+Gronwall 给
\[
E\Gamma_t^2\le (L^*)^{2N}
\exp[(2L+K_z^2+\sum_r\lambdabar_rK_r^2)t]. \tag{F16}
\]
令 C2(t) 为右端平方根。若 terminal 不利差≤Aξ·1_F，则
\[
E[\Gamma_T(\xi_I-\xi_A)_+]\le Aξ\,C2(T)\sqrt{P(F)}. \tag{F17}
\]
对 |d_t^-|≤ε_t·1_{F_t} 同理用 ∫C2(t)ε_t sqrt(P(F_t))dt；有限边界用其真实停止时刻二阶矩或相应统一界。随机时长的收紧仍要使用同一 Γ 的联合运输，不能把两个独立 supremum 相加再当作同一个 Tε。

原 NF 的 y-only、无额外 q/z 依赖且普通自然跳 J=identity 的 profile，有 D=γ=0，所以 Γ≤(L*)^N e^{LT} 逐路径，概率损失可以线性界为 Aξ(L*)^N e^{LT}P(F)。一般 z/jump profile 只能在另证点态 Γ 上界时保留这种线性 p 界；(F17) 是可用的保守替代。bounded Y 不推出 Γ 的点态界。

### 4.2 一个达到概率加权障碍的明确例子

令 N 为 rate λ Poisson，T固定且 λT=log2；取共同 driver \widetilde f(q)=-λq、terminal ξ_I=1{N_T=0}，baseline terminal 0。γ=-1 满足非严格比较条件。理想解 Y^I_t=1{N_t=0}，故 Y^I_0=1。

令失败恰为 F={N_T=0}，失败时回 baseline，成功时原 ξ_I 也为0，所以实际 terminal恒0、Y^A_0=0。P(F)=1/2，但 Γ_T=2·1_F，损失 E[Γ_T1_F]=1，不是1/2。(F16)给 EΓ²=2，(F17)恰为 sqrt2·sqrt(1/2)=1。该反例有完整共同 filtration/terminal law；不靠改变 root μ，也不读取标签。它表明 terminal错误率的 p 预算不能不加正运输就移植到一般递归 NDU。

## 5. 零余量 right 门、成本与实际 fallback 能力

### 5.1 右输出 equality 是逐路径返回性质

在精确锚定域中 eR_A=eR0，所以任意 μ 的 right risk差为0。若另有 D 分支没有返回 baseline，且其失败评估把 right判错，则
\[
E_\mu[eR_A-eR0]=P_\mu(D,eR0=0)\ge0 \tag{F18}
\]
（这里其余分支仍完全锚定）。原 hard 门余量为0时，可接受需要该量严格等于0，不能因其“很小”就放宽。若 failure payoff不同，仍按实际 signed差核，不把(F18)误当普遍恒式。

因此先计算/保存baseline pair只是必要结构之一。还须证明给定失败域内它能被真实返回：包括预留交付的时间/预算、受控异常后的恢复入口、不得提交半个新pair、原始baseline输出身份不被覆盖。OS kill/掉电/外部传输失败不由普通函数catch保证；可将它们纳入原baseline同样的共同失败law或作为未闭D项，不得悄悄除去。保存在文件的baseline不是已向用户交付的baseline。

### 5.2 质量预算不覆盖新工作费用

若先完成原baseline pair，再额外计算一个新左head，则一般多花可选head/selector/校验/持久化工作，失败前已花部分也保留。其15维原操作、新F64头操作、真实时延/物理价分别记录；不能把已有离线paid words当线上新head已免费。

当质量门只评分r时，(F1)成立而费用是独立门。若真实utility为V=r-cost，令C0为两条耦合路径共同完成baseline阶段的实际utility单位费用，重新定义m0=exp[-η(r0-C0)]、Δ=exp[-η(r1-C0)]-m0及m_pre=m0+1_SΔ。此处Δ已含C0，不能不经重加权就沿用质量-only的U。对额外utility单位费用K≥0，则
\[
m_A=e^{ηK}m_{\rm pre},\quad
m_A-m0=1_S\Delta+(e^{ηK}-1)m_{\rm pre}. \tag{F19}
\]
\[
\Delta M_A(\mu)=E_\mu[1_S\Delta+(e^{ηK}-1)m_{\rm pre}]. \tag{F19a}
\]
若0<m_pre≤Mbar、K≤Kbar，可再加 (e^{ηKbar}-1)Mbar；否则须用实际同law期望上包。cost未知不能置0。即使K只依赖输入、两方案都有共同成本，跨根entropic聚合也会重加权，未必仍在原μ集合。

对于“完整物理成本不得高于baseline”的零余量门，若新方案真的在原全部工作上再加正成本且没有任何已证明节省，则该门本身不成立；质量改进不能抵消它。改变价格或接受阈值是新任务合同，不是修复数值门。

## 6. 可对接的最小接受接口（不新建执行框架）

输入保留三个互不混淆的层：
1. 固定数据/任务层：原baseline pair、潜在左新输出、共同标签/状态/decoder字节、μ顶点、原exp外包、旧失败记录；可用已有保存结果计算离线界，不声称执行新actor。
2. 可执行锚定层：baseline完整可用、返回/交付储备、optional head允许失败域、不可恢复D、实际操作与费用账、完整输出提交协议。此层不读标签；标签只用于离线(F4)–(F10)的风险核。
3. 数学接受层：逐μ的ideal interval U、lost-benefit预算、left风险预算、right锚定/实际D界；递归目标另给同Γ加权边界/driver缺陷和g下界。

只在所有必需层都有真实依据时输出相应质量/任务接受。无故障数据或可证明上界时，结果是“failure budget未闭”，不是f=0。仅经验cal通过不输出总体或未暴露test保证。没有physical cost依据不输出完整物理NDU接受。

线上顺序只能是：合法baseline完成并保留→检查可选工作与恢复储备→执行固定新左head→全部身份/finite/形状/阶段检查成功则原子地选择完整pair，否则走已定义baseline返回；不可恢复分支保留原失败。这里的“完整pair选择”不是声称文件系统两次写是原子事务；实现需按真实已有API的提交原语单独证明。

## 7. 最小有限检查计划，尚未执行

- C1：三输入 dL=(-1,-1,+1)，S=(0,0,1)，以c0为公共正符号，精确核(F11)的两个有理系数及right恒0。这直接否定无条件fallback平均改进。
- C2：固定κ=1/8、left margin=1/4、每μ failure bound=1/16、right完整锚定，核质量矩上界-1/16、left上界-3/16及同μ CE下界1/80；physical字段保持“未提供”，不因此整体通过。
- C3：两原子P=(1/2,1/2)、Γ=(2,0)、F=(1,0)，核EΓ=1、P(F)=1/2、加权损失1、EΓ²=2；它是§4.2的精确端点代数，不另模拟Poisson路径。

不重跑旧5/25或任何模型。若Root需要执行，先审固定源码/输入和工作帽，再单次纯算术；当前本文只交证明与固定输入。

## 8. 来源与状态

一般递归运输沿已交Root的连续NDU修订正文48979B/SHA9a1acdbbacfb5fba5c38d1d2ae54743e7bce78dba7b20427b34f778c00af28b9，其Git前身f7b9e6e6e21ef4c4c0af8b698d9036ba0a422291保留。上述证明仍自含给出失败方向与二阶矩界。

Root给出的anchor诊断及90/91边界只作为明确标注的已有经验数值；本作者未获取/重算新的cal/test数组，没有据其调整head、步长或候选。Git仍暂停；本文件、合同和检查计划只存在会话store，不冒称immutable Git保存或独审通过。
