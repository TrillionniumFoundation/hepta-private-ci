# 固定查询预算与未知 Bernoulli 期望的精确性边界

本文将既有 `HARMONIC_POPULATION_NORMALIZER.md` 的有限样本多项式障碍，专门写成当前 root-success / virtual-root 接口所需的短定理。新增重点是自适应最多 N 次的完整假设、对 1/q 与 log(1/q) 的结论，以及不能外推到额外 moment/score oracle 的边界；不是把已有 q⁻² no-go 当成新的首次成果。

## 1. 定理：自适应固定查询预算仍只产生有限次多项式

未知参数 q 属于非空开区间 I⊂(0,1)。算法的信息只有 iid oracle bits B_j∼Bernoulli(q)；其全部其余随机性 R 的 law 与 q 无关。算法可以根据 R 和已见 bits 自适应停止，查询次数 τ≤N 为确定上界。停止后的输出是已经观察内容的一个可测函数，可以有负值，也可以含额外 q 无关随机化。

这里“只给 bits”排除额外提供解析 q、q 相关 score、分布参数、隐藏 target/moment 值或能揭示 q 的计时信息。算法的代码与输出规则不能直接依赖未知 q。假定输出至少在某个 q₀∈I 可积，即 E_q₀|Z|<∞。

**结论：E_q Z 必为 q 的次数不超过 N 的 Bernstein 多项式。** 因而它不能在整个 I 上精确等于 1/q 或 log(1/q)。

证明：预先抽 N 个 oracle bits，算法停止后未读取的 bits 只作数学 padding，不必实际执行。于是可写 Z=F(R,B₁,…,B_N)。对任何 b∈{0,1}ᴺ，记 k(b)=Σb_j、a_b=E_R F(R,b)。由于 q₀∈(0,1)，每个完整 transcript 的权重均正，

\[
E_{q_0}|Z|=\sum_b q_0^{k(b)}(1-q_0)^{N-k(b)}E_R|F(R,b)|<\infty
\]

保证全部 a_b 有限。有限求和给

\[
E_q Z=\sum_b a_b q^{k(b)}(1-q)^{N-k(b)}
=\sum_{k=0}^N {N\choose k}c_k q^k(1-q)^{N-k},
\quad c_k={1\over{N\choose k}}\sum_{b:k(b)=k}a_b.
\tag{1}
\]

这同时证明对任意 q∈(0,1) 可积。自适应停止只改变 F 和 c_k，不改变次数上限；随机负权重也不改变它。

次数≤N 的多项式的 N+1 阶导数恒为零，而

\[
\frac{d^{N+1}}{dq^{N+1}}\frac1q
=\frac{(-1)^{N+1}(N+1)!}{q^{N+2}},\qquad
\frac{d^{N+1}}{dq^{N+1}}\log\frac1q
=\frac{(-1)^{N+1}N!}{q^{N+1}}
\tag{2}
\]

在 I 上均非零，得到矛盾。N=0 也包括在内。

## 2. 该结论不能超出它的信息接口

- 已知可解析的有限模型，可以直接计算 q 再输出 1/q 或 log(1/q)，不满足“只有未知-q bits”的假设。允许 q 只落在已知有限集合时，也不是开区间结论；插值可以改变问题。
- 若 oracle 返回一个额外确定数 X=q，一次查询后 1/X 已经精确；不能套用上面只看 bits 的证明。作为更明显的边界，若提供参数 q 的 Bernoulli score，B=1 时 score=1/q，B=0 时 score=−1/(1−q)，该数已透露 q。
- 当前 native whole-data packet 含 X、D 或 action score。其 law 和所携带信息不同于只返回一个 Bernoulli(q) bit；不能从本定理直接推出任何固定次数 generator/actor gradient estimator 都不可能。每项梯度无偏性仍须按其实际 oracle 接口证明。
- 有限 catalog 只让数据/公开类的质量可枚举，不自动让其连续随机生成器、codec 与递归 continuation 积分可解析。本定理也不否定已经明确已知有限 state/kernel 的 Bellman 计算。
- 固定墙钟限制本身不在数学上自动等于固定 N，除非另有每次查询的正成本下界或显式 primitive cap。我们实际采用的共享 primitive cap 是明确的固定查询数约束；无限尾部算法不能被宣称同时有确定的调用次数上限。

