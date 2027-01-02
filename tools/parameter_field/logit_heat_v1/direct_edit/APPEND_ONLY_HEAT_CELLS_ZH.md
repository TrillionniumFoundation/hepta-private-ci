# 固定参考场上的追加式 Heat Cell：从目标输出到受保护的参数编辑

日期：2027-01-02。本文给出有限参数族中的构造和证明；配套首次 digits 编辑实验另按预先冻结协议记录。原有 digits 的 59.11% 概率混合与 77.11% 同 gate softmax 结果在设计本方法时已经知晓。

## 1. 问题与新自由度

给定输入与目标 token，并不提供唯一的完整概率向量，也不唯一指定原网络权重。可执行的编辑任务是：在一个明确的参数族内，构造使目标 token 获得给定正 margin 的新参数，并对一组声明的保护输入保留原 logits。

原来固定八个 gate 的线性 logits 为 R(x)=Φ(x)B。保护矩阵 Φ_P 若列满秩，Φ_P ΔB=0 就迫使 ΔB=0。增加优化器迭代无法消除这个代数障碍。这里扩大分子基底，同时保持分母与旧参数不变，使新的 cell 获得独立编辑自由度。

这种扩大有显式存储与计算成本。构造使用已知、固定的输入坐标；训练 encoder、取得真实 LLM 中间状态和保持所有未观察语义仍需各自解决。

## 2. 固定标量分母与热方程闭合

令 w(t)=ℓ²+σ²(T−t)>0，w₀=w(0)，对中心 z 定义

\[
h_z(t,x)=\left(\frac{w_0}{w(t)}\right)^{d/2}
\exp\left(-\frac{\|x-z\|^2}{2w(t)}\right).
\]

直接微分得到 ∂ₜh_z+(σ²/2)Δh_z=0。质量因子是必要的；只写无归一化 Gaussian 时有共同的时间势，但在下述同宽度商中该势抵消。

冻结原中心 c₁,…,c_K，定义单一正标量参考场

\[
H_0=\sum_{j=1}^K h_{c_j},\qquad b_0=σ^2\nabla\log H_0.
\]

旧 logits 的分子为 N₀=Σ_j h_{c_j}B_j。任何新增中心 z_a 和常系数 C_a 都给出

\[
R_C(t,x)=\frac{N_0(t,x)+\sum_a h_{z_a}(t,x)C_a}{H_0(t,x)}.
\tag{1}
\]

对 H₀R_C 使用乘积求导，并减去 R_C 的 H₀ 热方程，得到

\[
\partial_tR_C+\frac{σ^2}{2}\Delta R_C+b_0\cdot\nabla R_C=0.
\tag{2}
\]

因此，新增 cell 的分母不能重新归一化为旧核加新核总和；那会改变已有场。式(1)的新增特征 h_z/H₀无需构成概率行。最终概率由 Q=softmax(R_C)产生。

对 forward dX=AQ dt+σdW，令 Y=Q(t,X)、Z=σD_xQ(t,X)。逐分量 Itô 公式给出

\[
dY_i=\left[\frac{Z_i\cdot(AY-b_0)}{σ}
 +\frac12\left(\frac{\|Z_i\|^2}{Y_i}
 -Y_i\sum_j\frac{\|Z_j\|^2}{Y_j}\right)\right]dt+Z_i dW.
\tag{3}
\]

若采用 dY=−fdt+ZdW 的 BSDE 约定，f 是方括号的相反数。终端条件为 Y_T=softmax(R_C(T,X_T))；部署读数为 Q(0,E(prompt))。输出字符串对应初始读出/逐 prefix 约束，不能直接混同为随机路径终端 Y_T。

式(3)的构造性恒等式来自(1)—(2)。一般 BSDE 的唯一性需适用域、正概率下界和系数条件。固定 H₀ 后，新中心在旧中心凸包外时 h_z/H₀沿某些方向可能指数增长；不能继承旧 row-stochastic gate 的全空间有界论证。紧致输入域及正 w 的有界时间窗可以给出所需界。

## 3. 目标 token 的闭式 margin 投影

给定旧 logits r∈R^V、目标 y 和 margin m>0，求

