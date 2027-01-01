# NDU 与类 Merton 控制的时间尺度：一致性、误差传播和 HCSN 接线 V2

状态：ANALYTIC_DERIVATION_PENDING_INDEPENDENT_REVIEW。作者推导日期：2027-01-01（America/New_York）。本文没有新增科学运行；给出可逐式复核的解析结果和实现条件。原按事件工作的 M9、Gamma95、Natural100 与 ClockOrgan 源码和参数均保持其原身份。

## 1. 要解决的具体缺口

现有共同节点是
\[
H_1(v)=(1+\rho)v+\lambda\log\cosh v,\qquad
\Phi_\beta(X)=\mathbb E X-\beta(\sqrt{1+\operatorname{Var}X}-1).
\]
源绑定包括固定报告组合 V2（fd0a3914ebbfff2245973d1fde0b58619195e58d，独立复核 79d03d95f9bfaf25516b2e11dc902db000a6784e），以及原 Arithmetic 源 2c01e690377be3a1c3eb104b18a66fda74d09bd1。后者的 slope 为 \(1+\rho+\lambda\tanh v\)，和上述 log-cosh 节点一致。

一个按事件定义的 Bellman 递推可以严格求解其有限问题；把事件间隔的标签改成很小的物理时间，并不会自动得到同一偏好的连续时间问题。需要同时确定状态转移、效用聚合器、风险量、费用、停止和 reset 如何随步长变化。

Merton 的原始工作从财富预算与受控随机收益出发建立动态组合选择；Duffie–Epstein 发展连续时间递归效用及相应动态最优性刻画。这里采用这些结构关系，下面针对当前 \(\Phi_\beta,H_1\) 的缩放、界和误差递推由本文直接证明，不把经典论文的结论当作当前神经系统已经满足的前提。[1–3]

## 2. 不缩放节点会产生不同极限

取无随机性的常数终值 \(g<0\)、无费用、\(\lambda=0,\rho>0\)，期限 \(T=Nh\)。若每个新细分步仍使用同一个 \(H_1\)，则
\[
V^{(h)}_0=\frac{g}{(1+\rho)^N}\longrightarrow0\quad(h\downarrow0).
\]
正确按时间率缩放的线性节点是 \(H_h(v)=(1+h\rho)v\)，于是
\[
V^{(h)}_0=\frac{g}{(1+h\rho)^{T/h}}\longrightarrow e^{-\rho T}g.
\]
这是精确代数反例：即使完全没有模型误差、数值噪声或估计误差，固定事件节点也不能任意细分后声称保持同一连续时间目标。

同理，若每次调用有固定费用 \(k>0\)，把调用次数增加为 \(T/h\) 后仍支付 k，一般不能把它视为有限的每单位时间费用。固定启动费属于事件或脉冲成本；持续耗费率才按 \(h\,c\) 缩放。规划费用、重复读入、失败尝试和终止查询的真实事件次数仍各自记账。

## 3. 明确的缩放族和单步条件

取共同有界区间 \(I=[-L,0]\)，\(L>0\)，以及
\[
\beta\ge0,\quad\beta L\le1,\quad\lambda\ge0,\quad
f(v)=\rho v+\lambda\log\cosh v,\quad H_h(v)=v+h f(v).
\]
设 \(K=\max(\lambda-\rho,0)\)，步长满足 \(Kh<1\)（K=0 时无此限制）。在 I 上
\[
H_h'(v)=1+h[\rho+\lambda\tanh v]\ge1-Kh=:m_h>0.
\]
因此 \(H_h^{-1}\) 在 \(H_h(I)\) 上存在，并且 Lipschitz 常数至多 \(m_h^{-1}\)。

