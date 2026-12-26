# 概率输出边界的可达性、最小能量逆解与完整词表误差

日期：2026-12-20（America/New_York）。本增量接续当前研究分支 `29079dd3e8c9240c4361d117caf1a0b230098e5f`，没有把已有的完整序列 greedy、保护零空间、参数块 Gram 或在线 Schur 追加当作新结果。新增的是把指定输出**概率**明确转换成有限 log-odds 边界，分离部分可写词表产生的不可消除 KL，再将同一硬保持空间的数值残差连接到完整词表和完整目标路径概率。所用信息分解、最小范数和二次正则属于标准数学工具；这里提供本项目的具体构造、证明和数值接口，不主张这些一般工具的优先权。

## 1. 固定对象及与已有结果的差别

固定 backbone、输入 embedding、normalizer、tokenizer、prefix 和父输出头。只修改输出头的一个非空真子集 `S`，其大小为 `c`；冻结补集记为 `O`。一行父 logits 为 `z⁰∈R^V`，全部坐标有限，`p⁰=softmax(z⁰)`。可写增量为 `v∈R^c`，完整新 logits 为 `z⁰+Embed_S(v)`。因此所有概率均为正，且 O 内条件概率始终相同。

对 n 个固定 prefix，H∈R^(n×d) 为隐藏特征，输出头转置增量 U∈R^(d×c)，实际理想可写 logit 增量为 HU。P∈R^(m×d) 为预先固定的保护 prefix 特征，硬保持为 PU=0。所有 prefix 使用同一特征与头语义；如果 input embedding 与输出头绑定，修改 head 同时改变了隐藏表示，则本模型的线性关系失效，必须先冻结或解绑定并单独定义目标。

已有完整序列定理把指定 target 的 logit 提高到父最大值加正 margin，同时令交叉可写 logits 不变。这足以实现 greedy。本文改为指定 target 条件分布或某个 token 的概率；概率 1 仍不能由有限标准 softmax logits 达到。

## 2. 部分可写词表的精确可达性

令 q∈(0,1)^V，Σq_v=1，是调用者事先选定的目标分布。记

\[
p_O^0=\sum_{v\in O}p_v^0,\qquad q_O=\sum_{v\in O}q_v.
\]

**命题 1。** 存在有限可写增量 v，使 `softmax(z⁰+Embed_S(v))=q`，当且仅当

\[
\frac{q_j}{q_O}=\frac{p_j^0}{p_O^0}\quad(j\in O).
\tag{1}
\]

该条件成立时，增量唯一，且

\[
R_s=\log\frac{q_s}{p_s^0}-\log\frac{q_O}{p_O^0}
=\log\frac{q_s}{q_O}-\left(z_s^0-\operatorname{LSE}(z_O^0)\right),\quad s\in S.
\tag{2}
\]

**证明。** 新归一化常数相对于父常数为
`Z=Σ_(s∈S)p⁰_s exp(v_s)+p⁰_O`。因此新可写概率为 `p⁰_s exp(v_s)/Z`，补集概率为 `p⁰_j/Z`，其 O 内比例不能改变，必要性成立。由补集总质量必须等于 q_O 得 `Z=p⁰_O/q_O`，再由每个可写概率必须等于 q_s 得到 (2)，也得到唯一性。将 (2) 代回，分母等于 `p⁰_O/q_O`，所有概率都等于 q，充分性成立。这里 O 非空消除了共同 logit 平移的自由度；所有类别都可写时，需要单独指定 gauge，不能直接使用此接口。证毕。

这给出一个可在求任何参数之前检查的边界：目标 teacher 分布在冻结词表中的相对概率改变时，单靠 S 内权重无法精确实现它。

### 2.1 不可写 target 的概率上限

若目标 token y∈O，则

\[
p_v(y)=p_v(O)\,p^0(y\mid O)<p^0(y\mid O)
\tag{3}
\]

对有限可写 logits 不等号严格，因为 S 仍有正质量；令所有可写 logits 同时趋于负无穷可以逼近该上限。故若指定概率超过 `p⁰(y|O)`，即使不考虑 H 的跨样本耦合和保护约束，也已不可达。已知文本 target 并不自动意味着该 token 属于可写坐标。

## 3. 完整词表 KL 的准确分解

即使 (1) 不成立，仍定义分布

\[
q_s^\star=q_s\ (s\in S),\qquad
q_j^\star=q_O p_j^0/p_O^0\ (j\in O).
\tag{4}
\]

