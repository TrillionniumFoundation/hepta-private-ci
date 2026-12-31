# PFT/FBSDE 终端边界的可达性与能量

日期：2026-12-30，America/New_York。状态：根代理推导稿，待独立审阅。本文区分输入/输出观测、确定性终端约束、随机终端状态及 BSDE 终端函数。没有实际 LLM forward 或训练。

## 1. 五种不同的边界对象

| 对象 | 必须固定的信息 | 实际约束 |
| --- | --- | --- |
| 观测对 `(x,y)` | 架构、输出表示、观测及损失 | 参数化函数在观测输入上的行为 |
| 确定性 `X(0)=x, X(T)=y` | ODE、控制/参数场、时间及代价 | 确定性受控轨迹 |
| 随机 `X_T=y` 几乎必然 | SDE、滤过、噪声、控制及能量 | 终端分布为一个点质量 |
| BSDE `Y_T=g(X_T)` | 终端函数 g、forward 系数、driver、可积性 | 随机终值关系，通常不是 `X_T=y` |
| 输出/分布边界 | decoder、目标事件或终端概率律 | 潜在终态的集合或概率律 |

一条输入—输出记录不提供完整终端函数、终端概率律或中间轨迹。此前的端点非可识别性仍成立。这里核对选择某种随机边界以后，该约束是否属于声称的有限资源模型。

## 2. 持续加性噪声下的硬点终态

**命题 1。** T>0、σ≠0，W 为相对给定滤过的标准布朗运动，x、y 为确定常数。令

$$X_t=x+\int_0^t a_s\,ds+\sigma W_t.$$

若 a 渐进可测且 `E∫₀ᵀ a_t² dt < ∞`，则不可能有 `X_T=y` 几乎必然。

**证明。** 若硬终态成立，则 `∫₀ᵀ a_t dt = y−x−σW_T`。对 0<h≤T，令 `ξ_h=W_T−W_(T−h)`。布朗增量与过去独立；对 t≥T−h，`E[ξ_h | F_t]=W_t−W_(T−h)`。由平方可积性、条件期望与 Fubini，

$$-\sigma h=\mathbb E\left[\xi_h\int_0^T a_tdt\right]
=\int_{T-h}^T\mathbb E\left[a_t(W_t-W_{T-h})\right]dt.$$

对乘积空间用 Cauchy–Schwarz，

$$\sigma^2h^2\le\left(\int_{T-h}^T\mathbb E a_t^2dt\right)\left(\int_{T-h}^T(t-T+h)dt\right)
=\frac{h^2}{2}\int_{T-h}^T\mathbb E a_t^2dt.$$

故每个 h>0 都有 `∫_(T−h)^T E a_t² dt ≥ 2σ²`。有限积分的绝对连续性却要求左边在 h↓0 时趋于零，矛盾。证毕。

证明允许 a 依赖整个已观测过去，因而也覆盖固定参数的因果网络产生的控制。没有使用 Novikov 条件。向量状态若有非零恒定噪声投影，且总漂移的该投影具有有限二阶积分，同样不能压到确定终点。

**必要界。** 记 `e=X_T−y`、`R=E[e²]`、`E_h=∫_(T−h)^T E[a_t²]dt`。不要求硬终态，同一计算给出

$$|\sigma|h\le\sqrt{Rh}+\frac{h}{\sqrt2}\sqrt{E_h},\qquad
R\ge h\left(|\sigma|-\sqrt{E_h/2}\right)_+^2.$$

这是有限尾部能量与终端均方误差之间的必要条件；它不声称只用全程能量便给出了最锐利的误差下界。

## 3. 软终态的精确 LQ 解

对 λ>0，考虑

$$J_\lambda(a)=\frac12\mathbb E(X_T-y)^2+\frac\lambda2\mathbb E\int_0^T a_t^2dt.$$

令 z=x−y、r(t)=λ+T−t。价值函数及控制为

$$V(t,z)=\frac\lambda{2r(t)}z^2+\frac{\sigma^2\lambda}{2}\log\frac{r(t)}\lambda,
\qquad a_t^*=-\frac{X_t-y}{r(t)}.$$

V 满足 `V(T,z)=z²/2` 及 HJB

$$V_t+\frac{\sigma^2}{2}V_{zz}-\frac{V_z^2}{2\lambda}=0.$$

由 Itô 配方，对每个允许控制有

$$J_\lambda(a)=V(0,z)+\frac\lambda2\mathbb E\int_0^T\left(a_t+\frac{X_t-y}{r(t)}\right)^2dt.$$

有限 λ 使 r(t)≥λ>0，线性反馈解存在且能量有限。配方余项证明全局最优性，而不只是驻点。其显式过程为

$$X_t-y=r(t)\left(\frac z{\lambda+T}+\sigma\int_0^t\frac{dW_s}{r(s)}\right).$$

均值和方差为

$$m(t)=\frac{zr(t)}{\lambda+T},\qquad v(t)=\sigma^2\left(r(t)-\frac{r(t)^2}{\lambda+T}\right).$$

由此直接积分得到终端 MSE、全程能量和最优值：

$$R(\lambda)=\frac{z^2\lambda^2}{(\lambda+T)^2}+\frac{\sigma^2\lambda T}{\lambda+T},$$

