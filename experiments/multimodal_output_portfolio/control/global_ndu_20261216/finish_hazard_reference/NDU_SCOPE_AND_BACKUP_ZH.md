# 原 NDU、entropic 训练特例与一般递归接口

本文是与自然 FINISH 策略训练配套的范围核查。已直接读取下列固定源码中的定义、算法合同和所述关键段落；没有重新证明整篇 ECTA 的全部定理，没有重跑上游研究，也没有修改上游 NDU 仓库。

## 1. 实际源定义及已实现范围

| 固定来源 | 本次实际核对的内容 |
| --- | --- |
| NDU ECTA，ref aa545e6186cf90dca7ad9caa807079ec60ab26d5，ECTA.tex blob b2a81d10ac2039d082c551361aca3b33cdc4995f | NDU definition、eq:bellman_discrete、Assumptions 1–3、原 Lipschitz driver 的存在/离散条件 |
| NDU-RL SEMANTICS，ref a9bb347c1f957faebfce0bca1f161de121d80f28，blob 24cd0773e2d4c1730cda38085bbf8d4c5a7edcf0 | 完整 reward/payment/duration joint atom、条件 CE 与动作混合次序、共享 actor/费用合同 |
| Hepta NDU_FBSDE_SPEC，ref 215ae819345d0211b512edcbfbe59a03176ee4b8，blob d7ecc62df03eb1cf9456787b5cc7d916c414b258 | 更宽 \(f(P,\ldots,U,Z)\) 工程接口、条件矩 \(Z\Sigma=B\)、Euler 方案及非声明项 |
| 当前 TECHNICAL_NOTE_ZH.md，blob 89bd6b4be8e16df0b2fb258d77e54da612aa2a75 | 第3节三个离散算子及一致性；第17节明确的加性 entropic 子类和完整轨迹训练 |
| 既有上游审计，blob 8e183ed5b26429fd2c40b404548f1764668bba29 | 与本次直接读取的源定义相互核对；上游报告不当成本次实验 |

原 ECTA 将 formation control 记为 \(\vartheta\)，内部状态和效用定义为

\[
du_t=h_{\vartheta_t}(u_{t-},c_t)\,dt+
\sigma^h_{\vartheta_t}(u_{t-},c_t)\,d\mathcal Z_t,\qquad
V_t^\vartheta=E_t\!\left[\zeta+\int_t^T
g_{\vartheta_s}(c_s,u_s,V_s^\vartheta)\,ds\right],
\tag{1}
\]

并对 admissible \(\vartheta\) 取条件本质上确界。\(g=f-\lambda\mathcal L\) 是同一 cardinal 单位的净效用流；\(\xi=\phi(c_0)\) 是其允许的初始状态形式。原存在条件包含 driver 对 continuation 的统一 Lipschitz 性和积分条件；特定 Markov/HJB 与离散收敛结论还使用紧动作、平滑终值、常数可逆扩散等各自条件。

因此，“encoder 形成初值”与原状态建模方向相容，但不证明 encoder 充分，不自动给强椭圆性、全局网络优化或有限资源训练保证。Hepta reset、deterministic budget、离散 STOP 也不能无检查套其光滑非退化特例。

当前 TECHNICAL_NOTE 已明确区分 \(E[\Psi(V)]\)、\(\Psi(EV)\) 与 conditional CE，并把轨迹展平限定在第17节的加性 entropic profile；本次核对没有发现这些已读段落把根 CE 验收宣称为所有一般 NDU 的实现。后续训练/API 必须继续保留这个区别。

## 2. 动作风险的位置会改变随机策略目标

上游 NDU-RL 的完整联合原子是

