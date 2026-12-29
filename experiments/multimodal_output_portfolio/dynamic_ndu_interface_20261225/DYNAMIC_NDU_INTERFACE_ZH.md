# 从一次风险路由到可见递归 NDU：接线差距与联合律误差

本说明是源码只读审查后的数学补充。未运行新模型、资格、媒体、训练或数据评价；不重新认领其他作者已发布的证明或数值结果。研究对象是有限可见历史树，偏好合同、结果类、费用时点与预算事先固定。实数恒等式不等同于完整浮点误差证书。

## 1. 已有工作分别闭合了什么

| 来源 | 已有内容 | 本说明不作的外推 |
|---|---|---|
| 主线 NDU 规范 | 前向状态、固定偏好映射、后向条件递归、真实创新及协方差合同 | 文档状态不等于任意连续 FBSDE 或训练任务已经实现 |
| 原 21 状态真实 QVI 创新切片 | 完整 carry、固定 neural cubic driver、两点创新、全链参数 VJP、当前边费外扣；已有两层 critic 后悔界 | 尚未学习现实目标后验或真实外部观测核 |
| 条件目标律切片 | 未知目标的完整联合律在终端积分一次；固定律偏导与冻结律映射总导数分开 | 事先声明的有限律不等于已经学到真实 posterior |
| `recursive_observable_feedback` | 正值 Epstein–Zin 型风险与时间聚合、可见 Bayes 更新、偏好状态演化、有限 Bellman 枚举、信息揭示时序反例 | 正值 9/1 效用与原实值 cubic NDU 不是同一合同；终端内核的值域和单位不能直接互换 |
| `weighted_implicit_feedback` | 原 cubic driver 的非均匀 Bernoulli 扩展、受限值域单调性、稀有概率局部 VJP、当前费外扣与未知目标 STOP | 局部概率偏导没有包含 Bayes、物理状态、偏好状态的完整参数链；参考控制类也没有原 actor 的概率 floor |
| 一次风险 advantage critic | 根可见 15 特征决定一条完整路线，拟合配对终端指数矩差，固定根控制费 | 它没有在真实反馈后重新决策，也没有对一般非熵递归做 continuation backup |

上述内容的固定来源见文末。两个新参考的数学、源接线与声明范围内，未发现阻断性公式或信息时点错误。其原资格由其他执行方产生，本次仅核对固定来源及文件字节，并审读源码；不声称重新复现资格。

### 1.1 为什么一个终端指数矩不能代表一般动态 NDU

一次路由的目标为

\[
Z(\pi)=E\{M_{\pi(Z_0)}(X,Y)\},\qquad
C(\pi)=-\eta^{-1}\log Z(\pi)-c_{\rm root},
\]

其中 \(M_j\) 已包含第 j 条路线的真实 token、图像及路线费用。固定 \(\eta=4\) 时，条件 advantage \(E[M_j-M_0\mid Z_0]\) 足以比较这个受限的根一次路线类。被 \(Z_0\) 压缩掉的 X 及未知 Y 都在条件期望内，不能用每例真实 Y 代替。

一般动态问题需要

\[
Q_h(a)=\Phi_{h,a}\bigl(q_h,\{V_{he}\}_e;P_h\bigr)
        -c_h(a),\qquad V_h=\max_{a\in\mathcal A_h}Q_h(a),
\tag{1}
\]

这里的外扣仅表示原 cubic profile 的当前确定边费；其他 profile 必须使用各自合同。后继值同时依赖可见反馈、剩余预算、完整物理状态、输入 memory、目标 belief 和偏好状态。EZ 参考已经构造了**相同终端 law、相同流量、不同信息揭示时序却有不同递归值**的例子；因此仅保留 \(M_j\) 不可能无损恢复该递归。把同一个终端 CE critic 改名为动态 NDU critic 不会补足这些信息。

