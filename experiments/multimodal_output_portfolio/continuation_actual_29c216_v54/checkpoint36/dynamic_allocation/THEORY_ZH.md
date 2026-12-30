# 从条件输出组合到动态 NDU：价值差传播与时间尺度一致性

## 0. 所解决的接口

本稿连接两个已经分开的对象：固定 state / critic / W 的四模态连续 allocation 目标，以及包含 Flow、Reset、Stop 的递归 NDU。目的是给出能够核算的全局初始价值差，而不把单个 Hamiltonian 的条件凹性解释成神经参数 W 的全局凹性。

依赖原件：

- 完整 shared-W 图源 manifest：f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca；其 dependencies/derivation/THEORY_ZH.md 第 2–4 节已证明 G+ 的概率对偶、现金可加性、保序性与有限 fuel 图。
- 四模态联合 law manifest：39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467。
- 条件 allocation manifest：3dd6aca0d67a10204e8ee3c2dc7c5b2b218785dd0325964cdcb93a8b622909cf；其全单纯形 gap、统一系数误差 E 和真实条件 regret g+2E 已分别推导。

本稿是新的条件数学推导。文中的常数必须由对应源码、状态域或原件取得。没有以证明稿替代实际时间缩放、模型导数界、共享 actor 的可实现性或硬输出质量。

## 1. 同一策略的 Bellman residual

固定 W、输入、目标、外部任务权重、费用、状态转移、概率 law 和合法动作域。令 n 是一个完整信息状态：物理状态、原始及已提交输出、预算、剩余 Flow/Reset 次数、entry 标记等均属状态。所有合法边指向严格较低整数 rank。

动作值写成

\[
T_{n,a}v=c_{n,a}+\lambda_{n,a}\,
G_{n,a}\bigl(v_{j(n,a,1)},\ldots,v_{j(n,a,m)}\bigr),
\quad 0\le\lambda_{n,a}\le1. \tag{1}
\]

G 是固定参考 law 下的 G+，或 Reset 的恒等映射。Stop 是没有 child 的已确定值。概率及费用可以依赖 n、a；但在比较不同 continuation 向量 v 时不能暗中改变。当前 profile 的 Flow 有 λ=4/5，Reset 有 λ=1，Stop 的 child 敏感度为0。

任取一个在全部相关状态定义的可行策略 π。策略不能观察尚未实现的 atom。记其真实递归值为 Fπ，完整矩形策略类的最优值为 F*，并定义

\[
r_n=\sup_{a\in A_n}T_{n,a}F^\pi-F^\pi_n\ge0. \tag{2}
\]

非负性来自 π(n) 本身也是合法动作。式(2)比较的是所有当前动作，之后都按同一个 π 继续。它不能由只看已选 Flow 内部的 allocation gap 替代。

G+ 保序且现金可加，所以

\[
|G(v)-G(w)|\le\|v-w\|_\infty. \tag{3}
\]

证明：令 ε=‖v−w‖∞，则 w−ε1≤v≤w+ε1；保序及现金平移给 G(w)−ε≤G(v)≤G(w)+ε。

### 定理1：有限 fuel 图的误差传播

若每个相关节点有真实上界 0≤r_n≤ε_n，终端值精确，则令

\[
E_n=
\epsilon_n+\sup_{a\in A_n}
 \lambda_{n,a}\max_{j\in{\rm child}(n,a)}E_j,\qquad
E_{\rm terminal}=0, \tag{4}
\]

其中无 child 的项定义为0。于是

\[
0\le F^*_n-F^\pi_n\le E_n. \tag{5}
\]

证明按 rank 归纳。由单调性 F*≥Fπ。设所有 child 已满足界，则

\[
\begin{aligned}
F^*_n-F^\pi_n
&=\sup_a T_{n,a}F^* -F^\pi_n\\
&\le \sup_a T_{n,a}F^\pi-F^\pi_n
 +\sup_a\lambda_{n,a}\max_j(F^*_j-F^\pi_j)\\
&\le \epsilon_n+\sup_a\lambda_{n,a}\max_jE_j.
\end{aligned}
\]

