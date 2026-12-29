# Encoder 初值、动态输出组合与概率约束 NDU 的状态抽象

## 1. 需要闭合的数学接口

把文字、声音、图片、视频编码成向量，只解决输入表示问题。要把它作为动态输出控制的初值，还需要知道：编码与当前生成状态能否决定后续动作的条件分布、费用、终止价值和 reset 结果。

本文给出一个正面结论：在下述有限状态、固定参考模型中，满足受控状态抽象条件的 encoder 可以完全保留概率约束 NDU 的最优值及策略；近似满足时，表示和动作离散误差可传入逐 rank 残差界。所有比较使用同一目标、资源约束和物理输出过程。

使用 `root_probability_constrained_ndu_v1/THEORY_ZH.md` 中的算子，其冻结 SHA256 为 `b6b13ec545682f8bae11697298e050bc67bdaf73807895215d077e0ee5b94bd7`。本文不改变该稿或原 paid-cubic J。

## 2. 完整状态与编码状态

设完整状态空间为有限集 X，编码状态空间为有限集 Z，映射 e:X→Z 满射。完整状态应包含影响后续生成的输入语义、已生成的多模态前缀、剩余预算、已承诺的输出格式，以及 Hepta neuron 动力学所需的内部状态。“完整”指受控 Markov 性的数学假设，不能由网络维度或平均训练误差自动获得。

每个 z 有非空动作集 A(z)；在 x 可用的流动作恰为 A(e(x))。Stop 始终可用；rank k>0 时另有一个将 rank 减一的 reset。原模型具有完整条件概率 p_x^a、运行效用 r(x,a)∈[−R,0]、终止效用 S(x)∈[−M₀,0]、reset 目的地 D(x) 及费用 c(x)∈[0,C]。

取 h>0、ρ>λ≥0、β≥0，κ=ρ−λ，M₀≥R/κ，M_k=M₀+kC。定义

\[
F_h(u)=(1+h\rho)u+h\lambda\log\cosh u,
\qquad \gamma=(1+h\kappa)^{-1}<1.
\]

对概率 p，令

\[
G_p^+(v)=\min_{\substack{q\ge0,\ \sum_iq_i=1,\ q_i=0\ (p_i=0)\\D_p(q)\le\beta^2h}}
\left\{q\cdot v+h\left(\beta-\sqrt{\beta^2-D_p(q)/h}\right)\right\},
\quad D_p(q)=\sum_{p_i>0}\frac{(q_i-p_i)^2}{p_i}.
\]

β=0 时 q=p。该算子单调、保持常数平移、关于 sup norm 为 1-Lipschitz，且 min(v)≤G_p^+(v)≤max(v)。固定低层值 w 后，

\[
(T_{X,k}^{w}v)(x)=\max\left\{
S(x),\ \sup_{a\in A(e(x))}F_h^{-1}\left(G_{p_x^a}^+(v)+h r(x,a)\right),\
w(D(x))-c(x)\ [k>0]\right\}.
\]

reset 项不乘流时间折扣。固定 w 时，该算子在 [−M_k,0]^X 上保持不变并为 γ 压缩，因此逐 rank 存在唯一固定点 V_k^*。动作有限，或动作集紧且 p、r 关于动作连续时，流 supremum 可以取得。

## 3. 概率约束 NDU 与聚合分布相容

对 \bar v:Z→ℝ，记 L\bar v(x)=\bar v(e(x))，并定义推前分布 \bar p(z)=Σ_{e(x)=z}p(x)。

**引理 1。** 对任意有限分布和 β≥0，

\[
G_p^+(L\bar v)=G_{\bar p}^+(\bar v).
\tag{1}
\]

**证明。** 对原状态上的可行 q，令 \bar q=e_\#q。对每个正质量纤维，Cauchy–Schwarz 给出

\[
\sum_{e(x)=z}\frac{q(x)^2}{p(x)}\ge\frac{\bar q(z)^2}{\bar p(z)}.
\]

零 p 坐标按约束排除。求和并减一得到 D_p(q)≥D_{\bar p}(\bar q)。线性项等于 \bar q·\bar v，惩罚关于 D 非减，因此原目标不低于聚合目标。

反过来，给定聚合问题可行的 \bar q，在正质量纤维取

\[
q(x)=p(x)\bar q(e(x))/\bar p(e(x)),
\]

零质量纤维取零。此时 q 可行，D_p(q)=D_{\bar p}(\bar q)，两个目标完全相等。β=0 同样成立。证毕。

因此需要聚合的是完整条件概率，而不是仅匹配均值、余弦距离或最可能输出。

