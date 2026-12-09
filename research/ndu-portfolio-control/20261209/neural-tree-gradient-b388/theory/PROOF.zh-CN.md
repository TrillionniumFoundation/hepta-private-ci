# 真实递归 harmonic NDU 的有限树训练目标

## 1. 分开三个数学对象

固定输入 x、encoder 初态、完整外部目标 Q_x、合法控制信息集、转移核 profile 和偏好。末端交付完整 joint output Y。与已执行 prefix 资格相同的叶值可定义为

\[
g_x(Y)=\mathbb E_{T\sim Q_x}\frac1{1+k(Y,T)}\in[1/2,1].
\]

这里先对固定外部 Q 完整积分倒数，不能改成 1/(1+E_Q k)。文字、声音、图片、视频必须一起进入 k。Q 不进入 encoder、actor 或生成过程；只在真实输出交付后评价。

**Population 递归目标**在完整历史 h 上为

\[
W_T(h)=g_x(Y(h)),\quad
m_t(h)=\mathbb E_\theta[W_{t+1}(H')\mid h],\quad
W_t(h)=F_t(m_t(h)),\qquad F_t(z)=\frac z{i_tz+\beta_t}.
\]

本文固定时刻 t 的 i_t≥0、β_t>0，不随随机状态或参数变化。首个实际资格 profile 是三层 i=1/16、β=1、固定3×shared后STOP。正 i 是所声明的偏好收入，不是已证明合理的计算奖励；仍须单独防范以空计算获取偏好收益的问题。

**有限 branching 树估计量**在每个完整前缀独立生成 n_t 个后继，令

\[
\widehat W_v=F_t\left(\frac1{n_t}\sum_{j=1}^{n_t}\widehat W_{vj}\right),
\qquad \widehat W_{\rm leaf}=g_x(Y).
\]

**可训练的有限树期望目标**是

\[
J_{\boldsymbol n}(\theta;x)=\mathbb E_\theta[\widehat W_{\rm root}],
\]

其中期望覆盖整棵树的所有随机性。它不是 W_0(θ;x)。在固定输入总体 ρ 上，本文所指训练目标若跨输入聚合，必须显式定义为 E_ρ J_n；其 ex-ante harmonic 效用可定义为 1/E_ρ J_n。这与 E_ρ[1/J_n] 或 E_ρ[1/W_0] 是不同的目标，不能因对单一输入倒数单调就混同。

## 2. 全树一阶梯度

设树有有限个随机因子 e。相对于已声明的混合表示，S_e 是该因子的条件 likelihood score，D 是保持离散结果和被固定的 raw emission 不变、沿其余合法条件 transport 的导数。要求：共同支持或已处理边界项；条件因子总定义且归一化；导数可积并允许交换微分与积分；所有分支用不可变且保图的完整父状态；独立基础创新按声明条件使用。

有限维联合积分的乘积求导给出

\[
\nabla_\theta J_n
=\mathbb E\left[D_\theta\widehat W_{\rm root}
+\widehat W_{\rm root}\sum_{e\in\mathcal E} S_e\right].\tag{1}
\]

这个公式覆盖整棵树，不依赖目标对叶可加。共享 prefix 的一个真实随机事件在联合密度中只出现一次。例如 8×4×4 树有8+32+128=168个 core事件；不能把128条叶路径各自3步的 score 相加，否则首层因子重复16次、第二层重复4次。

Hepta 当前合格表示必须逐项对应：

* core 是 global-H 事件质量 score 加 surviving-V 的 implicit conditional transport；不是再添加一个全连续 core density score。
* stochastic actor/STOP 使用选中合法行动的 log probability。强制概率1的STOP没有随机因子。
* 字符 token 使用 categorical score；末端 raw media 使用条件 Gaussian score。
* 参数无关基础 Gaussian/uniform 创新没有额外 score。对它们再计分是重复求导。
* 固定偏好与实际量化交付 Y 的叶值没有显式参数导数，但父状态的 implicit transport 必须继续通过后续 score 的均值/概率参数反传。`.clone()` 可复制状态，`.detach().clone()` 会切断需要的祖先图。

`tree_objective.py` 按唯一 edge_id、精确 family 和受影响 subtree 绑定因子，并保留真实根 primal 的数值，只替换其一阶梯度。它不生成或认证这些因子，不证明 caller 提供的 score identity；它也不支持一个未声明的随机 encoder。该 API 是一阶 surrogate，不能把其二阶自动微分当作真实 Hessian。

Population 对固定前缀的形式导数为

\[
\nabla W_t=F'_t(m_t)\,\mathbb E[D W_{t+1}+W_{t+1}S_{\rm local}\mid h].
\]

状态的参数路径必须包含在 D 中。若后来改变偏好为 i_h(θ)、β_h(θ)，还要增加 −m²/(im+β)²·Di 和 −m/(im+β)²·Dβ；当前源码不声称覆盖这种新 profile。把未知 m 换成同一批样本均值，再把 F′ 与 leaf score 相乘，一般既不是 population 梯度，也不是 (1) 的有限树梯度。

## 3. 合法的整子树替换 baseline

对因子 e，令 v 是该事件开始影响的完整子树。把整个 v 子树的值替换成预声明常数 c_v，并沿祖先重新计算根，得到 B_e。常数可以取该深度公共包络的中点。保留下来的只能是祖先信息和真正不受此事件影响的其余分支。

给定这些信息，B_e 与该边创新独立，且 E[S_e|pre-edge information]=0。因此

\[
\mathbb E[B_eS_e]=0,\qquad
\nabla J_n=\mathbb E[D\widehat W+\sum_e(\widehat W-B_e)S_e].\tag{2}
\]

baseline 必须 stop-gradient。其值可依赖 θ，这不破坏零均值；把 baseline 自己的导数额外加入 surrogate 则会改变估计器。

global-H 的零均值只在所证明的 pre-draw 条件信息下成立。不能把同次 base Gaussian、未交付 unreset endpoint 或 audit packet 当作当然合法的 baseline 观察，因为 H 与它们可能相关。替换整个受影响子树避免这条泄漏。源码的 `root_inverse(root, (address, constant))` 不读取被替换子树的叶值，也避免通过“总和减自身”的数值残差暗带入该值。

## 4. 整树非线性 Gaussian control variate

条件于完整 pre-emission core/actor 树及抽样文本，假设各叶 raw Gaussian media 独立，且不再反馈后续控制。记 Z 为所有 raw media，均值 μθ，当前方差固定。取任意可积可微的整树 proxy Cθ(Z)，不要求可加、不要求它无偏逼近真实根值。

例如，每叶把 raw media 经原 sigmoid/tanh 平滑变换，计算完整 joint smooth kernel，再执行固定 Q 的 E[1/(1+k_smooth)]，最后用同一 harmonic 树递推得到 Croot。这个 proxy 可以跨全部叶非线性耦合。

对同一个数值函数分别保留 Gaussian transport Z=μθ+σε 和固定 raw Z 的计算图，逐坐标 Gaussian 分部积分给出

\[
\mathbb E[C\sum_lS_{G,l}]
=\mathbb E[D_{\rm transport}C-D_{\rm fixed\ raw}C].\tag{3}
\]

两个图必须保留相同的 core implicit transport、头参数、文本显式概率等路径，唯一差别是 raw Gaussian 是否随均值传导。差分消掉 proxy 自身的显式参数导数。若 σ 也学习，必须加入相应尺度 transport 和完整 score；本次建议固定 σ。若早期 emission 会影响后续决策，则当前“条件于整个 pre-emission 树”的证明不适用。

所以媒体 score 可以改为

\[
(\widehat W-C)\sum_l S_{G,l}
+D_{\rm transport}C-D_{\rm fixed\ raw}C.\tag{4}
\]

各合法 outside-subtree baseline 还可逐项减去。core-H、actor、text 项仍乘真实完整根值或 (2) 的合法 baseline；不能因为 (3) 成立就对它们也减掉同一 C。先只加 D_transport C、漏掉 D_fixed C，会重复加入 proxy 显式参数梯度。

末端 text-Rao–Blackwell 也不能直接复制旧 proper-risk 四粒子影响系数。将 sampled text 叶值替换成其条件均值再通过非线性 F，会改变 J_n。它可能保持 population continuation 的均值，但那是一个需要单独注册的有限树目标。精确组件中 E F(Wleaf)<F(E Wleaf)，明确检出了这个差异。

## 5. 能证明的 value gap

在所有 θ 和历史的共同正包络 [m_t,M_t] 上，固定 time-only i、β，定义

\[
L_t=\frac{\beta_t}{(i_tm_{t+1}+\beta_t)^2},\quad
A_t=\frac{i_t\beta_t}{(i_tm_{t+1}+\beta_t)^3},\quad B_T=0,
\]

\[
B_t=L_tB_{t+1}+A_t\frac{(M_{t+1}-m_{t+1})^2}{4n_t}.
\]

F 单调、凹，且 |F″|/2≤A_t；独立子树均值方差≤range²/(4n_t)。条件 Jensen、二阶余项和逐层传播给出

\[
0\le W_0(\theta;x)-J_n(\theta;x)\le B_0.\tag{5}
\]

所有层 branching 增长时 B_0→0。只增加首层而固定内层，内层偏差上界不消失。`error_bounds.py` 给出有理复算，不需要新神经调用。

同一总体可行参数集合 Θ 上，若某算法真的提供 J_n 的全局 ε-optimal 证明，则

\[
W(\widehat\theta)-\inf_{\theta\in\Theta}W(\theta)\le\varepsilon+B_0.
\]

只需单边 B_0。实际 SGD、梯度 clipping、几次观察下降都没有提供这个全局 ε 证书，故不能据此宣布神经全局最优。

有限树训练还存在偏差利用：两个 conditional leaf laws 的均值相同，方差更大者因 F 凹而有更小 J_n，却有相同 population W。训练可能利用 Monte Carlo 嵌套的偏差，而不是改善真实递归偏好。

## 6. Gradient gap 的边界

仅有 (5) 不推出梯度接近。逻辑反例为 W(θ)=2，J_n(θ)=2−[1+sin(nθ)]/(2n)：对所有 θ，0≤W−J_n≤1/n，但在 θ=0 的梯度差恒为1/2。这个例子用于否定从 value gap 自动推 gradient gap 的推理，不声称它是当前 Hepta 产生的函数。

一个可执行的充分条件是：在 θ 的整半径 ρ 邻域，e=W−J_n 二次可微，0≤e≤B，且算子范数 ||∇²e||≤H。沿任意单位方向的中心差分给出，对任意 0<h≤ρ，

\[
\|\nabla W-\nabla J_n\|\le\frac{B}{2h}+\frac{Hh}{2}.
\]

若 h=√(B/H)≤ρ，得到 √(BH)。证明：端点 e(θ+h u)−e(θ−h u) 的绝对值≤B，平均导数与中心导数差≤Hh/2，再取梯度方向。`conditional_gradient_gap` 返回一个有理向上界。

H 必须对整邻域成立，并由独立解析/区间证明得到；一点 Hessian 或几次神经梯度资格不能证明它。若 H_n 随树大小快速增大，该充分界可能不收敛。当前 Hepta 资格既未给出全域数值总定义，也未给出这种统一 Hessian 界，本文不报告 population gradient-gap 证书。

## 7. 候选更新怎样保护真正 population NDU

对已冻结的 incumbent θ0 与候选 θ1，用提出候选之后的新独立完整树块评价 D=Ŵ(θ1)−Ŵ(θ0)，允许两模型在同一块内使用共同创新。不同块仍须满足所声明的 IID 条件输入与创新；一棵树是一个块，128个相关叶不是128个独立块。

令候选偏差界为 B1。由 (5)：

\[
W(\theta_1)-W(\theta_0)\le\mathbb E D+B_1.
\]

因此要有真实收益至少 τ，应检验 E D+B1<−τ，而非只检验有限树期望下降。可将新的 bounded-difference 目标接入已有 fresh-candidate betting 机制，但必须注册新 objective identity、范围和 B1；不能直接把 proper-risk 的原目标标识复用。

MMD law 约束仍是独立约束。一个简单实现使用另外四条条件独立完整路径估计 proper risk；或者在首层至少4个独立子树中预声明各选一条路径。任何选取必须在看到结果前固定。若合并 loss，可用全树联合 score 恒等式，但旧四粒子 kernel influence 只能用于其自己的 proper-risk 部分，不能当 NDU 根权重。

## 8. 最小真实接线和资格

新 adapter 必须保存完整父状态并使用保图 clone；一次且仅一次记录每个真实 prefix 的 H factor；末步保存原 raw Gaussian、literal文字与媒体；root 数值用冻结目标的完整 Q 积分。原 detached prefix driver 只适合值估计，不能直接拿其切断的图训练。

先冻结已有祖先及偏好，资格运行 raw 全树梯度、合法整子树 baseline 梯度、(4) 的整树 Gaussian proxy 梯度；确认完全相同创新/packet/primal、所有声明参数 block 的合法导数和不变参数。三种随机梯度不应逐样本相等；其同一期望由这里的条件恒等式负责，有限重复只描述方差，不能凭均值接近证明无偏。

三层每树的计划成本如下，均只为算术表，未执行这些新训练：

| branching | 完整输出 | core调用 | encoder调用 |
|---|---:|---:|---:|
| 2×2×2 | 8 | 14 | 1 |
| 4×2×2 | 16 | 28 | 1 |
| 8×4×4 | 128 | 168 | 1 |
| 32×4×4 | 512 | 672 | 1 |
| 32×8×8 | 2048 | 2336 | 1 |

严格数值拒绝、IO失败、身份不符不能重抽到成功。当前先严格 abort 并保留失败前缀，保留 total-law 的理论假设。未来若显式加入 absorbing failure 输出，必须另定义 payoff/kernel，且失败边界的梯度要重推；forward 总定义化本身不证明梯度正确。

## 9. 已执行的独立组件

`python exact_components.py` 已通过8个 θ/显式叶导数组合，每组穷举64个独立创新世界，共512世界。全树 raw score+pathwise 与直接对有限概率和求导完全相等；合法整子树 baseline 完全相等；局部 F′×sample-value score、漏 prefix score、仅 pathwise 三个负对照均失败并被检出。另有4组双 Gaussian 的非可加多项式 proxy 用精确有理 Gaussian moments 验证 (3)，并检出只用 D_transport 的错误。

这些检查是有限有理组件，0条神经路径、0次优化器更新。它们不证明真实 Hepta 全域 transport 正则性、有限PRNG无偏、数值舍入无偏、训练获益或连续神经全局最优。

## 10. 相关一手文献与本稿边界

* Schulman等，NIPS 2015，[Gradient Estimation Using Stochastic Computation Graphs](https://proceedings.neurips.cc/paper_files/paper/2015/hash/de03beffeed9da5f3639a621bcab5dd4-Abstract.html)：给出混合确定性/随机计算图的一阶估计框架。本文将其乘积积分逻辑具体化到冻结 Hepta 混合表示与整棵 harmonic 树。
* Rainforth等，ICML 2018，[On Nesting Monte Carlo Estimators](https://proceedings.mlr.press/v80/rainforth18a.html)：讨论嵌套 Monte Carlo 的收敛条件和错误嵌套的风险。本稿的正性、凹性及 B_t 是该特定 harmonic 结构的自包含推导。
* Rhee与Glynn，Operations Research 2015，[Unbiased Estimation with Square Root Convergence for SDE Models](https://web.stanford.edu/~glynn/papers/2015/RheeG15.html)：随机化多层近似可在额外条件下构造无偏估计。对本问题若采用独立层 L、概率 p_l 与耦合差分 Δ_l，可形式地取 G=G_0+Δ_L/p_L；必须先证明 ΣEΔ_l 收敛到目标梯度、ΣE||Δ_l||²/p_l<∞、Σp_l cost_l<∞。当前没有给出 Hepta 嵌套梯度的这些率，故不把随机深度当作已经闭合的无偏 population NDU 训练方法。