它保留 q 在每个可写 token 及整个冻结补集上的质量，但保留父模型在 O 内的条件律。令压缩概率向量
`bar q=(q_S,q_O)`、`bar p(v)=(p(v)_S,p(v)_O)`，并定义

\[
\kappa(q,p^0;O)=q_O D_{KL}(q(\cdot\mid O)\Vert p^0(\cdot\mid O)).
\tag{5}
\]

**命题 2。** 对任意有限 v，

\[
\boxed{D_{KL}(q\Vert p(v))
=\kappa(q,p^0;O)+D_{KL}(\bar q\Vert\bar p(v)).}
\tag{6}
\]

因此 q★ 是部分可写分布族中 forward KL 的唯一极小分布；最小值恰为 κ，(2) 是实现 q★ 的唯一可写 logit 增量。

**证明。** 在 O 内写 `q_j=q_O q(j|O)` 和 `p(v)_j=p(v)_O p⁰(j|O)`，把相应对数比拆为组质量比和条件分布比。对 j∈O 求和得到 (5) 加 `q_O log(q_O/p(v)_O)`，再加 S 的各单元素项，即为 (6)。第二项非负，且只在组质量匹配时为零。所有组质量为正，(2) 唯一实现这些质量。证毕。

这个 κ 只是**冻结补集条件律**造成的不可消除项。跨 prefix 共用 H、保护等式和能量预算可能产生额外误差。不能把逐行分布族的极小值当成共享输出头已经达到的全局极小值。

## 4. log-odds 残差控制完整概率误差

对 n 行分别计算 R，令实际理想增量为 V=HU、e_i=V_i−R_i。把 e_i 末尾补一个零（冻结组的 logit 误差）得到 `bar e_i∈R^(c+1)`。由于 (2) 的组 logits 生成 bar q，令 `f(a)=logΣ_j exp(a_j)`，则

\[
D_{KL}(\bar q_i\Vert\bar p_i(V_i))
=f(a_i+\bar e_i)-f(a_i)-\nabla f(a_i)^\top\bar e_i.
\tag{7}
\]

**命题 3。** 记 `osc(v)=max v−min v`。对每行，

\[
0\le D_{KL}(q_i\Vert p_i(V_i)) -\kappa_i
\le \min\left\{\frac{\|e_i\|_2^2}{4},
\frac{\operatorname{osc}(\bar e_i)^2}{8}\right\}.
\tag{8}
\]

对任意固定 label j，实际分布 p_i(V_i) 与 q_i★ 还满足

\[
\left|\log p_i(V_i)_j-\log q_{ij}^\star\right|
\le\operatorname{osc}(\bar e_i).
\tag{9}
\]

**证明。** softmax 的 Hessian 为 `diag(p)−ppᵀ`。对任意 v，其二次型是 `Var_p(v)`，至多 `(max v−min v)²/4≤||v||²/2`。对 (7) 沿线段积分二阶导数，积分权重 `∫₀¹(1−t)dt=1/2`，得到两上界。冻结组内的误差都是同一个零，故 c+1 组与完整词表拥有同一个误差范围。完整分布满足 `p_j=q★_j exp(e_j)/E_(q★)exp(e)`，而 `log E exp(e)` 在 min e 和 max e 之间，得到 (9)。证毕。

给定 R 后，最小化平方 log-odds 残差可以最小化 (8) 中 L2 上界。它**不是**一般意义下的精确 CE/KL 最优化；不能因此将一个线性求解称为所有凸 CE 的闭式解。

### 4.1 安装误差也改变冻结补集时

上述准确分解依赖补集 logits 不变。若真实安装/前向额外带来完整词表误差 η，令总 logit 误差 `E=Embed_S(e)+η`，实际分布为 `p_actual=softmax(log q★+E)`，则有准确恒等式

\[
D_{KL}(q\Vert p_{actual})
=\kappa+(q^\star-q)^\top E
+D_{KL}(q^\star\Vert p_{actual}).
\tag{10}
\]

它由 `log q/p_actual=log q/q★+log q★/p_actual` 直接展开；最后一项的曲率界为 `min(||E||²/4,osc(E)²/8)`。由于 q★ 和 q 在 S 上相同，(10) 的线性项只来自补集上的 η，而非 e。进一步有

\[
|(q^\star-q)^\top\eta|
\le\operatorname{TV}(q^\star,q)\operatorname{osc}(\eta).
\tag{11}
\]

