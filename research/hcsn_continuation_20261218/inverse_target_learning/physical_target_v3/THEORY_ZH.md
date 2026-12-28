# Physical-target V3：可行物理目标、解析导数与受保护权重求解

## 结论与适用范围

本版本解决的具体问题是：V2 的固定 raw 输出射线可能在仍有其他下降方向时撞到物理参数盒边界。V3 在物理参数空间选择方向，将真实可行参数直接作为目标，再解析构造 latent 目标并解受保护线性权重问题。这里使用解析 Jacobian 和线性规划，**不是无导数训练**；没有反向传播计算图，也没有教师隐藏状态。由于 `theta_target` 是主动选定的已知量，物理参数的逆辨识不再必需。

结论是局部、有限样本、固定读出下的条件性监督 encoder 学习。V3 不证明大模型从零预训练、全局最优或 heldout 改善，也不把一次伪逆乘法时间当作完整训练时间。原 V1/V2 源码和结果保持不变，新包复用其只读数据工厂、原始前向算子及记账工具。

## 1. V2 的实测障碍

V2 已发布源提交为 `ff7e1d11a7bf8e9d0ab29d4f1115f286ee74fecb`，15 个冻结 case 执行完成，实际 14/15 gate 通过（8/9 正例、6/6 负控），原预期是 15/15。`seed_20261219_normalized_overcomplete` 在 6 次接受更新后停滞；原 gate 不作修改。

该 case 第 10 个训练样本、第 4 个 population 的 κ 为 `1.499999929523493`，上界为 1.5，归一化 slack 为 `5.87304225e-8`。物理 Jacobian 条件数约 188.14，加入 sigmoid 的 latent Jacobian 条件数约 `1.711e8`。这是逼近物理盒边界和 sigmoid 饱和的问题，不是物理四通道 Jacobian 已奇异。

固定 raw 方向在被接受步中不变，所以每个样本沿 `Y_0 + tau*d_y` 的一条射线前进。有界参数盒的像具有有限射线容量。任意小的局部可行步存在，不等于统一的正步长下界存在，也不等于该射线能持续下降。

保存训练态上的只读 LP 诊断找到另一方向：最坏样本的最小线性化 margin 增量为 1.0433，而原方向半 slack 步的最小 margin 增量仅约 `1.94e-8`。12 个样本的 LP 最小 margin 为 1.0433–5.7223，最大线性约束违反约 `2.22e-15`；解析 Jacobian 中心差分最大绝对差约 `1.25e-9`。诊断不更新权重、不使用 heldout。这是备选局部方向存在的证据，不是 V3 训练成功结果。见 `research/hcsn_audit_20261219/INVERSE_TARGET_STALL_GEOMETRY.json`。

## 2. 已知物理参数与解析特征

每个 population 的物理量为 `theta=(x,sigma,r,kappa)`，满足固定开盒 `l < theta < h`，本面板还固定 `T/2 < r < T`。定义

\[
s=T-r,\quad w=\frac{x}{\sigma\sqrt T},\quad
v=\frac{x+x_r}{\sigma\sqrt s}.
\]

原始四通道 `F(theta)=(C,P,M,J)` 为

\[
\begin{aligned}
C&=\kappa x^2,\\
P&=2(1-w^2)\Phi(-w)+2w\phi(w),\\
M&=2\Phi(-w)+2\Phi(-v),\\
J&=\frac{w\phi(w)}T+\frac{v\phi(v)}s.
\end{aligned}
\]

这些是仓库既有 raw two-event 算子，并非把金融论文全部 equity/default 系统直接等同神经元。本文件不新增金融对应关系主张。`operators.py` 在已知物理参数处计算同一 F；现有 `population.forward` 从 `A@X` 经 sigmoid 独立计算前向结果。每个候选保留二者，用原残差阈值比较。

令 `q=-4w Phi(-w)`，解析 Jacobian 为

\[
D_\theta F=
\begin{pmatrix}
2\kappa x&0&0&x^2\\
q/(\sigma\sqrt T)&-qw/\sigma&0&0\\
-2\phi(w)/(\sigma\sqrt T)-2\phi(v)/(\sigma\sqrt s)
&2[w\phi(w)+v\phi(v)]/\sigma&-v\phi(v)/s&0\\
\phi(w)(1-w^2)/(T\sigma\sqrt T)+\phi(v)(1-v^2)/(s\sigma\sqrt s)
&-[w\phi(w)(1-w^2)/T+v\phi(v)(1-v^2)/s]/\sigma
&v\phi(v)(3-v^2)/(2s^2)&0
\end{pmatrix}.
\]

