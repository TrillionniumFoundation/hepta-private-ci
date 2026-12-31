# R372：未求值尾质量的精确压缩与递归 frontier 证书

## 0. 状态与对象

这是 SOURCE_ONLY 推导和有限参考接口。本文未运行新的风险求解、native、模型、训练或 provider。原 52+40 条保存结果的独立审计已另外完成；本篇不能把该保存资格扩大成新尾部菜单已执行。

本篇使用已经定义的概率单纯形风险算子。它是在原未截断 NDU 的非单调区域之外采用的新目标；只有另行满足原算子的非负最优概率条件时，两者才能等同。全篇 nominal law p 与 risk adversary q 是两个不同对象。

固定有限支持，p_i>0、sum p_i=1、beta>0、delta>0。记 rho=beta^2 delta，并定义

\[
D_p(q)=\sum_i q_i^2/p_i-1,\qquad
P_{\beta,\delta}(D)=\beta\delta\left(1-\sqrt{1-D/(\beta^2\delta)}\right),
\]
\[
\widetilde F_p(Y)=\min_{\substack{q_i\ge0,\ \sum q_i=1\\D_p(q)\le\rho}}
\left\{\sum_iq_iY_i+P_{\beta,\delta}(D_p(q))\right\}. \tag{T1}
\]

Penalty 在整个允许区间连续且非减。有限 simplex 上目标连续、约束紧，最小值存在。beta=0 单列为 E_pY，不代入上述除法。delta 不作为自由优化变量。下文每层可以采用不同固定 beta、delta。

已有精确概率求解器、E1–E7 端点界、完整 actor/初值链规则分别保留；本篇补的是未计算全部输出或 continuation 时的完整余量，不重述一般 retained-policy 定理。

## 1. 分组精确性

设支持分成非空块 A。块名义质量为 p_A=sum_{i in A}p_i，块对手质量为 q_A=sum_{i in A}q_i。直接展开得到

\[
D_p(q)-D_{\bar p}(\bar q)
=\sum_A\sum_{i\in A}p_i
 \left(q_i/p_i-q_A/p_A\right)^2\ge0. \tag{T2}
\]

给定任意块概率向量 qbar，其比例提升 q_i=q_A p_i/p_A 使右侧恰为零，并且所有坐标非负、总和为 1。

若每块 payoff 恒为 c_A，则 full 与 compressed 的期望项相同。任意 full 可行 q 压缩后仍可行，且 penalty 不增；任意 compressed 可行 qbar 又能按比例提升、保持散度及 payoff。因此

\[
\widetilde F_p((c_A)_{i\in A})
=\widetilde F_{\bar p}((c_A)_A). \tag{T3}
\]

这不是近似独立性，也不要求各输出模态独立；只要求 p 是实际定义的同一个 joint law。它不能从 8 个 marginal laws 唯一恢复 joint law。

同一论证适用于支配于 nominal probability 的 L2 density：T2 是条件期望的平方范数分解。参考实现只承诺有限有理输入；无限/连续 decoder 的可计算概率质量和统一 payoff 界仍是外部合同。

## 2. 一个未求值尾块的严格上下界

已求值集合 K 的 payoff 为 Y_i，未求值集合 T 的真实总名义质量为 tau。假设每个真实尾 outcome 都满足 m<=Y_j<=M，不只是已访问样本。构造

\[
\bar p=((p_i)_{i\in K},\tau),\quad
Y^-=((Y_i)_{i\in K},m),\quad
Y^+=((Y_i)_{i\in K},M).
\]

零质量尾坐标删除。由 q 非负可知 Ftilde 对 payoff 逐坐标单调，再由 T3，

\[
\widetilde F_{\bar p}(Y^-)
\le \widetilde F_p(Y)
\le \widetilde F_{\bar p}(Y^+). \tag{T4}
\]

若已求值项本身只有 l_i<=Y_i<=u_i，就分别把 l、u 放入两端。对只知道该矩形信息的目标类，两端分别由取全部 lower/upper 角点实现；若真实共享参数限制这些角点不能同时达到，T4 仍成立，但不能把矩形 sharpness 说成受限参数族的 sharpness。