因此这是接口约束之间的不可兼容性，不是通过继续训练或增加一个固定有限 N 就能变成严格等号的数值 blocker。偏差可以很小，但“小”与“零”要分开报告。

## 3. 三种合法选择

### 已知模型，进行解析或确定性完整积分

若 q 的 law 已知且可计算，使用模型结构求出 q。应说明实际复杂度与误差。当前有限有理数参考属于这种验证方式；它不是未解析 native oracle 已完成精确积分的证据。

### 随机无上界，但几乎必定结束

对 q>0，令 M 为第一次成功所需的 iid bit 数，则 M∼Geom(q)。有

\[
E M=1/q,\qquad
E H_{M-1}=\sum_{j\ge1}\frac{P(M>j)}j
=\sum_{j\ge1}\frac{(1-q)^j}j=\log(1/q),
\tag{3}
\]

其中 H_k=Σ_{j=1}^k1/j，H₀=0。故 M 和 H_(M−1) 分别给精确无偏估计。M 几乎必有限，但没有确定的有限上界；q≥a>0 时 E M≤1/a。若每次完整 iid root 的实际 cost 与其成功事件相关，仍须保留所有失败 cost；renewal 给 E总cost=E单次cost/q，而不能把只成功 root 的成本当全部成本。

这一选择不会自动保证有限墙钟、内存、归档或实际可接受方差。外部超时不是已完成的无偏查询。

### 确定有界预算，明确采用近似目标或偏差界

最多 N≥1 次 iid complete-root queries 时，

\[
E\min(M,N)=\frac{1-(1-q)^N}{q},\qquad
E H_{\min(M-1,N)}=\Phi_N(q):=\sum_{j=1}^{N}\frac{(1-q)^j}{j}.
\tag{4}
\]

它们都是合法多项式近似，不是与式 (3) 相同的精确值。后者满足

\[
\Phi_N'(q)=-\frac{1-(1-q)^N}{q}<0,
\quad
0\le\log(1/q)-\Phi_N(q)
\le\frac{(1-q)^{N+1}}{(N+1)q}.
\tag{5}
\]

因此，对同一个完整人口 q(θ)，最大化 Φ_N 与最大化 log(1/q) 有相同的全局 optimum 集合。相应的 capped whole-root gradient 可以严格是 ∇Φ_N；这是对**明确有限目标**的无偏性，并没有绕开定理。若 q≥2/3，梯度共同系数的相对尾不超过 3⁻ᴺ。

这里的 N 是 iid complete-root 尝试次数。global virtual-root 的 **总 primitive cap** 还按不同类和内部树的成本截断；它一般不是同一个共同缩放，既有两 public classes 精确反例已经显示梯度方向可以改变。那个接口应保留其零梯度 cap 与偏差界，不能继承式 (5) 的 optimum 声明。

## 4. 独立最小有限参考

`bounded_bernoulli_query_reference.py` 只枚举 N=3 的一个自适应树和一个独立二点随机模式，覆盖全部 8 个 padded transcripts；输出可正可负，实际停止于第 1、2 或 3 次查询。程序严格恢复 Bernstein coefficients 并核五个有理 q 上的均值与 query 成本。

取等距 q=(1,2,3,4,5)/6。任何三次多项式的四阶差分为零；参考中的自适应均值确为零，而 1/q 的对应差分是 6/5。log(1/q) 的差分无需浮点对数：其指数为精确有理数 4096/3645≠1，故差分非零。另在 q=2/3、N=1,3,8 上按首次成功或全部失败的概率全枚举，核式 (4)–(5) 的有限目标及严格单调性。

这是代数验证，不是新增神经、随机、provider 或训练实验。它只支撑本文明确的 bits-only 信息接口与有限近似公式，不把 no-go 外推到整个 Hepta/NDU 训练设计。
