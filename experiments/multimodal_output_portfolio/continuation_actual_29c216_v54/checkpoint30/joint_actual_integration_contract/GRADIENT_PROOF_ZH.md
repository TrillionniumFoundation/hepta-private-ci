# 联合 law、有限值盒与真实参数路径的证明

本稿证明集成合同中实数 / 精确有理层的性质，给出与原 primitives 的导数接口。它没有执行项目函数，没有证明所有浮点 elementary functions 的全输入 refinement，也没有把条件代理的梯度升级成 ordinary hard-codec J 的导数。

## 1. 四原子表是归一的相关联合概率

设 0<u,v<1，D=u(1-u)v(1-v)>0，c=κD，p 的四项按合同 (--,-+,+-,++) 定义。四个 c 的系数为 (+1,-1,-1,+1)，和为零，独立表之和为1，故 Σp=1。第三、四项相加为 u，第二、四项相加为 v，故两边际完全保留。

p≥0 当且仅当

\[
-\min((1-u)(1-v),uv)\le c\le\min((1-u)v,u(1-v)).
\]

除以 D 即合同的必要充分 κ 区间。左侧比率可写成

\[
-\min\{1/(uv),1/((1-u)(1-v))\},
\]

右侧比率是 `min{1/[u(1-v)],1/[(1-u)v]}`。在盒 [1/16,15/16]²，所有这些乘积的最大值为225/256，因此对盒内**每一个** u,v 都合法的共同 κ 区间为 [-256/225,256/225]；在对应角点可达端点，因而不是仅充分的松界。

固定 κ=-1/2 时

\[
\begin{aligned}
p_{--}&=(1-u)(1-v)(1-uv/2),\\
p_{++}&=uv(1-(1-u)(1-v)/2),\\
p_{-+}&=(1-u)v(1+u(1-v)/2),\\
p_{+-}&=u(1-v)(1+(1-u)v/2).
\end{aligned}
\]

每个独立基项至少1/256；同号的括号至少1/2，异号至少1。因此 p≥1/512 是统一充分界，严格全支持成立。把四个精确有理 p 提前 RN64 后再相加可能失去精确和1；第一版 risk 运算必须直接消费这些有理数，并保存原两 F64 marginal words。若将来需要概率浮点 ABI，需独立规定归一化 / 舍入 / 误差，不能继承此精确结论。

以 I_T、I_A 为加号指示量，E[I_T I_A]=p++，所以 Cov(I_T,I_A)=p++-uv=c。方差乘积为 D，故 Pearson corr=κ√D。该表是一个相关 law 的定义；共同 seed、相邻 callback 或相同 owner 都不是相关性的数学证明。

## 2. 归一 law 的微分

记

\[
c_u=\kappa(1-2u)v(1-v),\quad
c_v=\kappa u(1-u)(1-2v).
\]

按固定原子序，

\[
\partial_u p=(-(1-v)+c_u,-v-c_u,1-v-c_u,v+c_u),
\]

\[
\partial_v p=(-(1-u)+c_v,1-u-c_v,-u-c_v,u+c_v).
\]

两列分别求和为0，确保任一参数方向导数 Σ dp=0。κ 本轮固定，因此没有训练 κ 的项；若未来训练，额外列是 D(1,-1,-1,1)，也为零和，但需要重新固定可行域和参数更新门。

对于任意 law cotangent g，

\[
\bar u=\sum_i g_i\partial_u p_i,\qquad
\bar v=\sum_i g_i\partial_v p_i.
\]

把 g 同加任意常数不会改变这两个返回。consumer 可以用此恒等关系核 law assembly，但它不能替代原两个 kernel owner / SignalStep / 当前 feature word 的来源关系。

## 3. G+ 的精确导数及全盒单调域

对正概率 p（Σp=1）、h>0、β≥0，先定义未截断表达式G₀：