tau=0 时没有尾不确定性；tau=1 时压缩 law 只有一个原子，T4 就是 [m,M]。m=M 时尾压缩精确。不得在这些情形使用 tau(1-tau) 的除法。

## 3. 尾质量不是误差的唯一权重

对 0<tau<1，令 Q=q(T)。T2 对二块分组给

\[
D_p(q)\ge (Q-\tau)^2/[\tau(1-\tau)].
\]

因此任何可行对手满足

\[
Q\le a_{\rm ball}
=\min\{1,\tau+\beta\sqrt{\delta\tau(1-\tau)}\}. \tag{T5}
\]

此界是整个 chi-square 可行球的尾质量上确界，比例二块密度达到它。使用 lower payoff 的最优 q，或对所有 q 直接比较目标，得

\[
0\le F(Y^+)-F(Y^-)\le a_{\rm ball}(M-m). \tag{T6}
\]

一般不能把 a_ball 换成 tau。精确反例是 p=(1/2,1/2)、beta=1、delta=1/16，已知第一 payoff=3/8，第二尾 payoff 在 [0,3/8]。lower 风险值=11/64，upper=3/8，真实宽度=13/64，而 tau(M-m)=12/64。该例原未截断风险也处于非负概率区域，故不是扩展目标造成的假象。

## 4. 对最优对手更紧、无 sqrt 的线性 tau 界

本节的已知 Y_i 在 lower/upper 之间固定，只改变尾 payoff；已知项也有宽区间时使用第 5 节的完整加权差，不丢掉这些额外项。

T5 控制整个可行球，常常过松。有限 beta>0 风险节点的唯一最优 q 具有已有 KKT 形式

\[
u_i=(t-Y_i)_+,\quad s=E_pu,\quad
\kappa=1/s\le\beta,\quad q_i=p_i\kappa u_i. \tag{T7}
\]

此式容许 q_i=0，不要求 active face 不变，也不涉及对 q 求导。对 lower 压缩向量，尾 payoff=m、质量 tau，利用 kappa s=1，

\[
Q-\tau
=\kappa\tau\sum_{i\in K}p_i(u_T-u_i)
\le\beta\tau\sum_{i\in K}p_i(Y_i-m)_+.
\]

最后一步用 hinge 的单调及 1-Lipschitz 性；即使已知项中存在 Y_i<m，丢掉负差仍是有效上界。因此

\[
a_{\rm range}
=\min\left\{1,\tau+\beta\tau\sum_{i\in K}p_i(Y_i-m)_+\right\} \tag{T8}
\]
\[
F(Y^+)-F(Y^-)\le
\min(a_{\rm ball},a_{\rm range})(M-m). \tag{T9}
\]

若 whole lower payoff 的 span<=W，还可用 a_range<=min(1,tau+beta tau(1-tau)W)。这是 O(tau) 的有界 payoff 证书，不需要概率 floor，也没有 1/beta 放大。beta=0 时权重恰为 tau。

T8 只控制 lower baseline 的最优对手。若使用某个任意可行 qhat，不能直接宣称 qhat_T<=a_range；应使用其实际尾质量或 T5。由于 Fupper-Flo 以 lower 最优解作上比较，T9 正是所需方向。

如已具备已证明的最优散度界 D(q*)<=beta^2 delta v/(delta+v)，还可在 T5 中用该 lower-vector 的真实 v 替换球半径，进一步收紧。此可选项不能把未知 actual payoff 的样本方差当作 lower-vector 的完整方差。

## 5. 只求 lower 一次的可行上界

更直接的实现不必再求 upper 风险节点。设对 compressed lower vector 有可靠证书：

- Lminus<=F(Yminus)；
- qhat 对同一个 compressed p 可行；
- P(D(qhat))<=Phat；
- primal_Uminus=qhat dot Yminus+Phat。

令 d=Yplus-Yminus>=0。由于 qhat 是 upper 问题的一个可行候选，