若保留原 15 特征 actor，这是明确的受限信息/表示类。理论上允许完整可见状态的 Bellman 最优值不能自动由共享 15 特征 actor 达到。各 context 独立最大化条件值可最大化单调的根 context CE，需要没有跨 context 的资源耦合且允许逐 context 的控制；共享参数训练不自动满足这一条件。

## 2. 补充一：联合律、Bayes 更新与局部递归的合成 VJP

以下不是新的局部 cubic 导数；它补上局部导数到完整 belief 链的接口。固定当前物理/偏好状态、动作及可见结果字典。有限未知目标 y 和可见结果 e 的完整联合律为

\[
\mu_{ye}\ge0,\quad \sum_{y,e}\mu_{ye}=1,\quad
q_e=\sum_y\mu_{ye},\quad \beta_e(y)=\mu_{ye}/q_e.
\]

允许某些目标原子为零，只需本节求导使用的结果边际 \(q_e>0\)，并存在所需的局部可微延拓。设子值为 \(v_e(\beta_e)\)，父值为 \(U=\Phi(q,v)\)。若子树包含硬 argmax，在动作并列处通常没有唯一普通梯度；本节用于固定政策或明确的可微区域。记

\[
a_e=\partial_{v_e}\Phi,\quad b_e=\partial_{q_e}\Phi,
\quad d_e(y)=\partial_{\beta_e(y)}v_e.
\]

概率偏导采用任一 simplex 坐标延拓；所有 b 加同一常数不改变合法的切向导数。直接微分 Bayes 商式给出

\[
\boxed{\partial_{\mu_{ye}}U
=b_e+\frac{a_e}{q_e}
\left[d_e(y)-\sum_z\beta_e(z)d_e(z)\right].}
\tag{2}
\]

证明只需
\(d\beta_e(y)=(d\mu_{ye}-\beta_e(y)dq_e)/q_e\)，
将其代入 \(dU=\sum_e b_edq_e+\sum_e a_e\sum_y d_e(y)d\beta_e(y)\)。
式 (2) 的中心化项不可遗漏。这里的 \(d_e\) 是子树关于其输入 belief 的**完整**导数，包含子树继续过滤、偏好状态和可见策略的相应依赖，不能只用终端 reward 的偏导替代。

若 \(\mu\) 由联合 logits l 的 softmax 产生，则

\[
\bar l_{ye}=\mu_{ye}\left(\bar\mu_{ye}-\sum_{z,f}\mu_{zf}\bar\mu_{zf}\right).
\tag{3}
\]

若 \(\mu_{ye}=\beta(y)K(e\mid y)\)，在归一化坐标反传之前有
\(\bar\beta(y)=\sum_e K(e\mid y)\bar\mu_{ye}\)、
\(\bar K(e\mid y)=\beta(y)\bar\mu_{ye}\)。若核参数、偏好特征或物理后继还直接依赖同一 encoder/body 参数，其 VJP 需要再相加。式 (2) 没有代替这些路径，也没有代替随机动作的 policy score 路径。

### 2.1 与新 weighted cubic 的稳定合成

沿用已发布定义 \(q=1-p\)、\(\Delta=v_+-v_-\)、\(z=\sqrt{pq}\Delta\)、
\(D=1+\rho+3\kappa y^2\)，并令

\[
\chi=2A\Delta\,\frac{\tanh z}{z}\operatorname{sech}^2z,
\qquad \frac{\tanh z}{z}\bigg|_{z=0}=1.
\]

已有局部导数为

\[
a_-=q\frac{1+p\chi}{D},\qquad
a_+=p\frac{1-q\chi}{D},\qquad
F_p=\frac{\Delta-A(q-p)\Delta^2(\tanh z/z)\operatorname{sech}^2z}{D}.
\]

故可取 \(b_-=0,b_+=F_p\)，并直接用

\[
\bar\mu_{y,-}=\frac{1+p\chi}{D}(d_-(y)-E_{\beta_-}d_-),
\quad
\bar\mu_{y,+}=F_p+\frac{1-q\chi}{D}(d_+(y)-E_{\beta_+}d_+).
\tag{4}
\]

