# 有限记忆强反馈再生证明的独立审阅

审阅方式：只读完整 `MEMORY_REGENERATION_ZH.md`，独立复核耦合、等待时间矩和极限步骤；没有重新运行已有科学资格。结论：在有限模式、严格正模式速率和恢复率、全状态域有界 hazard，以及相同离散状态下有限记忆 Lipschitz 常数的前提下，未发现定理中的数学错误。该证明确实补足小增益门不适用时的有限维唯一不变 law 与定量 Wasserstein 遗忘。

审阅正文 SHA256：`f192b913d592b15d281377bcf139c7bdf33830adc7886339301b29e4553caf35`。

## 1. 准备事件与正确边际

共同率 $H_i$ 发放提议与共同率 $\rho_i$ 恢复提议加上独立均匀标记，分别保留两边正确跳率。整个 $\Delta$ 区间无发放提议、各细胞前 $\tau$ 内有恢复提议的事件，与初态无关，概率

$$\varepsilon=e^{-\Delta\sum_iH_i}\prod_i(1-e^{-\rho_i\tau})$$

正确。在事件上，两份离散状态从 $\tau$ 起完全一致，但连续记忆只保证 $|Q_{ik}(\Delta)-\widetilde Q_{ik}(\Delta)|\le e^{-\lambda_k(\Delta-\tau)}$。正文没有把这一步误当作连续状态已经出现共同原子。

其后共同发放强度取双方实际强度的最小者，剩余差额通过独立包络提议 thinning。只要尚无包络提议，两侧离散路径相同；因此相同 $R$ 下的记忆 Lipschitz 假设已足够，不需要限制离散反馈强度。共同与差额强度相加恰为每份原强度，故边际 law 正确。

## 2. 包络与重启的可适应性

没有离散分歧期间，各模式差按 $e^{-\lambda_kt}$ 衰减，故

$$g(t)=\sum_k A_ke^{-\lambda_kt},\quad
A_k=\Bigl(\sum_{i,j}L_{ij}\Bigr)b_ke^{-\lambda_k(\Delta-\tau)}$$

是有效的确定总提议包络。有限正模式保证 $C=\sum A_k/\lambda_k$、$D=\sum A_k/\lambda_k^2$ 都有限，且无任何未来包络提议的概率为 $e^{-C}$。

正文在第一次包络提议到来时立即重启，即便 thinning 未导致真实跳转。这个 ghost-restart 选择是关键：首次提议时间 $U$ 具有不依赖当前记忆细节的确定包络 law；所有实际重启都是扩大驱动过滤下的 stopping time。准备失败时在 $\Delta$ 重启也可观察。无需提前判断“未来永不再有提议”。

在有限 stopping time 切换到新的共同驱动，保持每份过程的原生成元。包络首次到达后可能刚刚发生真实离散分歧，但随即进入新的准备阶段；此后不再沿用要求离散状态一致的旧包络。

## 3. 失败周期指数矩常数

首次包络到达的有限部分满足

$$P(t<U<\infty)\le\int_t^\infty g(s)ds.$$

由尾积分恒等式，对 $0<\eta\le\lambda_{\min}/2$，

$$E[e^{\eta U};U<\infty]
\le1-e^{-C}+\sum_k\frac{A_k\eta}{\lambda_k(\lambda_k-\eta)}
\le1-e^{-C}+2\eta D.$$

一次永久成功概率是 $p=\varepsilon e^{-C}$。一次失败包括准备失败，或准备成功后包络出现，因此

$$M(\eta)\le e^{\eta\Delta}(1-p+2\varepsilon\eta D).$$

取正文的 $\eta\le p/[2(\Delta+2\varepsilon D)]$，则 $\eta\Delta<1/2$。应用 $e^x\le1/(1-x)$ 后，要证明 $M\le1-p/2$，只需

$$\eta\{2\varepsilon D+\Delta(1-p/2)\}\le p/2,$$

该式由所选更严格分母立即成立。因此正文没有遗漏 epsilon、准备时长或额外的 $p$ 因子。

## 4. 最后成功时刻不是 stopping time，几何矩展开仍合法

令第 $j$ 次被实际启动的尝试起点为 $T_j$；在之前均失败的事件上，$T_j$ 是 stopping time。新驱动使该次尝试的条件成功概率固定为 $p$，失败持续时间的条件指数矩有统一上界 $M(\eta)$。所以

$$E[e^{\eta T_j};\ T_j\text{被启动}]\le M(\eta)^j.$$

逐次条件化“本次永久成功”事件后，得到

$$E e^{\eta S}\le
p e^{\eta\Delta}\sum_{j\ge0}M(\eta)^j
\le2e^{\eta\Delta}.$$

这里是在有限失败结束的 stopping time 使用新噪声，而不是对最后成功时刻 $S$ 使用强 Markov 性。失败次数几乎处处有限来自统一成功概率 $p>0$；每个失败周期在失败条件下时长有限。因而 $S<\infty$ 几乎处处，非 stopping-time 的选择没有使论证失效。

## 5. Wasserstein、raw 和无限谱范围

$S\le t/2$ 时，两边 ready 完全相同，记忆距离至多 $n e^{-\lambda_{\min}t/2}$；其余事件使用直径 $D_0=2n$ 与上述指数矩。正文使用 $D_0$ 乘两个指数和的界略宽但有效，并正确保留直径截断。这是均匀遗忘界，不是乘初始距离的局部收缩式。

紧状态空间上的 Feller 性给不变 law；两个不变 law 之间的此 Wasserstein 界趋于零，得到唯一性。固定正权重与有限维度保证采用的距离产生正确的紧状态拓扑。

总变差反例正确：无发放、初始 ready、不同连续记忆初值给两个有限时间始终不同的 Dirac law，TV 不降而 Wasserstein 距离下降。正文没有将结论升级为一般 TV 混合。

raw 变换 $Q_{ik}=\lambda_kq_{ik}$、$b_k=w_k/\lambda_k$ 正确；必须在扩大的真实 $Y$ 域检查 hazard 界。它使 $C_{\rm raw}=D_{\rm lowpass}$（相同其余输入），说明原始卷积更严苛，不能移交低通常数。真正无限谱可能失去正 $\lambda_{\min}$、有限 $C,D$ 和紧盒条件，本证明没有提供统一正速率或允许交换无限记忆与长期极限。

共同独立 inverse-half clock 下，对操作时间耦合界条件化，并利用 Wasserstein 对混合的凸性，可以把两个指数替换为相应 erfcx 核并保留外侧截断。它仍是单日期界，不构造可重启的物理日期 Markov step。

本次审阅不把保守证明常数当成真实混合时间、任务性能或训练吞吐。原有 130 项和 raw 转换 19 项资格没有由本代理重跑。
