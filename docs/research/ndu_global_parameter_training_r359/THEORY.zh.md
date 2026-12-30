# 全局 NDU 的参数梯度与初值训练：有限状态条件定理

状态：独立数学复核完成，三项最小假设补正与接口说明已采用；没有新的模型、求解器或训练实验。本稿延续 R357 的有界递归 NDU 与 STOP 合同，以及 R358 的联合概率稳健组合问题，不把已保存的局部梯度自动视为本定理的实例。

## 1. 训练对象和推理对象

给定输入 x，encoder 产生完整初值 Z0=Eθ(x)。Z0 可以包含可变长编码 context、有效长度、读取位置、时钟和 neuron state；后续生成只访问这个状态。输出 portfolio 的控制 a 决定模态计算分配、神经元推进、解码、继续或停止。不同模态的原始像素、波形和 token 不需要位于同一个可直接相加的向量空间。

本稿在固定有限状态 S 上证明求解后价值对参数的导数。状态必须保留控制所需的 Markov 信息；从真实生成系统到该有限模型的误差另由 R357 的 kernel/encoder 误差合同处理。不能把任意压缩后的经验 score 表自动称为该系统的真实转移律。

训练目标是
\[
  J(\theta)=q_\theta^\top V_\theta^*,
\]
其中 qθ 是由输入分布和 encoder 诱导的初始状态概率，Vθ* 是每次推理允许动态选择控制的全局递归价值。固定有限网格上的 qθ 可由可微软分配构造；硬分箱的离散初态通常不具有所需导数。连续 Z0 的空间导数需要对应的连续状态正则性，不能从有限状态定理直接推出。

c 表示完整步费用；若上游给出费率，应先乘固定 δ，并计入显式参数导数。encoder 内部可微也不单独保证 q 可微；实际分布映射和积分—微分交换条件必须成立。

θ 可影响初始分布、生成转移概率、最终输出质量和计算费用。推理时优化 a；训练时改 θ。对 θ 的非凸优化没有因内层组合问题可解而自动获得全局最优保证。

## 2. 参数化 Bellman 算子

S 有限，普通控制集合 A_i 有限；指定 terminal 状态仅有 STOP。固定
\[
 B>0,\quad 0\le\lambda<\rho,\quad \beta\ge0,\quad \beta B<1,\qquad
 \delta_a\ge\delta_{\min}>0.
\]
参数在开集 Θ 的局部邻域内变化。g_i(θ)∈[-B,0]、c_i(a,θ)≥0，均连续可微。G2 及其后的训练梯度结论另要求 q:Θ→Δ(S) 在所用邻域连续可微；G1 本身不依赖 q 的可微性。时长 δ_a 和 ρ、λ、β 在本稿固定；若训练它们，必须增加相应显式偏导及统一界。

每个 i,a 有固定非空紧不确定性参数集 Ξ_ia；p_ia(θ,ξ) 是 S 上概率，关于 θ 可微，且 p_ia 与 D_θp_ia 都对 (θ,ξ) 联合连续。允许以固定集合参数化变化的概率集合，但不允许忽略实际依赖 θ 的集合边界。

对 v∈[-B,0]^S，
\[
 \mu=p^\top v,\quad \nu=p^\top(v\odot v),\quad
 r=\sqrt{1+(\nu-\mu^2)/\delta_a},\quad
 R_a(p,v)=\mu-\delta_a\beta(r-1).
\]
定义 H_a(A)=(1+δ_aρ)A+δ_aλ log cosh A，ψ_a(z)=max{0,H_a^{-1}(z)}，以及
\[
 (T_\theta v)_i=g_i(\theta)+
 \max_{a\in A_i}\inf_{\xi\in\Xi_{ia}}
 \psi_a\!\left(R_a(p_{ia}(\theta,\xi),v)-g_i(\theta)-c_i(a,\theta)\right).
\]
terminal 行等于 g_i(θ)。空 continuation 集按 terminal 处理。

动态稳健解释采用与逐行 inf 相同的矩形条件不确定性。若真实环境要求跨状态或跨时刻共享一个未知参数，须把相关 belief/环境信息纳入状态并重新证明 Bellman 等价；独立逐行最坏律不能直接代替静态耦合模型。独立审阅报告第8节给出两者分别为 −7/8 和 −13/16 的五状态反例。

每行选择最优控制；同一个条件联合律作用于整项 continuation value。若一个 action 本身来自 R358 的连续组合子问题，须先证明该子问题的相应 envelope 可微性；本稿有限 action 定理不暗中把任意连续非凸控制换成有限集合。

## 3. 统一稳定性