给定完整可观测状态 s、动作集合 \(A(s)\) 和同一客观转移核 \(P_h^a(s,\cdot)\)，令
\[
(\mathcal T_h u)(t,s)=H_h^{-1}\!\left[
\sup_{a\in A(s)}\{\Phi_{\beta,P_h^a(s,\cdot)}(u(t+h,S'))-h\,c(t,s,a)\}\right].
\]
动作不改变当前共同 \(H_h\)。为简明，可令动作集合有限；用紧集时须有使上确界可达到及下述界一致成立的连续性条件。

所有实际候选比较值、精确值和数值近似都必须处在其声明的 I 与 \(H_h(I)\) 中。本文把此域保持作为明确条件；可由另外证明的上下屏障、受控终止边界或模型专属界获得。未通过域条件就应保留准入失败。裁剪不能代替此证明，因为裁剪会改变目标。

这个条件族以 h=1 对应原共同节点，但并不追认原 M9 固定精度程序已经实现全部 \(H_h\)。它仍是需要单独版本化、验证和运行的新算子族。

## 4. 单调性与一步稳定性

对任意 I 值随机变量 X，写 \(\mu=\mathbb E X\)、\(s_X=\sqrt{1+\operatorname{Var}X}\)。沿有界方向 D 的导数为
\[
D\Phi_\beta(X)[D]=\mathbb E\!\left[
\left(1-\frac{\beta(X-\mu)}{s_X}\right)D\right].
\]
括号中的权重密度非负，且期望为 1，因为 \(|X-\mu|\le L\)、\(s_X\ge1\) 与 \(\beta L\le1\)。

对 X、Y 取线段 \(X_\tau=(1-\tau)X+\tau Y\)，线段仍在 I 内。若 \(X\le Y\)，积分上述导数给出 \(\Phi_\beta(X)\le\Phi_\beta(Y)\)。对一般 X、Y，同样得到
\[
|\Phi_\beta(X)-\Phi_\beta(Y)|\le\|X-Y\|_\infty.
\]
不需要把 \(X+\delta\) 延伸到声明盒以外。

同一动作下成本相消，取上确界仍不放大一致范数；再用逆节点的界，便有
\[
\|\mathcal T_h u-\mathcal T_h w\|_\infty\le m_h^{-1}\|u-w\|_\infty.
\]
因此本族具备显式的误差传播系数。该结论依赖共同客观核和相同动作域，不允许在比较 u、w 时更换反馈数据或重估成两个不同的核。

## 5. 扩散和强度型跳跃的局部一致性

设在动作 a 保持一个小步期间，状态具有空间生成元 \(\mathcal L^a\)。对足够光滑、I 值的测试函数 u，假定下列展开在被比较的 t、s、a 上一致成立：
\[
\mathbb E[u(t+h,S')]=u(t,s)+h(\partial_t+\mathcal L^a)u(t,s)+r_{1,h}^a,
\quad |r_{1,h}^a|\le C_1h^2,
\]
\[
\operatorname{Var}[u(t+h,S')]=h\,\Gamma^a u(t,s)+r_{2,h}^a,
\quad |r_{2,h}^a|\le C_2h^2,\quad
0\le\operatorname{Var}[u(t+h,S')]\le C_Qh.
\]
这里 \(\Gamma^a u=\mathcal L^a(u^2)-2u\mathcal L^a u\)。这些是需要实际转移族满足的假设；例如有界的二阶生成元作用和适当 Dynkin 展开可给出所需余项。本稿没有从任意 encoder 或神经轨迹推得它们。

若状态是扩散，\(\Gamma^a u=\|(\sigma^a)^\top\nabla u\|^2\)。若另有补偿跳跃核 \(\nu^a(s,dz)\)，并且所写积分有限，则
\[
\Gamma^a u=\|(\sigma^a)^\top\nabla u\|^2
+\int[u(t,s+\gamma^a(s,z))-u(t,s)]^2\,\nu^a(s,dz).
\]
补偿项在 \(\mathcal L(u^2)-2u\mathcal L u\) 中消掉线性部分，留下跳幅平方。确定性撞边 first-passage/reset 通常还需要边界条件，不能仅凭存在 reset 一词就擅自填入有限强度 Poisson 核。

对所有 \(v\ge0\)，精确恒等式给出
\[
0\le\frac v2-(\sqrt{1+v}-1)
=\frac{v^2}{2(\sqrt{1+v}+1)^2}\le\frac{v^2}{8}.
\]
所以
\[
\Phi_\beta(u(t+h,S'))=u+h[(\partial_t+\mathcal L^a)u-\tfrac\beta2\Gamma^a u]+R_h^a,
\]
且
\[
|R_h^a|\le(C_1+\tfrac{\beta C_2}{2}+\tfrac{\beta C_Q^2}{8})h^2=:C_0h^2.
\]
取上确界不会把一致余项界增大。于是节点残差满足
\[
\frac{H_h(u)-\sup_a\{\Phi_\beta(u(t+h,S'))-hc_a\}}{h}
=f(u)-\sup_a\{(\partial_t+\mathcal L^a)u-c_a-\tfrac\beta2\Gamma^a u\}+O(h).
\]
相应候选 HJB 方程为
\[
\boxed{\partial_tV+
\sup_{a\in A(s)}\{\mathcal L^aV-c(t,s,a)-f(V)-\tfrac\beta2\Gamma^aV\}=0,
\qquad V(T,s)=g(s).}
\]
这里 \(\beta/2\) 的系数来自原平方根风险项的精确二阶展开；它不是凭 Merton 类比指定的额外参数。

## 6. 已有光滑解条件下的全局时间误差

假设上式存在光滑解 V，满足 §3 的域保持和 §5 的一致展开；精确离散递推 \(U_N=g\)、\(U_k=\mathcal T_hU_{k+1}\)，\(N=T/h\) 为整数。令 \(e_k=\|U_k-V(t_k,\cdot)\|_\infty\)。由局部残差、逆节点界和 §4，
\[
e_k\le m_h^{-1}e_{k+1}+m_h^{-1}C_0h^2.
\]
若每步另有至多 \(\eta_h\) 的一致输出误差，由 \(m_h\le1\) 可用保守界
\[
e_0\le m_h^{-N}e_N+
(C_0h^2+\eta_h)\sum_{j=1}^N m_h^{-j}.
\]
因此当 K=0 且终端无误差时，
\[
e_0\le C_0Th+T\eta_h/h.
\]
当 K>0 时，
\[
e_0\le m_h^{-N}e_N+
\frac{C_0h^2+\eta_h}{Kh}(m_h^{-N}-1).
\]
这些是有限 h 的显式界。固定 T、h 趋零时，\(m_h^{-N}\to e^{KT}\)。仅依据上述最坏情形累计界统一保证收敛时，\(\eta_h=o(h)\) 是充分条件；保证一阶时间误差时，\(\eta_h=O(h^2)\) 是充分条件。它们不排除具有误差抵消等额外结构的近似在更弱局部精度条件下收敛。

该命题证明的是在所列光滑解和域条件下，具体离散族对该解的误差控制。它没有证明一般退化 HJB 的存在、唯一性、全局光滑性，也没有把神经网络近似误差视为零。若只知道黏性解，需要另给比较原则、稳定性和相应收敛论证。固定 P256 舍入界也不能不经累计就认作对任意 N 恒定的最终误差。

## 7. BSDE 的符号与扩散特例

固定一个合格 Markov 控制 a，令本节 V 解该固定策略 PDE，
\(Y_t=V(t,S_t)\)、\(Z_t=(\sigma^{a_t})^\top\nabla V(t,S_t)\)，
\(U_t(z)=V(t,S_{t-}+\gamma^{a_t}(S_{t-},z))-V(t,S_{t-})\)。
在满足 Itô 公式和相关积分条件时，所对应方程为
\[
dY_t=[f(Y_t)+c_t+\tfrac\beta2(\|Z_t\|^2+
\int|U_t(z)|^2\nu^{a_t}(S_{t-},dz))]dt
+Z_t\,dW_t+\int U_t(z)\,\widetilde N(dt,dz),
\quad Y_T=g(S_T).
\]
用常见 \(-dY_t=F\,dt-\cdots\) 记号，生成器 F 为上述方括号的负数。此处是固定策略 PDE/BSDE 的对应推导；一般受控二次 BSDE 的适定性、反馈策略取得和非 Markov 情况仍需各自条件。

对最优控制的纯扩散 HJB，令 \(f=0,c=0,\beta>0\)，再设 \(W=e^{-\beta V}\)。链式法则直接给出
\[
W_t+\inf_a\mathcal L^aW=0,\qquad W(T,s)=e^{-\beta g(s)}.
\]
若有一般 c、f，则方程成为
\[
W_t+\inf_a\{\mathcal L^aW+
\beta[c(t,s,a)+f(-\log W/\beta)]W\}=0.
\]
这说明扩散局部极限具有风险敏感控制的结构。在有限步长下，原平方根方差准则并不等于精确指数确定性等价；对于有限跳幅，指数变换的跳跃项还含完整指数非线性，不能据此声称已消去二次跳跃风险。

## 8. 全局目标、停止和 Merton 类比的准确位置

上述全局目标是沿同一滤过嵌套递推的效用。把一个起点的终端均值和终端方差直接整体最大化，是另一个预承诺问题；两者通常不能互换。最优动作必须对当时可用的信息可测。未来标签、未交付观察和事后挑选的最优头不能进入当前状态。

在神经生成系统中，可让动作 a 同时选择输出模态、候选报告组合、计算量、观察方式和停止，但每个选择都要进入同一个转移/费用合同。剩余算力或金钱预算可以作为状态坐标，其消耗进入受控漂移；终端质量和延迟成本需要事先给定的量纲与评价机制。金融资产可交易性的假设不能直接搬到互相不兼容的 token、图像和音频片段上。

若停止是立即取得声明收益 G(s)，则候选最优停止方程可写
\[
\max\{G(s)-V,\;\partial_tV+
\sup_a[\mathcal L^aV-c_a-f(V)-\tfrac\beta2\Gamma^aV]\}=0.
\]
但当前 ClockOrgan 的 STOP_QUERY_BOTH 会实际执行两个 core 查询并推进状态。它必须先经真实停止转移和费用形成 G；若该查询耗时不能忽略，还须建延迟/半 Markov 动作，不能直接当作免费即时停止。

在这套形式中，固定报告组合的凸子问题可以嵌入单个决策点。整个 encoder、HCSN 参数、受控核与 decoder 同时训练，一般仍是非凸受控学习问题。固定节点的全局差距不自动成为整个训练或推理过程的全局差距。

## 9. 当前 HCSN 与 HIA 的具体实施要求

原 ClockOrgan 源 d2abaebc56688a8695b4cabc3d2fe5634fb73208、Stem 源 8f8a92a1b9516e702660f2f103d491989348666c、codec 源 5ce8156988b1397700971007abecfa93975f8b19 已逐字读取。每个原事件都运行 fast 和 slow 两核；terminal query 也运行两核。Stem 的 elapsed 作用于 theta-memory 和物理时间，core 的 boundary/ready 使用输入相关的内部 dt。把 elapsed 改小并不同时把所有神经动力学改成同一个小步生成元。

因此有两条可实际验证的路线：

1. 继续原离散事件目标：保留原 M9/H1、unit 事件、固定调用成本，完成当前七历史的 CONTINUE_BOTH_UNIT/STOP_QUERY_BOTH 全策略求解与实际 owner 接线。该路线的成功不需要假装已经有连续时间极限。
2. 增加明确的新时间缩放版本：同时定义 \(P_h^a,H_h,hc\)、外部观察时钟、内部 core 流和 reset/边界条件。先在具有明确生成元的小模型上核 §5 的余项和 §6 的累计界，再移入 HCSN；保持旧版本结果及两种目标的区别。

HIA 可实现和优化有明确语义的状态推进、整数时钟/预算、向量算术、区间核及 owner 协议。它不能提供未知的客观反馈律或把未经验证的代理奖励变成真实效用。采用 HIA 后仍须证明对应机器实现保持同一 \(P_h^a\)、节点、成本及可用信息合同，并测量全调用链的速度、内存与耗费。

初始 encoder 输出可作为状态的一部分。完整受控状态还须容纳 cell 动态、当前信念、已经发布的各模态前缀、同步/延迟、剩余资源、未完成操作及其 owner。仅把初始输入压成一个向量，并不证明该向量对所有后续任务充分或 Markov。

## 10. 可复核交付与剩余义务

本文已给出：固定节点任意细分的精确反例；正确缩放族；单调性与一步 Lipschitz 界；扩散及强度跳跃的局部残差；给定光滑解时的显式全局时间误差；带正确符号的固定策略 BSDE；纯扩散指数变换；与真实 HCSN 两种时钟的逐项接线条件。

待实现/验证仍包括：新缩放算子的精确源；真实受控核和 Markov 状态；盒不变性；一般解的适定性；自然多模态反馈与校准；实际物理费用；机器算术余项和跨步累计；最新 HCSN 全链实际性能。本稿尚未独立复核，以上待验证事项没有因解析推导而写成已闭合。

## 原始文献

[1] Robert C. Merton (1969), “Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case”, The Review of Economics and Statistics 51(3), 247–257. [原论文扫描件](https://r.jordan.im/download/investing/merton1969.pdf)。

[2] Darrell Duffie and Larry G. Epstein (1992), “Stochastic Differential Utility”, Econometrica 60(2), 353–394. [作者提供的已发表论文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。

[3] Darrell Duffie and Pierre-Louis Lions (1992), “PDE Solutions of Stochastic Differential Utility”, Journal of Mathematical Economics 21, 577–606. [作者提供的已发表论文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffielions1992.pdf)。

版本说明：V2 仅修正第 6 节对局部误差阶数的充分性措辞，保留所有公式。原 V1 blob a25088ae20c3ccf94296eee13ee3fadc3acfc1ce 保留。独立审阅指出恒等递推、偶数步数及交替局部扰动可发生误差抵消，因此该最坏累计界不能给出所有算法的必要局部精度条件。