这避免在数值实现中先形成 \(a_e/q_e\) 的稀有概率除法；相消来自精确公式，不能把真实小概率钳成零。它仍要求子树的 belief 导数存在且受控。精确零概率时，已有 API 的缺失子值和概率导数 `None` 合同保持不变：没有完整反事实后继族，就没有合法的该方向概率导数。

EZ 的子 credit 也有 \(a_e=q_e B_e\) 的形式，
\(B_e=\delta(U/R)^{1/\psi}(R/v_e)^\gamma\)，所以可使用同一个合成接口；其正值域、效用尺度及偏好参数依赖必须另外检查。这里没有执行新的有限差分，也没有声称得到全部 IEEE 稳定性保证。

## 3. 补充二：不要求最小信号概率的联合律误差界

逐结果 posterior 的误差可能因稀有信号变得很大。递归**值**的误差可以在明确条件下用联合律控制，而不引入统一 \(q_{\min}>0\)。

### 命题 A：概率加权 posterior 误差

令 \(\mu,\nu\) 是同一有限 \((y,e)\) 空间上的两个归一化联合律，边际分别为 q、r，后验分别为 \(\beta_e,\hat\beta_e\)。记

\[
d=\operatorname{TV}(\mu,\nu),\qquad
d_q=\operatorname{TV}(q,r)\le d.
\]

在零边际处可任取一个完整概率后验用于此数学比较，则

\[
\boxed{\sum_e q_e\operatorname{TV}(\beta_e,\hat\beta_e)
\le d+d_q\le2d.}
\tag{5}
\]

因为对每个 e，
\(q_e\|\beta_e-\hat\beta_e\|_1
\le\|\mu_{\cdot e}-\nu_{\cdot e}\|_1+|q_e-r_e|\)，
求和并除以二即可。式 (5) 没有给出每个稀有分支的逐点 posterior 保证。

### 命题 B：固定物理/偏好状态的递归值传递

假设每个合法子值函数都满足
\(|v_e(\beta)-v_e(\beta')|\le K\operatorname{TV}(\beta,\beta')\)，
全部值落在预声明凸域。对这个域中的父算子假设

\[
0\le\partial_{v_e}\Phi(q,v)\le Bq_e,
\qquad |\Phi(q,v)-\Phi(r,v)|\le C\operatorname{TV}(q,r).
\]

则

\[
\boxed{|\Phi(q,v(\beta))-\Phi(r,v(\hat\beta))|
\le BK(d+d_q)+Cd_q\le(2BK+C)d.}
\tag{6}
\]

先在固定 q 下沿子值线段积分，用 (5)，再改变边际概率即可。若物理转移、当前费用或偏好系数也改变，必须额外加上它们的误差，不能把它们隐藏在本命题中。

零概率比较有实际工程条件：部署策略必须预先在两个模型的可达历史并集上有合法、预算可行的定义。估计模型中某分支概率为零而返回 `None`，不等于真实模型在该分支发生时有可执行政策；此时必须另行定义固定 fallback。本命题不授权伪造未知的子值导数。

### 3.1 当前 weighted profile 的显式常数

对子值盒宽 \(R=u-\ell\)，在 \(2A_{\max}R<1\) 和固定当前系数下，已有公式立即给出

\[
B\le\frac{1+2A_{\max}R}{1+\rho_{\min}},\qquad
C\le\frac{R+A_{\max}R^2}{1+\rho_{\min}},\qquad
L_{\rm child}\le\frac1{1+\rho_{\min}}.
\tag{7}
\]

C 是二元概率变化的 TV 常数，来自已发布的稳定 \(F_p\) 公式。以理论实数盒 \([-7/20,1]\)、\(A_{\max}=1/4\)、\(\rho_{\min}=1/20\) 为例：

\[
R=27/20,\quad B=67/42,\quad C=963/560,\quad L_{\rm child}=20/21.
\]

