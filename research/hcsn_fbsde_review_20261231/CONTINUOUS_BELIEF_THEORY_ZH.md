# HCSN 连续观测、速率费用与停止控制：模型、验证及 FBSDE 重构边界

## 定位与已有工作的关系

本文件为 HCSN 增加一个可复现的连续二元观测控制基线：观察速度、物理等待时间、线性观察费用与二次速率费用共同进入目标。它是一个明确模型的半解析解；终止阈值仍需单调一维求根。最优速率确定后，belief 扩散与价值 BSDE 解耦，因此本构造不证明一般 fully coupled FBSDE 的能力优势。

其连续二元假设检验背景属于经典顺序统计。Ekström–Vaicenavicius（2015）研究了 Brownian drift 的 Bayesian sequential testing 及更一般先验。更直接的先行研究是 Campbell、Gaitsgori、Groenewald（2025）预印本 *A Sequential Testing Problem with Signal Control*，其摘要明确给出相关费用函数取得极小值时的常数最优控制，并讨论不取得时无最优控制而仍有显式价值的情形。因此，本工作的贡献定位为 HCSN 的明确合同、独立实现与数值验证，而不认领该问题类别、常数速率结论或时间变换思想的理论原创性；下面仍独立证明所用有界二次费用特例。

仓内应复用以下已有结果，避免重复另立“完成项”：

- `research/hcsn_binary_stopping_field_20261231/THEORY_ZH.md` 已在静态二元、已知观察准确率、正成本、条件 IID 的离散模型中证明全格 Bellman 最优性。相同信息、成本与动作域中，改用 FBSDE 不可能严格超过已取得的最优值。
- R17 `state_clock_transform_20261231_r17/JOINT_TRANSFORM_ZH.md` 已处理操作时间 Brownian 首达、指数状态时钟、物理不应期及 reset 的联合变换。
- R18 `stateful_resolvent_20261231_r18/STATEFUL_RESOLVENT_ZH.md` 已将活动状态及不应期年龄构成完整状态，给出正 Green 核和物理时间传播入口。

本模型的状态是一个隐藏二元变量的后验概率；R17/R18 的状态是活动距离及不应期年龄。二者不是同一过程的改名。此处可控速率改变信息到达速度，同时必须支付物理费用；没有由 R17/R18 的状态时钟自动获得新的信息或语义能力。

## 1. 模型与准入域

令隐藏状态 H∈{−1,+1} 在本轮任务内不变，先验
\(p=\Pr(H=+1)\in[0,1]\)。真实观测满足

\[
dO_t=\mu H\sqrt{u_t}\,dt+\sigma\,dW_t,
\qquad 0\le u_{\min}\le u_t\le u_{\max}<\infty.
\]

其中 \(\mu\ge0,\sigma>0,u_{\max}>0\)。控制适应已经获得的观察信息，可使用与 H、W 独立的随机性；它不能访问隐藏标签或未来观测。终止时选择后验更可能的标签，正确奖励 1、错误奖励 0。

物理时间的运行费用为

\[
\ell(u)=\eta+cu+\frac r2u^2,
\qquad c\ge0,\quad\eta>0,\quad r>0.
\]

固定同一个 observation law、成本与速率区间，优化

\[
V(p)=\sup_{u,\tau}\mathbb E_p\left[
G(\pi_\tau)-\int_0^\tau\ell(u_t)\,dt\right],
\quad G(p)=\max(p,1-p),
\quad\pi_t=\Pr(H=+1\mid\mathcal F_t^O).
\]

准入停止规则具有有限期望时间；由于费用下界为 η，有限总期望费用也蕴含这一点。允许立即停止，故终止后的 rate=0 不受继续观察时的正下界约束。本版没有固定截止时间、折扣、隐藏状态跳变、相关额外传感器或跨 cell 共享预算。

若 μ=0，观察与 H 无关，任何等待都损失正费用，故立即停止、V=G。代码支持这一精确退化。σ=0、η=0、r=0 的情况具有不同取得问题，本版显式拒绝。

## 2. 后验动力学

当 μ>0，定义 k=2μ/σ。观察创新

\[
dI_t=\frac{dO_t-\mu\sqrt{u_t}(2\pi_t-1)dt}{\sigma}
\]

在观察滤过下是 Brownian motion，Bayes 更新给出

\[
\boxed{d\pi_t=k\sqrt{u_t}\,\pi_t(1-\pi_t)dI_t.}
\]