证明 (11) 时，将 η 减去其区间中点，使用 `Σ(q★−q)=0` 及 `TV=||q★−q||₁/2`。因此不能对一个改变了冻结组条件律的实际 forward 仍机械使用 (6)。目标 q 本来可实现时 κ=0、q★=q，线性项消失，完整词表扰动仍直接服从曲率界。

这些是以实际误差 E 为前提的实数不等式。普通 float64 计算所得小残差不提供真实 Transformer GEMM、FP32 安装、TF32、FTZ 或 KV-cache 路径的严格误差包围。

## 5. 从指定 token 概率构造有限边界

若只知道一个正确 token y∈S，而没有 teacher 分布，则还需一个明确的选择准则。给定所需概率 `a∈(0,1)`，保持其余 token 的父条件比例：

\[
q_y=a,\qquad q_j=(1-a)\frac{p_j^0}{1-p_y^0}\quad(j\ne y).
\tag{12}
\]

这个分布满足 (1)，其边界特别简单：

\[
R_y=\log\frac{a}{1-a}-\log\frac{p_y^0}{1-p_y^0},
\qquad R_s=0\quad(s\in S\setminus\{y\}).
\tag{13}
\]

式 (12) 也是所有满足 `q_y=a` 的分布中使 `D_KL(q||p⁰)` 最小的唯一分布：按 `{y}` 与补集分解 KL，第一项由 a 固定，剩余项为 `(1−a)D_KL(q(·|j≠y)||p⁰(·|j≠y))`，只在条件律相同时为零。

对于含 EOS 的完整固定目标路径 `y₁,…,y_T`，在其 teacher prefixes 上选取 `a_t∈(0,1)`，使用同一个 U 实现各行 (13)。在已固定的标准自回归采样协议下，成功概率为 `Π_t a_t`。例如 `a_t=(1−δ)^(1/T)` 给出路径概率恰为 `1−δ`。若存在残差 e_t，(9) 给出

\[
P_{actual}(y_{1:T}\mid x)
\ge \left(\prod_t a_t\right)
\exp\left[-\sum_t\operatorname{osc}(\bar e_t)\right].
\tag{14}
\]

这里不假设 token 无条件独立；使用的是条件概率链式法则。decoder 的 EOS、截断、温度和 prefix 语义必须与定义一致。普通 softmax 的该式不直接适用于 top-p/top-k、beam、隐藏路由或额外 stop-string。

当 a→1 时 (13) 的目标 logit 增量趋于无穷。有限 greedy margin 与采样概率 1 是不同边界；增大计算时间不能把它们等同。

### 5.1 只要求最低成功概率时，可用更弱的凸约束

式 (12) 还选择了所有非 target token 的条件比例，因此比仅要求 `p(y|prefix)≥a` 更强。对于共享输出头，这一额外选择可能消耗更多参数能量，或者造成原本不必存在的线性不可行性。若任务只需要概率下界，可直接使用

\[
g_i(U)=\operatorname{LSE}\{z_i^0+\operatorname{Embed}_S(h_iU)\}
-z_{i,y_i}^0-(\operatorname{Embed}_S(h_iU))_{y_i}
\le-\log a_i.
\tag{14a}
\]

g_i 是 affine logits 的 log-sum-exp 减去一个 affine target logit，故为凸函数；它就是该 token 的真实 NLL。冻结补集在 LSE 中可以精确合并为一个常数 `LSE(z_i,O⁰)`，target 不可写时其 target 项仍使用原 target logit，不能拿冻结组总概率冒充 target 概率。于是

\[
\min_U\mathcal E(U)\quad\text{s.t.}\quad PU=0,\quad
g_i(U)\le-\log a_i\quad(1\le i\le n)
\tag{14b}
\]

是有限维凸问题；非空时，由 Q 正定的强制增长和可行集闭性，最优点存在且唯一。如果可行点在 ker(P) 内使所有非恒定概率约束严格成立，标准相对 Slater 条件还保证非负概率乘子存在。它不需要指定所有交叉 logits 为零，也不需要 n+m≤d。另一方面，(14b) 一般不是线性方程，当前一次 SVD 参考接口没有实现这个更宽的凸可行域；不能把 (17) 的直接求解能力移给它。条件 (3) 和相互冲突的 prefix 仍可导致 (14b) 不可行。

若相同 prefix 同时被要求两个不同 token 的概率分别为 a 和 b，而 a+b>1，则在任何参数空间内都不可能实现：同一条件概率总和为1。此类概率冲突和参数秩不足属于不同的不可行来源，应在进入大矩阵求解之前分别检查。

## 6. 硬保持下的一次逆解及能量预算

