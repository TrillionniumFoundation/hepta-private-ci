# 一般离散 NDU 误差预算：独立数学审查

## 1. 审查结论与边界

审查对象是本轮 control_theory 通过消息提交的离散 implicit backup、固定 critic 残差、真实部署策略误差与 root 改进判据。本文独立补齐推导、条件和反例；最终作者文稿的本地身份另附交付清单，不把消息核心的审查冒称为尚未读取版本的全文审查。

在下列条件实际满足时，核心结论成立：

\[
E_H=e_H,\qquad E_k=L_kE_{k+1}+\epsilon_{\mathrm{op},k}+b_k,
\]
\[
0\le V^*_{\mathrm{fb},0}-V^\pi_0
\le 2E_0+\sum_{k=0}^{H-1}\left(\prod_{j<k}L_j\right)\tau_k.
\tag{1}
\]

这里的最优值属于固定模型、固定外部目标、共同合法信息/资源域下的反馈策略问题；它不等于共享神经参数已经达到全局最优。近似算子不必自身单调，也不必对所有可能的 continuation 函数准确；但其对本次已冻结 critic 的误差，以及真实算子的比较性、稳定性和定义域，都必须有证据。

本轮没有调用 H、GitHub 或执行候选模型、训练、CDF、LP、科学实验。本文中的反例和等式是独立数学推导；原 1152/2304 状态机制结果不能替代本文尚待测定的生产误差常数。

## 2. 真实离散合同必须先确定