这些常数描述声明的精确实数域；实际 binary64 端点及实现误差另计。L 小于一并不意味着 belief 模型误差也按同一 L 收缩，式 (6) 中还存在 B、C 及子值的 belief 常数 K。

对同一固定观测核 K，联合律 \(\beta K\) 满足 TV 数据处理界。有限深度下可以递归使用 (6)，例如在每层固定其他状态的条件下：

\[
K_t\le\max\{K_{{\rm stop},t},\ C_t+2B_tK_{t+1}\}.
\tag{8}
\]

若 belief 同时决定偏好输入、当前费或物理参数，式 (8) 必须加上对应 Lipschitz 项。现实多模态连续目标的经验离散分布与真实分布可能 TV 为一；没有独立条件律保证时，这些界可以完全无效。训练 MSE、有限样本合成资格和指定的有限 posterior 都不自动提供这里的 K 或 d。

### 3.2 EZ 不能沿用 cubic 的收缩系数

本节假设 \(\gamma>0\)、\(\psi>0\)、\(0\le\delta\le1\)，并固定这些参数；参考 API 使用严格内点 \(0<\delta<1\)，其具体例子为 \(\delta=1/2\)。以下上界没有扩展到任意负 gamma 或改变偏好参数的比较。

在 \(m\le c,v_e\le M\)、\(m>0\) 的紧正值域，令 \(r=M/m\)。其 credit 可保守取
\(B\le\delta r^{\gamma+1/\psi}\)。概率 TV 常数可由

\[
C\le\delta r^{1/\psi}
\begin{cases}
M^\gamma\,|M^{1-\gamma}-m^{1-\gamma}|/|1-\gamma|,&\gamma\ne1,\\
M\log r,&\gamma=1
\end{cases}
\]

获得。这些正值域界可能很松。子 credit 的和甚至可以超过一：取
\(q=(1/10,9/10)\)、\(v=(1,9)\)、\(\gamma=\psi=2\)、\(\delta=1/2,c=1\)，
可直接化简得 \(R=5\) 且

\[
\sum_e\partial_{v_e}\Phi=\frac{25+5\sqrt5}{36}>1.
\]

这是正值聚合 API 的代数例子，并不声称参考 QUERY 的固定 c=0.9 恰好达到该状态。它说明不得把原 cubic 的 \(20/21\) 机械用于其他递归 profile。

## 4. 有限深度控制误差：复用旧结果，并明确模型误差的位置

原 21 状态切片已经证明固定净 Q 误差 \(\delta\) 导致局部 \(2\delta\) 贪心损失及两层 \(2\delta(1+L)\)；新外部参考也已经给出局部算子误差递推。这些不是本次新增结果。

对同一预算可行、可见政策类，设 \(\hat a_h\) 贪心于 \(\hat Q_h\)，并且对所有动作有
\(|\hat Q_h(a)-Q_h^*(a)|\le\epsilon_h(a)\)。局部损失满足

\[
r_h=V_h^*-Q_h^*(\hat a_h)
\le\epsilon_h(a_h^*)+\epsilon_h(\hat a_h).
\]

单调可微的有限递归允许沿最优 continuation 与部署 continuation 的线段定义非负积分 credit \(w_{he}\)，从而

\[
\Delta_h=V_h^*-V_h^{\hat\pi}
\le r_h+\sum_e w_{he}\Delta_{he},\qquad
\sum_e w_{he}\le L_h.
\tag{9}
\]

有限展开给出每个后续局部损失乘祖先 credit 的路径乘积。这里的 credit 不是物理发生概率。统一 \(\epsilon_t,L_t\) 时退化为
\(2\sum_t\epsilon_t\prod_{s<t}L_s\)，包含原两层结果。停止分支在其真实停止处结束，不追加虚构的 continuation 收缩。

联合律估计误差可用 (6) 进入局部 Q 的误差账本，再叠加数值求解、有限函数类及统计估计误差。若已对同一政策类的每一条完整政策证明 \(|V^\pi-\hat V^\pi|\le E\)，则估计模型最优政策的真实后悔至多 \(2E\)；没有对全部政策或全部可达状态的统一保证时，不能如此代入。经验拟合误差不满足该前提。