\[
\mu=\sum_i p_i z_i,\quad C=\sum_i p_i(z_i-\mu)^2,
\quad\sigma=\sqrt{1+C/h},\quad
G_0=\mu+h\beta(1-\sigma).
\]

对概率切空间 Σdp=0，有

\[
d\mu=\sum_i p_i dz_i+\sum_i z_i dp_i,
\]

\[
dC=2\sum_i p_i(z_i-\mu)dz_i+
\sum_i(z_i-\mu)^2dp_i.
\]

第二式利用 Σp(z-μ)=0，故 dμ 项精确消掉。代入 dG₀=dμ-β dC/(2σ)，得到

\[
dG_0=\sum_i q_i dz_i+\sum_i g_i dp_i,
\quad q_i=p_i\left(1-\frac{\beta(z_i-\mu)}\sigma\right),
\quad g_i=z_i-\frac{\beta}{2\sigma}(z_i-\mu)^2.
\]

Σq=1。g 只在归一切空间有意义，可同加 baseline；不能把它当作删除归一约束后的唯一 ambient probability derivative。

固定闭盒 K=[-B,1]，B=1/16，跨度 Δ=17/16。因为 μ∈K、σ≥1，所以 q_i≥p_i(1-βΔ)。flow β=1/2 给 `1-βΔ=15/32>0`；initial β₀=1/4 给47/64>0。在这**完整凸盒**内，G₀对每个z单调不减，且G₀(c,…,c)=c。

还需说明为何这里可以把G₀写为真正的G+。对β>0，采用p的正支持上Pearson散度 `D_p(q)=Σ(q_i-p_i)²/p_i`，G+的非负概率表述为最小化

\[
q\cdot z+h\beta-h\sqrt{\beta^2-D_p(q)/h},
\quad q\ge0,\quad\sum q=1,\quad D_p(q)\le h\beta^2.
\]

上述q在本盒严格为正；`D_p(q)=β² C/σ²<hβ²`，令τ=β/σ，则目标对q的梯度为 `z_i+(q_i/p_i-1)/τ=μ`，满足归一约束KKT。散度惩罚凸，故此可行驻点是全局最小点；代回值恰为G₀。β=0时可行q只能为p，亦得到G+=G₀。于是本整个盒内G+=G₀，并有 `min(z)≤G+(z)≤max(z)`。这不是对任意大风险/值域都使用未截断公式的许可；盒外若出现负q需真正的支持约束解，零p的支持开启也需独立单侧导数，均不在本profile接口。

flow p_i≥1/512，故 q_i≥15/16384。initial ν_i≥3/8，故 q⁰_i≥141/512。二者均为本新域自己的保守下界，不复用 d2be 的旧四状态 q_min。

## 4. 现金合法性蕴含有限值盒

先固定 K 并证明第3节单调性，再以 rank=t+k 归纳，不反过来假设待证的值界。每个合法 node 的现金0≤b≤B。

t=0 只有 Stop，decision d=0；H∈[0,1] 且 b≥emit，故 `F=H-emit∈[-b,1]`。

t>0 时先扣 d=P，记 b′=b-d。Stop 同理给 Qstop≥-b′，于是 F=Qstop-d≥-b。若选择 reset，child 现金 `b_r=b′-P`，由归纳 `F_r≥-b_r`，故 `Qreset=F_r-P≥-b′`。如果选择 flow，记 c=refine+2P、e=entry≥0、child现金 `b_c=b′-c-e`；归纳各 child F≥-b_c。第3节给 G≥-b_c。因此

\[
Q_{flow}=\alpha^{-1}(G-c)-e
\ge-\alpha^{-1}(b_c+c)-e
\ge-(b_c+c)-e=-b′,
\]

其中 α=5/4≥1，b_c+c≥0。扣 decision 后 F≥-b。上界由 H≤1、G≤1、α≥1、费用非负得到所有合法动作 Q≤1，故 F≤1。策略无论选择哪个合法动作都保持此盒；不需要策略最优。

