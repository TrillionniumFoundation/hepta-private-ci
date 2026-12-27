# 多模态 output portfolio：两个不同的随机控制模型

交替给不同模态计算时间，与同时组合多个随机生成通道，是两个不同的受控随机过程。本片给出精确推导和可执行有理数检查，没有新增模型训练、质量评测或硬件性能结论。

## 1. 共同的状态与目标

令 s 包括可见输入编码、Hepta 状态、各模态已生成内容、剩余资源，以及决策所需的 belief。encoder 给出 s₀=E(x)。它提供初值，但并不自动保证该状态对最优控制充分；若可见历史还会改变未来输出的条件分布，必须保留相应历史或 belief。

同一固定任务目标评价完整文本/图像/声音/视频输出束。终端效用为 H(s_T)，递归效用满足

\[
dY_t=-f(t,S_t,Y_t,Z_t,a_t)dt+Z_t^\top dW_t,
\qquad Y_T=H(S_T).
\]

生成参数 θ、控制 π、效用偏好 ψ 是不同对象。训练可以优化 θ 与 π，但比较净收益时必须固定 ψ、任务、信息和费用单位。这里仅用一个示范 driver：

\[
f=\ell^a(s)-\beta y-\frac\gamma2\|z\|^2,
\quad\beta\ge0,\ \gamma>0.
\]

当前仓库的 tanh²/cubic C0 不是该示范 driver，不可把本式的解替换原 native 结果。连续时间存在性、光滑性及离散收敛各有自己的假设，有限算术检查不能替代它们的证明。

## 2. 模型 A：时间分配 / relaxed control

单独运行模态 m 时，完整状态的漂移为 b_m、扩散协方差为 a_m=Σ_mΣ_mᵀ。α∈Δ_M 表示时间占比。理想的 relaxed generator 为

\[
\mathcal L^\alpha v=\sum_m\alpha_m\mathcal L_m v,
\quad b_\alpha=\sum_m\alpha_m b_m,
\quad a_\alpha=\sum_m\alpha_m a_m.
\]

不能把 Σ_α 写成 Σ_m α_mΣ_m 后声称仍是相同的时间分配。一维反例：Σ₁=1、Σ₂=−1、α₁=α₂=1/2。时间分配的方差率为 1；平均 Σ 后再平方却为 0。后者描述同时作用且完全负相关的通道，随机过程已经改变。

一种固定噪声空间表示是 Σ_rel=[√α₁Σ₁,…,√α_MΣ_M]，各块由独立 Brownian 分量驱动。若效用 driver 对 Z 的方向有依赖，扩散协方差本身还不足以定义递归效用，必须固定噪声表示或证明相应不变性。上述二次风险 driver 只依赖 ||Z||²，因而可由协方差表达。

在光滑动态规划方程中，Z=Σ_relᵀ∇V，故

\[
0=V_t-\beta V+\sup_{\alpha\in\Delta_M}
\sum_m\alpha_m\left[
b_m\cdot\nabla V+\frac12\operatorname{tr}(a_mD^2V)
+\ell_m-\frac\gamma2\nabla V^\top a_m\nabla V
\right].
\]

**结论 A。** 在这个 driver、线性运行效用和无其它耦合约束下，Hamiltonian 对 α 线性，至少一个顶点达到最大值。不同状态可以选择不同模态，但不必存在同一瞬间的内部混合最优点。有并列最大项时才有相应的混合最优解。若每模态有探索下限，先分配下限，其余份额全部给最大系数项即是该闭集问题的最优解。

一般 NDU 并非永远选择单一模态。非线性风险 driver、凹计算收益、切换费用、跨时间承诺、最低模态完成量及其它资源约束都会改变 Hamiltonian；这些机制必须进入实际状态、动作和费用。

四模态离散动作可以用于逼近模型 A，但需要另检微时间步、实际算子组合、噪声耦合及切换成本。硬 codec 跳变与固定最小 block 粒度也需单列。当前离散接口本身不是连续控制收敛证明。

## 3. 模型 B：同时配置随机通道

另一种明确假设是所有通道同时影响完整状态，对同一固定 Brownian 向量的载荷随投入线性变化：

