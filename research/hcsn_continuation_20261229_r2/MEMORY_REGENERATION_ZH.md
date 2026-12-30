# 有限正记忆与任意强有界反馈的再生耦合

本节针对一个确定的有限维神经模型给出完整论证：即使小增益收缩门不成立，只要恢复率严格正、发放率有界、对记忆的依赖有有限 Lipschitz 常数，有限正指数记忆网络仍具有唯一不变 law，并在一个有界 Wasserstein 距离下趋向它。证明给出显式但可能极小的速率，不将有限性等同于可扩展的快速混合。

渐近耦合与 Wasserstein 型遍历性是已有方法。背景参见 Hairer、Mattingly、Scheutzow，*Probability Theory and Related Fields* 149 (2011), 223–259，[DOI](https://doi.org/10.1007/s00440-009-0250-6)，[作者稿的定理 1.1 与第 2 节](https://hairer.org/papers/Michael.pdf)。下列特定准备事件、Poisson 分歧包络与常数在此逐项证明，不把本网络结论直接归于该论文。

## 1. 明确的联合过程

有限个细胞 $i=1,\ldots,n$、有限个模式 $k=1,\ldots,K$，有

$$R_i\in\{0,1\},\qquad 0\le Q_{ik}\le1,\qquad
\dot Q_{ik}=\lambda_k(R_i-Q_{ik}),\quad\lambda_k>0.$$

取 $b_k>0$，$Y_i=\sum_k b_kQ_{ik}$。允许发放率依赖整张离散状态和连续记忆：ready 时 $1\to0$ 的率为 $h_i(R,Y)$，inactive 时 $0\to1$ 的率为固定 $\rho_i>0$。要求在整个状态域上

$$0\le h_i(R,Y)\le H_i<\infty,\qquad
|h_i(R,Y)-h_i(R,\widetilde Y)|\le\sum_jL_{ij}|Y_j-\widetilde Y_j|,$$

其中 $L_{ij}\ge0$ 有限。第二式只比较相同 $R$，所以不限制离散细胞之间反馈的强度。所有驱动通过声明的跳率构造，未假设细胞独立。

低通记忆使用 $b_k=w_k$、$Q=q$。原始卷积 $q'=-\lambda q+R$ 可令 $Q=\lambda q$、$b_k=w_k/\lambda_k$，在其真实记忆域 $0\le Y_i\le\sum_kw_k/\lambda_k$ 上核对同一 Lipschitz 假设。不能把只检查 $Y\in[0,1]^n$ 的代码接口直接当作此扩大域的资格。

状态空间为有限离散空间与紧盒子的乘积。确定流保持盒子；所有实际跳率总和有有限上界，因此过程非爆炸。Lipschitz 率和连续流给出 Feller 半群：有限跳数路径的初态依赖连续，有界 Poisson 尾允许一致控制剩余路径。时间平均 law 的紧性给出不变 law；对连续有界 $f$，平均 law 的 $P_t$ 偏移绝对值不超过 $2t\|f\|_\infty/T$，故任一弱极限均不变。

定义 $v_k=b_k/\sum_lb_l$ 与有界距离

$$d((R,Q),(\widetilde R,\widetilde Q))=
\sum_i|R_i-\widetilde R_i|+\sum_{i,k}v_k|Q_{ik}-\widetilde Q_{ik}|,$$

其直径为 $D_0=2n$。有限个 $v_k>0$ 保证这确为紧状态空间上的距离。

## 2. 从任意初态准备相同 ready 状态

固定 $0<\tau\le\Delta$。每细胞使用双方共同的恢复提议率 $\rho_i$ 和发放提议率 $H_i$，用标记接受实际跳转；不改变状态的提议作为 ghost event。准备区间长度 $\Delta$。事件 $B$ 为：整个区间没有发放提议，且每个细胞在前 $\tau$ 内至少一次恢复提议。

该事件与两侧初态无关，概率为

$$\varepsilon=e^{-\Delta\sum_iH_i}\prod_i(1-e^{-\rho_i\tau})>0.$$

在 $B$ 上，两侧从 $\tau$ 到 $\Delta$ 都为全 ready。因此区间末端 $R=\widetilde R$，且

$$|Q_{ik}(\Delta)-\widetilde Q_{ik}(\Delta)|\le e^{-\lambda_k(\Delta-\tau)}.$$

连续模式并没有在有限时间精确相等。这一步不能产生整张 $(R,Q)$ law 的共同原子。

## 3. 相同 ready 后的有限总分歧强度

此后在 ready 状态相同期间，共同发放强度取两侧强度的较小者；差额以独立的分歧提议作 thinning。恢复继续完全同步。只要没有发生分歧，$R=\widetilde R$ 持续成立，模式差严格按 $e^{-\lambda_kt}$ 衰减，故第 $i$ 个分歧强度不超过确定包络

$$g_i(t)=\sum_jL_{ij}\sum_kb_ke^{-\lambda_k(\Delta-\tau+t)}.$$

记 $A_k=(\sum_{i,j}L_{ij})b_ke^{-\lambda_k(\Delta-\tau)}$，则 $g(t)=\sum_i g_i(t)=\sum_k A_ke^{-\lambda_kt}$，

$$C=\int_0^\infty g(t)dt=\sum_k\frac{A_k}{\lambda_k}<\infty,
\qquad D=\sum_k\frac{A_k}{\lambda_k^2}<\infty.$$

用独立的确定强度非齐次 Poisson 提议生成这些包络。它们从此永不再出现的概率为 $e^{-C}$。在该事件上，两个 ready 路径永久相同，连续模式渐近相同。共同发放与差额 thinning 的和始终等于各自原跳率，因此没有改变任一边际 law。

## 4. 可观察失败时重启，得到定量混合界

一次尝试先运行准备区间。如果 $B$ 失败，在区间末端重启新尝试。如果 $B$ 成功，继续上述耦合直到第一次包络提议 $U$；即使该提议经 thinning 后只是 ghost event，也在此可观察时刻重启。这样所有实际重启都在 stopping time；若包络以后再无提议，则永不重启。

每次尝试永久成功的条件概率固定为 $p=\varepsilon e^{-C}>0$。$U$ 的有限部分满足

$$P(U>t)=\exp\left(-\int_0^t g(s)ds\right),\quad P(U=\infty)=e^{-C},$$
$$P(t<U<\infty)\le\int_t^\infty g(s)ds.$$

令 $F$ 为一次失败尝试的持续时间。对 $0<\eta\le\lambda_{\min}/2$，分部积分与上式给出

$$E[e^{\eta U};U<\infty]
\le1-e^{-C}+\sum_k\frac{A_k\eta}{\lambda_k(\lambda_k-\eta)}
\le1-e^{-C}+2\eta D.$$

从而

$$M(\eta):=E[e^{\eta F};\text{本尝试失败}]
\le e^{\eta\Delta}(1-p+2\varepsilon\eta D).$$

取具体正数

$$\eta=\min\left\{\frac{\lambda_{\min}}2,
\frac{p}{2(\Delta+2\varepsilon D)}\right\}.$$

此时 $\eta\Delta\le p/2<1/2$。用 $e^x\le(1-x)^{-1}$ 得

$$M(\eta)\le\frac{1-p+2\varepsilon\eta D}{1-\eta\Delta}
\le1-\frac p2.$$

令 $S$ 为最后一次永久成功尝试的准备结束时刻。它不必是 stopping time；证明只在有限失败结束时使用新噪声。逐次条件化并对失败次数求几何级数得

$$E e^{\eta S}\le\frac{p e^{\eta\Delta}}{1-M(\eta)}\le2e^{\eta\Delta}.$$

特别地，失败次数几乎处处有限，$S<\infty$。在 $S\le t/2$ 时，两侧记忆距离至多 $n e^{-\lambda_{\min}t/2}$；其余情形用直径上界和 Markov 不等式。因此对任意初始 law $\mu,\nu$，

$$W_{1,d}(\mu P_t,\nu P_t)\le
D_0\min\left\{1,\,2e^{\eta\Delta}e^{-\eta t/2}+e^{-\lambda_{\min}t/2}\right\}.$$

该式是一致遗忘上界，不是乘以初始 $W_1$ 的局部收缩公式。对两个不变 law 令 $t\to\infty$，得到唯一性；将一侧初态取为唯一不变 law，就得到从任意初态的上述收敛界。

## 5. 不能混淆的三个范围

**总变差不随之成立。** 单细胞取 $h=0$、初始 ready，模式沿确定流趋向 1。两组不同模式初值在任意有限时刻仍是不同的 Dirac law，总变差保持 1，虽然 $W_1$ 衰减到 0。因此不能把本结果升级为一般 TV 混合。

**真正无限长尾未由有限模式证明。** 当前正谱近似的最小 $\lambda$ 极小，$C,D$ 可很大，$p$ 和 $\eta$ 可远低于 F64 可表示的正数。原始卷积的 $C$ 涉及 $\sum_kw_k/\lambda_k^2$，比低通的 $\sum_kw_k/\lambda_k$ 更严苛。若无限谱极限使这些量发散，或 $\lambda_{\min}\downarrow0$，本显式率不会保持正的统一下界；不能交换无限记忆极限与长期极限。

**共同逆时钟仍是另一概率模型。** 若对完整联合过程施加与其初态和所有噪声联合独立的 inverse-half clock，条件化可把上式两个指数换为对应的 $r_{\eta/2}(t)$ 和 $r_{\lambda_{\min}/2}(t)$，并保留外侧直径截断。这只给单日期 law 的界，物理时间映射不因此变成可重启 Markov step。

本定理允许强反馈，但没有证明语言质量、NDU 改善、全模态学习或训练加速。小增益门仍能给出更有用的可计算速率与编辑偏移界；本节补上的是该门不适用时，有限正记忆网络是否仍有唯一长期 law。

## 6. 独立等待时间积分与实际正谱诊断

`tools/hcsn/memory_regeneration_20261229_r2/` 在执行前固定协议。首次 **130/130** 项通过，主体 17.2104 秒：18 组有限模式配置的独立首次包络到达积分、概率质量、失败周期指数矩、最后对齐时刻矩界、两组真实正谱 bank、无 TV 升级反例与非法输入拒绝。参考以 $z=e^{-\lambda_{\min}t}$ 变换直接积分首个非齐次 Poisson 到达密度，不用 Monte Carlo 把有限样本当作遍历性证明。

审阅常数接线时发现首次 raw 诊断先在 F64 中形成 $w_k/\lambda_k$。现已保留全部原件，并新增高精度原始比值转换；用原记录的 hex 权重、速率重算，**19/19** 个定向检查通过，耗时 0.0967 秒。原 18 组积分没有重跑。新检查直接确认同输入下 $C_{\rm raw}=D_{\rm lowpass}$，并以独立 160 位公式核对；原先 lowpass 常数完全保持。当前完整入口包含新转换，但没有把修改后的入口身份挂到原 130 项上。

取本协议的两细胞参数、总记忆影响界 2、$\Delta=1$、$\tau=1/2$，结果为：

| 实际 bank | 低通证明率 $\log_{10}\eta$ | raw 证明率 $\log_{10}\eta$ |
|---|---:|---:|
| 111 模式，核误差目标 $10^{-5}$ | 约 $-326972.5$ | 约 $-3.75636\times10^{16}$ |
| 151 模式，核误差目标 $10^{-6}$ | 约 $-2935250.5$ | 约 $-2.72816\times10^{19}$ |

这些是本再生构造给出的保守证明常数，**不是测得的真实混合时间或吞吐**。高精度结果保留正数和对数，不把 F64 下溢成 0 误读为数学速率为 0。在 $10^8$ 的诊断日期，报告的归一化距离界仍为 1；该值已除以直径 $D_0$，两细胞原度量下的上界为 $D_0=4$。这量化了“唯一长期 law 已证明”与“具有实用遗忘率”之间的距离。