## 4. 精确 encoder 的充分条件

存在编码模型 \bar p_z^a、\bar r、\bar S、\bar D、\bar c，使对每个 x,a 都有

\[
e_\#p_x^a=\bar p_{e(x)}^a,\quad r(x,a)=\bar r(e(x),a),\quad S(x)=\bar S(e(x)),
\]

\[
e(D(x))=\bar D(e(x)),\qquad c(x)=\bar c(e(x)).
\tag{A}
\]

若 h、ρ、λ、β 或可行动作约束随状态变化，它们也必须在每个纤维内一致；主体使用固定系数。

**定理 1。** 在 (A) 下，

\[
T_{X,k}^{L\bar w}L\bar v=L T_{Z,k}^{\bar w}\bar v,
\qquad V_k^*=L\bar V_k^*.
\tag{2}
\]

任何取得编码 Bellman 最大值的逐 rank 策略，都可提升为原状态模型的最优策略。

**证明。** 流项由引理 1 和奖励一致性逐动作相等。Stop 及 reset 由其一致性相等；动作集合也相同，取最大后仍相等。rank 0 的编码固定点提升后是原固定点，由唯一性相等；逐 rank 归纳闭合其余层。固定取得最大值的策略，其策略算子具有相同关系和唯一固定点，故提升后的策略值就是 V_k^*。证毕。

这给出 encoder→forward 初值的严格接口：e(x₀) 初始化系统，编码状态随后随生成、预算和 reset 更新。若只保留初始输入而丢失生成中的承诺、费用或动力学变量，(A) 通常不成立。

完整历史可作为抽象的状态，但未必有限或可计算。普通 posterior belief 也不自动保留任意递归效用目标；隐藏成本、偏好状态或风险相关历史可能要求额外增广。定理只使用已经明确满足的转移与效用一致性。

## 5. 近似抽象与全局策略误差

固定一个编码模型及其已求出的 \bar V_k^*；编码模型满足第 2 节相同系数和相同有界域条件，故其第 k 层值也位于 [−M_k,0]。假设 0≤τ_k≤1，并且逐原状态及动作有

