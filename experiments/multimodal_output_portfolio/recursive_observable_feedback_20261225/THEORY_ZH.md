# 可见反馈下的一般单调递归 NDU：belief、内生偏好与有限预算

本片接续固定主线 `c85ff8b89a7111f5deb37e0c42434ab78dac2026` 的 NDU FBSDE 规范，以及研究快照 `887c7e8139cacac1f154e58485311b3a47608164` 的递归 QVI 和 conditional-target 接缝。新增内容是一般单调条件递归的有限 Bellman 结构，以及一个明确不可展平的离散参考例。原 QVI、原研究、已冻结校准模块均不修改。

## 1. 可见状态和唯一目标的联合更新

令完整可见状态为 `s=(x,H,z,P,B,k,required/completed outputs,J,versions)`，另有

\[
\beta=\mathcal L(Y,Z^{hidden}\mid\mathcal F_k).
\]

`H` 是完整细胞 carry，`z` 是生成状态，`P` 是内部可计算的偏好状态，`B` 是剩余预算。`J`、成功条件和可见信息合同固定。只有证明 encoder 充分时才可丢弃输入 memory。若偏好本身是未观察潜变量，就将其加入联合 belief，不能假装已知。

合法行动 `a` 的模型提供隐藏状态与真正可见结果类 `e` 的联合核：

