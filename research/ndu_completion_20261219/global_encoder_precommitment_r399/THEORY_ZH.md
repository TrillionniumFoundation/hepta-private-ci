# 全局终值 NDU 与近似 encoder 的误差接合

状态：条件数学推导。接续已发布的两参数嵌入与本轮encoder定理；没有新增模型、求解器、H/HIA或资格菜单。本文补齐两份定理之间的全局终值接口，不把逐层嵌套NDU当作用户原目标。

## 1. 已读原件与统一记号

原GLOBAL_NDU_TWO_PARAMETER_CONTROL_V2_ZH.md：11613 B / e0e38a1f948e3fdb29cbad8fdefb5e7be2a05f571c43f804a1d2fe6b0779cc40；完整包de3b844970b2bb91a221029c95bacbf045884ac9。
原global_ndu_embedding.py：7665 B / 32a6ee97fa5073e332711003953eaeb74aee3085c917d5d4fe542bd910af4ae8；合同3858 B / 82d262e024f7d4ec7210a4352858feb1d3027ca19e1dcb05608b0b809bf1566e。
encoder主文：27201 B / 93e78a0e05d0e135dc1faa0f544f7047be0ac076abce7b3dc566a3f0d94fd4f7。以上均已全文读回。

固定同一初始输入law、同一完整策略类与episode终值净收益Y。所有实际、抽象及中间比较终值均在共同[L,U]，D=U-L。沿用原全局文：

\[
J(Y)=EY-b\delta\{\sqrt{1+\operatorname{Var}(Y)/\delta}-1\},
\quad b\ge0,\quad\delta>0.
\tag{1}
\]

对应encoder文d=delta、beta=b*sqrt(delta)，其单调条件等价于bD<=1。确定平移不改变风险项，支持条件使用范围宽度D。

固定rho=(eta,lambda)，eta∈[L,U]、1<=lambda<=Lambda，Lambda覆盖sqrt(1+D²/(4delta))：

\[
u_\rho(y)=y-\frac b{2\lambda}(y-\eta)^2,\quad
c_\lambda=b\delta-\frac{b\delta}{2}(\lambda+\lambda^{-1}),
\quad G_\rho(Y)=E u_\rho(Y)+c_\lambda.
\tag{2}
\]

原文已证明J=max_rho G、精确差恒等式和二阶网格误差，本文不重复这些结论。

## 2. 状态、事件与合法策略前件

真实可观察历史h映射到s=phi_t(h)。时间、预算/未决费用、累计净值、输出前缀或必要belief、reset余量、参数版本与rho按实际合同进入状态。rho也可保存在不可变episode上下文，但不得在中间条件状态重新优化。

随机费用与后继结果处于同一个联合事件kernel。费用通过累计状态进入最终Y，内层Bellman不能再次扣同一费用。STOP可转为保留真实净终值的吸收态，直到共同有限期限T，包含停止费和缺失输出评分。

采用有限非空动作标签、可测合法菜单与kernel、标准Borel历史，并要求：

- 对应历史的完整合法动作合同一致；费用近似不能掩盖budget action mask不同。
- 有共同事件投影，包含后继抽象状态、累计量和停止标记。
- 全部拟比较策略可达历史与动作上，真实投影条件kernel与抽象kernel的半L1 TV误差至多tau_t。
- 终值必须由末端抽象状态读出：bar Y=bar r_T(s_T)，并对每个拟比较策略可达的真实历史h_T统一满足 |Y(h_T)-bar r_T(phi_T(h_T))|<=epsilon_Y。二者及中间比较值均在[L,U]；任何随机终值观测已纳入最后一个联合事件kernel及末端状态。
- 拟交付抽象策略的lift合法；完整历史最优另要求历史策略可拼接，且包含内层采用的可测选择。