\[
F(Yplus)\le
\min\{E_pYplus,\ primal\_Uminus+qhat\cdot d\}. \tag{T10}
\]

所以 [Lminus,Uplus] 已覆盖真实完整 node，不需要 second risk solve。其宽度至多

\[
(primal\_Uminus-Lminus)+qhat\cdot d. \tag{T11}
\]

这同时适用于多个已压缩尾块和已求值项的 continuation 区间。每块内部按其 nominal p 的比例提升可使 qhat 成为真实 full law 的可行对手；未知真实尾 payoff 通过 upper 界进入期望。

Lminus 的真实性是独立前件。单独检查 qhat 非负/归一和 gap 非负，不能证明 Lminus 是下界。参考接口支持两条明确来源：已经独立审核的 root-interval 下界，或本菜单的 exact rational KKT witness。不能把 critic 的输出或优化损失当成风险真值下界。

Penalty 区间可只用平方不等式核验：若 Phat 对应 sqrt lower a，则 a>=0、a^2<=1-D/rho 保证上界方向。参考菜单不执行 sqrt 或 root search。

## 6. 细化与概率误差

在同一固定 endpoint law 下，把尾 T 的某些真实 outcome 显式求值，并留下 remaining mass；所有新 payoff 区间必须嵌于原 [m,M]。由 T3 和单调性，精确 lower 风险只会上升，精确 upper 风险只会下降。分裂成多个具有更窄统一界的尾块同理。

数值 oracle 的 interval width 可能变化，因此实现应把新旧可靠区间取交集；交集为空必须失败，不能挑较好端点后忽略冲突。更改 theta、p、cost、reward 或 encoder 初态，不是同一证书的 refinement，必须重新接合 endpoint 身份。

tau 必须来自同一个完整归一 law。样本未出现的频率不自动等于尾质量；仅有 top-k logits 而无归一化常数也不够。概率有误差时，需要一个非负归一参考 pbar 和覆盖真实 law 的 L1 误差 epsilon_p，而非单独把 tau 改大后假设上下界仍然正确。