这正是式(4)。若终端也存在误差，可用已证明的终端误差作为边界，而不能仍设0。证毕。

式(4)覆盖所有可能被竞争动作访问的状态，而非仅 π 的实际选中路径。完整离散图可以逐点核对；连续状态域必须有统一界或覆盖整个域的有向区间关系。有限训练样本不能自动提供这种覆盖。

### 较紧的概率加权形式

G+=min_q(q·v+penalty(q))。对每个当前动作，在 Fπ 的 child 向量上取一个真正的最优 qπ,a。因它对 F* 的问题也可行，

\[
G(F^*)-G(F^\pi)
\le\sum_jq^{\pi,a}_j(F^*_j-F^\pi_j).
\]

故式(4)中的 max_j E_j 可以换成 Σqπ,a_j E_j。q 必须对应同一当前动作及 Fπ continuation；不能借用另一个 W、另一条 law 或只属于已选动作的 q。若 q 尚无有效数值界，保守的 max 形式仍成立。

### 本 profile 的明确常数

若各非终端 residual 都≤ε，最多 f 次 Flow、k 次 Reset，Flow 折扣均为 λ，且 Reset 不恢复 Flow 配额，则

\[
E_{\rm root}\le
\left(k+\sum_{j=0}^{f-1}\lambda^j\right)\epsilon. \tag{6}
\]

每条路径的 residual 乘以前序 Flow 折扣的乘积；把全部 Reset 排在 Flow 之前只会增大这些非负权重，得到该上界。Stop 的精确终端值不新增 residual。

当前 f=2、k=1、λ=4/5，得到 Eroot≤14ε/5。rank=2t+k 给终止性，但直接用 rank 上界5ε较松；14ε/5使用了真实两类边的折扣区别。Reset 不能被当作另一条折扣 Flow。

## 2. 根输入组合与固定任务分布

固定外部 μ，根目标为 Uπ=Ginit,μ(Fπ_1,…,Fπ_s)。由于同一根 G 保序且1-Lipschitz，

\[
0\le U^*-U^\pi\le\max_i E_i. \tag{7}
\]

若 qπ,init 是该根在 Fπ 上的真正最优对偶概率，同一比较进一步给

\[
U^*-U^\pi\le\sum_iq^{\pi,\rm init}_iE_i. \tag{8}
\]

这里根最优值要求所比较的逐状态策略可以共同实现。对一个受限共享神经 actor，矩形 Bellman 最优值仍可作上界；没有 actor 可实现性证明时，不能把等号或 Bellman 最优策略直接赋给该 actor。

式(7)与(8)要求两边使用相同 μ。同一次训练中改变外部任务权重会改变目标；固定 μ 的后验评价也不能被描述为已按固定 μ 反向训练。encoder 改变初始状态的作用属于状态及 W 链，不能与改任务分布混为一谈。

## 3. 条件 allocation gap 进入 residual 的准确位置

设在同一个 n 和同一个 Fπ continuation 下，某个 Flow 家族的真实动作值 A(α) 满足

\[
|A(\alpha)-[d+\kappa H(\alpha)]|\le\eta,\qquad
\alpha\in{\cal A}\subseteq\Delta_4,\quad\kappa>0. \tag{9}
\]

d与κ不依赖α。若源码求解的是近似系数目标 Hhat，已有全域误差 |H−Hhat|≤E，且返回可行 αhat 并给出

\[
\sup_{\alpha\in{\cal A}}\widehat H(\alpha)
-\widehat H(\widehat\alpha)\le g,
\]

那么

\[
\sup_\alpha A(\alpha)-A(\widehat\alpha)
\le \kappa(g+2E)+2\eta. \tag{10}
\]

证明：先用一次 η 将 supremum 从 A 移到 d+κH，再分别用 H 与 Hhat 的两次误差 E，最后用返回点的另一 η。κ保留为正因子。证毕。

式(10)只控制该 Flow 家族。要得到式(2)的 ε_n，仍须比较 Stop、Reset 和其他所有合法 Flow 家族。若通过各家族的完整 upper 与所选可行策略的 lower 做选择，可以直接使用总 upper−选中 lower；有预算 mask 时，LMO 必须使用同一真实可行域。

