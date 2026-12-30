# Retained-policy S23：允许外层最优策略切换的严格改进界

状态：完整证明与执行合同，SOURCE_ONLY。未运行新的模型、jet、训练、采样、求根或 provider；
不修改 R363／native QVI 既定菜单。下面的误差和曲率均为需要真实证书的量，不预填数值。

## P1. 目标及前件

对真实待更新参数 θ 和完整可行策略 π，Jπ(θ) 使用同一初值、完整 encoder、
transition、概率律、STOP／终端规则、成本及 NDU 聚合。它不是 critic 自身输出，
也不是一条 visited rollout。完整策略须规定所有可达状态／历史上的控制和随机化。
E_x[conditional NDU_x] 与 single NDU over mixed input/output law 是不同合同，不能混用。

固定策略集合 Π，令 J*(θ)=sup_{π∈Π}Jπ(θ)，不要求 supremum 被达到。
保留当前完整策略 π0，实际更新 d，θt=θ+td，0≤t≤1。需要：

1. 同一个 π0 在全段可行，性能及策略集合的合同固定。
2. f(t)=Jπ0(θt) 在 0 可微且有整段余项
   f(1)−f(0)≥f'(0)−K(d)/2。充分条件是 f' 绝对连续、a.e. f''≥−K(d)。
   特别地，整段 ||∇²Jπ0||op≤L 给出 K(d)=L||d||²。
3. ||ghatπ0−∇Jπ0(θ)||≤e，e 包含真实 law credit、encoder、anchor 和数值误差。
4. 旧点 0≤J*(θ)−Jπ0(θ)≤ε。

随机前件须在同一个明确联合成功事件上成立；同批自适应策略选择需要统一事件，
跨轮次另行累计失败概率。这里只给该事件上的确定性结论。

## P2. 主定理：不对 sup 求导

\[
\begin{aligned}
J_{\pi_0}(\theta+d)-J_{\pi_0}(\theta)
&=f'(0)+\int_0^1(1-t)f''(t)\,dt\\
&\ge \nabla J_{\pi_0}(\theta)^\top d-\tfrac12K(d)\\
&\ge \widehat g_{\pi_0}^\top d-e\|d\|-\tfrac12K(d).
\end{aligned}
\tag{P2}
\]
第一行用于绝对连续导数的充分条件；若直接证明余项，直接从第一条不等式起用。
保留 π0 可行使 J*(θ+d)≥Jπ0(θ+d)，旧 gap 使 J*(θ)≤Jπ0(θ)+ε，因此
\[
J^*(\theta+d)-J^*(\theta)
\ge \widehat g_{\pi_0}^\top d-e\|d\|-\tfrac12K(d)-\epsilon .
\tag{P3}
\]
不需要 J* 可微、最优策略唯一、最优策略在段内不切换，也不需要存在 exact argmax。
仍然需要 π0 自身的余项；冻结策略规则不意味着该规则内部的 STOP／first-passage 光滑。

## P3. 旧 gap 的可计算合同

**真实性能上下界。** 若 U*≥J*(θ)、L0≤Jπ0(θ)，取 ε=U*−L0≥0。
若 |Vbar*−J*|≤η*、|Jbarπ0−Jπ0|≤η0，则
\[
\epsilon=\overline V^*-\overline J_{\pi_0}+\eta_*+\eta_0.
\tag{P4}
\]
联合证书成立时该数必非负；若算出 L0>U* 或 P4<0，应报不一致，不能用截零掩盖。
可写 max(0,U*−L0) 作为非负记号，但必须另外检查上述一致性。
仅有被选策略的 value critic 准确，不能上界全 Π 的 optimum。

**统一策略误差和近似选择。** 若全部 π∈Π 同时满足 |Jbarπ−Jπ|≤ηc，
且 Jbarπ0≥supπ Jbarπ−δsel，则
\[
J^*\le\sup_\pi\overline J_\pi+\eta_c
\le\overline J_{\pi_0}+\delta_{\rm sel}+\eta_c
\le J_{\pi_0}+\delta_{\rm sel}+2\eta_c .
\tag{P5}
\]
故 ε=δsel+2ηc。π0 可以用同批数据选择，因为前件是统一事件；事后点误差不够。
若只覆盖有限 ΠM，另需 δcover≥J*−sup_{ΠM}Jπ，才可取
\[
\epsilon=\delta_{\rm cover}+\delta_{\rm sel}+2\eta_c.
\tag{P6}
\]
未知 δcover 就保留为 blocker。异方差时可用 U*=max_{ΠM}Uπ+δcover、L0=Lπ0。