对固定 p，
\[
 \frac{\partial R_a}{\partial v_j}
 =p_j\left[1-\frac{\beta(v_j-\mu)}r\right].
\]
因为 |v_j-μ|≤B、r≥1，全部分量非负；其和恰好为1。于是 R_a 在合法值域内单调、关于 sup 范数1-Lipschitz，且 min(v)≤R_a(p,v)≤max(v)。

对 A>0，H'_a(A)=1+δ_aρ+δ_aλ tanh A≥1+δ_aρ。带 STOP 的 ψ_a 全局 Lipschitz 常数至多 (1+δ_aρ)^−1：跨零区间可用 ψ(0)=0 与正半轴导数界。

因此 Tθ 把共同盒 [-B,0]^S 映回自身，且
\[
 \|T_\theta u-T_\theta v\|_\infty\le
 \alpha\|u-v\|_\infty,\qquad
 \alpha=(1+\delta_{\min}\rho)^{-1}<1.
\]
上界来自 R≤0、c≥0 和 ψ(-g)≤-g；下界来自 ψ≥0。故每个 θ 唯一固定点 Vθ* 存在；不要求不同 θ 的 gθ 相同。

若 ||Tθv−Tϑv||∞≤L_T||θ−ϑ|| 在共同盒上一致成立，则
\[
 \|V_\theta^*-V_\vartheta^*\|_\infty
 \le\frac{L_T}{1-\alpha}\|\theta-\vartheta\|.
\]
这是参数稳定性，尚不是处处可微或有限步改善保证。

## 4. 可微分支的精确条件

固定 θ0 及其价值 V*=Vθ0*。对每个非 terminal 行，要求以下两种情形之一。

- 严格 STOP：对每个 continuation action，其最坏 raw advantage R−g−c 严格小于0；因此邻域内该行恒为 g。
- 严格继续：最优 action 唯一且与其他 action 有严格价值间隙，最坏 raw advantage 严格大于0；所选 action 的 ξ 最小化子在一个邻域内唯一。可替换的充分条件是该邻域每点所有活跃最小化子的完整 (θ,v) 偏导相同且公共偏导连续；不能只要求同一均值/方差。

在紧集和连续性条件下，最小化子在唯一解处随参数连续。直接比较原/扰动两个最小化子上的函数值，得到上下差商夹逼，从而 envelope 的偏导就是原最小化子处的显式偏导。有限 action 的严格间隙使最优 action 在邻域不变。STOP margin 使零截断分支不变。故 T 在 (θ0,V*) 附近存在 C1 分支。

若仅“最小化子唯一在一点”，要使用上述 C1 邻域结论，还需该邻域的唯一性或等价的 C1 envelope 条件。以下定理明确以局部 C1 envelope 为条件；孤立点的一阶方向导数不替代该条件。

### 定理 G1：全局固定点导数

令 M=∂_vTθ0(V*)、C=∂_θTθ0(V*)。则
\[
 D_\theta V_\theta^*\big|_{\theta_0}=(I-M)^{-1}C
 =\sum_{k=0}^{\infty}M^kC.
\]

证明：STOP/terminal 行的 M 为零。继续行，写 a_i、p_i 为所选最优 action 与最坏概率，A_i=V_i*−g_i>0，并定义
\[
 d_i=\frac1{1+\delta_{a_i}\rho+\delta_{a_i}\lambda\tanh A_i}.
\]
则
\[
 M_{ij}=d_i p_{ij}
 \left[1-\frac{\beta(V_j^*-\mu_i)}{r_i}\right]\ge0,\qquad
 \sum_jM_{ij}=d_i\le\alpha.
\]
因此 ||M||∞≤α<1，Neumann 级数收敛，I−M 可逆。对 F(θ,v)=v−Tθv 用隐函数定理得到局部 C1 固定点。第3节的唯一性和参数连续性把此分支识别为原 Vθ*，再微分固定点恒等式即得公式。证毕。

对各参数坐标 ℓ，继续行的直接导数为
\[
 C_{i\ell}=(1-d_i)\,\partial_\ell g_i
 +d_i\left\{
 \sum_j\left[V_j^*-\frac{\beta}{2r_i}
 ((V_j^*)^2-2\mu_iV_j^*)\right]\partial_\ell p_{ij}
 -\partial_\ell c_i
 \right\}.
\]
这里 ∂p 只取原最坏 ξ 和原 action 固定时的显式 θ 偏导；不把最坏 ξ 的移动多算一次。STOP/terminal 行 C_iℓ=∂ℓg_i。由于概率和恒为1，Σ_j∂ℓp_ij=0。

### 定理 G2：一次 adjoint 给出全部参数 credit