固定有限速率界使过滤与局部随机积分满足所需的可积条件。π 是有界鞅，0、1 是确定状态。其生成元为

\[
\mathcal L^u f(p)=\tfrac12 k^2u\,p^2(1-p)^2 f''(p).
\]

注意：posterior 的充分性依赖这里给定的观测律。任意 encoder 的输出不是自动校准的 π。

## 3. 最优速率与单位信息费用

对 u>0，单位操作时间的费用为

\[
\ell(u)/u=c+\eta/u+ru/2.
\]

它严格凸于正速率，唯一无约束极小点为 \(u_0=\sqrt{2\eta/r}\)。在声明的区间内

\[
\boxed{u_* =\min(u_{\max},\max(u_{\min},u_0)),\qquad
C=\ell(u_*)/u_*.}
\]

由于 η>0，u_* 严格为正。若未触及速率界，\(C=c+\sqrt{2\eta r}\)。始终有

\[
\ell(u)-Cu\ge0,\qquad u\in[u_{\min},u_{\max}],
\]

其中 u=0 时左边为 η。无约束极小点在区间内时，差恰为

\[
\ell(u)-Cu=\frac r2(u-u_*)^2.
\]

若受上界 U 限制，U<u0，则该差为
\((U-u)(\eta/U-ru/2)\ge0\)。下界受限同样由单位信息费用的最小性质保证非负。投影到声明的速率区间是该约束问题的优化解，不是数值失败后的夹紧。

## 4. 半解析停止场

定义

\[
h(p)=(2p-1)\log\frac p{1-p},\qquad
\alpha=\frac{2C}{k^2}.
\]

直接求导得

\[
h'(p)=2\log\frac p{1-p}-\frac1p+\frac1{1-p},
\qquad h''(p)=\frac1{p^2(1-p)^2}.
\]

h 关于 1/2 对称，h(1/2)=h'(1/2)=0，h''>0。因为 h' 在 (1/2,1) 从 0 严格递增至无穷，存在唯一 b∈(1/2,1) 满足