\[
b(\alpha)=\sum_m\alpha_m b_m,
\qquad\Sigma(\alpha)=\sum_m\alpha_m\Sigma_m,
\qquad a(\alpha)=\sum_{m,n}\alpha_m\alpha_n\Sigma_m\Sigma_n^\top.
\]

非对角项表达共同不确定性。独立噪声也是特例：把各模态载荷放进公共 Brownian 向量的不同列即可。线性载荷是一个可检验的生成动力学假设，不能从“输出称作投资组合”推出。

写 G=D²V−γ∇V∇Vᵀ，l_m=b_m·∇V+ℓ_m，则与 α 有关的 Hamiltonian 为

\[
\mathscr H(\alpha)=l^\top\alpha+\frac12\alpha^\top C\alpha,
\quad C_{mn}=\operatorname{tr}(\Sigma_m\Sigma_n^\top G).
\]

G 对称，故 C 对称。若 C 在 simplex 切空间 {d:1ᵀd=0} 上负定，目标严格凹，唯一最优 α 满足 KKT：正权重坐标上的 l+Cα 等于同一 λ；零权重坐标上的对应值不超过 λ。C 只半负定时可有多个最优解；不具凹性时 KKT 只给必要条件。

**精确例子。** 两个独立同时通道的漂移为 3/5、2/5，γ=2，局部价值梯度为 1、二阶项为 0。令 α₂=1−α₁，

\[
\mathscr H(\alpha_1)=\frac35\alpha_1+\frac25(1-\alpha_1)
-\alpha_1^2-(1-\alpha_1)^2.
\]

唯一全局最优为 (11/20,9/20)，因为对每个实数 α₁，

\[
\mathscr H(11/20)-\mathscr H(\alpha_1)=2(\alpha_1-11/20)^2.
\]

若改为模型 A，方差惩罚变成常数 1，目标成为 (3/5)α₁+(2/5)(1−α₁)−1，最优为 α₁=1。不同配置来自不同随机过程，不是求解器出错。脚本对恒等式、KKT 值和固定网格作有理数检查；全局结论来自平方恒等式，有限网格不能替代证明。

## 4. 在 Hepta 中的实现决定

可运行 profile 必须明确：动作是否顺序执行；改变哪一模态的 head/payload；共享 Hepta 状态如何更新；采用哪个条件创新律；目标何时仅在训练端可见；每次尝试、拒绝、Stop gate、codec 和内存工作如何计费。

第一片四离散 actuator 应作为模型 A 的有限动作问题，实现“此时处理哪个模态、哪个区块、何时输出”。升级到模型 B 需要估计或定义联合通道载荷、交叉协方差及资源到载荷的映射，并由真实采样检验。不可平均旧 A/B 的 σ 或把四个选择概率直接叫作物理计算份额。

critic 只消费可见状态、belief 和剩余预算。发展数据的完整输出树可训练 continuation value，推理时不能读目标、标签、真实质量或按样本身份查表。全局 NDU 可以统一训练和控制目标；一个固定有限模型的最优策略、新输入上的收益、全模态大模型，仍是不同的验收问题。

HIA 可表达状态布局、参数所有权、区块工作和预算、原子切换与执行恢复。当前整数控制能力不会自动产生连续数值核、求解准确率或生成质量。实际 native 数值 worker 与 HIA 控制层应在接口上分别标明。

## 理论来源

- Merton (1969), *Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case*, Review of Economics and Statistics. https://r.jordan.im/download/investing/merton1969.pdf
- Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory. https://www.sfu.ca/~kkasa/Merton_71.pdf
- Duffie and Epstein (1992), *Stochastic Differential Utility*, Econometrica. https://people.bu.edu/lepstein/files-research/SDU1992.pdf
- Peng (1992), *A Generalized Dynamic Programming Principle and Hamilton–Jacobi–Bellman Equation*, SIAM Journal on Control and Optimization. https://epubs.siam.org/doi/abs/10.1137/0330018

链接支持背景框架；这里的两个生成模型、反例和有理数示例是本片明确写出的推导，不声称上述文献已经证明当前 Hepta 实现。