根 context CE 在固定 context 律下单调且对 sup 范数 1-Lipschitz，故可以继续传递这些值误差。若部署 context 律也变化，还需独立的分布误差项。

费用必须在产生它的算子位置进入。同一当前状态下，原 cubic 的额外确定控制费可在 (1) 外扣；未来费用已经在子值内，不能再次扣完整路径成本。EZ 的 query 费进入当前流效用 c，其影响由 \(\partial_c\Phi\) 传递，不能直接当作现金平移。随机深度的控制费与终端质量相关时，必须保留逐路径净值或递归费用位置，不能从根 CE 外扣平均费用。

## 5. 实际下一接口应保存什么

可接入真实 Hepta 的对象至少包括：完整物理 carry 与输入 memory；当前预算和已支付账本；固定目标/偏好合同；实际可见结果类及其联合目标—结果律；可见结果到后继状态与后验的映射；完整 continuation critic/actor 以及已登记的可见特征。目标标签只在离线 target 构造或合法的公开目标合同中出现。

一个可审查的实现顺序是：保持既有物理核；先对有限、事先声明的可见反馈律实现 (2)–(4) 与零概率分支合同；资格覆盖概率核、posterior、偏好输入和所有物理状态路径的总导数；随后才独立建模、校准现实反馈律。应以固定可见 filtration 建 target，而不是先给每例隐藏目标递归、最后在根平均。未知联合目标律的学习与真实观测通道有效性仍是实际缺口。

当生成权重固定、所有原输入 X 已可见且生成噪声条件独立于 Y 时，自生成历史不增加关于 Y 的 Bayes 信息。计算仍可改善受限 decoder 或搜索质量；这个事实不等于计算没有价值。若控制器起初只看压缩 Z，后续读取原 X 的 memory，信息类确实改变，必须把这条读取路径及费用写进合同。原真实 QVI 的物理创新也可产生输出风险和状态适应价值，即使没有新的目标信息。

这些接口描述的是有限动态 NDU。它不把 categorical 路线彩票解释成连续 exposure，不给出 Merton 闭式解，也不构成共享生成器参数或全模态基础模型的全局最优性证明。

## 固定来源与本次范围

- [主线 NDU FBSDE 规范，c85ff8b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/learning/NDU_FBSDE_SPEC.md)。
- [原真实 QVI 创新理论，65f366d](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65f366d8fdfb29cb6cbd56bc40bbb1cf555be9a5/experiments/multimodal_output_portfolio/hepta_innovation_ndu_20261225/THEORY_ZH.md)。
- [条件目标律理论，d062b73](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d062b73b645cf53987694813db3e3afd94c9e99c/experiments/multimodal_output_portfolio/hepta_conditional_target_law_20261225/THEORY_ZH.md)。
- [可见 EZ 反馈理论，ab763cb](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ab763cbcc8a50d222bcff6723ed96c3cc804756d/experiments/multimodal_output_portfolio/recursive_observable_feedback_20261225/THEORY_ZH.md)；[对应实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ab763cbcc8a50d222bcff6723ed96c3cc804756d/experiments/multimodal_output_portfolio/recursive_observable_feedback_20261225/recursive_feedback.py)。
- [实际 Bernoulli 隐式反馈理论，4a0aba5](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a0aba521262405c5d91f99ee01d14c84868e449/experiments/multimodal_output_portfolio/weighted_implicit_feedback_20261225/THEORY_ZH.md)；[对应实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a0aba521262405c5d91f99ee01d14c84868e449/experiments/multimodal_output_portfolio/weighted_implicit_feedback_20261225/weighted_implicit_feedback.py)。

本次新增的是合成接口 (2)–(4)、概率加权 joint-law 误差的接线 (5)–(8)，及已有控制误差结论在这些条件下的组装。它们尚未形成新增可执行科学资格；原数学核、旧试验与其他作者的执行结果均未改动。