**完整有限图的来源。** 若 qbar_v,a 对真正 optimal action value Q*_v,a 的误差
统一≤ηv，固定策略在每个完整节点近似选择误差≤δv，实际 backup 对 child values
的 Lipschitz 常数≤κv，则
\[
E_v\le2\eta_v+\delta_v+\kappa_v\max_{w\in child(v)}E_w,\quad E_{\rm terminal}=0.
\tag{P7}
\]
先用统一 ηv 比较两个动作在 optimal child values 上的值，再用 κv 换成 π0 的
continuation values，归纳取 ε=Eroot。STOP-only 的空 child max=0。
κv 必须是实际 NDU 的已证常数，不能擅自等同折扣；图须完整，且 Bellman／策略性能
合同须成立。无限图、未知动作覆盖或未校准 Q* 不会因此获得有限 gap。

## P4. 部署目标的两个不同合同

**比较两端 ideal optimum 对应的部署。** 若 i=0,1 两端
|Jdeploy(θi)−J*(θi)|≤ηd,i，则
\[
\Delta J_{\rm deploy}\ge
\widehat g_{\pi_0}^\top d-e\|d\|-\tfrac12K(d)-\epsilon-\eta_{d,0}-\eta_{d,1}.
\tag{P8}
\]
相同上界时额外扣 2ηd。旧点 critic 的 ηc 不能推出两端部署误差。
若只有单边 near-optimal 合同 J*−δd≤Jdeploy≤J*，更紧的是 ΔJdeploy≥ΔJ*−δd,1。
数值实现的双边误差仍须另按真实合同处理，不能与策略 gap 混用或漏算。

**直接比较当前部署 π0 与新部署。** 若新 π1 在新点有
Jπ1(θ+d)≥Jπ0(θ+d)−ζ，ζ≥0，则
\[
J_{\pi_1}(\theta+d)-J_{\pi_0}(\theta)
\ge \widehat g_{\pi_0}^\top d-e\|d\|-\tfrac12K(d)-\zeta .
\tag{P9}
\]
这里不扣旧 optimality gap ε；继续部署 π0 可取 ζ=0。
若两端实际实现对各自理想策略的误差为 ν0、ν1，再扣 ν0+ν1。
新点已证 Lπ1≥Uπ0−ζ 是一个 admission 条件；未校准分数不是。
保留 π0 fallback 可以实现该合同，但必须保持完整可行性、目标和全部成本相同。

## P5. 可计算的方向步长规则

输入：单位方向 u、e≥0、α0>0，以及覆盖整个 θ+[0,α0]u 的确定 L≥0。
a=ghatπ0·u−e，εeff≥0 是所选合同的全部加性扣项：
P8 用 ε+ηd,0+ηd,1；P9 用 ζ+ν0+ν1。需要
\[
B(r)=ar-\tfrac12Lr^2-\epsilon_{\rm eff}>0,\qquad 0<r\le\alpha_0.
\tag{P10}
\]
全部输入必须有限且证书有效；缺失／负的误差上界、无有效正半径、未认证 L 都返回失败。

- a≤0：B(r)≤0，对该下界不存在可认证正步；不证明真实目标没有其他改进。
- a>0、L=0：正区间 r>εeff/a。截断最大点 r*=α0；只有 aα0>εeff 才成功。
  εeff=0 时任意 0<r≤α0 都严格正；a=0、εeff=0 也只有零下界，不能 accept。
- a>0、L>0：令 Δ=a²−2Lεeff。Δ≤0 时没有严格正区间。
  Δ>0 时正区间为
\[
\left(\frac{a-\sqrt{\Delta}}{L},\,\frac{a+\sqrt{\Delta}}{L}\right)
\cap(0,\alpha_0].
\tag{P11}
\]
  两个根都是严格排除的端点。截断最大点 r*=min(a/L,α0)；
  正区间非空当且仅当 B(r*)>0。εeff=0 时区间为 (0,2a/L)∩(0,α0]。