已有、另经独立推导的固定-payoff law 界可用：
\[
|F_{p'}(Y)-F_p(Y)|
\le (W/2+\beta W^2/4)\|p'-p\|_1,
\]
其中同一个有限支持、fixed beta/delta、payoff span<=W，且名义概率为正。其正文在 c001bb47911cfbe4e61408d1605f86177a6dbfcb。对零概率支持切换，先提供其连续延拓合同，不能直接套内部 gradient 公式。

统计得到的各 bounds 若经过 adaptive 选择，必须在共同有效事件上成立，或具有有效的 sequential/union 预算。确定有理证书本身没有这项抽样概率成本。

## 7. 递归 frontier：逐节点传播，保留 STOP 与 inverse

固定 endpoint、完整 incumbent policy、有限 horizon 或严格有向无环真实计算图。所有真实初态、budget、hidden state、latent belief、age/escape/reset 后状态属于同一初始化合同；不能把无法覆盖的 reachable states 删掉。

STOP 节点直接给 g in [glo,ghi]，不经过 continue 的 outer inverse。每个 continue 节点保持真实阶段定义

\[
Y_i=r_i+\gamma_i V(child_i),\quad \gamma_i\ge0,\quad
V_\nu=h_\nu^{-1}\{\widetilde F_{p_\nu}(Y)-c_\nu\}. \tag{T12}
\]

若真实项目没有显式折扣，gamma=1；不额外打折或免除 setup/运行费用。setup 若是独立阶段，仍单列一层。

已展开 child 的 reward、gamma、V 区间用正确的区间乘法形成 Y 区间；V 可为负，不能只把两个 upper 相乘。未展开 child 的尾块必须有覆盖全部真实分支的统一 Y 下上界，可由全局 budget/终端盒、uniform critic 误差或其他已证 invariant 给出。

在每个 node 调用 T4 或 T10，得到 Risk in [Rl,Ru]。若 stage cost in [cl,cu]，则 outer 输入在 [Rl-cu,Ru-cl]。用同一个严格递增 h 的可靠 inverse endpoint interval，传播

\[
V_\nu\in
[\,h_\nu^{-1}(Rl-cu)_{\rm lower},
   h_\nu^{-1}(Ru-cl)_{\rm upper}\,]. \tag{T13}
\]

inverse 的数值误差必须计入两端；无需把 binary64 程序视为 C2。其导数上界 alpha 只用于 width 分析，端点包含关系本身依赖可靠单调 inverse 区间。

对拓扑顺序作归纳证明：叶/STOP 区间有效；若所有已展开 child 有效，所有未展开 child 被统一尾盒覆盖，则 Y 实际向量位于该矩形；T4/T10 与 monotone inverse 给出 node 有效。逐层归纳覆盖真实根值。

此证明不把 recursive risk 换成一次扁平 leaf risk。精确反例：每层 p=(1/2,1/2)、beta=1、delta=1/16，child A 的 payoff=(0,3/8)，child B 恒为35/64，identity outer、gamma=1、cost=0。A=11/64，B=35/64；root 的 recursive value=11/32。扁平四叶 law 为 (0,3/8,35/64,35/64) 各1/4，值=(220-sqrt(1841))/512，严格大于11/32，因为44^2=1936>1841。两者不是同一训练目标。

## 8. 可累积的预算与接受条件

T10 给出比 infinity-width 更有信息的节点宽度。若 lower 的 certified primal gap 为 epsilon_nu，upper-lower 的 payoff 差为 d_i，则风险宽度<=epsilon_nu+sum qhat_i d_i。加入 cost width，再乘覆盖整个 outer 输入区间的 alpha_nu，并加入 inverse endpoint 数值余量，可递归传播。

对于 fixed reward/gamma 和已展开 child，d_i=gamma_i width(child_i)；尾项则是 qhat_T(M-m)。由此 unroll 得 path products of alpha*qhat*gamma 和各节点自身余量。这里的 qhat 是每个 lower 风险节点的可行风险对手，不是 nominal decoder probability，也不表示独立真实采样路径。DAG 共享 child 的重复入边按其系数相加；不能把共享状态冒作独立随机变量。

若原真实 incumbent 值在 [L0,U0]，新真实 incumbent 值在 [L1,U1]，则 L1-U0>0 足以证明该策略真实改善。对 optimal-policy value 比较再按既有 retained-policy 合同减旧基点 gap；对新实际部署策略再减其 gap；机器端点误差若尚未纳入区间则另减。质量约束也须逐项使用可靠 lower 过真实阈值，不能只接受标量 NDU。

有限动作 max 节点可由每个动作的 interval 给 [max La,max Ua]。未求值的动作必须有全动作 upper bound；不能把未选动作的数量或概率塞进 decoder 的 tau。连续动作则另需 cover/attainment/selection 合同。

细化停止有三类实际状态：可靠正下界接受；可靠非正上界拒绝当前修改；两者之间继续扩大真实 payoff/continuation 覆盖或明确剩余宽度。仅有大幅缩小的 width 不等于已经证明改善。

## 9. 原未截断风险的反例及适用范围

若越过原 profile 的非负最优概率区域，T4 不成立于原公式。取 p=(1/4,3/4)、beta=delta=1、第二 payoff=0、第一尾 payoff in [4,5]。原风险在4时为0，在5时为(9-sqrt(91))/4<0；把4代入所谓 lower lump 反而高于真实5点。Ftilde 的 q 非负使本篇证书避免这一问题，但外区目标已经改变。

要声称原 NDU 同时获得资格，应在整个相关 payoff 盒中证明原最优概率非负，例如全盒 beta*width<=1；只检查某一个点、某一个 saved case 或某个 sampled tail 不够。

本篇解决的是巨大已定义 joint law 的未求值 payoff 尾与递归 frontier 证书。实际 encoder、联合 decoder、质量判据、uniform critic、first-passage/reset 可达域以及正常计算资源资格仍按各自真实证据闭合。参考实现不生成新标签，也不虚构未计算尾的语义效用。