root扣croot，现金为B-croot，得到 `V≥-(B-croot)-croot=-B` 且 V≤1。两 row 的 V 因而都落 K，initial G+ 也落 K。此证明不把折扣后的费用当作现金退款：现金使用完整未折扣扣费，值递推按合同的 α 次序。

所有区间端点仍需保守外舍入。若外舍入使端点略越 K，可将**值区间**与已独立证明的 K 求交，并同时保留原区间、交集和此域证明身份；真实模型词 / 硬值不被裁剪，空交集必须失败。区间求交是集合包含关系，不是放松数值门。

## 5. 两输入权重及 initial 的两条梯度路径

s(e)=e/(1+e²) 在全实数满足 |s(e)|≤1/2：由 (|e|-1)²≥0 得2|e|≤1+e²。故 ν₀=1/2+[s(e₀)-s(e₁)]/8∈[3/8,5/8]，ν₁=1-ν₀。并且

\[
s'(e)=\frac{1-e^2}{(1+e^2)^2}.
\]

initial 以第3节 h₀、β₀ 计算 q⁰、g⁰。完整导数是

\[
dU=\sum_{r=0}^1q^0_r\,dV_r+
(g^0_0-g^0_1)\frac{s'(e_0)de_0-s'(e_1)de_1}{8}.
\]

第一条路径的 root seed 是 q⁰，不是 ν。第二条路径直接加到对应 row 的 text unit 坐标；不能因为 input tape 也使用这个 unit 就误以为 initial ν 的导数已包含在那里。两条路径相加后才能返回实际八 unit。

如果 V₀=V₁，g⁰₀=g⁰₁，ν 路径此时为0，是公式的合法退化，不可强求非零。ν 允许随 W 重新分配两输入权重，因而 U 的改善可能含重加权收益；原 J 独立严格门防止把单独 U 改善当作原任务进步，但不能给出固定语义锚或总体泛化保证。

## 6. 有限图伴随与 reset 的真实来源

冻结当前 endpoint 已保存 policy π₀ 和完整 hard-quality 表 H₀，但不冻结 physical state、encoded、law或ν。对任意被选 flow，其 child value seed为

\[
\bar F_i=\bar F_{parent}\,q_i/\alpha,
\qquad \bar p_i=\bar F_{parent}\,g_i/\alpha.
\]

law用第2节回到两 actual p，再分别调用原 kernel.pullback 得到15feature bar。前8维经同一当前 composed/readout返回state，8:13直接加encoded，最后两维属于固定离散 clock，本轮没有 depth/cash梯度。

对每个 joint physical branch，先完整消费 ActiveStep 的 distinct raw/output/state seeds，再用原 q.pullback 的17个boundary-seed槽及完整terminalState回到当前state和16步heldinput。两drive输入的权重是固定1/2，所以各得到heldbar/2；driven=encoded+offset，故两条 encoded 路径相加为heldbar。固定 drive_raw 的诊断梯度可保存但不更新。body固定也不删除 state/input 传递。

reset 不执行 q.step。其 physical child seed加到**同 endpoint 的 origin root400 accumulator**；current raw/output seeds按 identity carry回到 reset前 parent。cache recomposition 的 readout contribution同样归到 origin physical state。若把reset看成 stopgradient，会遗漏W→initialroot→resetdescendant的路径；若向旧Wroot回传，则是来源错误。

本固定profile可再作一项明确的依赖判断：kernel的15features来自physical cache/encoded/clock，drive来自encoded和固定owner.drive_raw，tariff不依赖raw/output。因此冻结全部hard H后，U条件表达式完全不含持久raw/output，所有这些cotangent恒为零。原ActiveStep的state输出恰为parent state，故仍传递physical seed；零raw/output不能删掉实际forward或其saved来源门。由此不能宣称U条件反向已学到hard decoder的语义导数。若所有实际选中路径都是立即Stop，V的条件state导数也为零；initialν边仍可能非零，只有在g⁰₀=g⁰₁或ν的方向导数为零时才一并消失。