如果最终评分依赖当前编码已丢失的历史，必须将该历史所需的累计量或完整投影历史加入s_T，并在每一步保持相应状态更新。仅有完整投影路径上的某个评分函数，不能直接取得第5节当前状态Markov策略的结论。例如先揭示公平比特B、随后编码忘掉B、最后选择a且Y=-1{a≠B}：投影转移可以精确，但记忆策略与遗忘策略的值仍相差1/2（b=0）。上述统一末端读出前件排除此例。

各TV误差tau_init、tau_t取[0,1]；已有上界超过1时先截为1，再代入乘积耦合式。

若终值评分误差至多e_T，每步同事件费用/净增量误差至多c_t，可取epsilon_Y=e_T+sum c_t；这要求累计状态和停止合同按同一轨迹接合。独立费用样本或仅费用均值不能给此界。

初始输入投影law不同则另计tau_init，相同输入law时为0。更换prompt分布不能继续默认0。

## 3. 固定抽象策略的轨迹law误差

固定抽象策略bar pi及其真实lift。当两个抽象事件历史相同，动作相同。有限事件空间或存在相应可测最大耦合时，

\[
\tau_{\rm path}\le1-(1-\tau_{\rm init})\prod_{t=0}^{T-1}(1-\tau_t).
\tag{3}
\]

证明：初始历史以至少1-tau_init的概率匹配；条件于此前始终匹配，第t步以至少1-tau_t的概率继续匹配。相乘得到不分离概率，再用耦合不等式。实际投影kernel若还依赖同一编码纤维中的历史，其条件混合仍由uniform TV界控制。

不采用最大耦合时，逐步kernel的TV收缩和三角不等式仍给

\[
\tau_{\rm path}\le\min\{1,\tau_{\rm init}+\sum_t\tau_t\}.
\tag{4}
\]

本节只比较同一个抽象策略；没有把依赖额外真实历史信息的任意策略当作相同策略。有限数据中出现同一编码也不是uniform kernel前件的证明。

## 4. 固定策略的全局NDU误差

先在实际轨迹law内以同事件bar Y替换Y；bD<=1时，encoder文的同law非扩张性给误差epsilon_Y。再固定bar Y函数，替换完整投影轨迹law。代入beta=b*sqrt(delta)：

\[
K=D+\frac{bD^2}{2},\qquad
|J_{\rm real}(lift(\bar\pi))-J_{\rm abs}(\bar\pi)|
\le E_J:=\epsilon_Y+K\tau_{\rm path}.
\tag{5}
\]

delta从这个归一化下的统一TV常数中消去，不表示目标、最优lambda或风险偏好与delta无关。

bD>1时不能沿用系数1。沿同law值扰动的导数绝对权重给C=1+bD，可安全使用E_J=C*epsilon_Y+K*tau_path；这不宣称逐点单调。

只比较同一抽象策略集合及其合法lift时，统一(5)给最优值差至多E_J；抽象epsilon_abs近最优策略lift的损失，相对于该lift集合真实最优，至多2E_J+epsilon_abs。不能将lift集合默默改成全部真实历史策略。

## 5. 全部历史最优：接入原两参数内层

固定rho，

\[
u_\rho'(y)=1-\frac b\lambda(y-\eta).
\]

由lambda>=1和|y-eta|<=D，

\[
|u_\rho(y)-u_\rho(z)|\le C|y-z|,
\quad C=1+bD,\qquad
\operatorname{osc}_{[L,U]}u_\rho\le K=D+\frac{bD^2}{2}.
\tag{6}
\]

振幅界分别控制线性项D和平方项D²，不要求u单调。同rho比较时c_lambda完全抵消。

所有费用已进入终值累计状态，内层是普通期望终值控制。continuation、逐动作期望和最优值均在u的共同最小/最大区间内。终值误差至多C*epsilon_Y，每层kernel误差至多K*tau_t。相同动作菜单的Bellman后退归纳给

\[
\left|\sup_{\pi\in\Pi_{\rm hist}}G^{\rm real}_\rho(\pi)
-\sup_{\bar\pi\in\bar\Pi}G^{\rm abs}_\rho(\bar\pi)\right|
\le E_G:=C\epsilon_Y+K(\tau_{\rm init}+\sum_t\tau_t).
\tag{7}
\]

