# NDU 多模态输出组合：随机路由、计算时间与同时暴露

## 结论与范围

encoder 把同一请求的文字、声音、图片、视频及缺失模态标记变为前向状态初值，随后用递归 NDU 控制生成过程，这一建模路线成立。但“输出投资组合权重”必须通过真实状态转移定义。随机选择一条生成路径、给不同路径分配计算时间、同时组合多个过程的随机增量，是三个不同的控制问题。混同它们会改变风险项的曲率及最优策略。

本文证明有限步随机路由的端点最优性、稀疏跳转路由的同类结果、同时暴露扩散控制的凹性条件，以及无约束目标的显式解与不适定边界；另给出一个严格具有内部最优组合的双过程例子。所有命题均有直接证明。它们属于局部建模与优化结论，不能代替全局策略 verification 或真实大模型效果。

已有有限状态 NDU QVI 稿件为 `../finite_state_ndu_qvi_v1/THEORY_ZH.md`，冻结 SHA256 `6afc6650e4c16ae8b4a387be21f173023a136e7023cccf3a9c194215dae753b8`。本稿不改该稿，也不把其盒内价值收敛自动扩展为下面连续状态模型的最优策略取得。

## 1. 初值、请求、控制与转移

固定外部请求分布 \(\mu(dx)\)。对同一请求 \(x\)，encoder 的条件初值分布为 \(\kappa_\theta(dz\mid x)\)，确定性 encoder 是其 Dirac 特例。状态包括潜表示、各输出已生成的内容、剩余计算资源、时间和所需模态：