P11 是符号推导，本文没有执行求根。实现可直接对 r* 或合法候选 r 做向外舍入的 P10，
无需计算根。取实际可表示步长后必须重算严格下界；若舍入将其放到根或域外则拒绝。
当 εeff>0，步长有正下限；盲目减半会把改善项缩到误差地板以下。
此时需要改善 gap／credit／部署证书或方向，而不是把更长拟合视为精度提升。
L 随半径收紧时须重新认证完整较小段，不能用新点 Hessian 回填为旧段 supremum。

投影、clip、量化、受约束优化后必须使用实际 dactual。
改变方向后原射线证书不自动有效，需新段证书或覆盖整个球的证书。
所有 dot 下界、norm／error／curvature 上界和数值舍入扣项用真实参数字节计算。
严格余量 >0 才 accept；=0 不能声称严格改进。

一个保守 α0 构造：相关 guard／约束旧点余量 μk>0、整球 Lipschitz 上界 ck，
则 α0<min_{ck>0}μk/ck。ck=0、μk>0 不限半径；μk=0 不能由此得到正半径。
完整 reachable invariant 可以替代这条局部规则；保证域须覆盖全部输入、结果分支、
停止状态和实际计算状态，不能只覆盖 visited 轨迹。

## P6. 具体反例

1. **漏 gap／coverage：** JA(t)=t、JB(t)=M−2Mt，Π={A,B}、M>1。
   从 0 到 1，A 的梯度为 1、Hessian 为 0，但 J*(1)−J*(0)=1−M<0。
   A 的旧 critic 可以完全准确；正确 ε=M 后下界恰为 1−M。
2. **同批点保证：** N 个真实性能全为 0 的策略，均匀随机一个索引的 critic 误差为 M>0，
   其余为 0。每个固定策略坏事件概率 1/N，argmax 却必选坏者。需要统一事件。
3. **可行域变化：** A 只在 t≤0 可行，JA(t)=t；B 总可行且 JB=−100。
   旧点 A 最优且梯度为 1，新点任意 t>0 的 optimum 却为 −100。
4. **π0 内部 STOP：** Jπ0(t)=t−2·1{t≥0}，从 −h 到 +h，0<h<1。
   旧点梯度 1、点 Hessian 0，实际变化 2h−2<0；冻结规则不冻结其触发分支。
5. **点 jet 不是段界：** JK(t)=t−Kt⁴ 在 0 的 value／gradient／Hessian 为 0／1／0，
   与 K 无关；固定正 h 可令 Kh³>1 而下降，即便函数 C∞。
6. **漏 law：** Pθ(ξ=1)=1−2θ、Uθ(ξ)=θ+ξ，θ∈(0,1/2)。
   真实 E U=1−θ，梯度 −1；只对 U 作 pathwise AD 得 +1。无策略切换也会预测相反方向。
   β=0 的 NDU 子情形足以反驳漏 law credit。
7. **漏 anchor：** φθ(x)=θ²x，anchor=1、输入=2、head weight=1。
   真 anchored 输出 θ²，二阶 2；冻结旧 offset 后输出 2θ²，二阶 4。
   在 θ=0，两者 value／一阶相同，点一阶资格抓不到该错误。
8. **只校准旧部署：** ideal J*(t)=t，旧部署误差 0，新部署因无界误差返回 −100，
   旧 critic 无法推出部署改善。两端误差分别 +η、−η 时，2η 损失可达到。

## P7. 改进范围及尚未闭合的最小前件

strict-branch 路线可证明最优 branch 在整段唯一并直接求 Hessian。
本路线只需 π0 余项及旧 gap，真正去除了外层 sup 的切换前件，代价是 gap 扣项。
π0 内部 STOP／hard reset／first-passage 仍须分支稳定、合法 event-time／saltation 项，
或 law-level 弱导数余项。Brownian first-passage 样本路径不能直接套光滑隐函数公式。

还必须接上真实 p(θ)、pθ、pθθ，完整 neural encoder 初值／逐 tick 输入 jets，
anchor offset 的一／二阶，以及真实概率律的一／二阶。native QVI 的有限平滑 Markov law
不是另一个 controlled law；native 独立 166 参数也不是原 anchored training map。
需要真实 credit 误差 e、整段 π0 余项 K(d)、ε（或改为只声称 P9）、以及实际部署／可行性合同。
本稿没有把未运行 native jet 或 SOURCE_ONLY 证据写成数值 PASS。