设 q=qθ0，解
\[
 (I-M^\top)\ell=q.
\]
则
\[
 \nabla_\theta J
 =(D_\theta q)^\top V^*+C^\top\ell.
\]
由 M≥0、q≥0，
\[
 \ell=\sum_{k=0}^{\infty}(M^\top)^kq\ge0,\qquad
 \|\ell\|_1\le\frac1{1-\alpha}.
\]
证明：链式法则与 G1，并将 q^T(I−M)^−1 转置；级数逐项非负及范数界立即成立。

M 的每条继续行等于 d_i 乘一个和为1的风险调整转移概率。因而 ℓ 表示该次固定点的折扣状态 credit；它将局部状态的真实费用、质量、转移导数接到全局 NDU。它不是物理采样概率，也不是某个模态的独立损失权重。若存在正的跨状态路径，下游改变可通过该级数影响初态价值；只保 C 而丢掉 resolvent 会遗漏这部分影响。

该公式允许对已解内层控制进行隐式求导，但仍需要计算 encoder/转移/decoder 的显式导数。它不证明可以取消所有反向传播，更不把对实际浮点网络的导数当作已经包围的实数梯度。

## 5. 唯一矩不等于唯一梯度

取两状态、P=Δ2，continuation 值 v=(c,c)，c∈(-B,0)，固定 δ>0，β>0。所有 p 的最优均值/二阶矩都相同：(c,c²)，风险值也是 c。R358 的唯一最优矩结论成立，但最坏 p 完全不唯一。

令 v(t)=c1+t h，t↓0。直接代入得
\[
 R(p,v(t))=
 c+t\,p^\top h-\frac{\beta t^2}2\operatorname{Var}_p(h)+O(t^4),
\]
其中余项在紧单纯形上对 p 一致。因此
\[
 \left.\frac{d}{dt^+}\inf_{p\in\Delta_2}R(p,c1+th)\right|_{t=0}
 =\min(h_1,h_2).
\]
该映射不线性，故没有 Frechet 梯度。把某个最坏 p 强行固定并反传会任意选择一个方向，而非得到唯一目标梯度。

同理，STOP/继续平局和两个控制平局都可能造成不可微。不能凭 LP gap 小、最优矩唯一、或每个分支各自可微就绕过此问题。需要保持分支 margin，或使用有严格定义的方向导数/广义导数算法并单独验证。本稿没有把平局点自动平滑化改变原目标。

## 6. 值和梯度各有独立的误差预算

对合法 vhat，值残差 εV=||vhat−Tθvhat||∞ 给出
\[
 e_V=\|vhat-V^*\|_\infty\le\varepsilon_V/(1-\alpha).
\]
这不自动界定梯度误差。设真实矩阵 M,C 已定义，任意导数候选 Dhat 的线性残差为
\[
 r_D=Dhat-MDhat-C.
\]
则
\[
 \|Dhat-D_\theta V^*\|_\infty
 \le\|r_D\|_\infty/(1-\alpha).
\]
矩阵使用诱导 infinity 范数。证明是用 (I−M)^−1 作用于残差。

实际不能只假装知道真实 M,C。若同一个 C1 分支邻域内，近似 Mhat 与 M 的诱导 infinity 误差≤εM，Chat 与 C 的最大元素误差≤εC，取任意 lhat 并保存
\[
 s=q-(I-Mhat^\top)lhat,
\]
则
\[
 e_\ell=\|\ell-lhat\|_1
 \le\frac{\|s\|_1+\varepsilon_M\|lhat\|_1}{1-\alpha}.
\]
这是原 adjoint 方程的残差界，不要求把 Mhat 的谱半径当作真实 M 的界。若 Mhat 也来自合法分支，可额外使用其行和界加速停止判定。

设 Dq 精确，Q1=max_ℓ Σ_i|∂ℓq_i|，Cmax=max_iℓ|C_iℓ|。对
\[
 \widehat{\nabla J}=(Dq)^\top vhat+Chat^\top lhat
\]
有
\[
 \|\widehat{\nabla J}-\nabla J\|_\infty
 \le Q1\,e_V+Cmax\,e_\ell+\varepsilon_C\|lhat\|_1.
\]
概率/质量导数自身的数值误差必须另加，不包含在 Bellman 值残差中。若参数总维度为 m，从本节 infinity 梯度误差 e∞ 接到第7节 Euclidean 误差时，可保守取 ε2≤√m e∞；逐坐标误差的平方和根可给出更紧的向外上界。局部参数头的界不替代全部 m 维参数的界。

若在整个分支邻域可证明 M,C 关于 v 的 Lipschitz 常数 LM,LC，则可用 εM≤LM eV、εC≤LC eV，再加矩阵装配误差。仅有 R357 的值函数稳定性，或 R358 的最优值 gap，不足以推出 LM、LC 或此梯度界。