若 H 的系数来自已近似的 critic，E 必须对整个当前动作域有效。若式(9)来自小步长一致性，η还包含有限步残差；若来自实际离散模型的直接等式，则可设η=0，但必须先证明等式。没有这些接口时，H 的 gap 仍只是条件 Hamiltonian 的 gap。

### 对两种常见 shortcut 的排除

第一，只有已选 Flow 内部优化良好，不能证明 Reset 或 Stop 不更优。第二，把 continuation 换成错误 critic 后，即使精确最大化其 H，也不能控制真实动态 regret：两条路线的后续值可相差任意大。这不是增加一次局部优化迭代能消除的误差；它对应式(9)与统一 E 缺失。

## 4. interval backward 形式

不用显式累加统一 ε，也可对完整有限图进行上下界归纳：

1. 对每个 action，使用 child 的可行策略下界得到 action 的可行下界。
2. 对所有 action 的 child optimal upper 使用单调 T，并对连续 allocation 求真正的全域 upper。
3. 选择一个可行 action 及其已定义 child policies，得到 Ln；取所有 action upper 的上包络得到 Un。

于是 Ln≤Fπ_n≤F*_n≤Un，根实际 gap≤Un−Ln。必须保留 upper 的含义：某条已选策略自己的 upper 不是全部策略的 optimal upper。当前已冻结保存诊断器里的 action-optimal upper 与 own-policy upper 区分，正是这一接口的前提。

这一做法所需要的 source/normal/同目标关系与式(4)相同。区间没有覆盖到的 action、general-state coefficient 或错误重用的 terminal quality，都不能由区间运算本身修复。

## 5. 物理步长与风险尺度

为把离散 G+ 连接到连续输出过程，物理步长 δ 与风险参数 h 必须明确关联。考虑当前 state x 的冻结一步模型

\[
X'=x+\delta b(x,\alpha)+\sqrt\delta\,\Sigma(x,\alpha)\xi,\qquad
E[\xi]=0,\quad E[\xi\xi^T]=R. \tag{11}
\]

给定 c>0、β≥0，使用风险参数 h=cδ：

\[
{\cal G}_\delta(v)=G^+_{p,c\delta,\beta}(v).
\]

在未截断区域，其显式形式为

\[
E[v]+c\delta\beta
\left(1-\sqrt{1+\frac{\operatorname{Var}(v)}{c\delta}}\right). \tag{12}
\]

这沿用既有 G+ 概率对偶；不把一般负导数的裸均值-方差表达式当作全局单调算子。

设 φ∈C³，在所有一步线段上 ‖Dφ‖≤M1、‖D²φ‖≤M2、‖D³φ‖≤M3，并有 ‖b‖≤B、‖Σξ‖≤S，对全部合法 α 一致成立。记

\[
q=(D\phi)^T\Sigma R\Sigma^T D\phi,\quad
K_\delta=M_1B+\tfrac12M_2(B\sqrt\delta+S)^2.
\]

### 引理2：均值与方差的明确 remainder

由三阶 Taylor 及 Eξ=0，

