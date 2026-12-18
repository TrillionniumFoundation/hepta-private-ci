# 一般离散 NDU 的误差账本与真实闭环改善验收

状态：理论候选与接口合同；没有新实验、模型调用、抽样、LP/CDF 或训练。
本页把已有共同信息态、联合模型更新及 implicit envelope 证明接成可核的误差递推。
目标是固定外部评价下的候选验收；不证明非凸神经训练全局最优，也不将一般 NDU 化为一个终端 CE。

## 1. 比较对象必须先固定

采用有限层 k=0,...,H 的充分信息状态 s。完整可观察 history 可以作为状态；压缩后的 encoder 必须另满足既有信息充分性条件 [1]。
固定任务分布、信息时序、外部质量、driver、费用单位、输出完成要求及根聚合方式。
训练 critic 是近似这个固定目标；任意提高可训练 scorer/driver 的数值不是原目标改进。
控制集合 A_k(s) 是所声明问题的真实合法集合，必须非空；比较的反馈类须能按状态和时刻拼接。
最大化 value 为本页方向。当前85/90共享参数类一般不能拼接；第5节另限定它的使用。

状态保留真实已付费用、剩余资源与 decoder reserve、context、模态完成标志、缓存、必要的 cell/reset 状态。
若 driver、截止时间、折现、first-passage 或半马尔可夫 law 依赖真实时间、持有时长或事件年龄，须保留 t、remaining_time、age 或等价充分量。
时间齐次且这些量确实不影响未来 law/费用/合法性时，不强制添加冗余时钟。
不能将 first-passage/reset 当成未经证明的常强度 Poisson，也不能把不同1/7/25步完整网格当一条轨迹前缀。

更新 encoder/generator/reset/clock/STOP 后，先提升到共同 history 或给出明确状态解释；旧 continuation 要在新可达域有定义。
同名动作若实际完成、费用或输出语义不同，须作为不同核处理。真实 feasible class 改变时，不能直接使用“同一最优值”的比较。
初始 encoder 与其费用可放进共同第-1层；这样不遗漏初始 law 漂移 [2]。
H 要对两候选及比较反馈类共同成立；每次决策/事件成本有统一正下界时，可由有限预算给层数界。
若存在无限零成本 reset/决策，则先证 non-Zeno 和相应尾误差，不能沿用旧 H。

STOP 可以执行 completion/decoder 后才进入 terminal，实际费用只记一次。
reserve 是可行容量，不是额外一次效用收费；真实调用过 policy 的 STOP 仍付 policy 费，forced 未调用则不虚构费用。
终端尚有未观察质量时，使用已声明的条件完成算子，不能把 realized target 泄漏给 actor。
完成后可用恒等吸收分支补齐 H；该分支直接赋值，不套用含 1/Delta 的公式。

## 2. 一个明确的 implicit 节点及其真正稳定条件

先规定一个有限创新、加性离散 BSDE 合同。对状态/控制 (s,u)，Delta>0 在动作前已知，outcome i 有概率 p_i、奖励 r_i、下一状态 s'_i 和创新 w_i。
令 sum p_i w_i=0、sum p_i w_i w_i^T=Delta I，并定义