令 Q∈R^(d×d) 对称正定，能量为

\[
\mathcal E(U)=\frac12\operatorname{tr}(U^\top Q U).
\]

设 `Q=LLᵀ`。令 N 的列为 `ker(P L^(−T))` 的正交基，并写 `U=L^(−T)NV`、`A=H L^(−T)N`。这将硬保持自动化为 `PU=0`，能量恰为 `||V||²_F/2`。

**命题 4。** 精确边界 `HU=R,PU=0` 可行，当且仅当 R 的每一列属于 `range(A)`。可行时唯一最小 Q 能量解为

\[
U_0=L^{-T}NA^\dagger R.
\tag{15}
\]

若不可行，(15) 仍是平方边界残差最小者中 Q 能量最小的代表，其残差为 `−(I−AA†)R`。证明由白化、正交零空间表示和 SVD 正交分解直接得到，与当前仓库既有最小范数结果一致；本文的新连接在于 R 由概率边界 (2)/(13) 给定，残差经 (8) 进入完整词表 KL。

给定 λ>0，考虑

\[
\min_{PU=0}\frac12\|HU-R\|_F^2+\lambda\mathcal E(U).
\tag{16}
\]

严格凸性给出唯一解。对 `A=V_A diag(σ_j)W_Aᵀ` 的正奇异方向，令 `C_j=(V_AᵀR)_j`，则

\[
U_\lambda=L^{-T}N W_A
\operatorname{diag}\!\left(\frac{\sigma_j}{\sigma_j^2+\lambda}\right)V_A^\top R.
\tag{17}
\]

在场空间中定义

\[
\Gamma_Q=Q^{-1}-Q^{-1}P^\top(PQ^{-1}P^\top)^\dagger P Q^{-1},\qquad
G=H\Gamma_Q H^\top.
\]

等价写为

\[
U_\lambda=\Gamma_Q H^\top(G+\lambda I)^{-1}R.
\tag{18}
\]

**证明。** 白化后的问题为 `min_V ||AV−R||²/2+λ||V||²/2`，对各正奇异方向的标量二次目标求导得到 (17)；零奇异方向只增加正则能量，所以为零。`Γ_Q=L^(−T)NNᵀL^(−1)`，代入并使用 `Aᵀ(AAᵀ+λI)⁻¹=(AᵀA+λI)⁻¹Aᵀ` 得 (18)。证毕。

令 `R_perp=(I−V_A V_Aᵀ)R`，则能量和残差有可复用的精确谱式：

\[
\mathcal E(U_\lambda)
=\frac12\sum_j\frac{\sigma_j^2\|C_j\|_2^2}{(\sigma_j^2+\lambda)^2},
\tag{19}
\]

\[
\|HU_\lambda-R\|_F^2
=\|R_{perp}\|_F^2+
\sum_j\frac{\lambda^2\|C_j\|_2^2}{(\sigma_j^2+\lambda)^2}.
\tag{20}
\]

因此 λ 增大时能量非增、残差非减；至少有一个 C_j 非零时能量严格下降至零。给定 B∈(0,E(U₀))，存在唯一 λ>0 满足 `E(Uλ)=B`，并且该 Uλ 唯一求解

\[
\min_{PU=0,\ \mathcal E(U)\le B}\frac12\|HU-R\|_F^2.
\tag{21}
\]

**证明。** (19) 的连续性、严格单调性及两端极限给出唯一 λ。任意 (21) 的可行 U 由 (16) 的最优性满足
`res(U)²/2+λE(U) ≥ res(Uλ)²/2+λB`，从而 `res(U)²≥res(Uλ)²`。若残差相等，必须 E(U)=B，严格凸的 (16) 又迫使 U=Uλ。B≥E(U₀) 时 U₀ 已达到最小残差；在这些最优者中选最小能量。B=0 时只能 U=0。证毕。

一次 SVD 后，通过 (19) 的标量二分即可选 λ，不需要对每个 λ 重做模型 forward 或 SVD。数学上这优化 (8) 的平方残差上界，并不声称实现了最小真实 KL。

令 r=d−rank(P)，实际约化算子为 n×r。参考的有限成本主要是 Q 分解、H/P 白化和这两个 SVD；预算二分在谱量已缓存后每步只需 O(rank(A)) 运算，形成一个含 c 列的参数更新仍需矩阵乘法。n 或 m 很大时，显式建立 (n+m)² 的场 Gram 可能比直接处理 d 维参数更贵，应按实际维度选择表示。构造完整 teacher 边界首次仍需读取 n×V 个 logits/目标概率；隐藏表示及其固定身份从何而来，仍是完整成本的一部分。