\[
\min_z\frac12\|z-r\|^2\quad\text{s.t.}\quad z_y-z_k\ge m\;(k\ne y).
\tag{4}
\]

若固定 z_y=t，各 rival 的最优值为 z_k=min(r_k,t−m)。代入后得到一维严格凸分段二次目标。设活跃集合 A(t)={k:r_k+m>t}，其导数为

\[
(t-r_y)+\sum_{k\in A(t)}(t-r_k-m).
\]

将 r_k+m 降序排列，从 t=r_y 开始纳入高于当前 t 的项，每次更新

\[
t=\frac{r_y+\sum_{k\in A}(r_k+m)}{1+|A|}.
\tag{5}
\]

遇到下一项不高于 t 即停止。已纳入项都不低于新的平均值，剩余项都不高于 t，因此导数为零。这给出(4)的唯一解，需排序及有限次加法/除法。若原样本已达到 margin，投影保持原值。

令 D=z−r。KKT 条件同时给出 Σ_iD_i=0；因此可在 centered logits 空间工作。目标概率至少为

\[
Q_y\ge\frac1{1+(V-1)e^{-m}}.
\]

m=1 保证唯一 argmax 及正 margin，十分类时这个统一概率下界约为0.232，并未要求90%置信度。若要给统一概率阈值1−ε，可使用 m=log((V−1)(1−ε)/ε)。精确 one-hot 需要无限 logits，不能用有限参数达到。

## 4. 受保护的批量直接求解

在部署时间 t=0，核为 k(x,z)=exp(−||x−z||²/(2w₀))。设保护坐标 P=(p₁,…,p_p)，编辑坐标 E=(e₁,…,e_e)，两组联合互异。指定编辑增量矩阵 D∈R^{e×V}，例如逐行用(4)产生。

Gaussian 核在有限互异实向量上严格正定。其 Fourier 证明写成 aᵀKa=∫|Σ_j a_j exp(iω·z_j)|²μ(dω)，Gaussian 谱密度处处为正；若积分为零，连续指数和处处为零，沿不碰撞投影的一条直线求导得到 Vandermonde 系统，故 a=0。

于是 K_PP 可逆，Schur 补

\[
S=K_{EE}-K_{EP}K_{PP}^{-1}K_{PE}
\tag{6}
\]

严格正定。定义 residual 核和系数

\[
K^P(x,E)=K(x,E)-K(x,P)K_{PP}^{-1}K_{PE},\qquad
C=S^{-1}\operatorname{diag}(H_0(E))D.
\tag{7}
\]

追加场

\[
\Delta R(x)=\frac{K^P(x,E)C}{H_0(x)}
\tag{8}
\]

满足 ΔR(P)=0、ΔR(E)=D。等价地，新增 numerator 中心按(P,E)排列，系数为(−K_PP^{-1}K_PE C,C)。所有系数在后续 t 演化时固定，仍属于(1)的同一个热方程族。

保护约束精确位于声明的 t=0 坐标上。即使中心不变，t≠0 时核矩阵一般已变，不能继续断言 ΔR(t,P)=0。保护坐标与编辑坐标重合且目标不同会直接矛盾；重复坐标要在求解前处理，本实现明确拒绝。

## 5. 代表元选择与稳定性

给定 D，式(8)的 numerator g=H₀ΔR 是 Gaussian RKHS 中满足 g(P)=0、g(E)=diag(H₀(E))D 的唯一最小范数函数。证明：任意可行 g 可正交分解为所有约束核截面的 span 内部分与其正交部分，后者在所有约束点为零且只增加范数；span 内唯一系数由严格正定 Gram 系统确定。消元该系统即得(6)—(8)。逐输出求和后

\[
\|g\|_{\mathcal H}^2=
\operatorname{tr}(D^T D_H S^{-1}D_H D),\qquad D_H=\operatorname{diag}(H_0(E)).
\tag{9}
\]

逐行 margin 投影先选择 D，再最小化给定 D 下的 RKHS 范数。由于 S^{-1}有跨编辑耦合，这个组合并未直接求解“所有 margin 可行值中全局最小 RKHS 编辑”的联合二次规划。