所有 flow / reset / initial-law seed汇总后，joint图每 row 的 origin initial/input pullback各一次。原 input/initial 完整关系是

\[
\bar E=\operatorname{InputPB}_{embedding}(\bar encoded+
\operatorname{InitialPB}_{encoded}(\bar state))
+\operatorname{InitialPB}_{embedding}(\bar state)+\bar E_{\nu}.
\]

这里还包含 common4 / root readout 对 state/encoded 的全部汇总。不能只保留 InputPB 而漏掉 InitialPB 的直接 embedding 返回；固定参数项只作为诊断，不更新。原 J 的五列反向仍在其自己的 tape 上完成，原 full_state 已含ψ，不能给新 U 或组合bar重复加一个 coefficient诊断项。

rank每边下降，完整图有限，无需 spectral-radius / contraction 假设。若以拓扑矩阵 A 表示固定policy的 value-to-value 系数，A 严格三角，`(I-A)^{-1}=I+A+…+A^{n-1}`。这只适用于本合同的有限physical horizon；已有BB的rank-2折扣无限flow在同层有循环，不具有这里的nilpotence，也不能直接继承本有限Neumann和。它需要其自身的折扣 / 存在性 / 伴随界。此处只说明本新伴随有限，不免除 physical / law / root 参数边。每个实际 handle仍须one-use；多父引用的 seed须先求和，再单次消费其唯一tape，不能重复执行PB冒充累积。

## 7. 同一 shared W 的一次返回

设八个原 normalized unit 分别为 z_m(W)，旧图返回 embedding bars b_J，新joint图返回 b_U。为展示这是真正的W路径，记每个固定H/mask的实数pool输入 `hbar=Σ_j mask_j H_j / Σ_j mask_j`，s=W hbar、z_real=s/||s||。在||s||>1e-12的原有效域，给定unit余切b，有

\[
(D_Wz_{real})^Tb=
\frac{b-z_{real}(z_{real}^{T}b)}{\|s\|}\;\bar h^{T},
\]

形状为(768,512)。此式用于实数operator的chain rule，z_real不是声称实际F32 unit严格满足单位范数；原Torch返回与舍入仍另记。八份贡献在同一Parameter上相加。实数层的组合代理导数为

\[
\nabla_W\widetilde J+\nabla_W\widetilde U
=\sum_{m=1}^8(D_Wz_m)^T(b_{J,m}+b_{U,m}).
\]

这是同一当前 W、同一八 actual units上的 chain rule，不是取两个不同 endpoint 的bar平均。真实实现固定：先完整F64加法，再每mode一次RN32，然后调用一次原 sharedParameter Torch VJP。此数值返回记为 hat-g，不宣称它等于无限精度实数梯度；每个原primitive的函数语义、数值VJP误差及区间seed舍入范围应另记。

原 `iw_projection.backward` 严格要求columnJ和五列J来源，原 `iw_proposal.prepare` 同样锁J。新增组合接口不能改字典中的标签来绕过这两个门；应有独立小模块，调用原词操作 / sharedParameter边界并保留它们的算序，明确不同seed schema和完整两个来源。

## 8. 条件导数不推出 hard 改善

当前 H₀是经hardcodec生成、target比较所得。固定它做导数表示“不对当前硬结果本身求导”，不表示真实H(W)在邻域内连续或恒定。固定π₀也不表示下一W仍选同一动作。真实codec、argmax、预算合法集合以及浮点word的映射可能分段常量或不连续。

因此以下推断均不允许：

- `hat-g·ΔW>0` 推出原hard J增加；
- 新law权重改善推出四个硬质量都增加；
- 当前两个固定步长中必有有效候选；
- 反向 full400 来源完整推出全部primitive的数值误差已资格；
- fixedβ / fixedψ 推出W改变后语义目标完全不动。