$$E(\lambda)=\frac{z^2T}{(\lambda+T)^2}+\sigma^2\left[\log\left(1+\frac T\lambda\right)-\frac T{\lambda+T}\right],$$

$$J_\lambda^*=\frac{\lambda z^2}{2(\lambda+T)}+\frac{\sigma^2\lambda}{2}\log\left(1+\frac T\lambda\right)
=\tfrac12[R(\lambda)+\lambda E(\lambda)].$$

对应的最优性 FBSDE 恰为

$$dX_t=-\frac{Y_t}{\lambda}dt+\sigma dW_t,\quad X_0=x;
\qquad dY_t=Z_t dW_t,\quad Y_T=X_T-y,$$

其解满足 `Y_t=λ(X_t−y)/r(t)`、`Z_t=λσ/r(t)`。把条件期望写成 `Y_t=E[X_T−y|F_t]` 即可验证，或者代入 Itô 公式。这里 terminal relation 是软损失的导数，不能把它改写成硬约束 `X_T=y`。

当 λ↓0 且 σ≠0，`R(λ)~σ²λ→0`，而

$$E(\lambda)=\sigma^2\log(T/\lambda)+z^2/T-\sigma^2+o(1)\longrightarrow\infty.$$

σ=0 时情况不同：λ↓0 得到有限能量 `z²/T` 的常数漂移 `(y−x)/T`，精确达到终态。非零噪声和确定性模型不能共用未注明条件的有限能量断言。

## 4. 精确预算前沿

σ≠0 时，E(λ) 从 λ↓0 的无穷大连续降到 λ↑∞ 的零，且

$$E'(\lambda)=-\frac{2z^2T}{(\lambda+T)^3}-\frac{\sigma^2T^2}{\lambda(\lambda+T)^2}<0,\qquad
R'(\lambda)=-\lambda E'(\lambda)>0.$$

对每个有限预算 B>0，有唯一 λ_B 满足 `E(λ_B)=B`。该反馈恰好实现所有平方可积因果控制中、能量不超过 B 的最小 MSE。因为最优性配方对任意 `E(a)≤B` 给出

$$R(a)\ge R(\lambda_B)+\lambda_B[B-E(a)]\ge R(\lambda_B).$$

所以这里的误差—能量曲线不是挑选一组控制器的观测曲线，而是此指定线性随机系统的精确 Pareto 前沿。B=0 时无控制，误差为 `z²+σ²T`。有限 B 无法使 R=0。

## 5. 对 Parameter Field、Hepta Neuron 与 HIA 的影响

有限能量控制保证 `E sup_(t≤T)|X_t|²<∞`。固定 λ>0 时 V 的导数系数有界，第 3 节 Itô 配方中的随机积分为平方可积鞅，期望为零。

本例的参数场 `a*(t,x)=−(x−y)/(λ+T−t)` 及 forward/backward 解可直接求出。它依赖已知动力学、噪声、代价和时间；解出的是已定义控制问题的最优场，并非从一个样本恢复未知历史网络权重。

离线拟合一条已观测噪声路径，与同一因果控制在所有新噪声下满足硬终态，是两个问题。控制若直接读取未来 W_T，适应性假设已被改变；训练中的未来标签不应被解释成部署时可访问的未来噪声。

`decoder(X_T)=y` 约束集合 `decoder⁻¹({y})`，不要求潜在连续状态等于某一点。命题 1 不能直接推出 token 输出不可达，也不能否定确定性 greedy 生成。状态相关、随时间退化或由控制改变的噪声需要重新分析。

边界契约应记录 boundary kind、encoder/decoder、噪声通道、滤过、控制可测性、时间 T、终端损失/终端律、参数场范数及预算。Hepta Neuron 节点合并须保持这些语义一致；硬终态、软损失和输出事件不能仅因标签相同就混合。HIA 可执行契约及资源检查，数学可达性仍由模型和证明决定。

预算 B 是此 SDE 的预期控制能量，不是 rank-two 编辑的 Frobenius 平方范数，也不是 CPU 秒或实际费用。接入 NDU 仍需提供这些量之间的映射。

## 6. 已发表研究及本记录的性质

奇异终端高斯分布使桥过程失去有限能量，是已有随机控制研究中的现象。参考：Valentina Ciccone, Yongxin Chen, Tryphon T. Georgiou and Michele Pavon, **Regularized Transport Between Singular Covariance Matrices**, *IEEE Transactions on Automatic Control* 66(7), 3339–3346 (2021), DOI [10.1109/TAC.2020.3017714](https://doi.org/10.1109/TAC.2020.3017714)。本记录不把该现象作为新发现。

发表信息已与[作者的出版列表](https://sites.google.com/view/valentina-ciccone/home-page)及[机构记录](https://www.research.unipd.it/handle/11577/3391266)核对。机构公开的是作者稿，不是期刊排版版；其第 II 节展示了 Brownian bridge 的能量发散。

本文件提供自包含的尾部增量证明、软终态 LQ/FBSDE 解与精确预算前沿，供本项目检验边界建模及实现。辅助数值计算只能验证公式或展示前沿，不是 LLM 性能实验或一般 PFT 完成声明。