严格正定保证唯一解，并不保证良好的条件数。令 b=D_HD；在固定 S 的理想精确核下，右端扰动满足 ||δC||≤||S^{-1}||||δb||。若 S 也有扰动，且 ||δS||<σ_min(S)，标准移项给出

\[
\|\widehat C-C\|\le
\frac{\|\delta b\|+\|\delta S\|\|C\|}
{\sigma_{\min}(S)-\|\delta S\|}.
\tag{10}
\]

因此需保存 K_PP/S 条件数、实际 solve residual、读回后的保护和编辑 residual。Float32 存储下，系数舍入可破坏精确零约束；应把误差计入验收而不是沿用精确实数结论。

核 Cauchy–Schwarz 还给出逐输出的局部界

\[
|\Delta R_i(x)|\le\frac{\sqrt{k^P(x,x)}}{H_0(x)}
\sqrt{b_i^TS^{-1}b_i}.
\tag{11}
\]

这揭示了数值及泛化风险：保护集未覆盖的 x 可有大 power function，H₀很小时分母再放大改变。有限保护集上的零变化不推导出全输入域语义不变。实际测试集正确数、NLL、新增正确与丢失正确均需完整报告。

## 6. 多 cell 的兼容更新

两个 cell 若都只相对原 P 求解并独立满足各自 E₁、E₂目标，直接相加一般会相互扰动。在 E₁ 上会多出 ΔR₂(E₁)，除非交叉 residual 核块或相应作用恰为零。

可以采用有版本顺序的条件更新。第一 cell 对(P,E₁)求解后，第二 cell 将 P∪E₁全部作为保护集合，目标增量取 D₂−ΔR₁(E₂)。第二步保留第一步的端点结果。精确算术下，这与一次联合最小 RKHS 插值相同：第一解在旧约束 span 中，第二增量在其正交补中；合成解位于扩展约束 span 且满足所有约束，故由唯一性等于联合解。

这是可核验的 cell 组合规则。分布式节点必须共享同一 H₀、核宽度、encoder/坐标、旧参数与约束版本。过期 parent 上的两个局部成功记录，无法替代合并后的实际检验。区块/任务层可以记录 parent、目标与保护点身份、参数字节、误差和资源消耗；这些记录本身并不证明未测任务质量。

## 7. 计算成本与 HIA 角色

本构造固定 encoder 后不需要反向传播来求这一次编辑；它需要核评价、排序、Cholesky 及线性代数。给 p 个保护点、e 个编辑点，稠密初次分解约 O(p³+p²e+pe²+e³)，存储约 O((p+e)²+(p+e)(d+V))。每个新输入的稠密评价增加 O((p+e)d+(p+e)V)。可复用原分解做在线 Schur 更新，但保护/编辑点持续增长仍需要压缩或预算策略。

HIA 可以承担有确定运算顺序、边界检查、版本绑定及实际参数加载的数值核。当前 live direct-backend 是否支持 F64/exp/线性求解必须按其真实契约核实；独立整数或定点核的成功执行不能代替本浮点完整求解器的原生化。需要在相同数据、精度和任务范围内测量收益。

## 8. 与已有研究的关系

Gaussian RKHS 插值、Schur 补和有限约束投影是已有数学工具；本文的贡献范围是将其接入固定热参考场、语义 logits、追加 cell 与明确输出 margin 的统一可执行构造。

[AlphaEdit（ICLR 2025）](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)使用保护表示的零空间约束。这里同样先声明保护量；固定旧特征满秩后，通过扩充分子场来取得新自由度。

[CrispEdit（ICML 2026）](https://proceedings.mlr.press/v306/ikram26a.html)把能力保持纳入显式约束，并借助曲率近似实现大模型编辑。本次有限锚点原型需要进一步引入任务分布上的能力评价与可接受偏移，不能由锚点成功率替代。

[Forward Replay（ICML 2026）](https://proceedings.mlr.press/v306/liu26ax.html)关注跨层编辑目标的一致性。式(8)目前只在已知坐标与输出场上成立；将其用于实际 Transformer 多层时，中间目标兼容性与更新后实际 forward 需要继续验证。