\[
X=e^{-\rho t_R}R-e^{-\rho t_C}C+
e^{-\rho\Delta}V(s'),\quad
Q_a=\mathrm{CE}_\eta(X\mid h,a),\quad
V(h)=\sum_a\pi(a\mid h)Q_a.
\tag{2}
\]

reward、cost、时点和 successor 的相关性保留；动作随机化位于每个动作的 CE 外部。当前 FINISH 根 profile 则把随机动作与环境结果共同置于风险评价内：

\[
V_{\rm joint}=-\eta^{-1}\log\sum_a\pi_a e^{-\eta Q_a}
\ \le\ \sum_a\pi_aQ_a,\quad \eta>0.
\tag{3}
\]

不等式来自指数凸性。两确定回报 \(0,1\)、\(\pi=(1/2,1/2)\)、\(\eta=\log4\) 时，左侧为 \(\log(8/5)/\log4\)，右侧为 \(1/2\)，严格不同。这是解析范围例，不是新运行。

若允许所有 deterministic actions、没有熵奖励/随机化或共享参数限制，单个状态的两种最大化都可选最大 \(Q_a\) 的纯动作。受限 stochastic policy、bounded logits、共享参数或 entropy 项一般不具有相同梯度/排序。不能由纯动作 Bellman 最大值一致推论两个神经 actor 训练可互换。

自然实验必须在 immutable objective 中选定式(2)还是 action-inclusive 的式(3)及其动态版本。当前 hazard 模块属于后者；不能在报告中把它直接叫作已经实现上游 NDU-JAC 的全部随机 actor 合同。

## 3. 根 entropic CE 的精确连接及限制

固定 \(\eta>0\)，对声明的有界完整回报 \(T\)，定义
\(\bar V_t=E_t[-e^{-\eta T}]\)。这是增广累计 reward/费用状态后的线性条件期望评价，终端效用固定为 \(-e^{-\eta T}\)。根 CE 是
\(-\eta^{-1}\log(-\bar V_0)\)，是 \(\bar V_0<0\) 上的严格递增读出。它保持该固定根问题的策略排序，但不把原 cardinal continuation \(V\) 或一般 nonlinear \(g\) 变成同一个对象；跨 prompt 平均前后施加读出通常也不交换。

在标准 Brownian 完整表示、固定风险、适应的加性流 \(r_t\) 和终值 \(G\) 下，若未来总回报有统一界，

\[
Y_t=-\eta^{-1}\log E_t
e^{-\eta(\int_t^T r_sds+G)}
\]

由 Itô 公式满足

\[
dY_t=-\bigl(r_t-\tfrac{\eta}{2}\|Z_t\|^2\bigr)dt+Z_t\,dW_t.
\tag{4}
\]

符号对应最大化 reward 的风险厌恶 CE。若 \(d\langle M\rangle_t=C_tdt\)，二次项为 \(Z_tC_tZ_t^\top\)。这里的存在性可直接由有界正指数条件期望及 martingale representation 构造；一般 quadratic-\(Z\) BSDE、无界终值或不完整 filtration 需自己的可积/BMO、比较和表示条件，不能套原只对 \(g(y)\) 的 Lipschitz 定理。跳跃或独立信息还需要相应完整 martingale/跳跃补偿项，不能只写 Brownian 二次式。

Hepta FBSDE spec 接受 \(f(\ldots,U,Z)\) 的更宽工程合同，不表示每个这样的 generator 都已求解或验证。MUNI 的 ODE 加初始随机噪声也不是 Hepta Brownian reset sampler；式(4)解释风险算子的数学联系，不为其神经转移机制提供新的执行证明。

离散情况下，只对已经声明的
\(V_k=\mathrm{CE}_{\eta_k}(R_k+\beta_kV_{k+1}\mid\mathcal F_k)\)，在奖励适应性等 tower 条件下、\(\eta_{k+1}=\beta_k\eta_k\)，才可展平到根 discounted 总回报。自然 FINISH 当前建议 \(\beta=1\)、固定费用与 terminal quality，属于这条已证明子类；一般非线性 aggregator 或任意风险日程不能 root-only 代替递归求值。

## 4. 一般离散 NDU 的可实施 backward/VJP 合同

给定充分历史或显式近似状态 \(h\)，transition joint kernel \(K_a(d\xi\mid h)\)，固定终端外部质量 \(G\)。先声明 action risk 混合和每个 action 的 backup \(Q_k^a=\mathcal T_k^a[V_{k+1}]\)，不要用一个 CE API 默默覆盖全部算子。

| profile | 固定模型下对 child perturbation \(D\) 的一阶作用 |
| --- | --- |
| \(\mathcal T v=E[\Psi(v')]\) | \(D\mathcal T[v](D)=E[\Psi_y(v')D']\) |
| \(\widetilde{\mathcal T}v=\Psi(Ev')\) | \(D\widetilde{\mathcal T}[v](D)=\Psi_y(Ev')E[D']\) |
| \(\mathcal T v=c+d\,\mathrm{CE}_\eta(v')\) | \(D\mathcal T[v](D)=d\,E[e^{-\eta v'}D']/E[e^{-\eta v'}]\) |

对于线性 action mixing profile \(V_k=\sum_a\pi_{\theta,a}Q_k^a\)、固定模型且 \(\theta\) 只改变 policy，

\[
\nabla_\theta V_k=
\sum_a Q_k^a\nabla_\theta\pi_{\theta,a}
+\sum_a\pi_{\theta,a}\,
D\mathcal T_k^a[V_{k+1}](\nabla_\theta V_{k+1}).
\tag{5}
\]

FINISH/CONTINUE 时局部策略项为 \((Q_F-Q_C)\nabla h\)，还须传播 continuation 的完整导数。更一般 action-inclusive nonlinear mixing 用它自身的 derivative；不能仍照抄式(5)的局部系数。

若 encoder/core/decoder 或 formation control 改变模型，以上还要加入 fixed-history payoff/state 路径、显式 \(\partial_\theta\Psi\)、联合 law score及必要边界项。例如固定共同坐标下

\[
\partial_\theta E_\theta[\Psi_\theta(V')]
=E_\theta[\Psi_\theta(V')S_\theta+
\partial_\theta\Psi_\theta(V')+\Psi_y(V')\,\partial_\theta V'].
\tag{6}
\]

这要求共同支持、合法换积分求导、各项可积；reparameterized 方式已经负责的同一噪声不能再重复 LR。共享多头只计一次 joint law，硬参数相关 guard/支持切换需另处理。

原 ECTA 的显式离散是 \(\Psi(y)=y+\Delta g(y)\)，单调稳定的充分条件为 \(0\le1+\Delta g_y\le q\)。这保证该算子对 continuation 的正导数/有界传播，不给任意 Z-dependent FBSDE 的单调性。对带条件矩的离散，要同时解且微分

\[
Z\Sigma=B,\qquad (\partial Z)\Sigma=\partial B-Z\,\partial\Sigma.
\tag{7}
\]

\(\Sigma\) 的谱/条件数、坐标、noise-time单位、centered conditional moments 与缺失的 orthogonal martingale 必须明示。\(Z\) 本身不是 \(\nabla_\theta V\)。隐式 driver 步还需它自身的唯一可解性和导数线性系统条件；不能把显式的 \(1+\Delta g_y\) 当成所有方案条件。

可落地的独立接口应返回：profile identity、真实 finite-step backup、child cotangent/参数 VJP、条件 law/矩版本、定义域、solver residual、模型/critic/采样/离散误差和资源计数。learned critic 冻结或交叉拟合，条件回归只看 pre-boundary 信息；future target 可作 label，不可当运行输入。已有误差桥把这些误差接到执行 policy regret，但 uniform domain/coverage/可实施 action lift 条件仍要成立。

仅有每个完整 world 的终端候选数组，不能一般地计算 \(\Psi(E[V'\mid h])\) 或依赖 conditional \(Z\) 的 backup。把 nonlinear aggregator 放到每个 world 内再平均通常改变目标；需要合法 conditional branch 估计或包含充分信息的 critic/filter。当前 root entropic 的指数线性结构恰好避免这层嵌套，不能把这个捷径泛化。

## 5. 原目标与下一实现的边界

多模态状态至少需表达已完成/缺失输出、各 decoder prefix/cache、共享 latent、请求信息、资源/时点与必要 belief。控制 \(a_m\) 是激活模态、分配生成工作、改变合法神经参数、精化或完成；输出张量不具有自融资资产的自然加法。

Merton 型二次最优分配只在已证明的局部 Hamiltonian 或条件高斯标量质量增量等条件下成立。一般多模态非 Gaussian、非线性递归、跨模态一致性与整数 STOP 是 stochastic/hybrid control；局部 covariance/QP 不能替代联合 law 或保证大步改进。

HIA 可以承接已明确的 typed action、整数预算/身份、可验证边界和后续获准入的数值算子。某个整数 gate 的成功不等于一般 tensor、exp/log、conditional moment、BSDE 或联合训练后端已实现。每个后台算子应对其 source、数值域、误差与执行证据负责。

因此自然 caption→image-feature 的下一候选是固定外部目标下的一个真实缺失模态控制试验；本补遗明确其可训练的特例和通向一般 NDU 的接口，未把它改名为全模态大模型的完整训练方式。

## 固定源链接

- [原 ECTA 定义与离散式](https://github.com/TrillionniumFoundation/NDU/blob/aa545e6186cf90dca7ad9caa807079ec60ab26d5/papers/Neural_foundations__ECTA_/source/ECTA.tex)。
- [上游 NDU-RL 随机动作语义](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/SEMANTICS.md)。
- [Hepta FBSDE 工程规格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/docs/learning/NDU_FBSDE_SPEC.md)。
- [当前研究技术补遗](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fed5eb6b06f5296ad9397717fb1e0bed6f20ee2a/experiments/multimodal_output_portfolio/control/global_ndu_20261216/TECHNICAL_NOTE_ZH.md)，第3、17节；本次只对所述范围作直接源核对。