\[
X_i=r_i+v(s'_i),\quad
\mu=\sum_i p_iX_i,\quad z=\Delta^{-1}\sum_i p_iX_iw_i,\qquad
y=\mu+\Delta g(s,u,y,z).
\tag{1}
\]

z 是此离散合同的鞅/回归系数，不是 positive partition；X=r+v 也不是 e^(-eta r)v。
费用若已放进 r，不再在 g 中重复减。其它实际 scheme 必须使用自己的完整方程，不凭“BSDE”名称沿用 (1)。
动作彩票若在 nonlinear driver 之前混合，u 应包含该分布并使用对应联合 outcome law；一般不能写成 sum_a p_a B^a。

假设 g 在所用邻域 C1，z 不依赖当前待解 y。每个相关 X/控制的方程在共同有效域有根并有括根区间与存在性依据，
且该域及所需插值路径上

\[
\kappa_k=\inf(1-\Delta g_y)>0,\qquad
1+g_z\cdot w_i\ge0\quad(p_i>0).
\tag{2}
\]

前一条件给根的唯一性与残差稳定性；它单独不保证坐标单调。
对 X_i 微分得

\[
\frac{\partial B_k^u}{\partial X_i}
=\frac{p_i(1+g_z\cdot w_i)}{1-\Delta g_y}\ge0,\qquad
\sum_i\frac{\partial B_k^u}{\partial X_i}=\frac1{1-\Delta g_y}.
\tag{3}
\]

沿有效凸域内线段积分，所以 true B 单调且在 sup norm 下 L_k<=1/kappa_k。
L_k 可大于1。若 z 也依赖 y，须改用完整 implicit Jacobian；只检查 1-Delta*g_y 不够 [3]。
学习 Delta 时还须保留 g*dDelta 及全部 law/z 对时长的变化。
随机的 first-passage duration 不是已知固定 Delta；须先定义相应宏步算子，另证其比较与 L，再接下面通用定理。
每种 reset/FINISH 宏步分别验证；不得 reset 已经消耗的实际预算。

**真实阻断。** 取 Delta=1、w=+/-1各半、g=2z。X(-1)=1、X(+1)=0 虽逐点非负，(1) 却给 y=-1/2。
权重是(-1/2,3/2)。因此有限步范数稳定并不替代比较定理。
对最小化例，负权状态下一层可选 cost 0 或1，正权状态只选0；逐点选0给父值0，故意选1却给-1/2。
没有正权时，逐层 Bellman 极值甚至不再代表原递归策略优化。
Gaussian 创新无界时，非零常向量 g_z 会使 1+g_z*w 在某些尾事件为负；不能把连续 BSDE comparison 自动赋给该离散步。
可改用已有比较证明的 scheme，或声明有界创新及尾误差；改变离散 scheme 本身也须计入目标一致性误差。

## 3. 单节点误差如何落到可计算项

本次冻结 critic C。令 q_tilde 是用 fitted joint law/driver 及数值解得到的 B^u C_next 近似。
用真 Delta 分解误差；所有量均在同一 (s,u) 的有效域上有确定或联合置信上界：

| 量 | 需要的可核界 |
|---|---|
| e_mu | 真 mu 与计算 mu_hat 的条件误差 |
| e_z | 真 z 与计算 z_hat 的条件误差，包含创新相关性/回归误差 |
| e_g | 同一 (y,z) 上 g 与 g_hat 的误差；不能偷换外部评价目标 |
| e_Delta | 真 Delta 与计算 Delta_hat 的误差 |
| rho | 实际返回 y_tilde 对计算方程的残差上界，含浮点误差 |
| B_z、G_hat | 真 g 对 z 的 Lipschitz 界，以及所需域内 g_hat 绝对值的上界 |

要求 y_tilde、真实根和分解中使用的混合 (y,z) 都在这些界的有效域内。
对真 F(y)=y-mu-Delta*g(y,z) 使用强单调性，可得

\[
|\widetilde q-B^uC_{k+1}|
\le \epsilon_{k,u}:=
\frac{e_\mu+\Delta B_z e_z+\Delta e_g
+\widehat G e_\Delta+\rho}{\kappa_k}.
\tag{4}
\]

证明将真 F(y_tilde) 拆成计算残差、mu 差、z 差、driver 差及步长差，再用 F' >= kappa。
步长项的 G_hat 必须界住 g_hat；只界真 g 时需补相应 e_Delta*e_g。
改变时钟对概率、奖励、状态或 z 的影响仍进入 e_mu/e_z，不能被 e_Delta 一项代替。

### 3.1 联合 law 与小步长

mu 只依赖 X 的均值，z 依赖 X 与创新的联合矩。
因此通常需条件联合 (r,S',w,duration,reset,cost)；只有 w 是 (r,S') 的已知同版本函数时，较小的联合表才足够。
若同一共同创新下 X 误差 D 的 L2 范数<=a，由 Cauchy--Schwarz 与 Cov(w)=Delta I 得

\[
\left\|\Delta^{-1}E[Dw]\right\|_2\le a/\sqrt{\Delta}.
\tag{5}
\]

二点取 D=a*sign(w) 可达到这个量级，即使 E[D]=0。
非中心化样本还会把常数偏移 c 变成 c*E_hat[w]/Delta 的假 z 项；须验证或显式中心化一阶矩。
若采用一般 Gram 矩阵 Gamma，z=Gamma^{-1}E[Xw]，必须认证最小特征值和逆矩阵误差。
例如 Gamma_hat 的最小特征值>=g_min>0、||Gamma-Gamma_hat||<g_min 时，逆扰动须显式计入 e_z；不以样本矩阵可逆代替统一界。
有限创新 label、噪声基底或 reset 规则变化，也必须在共同坐标上比较。

若有条件联合 TV<=delta，采用 sup_B|P(B)-Q(B)| 约定，则可用
e_mu<=osc(X)*delta，e_z<=diam{Xw/Delta}*delta。
这些范围必须同时覆盖真 law 与模型，不是样本 min/max。
也可用耦合或对本次固定函数 X、Xw/Delta 的 IPM/条件矩误差界；无需强求连续确定模型之间往往等于1的 TV。
编码误差、模型拟合误差和校准误差可以通过共同坐标的三角不等式分账，但每项必须有独立来源。
training MSE、平均 Bellman loss 或一组成功样本并不等于 uniform 条件误差。
小 Delta 的 z 放大已进入 (4)(5)；不能把随 Delta 变化的 H、统计量和误差当常数，自动声称连续极限收敛。

## 4. 冻结 critic 的残差定理

令真控制算子为 B_k^u，满足前述单调性和统一 L_k；T_k v=sup_u B_k^u v。
这里的 sup 对每个状态真实合法控制取，且反馈类可拼接。有限控制可用 max；连续集合另需可测选择/可达上确界等条件。
真最优值 V*_k=T_k V*_{k+1}，terminal V*_H=G 是已完成的有效 terminal value。
只在**本次已冻结** C_{k+1} 上要求

\[
|\widetilde q_k(s,u)-B_k^u C_{k+1}(s)|\le\epsilon_k,
\quad
|C_k(s)-\sup_u\widetilde q_k(s,u)|\le b_k.
\tag{6}
\]

实际部署控制 u_pi(s) 必须合法，并满足

\[
0\le\sup_u\widetilde q_k(s,u)-\widetilde q_k(s,u_\pi(s))
\le\tau_k,\qquad \|C_H-G\|_\infty\le e_H.
\tag{7}
\]

所有界覆盖所比较策略可能到达的共同状态及后继；不是只覆盖训练访问点。
真实 B 的有效域包含 C、V*、V_pi 及证明所用插值线段。
数值 oracle q_tilde 不必自身单调，也不必对所有 continuation 正确；本次冻结 C 上的 (6) 已足够。
但改 C 后必须重建误差界，或使用真正覆盖这种自适应选择的统一置信事件。

**定理。** 设

\[
E_H=e_H,\qquad E_k=L_kE_{k+1}+\epsilon_k+b_k,\qquad
W_0=1,\quad W_k=\prod_{j<k}L_j.
\tag{8}
\]

则 ||C_k-V*_k||_infinity<=E_k，并有

\[
0\le V_0^*-V_0^\pi
\le2E_0+\sum_{k=0}^{H-1}W_k\tau_k,\quad
E_0=W_He_H+\sum_{k=0}^{H-1}W_k(\epsilon_k+b_k).
\tag{9}
\]

**证明。** (6) 给 ||C_k-T_k C_next||<=epsilon_k+b_k，真 T 的 L_k-Lipschitz 性给第一式的反向归纳。
另一方面由(6)(7)上下两侧得到 |C_k-B_k^{u_pi}C_next|<=epsilon_k+b_k+tau_k。
真 B 的 L_k-Lipschitz 性使 |C_k-V_k^pi| 的上界按同一 L 传播，得到 E_k 加后续传播的 tau。
将 V*_0-C_0<=E_0 与该上界相加即得 (9)。
证明没有将 q_tilde 的近似 greedy 函数偷偷替换为实际神经 actor。证毕。

这是可用于训练验收的残差版本：只拟合当前 critic 的矩不足以证明一般 encoder 充分，
但在共同可达域上对这个冻结 C 的完整动作矩、Bellman 残差和实际 actor 都有可核界时，足以验证这一候选的 (9)。
L=1 时误差线性相加，L>1 时可能放大；一般 g_y/g_z 不自动享受固定 eta CE 的非扩张性。
旧二点隐式例 g=-y/4-z^2/4 在其已证域有 kappa=5/4、L=4/5 [4]；该常数不能迁移给自然神经 driver。

## 5. 有限动作间隔与共享网络

对有限动作 a，可以从 (6)(8) 得到真 Q*_k(s,a)=B_k^a V*_{k+1} 的区间

\[
Q_k^*(s,a)\in
[\widetilde q_a-\epsilon_a-L_aE_{k+1},
 \widetilde q_a+\epsilon_a+L_aE_{k+1}].
\tag{10}
\]

某动作下端严格大于全部竞争动作上端，才认证真实 Bellman 的唯一最优动作。
仅 q_tilde 的排序或 gap>0 不足；并列时保留集合或退回 (9) 的 tau，不伪称可微固定分支 [3]。
若只知道 critic-greedy gap，它是相对 C，不自动是相对 V*。

对仅允许有界赔率分布或共享网络的任务，先确定真正的 A_k(s)。
若 action lottery 的算子确实是线性 sum p_a Q_a，可用相应概率集合及投影损失；
一般 nonlinear implicit driver 混合前后的算子不同，已有线性 HIA selector 不能自动作为其全局 inner solver。
共享85/90网络会同时约束不同状态输出；逐点最优选择通常不能拼接成同一个参数向量。
只有真实 actor 的 tau 被认证时才能代入 (9)。未实现的逐态 greedy/独立参数最优不能代替它。
若 shared class 是反馈类的子集，(9) 也给其 regret 的一个保守上界，但不说明该界可达到，也不证明训练求出了其全局最优。
已有四态表达障碍和90维局部修复正是这一区分的具体例子；四态修复不认证其余状态的 tau。

## 6. 接受一次真实闭环改善

固定两份完整候选 j=0,1。它们可具有不同实际 generator/policy/decoder，但必须从共同任务 root 出发并使用同一外部递归目标与完成要求。
分别定义真 policy 算子 B_k^{j,pi_j}，包含真实初始、联合 outcome、费用、reset 与 STOP。
对各自冻结的评价 critic C^j，认证本次调用的算子误差 epsilon^j 和 policy-evaluation 残差

\[
|C_k^j-\widetilde q_k^{j,\pi_j}(C_{k+1}^j)|\le b_k^{j,\rm eval},
\qquad
E_k^{j,\rm eval}=L_k^jE_{k+1}^{j,\rm eval}
+\epsilon_k^j+b_k^{j,\rm eval}.
\tag{11}
\]

终端另给 e_H^j。与第4节相同的反向归纳给 |J_j-C_0^j|<=E_0^{j,eval}。
不需求全局最优，也不需要证明新网络能够表示逐态 greedy。
若根值差 C_0^1-C_0^0 还经独立估计，并有同一目标的有效下置信界 Delta_C_lower，则

\[
\Delta J=J_1-J_0
\ge\Delta_{C,\rm lower}-E_0^{1,\rm eval}-E_0^{0,\rm eval}.
\tag{12}
\]

只有右侧严格为正才接受这对候选的真实改善；若 C_0 两值可确定读取，Delta_C_lower 就取其差。
根估计误差若已经包含在 epsilon/e_H 中，不重复扣除。
以至少1-alpha概率同时成立的校准事件，推出 (9)(12) 在同一事件上的结论；不是每条区间各有1-alpha后仍沿用总alpha。
先冻结候选/critic，再用独立校准，或给真实 uniform/adaptive-valid 误差界；固定seed本身不建立IID保证。
一般递归 NDU 的根值不是终端现金 reward 样本的全局 CE，除非已证明恰是那个固定 eta 子类。
连续 canonical NDU 是目标而 (1) 仅为数值scheme 时，还须将连续到离散的一致性/截断误差并入最终界。

局部替换也可使用 [2]：在共同旧 continuation 下认证新旧完整核的 margin。
但一般 (3) 的传播权重为非负敏感度核及其乘积，不自动等于原物理 occupancy。
局部严格改善要提升为根严格改善，需严格正的扭曲访问权重下界，或直接采用 (12)。
encoder/physical law 已改变时，只把 action 改回旧 policy 不会自动使域外残差为0；回退必须恢复完整可兼容模型与完成合同。

失败须在部署合同中预先定义为有界终端结果或真实可行回退，并计入联合核和费用。
仅“遇失败不接受”可作为研究检验的 censor；不证明部署失败率/吞吐效用，也不能条件于全成功后偷偷改置信度。

## 7. 可执行的误差账本接口

配套 NDU_ERROR_BUDGET_LEDGER_TEMPLATE.json 仅定义待填写字段，不填虚构数值，不是新运行器。
验收方应逐层保存以下原件与单位：

| 账本字段 | 必须能回查的内容 |
|---|---|
| objective/state/version | 外部driver/scorer、任务根聚合、encoder/生成/decoder、共同history解释、noise坐标、真实mask |
| horizon/coverage | 共同预算rank或non-Zeno/尾界；全部相关状态域、后继闭合、时钟/age与STOP/reset规则 |
| root/domain | Delta、括根、kappa、正权条件、L、连续/离散目标一致性范围 |
| moment_error | e_mu/e_z 的编码、拟合、校准及数值分项；joint创新配对、中心化、Gram、置信事件 |
| solver_error | e_g、G_hat、e_Delta、rho及返回点/混合点域准入；浮点误差/量化只计一次 |
| value/actor | 冻结C的b；真实部署网络/概率/合法性和tau，不使用未实现的oracle策略 |
| terminal/root | completion/decoder、未付费用、隐藏终端评价的合同；e_H、根估计区间与联合alpha |
| decision | 按(8)(9)给保守suboptimality界；或按(11)(12)给候选对改善下界；未闭合项保留null与不接受 |

若只做有限个自然状态的机制验证，coverage须如实限于这些点，不能自动将它填成整个可达域。
在部分域使用可核界，需要其余状态完整回退或另证域外误差；不能删除困难状态或择优保留seed。
有限 action gap 可以减少后续分支不确定性，但不代替对实际可达支持与模型误差的认证。
正确 g_y/g_z 伴随是梯度正确性的必要接线；若forward evaluator本身正确，漏伴随不必造成 epsilon_op，
却可能使训练产生较差的实际 policy/tau。不要把同一错误同时当forward偏差和优化偏差重复扣除。

## 8. 与已有原件的精确关系

[1] ENCODER_INFORMATION_STATE_NDU_ZH.md，c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1：本页继承共同信息态/隐藏累计奖励条件，
只新增含z的联合矩及固定critic残差验收，不重新宣称任何现实encoder已充分。
[2] JOINT_MODEL_POLICY_IMPROVEMENT_ZH.md，6925356adbc596d4a3f064b65b810f79d42e5338：保留新旧核、initial/terminal及可行域区别；
本页给implicit误差常数与可核的critic/actor残差账本。
[3] BILEVEL_ENCODER_CONTROL_ENVELOPE_ZH.md，cd48a8878f3603755e46a5f19b401fa73f62677a：保留完整 y/z Jacobian、固定Delta及训练Delta附项，
strict action gap仅给局部固定分支；驻点分支与sharedNN不等于全局内层最优。
[4] 含g_z有限二点证明，4b7c119a9fc05d9ce8aca6919fdb8f987a9817b3：其明确域内单调性是(2)(3)的一个特例，域外反例仍保留。
以上四份本文实际全文读取；本页未读取或执行新的实验原件。

原same-RATE漏g_y单步增益更大、matched-step和g_z有限例、自然一步MSE负面、lambda500仍inconclusive的事实均不改变。
JointAtom经验表、TT选择器与policy90机制通过，不提供真实自然任务的e_mu/e_z、uniform b/tau、root改善下界或连续scheme误差。
当前这些自然量仍须实际闭合；本页不能据已有小门将 accepted 改成true。