实际 ΔW使用最终F32词；精确savedworddot可证明记录代理对这次机器位移的点积符号，不能替代完整 endpoint。最终分别检验原ΔJ>0与新U区间下界严格正。未分离 / 不过门保留HOLD，不等同下降，也不据此自增预算或步长。

本合同的离散策略由有限区间下界决定并逐节点保存。返回值必须递归消费**这个已选择策略自己的 child值**，不能拿optimal上界或另一个控制的children替代。可按固定Stop→Flow→Reset的tie次序选择最大有效下界；这定义一个确定策略，不宣称它为精确最优策略。trial使用同一确定算法再产生自己的policy与value区间，二者同源验收。

## 9. 与父源码可直接核对的缺口

1. 原 `gc_forward.physical_child` 固定 root.state 和depth0，故新 current-parent / mixed-drive函数不可省。
2. 原 `ActiveStep.forward/vjp` 已支持mask5及完整state/raw/output，故不需要伪造单mode tape；但原 `gc_active_reverse` 是单mode五列组织，新的joint伴随需要自己的汇总。
3. 原d2be风险模块是四状态 / 旧域；新二项initial与四项flow可使用相同数学公式但必须有新参数 / 域ABI。
4. 原sharedW reverse只有J；新组合seed必须有新接口，原旧J门不削弱。
5. 原 `ow_endpoint.run` 自己release targets；joint生成必须先封存，新fence在转发前核双seal，不能等原函数返回后再开始联合生成而仍声称同一pre-target门。
6. reset必须持有同row同W的origin root身份和累计seed。仅state值相同不能代替owner / predecessor关系。
7. 新有限值盒和ν公式是本稿证明；实际 elementary function与typed/native执行、保存consumer和资源可用性仍需新实现 / root执行资格。

以上是实施前的明确缺口，不是新增实现已经通过的声明。

## 10. 有效 child 区间到数值 seed 的明确误差接口

独立推导包 `ndu_theory/shared_W_joint_Gplus_derivatives_v1`（MF `7eb2ebd5e700d79544b39249e19d170d921811d381c9ada889ec9e55eafeb7e0`）给出了可以直接用于本合同的有限seed界。其完整源ZIP与scope保存在本包 `independent_math`；它核过作者当时的定义快照，不代表本合同或未来实现的整包peer PASS。

在同一精确p下，设真正child值v与用于seed的点w都在K内，`||v-w||∞≤η`。则

\[
\|q(v)-q(w)\|_1\le\beta\eta,
\quad\|g(v)-g(w)\|_\infty\le C_g\eta,
\quad C_g=1+2\beta M+\frac{\beta M^3}{4h},\ M=17/16.
\]

flow的Cg=21809/8192，initial的Cg=55089/32768。第一界来自G+的Pearson惩罚在归一切空间至少1/β强凸；第二界由中心化坐标差≤2η、方差差≤Mη和σ≥1推得。完整证明见独立包数值seed附录。

若某固定参数方向的child导数有 `max|D_i|≤K_D`，近似child导数误差为E_i，而q(w)、g(w)暂以精确实数记，则单个flow的误差满足

\[
|\widehat D F-D F|\le\alpha^{-1}
\left[\sum_iq_i(w)E_i+\beta\eta K_D+
C_g\eta\|Dp[d]\|_1\right].
\]

reset不额外折扣；initial按同式取α=1及p=ν。有限拓扑递推这些量即可得到该条件图的方向误差。实际的RN64 seed并不是上述精确q(w)/g(w)：其另有的区间 / 舍入误差，以及q.step / kernel / ActiveStep / projection VJP误差，必须分别加上。不能为了让近似q之和精确1而偷偷改seed；保留实际词、归一偏差和误差账。

本合同未给出真实K_D、primitive统一误差或完整ε_g，故不能声称“全图精确梯度已经资格”。它给出了计算这些界的明确入参和递推式。原hard J与U双门仍可在这些梯度误差尚未资格时独立判定实际有限候选是否改善，不能反向以双门成功证明梯度正确。
