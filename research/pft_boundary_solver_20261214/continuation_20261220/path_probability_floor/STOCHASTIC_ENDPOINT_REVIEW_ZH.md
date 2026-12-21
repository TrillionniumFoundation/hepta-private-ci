# 随机端点定理独立审阅与软硬收敛补充

审阅基线：STOCHASTIC_ENDPOINT_REACHABILITY_ZH.md，2026-12-20（America/New_York）版本；独立解析审阅，不运行模型、数组实验或数值 benchmark。

## 1. 审阅结论与技术假设

基线文件的硬端点可达充要条件、最小成本、最优控制、唯一性、I1/I2 区分、软终端 Riccati 解、常噪声总成本与终端 MSE 均通过复核。下述补充不改变原模型或结论范围。

过滤概率空间应满足通常条件，且 W 必须是相对于所选择过滤的 Brownian motion。控制需逐步可测并属于 \(L^2(dt\otimes d\mathbb P)\)，不能只写 adapted 而省去联合可测性。x、y 为确定常数，T>0，σ 为确定的 \(L^2(0,T)\) 函数。控制唯一性按 \(dt\otimes d\mathbb P\) 等价类，状态唯一性按连续版本不可区分。

能量是 \(\frac12\mathbb E\int u_t^2dt\)，没有以 \(\sigma^{-2}\) 加权。特别在 σ 退化时，不应把它与扩散通道加权的控制/相对熵目标无条件互换。

对 \(D_t=X_t-y\)、\(\Delta=x-y\)，精确终点给出

\[
D_t=-\mathbb E\!\left[\int_t^T u_sds\mid\mathcal F_t\right],
\quad
\frac{\mathbb E D_t^2}{T-t}
\le\mathbb E\int_t^T u_s^2ds\to0.
\]

该终端估计足以消去奇异价值函数的边界项。对 \(V(t,D)=D^2/[2(T-t)]\) 的配方经截断、取期望、极限后，进一步得到完整差距恒等式

\[
J(u)=\frac{\Delta^2}{2T}+\frac{I_1}{2}
+\frac12\mathbb E\int_0^T
\left(u_t+\frac{X_t-y}{T-t}\right)^2dt.
\tag{A1}
\]

必要性证明不预设 I1 有限：截断表达右侧的两个非负积分单调增加，而左侧有限、边界项趋零，先迫使 I1 有限，然后得到 (A1)。唯一性随 (A1) 和线性 SDE 局部唯一性成立。

## 2. 硬伴随的精确函数空间门槛

基线中的

\[
Y_t=\frac{\Delta}{T}+\int_0^t\frac{\sigma(s)}{T-s}dW_s,
\qquad Z_t=\frac{\sigma(t)}{T-t}
\]

满足

\[
\mathbb E\int_0^T Y_t^2dt=\frac{\Delta^2}{T}+I_1,
\qquad
\int_0^T Z_t^2dt=I_2.
\]

I2 有限不仅“足以”，而且是上述伴随具有有限 \(L^2\) 终端值的充要条件。充分性由 Itô 等距给出，Doob 不等式还给出 \(Y\in S^2\)。必要性来自

\[
\mathbb E Y_t^2=\frac{\Delta^2}{T^2}
+\int_0^t\frac{\sigma(s)^2}{(T-s)^2}ds.
\]

I2 无穷时二阶矩无界，不可能有 \(L^2\) 终端极限或 \(S^2\) 性质。

因此在 \(\sigma(t)=\sigma_0(T-t)^a\)、\(\sigma_0\ne0\) 的例子中：

| 范围 | 结论 |
|---|---|
| \(a>-1/2\) | 原始 σ 平方可积假设成立 |
| \(-1/2<a\le0\) | I1 无穷；有限能量硬端点不可达 |
| \(0<a\le1/2\) | 硬端点有限能量可达，但最优伴随没有有限 \(L^2\) 终端值 |
| \(a>1/2\) | 硬控制与标准平方可积伴随均满足对应条件 |

“常非零噪声不可达”必须带上“有限能量控制类中”的限定。标准 Brownian bridge 作为更大无限能量类别中的过程仍然存在。Ciccone 等原始论文第 II 节直接计算了其发散能量，与本审阅相符。[R2]

## 3. 软终端的验证与唯一性补证

有限 \(\beta\ge0\) 时（基线取 β>0，结论也连续覆盖 β=0），令

\[
p_\beta(t)=\frac{\beta}{1+\beta(T-t)},\qquad
p_\beta'=p_\beta^2,\quad p_\beta(T)=\beta.
\]

定义

\[
V_\beta(t,D)=\frac12p_\beta(t)D^2
+\frac12\int_t^T p_\beta(s)\sigma(s)^2ds.
\]

对任意可容许 u 的 Itô 验证得到

\[
J_\beta(u)=V_\beta(0,\Delta)
+\frac12\mathbb E\int_0^T
\left[u_t+p_\beta(t)(X_t-y)\right]^2dt.
\tag{A2}
\]

