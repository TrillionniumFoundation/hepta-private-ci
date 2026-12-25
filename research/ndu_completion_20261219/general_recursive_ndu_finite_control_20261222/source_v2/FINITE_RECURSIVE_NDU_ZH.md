# 有限条件 law 下的一般递归 NDU：比较、控制与数值接合

状态：SOURCE_ONLY。原版证明先于 v1 参考核冻结，本版包含独立审阅后的文字修订；没有运行新模型、资格、H 或连续时间求解器。旧 Golden14 v2、Q32 路径折叠、η=5 实验及所有失败记录均不修改。来源编号对应 SOURCE_BINDINGS.json，均为固定 Git 原文；这里的有限定理是新增证明。

## 1. 实际定义不是同一个模型

| 固定来源 | 实际定义 | 本文能接合的部分 |
|---|---|---|
| S01 Neural Foundations 内部稿，定义及离散式 | \(du=h_\theta dt+\sigma^h_\theta d\mathcal Z^h\)，\(dV=-[f_\theta(c,u,V)-\lambda\mathcal L]dt+\sigma d\mathcal Z^V\)，\(V_T=0\)；离散式在条件期望内评价下一期 V | 固定神经参数、有限控制菜单、显式 forward 联合核之后的标量递归；一般 Lipschitz 并不自动保证显式离散比较性 |
| S02 UPA 内部修订稿 | 固定控制的 additive payoff，价值算子为 \(\sup E[\int g+\Psi]\)；一般 martingale 表示显式保留正交 N | 其非扩张证明使用 additive 结构，不能原样移给任意 \(f(Y,Z)\) |
| S03 OR/NDU 内部稿 | \(g(x,y,\alpha)=f(x,\alpha)-\lambda\mathcal L(x,\alpha)-\rho y\)，固定控制时不依赖 z；联合控制改变 external/preference drift | 是 affine-in-y 子类；文中控制选择器引入梯度不等于任意 Z-dependent driver 已被实现 |
| S04 仓内 NDU_FBSDE_SPEC | \(U=\operatorname{project}E[Y+h f(k,P,\ldots,Y,Z)]\)，\(Z\Sigma=B\)，必须中心化并声明 increment/rate 单位 | 本文的完整 law、回归、投影顺序直接对应这个候选离散式 |
| S05/S06 recursive.rs / fixed.rs | 一条外供有序路径，\(U_k=\operatorname{clip}(r_k+\operatorname{RN}_{Q32}(d_kU_{k+1}))\) | 单支、零噪声、affine driver 的特例；没有条件 law、动作优化或完整策略搜索 |
| S07 generation_control.rs | finite budget/horizon 下 Expected 或 fixed-η nested-entropic DP，F64 | 已有有限控制骨架；它的 enum 没有一般递归 driver |
| S08–S10 | 分层样本的中心矩估计、Cholesky 回归、系数/单位/转换绑定 | 已有数值与来源部件；样本回归或非零 digest 都不证明完整条件 law、比较性或 encoder 充分性 |

S01/S02/S03 是当前固定内部源码版本，不称 SSRN 初版全文或正式发表版本。S01 的 fully-coupled 附录允许 forward 依赖 V、Z；本文要求 forward law 事先固定，不解决该同时耦合问题。S01 的 continuous-limit 段还明确假设了价值函数收敛；本文不将这一假设改写为已证明结论。[S01:503–641,1137–1177; S02:135–182,201–269; S03:249–279,318–375]

## 2. 冻结的有限合同

固定目标 J、外部评价标准、神经参数 ψ、单位、数值 profile、合法动作目录和有限 rank \(0,\ldots,H\)。控制 a 可以包含原文的 preference-control 坐标 θ，但 ψ 是定义这些坐标如何作用的固定网络权重；运行中不能重新训练 ψ 后仍称同一个控制问题。[S04:90–114]