Pi_hist是声明的可拼接历史类，bar Pi包含内层可测Markov选择。上式对共同rho域统一有效，取上确界并用原精确嵌入：

\[
\left|\sup_{\pi\in\Pi_{\rm hist}}J^{\rm real}(\pi)
-\sup_{\bar\pi\in\bar\Pi}J^{\rm abs}(\bar\pi)\right|\le E_G.
\tag{8}
\]

对实际交付的抽象epsilon_abs近最优策略，再用固定策略误差(5)：

\[
\sup_{\pi\in\Pi_{\rm hist}}J^{\rm real}(\pi)
-J^{\rm real}(lift(\hat{\bar\pi}))
\le E_G+E_J+\epsilon_{\rm abs}.
\tag{9}
\]

这里不无依据地把全历史策略界写成2E_J；固定策略轨迹耦合与全历史Bellman分别承担一项。共享theta网络若不能表示内层选择，仍需单独的表示/优化差。

## 6. 与网格、估值和数值界合并

原全局文给

\[
\epsilon_{\rm abs}\le E_{\rm grid}+\epsilon_{\rm inner}+2E_{\rm eval},
\qquad E_{\rm grid}=\frac b8(h_\eta^2+\delta h_\lambda^2).
\tag{10}
\]

将(10)接入(9)。epsilon_inner针对同一抽象策略类的全程可执行策略；E_eval同时覆盖数据选择后的全部候选。数值区间若已计入E_eval，不再重复添加；同一统计law误差也不能一面计入E_G/E_J，一面再次计入E_eval却误称各项独立。

可用更直接的区间选择：每个网格点有内层最优上界U_rho及实际候选目标下界L_rho，选择最大L_rho。抽象全局差至多

\[
E_{\rm grid}+\max_\rho U_\rho-\max_\rho L_\rho.
\tag{11}
\]

L对应实际交付候选，U对应同一类内层最优，训练loss不能充当U。

## 7. 全局读出只作用一次

固定rho后，内层线性期望Bellman没有逐层g；u只作用终值，c_lambda只加一次。因此(7)累积kernel误差，没有prod L_t。

最终公共读出若为严格递增H^{-1}，它在全局J后只作用一次；共同根域H'>=m_H>0时，最终误差最多除以m_H一次。每层再应用H^{-1}属于另一嵌套目标，可能出现encoder文的乘积放大，不能使用这里的界。

共同rho还须在初始输入期望外选择：

\[
\sup_\rho\{E_X[V^\rho_0(E(X),A_0)]+c_\lambda\}.
\]

每个输入另挑rho通常变成E_X[sup_rho{V+c_lambda}]，目标已经改变。一个固定prompt实验不能验证跨prompt总体目标。

## 8. 执行接口与当前实证边界

可复用既有global_ndu_embedding.py的有理二次终值核及网格误差核。复用时继续满足原接口：b∈[0,4]、delta∈(0,4]、[L,U]位于[-4,4]、1<=lambda<=64；每轴网格至多17点，输入与中间有理数至多256位，checked运算至多8192次。网格末端仍须实际通过lambda_max²>=1+D²/(4delta)检查。纸面允许的更大参数域或Lambda，不自动取得该有限核的可执行性；超域保持拒绝。新增接合字段是固定episode rho、累计状态、输入law、完整动作合同、E_G/E_J来源和单位。未知tau、真实费用、epsilon_inner或E_eval保持UNKNOWN。

HIA可实现state codec、外层有理参数、动作/预算执行、累计费用、原二次核和严格收益门。执行正确性不能提供真实转移law或统计覆盖。最终严格优势仍需两边所有真实成本和同一目标。

当前视频34窗口经验曲线及图像/语音Machine32没有测得这里的uniform kernel、全历史内层gap或真实账单，不能把这些量填0。本补充提供完整条件接合；独立逐式审查与实际校准分别保留。