\[
\boxed{\alpha h'(b)=1.}
\]

取 a=1−b，定义

\[
\boxed{
V(p)=\begin{cases}
G(p),&p\notin(a,b),\\
b+\alpha[h(p)-h(b)],&p\in(a,b).
\end{cases}}
\]

V 在 a、b 连续且一阶导数匹配 ±1。在继续区域 V''>0、|V'|<1；从边界向内积分得到 V>G。故继续区内 G≤V≤b<1，停止区 V=G≤1。

数值实现以 z=logit(b) 求根。此时
\(h'(b)=2[z+\sinh z]\)，方程为
\(2\alpha[z+\sinh z]=1\)。这一计算仍是数值标量求根；“半解析”不能改写成完全无数值求解的闭式。

## 5. 对所有适应控制和停止时刻的验证

在继续区域，代入 V'' 得

\[
\mathcal L^uV-\ell(u)=Cu-\ell(u)\le0,
\]

等号由 u=u_* 取得。在停止区域，V 为线性函数，\(\mathcal L^uV-\ell(u)=-\ell(u)<0\)。于是

\[
\max\{G-V,\sup_u[\mathcal L^uV-\ell(u)]\}=0.
\]

V 是 C¹、分段 C²，导数匹配消除了边界局部时项；其二阶导数在闭继续区间有界。π 的扩散系数和 V' 有界，有限 Eτ 保证停后随机积分可取零期望。先对有限停时应用广义 Itô 公式，再利用有界 V 和有限期望费用取极限，得到任意准入策略

\[
\mathbb E[G(\pi_\tau)-\int_0^\tau\ell(u_t)dt]\le V(p).
\]

对常速率 u_* 以及首次退出 (a,b) 的 τ_*，退出前生成元等式成立，退出点 V=G。下一节给出有限 Eτ_*，因此该策略取得 V。结论覆盖所有适应的速率控制与停止规则，不仅是常速率族的比较。

还可以记录精确的损失分解

\[
V(p)-J(u,\tau)=
\mathbb E[V(\pi_\tau)-G(\pi_\tau)]
+\mathbb E\int_0^\tau[\ell(u_t)-\mathcal L^{u_t}V(\pi_t)]dt.
\]

第一项是过早停止的价值损失；继续区内第二项为速率费用损失，离开继续区后等待还会支付额外正费用。

## 6. 物理时间、信息量与费用分别记账

对 p∈(a,b)，最优策略的剩余物理时间为

\[
\boxed{T(p)=\frac{2[h(b)-h(p)]}{k^2u_*}.}
\]

它满足 \(\mathcal L^{u_*}T=-1\)、T(a)=T(b)=0、T≥0。对 τ_*∧n 用停止公式，非负 T 先给出 E(τ_*∧n)≤T(p)，故 Eτ_*<∞，再取极限得等式。这个顺序避免先假定首达时间可积。

终端正确率恒为 b，因为两个退出端点的最大后验都等于 b。分别有

\[
\mathbb E\int_0^{\tau_*}u_*dt=u_*T(p),\quad
C_{\rm time}=\eta T(p),\quad
C_{\rm linear}=cu_*T(p),\quad
C_{\rm quadratic}=\tfrac r2u_*^2T(p).
\]

成功率减去三项费用等于 V。∫u dt 是模型中的信息操作时间，并非未经设备标定的 Joule；二次费用也不能直接当作手机实测功耗。

## 7. BSDE 读出与 fully coupled 的区别

在最优停止前设 Y_t=V(π_t)，
\(Z_t=k\sqrt{u_*}\pi_t(1-\pi_t)V'(\pi_t)\)。则

\[
dY_t=\ell(u_*)dt+Z_tdI_t,\qquad
Y_{\tau_*}=G(\pi_{\tau_*}),
\]

或等价地

\[
Y_t=G(\pi_{\tau_*})-\int_t^{\tau_*}\ell(u_*)ds
-\int_t^{\tau_*}Z_sdI_s.
\]

这是价值过程的停止 BSDE。最优速率已经确定，π 的前向系数不依赖 Y、Z，所以不能把该结果当作一般全耦合 FBSDE 的证明。

另一个常见 FBSDE 来自 Hamiltonian 最大值原理，其中 Y=∇V 是伴随量而非 V 本身。HCSN 接口必须区分 `value`、`value_derivative` 和 `bsde_z`；向 NDU 价值通道直接写入 LQ costate 会改变语义。

## 8. 何时才出现值得单独研究的耦合

本模型可以直接验证观察速率和停止费用的控制效果。以下扩展会破坏本次的简单分离，需重新建模：

- 有限物理截止时间：速率影响在截止前能取得多少信息，阈值通常依赖剩余时间。
- 隐藏状态随物理时间跳变：posterior 会出现额外漂移，信息时间变换同时改变隐藏状态时钟。
- 多 cell 共享带宽、功率或总速率：最优分配依赖整个联合价值及预算乘子。
- 多源相关观测：独立 posterior 或重复证据累加不能保持正确过滤。
- reset 与物理不应期：必须带入 R18 的年龄/活动状态，不能把固定物理等待随 u 一并压缩。

例如共享约束 \(\sum_i u_i\le U\) 下，若联合问题的 Hamiltonian 中信息系数为
\(a_i=\tfrac12 k_i^2p_i^2(1-p_i)^2\partial_{ii}V\)，内点分配满足
\(u_i=[(a_i-c_i-\lambda)/r_i]\) 并投影到各速率区间，λ 由预算确定。这里的联合 V 本身未知，不能用本文件的单 cell 公式假装闭合。控制、过滤、状态通信和联合目标的这部分耦合才是后续 FBSDE/动态规划比较的具体对象。

## 9. 重构的两个必要反例

**Lipschitz 不保证任意长时全耦合可解。** 考虑
\(dX_t=Y_tdt+\sigma dW_t\)，\(dY_t=Z_tdW_t\)，X0=x，YT=XT。在平方可积解域内，Y 为鞅，故 EYT=EY0，EXT=x+TEY0。T=1 且 x≠0 时二者矛盾。所有系数均全局 Lipschitz，σ 可以严格正。这说明加入正反馈耦合后还须验证时间范围、单调性或解耦场的正则性。

**求解器不增加缺失的信息。** 若两个隐藏状态在输入表示与可访问观察上完全同分布，而所需动作不同，则任何只依赖该表示的策略具有相同条件动作分布。换成 FBSDE 不能凭空区分它们。必须增加可观察信息、改进状态表示，或者明确改变任务。对一个已取得最优值的固定停止模型，同合同中的严格价值改善同样不可能。

## 10. 数值接口、验收及退化项

`Parameters` 接受 μ≥0、σ>0、c≥0、η>0、r>0、0≤u_min≤u_max<∞、u_max>0；拒绝 bool、NaN、无穷与非法范围。`BeliefPlan.solve` 返回速率、阈值、有效信息费用和阈值残差；`evaluate` 返回动作、值、成功率、物理时间、信息量及三项费用。

数值系数溢出/下溢、阈值不能严格表示为 (1/2,1) 内的浮点数、实际阈值残差超标时均拒绝。实现没有把失败阈值夹紧后继续声称精确解。输出标记为 binary64 research，边界附近的舍入判定没有继承旧有理头或 HIA 的资格。

独立验收先固定 `CONTROLLED_BELIEF_PROTOCOL.json`，再用 `qualify.py` 执行。参考模型在 belief 网格上使用 CTMC 生成元
\(\lambda_i(u)=k^2u p_i^2(1-p_i)^2/(2\Delta p^2)\)，对速率费用比做独立数值最小化，然后用策略改进求解停止 Bellman 方程。它不使用候选的 h 函数、阈值或值函数。另解吸收概率、终端奖励和占据时间线性系统，以成功率减费用复核值。

四层网格、上/下速率界、固定速率、零线性费用、强弱信号、无信息端点，以及非法/不可表示参数拒绝均在协议中预定。固定速率比较也给每条基线自己的最优停止阈值。运行结果、源码与协议运行前后摘要单独保存。有限网格吻合不是整个连续域的严格浮点误差界。

η=0 时最小单位信息成本可能要求 u↓0、物理时间发散；r=0 且无上界时可能要求 u↑∞；σ=0 对应无噪声信息获取。这些是模型/取得问题变化，本版不沿用当前结果。μ=0 的立即停止是单独处理的确切边界。

## 一手参考资料

1. Ma, Protter, Yong (1994), *Solving forward-backward stochastic differential equations explicitly—a four step scheme*, PTRF 98, 339–359. [作者公开刊出稿](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MPY-PTRF93publised.pdf)。该方法通过准线性 PDE 构造解耦关系；“explicitly”不等于所有模型都具有初等闭式。
2. Peng, Wu (1999), *Fully Coupled Forward-Backward Stochastic Differential Equations and Applications to Optimal Control*, SIAM J. Control Optim. [DOI](https://doi.org/10.1137/S0363012996313549)。长时存在唯一性有结构假设，不能仅由“耦合”推出。
3. Ma, Wu, Zhang, Zhang (2015), *On Well-Posedness of Forward–Backward SDEs—A Unified Approach*, Ann. Appl. Probab. 25, 2168–2214. [作者公开刊出稿](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MWZZ-AAP-published.pdf)。解耦场正则性与特征 Riccati 型方程相关。
4. Kharroubi, Ma, Pham, Zhang (2010), *Backward SDEs with constrained jumps and quasi-variational inequalities*, Ann. Probab. 38, 794–840. [作者公开刊出稿](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/KMHZ-AAP-2010.pdf)。有控制 reset 的非局部价值匹配自然涉及 impulse control/QVI，不能省掉跳跃项。
5. Sun, Xiong (2023), *Stochastic Linear-Quadratic Optimal Control with Partial Observation*, SIAM J. Control Optim. 61, 1231–1247. [DOI](https://doi.org/10.1137/21M146586X)。控制影响观察滤过时，完全观测推导不能直接照搬。
6. Park, Tu (NeurIPS 2025), *Integration Matters for Learning PDEs with Backward SDEs*. [正式论文页](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4aab410455f9aab47c4e312dd855ee3a-Abstract-Conference.html)。论文研究特定一步自一致 BSDE 损失中的离散化偏差；不应把其结论扩展为所有 EM-SDE 模拟都无效。
7. Ekström, Vaicenavicius (2015), *Bayesian sequential testing of the drift of a Brownian motion*, ESAIM: Probability and Statistics 19, 626–648. [正式论文页](https://www.numdam.org/articles/10.1051/ps/2015012/)。本文件以其经典问题类别为背景，不将二元静态后验停止认领为新类别。
8. Campbell, Gaitsgori, Groenewald (2025), *A Sequential Testing Problem with Signal Control*, [arXiv:2509.18209v1](https://arxiv.org/abs/2509.18209v1)，2025 年 9 月 21 日预印本。仅用于直接先行研究归属，不替代本文件的特例证明，也不声称其已同行评审刊出。此前的 [Columbia 2025 年 4 月 18 日官方活动页](https://www.math.columbia.edu/~ggaitsgori/os_spring25.html) 可作为更早公开研究方向的补充记录。
