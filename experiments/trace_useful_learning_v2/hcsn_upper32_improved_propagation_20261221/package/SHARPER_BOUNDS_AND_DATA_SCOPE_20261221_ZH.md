# Reflected upper32 的更紧误差界：条件、证明与保存数据边界

本短文接续 upper32-residual-propagation-v1 的完整负结果，不改变其协议、常数、输出或结论。它只推导可进一步检查的界，不运行模型、不重算候选、不宣称 native interval 保证。实际 source 固定为 9ea7e0641c721818e683bd2eaa4535f0f1f848e5，路径 tools/hcsn/reflected_network_20261221/network.rs、reflected_boundary_20261221/reflected_ops.rs 和 codex-rs/hepta-neuron/src/hcsn_qvi.rs；原字及 SHA 见前一交付的 SOURCE_IDENTITIES.json。

## 1. 零质量差把 maxabs 改为 oscillation/2

令 u∈R^N 且 1^T u=0，a 为任意有限实测试函数，osc(a)=max_i a_i−min_i a_i。取 c=(max a+min a)/2，则

$$
a^Tu=(a-c\mathbf1)^Tu,\qquad
|a^Tu|\le\|a-c\mathbf1\|_\infty\|u\|_1
=\frac{\operatorname{osc}(a)}2\|u\|_1.
$$

该常数是零质量子空间上的精确诱导常数：分别在最大和最小坐标放置 +1/2、−1/2，即可在 L1 范数为 1 时取到界。一般 u 没有零质量约束时不能直接替换；若 m_u=1^Tu，则始终有

$$
|a^Tu|\le\frac{\operatorname{osc}(a)}2\|u\|_1+|c|\,|m_u|.
$$

对两个精确概率向量 p,p*，u=p−p* 的质量为零。对于实际浮点记录，必须核实或包络其质量差；不能因为 native validate 接受了约 1 的质量，就称差逐位为零。若各自质量偏差至多 eps、eps*，可代入 |m_u|≤eps+eps*，但这还没有覆盖字段求值与运算舍入。

字段还依赖边界 b。应先明确拆分

$$
a(b)^Tp-a(b^*)^Tp^*
=a(b)^T(p-p^*)+[a(b)-a(b^*)]^Tp^*.
$$

零质量改进只作用于第一项；第二项仍需边界 Lipschitz 界及 p* 的质量/L1 范数。对非负且单位质量的 p*，第二项不超过 L_a |b-b*|。若浮点 p* 允许负容差或非单位质量，应另包络其 L1 范数，而不是默认为 1。

在当前固定 reflected profile 中，Risk 的 active/age 测试函数都在 [0,1]，所以其概率差项可直接使用 E/2。Call 的 active 权重在 [0,1]；age 权重 gamma_j(b) 对 b 单调递减。因此定义明确的全域上下界

$$
m_C=\min(0,\min_j\gamma_j(b_{\max})),\quad
M_C=\max(1,\max_j\gamma_j(b_{\min})),\quad
K_C=(M_C-m_C)/2.
$$

同一已验证边界盒内，Call 概率差项可用 K_C E。这里是解析端点表达式；若只作 binary64 求值，所得到的 K_C 数值也只属于诊断，不能把未经包络的舍入称作全域 native 保证。前一计算的端点数值全为正、最大小于 1，提示 nominal K_C=1/2，但本短文不把这个提示替代严格数值包络。

对实际安装的正增益 g_C,g_P，保留原边界敏感性 A，可将原 G=g_C F_C+g_P 改为

$$
\widetilde G=g_C K_C+\frac12g_P.
$$

也可对组合测试函数 −g_C a_C+g_P a_P 直接求 oscillation，利用其符号/相关结构；但其全域范围必须另行证明，不能从两条独立观测记录推断取消。前式只是安全地分项求界。

## 2. 固定 gap 区间给出更小 Risk 边界常数

本节的 h 是 hitting solution，不是网格宽度。reset gap g=reset−b 属于固定区间 [g_min,g_max]=[0.25,0.65]。实际 exact analytic reflected 字段使用 k_+>0、k_-<0、L=2，且

$$
D_h=k_+-k_-e^{(k_--k_+)L}>0,
$$

$$
h'(y)=\frac{k_+k_-}{D_h}e^{k_-y}
\left[1-e^{(k_--k_+)(L-y)}\right]\le0,
$$

$$
h''(y)=\frac{k_+k_-}{D_h}e^{k_-y}
\left[k_--k_+e^{(k_--k_+)(L-y)}\right]>0
\quad(0\le y\le L).
$$

每个因子的符号给出所述单调性和凸性。h(0)=1，h'(L)=0，并且 0<h≤1。因此 −h' 随 y 递减，而 1−h 随 y 递增。令 psi(g)=2h(g)−h(g)^2，则