固定 θ 时，若真实最坏 raw margin 为 m0>0、真实 action gap 为 γ>0，则 eV<m0 且 2αeV<γ 是保持 STOP/action 分支的充分值误差门；近似 margin 需先扣除自身误差。该门不替代连续最坏-law 的 C1 envelope 条件，也不证明任意有限参数线段保留分支。

特别是 inner LP 只报告小目标 gap 时，如果最坏 p 不唯一或概率方向条件数差，不能据此把选到的 p 当成梯度精确解。R358 的矩空间严格凸性只约束两个矩，不约束完整 p；第5节给出直接反例。真实连续模型需要另外的条件律、导数、分支间隙与数值误差验证。

## 7. 有限半径何时保证目标改善

在一个凸邻域内，假设 J 可微且梯度关于 Euclidean 范数 L-Lipschitz。已有非零方向 d 满足 ||d−∇J(θ)||2≤ε，整个步长段留在该邻域。对规范化位移 θ+=θ+r d/||d||2，
\[
 J(\theta_+)-J(\theta)
 \ge r(\|d\|_2-\varepsilon)-\frac L2r^2.
\]
证明：对梯度积分使用 L-smooth 下界，再用
∇J·d/||d||≥||d||−ε。若 L>0、||d||>ε 且
0<r<2(||d||−ε)/L，右侧严格正。L=0 时只需正方向和合法步长段。

这个结论给出信赖半径必须同时考虑导数误差和曲率的原因。当前保存的 R354 梯度没有此 ε、L 的完整实数界；R358 归一化实验因此保留正、负、零结果，不能仅凭参数半径和正 dot 宣告改善。异环境保存方向更只能作为 donor，不自动满足同一目标的近似梯度假设。

## 8. 可手算的全局 credit 例子

两个状态，第二状态 terminal；g=(-1,0)，β=λ=0，δρ=1，c=0。第一状态唯一 continuation 的转移为 p=(θ,1−θ)，θ∈(0,1)。初态 q=(1,0)。

唯一值为
\[
 V_2=0,\quad V_1=-\frac1{2-\theta},\quad
 A_1=\frac{1-\theta}{2-\theta}>0.
\]
于是
\[
 M=\begin{pmatrix}\theta/2&(1-\theta)/2\\0&0\end{pmatrix},
 \quad C=(V_1/2,0)^\top,
 \quad \ell=\left(\frac2{2-\theta},
                  \frac{1-\theta}{2-\theta}\right)^\top.
\]
G2 得 dJ/dθ=−1/(2−θ)²，与显式值求导相同。θ=1/2 时 V1=−2/3，C1=−1/3，ell=(4/3,1/3)，全局梯度=−4/9。冻结 continuation 而只取当前行 C1 会漏掉后续重访状态的 credit。

这是精确代数例子，不是一条新增运行记录。terminal 第二行不用严格 STOP margin；它在模型定义中本来就没有继续控制。

## 9. 与 encoder、主体和 HIA 的具体接合

一次训练更新的可审计顺序如下。

1. 从真实完整初态出发确定条件联合转移与输出质量/成本，固定其训练与验证数据来源。
2. 解内层 Bellman/组合控制，保存合法值域、STOP/action margin、概率与全局 gap。
3. 在允许求导的分支装配 M 的作用、C 的参数 pullback 和初态 Dq；平局或未闭合概率梯度不得伪装成普通梯度。
4. 通过 (I−Mᵀ)ell=q 求全局 credit，使用真实残差决定停止，再形成 encoder、主体、decoder、费用各自的参数梯度。
5. 使用有界提案执行实际输出评估；数学误差预算不完整时，报告观察增益并保留所有对照，而不声称有限步全局改善。

HIA 可实现固定维度的联合矩计算、风险调整概率、稀疏 M·v / Mᵀ·v、adjoint 迭代、残差界和 STOP/分支门。这些运算有明确 shape、内存、时钟和费用合同。无需物化 states×parameters 的稠密 C；可通过 Cᵀell 的向量—Jacobian 乘积实现，但实际 HIA/后端仍须提供该 pullback。

给定已核 M，迭代 ell_{k+1}=q+Mᵀell_k 在1范数按 α 收缩；每步只是已绑定稀疏算子，残差/(1−α)给出全局误差界。编译为机器码不会补出缺失的条件律、质量标定或导数，也不会使所有模型参数的外层优化变成凸问题。

本稿因此补上“最优推理控制如何给训练 credit”的条件数学接口。完整全模态模型仍须由真实初态接口、条件联合输出、费用、闭环控制、参数消费者与独立验证共同实现；不同 proof、source 和 actual 状态保持分别可核验。