所以最优控制唯一且为 \(u_t^\beta=-p_\beta(t)(X_t^\beta-y)\)。有限 β 使 p 有界，因而
\(X^\beta,Y^\beta\in S^2\)、\(Z^\beta\in H^2\)。

对
\(dX=-Ydt+\sigma dW,\ dY=ZdW,\ X_0=x,\ Y_T=\beta(X_T-y)\)
的两个平方可积解之差，Itô 乘积公式给出

\[
\beta\mathbb E(\delta X_T)^2
=-\mathbb E\int_0^T(\delta Y_t)^2dt.
\]

两边符号相反，迫使差均为零，给出该明确线性 FBSDE 的唯一性。这个证明不声称任意非线性或随机终端 FBSDE 也适定。

## 4. 一般 σ 的精确终端误差

设 \(a_t=1+\beta(T-t)\)、\(a_0=1+\beta T\)，则

\[
X_t^\beta-y=a_t\left[
\frac{\Delta}{a_0}
+\int_0^t\frac{\sigma(s)}{a_s}dW_s
\right],
\]

\[
\mathbb E(X_T^\beta-y)^2
=\frac{\Delta^2}{(1+\beta T)^2}
+\int_0^T\frac{\sigma(s)^2}{[1+\beta(T-s)]^2}ds.
\tag{A3}
\]

常噪声时 (A3) 恰好化成基线所列
\(\Delta^2/(1+\beta T)^2+\sigma^2T/(1+\beta T)\)。

基线的 \(J_\beta^*\) 是运行能量与终端惩罚之和。若单独统计常噪声的运行能量，应使用

\[
\frac12\mathbb E\int_0^T(u_t^\beta)^2dt
=
\frac{\beta^2T\Delta^2}{2(1+\beta T)^2}
+\frac{\sigma^2}{2}
\left[\log(1+\beta T)-\frac{\beta T}{1+\beta T}\right].
\tag{A4}
\]

## 5. 软到硬极限：成本、误差与控制空间需分别判断

当 \(\beta\uparrow\infty\)，\(p_\beta(t)\uparrow1/(T-t)\)（t<T）。单调收敛给出

\[
J_\beta^*\uparrow\frac{\Delta^2}{2T}+\frac{I_1}{2},
\]

其中 I1 无穷时极限为正无穷。与此同时，仅凭 σ 平方可积，(A3) 与支配收敛就给出终端 MSE 趋零，包括 I1 无穷的情形。因此软误差趋零不能证明有限能量硬终点可达。

若 I1 有限，则更强地有软控制到硬最优控制的精确能量空间误差：

\[
\boxed{
\mathbb E\int_0^T|u_t^\beta-u_t^*|^2dt
=
\frac{\Delta^2}{T(1+\beta T)^2}
+\int_0^T
\frac{\sigma(s)^2}
{(T-s)[1+\beta(T-s)]^2}ds.
}
\tag{A5}
\]

证明：显式软控制为

\[
u_t^\beta=-\frac{\beta\Delta}{1+\beta T}
-\int_0^t\frac{\beta\sigma(s)}
{1+\beta(T-s)}dW_s,
\]

硬控制为
\(u_t^*=-\Delta/T-\int_0^t\sigma(s)/(T-s)dW_s\)。
用

\[
\frac{\beta}{1+\beta r}-\frac1r
=-\frac1{r(1+\beta r)}
\]

相减，Itô 等距消去均值零的交叉项，随后 Tonelli 对 t 积分，直接得到 (A5)。由于 I1 可积，支配收敛给出右侧趋零。

故即使 I2 无穷、硬伴随没有有限 \(L^2\) 终端值，仍可能有软控制在
\(L^2(dt\otimes d\mathbb P)\) 中强收敛。控制能量空间的良好极限与标准终端 BSDE 的正则性是不同命题。

## 6. 研究范围核对

基线已经正确区分了确定状态点、输出分布与完整文本路径概率约束。以上补证没有把标量控制唯一性解释成 Transformer 原权重唯一识别，也没有证明全参数非线性求解、通信复杂度或去中心化效率。已知 x、y 能给出唯一最小能量控制，依赖于已固定动力学、噪声日程、可容许控制类与严格凸目标；这些结构不是一对输入输出自动提供的。

## 原始文献背景

以下资料用于定位已有随机桥/终端约束研究，不替代本文件的独立解析证明：

- [R1] Yongxin Chen and Tryphon Georgiou, *Stochastic bridges of linear systems* (2014), <https://arxiv.org/abs/1407.3421>。研究用随机控制构造线性随机桥的 SDE。
- [R2] Valentina Ciccone, Yongxin Chen, Tryphon T. Georgiou and Michele Pavon, *Regularized transport between singular covariance matrices* (2020), 第 II 节，<https://arxiv.org/pdf/2006.10000>。该节明确计算标准 Brownian bridge 的无穷运行能量。
- [R3] Peter Bank and Moritz Voß, *Linear quadratic stochastic control problems with stochastic terminal constraint*, arXiv:1611.06830v2 (2017), <https://arxiv.org/abs/1611.06830>。更一般的随机终端约束可使通常耦合后向方程的方法失效，说明终端条件及适用函数空间需要单独核对。