多个 population 组成 block-diagonal Jacobian。计算这些导数是实际成本，保留计数和时间。V3 不调用 raw-to-physical 反解的 Brent 求根；parent inverse 被原前向模块导入只是软件依赖，不代表发生逆解。

**当前 chart 的可逆性。** 沿最后一列展开，先利用 `P_sigma=-(x/sigma)P_x` 消去三阶余子式，可得

\[
\det D_\theta F=
\frac{8x_r x^2 wv\Phi(-w)\phi(v)^2}
{\sigma^3\sqrt T\,(T-r)^{5/2}}>0.
\]

推导中两个简化项为 `M_sigma+(x/sigma)M_x=2*x_r*phi(v)/(sigma^2*sqrt(s))` 和 `J_sigma+(x/sigma)J_x=-x_r*phi(v)*(1-v^2)/(sigma^2*s^(3/2))`，代入即可得到上式。当前参数域 `x>0, x_r>0, sigma>0, T-r>0` 中各因子严格正，故每个 population 的 J 以及拼接 block-diagonal J 都可逆。正行列式不等于数值条件数有统一小上界；实际条件数仍逐样本记录。

## 3. 半 slack 的 margin LP 与可行性

对一个训练样本，设拼接维度为 m，`D=diag(h-l)`，归一化坐标 `s=(theta-l)/(h-l)`，固定读出 B、标签 y、`J_theta=D_theta F(theta)`。固定 `beta=1/2`，求

\[
\begin{aligned}
\max_{u,\gamma}\quad&\gamma\\
\text{s.t.}\quad &(B_y-B_j)J_\theta D u\ge\gamma,\qquad j\ne y,\\
&-\beta s\le u\le\beta(1-s),\qquad\gamma\ge0.
\end{aligned}
\]

所有错误类别都进入约束，不抽样。LP 返回后重算界和不等式残差，以及实际最小线性 margin `gamma_measured`。仅当求解成功、约束残差在固定容差内且 `gamma_measured>0`，才构造候选。LP 失败保留可用输入、矩阵、解前缀、错误和成本。没有另一个半径、备用方向或改标签回退。

**等范数互异读出的条件性可行性。** 若 B 的各行等范数且互异，则

\[
(B_y-B_j)B_y^T=\|B_y\|^2-B_jB_y^T>0\qquad(j\ne y).
\]

若物理 J 可逆且 theta 在开盒内，取 `u=c D^{-1}J^{-1}B_y^T`。每个坐标有正 slack，故存在足够小的 `c>0` 满足半 slack 盒约束，且全部线性 margin 仍严格正。LP 因而有 `gamma>0` 的可行解。这涵盖当前三类 orthogonal 和 32 类 equal-norm 读出，不是纯数值巧合。

**一般读出。** 要存在严格改善全部真实类别 margin 的 raw 方向，B_y 必须能被一个线性泛函从其他行中严格分离，即是该有限行集合凸包的 exposed vertex，且不存在与其相同的另一行。若该条件不成立，可能没有共同 margin 增长方向，V3 应诚实返回 `direction_rejected`。算法的局部下降论证只要求 LP 正方向校验；不要求实际显式求 J 的逆。

## 4. 真实物理目标与有限步内点保障

对预定 `alpha=1,1/2,...,2^-30`，构造

\[
\theta(\alpha)=\theta+\alpha D u,\quad
Y_{\rm target}=F(\theta(\alpha)),\quad
Z_{\rm target}=\log(\theta(\alpha)-l)-\log(h-\theta(\alpha)).
\]

不能把 `F(theta)+alpha*J_theta*D*u` 当精确 raw 目标；那条直线仍可能弯出 F 的像。V3 使用真实物理点的前向 F。

当 `0<alpha<=1`，LP 约束给出

\[
s(\alpha)\ge(1-\alpha\beta)s,\qquad
1-s(\alpha)\ge(1-\alpha\beta)(1-s).
\]

因此两侧 slack 至少保留原来一半，目标仍严格在盒内。精确实现的 k 次接受更新后，每个坐标两侧 slack 至少为初值的 `2^-k`。8 次更新的下界为初值的 `1/256`。这是有限步界，不排除 k 趋于无穷时的边界逼近。

实现逐候选检查目标和真实前向的最小两侧 slack 比，固定舍入容差 `epsilon=1e-12`，不 clipping；实际比值和最终 slack 全部保留。浮点验收的逐步下界为 `1-beta-epsilon`，k 步累计为 `(1-beta-epsilon)^k`。8 步浮点门不能直接声称精确的 `1/256` 下界，报告分别给出精确算术界、浮点门界和实测比值。

## 5. CE 局部下降与真实有限步验收

令 `m_j(alpha)=ell_y(alpha)-ell_j(alpha)`，`ell(alpha)=B F(theta(alpha))+b`。若 LP 的真实线性 margin 下界为 `gamma>0`，则