## 7. 参数块 Hepta Neuron 的可加统计量

令各 owner 分持参数列，`H=[H₁,…,H_p]`、`P=[P₁,…,P_p]`，`Q=diag(Q₁,…,Q_p)`。上传三个局部 Gram 块并全局求和：

\[
K_{HH}=\sum_jH_jQ_j^{-1}H_j^\top,\quad
K_{HP}=\sum_jH_jQ_j^{-1}P_j^\top,\quad
K_{PP}=\sum_jP_jQ_j^{-1}P_j^\top.
\]

全局保持后的场核为

\[
G=K_{HH}-K_{HP}K_{PP}^\dagger K_{PH}.
\tag{22}
\]

求 `α=(G+λI)⁻¹R`、`β=K_PP† K_PH α` 后，下发 α、β，各 owner 形成

\[
U_j=Q_j^{-1}(H_j^\top\alpha-P_j^\top\beta).
\tag{23}
\]

`range(K_PH)⊆range(K_PP)`，故各块合成后 PU=0；把 (22) 代入 HU 即得 (18)。这里必须在**全局**保持空间上投影：每个 owner 自行投到 ker(P_j) 再相加，一般是更强、不同的问题，并可能丢掉跨参数块相互抵消而保持输出的有效方向。按数据行分片也不能直接套用这三个 Gram 可加式。

这是已有参数块最小能量分解在概率目标上的具体使用。三块统计可作为一个 (n+m)×(n+m) 对称 Gram 的上三角传输；每个远端 owner 上传 `(n+m)(n+m+1)/2` 个实数，下发 `(n+m)c` 个实数。还需计入隐藏特征产生、初始参数块分配、序列化、等待、原子安装、真实 forward 与失败成本。

(22) 的相减可能放大浮点消去误差；本地参考使用白化后的零空间 SVD。分布式实现必须保留原 H/P 的残差检查与数值资格，不能仅以较小的 G 对自身作验证。统计量可泄露样本几何，代数上的可加性不提供隐私或恶意节点保证。

## 8. 与 FBSDE 边界的具体连接

模型输入文本 x 在这里决定 hidden 观测 H 与目标 prefix；参数训练过程的初值则是已知父 checkpoint，并以 U₀=0 表示相对父模型尚未施加增量。二者属于不同空间，不能仅凭术语 initial value 将 token 输入直接当作训练参数场的初值。

一个精确但有限的控制解释如下：在时间 [0,1] 上令输出头增量满足 `dU_t=a_t dt`、U₀=0，保护终端条件 PU₁=0，终端误差 `||HU₁−R||²/2`，运行努力 `λ tr(a_tᵀQ a_t)/2`。对给定 U₁，由 Cauchy–Schwarz，`∫₀¹||a_t||²_Qdt≥||U₁||²_Q`，等号只在 a_t≡U₁ 时达到。于是该控制问题精确化为 (16)。

相应矩阵 costate 的终端条件和驻点条件为

\[
Y_1=H^\top(HU_1-R)+P^\top\zeta,\qquad
dY_t=0,\qquad \lambda Q a_t+Y_t=0.
\tag{24}
\]

与前向式联立，得到
`(HᵀH+λQ)U₁+Pᵀζ=HᵀR, PU₁=0`，正是原坐标 KKT。这个边界已经把输入 prefix、目标概率、完整词表、父模型、保护空间和努力度量全部写明。它是零扩散、固定线性读出的确定性 forward/backward 子问题；不能据此直接声明任意连续、随机、非线性全参数 FBSDE 已解。

在一般 PFT 中，文本 y 仍不是 value 终值、costate 终值或全参数终值。它可以通过 (12) 等选择准则生成一个终端输出边界 R；随后动力学、损失、采样律及 Q 决定对应的 backward 条件。更换 Q、保持集合或目标概率会改变所选参数场，即使文本 target 相同。

## 9. 实现、验证与实际使用范围

`probability_boundary.py` 提供四个接口：

- `distribution_boundary`：完整正 teacher 分布转为部分可写边界，保留不可消除 κ。
- `token_probability_boundary`：给定每行 target token 和概率，使用 (13) 直接构造有限边界。
- `decompose_protected`：白化 Q、确定保持零空间并分解目标算子；返回数值 rank 与明确阈值。
- `solve / solve_budget`：重用同一个分解，返回实际原数组上的目标残差、保持残差和能量。