\[
\operatorname{TV}(e_\#p_x^a,\bar p_{e(x)}^a)\le\tau_k,
\quad |r(x,a)-\bar r(e(x),a)|\le\delta_r,
\quad |S(x)-\bar S(e(x))|\le\delta_S.
\]

令

\[
\Omega_k=\min\{M_k,(M_k+\beta M_k^2/2)\tau_k\},\qquad
\Delta_{F,k}=\gamma(\Omega_k+h\delta_r).
\]

reset 可采用以下直接量：

\[
\Delta_{R,k}=\sup_x\left\{|c(x)-\bar c(e(x))|+
|\bar V_{k-1}^*(e(D(x)))-\bar V_{k-1}^*(\bar D(e(x)))|\right\}.
\tag{3}
\]

目的地严格相容时第二项为零；也可用独立证明的行为距离和 Lipschitz 界替换它。未经资格化的 embedding 欧氏距离不能替代该项。取

\[
\Delta_k=\max\{\delta_S,\Delta_{F,k},\Delta_{R,k}\ [k>0]\}.
\]

由引理 1、TV 界及 F_h^{-1} 的 γ-Lipschitz 性，在同一提升候选 L\bar V_k^* 上，原模型的完整 Bellman residual 至多 Δ_k，提升编码最优策略的 selected residual 也至多 Δ_k。

定义 B₀=P₀=Δ₀/(1−γ)，以及

\[
B_k=\max\{\Delta_k/(1-\gamma),B_{k-1}+\Delta_k\},\qquad
P_k=\max\{\Delta_k/(1-\gamma),P_{k-1}+\Delta_k\}.
\]

**定理 2。** 提升策略 π 满足

\[
\|V_k^*-L\bar V_k^*\|_\infty\le B_k,
\quad\|V_k^\pi-L\bar V_k^*\|_\infty\le P_k,
\quad0\le V_k^*-V_k^\pi\le B_k+P_k.
\tag{4}
\]

**证明。** 最优误差 E_k 的逐选项比较给出

\[
E_k\le\Delta_k+\max\{\gamma E_k,E_{k-1}\}.
\]

最大项来自第一项时 E_k≤Δ_k/(1−γ)，否则 E_k≤Δ_k+E_{k−1}。归纳得到 B。固定策略算子的同式得到 P；reset 的低层值必须是该策略自己的 V_{k−1}^π。最优性和三角不等式给出 (4)。证毕。

若 Δ_k≤Δ，则 B_k,P_k≤Δ/(1−γ)+kΔ。reset 的误差不被错误折扣。实际完整 residual 与 selected residual 不同时，应分别代入两个递推，以得到更紧的界。近似 critic、近似 actor 与学得的 law 可继续使用 `finite_rank_model_error_interface_v1` 的直接 residual 接口。

## 6. 从有限动作到连续 output portfolio

设流动作是资源可行的多模态组合 a∈A(z)⊂Δ^{m−1}。组合决定生成过程的步数、频率、计算份额、共享条件或输出提交；权重本身不是效用，也不假定模态可任意替代。跨模态相关性应保留在同一个条件 law 中。

假定 A(z) 紧，有限 A_ε(z)⊂A(z) 为 ℓ¹ ε-net，并且

\[
\operatorname{TV}(p_x^a,p_x^b)\le L_p\|a-b\|_1,\qquad
|r(x,a)-r(x,b)|\le L_r\|a-b\|_1.
\tag{5}
\]

这些常数须由模型结构证明或独立核验。对 v∈[−M_k,0]^X，

\[
0\le T_{A,k}^{w}v-T_{A_\varepsilon,k}^{w}v
\le\gamma\left[(M_k+\beta M_k^2/2)L_p+hL_r\right]\varepsilon
=:\alpha_k.
\tag{6}
\]

**证明。** 对任意连续动作，取其可行网格邻居，应用 TV 与奖励界。Stop、reset 完整保留，因此不增加误差。网格是原动作集的子集，左侧非负。对连续 supremum 取上界即可，不要求目标关于组合权重为凹函数。证毕。

把 α_k 加入涉及网格的流 residual 误差后，定理 2 继续适用。可逐步细化网格，或使用具有已验证 approximation gap 的 actor，控制距连续组合问题的差距。动作改变 reset、费用规则或可行集合时，需要扩展对应条件。

## 7. 有限样本条件 law 的一个资格

固定 encoder 与有限条件状态／动作清单，共正整数 N 个条件分布，每个具有 d≥2 个编码后继类别。每个单元预先指定正整数 m 个独立同分布样本，取 0<δ<1，得到完整经验分布 \hat p。对任意子集 A，单侧 Hoeffding 界为 exp(−2mτ²)。又

\[
\operatorname{TV}(p,\hat p)=\max_{A\subseteq\{1,\ldots,d\}}(p(A)-\hat p(A)).
\]

空集与全集的差为零。对所有非平凡子集和 N 个条件单元联合取界，

\[
\Pr\left(\max_{\text{N cells}}\operatorname{TV}(p,\hat p)>\tau\right)
\le N(2^d-2)e^{-2m\tau^2}.
\tag{7}
\]

因而以至少 1−δ 的概率，可使用

\[
\tau=\min\left\{1,\sqrt{\frac{\log(N(2^d-2)/\delta)}{2m}}\right\}.
\tag{8}
\]

d=1 时误差精确为零。TV 控制整个固定 law，因此对后续值向量及有限策略选择统一有效。此论证不覆盖自适应停止采样、未观察的条件状态、由同一数据任意选择的新 encoder 或未验证的部署分布变化。可用独立固定验证集核一个冻结 encoder；否则须扩展联合事件或提供另有证明的顺序界。

## 8. 训练与推理的实施接口

| 环节 | 实现内容 | 核验对象 |
|---|---|---|
| 多模态输入 | 初始化编码状态、预算和输出承诺 | 状态抽象条件或近似误差 |
| Forward 过程 | 每个组合产生完整条件后继 law | 原生成结果、相关性、概率质量和费用 |
| NDU critic | 按相同递归目标逐 rank 求值 | 完整 residual 和数值外向界 |
| Portfolio actor | 选择可行组合、Stop 或 reset | selected residual 与自己的低层值 |
| 训练更新 | 学习表示与 law，改进策略并重新评价 | 同参考目标及表示／law 误差传播 |
| 部署采用 | 比较同一初始状态的新旧策略区间 | 新下界严格超过旧上界，否则 HOLD |
| HIA 内核 | 支持选择、费用和状态转移边界 | 源码与原生字节一致，性能另行实测 |

可检验原型应先固定编码状态和组合动作，学习或枚举完整有限 law，求出 teacher，再蒸馏共享 actor 并核其真实误差。之后每次合并或细分编码状态，都重新核 (A) 或近似误差项。

本稿是新证明与实施接口；尚未附带新的 encoder 训练、共享神经参数全局优化、连续生成过程收敛或多模态模型实测结果。