\[
q_a(e)=\sum_{z,z'}\beta(z)K_a(z',e\mid z,s),\qquad
\beta'_{a,e}(z')=\frac{\sum_z\beta(z)K_a(z',e\mid z,s)}{q_a(e)}.
\]

仅对正概率结果类定义 posterior。所有不可区分的内部创新先合并；结果类包括实际可见 payload、状态、时钟及费用，不得包含只有模拟器知道的符号。静态目标 `Y` 整条轨迹只实现一次，不能在每个分支重新抽目标。

固定前向过程更新

\[
P'=F_P(P,s,a,e),\quad B'=B-c_{physical}(s,a,e),\quad s'=F_S(s,a,e,P',B').
\]

偏好因此可随真实状态、耗费和反馈内生变化；其更新合同不能由控制器任意重写。若有未观察随机费用或历史效用，belief 一般还需保留它们与目标的联合关系，普通目标 posterior 不自动充分。

## 2. STOP 与条件递归 Bellman

合法 STOP 要完成全部必需输出且留有最终解码预算。对一个实际解码选择 `d`，其终端值为

\[
T(s,\beta,d)=\mathcal T_{J,P}\left(\mathcal L(G_J(s,O,Y)\mid s,\beta,d)\right).
\]

这里使用 `β(dz)D_d(dO|z,s)` 的真实联合律；只有已成立条件独立时才能相乘两条边缘。**未知目标先在该停止节点内整合**，再进入上一层递归。选择 `d` 只读可见状态，不能先按真实目标逐个优化后再混合。

对 continuation 注册固定条件聚合器 `A_(s,β,a)({q_e,v_e})`，即时效用、持续时间及费用按该 profile 放到原发生位置。要求它对所有 continuation 坐标单调；它可以非线性、非现金平移，且不必是 terminal CE。一般 Z-driver 的某个离散化是否单调，需要另证，不能由“用了神经网络”推出。

有限 Bellman 为

\[
V_k(s,\beta)=\max\left\{
\max_{d\in D_{stop}(s)}T(s,\beta,d),\quad
\max_{a\in A_{continue}(s,B)}
 A_{s,\beta,a}\left(\{q_e,V_{k+1}(s'_e,\beta'_e)\}_e\right)
\right\}.
\]

截止时只允许合法 STOP；无完整可行结果应返回 unavailable。行动须按声明的支持分支满足硬预算，不能拿平均预算替代路径预算。

**有限最优性证明。** 假设菜单有限、状态充分、值有限、聚合器单调。终端层取最大值支配任一合法终端政策。若下一层 V 支配所有可见政策的 continuation，则单调性使本层每个行动的 V-backup 支配该行动下的政策值；再取行动最大值即支配所有政策。逐状态取达到最大值的行动，并在每个实际结果类采用下一层最大化政策，便达到等号。由后向归纳，得到声明的有限模型、菜单与信息类内的全局最优可见政策；不涉及未知神经模型或全参数全局最优的断言。

若本层 continuation 的 sup 范数 Lipschitz 常数为 `L_k`、局部求值误差为 `ε_k`、STOP 误差为 `δ_k`，则

\[
E_k\le\max\{\delta_k,\epsilon_k+L_k E_{k+1}\}.
\]

必须使用实际 `L_k`。既有耗散隐式核的收缩性质不能自动扩展到任意递归偏好；偏好、belief 或物理转移误差另计。

## 3. 风险与跨期替代真正分离的非 entropic 实例

取严格正效用值，定义风险聚合

\[
R_\gamma(q,v)=(\sum_e q_ev_e^{1-\gamma})^{1/(1-\gamma)}
\]

以及时间聚合

\[
A_{\psi,\delta}(c,R)=[(1-\delta)c^\rho+\delta R^\rho]^{1/\rho},
\qquad\rho=1-1/\psi.
\]

`γ=1` 时用几何均值 `exp(Σq log v)`；`ψ=1` 时用 `c^(1−δ)R^δ`。完整 continuation 是
`A_(ψ(P),δ(P))(c(s,a),R_(γ(P))(q,V'))`。`γ>0` 决定条件风险，`ψ>0` 决定跨期替代，`0<δ<1` 是时间权重。这是 Epstein–Zin 型离散递归的明确实例；正域、质量到正效用的映射及费用位置均是合同，不能事后平移奖励并声称目标未变。

对正概率子节点，

\[
\partial_{v_e}R=q_e(R/v_e)^\gamma>0,\qquad
\partial_R A=\delta(A/R)^{1/\psi}>0.
\]

因此满足 Bellman 单调性。完整 child credit 是两者乘积，一般不合为1。训练时还需保留 `γ(P),ψ(P),δ(P)` 对当前偏好状态的链和 `P'` 的转移链，以及 actor-state、概率/likelihood、encoder/生成器的既有反向链。冻结映射权重不等于 detach 其状态输入。

确定性 continuation 的风险均值就是自身，不依 γ；随机 continuation 才由 γ 调节风险。在确定性 `c=1,R=9,δ=1/2` 下，`ψ=2` 给 A=4，`ψ=1/2` 给 A=9/5，说明跨期替代另有独立作用。

## 4. 同终端 law、同流量，信息时序给出不同值

保持 `c0=c1=1,δ=1/2`，终端 `Y∈{1,9}` 等概率。中间期前揭示与最后才揭示的中间风险值分别是

\[
E=R_\gamma(A(1,Y)),\qquad L=A(1,R_\gamma(Y)).
\]

取 `γ=ψ=2`，风险聚合是 harmonic mean，时间聚合是平方根均值的平方：

\[
E=HM(1,4)=8/5,\qquad
L=(1+\sqrt{9/5})^2/4=7/10+3/(2\sqrt5)<8/5.
\]

再经过同一个根时间聚合，完整根值分别为 **1.2824555320** 和 **1.1781152949**。物理终端 law 和两期确定流量相同，任何只依赖这份终端 law 的单一 CE 都无法表示该差异。

取 `γ=ψ=1/2`，中间 E/L 恰好交换，完整根值约 **1.1564101584** 与 **1.2307692308**，强制早揭示降低偏好值。取 expected-utility 对齐条件 `γ=1/ψ=2`，两种中间值均为9/7，根值均为9/8。因此一般递归偏好不能无条件套用“更多信息价值非负”；若允许不接收信号并保持原 filtration 合同，则可以保留原政策。仅在更丰富 filtration 下忽略行动信号，不自动恢复旧评价时序。

## 5. belief、有限预算和内生偏好的可执行例

参考代码使用静态目标 `Y∈{0,1}`，实际输出 `d∈{0,1}`，固定终端结果效用为正确9、错误1。STOP 消耗1个物理单位；QUERY 消耗1并保留 STOP 的1。预算最大3，故最多两次信号。

信号准确率固定为 `a∈{1/2,4/5,1}`，多次信号给定同一个 Y 后独立。`a=1/2` 是目标独立噪声，posterior 精确不变。内生偏好 `P∈[0,1]`，固定参数映射 `γ(P)=1+P,ψ=2,δ=1/2`，反馈后 `P'=(P+o)/2`；对照保持 P 不变。QUERY 的正流量效用固定0.9，其中声明的0.1费用出现一次，物理单位另报。

prior=1/2、P=1、预算2时：

| 信号 | 偏好过程 | 最优选择 | 递归值 | 实际正确率 | 平均物理单位 |
| --- | --- | --- | ---: | ---: | ---: |
| a=1/2 | 固定或内生 | STOP | 1.8 | 1/2 | 1 |
| a=4/5 | 固定 | QUERY 后依信号输出 | 1.9729072235 | 4/5 | 2 |
| a=4/5 | 内生 | QUERY 后依信号输出 | 2.1542633989 | 4/5 | 2 |

后两行是不同偏好合同，utility 数值之差不代表生成质量提高，外部正确率和实际单位相同。相对于同一合同的 STOP，真实信号给出的动态优势则是该构造模型里的严格可执行优势。

代码给出 Bellman 与独立完整 contingent-policy 枚举。后者按全部历史重建一次隐藏目标的联合 law，不调用 Bellman 的 Bayes helper；预算1/2/3分别有2/6/38个可见政策。它是有限数学参考，不是自然媒体或已部署 Hepta 网络的训练收益。

## 6. 接入位置和来源

原 shared encoder 与完整 carry 保持不变；新增真实反馈 adapter 产出可见结果类、joint posterior 和前向偏好状态，预算 owner 先筛合法行动。STOP 复用已资格的条件目标 terminal kernel；一般聚合器单独注册域、单位、单调性、导数及信息时序。有限已知模型可精确解，神经版本再训练 actor/critic 近似并以真实结果独立评价。这不要求每个 neuron 每步等待全局 FBSDE，也不自动证明连续时间收敛。

- [原 NDU_FBSDE_SPEC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/learning/NDU_FBSDE_SPEC.md)，已读 blob `d7ecc62df03eb1cf9456787b5cc7d916c414b258`。
- [递归 QVI 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/887c7e8139cacac1f154e58485311b3a47608164/experiments/multimodal_output_portfolio/hepta_recursive_control_20261225/QUALIFICATION_RESULTS_ZH.md)。36项差分及其适用范围是原工作，不记为本次结果。
- [未知目标条件律计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/887c7e8139cacac1f154e58485311b3a47608164/experiments/multimodal_output_portfolio/hepta_conditional_target_law_20261225/PLAN_ZH.md)。本片延续其先条件化再递归的合同。
- Epstein–Zin, *Substitution, Risk Aversion, and the Temporal Behavior of Consumption and Asset Returns: A Theoretical Framework*, Econometrica 57(4), 937–969, 1989：[作者原文](https://people.bu.edu/lepstein/files-research/EZ1989.pdf)。递归偏好与参数分离是成熟理论，本片给出针对当前反馈接缝的具体构造与程序。