采用“效用越大越好”的 max 约定。若软件最小化指数矩 q，应整体采用对应的 min 版本或先作完整的符号变换，不能只替换最后一行的比较符号。在阶段 k、共同信息状态 s 和合法控制 u 下，令完整联合原子为
\[
(p_i,r_i,s'_i,w_i,h,\text{terminal/cache/budget/reset metadata}),\quad
p_i\ge0,\quad \sum_i p_i=1,\quad h>0.
\]

若用 Brownian 线性投影解释 z，所需条件是相对于实际部署 filtration 和当前控制的条件矩：
\[
\sum_i p_i w_i=0,\qquad \sum_i p_iw_iw_i^\top=hI.
\tag{2}
\]

策略不能提前观察下一步创新再沿用这些条件矩。已知初始噪声后的 ODE/FieldSession 路径不会自动产生逐步 Brownian 创新；人工创新或回归基需要另立离散合同、绑定条件 law 和 Gram。

消息版采用加性合同
\[
X_i=r_i+C_{k+1}(s'_i),\quad m=\sum_i p_iX_i,\quad
z=h^{-1}\sum_i p_iX_iw_i,\quad y=m+h\,g(s,u,y,z).
\tag{3}
\]

式 (3) 的 z 不含待解 y。若改成耦合隐式 z 方程，其导数、根存在性和误差分母需要重新证明。

加性式 (3) 与旧 entropic 形式 \(\mathbb E[e^{-\eta r}C(s')]\) 不是同一目标的自动改写。更一般地可以声明 \(X_i=F(r_i,C(s'_i))\)，再验证 \(0\le\partial_vF\le L_F\)；此时下文 continuation 稳定常数相应乘上 \(L_F\)。是否需要 r 与 s′ 的配对，由实际 F 和噪声协方差合同决定，不能仅因名字含 joint 就推断。完整 joint 数据还需要与 w、时钟、终止和资源的对应关系。

STOP/已经完成的状态使用明确的 terminal/completion 算子，不除以 h=0。完成后是否吸收、是否继续计费或递归 driver 必须明定。自然 FINISH 沿当前已付费 field 直达 u=1 的大步，不能继承 CONTINUE 小步的稳定条件；若纳入式 (3)，需逐此动作验证。生成进度 h、真实 wall/NFE 费用与决策预算是不同变量。

## 3. 隐式根与单调性的充分条件

固定 s、u、h、z。令 \(F_y(y)=y-m-hg(y,z)\)。在共同有效域内要求：

- g 连续，相关导数存在或有等价的一侧/Lipschitz 证明；所有真实根、计算根及用于比较的 y/z 插值段均在域内。
- 存在括根端点 \(a\le b\)，使 \(F_y(a)\le0\le F_y(b)\)，或另给等价的存在性证明。
- 对相关域有 \(1-hg_y\ge\kappa>0\)。
- 对每个有正概率的原子，沿全部相关 continuation 插值有 \(1+g_z\cdot w_i\ge0\)。

前两项与 \(\kappa>0\) 一起给出域内唯一根。仅有 \(\kappa>0\) 只排除多根，不能单独保证根存在；也不能把落在域外的计算值事后 clamp 后仍沿用原方程。

由隐函数求导：
\[
\frac{\partial y}{\partial X_i}
=\frac{p_i(1+g_z\cdot w_i)}{1-hg_y}\ge0,\qquad
\sum_i\frac{\partial y}{\partial X_i}
=\frac1{1-hg_y}\le\kappa^{-1}.
\tag{4}
\]

因此真实算子对 continuation 单调，且在覆盖相关插值的域上有
\[
\|B^u(C)-B^u(D)\|_\infty\le L\|C-D\|_\infty,\qquad
L\le\kappa^{-1}
\tag{5}
\]

（一般 F 用 \(L_F/\kappa\)）。严格的根条件可以用 g 的一侧 y 斜率上界 \(\mu\) 表述为 \(1-h\mu>0\)；正 \(g_y\) 会放大误差，负 \(g_y\) 才可能使此因子收缩。

一个便于实施但较保守的正权条件是 \(\|g_z\|\|w_i\|\le1\)。Gaussian 无界支持与非零线性 z driver 无法仅靠“步长足够小”取得精确逐点正权，见第 9 节。

## 4. 单步误差预算与时钟交叉项

对本次固定的 Cnext，真实量为 m、z、h、g，数值量为 \(\widetilde m,\widetilde z,\widetilde h,\widetilde g,\widetilde y\)。定义实际方程残差
\[
\rho=\left|\widetilde y-\widetilde m-\widetilde h\,
\widetilde g(\widetilde y,\widetilde z)\right|.
\]

若
\[
|m-\widetilde m|\le e_m,\quad \|z-\widetilde z\|\le e_z,\quad
|h-\widetilde h|\le e_h,\quad
|g-\widetilde g|\le e_g,\quad \|g_z\|\le B_z,
\]

且 \(|\widetilde g(\widetilde y,\widetilde z)|\le G_{\rm num}\)，则
\[
\epsilon_{\rm op}
\le \frac{e_m+hB_ze_z+he_g+G_{\rm num}e_h+\rho}{\kappa}.
\tag{6}
\]

证明是在计算根处评估真实方程，并使用
\[
\widetilde h\widetilde g-hg
=h(\widetilde g-g)+(\widetilde h-h)\widetilde g.
\]

再以真实 \(y-hg(y,z)\) 的强单调下界 \(\kappa\) 转换残差。若只界住真实 g，则可改用 \(\widetilde h e_g+G_{\rm true}e_h\)；不能仍用 \(he_g+G_{\rm true}e_h\) 而漏掉时钟与 driver 误差的交叉项。

clock 改变 p、r、s′、w、z 的分母或合法动作时，相应影响也须进入 \(e_m,e_z\) 或另行比较合同；式 (6) 中单独的 \(G e_h\) 不负责吸收这些变化。计算舍入、实际 solver residual、decoder/terminal、模型漂移、编码信息损失和训练/推理成本应分账，避免把同一误差重复计入或遗漏。

## 5. z 误差、联合 law 与回归条件

即使条件均值误差为零，critic 的线性创新投影也可以有大误差。令标量 \(w=\pm\sqrt h\) 等概率，continuation 误差 \(D(w)=\varepsilon\,\operatorname{sign}(w)\)，则
\[
\mathbb E D=0,\qquad h^{-1}\mathbb E[Dw]=\varepsilon/\sqrt h.
\tag{7}
\]

在式 (2) 下，正交投影/Bessel 不等式给
\[
\left\|h^{-1}\mathbb E[Dw]\right\|_2
\le h^{-1/2}\|D-\mathbb ED\|_{L^2}.
\]

因此“critic 误差 \(\varepsilon\)”不能直接当成 z 误差 \(\varepsilon\)。driver 的单步项虽再乘 h，变成 \(B_z\varepsilon\sqrt h\)，在固定总时间、逐步最坏情形累积时仍可能要求误差随细化收紧。

对 n 个未平衡的独立 Gaussian 样本，即使 \(X\equiv c\)，估计 \(n^{-1}h^{-1}\sum X_iw_i\) 的每个坐标方差也是 \(c^2/(nh)\)。这是估计器的数学性质，不是本轮进行了抽样。精确平衡、中心化或带截距回归可以消除此常数泄漏，但要核实际实现，不能把理论零均值当成样本零均值。

若实际使用 \(z=\Sigma^{-1}b\)，需绑定中心化定义、Gram、正则化及 \(\lambda_{\min}(\Sigma)\)。当两侧可逆时，
\[
\|z-\widetilde z\|
\le \|\Sigma^{-1}\|
\bigl(\|b-\widetilde b\|+\|\Sigma-\widetilde\Sigma\|\,
\|\widetilde z\|\bigr).
\tag{8}
\]

ridge 改变算子，需要单独的偏差项。负回归权重也不能被当作第 3 节的非负概率。

对同一有界联合原子支持，若 \(|X|\le M\)、\(\|w\|\le C_w\sqrt h\)，且 law 的 total variation 为 \(\delta=\frac12\sum_i|p_i-\widetilde p_i|\)，则
\[
e_m\le2M\delta,\qquad e_z\le 2MC_w\delta/\sqrt h.
\tag{9}
\]

无界 Gaussian 支持不能直接使用此有限 \(C_w\)。可以改用带 w 权重的距离，或另证条件矩/尾部界。例如两 law 的零均值与协方差都精确为 hI、X 是同一有界测试函数时，对 signed measure 的 Cauchy–Schwarz 给 \(e_z\le2M\sqrt{\delta/h}\)。这些都是需要实际输入支持的条件界，并未测得本项目的 \(\delta\)。

同 outcome/next-state 边际不能自动控制 z：取 \(w=\pm\sqrt h\)，X 在一个 law 中与正 w 对应 1，在另一个 law 中反向配对。两边 X 与 w 的各自边际相同，均值同为 1/2，但 z 分别为 \(\pm1/(2\sqrt h)\)。

## 6. 固定 critic 残差定理的独立证明

令真实
\[
V^*_{k}=\sup_{u\in A_k(s)}B_k^uV^*_{k+1},\qquad
V^\pi_k=B_k^{\pi(s)}V^\pi_{k+1}.
\]

需要适当的可测性、合法 selector/近似 selector 或有限动作合同，使该 Bellman 值确实对应所声明的因果反馈策略问题。共同模型参数保持固定；不能把全局共享训练参数 θ 偷换成每状态可自由选择的 u。

冻结 \(C_0,\ldots,C_H\) 与数值 \(q_k^u(C_{k+1})\)，在相关真实可达域上证明
\[
|q_k^u(C_{k+1})-B_k^uC_{k+1}|\le\epsilon_k,\quad
b_k=\left\|C_k-\sup_u q_k^u(C_{k+1})\right\|_\infty,
\]
\[
0\le\sup_u q_k^u(C_{k+1})
-q_k^{\pi(s)}(C_{k+1})\le\tau_k,\qquad
\|C_H-G\|_\infty\le e_H.
\tag{10}
\]

由 supremum 的非扩张性与真实 B 的 L 稳定性，
\[
\|C_k-V^*_k\|_\infty
\le b_k+\epsilon_k+L_k\|C_{k+1}-V^*_{k+1}\|_\infty
\le E_k.
\]

同样，插入 \(\sup q\)、部署策略的 q 和真实 \(B^\pi C_{k+1}\)，三角不等式给更强的绝对界
\[
\|C_k-V^\pi_k\|_\infty
\le b_k+\tau_k+\epsilon_k+
L_k\|C_{k+1}-V^\pi_{k+1}\|_\infty
\le E_k+\sum_{j=k}^{H-1}\left(\prod_{i=k}^{j-1}L_i\right)\tau_j.
\]

二者相加得式 (1)。真实单调性使 Bellman 逐状态选择具有相应策略最优含义；单独的数值 norm stability 不能代替这一条件。

显式总预算是
\[
E_0=\left(\prod_{j=0}^{H-1}L_j\right)e_H+
\sum_{k=0}^{H-1}\left(\prod_{j<k}L_j\right)(\epsilon_k+b_k).
\tag{11}
\]

误差 \(\epsilon_k\) 只需在本次 Cnext 上成立；但其 state/action 域须覆盖所比较的 oracle 与实际部署的可达域，真实 L 还须覆盖 C 与相应真实值之间的 continuation。有限训练行、四态或 1152 状态的实测残差不能自动成为此 uniform 误差界。

## 7. action gap 与真正的 root 改进

对实际合法的有限控制集合，定义
\[
\sigma_a=\epsilon_a+L_a E_{k+1},\qquad
Q^*_a\in[q_a-\sigma_a,q_a+\sigma_a].
\]

只有某一控制的 lower 严格超过其余所有 upper，才证明它是真实唯一 greedy 控制。若 u 是连续分布、预算向量或共享网络参数，不能把有限 primitive 动作的枚举当作完整合法控制集合；例如 odds 约束下纯选某动作可能不可行。一般非线性 driver 对随机分布 u 的 backup 也不自动等于 \(\sum_a u_aQ_a\)。

即便真实反馈 oracle 最优控制已知，实际神经策略仍要以其真实 \(\tau_k\) 进入式 (1)。90 参数包含旧权重的函数嵌入不自动包含旧运行费用；新增 feature 的计算和预算影响必须实际计入。

两个已冻结候选 j=0,1 可分别使用 fixed-policy residual
\[
b_k^j=\|C_k^j-q_k^{\pi_j}(C_{k+1}^j)\|_\infty
\]

得到各自评价误差 \(E_0^j\)。对同一个外部输入/root 聚合合同，
\[
J(\pi_1)-J(\pi_0)
\ge C_0^1-C_0^0-E_0^1-E_0^0.
\tag{12}
\]

若另有 root 估计区间，先扣除其配对差半径或双方半径，达到事前规定的增益门槛后才接受。候选必须先冻结；自适应选择须有相应独立评估或 uniform/multiple-testing 合同。一般递归 driver 的 root 值不是普通末端回报的样本均值。

不同单位的误差不能混扣。例如 \(\mathrm{CE}(q)=-\log(q)/\eta\) 在两边 \(q\ge q_{\min}>0\) 时满足 \(|\delta\mathrm{CE}|\le|\delta q|/(\eta q_{\min})\)。平均 conditional CE 与对全输入混合后的 CE 是不同目标。也可以直接将有效 q 区间单调映射成 CE 区间。

## 8. 为什么物理占用还不够

沿真实 continuation 的插值，单步敏感核为第 3 节正 Jacobian 的路径积分。加性分支的积分被积项是
\[
K_i=\frac{p_i(1+b\cdot w_i)}{1-ha},
\quad a=g_y,\ b=g_z.
\tag{13}
\]

一般 F 再乘其 continuation 导数。该核不一定行和为 1。多步 performance difference/误差传播使用其乘积产生的未归一化测度 \(\nu_k\)，不自动是原物理访问概率。

因此只有局部 strict action gap 加某状态的物理概率 \(M>0\)，尚不足以给可验收的正 root 增益。定量下界还需正敏感度、相应扭曲占用和后续变化控制，或直接使用式 (12) 的 root 区间。

若生产只能取得验证分布 \(\mu_k\) 下的 L1/L2 residual，条件化扩展为
\[
|\delta J|\le\sum_k\int|\delta_k|\,d\nu_k+\text{terminal term}.
\]

将其换成验证误差，须另证 \(d\nu_k/d\mu_k\) 的上界或二阶矩。无 coverage/concentrability 证据时，有限行的平均 residual 不能转成 uniform 或 root 保证。

## 9. 反例与缺失条件记录

| 条件漏洞 | 独立反例或直接后果 |
|---|---|
| 连续比较性直接移植到离散式 | h=1，w=±1 等概率，g=2z，X(-1)=1、X(+1)=0，则 X≥0 而 y=−1/2；0 的 backup 为0。 |
| 有 norm stability 就称 Bellman 全局策略最优 | 上例下一层负分支可选 terminal 0或1、正分支只能0。逐状态选较大值1会降低 root；max 的全局选择反而在负分支选0。点态 greedy 与 root 最优分离。 |
| Gaussian 小步长自动正权 | g=βz、β≠0 时选 \(X=1_{\{1+\beta w<0\}}\)，任意 h>0 都有正概率负尾，backup 严格负。 |
| root 唯一性或稳定性不需 margin | g=ay 时 y=m/(1−ha)；ha趋近1会无限放大均值误差，ha=1时可能无解或多解。 |
| 只控制 continuation 均值 | 式 (7) 均值误差为0而 z 误差为 \(\varepsilon/\sqrt h\)。 |
| 有物理正概率就有正 root 改进 | h=1、g=z、w=±1 时负分支敏感权为0；该分支物理概率1/2，有 strict local gain 仍可对 root 完全无影响。 |
| 完整 joint 数据就等价完整风险偏好 | 独立零均值 ξ=±1 与 w 不相关时，X=ξ 和 X≡0 的 (m,z) 相同；仅靠此离散投影无法区分其额外风险。 |
| encoder 初值自动充分 | b=0/1等概率、terminal reward=1[a=b]，encoder把两输入映成同一个值。latent最佳值1/2，即使其 critic 完全正确，full-information最优仍为1。 |
| mask/预算改变可忽略 | 新模型放开不合法的高收益动作，或删去旧合法最佳动作时，即便共同剩余动作上的误差为0，原最优值比较仍可失败。 |
| reset 可恢复预算或时钟 | 每次成功概率1/2、实际只准1次时，真实成功率1/2；模型若零费用 reset 并恢复预算，可重复至成功而得到1。 |
| driver/critic 本身可自由最大化 | 固定输出而令 gθ=θ，y=m+hθ 可无界增加。评价 driver/外部目标须固定，critic只能有经证误差，不能把自评分提高当输出改进。 |

Brownian 线性投影外的风险反例不否定式 (3) 作为“被声明的离散效用”；它否定未经证明就把它等同于真实连续 NDU 或 decoder 全部风险。若实际目标需要完整 filtration、orthogonal martingale/jump 分量或连续离散一致性，必须另证。

一种可行的未来分工是：保留 Gaussian Euler 仅作不必单调的数值 q，真实 B 定义为已有存在/比较/稳定证明的连续标量 BSDE 步算子，再把对冻结 Cnext 的 scheme 误差计入 \(\epsilon_{\rm op}\)。本轮没有完成这一连续一致性证明。

## 10. B2/B3 生产验收应填写的字段

| 项目 | 实际需要的证据 | 本文不能代替的事项 |
|---|---|---|
| 共同信息状态 | 输入目标/context、编码版本、history/belief、预算、时钟、paid cache、完成标志、reset和噪声信息 | encoder信息损失或缓存状态混叠不能默认为0 |
| 真实目标/算子 | 加性或entropic合同、g与terminal、completion核、真实费用、合法控制/共享参数范围 | 同维embedding、旧机制门不等于真实目标一致 |
| 根/比较稳定 | 根存在域、κ、g_z范围、逐action正权、L、STOP例外 | 有限点导数探测不自动覆盖全域 |
| 联合输入与回归 | 原(r,s′,w,h,terminal/resource)配对、条件矩、Gram与ridge、版本 | 仅边际均值或input hash不提供数值误差 |
| 单步误差 | 对本次冻结Cnext的em/ez/eg/eh/ρ及状态/动作覆盖事件 | 不能以训练loss替代真实反事实law误差 |
| critic与部署 | 实际C checkpoint、b、合法sup/上界、共享策略真实τ、最终decoder/输出 | 拟议argmax不等于部署实现 |
| root接受 | 同输入分布/聚合器、独立评价或适当统计覆盖、E与CI同单位、事前增益门槛 | 局部四态修复、HIA整数一致性不是自然控制收益 |

本审查关闭的是消息版核心公式及其条件链的数学审查，并为实际 B2/B3 提供待填的验收结构。生产误差常数、可达域覆盖、真实自然任务的 root 收益和连续 NDU 一致性仍需独立实际证据。