$$
|\psi'(g)|=2(1-h(g))[-h'(g)]
\le U_\psi:=2(1-h(g_{\max}))[-h'(g_{\min})].
$$

令 delta=exp(−discount*tau)，m=1−delta>0，
den(g)=1−delta psi(g)。由于 psi 单调递减，

$$
den(g)\ge d_{\min}:=1-\delta\psi(g_{\min})>0.
$$

实际 amplitude 为 a(g)=m/den(g)。对 active 测试函数 a(g)psi(y)，y 是固定网格 bin，边界导数的绝对值不超过

$$
\frac{m\delta|\psi'(g)|}{den(g)^2}\psi(y)
\le\frac{mU_\psi}{d_{\min}^2},
$$

其中 delta psi(y)≤1。对 age 测试函数 waiting_j a(g)psi(g)，使用

$$
\frac{d}{dg}[a(g)\psi(g)]=\frac{m\psi'(g)}{den(g)^2},
$$

并且 waiting_j≤1，得到相同界。因此有效的全域 gap-aware 常数是

$$
\widetilde L_P=\frac{mU_\psi}{d_{\min}^2}.
$$

它可以替换原很保守的 2[−h'(0)]/m，不改变控制器或 reference。若两个已证明上界都可用，可以取它们的较小值。该改进来自固定合法 gap 盒，而非从某个成功候选回选局部范围。

实际 native 用稳定表达式求 one_minus_hit，并存在 expm1/Taylor 分支及舍入；以上等式首先是源解析模型的实数结论。要给 native 严格数值保证，还需对 h、h'、正分母和字段舍入误差给出向外包络。普通 binary64 常数计算只能支持后续记录诊断。

## 3. 一步 Dobrushin 系数为什么恰好等于 1

对非负列随机矩阵 T，定义

$$
\delta(T)=\frac12\max_{j,k}\|Te_j-Te_k\|_1
=1-\min_{j,k}\sum_i\min(T_{ij},T_{ik}).
$$

若 1^T u=0，将 u 的正负部分分别归一化为概率向量，再利用凸组合的最大列距离，得到

$$
\|Tu\|_1\le\delta(T)\|u\|_1.
$$

当前状态恰为 40 个 active 和 8 个 age 状态，escape 固定为零。age1 的一列确定映到 age0；age2 的一列确定映到 age1。两列都是单位向量，支撑不交，距离为 2。因此每个合法单步 T(v,b_next) 都有 delta(T)=1。

这与 active diffusion 或长期混合并不矛盾。它说明不能通过假定单步人口收缩，把前一递推的 E 继承系数从 1 随意改为小于 1。需要真正的多步矩阵乘积或其他被证明的结构。

## 4. 任意合法非齐次 25 步的共同 minorization

以下结论只针对沿一条给定合法参数序列的**人口线性通道**；并不把全闭环反馈当成冻结参数。 这里“合法”专指下列实数模型域；native validate 另允许的边界、速度和质量容差，不自动包含在这些精确常数中。若扩到那个容差域，须重新给出向外保守的率/权重与舍入界。

固定全部参数域：
dt=0.0125、rho=1.5、S=0.4，所以 |v|≤0.6；
D=0.03125，网格宽度 h_grid=0.05。任意合法时刻的左右邻跃率均至少 1.5，因此每步邻跃概率至少

$$
m_0=dt\cdot1.5=0.01875=3/160.
$$

原 law_step 的最坏 pre-reflection stay 概率至少 0.39375，严格大于 m_0；上边界反射只增加该处 stay，不破坏下界。age 队列的移位概率为 1。合法 reset gap∈[0.25,0.65]，B3 完整四点支撑位于 active 索引 3..14；权重非负且和为 1，所以至少一个 reset 位置的权重不小于 1/4>m_0。

选择共同 active 目标索引 20（均为零基）：

- 任一 active 起点 0..39 到 20 的邻跃距离最多 20，随后可以 stay 填满 25 步。
- 任一 age 起点至释放最多 8 步；在释放时选取上述权重至少 1/4 的合法 active bin，从索引 3..14 到 20 最多 17 个邻跃，故在 25 步内可到达，再用 stay 补齐。
- 对每一初始列，可以选择不同路径，但最终共同目标行同为 20；所有路径只使用已给的合法邻跃、stay、age 移位与 reset 释放。每一步概率均至少 m_0。

所以对**任意**合法时变 T_0,…,T_24 的乘积 P=T_24…T_0，每一列都有 P_{20,j}≥eps，其中

$$
\varepsilon=m_0^{25}=(3/160)^{25}>0.
$$

所有列共同具有至少 eps 的质量，因此
$$
\delta(P)\le1-\varepsilon<1.
$$

这个界不使用实际 population occupancy，也无需枚举所有路径，只需上述一条统一构造。eps 约为 6.7×10^−44，极小；在 binary64 中直接算 1−eps 会得到 1。故它是一个合法但很弱的实数混合结论，不能宣称提供实际可用的收敛速度。没有计算它在保存数据上的性能，也没有据此改变前一负结果。

## 5. 非齐次多步估计仍有 forcing 与 feedback

令比较的两条人口路径满足
p_{n+1}=T_n p_n，p*_{n+1}=T*_n p*_n，定义
e_n=p_n−p*_n、zeta_n=(T_n−T*_n)p*_n。则

$$
e_{n+1}=T_ne_n+\zeta_n.
$$

在精确列随机、单位质量前提下 e_n 与 zeta_n 都是零质量。有限时域恒等式为

$$
e_N=P_{N:0}e_0+\sum_{j=0}^{N-1}P_{N:j+1}\zeta_j,
\qquad P_{b:a}=T_{b-1}\cdots T_a,\quad P_{a:a}=I.
$$

由 Dobrushin 系数可得

$$
\|e_N\|_1\le\delta(P_{N:0})\|e_0\|_1+
\sum_{j=0}^{N-1}\delta(P_{N:j+1})\|\zeta_j\|_1.
$$

已给 25 步 minorization 可进一步界
delta(P_{b:a})≤(1−eps)^{floor((b−a)/25)}，不足 25 步的末段使用 ≤1。不能把所有 forcing 都乘同一个完整 25 步系数；最近产生的误差尚未经历完整混合。

全闭环中 zeta_j 本身依赖边界差、控制器差、reset 坐标差以及前一人口误差。人口通道产品收缩不等于联合 (B,E) 系统稳定。尤其这个 eps 几乎为零，远不能抵消之前观察到的保守反馈放大。普通浮点质量缺陷、非精确列和及字段误差还需另外进入 forcing 或质量分量。

## 6. 实际时变 Jacobian 与权重不能偷换成全域界

对于精确平滑的有限维一步映射 F，有限差满足
$$
F(x)-F(x^*)=\int_0^1 J_F(x^*+s(x-x^*))\,ds\,(x-x^*).
$$
沿 reference 点的一个 Jacobian 只提供局部线性化，不自动覆盖整个线段。要作为有限误差证明，必须验证线段/管状域内的 Jacobian 上界，或加上有界二阶余项。实际 B3 在 stencil 接缝虽有平滑拼接，也仍需覆盖 admissible 域；native 数值分支的误差不能凭解析光滑性忽略。

若有真正覆盖该域的非负块界 B_n 和权重 w_n>0，使
B_n w_n≤alpha_n w_{n+1}，则加权无穷范数满足
$$
\|e_{n+1}\|_{w_{n+1},\infty}
\le\alpha_n\|e_n\|_{w_n,\infty}
+\|r_n\|_{w_{n+1},\infty}.
$$
有限时域按完整 alpha 乘积累积。若要把它解读为实际单位下的渐近稳定，还需权重的上下界与范数等价性；任意让 w_n 随时间爆炸，可以人为得到小 alpha，却没有真正控制原单位误差。

## 7. 当前保存数据够做什么

现存输入足够在新、独立冻结协议下，对已存残差应用第 1–2 节改良常数，再计算原三组递推。实际安装系数、固定物理 source、forced 设计行、残差、原实际 forced features、固定头和自由 features 全部存在；不需要新增 body/law/solver 调用。它仍是自适应研究 follow-up，不是新的独立确认实验，不覆盖首版结果。

现存输入不足以声称以下对象已经核验：

| 对象 | 缺失或限制 |
|---|---|
| 实际自由人口占用加权的 transition 差 | 每时刻 48 维 population，特别是 releasing age0 质量未存 |
| 实际自由路径的 T_n 与其产品 | 自由候选逐时边界/velocity 未存，只存平均/最终 feature |
| 实际闭环逐时 Jacobian | population 权重进入字段边界导数和 moving-reset 导数；两个 Call/Risk 观察值不能唯一恢复 |
| native 的严格有限误差证书 | 无舍入/字段/质量缺陷 interval enclosure；普通保存 f64 对账不够 |

forced 行中的 self、drive 与最终 forced feature 能用于近似重建 forced 边界/速度序列并作**另立范围**的矩阵代数诊断；这并不等于已保存自由 T_n，也不必然恢复原边界的逐位值。当前短文未构造这些矩阵、更未重跑人口 law。若进行此类后续，必须明确新增的算子构造/运算成本、近似来源和适用范围。

所有上述改良都是标准零质量对偶范数、有限状态 Markov 混合与扰动理论在此实际 source 合同上的应用，不称原创训练定理，也不赋予 HIA/runtime 未取得的训练效果或部署授权。