`diagnostics` 仅适用于冻结补集仍未改变的 logit 增量；完整安装误差须按 (10) 或完整模型实际读回处理。数值 rank 截断会改变所保留空间；每个结果均披露阈值并在原数组重算残差，没有把 tolerance 自动等同于严格可行性。

独立审阅后，概率构造以冻结补集的最大 logit 为共同参考，并使用 centered log-softmax，避免巨大共同常数吞掉 log-partition 修正。容差 1e−11 内被接纳的 teacher log 概率会先按明确规则重新规范化；该规范化后的概率才是代码求解的目标。诊断残差由实际形成的组 log-odds 重算，不能直接假定提案 R 已被浮点加法精确实现。

谱系数用二进制尾数/指数缩放计算，避免直接构造 σ² 的上溢；预算返回后，能量在实际返回 U 上通过已算出的 Cholesky 因子重算为 `0.5||LᵀU||²`，记录 `energy_scope=returned_increment_cholesky_metric_float64`。这不是原 Q 实数二次型的区间上界。二分精度/迭代限制明确返回状态，预算不达标则报错。当前正预算流程仍先计算 λ=0 的候选，因此若该硬解能量不可表示，即使某个正 λ 的数学解存在，也可能明确拒绝；所需 λ 超出 float64 范围亦拒绝。有限输入不等于所有中间量和所有解都能用 float64 表示，本接口没有声称支持全部有限实数尺度。

大保护面板使用经济 SVD：m≥d 时不生成无用的 m×m 左奇异向量矩阵；m<d 时仍保留构造右零空间所需的完整右基。这不改变被定义的数值秩阈值。

独立检查器不复用被测分组概率来构造 oracle：直接修改完整 logits，再计算全词表 softmax/KL；线性解直接求原坐标密集 KKT，没有调用被测白化、零空间或 SVD。有限实验检查了不可达 teacher 的 KL floor、随机残差上界、2/17/129 prefix 的预设路径概率、不同 λ、能量预算、冗余保持行、全保持无可写方向、过定但兼容的 40 行/7 维问题，以及无效输入拒绝。

这些是合成有限数组验证，真实模型执行数为零。它们支持接口和数值实现的有限正确性，不代表新语言能力、泛化、真实训练速度、实际 HIA 浮点运行或开放网络分布式收益。下一次实际模型实验可以冻结一组与已有保持相同身份的 prefix、设定目标概率和能量预算，在一次候选安装后读回完整 target/keep logits 与真实解码；必须连同构建特征和原子安装的全成本报告。

## 10. 参考与当前来源

本文的完整证明见上述各节。保护零空间思想已有正式发表文献，例如 [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)。凸性、log-sum-exp、共轭与二次约束方法参见 [Boyd 与 Vandenberghe，Convex Optimization，2004](https://web.stanford.edu/~boyd/cvxbook/)。训练最优控制与 PMP 的正式背景见 [Li、Chen、Tai、E，JMLR 18(165)，2018](https://jmlr.org/papers/v18/17-653.html)。这些文献不提供由一个答案无条件识别全模型权重的结论。

仓库承接点固定在 `29079dd3e8c9240c4361d117caf1a0b230098e5f`：

- `field_inverse/AUTOREGRESSIVE_OUTPUT_BOUNDARY_ZH.md`：完整 AR 目标、greedy margin 和路径概率。
- `field_inverse/AUTOREGRESSIVE_PROTECTED_READOUT_THEOREM_ZH.md`：完整序列的 head 构造、硬保持与块 Gram。
- `field_inverse/ONLINE_PROTECTED_FIELD_UPDATE_ZH.md`：Schur 单行追加与能量增量。
- `ce_ray/THEORY_ZH.md`：真实 CE 目标与矩阵曲率 gap。
- `parameter_block_gramian/DERIVATION_ZH.md`：参数列所有者的最小能量聚合与误差合成。

这些文件均位于 `research/pft_boundary_solver_20261214/continuation_20261219/`。PFT 母稿的 `journal/jmlr` 分支已读到 `90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb`；框架/分析/反馈三个文件的 Git blob 与先前 `9c214f2933d48e2bddb15534040437ea9d6b1990` 审计相同。另一个实际研究线 `revision/pft-jmlr-adaptive-20261214-3d9c` 的 `069256a6a7e427d0cf89558fee4b64d45abd376c` 已含十三篇分稿；第九篇详细区分终端均值、噪声边界和可解性。来源审计不能将这两条分支混为同一最新稿。