\[
m_j'(0)=(B_y-B_j)J_\theta D u\ge\gamma.
\]

交叉熵为

\[
L(\alpha)=\log\left(1+\sum_{j\ne y}e^{-m_j(\alpha)}\right).
\]

所以在起点

\[
\left.\frac{dL}{d\alpha}\right|_0
=-\sum_{j\ne y}p_jm_j'(0)
\le-(1-p_y)\gamma<0.
\]

这是起点局部结论。没有沿曲线的附加导数界时，不能将右侧当任意有限 alpha 的积分界。F 在开盒光滑，有限类别中全部起点 margin 导数严格正，所以存在足够小的正 alpha，使所有真实 margin 和每个样本 CE 改善。

批量平均导数界给出 `g=mean((1-p_y)*gamma)>0`。固定 Armijo 系数 `c=1/4`，存在足够小 alpha 满足 `old_mean_CE-new_mean_CE >= c*alpha*g`。V3 将其作为实际验收条件，并同时要求：

- 每个真实类别相对所有错误类别的实际 margin 增长超过固定 FP64 guard。
- 每个样本实际 CE 严格下降，平均 CE 下降超过原 `64*eps*max(1,old_mean_CE)`。
- 实际下降满足预定 Armijo 量，不仅累计更新次数。
- 原 row-space、latent、raw、logit 和保护残差容差全部通过。
- 目标和真实前向半 slack 检查通过。

数学上的“存在足够小 alpha”不保证 31 个固定候选包含可接受的浮点步长。全候选失败仍为真实停滞，不添更小候选、不放宽容差。beta 固定，不能为完成 8 步临时缩小物理半径。

## 6. 受保护 encoder 权重可实现性

使用既有线性权重编辑结构。输入矩阵 X，protected 输入基 Q 列正交归一，latent 为 `Z=A X`。定义

\[
P=I-QQ^T,\quad S=PX,\quad\Delta Z=Z_{\rm target}-AX.
\]

存在同时满足 `Delta A X=Delta Z` 和 `Delta A Q=0` 的编辑，当且仅当

\[
\Delta Z=\Delta ZS^\dagger S.
\]

可实现时，最小 Frobenius 范数解为

\[
\Delta A=\Delta ZS^\dagger.
\]

S 的列属于 Q 正交补，故 `S^dagger Q=0`，且 `S^dagger X=S^dagger S`，两个约束同时满足。S 满列秩是对任意有限目标可实现的充分条件；否则须逐次检查 projected row-space，不能把 ridge 后近似可行称精确可行。

保护范围是输入子空间 span(Q) 上 latent；固定同一 F/B/b 时输出也保持。它不是对所有旧样本或旧分布的自动保护。实际改动的是 encoder A，B 和 b 不变，与只拟合冻结 encoder 的 ridge readout 不同。

## 7. 负对照仍须失败

重复输入但冲突标签的两个样本具有同一输出。若两个目标分别严格提高各自标签相对另一标签的 margin，就要求同一个 margin 同时正向和反向提高，无法由共享 A 实现。目标通过真实 margin 检查后，应由 row-space 条件拒绝。

protected collision 输入属于 span(Q)。保护要求其 latent 不变，严格改善 margin 的目标也无法同时实现。两个负对照都应零更新、A 不变并留下 row-space 不兼容拒绝，不能删除或改成零目标。

## 8. 执行、成本与尺度边界

同一已看过的 3 seeds × 5 cases 是 V2→V3 配对开发回归，不是独立未见样本。8 步 gate 仅保留旧面板定义；实质评价需看 CE、margin、slack、失败率、heldout 变化和全成本。heldout 在 editor 终止后才进入评估，不参与 LP、目标、回溯或选择。

每个候选独立不可变 NPZ，同时包含 JSON 元数据和所有已计算数组；同名文件不可覆盖。最终 case summary 含顺序清单、SHA-256、大小及键名。被拒绝目标/参数、已计算权重/前向/损失全部保留；未到达阶段不伪造数组。避免原累计 NPZ 的二次重复压缩。

总时间包含 Jacobian、条件数 SVD、LP、全回溯、线性权重求解、前向、指标、压缩、hash 和 manifest。`qualification.py` 只用假数组验证正常/拒绝 bool、不可覆盖、数组写入快照、hash 可重建和关闭后拒写，不执行数据工厂、LP 或训练。

尺度限制仍然明显：任意目标的有限样本插值需要足够 projected-input 秩；每样本 LP 包含所有错误类别，词表级输出会增加优化成本；多层联合 credit assignment 尚未解决。解析算子没有自动把全模态大模型训练变成一次线性方程求解。