\[
\left|\frac{E[\phi(X')]-\phi(x)}{\delta}
 -b\cdot D\phi-\tfrac12\operatorname{tr}
 (\Sigma R\Sigma^T D^2\phi)\right|
\le R_m(\delta), \tag{13}
\]

其中

\[
R_m(\delta)=\tfrac12M_2B^2\delta+
\tfrac16M_3\sqrt\delta(B\sqrt\delta+S)^3.
\]

证明：一次项的均值为δb·Dφ；二次项的噪声部分为δ trace/2，交叉项因均值0消失，漂移平方余项≤M2δ²B²/2；三次余项≤M3(δB+√δS)³/6。除以δ即得式(13)。

另写 φ(X')−φ(x)=√δ Z+e，其中 Z=Dφ·Σξ、EZ=0、|Z|≤M1S。二阶 Taylor 给 |e|≤δKδ。因此

\[
\left|\frac{\operatorname{Var}(\phi(X'))}{\delta}-q\right|
\le 2\sqrt\delta M_1S K_\delta+\delta K_\delta^2. \tag{14}
\]

证明：展开 Var(√δZ+e)。交叉项为2√δ E[Ze]，其绝对值≤2δ^{3/2}M1SKδ；Var(e)≤E[e²]≤δ²Kδ²。无需假设噪声对称或第三矩为0。

对 q≥0，函数 cβ(1−√(1+q/c)) 的导数绝对值≤β/2。故由式(13)和(14)，

\[
\left|\frac{{\cal G}_\delta(\phi(X'))-\phi(x)}{\delta}
-{\cal H}_0[\phi](x,\alpha)\right|
\le R_m(\delta)+\frac\beta2
\left(2\sqrt\delta M_1S K_\delta+\delta K_\delta^2\right), \tag{15}
\]

其中

\[
{\cal H}_0[\phi]
=b\cdot D\phi+\tfrac12\operatorname{tr}(\Sigma R\Sigma^T D^2\phi)
+c\beta(1-\sqrt{1+q/c}). \tag{16}
\]

式(15)以 G+=G0 为前提。下面的条件保证它。

### 小步长的严格正对偶权重

对全部 atoms，|φ(X')−φ(x)|≤M1(δB+√δS)，所以 child 值范围≤2M1(δB+√δS)。裸公式的权重满足

\[
q_i^0\ge p_i
[1-2\beta M_1(\delta B+\sqrt\delta S)]. \tag{17}
\]

因此只要括号严格正，正参考支持上的 q0 全正，G+=G0，式(15)成立。这是一个可检查的步长条件；β=0时不需要该条件。即使较大步长不满足它，G+ 的保序性与式(3)仍成立，只是不能继续使用未截断的式(12)推导该步的误差。

四模态原 law 的标准化 ξ 分量在规定 u 域内满足 |ξi|≤√15。若 Σ=D diag(α)、α∈Δ4，则可取 S≤√15 maxi‖Di‖。这使用了真实 law 的有界支持，不假设四个分量独立。

## 6. 条件 Merton Hamiltonian 的来源

设 b=b0+Σαi bi，Σ=D diag(α)，并固定当前 φ。置

\[
s=D^TD\phi,\quad Q=\operatorname{diag}(s)R\operatorname{diag}(s),\quad
B_{\rm quad}=R\circ(D^TD^2\phi D).
\]

于是 q=αᵀQα，而扩散二阶项为αᵀBquadα/2。加上线性收益、运行费用与与α无关的项，就得到 allocation 包中的 H。

这使输出“组合”的数学含义明确：α控制各模态对同一次前向状态演化的贡献以及它们的联合风险。它不是把四份互不相关的最终答案作静态加权。若实际生成器的概率 R、驱动 D 或 critic 在同一次 α 搜索中随 α 改变，这个固定系数 H 需补齐依赖，不能继续使用原凹性证明。

Q总为PSD。Bquad≤0需要当前状态的相应 critic 曲率条件；该条件不由 encoder 存在、NDU 命名或多模态结构自动推出。费用凸且Bquad≤0时，已有条件求解器才能提供整个Δ4上的凹优化gap。

## 7. 三种风险时钟极限与折扣

令风险参数为 hδ，而物理增量仍为δ。对 Var(v)=δq+o(δ)，未截断风险项除以δ的主要量为

\[
\beta\frac{h_\delta}{\delta}
\left(1-\sqrt{1+\frac{q}{h_\delta/\delta}}\right).
\]

固定β时：

| hδ/δ 的极限 | 风险生成元 |
| --- | --- |
| c∈(0,∞) | cβ(1−√(1+q/c)) |
| +∞ | −βq/2 |
| 0 | 0 |

第二行由有理化根差直接得到；第三行使用等价式
−βq/[1+√(1+q/(hδ/δ))]，q=0时三者均为0。较大范围的一般余项与截断状态仍须核查；表格不是任意未受控机器程序的极限定理。

折扣同样需要缩放。用 λδ=e^{−ρδ} 或 (1+ρδ)^{-1}，得到生成元中的−ρφ。若始终固定λ=4/5而令δ→0，则等价速率−log(λ)/δ发散，不能宣称逼近同一个有限ρ的连续控制问题。

现有 f4 有限实验使用已绑定的物理 ticks、risk_h=1/4 和 Flow 除数5/4。它是一个明确定义的有限模型；其参数没有因本稿而改变。把该实验解释为一族δ→0的数值方案，还需要实现上述一致缩放及对应原件。

## 8. Stop、Reset 与连续控制方程的条件形式

在有限剩余 Reset 次数k、固定非负事件费用K以及真实 reset 映射R下，形式上的时间相关障碍方程为

\[
\max\left\{
H_{\rm stop}(t,x)-V_k(t,x),\
V_{k-1}(t,Rx)-K(t,x)-V_k(t,x),\
\partial_tV_k+\sup_\alpha[
{\cal H}_0[V_k]-\ell-\rho V_k]
\right\}=0. \tag{18}
\]

k=0时删除Reset项，终端边界及预算合法域需单独绑定。Reset费用作为事件费用，不能为了数值步长变小而随意乘δ；运行费用则按δ缩放。实际 reset 携带原输出并回到同一个 encoder origin，这些都是Rx的一部分。

式(18)在所列光滑条件下解释了对应生成元。粘性解收敛还需要边界条件、适当比较原理、一致稳定界、单调空间插值（如使用网格）、控制求解误差随δ消失等。Barles–Souganidis 的标准条件明确包含比较原理；单凭一份局部 Taylor 展开不能跳过它们。有限 fuel 使 Reset 按k连接较低层，有利于逐层建立问题；无限即时循环需要额外适定性，不能沿用这里的有限 rank 证明。

对于实际 hard codec、阈值触发或 first-passage 界面，φ 的全域 C³ 不应假定。式(13)–(17)可用于光滑 test function 的局部一致性审查；事件界面的实际转移及边界方案仍需独立处理。

## 9. 执行接口及可闭合检查

后续记录需逐项绑定：

- 状态 / W / continuation-policy / external-μ / law / fee / action-mask 身份。
- 当前 Flow 的可行α、条件全域gap g、统一系数界 E，以及式(9)的κ、η及其来源。
- Stop与Reset的真实同目标值界、全部竞争家族upper。
- finite rank 与每条边的真实λ；禁止恢复已耗预算或凭重置恢复Flow次数。
- 同一π的residual上界及式(4)或概率加权版本的逆拓扑传播。
- 物理δ、risk_h、discount、运行费用和事件费用的实际缩放。
- 实际IEEE词部署的可行性及额外坐标漂移界，不能仅保存实数理想α。

这些字段可由独立保存消费者验证，不必重新生成模型轨迹。但未曾保存的竞争动作、缺失的uniform bound或未执行的HIA过程，不能由消费者补造。

## 10. 原始文献关系

Merton 的连续组合选择给出了动态资源配置的控制问题背景；Duffie–Epstein 的随机微分效用提供递归效用与广义 HJB 的理论背景。这里具体的 G+、有限 fuel、输出状态及条件 allocation 是项目自身定义，本文不把它们冒称为经典文献已经证明的 Hepta 定理。

- R. C. Merton, “Optimum Consumption and Portfolio Rules in a Continuous-Time Model,” Journal of Economic Theory 3 (1971), 373–413. https://doi.org/10.1016/0022-0531(71)90038-X
- D. Duffie and L. G. Epstein, “Stochastic Differential Utility,” Econometrica 60 (1992), 353–394. 作者保存原文：https://people.bu.edu/lepstein/files-research/SDU1992.pdf
- G. Barles and P. E. Souganidis, “Convergence of approximation schemes for fully nonlinear second order equations,” Asymptotic Analysis 4 (1991), 271–283. https://doi.org/10.3233/ASY-1991-4305

上述引用支持背景及数值方案的一般条件。本稿式(4)、(6)、(10)、(13)–(17)的具体常数由本文列出的假设直接推导，尚待独立同行审阅。