\[
S_0=(E_\theta(x,\mathrm{mask}),b_0,\mathrm{requirements}),\quad
a_t=\pi_\psi(t,S_t),\quad P^a(ds'\mid s).
\]

\(\pi_\psi\) 是控制策略，\(P^a\) 是该控制实际产生的联合转移。它们与请求分布 \(\mu\)、初值条件分布 \(\kappa\) 不同。优化 \(\kappa(\cdot\mid x)\) 必须保留同一个 \(x\) 的内容与质量要求；改动跨请求权重 \(\mu\) 可能仅增加容易请求的占比，不能据此认定同一输入的生成能力改善。

以下研究特定的局部 NDU 风险函数

\[
r(q)=\beta(\sqrt{1+q}-1),\quad q\ge0,\quad\beta\ge0.
\]

实际系统若采用其他风险函数，或让 \(\beta\) 随动作变化，需要针对实际形式重新验证曲率。参数可以依赖状态；以下各局部命题在一个固定状态点比较控制。

## 2. 有限步随机路由的端点最优性

### 命题 1：固定子价值下，NDU 对概率律混合是凸的

固定 \(h>0\)、公共 \(\beta\ge0\)，对有限二阶矩的标量子价值 \(Y\) 定义

\[
G_h(P)=\mathbb E_PY-h\beta\left(\sqrt{1+\operatorname{Var}_P(Y)/h}-1\right).
\]

令 \(P_\vartheta=\sum_{a=1}^m\vartheta_aP_a\)，\(\vartheta\) 属于概率单纯形，各 \(P_a\) 对应同一固定子价值函数。则

\[
G_h(P_\vartheta)\le\sum_a\vartheta_aG_h(P_a)\le\max_aG_h(P_a).
\tag{1}
\]

**证明。** 记 \(m_a=\mathbb E_{P_a}Y\)、\(q_a=\operatorname{Var}_{P_a}Y\)，\(\bar m=\sum_a\vartheta_am_a\)。全方差公式给出

\[
\operatorname{Var}_{P_\vartheta}Y
=\sum_a\vartheta_aq_a+\sum_a\vartheta_a(m_a-\bar m)^2
\ge\sum_a\vartheta_aq_a.
\]

平方根单调且凹，故

\[
\sqrt{1+\operatorname{Var}_{P_\vartheta}Y/h}
\ge\sqrt{1+\sum_a\vartheta_aq_a/h}
\ge\sum_a\vartheta_a\sqrt{1+q_a/h}.
\]

乘以 \(-h\beta\)，加上仿射均值与常数得第一项；加权平均不超过最大值得第二项。对任意两个概率律使用同一论证即为凸性定义。证毕。

若运行收益及费用为 \(\sum_a\vartheta_a\ell_a\)，公共折扣 \(\gamma_h>0\)，则

\[
T_h(\vartheta)=\gamma_h\{G_h(P_\vartheta)+h\sum_a\vartheta_a\ell_a\}
\le\sum_a\vartheta_aT_h(e_a)\le\max_aT_h(e_a).
\tag{2}
\]

因此完整单纯形上至少存在一个纯动作最优解。若可行域是带最低模态份额等限制的紧多面体，凸函数仍有极点最大解，但该极点可有多个非零分量。这一结论不否定多模态输出，只说明该随机路由参数化没有自动产生分散风险式的内部解。

比较时必须固定后续价值函数、动作集合、公共风险系数和折扣。将每个权重对应的重新训练网络值一起代入，或额外加入非仿射熵奖励，不满足上述条件。若随机动作在风险聚合前已被观察，并对动作条件值做线性平均，目标直接成为 \(\sum_a\vartheta_aT_h(e_a)\)，同样有纯动作最优解；这与合并全部子价值律后再聚合的式 (1) 是不同的信息结构。

## 3. 稀疏跳转与计算时间分配

### 命题 2：线性混合跳转强度的局部目标凸

固定状态 \(i\)、价值向量 \(v\)，定义

\[
m_a=\sum_{j\ne i}\lambda_{ij}^a(v_j-v_i),\qquad
q_a=\sum_{j\ne i}\lambda_{ij}^a(v_j-v_i)^2.
\]

若 \(\lambda_{ij}(\vartheta)=\sum_a\vartheta_a\lambda_{ij}^a\)、\(\ell(\vartheta)=\sum_a\vartheta_a\ell_a\)，且公共 \(\beta,\rho\ge0\)，则

\[
F_i(\vartheta;v)=\sum_a\vartheta_a(m_a+\ell_a)-\rho v_i
-\beta\left(\sqrt{1+\sum_a\vartheta_aq_a}-1\right)
\tag{3}
\]

对 \(\vartheta\) 凸，单纯形上存在纯动作最大解。

**证明。** 均值与收益仿射；风险率 \(q\) 仿射；负平方根凸。相加得到凸性；Jensen 不等式给出纯动作最大值的上界。证毕。

策略仍可随状态、时间、剩余资源切换纯动作，因而在不同阶段生成不同模态。命题不要求整条轨迹终生只用一个模态。

给独立生成器分配计算时间时，如果第 \(m\) 个过程运行 \(\vartheta_mdt\)，其时间变换噪声为 \(\sigma_m\sqrt{\vartheta_m}\,dW_m\)。独立驱动下

\[
\Sigma(\vartheta)=\sum_m\vartheta_m\sigma_m\sigma_m^\top,\qquad
q_v(\vartheta)=\sum_m\vartheta_m\|\sigma_m^\top\nabla v\|^2.
\tag{4}
\]

该风险率对时间份额线性，并非 \(\vartheta^\top Q\vartheta\)。成本、最低份额、批处理吞吐或非线性性能可以产生内部解，但应明确写进状态转移和目标，不能由“portfolio”这个名称替代。

## 4. 同时组合过程增量

设模态贡献已对齐到共同潜状态 \(z\in\mathbb R^d\)，以同一个 \(r\) 维 Brownian 驱动表示相关性：

\[
dZ_t=\left(b_0+\sum_{m=1}^M\pi_mb_m\right)dt
       +\left(\sum_{m=1}^M\pi_m\sigma_m\right)dW_t.
\tag{5}
\]

不同 \(\sigma_m\) 的方向表达正相关、负相关或独立分量；公共多维驱动不意味着所有模态强制使用相同的一维随机数。式 (5) 是同时暴露的一个具体定义，是否符合实际 decoder 更新必须由联合转移检验。

固定光滑 critic \(v\)，令

\[
Q_{mn}=(\sigma_m^\top\nabla v)^\top(\sigma_n^\top\nabla v),\qquad
S_{mn}=\operatorname{Tr}(\sigma_m\sigma_n^\top\nabla^2v).
\]

\(Q\) 是 Gram 矩阵，必半正定；\(S\) 对称，通常不保证半负定。Itô 公式给出 \(v(Z)\) 的方差率 \(\pi^\top Q\pi\) 和二阶均值漂移 \(\tfrac12\pi^\top S\pi\)。若收益为 \(\ell_0+a_\ell^\top\pi-c(\pi)\)，Hamiltonian 的控制相关部分为

\[
H_v(\pi)=a_v^\top\pi-c(\pi)+\tfrac12\pi^\top S\pi
-\beta(\sqrt{1+\pi^\top Q\pi}-1),\qquad
(a_v)_m=\nabla v^\top b_m+(a_\ell)_m.
\tag{6}
\]

求最大时可以略去与控制无关的 \(\nabla v^\top b_0+\ell_0-\rho v\)，但完整动态方程必须保留。全局控制还需要终端条件、状态约束、Stop/reset 费用及 encoder 初值分布。

### 命题 3：同时暴露 Hamiltonian 的凹性条件

令 \(Q\succeq0\)，\(r(\pi)=\sqrt{1+\pi^\top Q\pi}\)。则

\[
\nabla r=\frac{Q\pi}{r},\qquad
\nabla^2r=\frac Qr-\frac{Q\pi\pi^\top Q}{r^3}
\succeq\frac Q{r^3}\succeq0.
\tag{7}
\]

若可行域凸、\(c\) 凸且 \(S\preceq0\)，式 (6) 凹。若再有 \(\beta>0\)，且 \(Q\) 在可行域仿射包的非零切向方向上正定，则式 (6) 严格凹。对于非空紧凸可行域，另要求 \(c\) 在整个可行域上有限连续，此时最大值取得；在上述严格凹性条件下最大解唯一。

**证明。** 微分得到等式。半正定 Cauchy–Schwarz 不等式给出

\[
(u^\top Q\pi)^2\le(u^\top Qu)(\pi^\top Q\pi).
\]

由 \(r^2=1+\pi^\top Q\pi\)，

\[
u^\top\nabla^2r\,u
=\frac{r^2u^\top Qu-(u^\top Q\pi)^2}{r^3}
\ge\frac{u^\top Qu}{r^3}.
\]

所以 \(-\beta r\) 凹，并在上述切向条件下严格凹；加上仿射项、\(-c\) 与半负定二次项得到结论。连续性与紧性给出存在性，严格凹性给出唯一性。证毕。

若 \(c\) 二次可微，且整个可行域上 \(r(\pi)\le R\)，一个更一般的充分条件为

\[
S\preceq\nabla^2c(\pi)+\frac{\beta}{R^3}Q
\quad\text{对全部可行 }\pi.
\tag{8}
\]

这允许成本和风险曲率吸收一定的正 \(S\)。任意神经 critic 不保证式 (8)；仅凭 \(Q\succeq0\) 宣称完整控制子问题凹，会遗漏 Itô Hessian 项。

在上述凹性成立的单纯形上，若 \(c\) 可微，KKT 条件为：存在 \(\lambda\)，所有正份额分量满足 \(\partial_mH_v=\lambda\)，零份额分量满足 \(\partial_mH_v\le\lambda\)。这也是最优性的充分条件。预算和最低模态约束需要各自乘子，不能先投影无约束解后沿用其最优值。

## 5. 无约束显式解与不适定边界

### 命题 4：平方根风险的局部无约束解

假设 \(Q\succ0,\beta>0\)，令 \(S=0,c=0\)，在 \(\mathbb R^M\) 上考虑

\[
J(\pi)=a^\top\pi-\beta(\sqrt{1+\pi^\top Q\pi}-1),\qquad
\eta=a^\top Q^{-1}a.
\]

若 \(\eta<\beta^2\)，唯一最大解及值为

\[
\pi^*=\frac{Q^{-1}a}{\sqrt{\beta^2-\eta}},\qquad
J(\pi^*)=\beta-\sqrt{\beta^2-\eta}.
\tag{9}
\]

若 \(\eta=\beta^2\)，上确界为 \(\beta\)，任何有限 \(\pi\) 均达不到；若 \(\eta>\beta^2\)，目标无上界。

**证明。** 令 \(w=Q^{1/2}\pi\)、\(d=Q^{-1/2}a\)，目标为
\(d^\top w-\beta(\sqrt{1+\|w\|^2}-1)\)。固定 \(u=\|w\|\) 时最优方向平行于 \(d\)，剩下一维函数

\[
f(u)=\sqrt\eta\,u-\beta\sqrt{1+u^2}+\beta,\qquad u\ge0.
\]

当 \(\eta<\beta^2\)，\(f'(u)=\sqrt\eta-\beta u/\sqrt{1+u^2}\) 唯一零点为 \(u^*=\sqrt{\eta/(\beta^2-\eta)}\)；\(\eta=0\) 时直接得 \(u^*=0\)。代回得到式 (9)，严格凹性给出唯一性。当 \(\eta=\beta^2\)，\(f(u)=\beta[1+u-\sqrt{1+u^2}]<\beta\) 且趋于 \(\beta\)。当 \(\eta>\beta^2\)，渐近斜率 \(\sqrt\eta-\beta>0\)，故无上界。证毕。

实际的非负份额、算力预算、最低质量和有界控制应求约束版本。平方根风险远端只线性增长，省略约束可能不取得最大值或无上界。若 \(Q\) 仅半正定，收益在其零空间有非零方向，也可直接无界。这些都是模型适定性问题。

## 6. 严格内部最优组合的双过程例子

取

\[
Q=\begin{pmatrix}1&-3/4\\-3/4&1\end{pmatrix},\quad
a=(1/2,1/2),\quad\beta=1/2,\quad S=0,\quad c=0.
\]

\(Q\) 特征值为 \(1/4,7/4\)，故正定。令 \(\pi=(t,1-t),0\le t\le1\)，则

\[
q(t)=1-\tfrac72t+\tfrac72t^2,\qquad
H(t)=1-\tfrac12\sqrt{1+q(t)}.
\]

\(q\) 唯一最小点为 \(t=1/2\)，值为 \(1/8\)，而端点值为 \(1\)。因此

\[
H(1/2)=1-\frac3{4\sqrt2},\quad
H(0)=H(1)=1-\frac1{\sqrt2},\quad
H(1/2)-H(0)=\frac1{4\sqrt2}>0.
\tag{10}
\]

严格收益来自相关增量的同时组合。如果仅在两条相同均值和边际方差的路径间随机选择，混合后的边际方差仍为 \(1\)，不会变为 \(1/8\)。本例是解析对照，没有调用训练器或采样器，不能标记为真实多模态模型实验。

## 7. 对训练、推理与 HIA 的实施要求

首先在契约中明确动作控制路径概率、生成器计算时间、联合潜状态增量系数，或它们的有约束组合。各自使用真实转移律。固定四等份只是一个基线；动态份额必须随请求、剩余预算、输出进度与后续价值变化。

同时暴露模型需要同一请求的联合输出数据及交叉协方差。分别评估四个模态后拼接四个边际方差，不能确定 \(Q_{mn}\) 的非对角元。语义、空间或时间对齐也应进入共同状态与终端质量；数值相关性不能替代语义一致性。

在固定外部 \(\mu\) 下，训练目标可写为

\[
\max_{\theta,\psi}\;\mathbb E_{x\sim\mu}
\left[\int V^{\pi_\psi}_\theta(0,z,b_0,\mathrm{requirements}(x))\,
\kappa_\theta(dz\mid x)\right].
\]

需要配合真实终端内容质量、跨模态一致性、所需模态、时间与资源约束。对固定 critic，若式 (8) 成立，可解有界凹控制子问题，再做 policy/value 更新；否则必须保留非凸求解误差。encoder、动力学、critic、policy 的联合神经参数学习并不会因一次策略改进子问题凹而整体凸化。权重直接编辑也须验证修改后的转移与终端表现，不能从式 (9) 获得网络权重的闭式最优值。

推理应实际推进 forward state、扣除已用预算、再求下一步动作。Stop/reset、重生成和模态切换需要明确费用及可执行规则，不能在内部与外部聚合重复计费。HIA 可实现联合矩、平方根界、Hamiltonian、约束求解与 KKT 残差、预算更新、Stop/reset 的原生算子，并核对同语义参考实现。机器码后端本身不会补足未知交叉协方差、全局策略证明或神经训练收敛证明。

## 8. 下一组实验的可判定目标

固定外部请求、总预算与终端评价后，分别实施：

1. 随机路由：固定联合原子，核对式 (1) 的混合值与全部纯动作值，保留不应出现内部严格改进的对照。
2. 时间分配：核实际时间变换下式 (4) 的线性方差率；吞吐与性能非线性分别测量。
3. 同时暴露：先复核式 (10) 的精确最优份额与严格收益，再对同输入联合轨迹估计真实 \(Q\)。
4. critic 曲率：保留 \(S\)，验证式 (8) 或明确非凸；加入 \(S\) 破坏凹性的对照。
5. 动态组合：对比固定份额、最优静态份额、动态有界份额；报告终端质量、一致性、费用、NDU 与最优性残差。

本稿尚无新增云端实验记录。另一组 36 项连续极限有限关系任务与上述控制语义实验不同，不能借用其 actual。

## 参考文献与取证范围

Robert C. Merton (1971), “Optimum consumption and portfolio rules in a continuous-time model,” *Journal of Economic Theory*, 3(4), 373–413. DOI: [10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531(71)90038-X)。[出版社页面](https://www.sciencedirect.com/science/article/pii/002205317190038X)。本轮核对出版社题名、作者、卷期、页码、DOI 元数据及公开预览；未取得全文，不声称全文已审。

式 (1)–(10) 的假设与证明全部在本文给出。Merton 文献作为连续时间投资组合控制的概念背景；其金融市场假设或结论没有被直接当作多模态模型已经获得最优性的证据。