状态 s 必须是可观察的完整 public history，或已证明充分的增广状态。一个合格商状态要求：映射到同一 s 的所有合法历史，有相同动作菜单、终端核、投影、driver 参数，以及在每个动作下相同的
\[
\operatorname{Law}(s',m,\text{physical cost},\text{driver inputs}\mid\mathcal F,a).
\tag{1}
\]
初始 encoder、preference、已生成内容、共享前缀/cache、剩余资源、累计支付和风险信息按实际依赖加入。只有可见 bit 或同一 mask 不足以推出(1)。一般 driver 不能自动只用 entropic 特例已证明的 \((\pi,\sigma)\) 两个统计量；必要时保留整个有限隐藏历史的条件分布。

对每个(s,a)，提供完整有限联合 atoms \(i=1,\ldots,n\)，\(p_i>0,\sum p_i=1\)。零质量事件可事前明确删除；失败、abstain、fresh Emit 输出不能通过成功条件化删除。每个正分支规定后继或真实终端值、资源消耗 \(c_i\ge0\)、噪声增量和 driver 输入。所有非终止分支严格降低 rank；后继资源必须是 \(b'=b-c_i\ge0\)。共享前缀只支付一次；选择、模型切换、decoder 和 Emit 成本属于相应原子，未知不能填 0。

这里的纯动作策略在每个可见历史选择目录中一个动作。外加随机化只有在该 lottery 自身的 law、何时揭示、费用和 utility 评价顺序已登记时才成为目录动作。对一般非线性递归，不能从“有限纯动作最优”直接推到任意未登记的混合策略。

标量 continuation 各分量在已声明盒中，投影为与 y 无关的固定区间 \([L_s,U_s]\)。向量 utility 需要额外的锥序和最大元/标量化合同，本文不声称一般 Pareto 向量有一个数值 max。每个合法状态至少一个可终止动作。Root 同μ hard 门若非矩形可拼接，必须另外保留承诺约束状态；仅有 pathwise budget 不能替代它们。

## 3. 完整条件回归与离散 driver

设 \(m_i\in\mathbb R^d\) 已中心化，\(\sum p_i m_i=0\)，
\[
\Sigma=\sum_i p_i m_im_i^\top>0,\quad
\bar y=\sum_i p_i y_i,\quad
\Sigma z(y)=\sum_i p_i m_i y_i.
\tag{2}
\]
本文 z 用列向量；仓内 \(Z\Sigma=B\) 的 Z 是其转置。实现应解线性方程，公式中的逆只用于证明。不得把 Σ 偷换成 hI；若储存 rate Q，必须同时作 \(\Sigma=hQ\) 的单位换算。[S04:67–79]

定义
\[
n_i(y)=y_i-\bar y-z(y)^\top m_i.
\tag{3}
\]
由(2)，\(E[n]=0,E[mn]=0\)。因此 \(y=\bar y+z^\top m+n\) 是完整有限条件分解。若想丢掉 n，必须证明 designated noise 张成所有相关均值零结果。对全部 y 的充分必要条件是带权中心化矩阵秩 n−1；Σ 正定只说明列独立，若 d<n−1 仍可能有非零 n。本文核保留 n；require_full_span 模式另核 n=d+1 与正定，不能用一组偶然为零的残差证明一般表示。

登记 S04 的显式下一值 profile：
\[
A_{s,a}(y)=\Pi_s\left(\sum_i p_i\{y_i+h f_{s,a,i}(y_i,z(y))\}\right),\quad h\ge0.
\tag{4}
\]
当前时刻参数 driver 是各 i 使用同一函数的子类。允许 i-dependent payoff/branch cost 的版本是明示的离散 joint-outcome profile，不冒称 S01 的连续时间系数在未来信息上适应。forward 核必须不依赖正在求解的 y,z；否则是另一个耦合问题。

还需分清“下一值回归”与“整个显式 Euler 项的 martingale 分解”。令 \(F_i=y_i+h f_i(y_i,z(y))\)，\(\bar F=E[F]\)。完整恒等式是
\[
z_F=\Sigma^{-1}E[mF]=z(y)+h\Sigma^{-1}E[m f],\quad
n_{F,i}=F_i-\bar F-z_F^\top m_i,\quad
y_i-U=-h f_i+z_F^\top m_i+n_{F,i}+(\bar F-U).
\tag{4a}
\]
通常 \(z_F\ne z(y)\)，clip 还产生 \(\bar F-U\)。S04 的下一值回归是其明确的候选离散约定，不能据(3)声称同一个 z 已精确表示(4a)的全部增量。本核同时保留这两套回归/残差，不把 driver 随机项或 projection correction 藏进0。例如 p=(1/2,1/2)、m=(-1,1)、y=(0,1)、h=1、f=y 时 z=1/2 而 z_F=1。

投影位置是语义：\(\Pi E[\cdot]\) 不等于 \(E\Pi[\cdot]\)。两个各1/2分支，terminal=(0,1)、instant=1/2、discount=1、clip=[0,1]，先平均再 clip 得1；逐路径 clip 再平均得3/4。二者都保序，却不是同一 utility。因此不能将现有 recursive.rs 各路径反折后取均值称为实现(4)。

## 4. 比较定理与可检查的条件

在 continuation 盒上先取 C1 driver。固定 p,m,Σ 后，未投影算子的第 j 个偏导为
\[
p_j\left[1+h f_{j,y}(y_j,z)
+h\left(\sum_i p_i f_{i,z}(y_i,z)\right)^\top\Sigma^{-1}m_j\right].
\tag{5}
\]
证明：\(\partial z/\partial y_j=p_j\Sigma^{-1}m_j\)，对(4)逐项求导。若每个括号在整个盒及相应 z 域非负，沿 y≤y′ 的直线积分，得到 \(A(y)\le A(y')\)；固定 clip 保序。对有限 ReLU driver，逐段使用相邻斜率区间即可，折点连续，不能仅抽样导数。

一个直接但可能保守的充分条件是
\[
 f_{i,y}\ge-L_y^-,\quad\|f_{i,z}\|\le L_z,\quad
 h\left(L_y^-+L_z\max_j\|\Sigma^{-1}m_j\|\right)\le1.
\tag{6}
\]
界必须覆盖整盒。它是本显式离散式的条件，不是所有连续 BSDE 比较定理的必要条件。小协方差/大杠杆增量会使允许步长很小；参数未知即未认证，不能补0。

若两个已比较的 driver \(f\le\widetilde f\) 对所有输入成立，且 p、h、Σ、投影及菜单相同，则固定 y 时 \(A_f(y)\le A_{\widetilde f}(y)\)。配合单步保序和终端排序可归纳得到整策略和最优值排序。改变菜单、预算或实际条件分布时不能直接套这一比较。

必要反例：p=(1/2,1/2)，m=(-1,1)，Σ=1，h=1，f=2z，clip 足够宽，则
\[
A(y_-,y_+)=(-y_-+3y_+)/2.
\tag{7}
\]
(0,0)≤(1,0)，根值却由0降到−1/2。给负分支一个动作选0或1、正分支固定0，局部最大选1导致根−1/2，而完整策略最佳选0得0。Lipschitz、有限数值和存在最大值都不能代替比较性。参考核必须拒绝该 driver 的控制用途。

## 5. 有限存在、Bellman 与时间一致性

定理：在第2节合同、全状态/动作的(4)可定义及第4节比较性下，按 rank 递推
\[
V(s)=\max_{a\in\mathcal A(s)}A_{s,a}\bigl((V(s_i))_i\bigr)
\tag{8}
\]
（终止原子用其登记 G），存在并给出该固定有限、可拼接纯动作目录的最优值。相等按输入动作顺序选第一项。

证明：有限集合且每个原子值有界，任何固定完整策略可沿 rank 唯一反折；有限策略数保证存在某个最优。末层取最大。若下一层 V 逐点支配任意策略 continuation，比较性给当前 A(V) 支配该策略当前值，max 仍支配。每个后继的已选策略可合法拼接，便得到达到 V 的策略；归纳结束。若只给 coarse encoder 而无(1)，或实际约束不允许拼接，这一达到步骤无效。

弱时间一致性：构造出的 Bellman 策略在每个所到状态都选择该状态子问题最优动作，且 continuation 相等/排序被向前保持。**不是每个根最优策略都必须在每个后继最优**：clip 饱和或零敏感权重可以隐藏后继损失。例如根 clip[0,1](2+v)，child 可选0或1，两者根值均1；child选0仍根最优而局部次优。要从任意根最优推出所有正概率后继最优，还需相应严格比较、未饱和及可拼接。

(8) 的“时间一致”是已定义嵌套 utility 的性质，不表示它等于把终端收益代入某个静态 CE。固定η entropic 在相容费用和终端累计收益下有特殊 tower/指数变换；一般 f 没有这项代数。完整策略 root 混合的后验权重也必须由共同观测下的完整联合 law 更新，不能每步重置为原先验。

root 同μ moment/quality/pixel/MAC 门跨 context 联结，通常非矩形。可行恢复要么继续完整列验收，要么携带合法的分支承诺/风险预算并证明其递推；有限罚项、每状态瞬时过滤或本定理的 scalar max 都不能自行证明原 hard 门。

## 6. 最小非 entropic driver 原语

参考核只实现明确的有理参数子类（d=0或1）：
\[
f_i(y,z)=r_i-\beta_i y+\sum_{\ell=1}^{q_i}v_{i\ell}\max(w_{i\ell}y+b_{i\ell},0)+\gamma_i z.
\tag{9}
\]
q_i≤2。参数是固定数，有限动作可各有不同参数。它含 affine discounted profile，也含真正非线性 continuation 和非零 Z 通路；不是一般任意网络的认证器。

令
\[
\ell_i=-\beta_i+\sum_\ell\min(0,v_{i\ell}w_{i\ell}),\quad
u_i=-\beta_i+\sum_\ell\max(0,v_{i\ell}w_{i\ell}),\quad
\bar\gamma=\sum_i p_i\gamma_i,\quad t_j=m_j/\Sigma.
\]
d=0时强制 m=γ=0，并取 t=0。精确核验
\[
1+h\ell_j+h\bar\gamma t_j\ge0\quad\forall j.
\tag{10}
\]
这覆盖所有 ReLU 段及折点；无需把未知导数当0。相应上界
\[
L_A=\sum_jp_j(1+h u_j+h\bar\gamma t_j)=1+h\sum_jp_j u_j
\tag{11}
\]
非负且是 sup-norm Lipschitz 上界，clip 只会降低它。只有 L_A≤1 时可称非扩张。affine γ≠0 的“有效 utility 权重”可能与 p 不同；物理期望成本仍是 \(\sum p_i c_i\)，pathwise budget 仍逐正支检验。

每次求值同时输出 y均值、Σ、z、下一值残差、z_F/Euler项残差、raw/clip值、(10)下界、(11)、物理期望成本与投影标记；控制层输出每个动作值、选中索引和已消费工作。来源/数值/预算拒绝返回 rejected，不以0替代 unavailable。输入是完整有限 JSON law，不读取模型、不生成未见分支、不选真实策略。

## 7. Q32 路径的精确嵌入与误差

实数单支取 h=1、r=instant、β=1−discount、γ=0、无 ReLU，即(4)的 \(\Pi(r+d y)\)。同一组已量化输入、0≤d≤1 下，现代码在乘积上做 nearest/ties-even，每步误差≤\(2^{-33}\)，clip 是1-Lipschitz，故
\[
e_k\le d_k e_{k+1}+2^{-33},\qquad
e_0\le e_T+\sum_{j=0}^{n-1}2^{-33}\prod_{i<j}d_i\le e_T+n2^{-33}.
\tag{12}
\]
它不包含量化前真实参数/费用/终端的偏差，后者必须另加；对同一组已量化参数的实数递推，向无限时域延伸须另外核实终端影响消失；累计舍入误差的统一上界还须核实折扣乘积权重的可求和性。统一严格收缩是一组充分条件，并非必要条件。例如 \(d_i=(i+1)/(i+3)\) 满足 \(\prod_{i<j}d_i=2/[(j+1)(j+2)]\to0\)，这些权重之和为2，但 \(\sup_i d_i=1\)。量化误差上界本身不证明 Q32 无限迭代的极限存在，也不证明误差趋零。乘法 ties-even 单调，非负 d 与 clamp 保序；i128 乘积/加和与最终 i64 检验依旧是运行条件。参考中的 Q32 算术检查不替代 crate 的 digest/sequence/admission 资格。

多原子新条件 driver 的 Q32 求和、概率和 Z 除法并未由 recursive.rs 定义；本包用 exact rational，不声称现 Q32 路径已升级为条件控制。

## 8. 离散误差与连续模型边界

在同一状态域、同一菜单与相同合法策略集合，若真实单步 A 的 Lipschitz 上界为 L_k，候选算子 \(\widehat A\) 在整个 continuation 盒上有统一误差 ε_k，终端误差≤ε_T，则固定策略和最优值均满足
\[
E_T=\epsilon_T,\qquad E_k=\epsilon_k+L_k E_{k+1}.
\tag{13}
\]
证明是插入 \(A(\widehat y)\)、使用局部误差与 Lipschitz，再取同菜单 max。若候选 DP 选出的策略可在原模型执行，则其根次优≤2E_0。动作有超过2E的真实分离时可认证选择稳定；没有分离就只能报值区间。停止/Emit规则变动时须重新验证同一策略集合。

固定 p,m,Σ 的 driver 统一误差≤ε_f 给 ε_k≤h ε_f。神经拟合训练误差不是全域 ε_f。条件 law 或 Σ 改变时还须界 z 的变化，不能只界 reward；下面给可检查界。

若 |y_i|≤Y、||m_i||≤M，另一个已对齐、同样中心化的模型满足 \(\|\Sigma^{-1}\|\le1/\kappa\)、\(\|\widehat\Sigma-\Sigma\|\le e_\Sigma<\kappa\)、\(\|\widehat b-b\|\le e_b\)，b=E[my]，则
\[
\|\widehat z-z\|\le {e_b\over\kappa-e_\Sigma}
+{e_\Sigma MY\over\kappa(\kappa-e_\Sigma)}.
\tag{14}
\]
这是 resolvent identity 与 \(\|b\|\le MY\)。界覆盖所有 y 才能用在(13)。若 p/m/状态对应都未知，不得填这些 e 为0。固定同 atoms 的 TV≤δ 可分别用有限和给 e_b、e_Σ，实际还要重做中心化；本式不替未观测新 atoms建立耦合。

对某个连续 NDU 若另证同一完整表示、forward稳定/误差、边界/投影一致，以及局部 consistency defect≤C h^{1+α}、L_k≤1+Lh、terminal error，(13)才推出全局O(h^α)（另加核/机器误差）。固定 Q32精度若每步误差不随h缩小，其累计约O(2^-32/h)，不能自动趋零。有限可枚举图的存在性不是连续耦合FBSDE存在性，亦不是神经训练全局最优。

## 9. 最小下一步与不变边界

本包交付 proof→有界有理核→预定有限 checks；Root 可单次运行，核完整工作账与所有拒例。第一阶段没有真实生产 law输入，不增加模型/训练，也不借新的合成资格提升旧实验结论。实际接入须提供(1)联合 law/状态绑定、固定driver profile及整盒比较条件的验证、所有费用和真实终端定义。当前代码的回归/固定点残差只能作为部件，不能替代这些条件。

已有 accepted η=5 两输入三完整策略库最优仍为 mean600；本一般合同没有产生新收益。新增方法价值是明确何种非 entropic driver可以安全进行有限控制，何种必须先拒绝或改离散格式。所有未核 machine/scorer/encoder/费用常数保持未知。
