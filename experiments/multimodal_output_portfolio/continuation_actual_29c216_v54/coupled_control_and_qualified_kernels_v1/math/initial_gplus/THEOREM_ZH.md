# 随机 encoder 进入初始 G+：伴随边界、law 路径与有效误差界

## 身份与原目标的明确区别

本稿是独立数学扩展，未执行任何新模型、encoder、求解、FD 或 reader，也不改变冻结 c886 源、数据、梯度或接受门。c886 的精确定义仍是

\[
J_{\rm old}(\theta)=\nu_\theta^T V_K^\pi(\theta).
\]

它对初态随机性取外层期望。原 `jl_adjoint.gradient_study` 正确使用顶层种子 nu 和直接项 `N^T V_K`，其中 `N=partial_theta nu`。如果另注册“初始随机性也经过递归风险聚合”的目标，这两个边界都必须更改；仅把显示出来的 scalar J 换成 G+，仍用旧伴随，不是新目标的梯度。

本稿先给有限 encoder law、固定部署策略和固定偏好参数的完整一阶公式及可验证误差界。它不把合成 nu 当成真实 encoder，不替代状态充分性、生成 law 识别或语义保真证明。

## 1. 新初始步的精确定义

固定输入 x 和有限有序初始状态 `i=1,...,n`。encoder 给出规范化 law `nu_theta(i|x)>0`，其 Jacobian 为 `N_i,d`，每列满足 `Σ_i N_i,d=0`。参数 theta 可以同时影响 encoder 和后续 generator；下文的 B 必须包含后续转移中所有共享参数路径。

给定同一固定部署策略 pi，后续有限 rank 递归值记为 `V_0,...,V_K`。新初始目标 U 定义为

\[
\Phi_0(U)=G^+_{\nu_\theta,h_0,\beta_0}(V_K(\theta))-c_0(\theta),
\quad
\Phi_0(u)=(1+h_0\rho_0)u+h_0\lambda_0\log\cosh u,
\tag{1}
\]

其中 `h0>0,beta0>=0,rho0>lambda0>=0` 在本稿内固定，c0 是明确的初始费用。若只要初始 G+ 而没有额外时间/费用步，可直接规定 `Phi0(u)=u,c0=0`，不虚构一次物理时间流逝。两种选择必须在新 profile 中写明。

在隐式初始步的情形令

\[
D_0=\Phi'_0(U)\ge m_0=1+h_0(\rho_0-\lambda_0)>0.
\]

若采用上面单独定义的 `Phi0=identity`，则改用 `D0=m0=1`；不能在恒等映射情形仍借用未实施的时间折扣。

后续策略始终固定。硬 argmax 重选后的最优值通常是分段光滑的；本稿没有把固定策略导数当成任意 tie 点的唯一最优值梯度。

## 2. 初始 G+ 的两个不同导数

令 q 是初始 G+ 的唯一最优风险调整概率。对 `beta0>0`，记

\[
t=\sqrt{\beta_0^2-D_\nu(q)/h_0}>0.
\]

概率约束算子的球边界不能为最优：向 nu 混合 epsilon 时，线性项改变为 O(epsilon)，惩罚改善为正 O(sqrt(epsilon))。所以 t 严格正。最优 q 唯一，因为固定正 nu 下的球内惩罚严格凸。

对任意规范化 law 切向 `dnu`（总和为0），有

\[
dG^+=q^T\,dv+g^T\,d\nu,
\qquad
g_i=\frac{1-(q_i/\nu_i)^2}{2t}.
\tag{2}
\]

g 可以加任意共同常数，因为 `1^T dnu=0`。证明直接对固定 q 的目标微分：

\[
D_\nu(q)=\sum_i q_i^2/\nu_i-2\sum_iq_i+\sum_i\nu_i,
\quad
d_\nu D=\sum_i[1-(q_i/\nu_i)^2]d\nu_i,
\]

惩罚对 D 的导数恰为 `1/(2t)`；对 v 的导数为 q。最优 q 的导数不应再额外添加一次，这是最优化 envelope，而不是忽略 q 的依赖。

这里一阶公式不要求 q 的正支持在附近保持不变。说明如下：在 nu 严格正的邻域，最优点都属于同一个紧概率 simplex。任意参数收敛序列的最优点子列极限可行；旧严格球内最优点在新参数下仍可行，所以最优值的上下极限相同，唯一性给出 q 连续。于是邻域内最优点保持一个严格球内余量。将最小化限制到包含这些最优点的固定小紧邻域后，目标对参数光滑；以两端各自最优点夹住差商，即得(2)。因此即使某个 q_i 恰为0，一阶 envelope 仍有效；二阶导数及某个单一 active-set 区间公式则未必连续。

若 `beta0=0`，单独采用 `q=nu,g=v`，不得把 t=0 代入(2)。若某个 nu_i=0，(2)也不能直接使用；必须采用固定支持的切向版本或另证单侧 law 导数，不能让除零被伪装为“该梯度为0”。

### 已证完整支持域的简化

若整个局部值盒满足 `beta0 span(v)<1`，则

\[
\mu=\nu^Tv,\quad \sigma=\sqrt{1+\operatorname{Var}_\nu(v)/h_0},
\quad q_i=\nu_i\left[1-\frac{\beta_0(v_i-\mu)}{\sigma}\right]>0,
\]
\[
g_i=v_i-\frac{\beta_0(v_i-\mu)^2}{2\sigma}.
\tag{3}
\]

式(3)的 g 与(2)只差共同常数 mu，law 切向完全相同。它适合复用 c886 已审的 `local_intervals` 算术思路，但参数、初始 nu、值盒和每条保存记录必须显式绑定新的初始步。

裁剪为零的 q_i 只会消除该坐标的 **value 路径**，并不允许删掉相应 encoder logit 的整个梯度；规范化 law 改变还会影响其他坐标的质量。应先计算完整 `N^T g`，而非按 q 的mask直接把最终参数梯度清零。

## 3. 正确的初始伴随边界

对后续固定策略，令 `W_k=partial_theta V_k`，且

\[
(I-A_k)W_k=B_k+R_kW_{k-1},\qquad M_k=I-A_k.
\tag{4}
\]

A 是同 rank 子值导数，B 是固定子值时后续 law/直接费用的参数导数，R 是真实降 rank 的传递。固定 Stop 行为零；固定 reset 目的地/费用时 R 为原精确映射，A/B为零。若后继让 reset 目的地或费用可训练，其直接导数必须计入 B，不能沿用这个零值约定。

由(1)(2)，

\[
\nabla U=a_0+W_K^Tb_0,
\quad b_0=q/D_0,
\quad a_0=(N^Tg-\nabla c_0)/D_0.
\tag{5}
\]

所以新伴随系统为

\[
M_K^Tz_K=b_0,
\qquad M_k^Tz_k=R_{k+1}^Tz_{k+1},
\]
\[
\boxed{\nabla U=a_0+\sum_{k=0}^K B_k^Tz_k.}
\tag{6}
\]

证明只需把(4)逐 rank 代入 `W_K^T b0`，用上述转置方程逐层抵消；每个 lower-rank 路径恰计一次。没有再把 `N^T V_K` 与 `N^T g` 同时加入，也没有把 q 依赖的全导数重复加入(2)。

当初始目标退化为旧外层期望（`Phi0=identity,c0=0,beta0=0`），(5)恰恢复 `b0=nu,a0=N^T V_K`。一般 beta0>0 时则不相同。

一个不需执行的纸面检查：取初始 `nu=(1/2,1/2)`、`v(theta)=(-1+theta,0)`、`h0=1,beta0=1/2,Phi0=identity`。在 theta=0，完整支持成立，真实导数为

\[
q_0=\tfrac12+\frac1{4\sqrt5}>\tfrac12.
\]

仍用旧 nu 作为反向种子会给出1/2，漏掉非零初始风险路径。此例不代表 c886 的任何实际输出。

## 4. 伴随质量与跨 rank 的有效误差传播

假设真实矩阵满足

\[
A_k\ge0,\quad \|A_k\|_\infty\le\gamma<1,
\quad R_k\ge0,\quad A_k\mathbf1+R_k\mathbf1\le\mathbf1.
\tag{7}
\]

这是原固定 Stop/flow/reset 行的性质；不是凭借“存在收缩”就自动成立的跨 rank 假设。由非负 Neumann 逆得 `M_k^{-1}>=0`、`||M_k^{-T}||_1<=1/(1-gamma)`。又因 `R_k1<=M_k1`，

\[
M_k^{-1}R_k\mathbf1\le\mathbf1,
\quad \|R_k^TM_k^{-T}\|_1\le1.
\tag{8}
\]

由于 q 总质量为1，`||b0||1=1/D0<=1/m0`。展开伴随链时，只有最后左侧的一个 M 逆贡献 `1/(1-gamma)`，其余传递均可按(8)配对。因此每层

\[
\|z_k\|_1\le\frac1{m_0(1-\gamma)},
\quad \sum_k\|z_k\|_1\le\frac{K+1}{m_0(1-\gamma)}.
\tag{9}
\]

不能把每次 reset 误乘一个流时间折扣；这里不增长的跨层常数来自(7)(8)，而非虚构的 reset 折扣。

现在设保存近似系统为 `Ahat,Bhat,bhat0,ahat0,zhat`，R仍为完全相同的精确映射。给出有效界

\[
\|A_k-\widehat A_k\|_\infty\le\delta A_k,
\quad \max_s\|(B_k-\widehat B_k)_{s,:}\|_2\le\delta B_k,
\quad \max_s\|(B_k)_{s,:}\|_2\le C B_k,
\]
\[
\|b_0-\widehat b_0\|_1\le\delta b_0,
\qquad \|a_0-\widehat a_0\|_2\le\epsilon a_0.
\tag{10}
\]

必须保留所有保存线性残差：顶层 `rhat_K=Mhat_K^T zhat_K-bhat0`，其余 `rhat_k=Mhat_k^T zhat_k-R_(k+1)^T zhat_(k+1)`。令

\[
\eta_k=\|\widehat r_k\|_1+\delta A_k\|\widehat z_k\|_1,
\qquad
E z_k=\frac{\delta b_0+\sum_{j=k}^K\eta_j}{1-\gamma}.
\tag{11}
\]

则 `||z_k-zhat_k||1<=Ez_k`。证明是将真实和保存转置方程相减，把每层矩阵误差与残差作为注入项，再展开为向下 rank 链；每个注入沿途都使用(8)，最终只经过一个左侧 M 逆。顶层 rhs 误差 delta b0必须传到每一低层，不能沿用旧 nu 精确时的零值。

对保存梯度 `ghat=ahat0+Σ Bhat_k^T zhat_k`，得到

\[
\boxed{
\|\nabla U-\widehat g\|_2\le
\epsilon a_0+\sum_{k=0}^K
\left(\delta B_k\|\widehat z_k\|_1+C B_k E z_k\right)
+\epsilon_{\rm sum}.}
\tag{12}
\]

其中 epsilon_sum 是保存最终乘加的有效舍入界；若像 c886 一样用完整 Fraction 精确乘加，它可明确为0。若使用浮点，则不能继续写0。每行1范数上界可保守替代这里的行2范数，使全部界只用有理数加乘。

如果近似 R也改变，必须增加 `delta R_(k+1) ||zhat_(k+1)||1` 注入并重新核真实(7)；本稿的简单(11)不能掩盖该误差。也不能用保存近似 Ahat 的合法性代替真实 A 的区间资格。

## 5. 初始两项误差如何有限验证

不能只报旧 `C_N E_V`。初始风险同时改变 q、g，且可改变 D0，故至少新增 delta b0和epsilon a0。一个可直接实现的保守方案如下。

先由后续独立值核得到每个 `V_K,i in [L_i,U_i]`。完整支持条件对整个盒成立时，用 pairwise variance 非负表达式、外向有理 sqrt 和区间除法求得所有 q_i、g_i 的区间；规范化 nu及N每列总和必须精确核验。若盒可能跨 clipping 边界，应采用全部可行 active-set 区间的并包，或直接核新的最优 q/KKT 包围；不能拿中心点mask批准整个盒。

利用 G+ 的单调性和 Phi0 的递增性包围 U，继而包围 `D0 in [dL,dU]`，要求 dL>0。对 lambda0=0，D0是精确常数 `1+h0 rho0`；若 lambda0>0，机器实现还需独立有向 logcosh/tanh/反函数包围。当前 c886 的 sqrt/Fraction 内核并未自动提供这些超越函数实现。

对每个分量直接构造

\[
I b_i=I q_i/[d_L,d_U],
\qquad
I a_d=\left(\sum_i I N_{i,d}\,I g_i-I(\partial_d c_0)\right)/[d_L,d_U].
\]

选保存的 bhat、ahat 后，取

\[
\delta b_0=\sum_i\max_{x\in I b_i}|x-\widehat b_i|,
\quad
\epsilon a_0=\sum_d\max_{x\in I a_d}|x-\widehat a_d|.
\tag{13}
\]

后一1范数保守覆盖需要的2范数。这样避免未声明的概率/风险/隐式根相关性假设；区间宽一点也不改变有效性。q_i的真实总和为1用于(9)，但不要求独立区间中点恰好规范化。N若来自近似encoder VJP，必须有其真实区间 `I N`；只有数值相等/一次FD不能提供这个资格。

可利用 `Σ_i N_i,d=0` 改算 `Σ_i N_i,d(g_i-g_ref)` 来收紧 law 项，但该切向等式必须实际验证。若保存N列和有误差，需要显式保留共同基线乘该误差，不能人为消去。

## 6. 初始值的模型误差与梯度误差不是同一项

在同一有序有限状态集上，假设待比较的两组值都位于同一宽度M的区间，G+ 已有统一 TV 界

\[
|G^+_\nu(v)-G^+_{\nu'}(v)|
\le \min\{M,(M+\tfrac12\beta_0M^2)\,TV(\nu,\nu')\}.
\]

所以同一 h0/beta0/Phi0 下，

\[
|U-U'|\le\frac{\|v-v'\|_\infty+
\min\{M,(M+\tfrac12\beta_0M^2)TV(\nu,\nu')\}
+|c_0-c'_0|}{m_0}.
\tag{14}
\]

这是 **有已知 TV 前提的值误差界**。它既不从训练损失自动给出 TV，也不控制 encoder Jacobian误差；值接近并不推出梯度接近。后者需要(10)(13)中的独立导数与局部区间条件。c886 合成 law 的精确Jacobian不能迁移为真实encoder全模型梯度的资格。

### 与当前 c886 常数相容的一项明确纸面实例

可另注册 `h0=1/2,beta0=1/4,Phi0=identity,c0=0`，只给原 top value 增加一次风险聚合，不虚构新增流时间。对当前 `V_K in [-27/25,0]` 和 `nu_i>=5/32`，有 `beta0 span<=27/100<1`，且全域

\[
q_i\ge\frac5{32}\left(1-\frac{27}{100}\right)=\frac{73}{640}>0.
\]

因此本项实例无需裁剪分支或新增超越函数核，只需初始 q/g 的有理区间与sqrt包围。若选 `bhat0=qhat`、`ahat0=N^T ghat_initial`，令 delta_q为各q区间半径/舍入偏差之和、delta_g为g的最大分量偏差，则可直接采用

\[
\delta b_0=\delta_q,\qquad
\epsilon a_0\le\tfrac38\delta_g,\qquad
E z_k=3\left(\delta_q+\sum_{j\ge k}\eta_j\right).
\]

这里3/8是原N全部元素绝对值之和的保守上界，3来自原gamma=2/3；并未把原数学求解次数或旧reader准入自动带给新增初始计算。这个实例只给出可实现范围，未修改或运行 c886。

## 7. 固定支持、移动 latent 与学习参数的边界

上面的 W_k 是固定有序状态表示上的总参数导数。如果真实 encoder 还让初始状态坐标 `z_i(theta)` 移动，则实际值 `v_i(theta)=V_theta(z_i(theta))` 还含

\[
\partial_\theta v_i=\partial_\theta V_\theta(z_i)
+\nabla_zV_\theta(z_i)\,\partial_\theta z_i.
\]

第二项必须通过 q_i/D0 加权进入同一总链；不能只用概率Jacobian N。若 hard codec/quality/state indexing 使该路径不可微，应另用可证明的 law 导数或单侧/分段规则，不能直接补一个未经资格化的连续梯度。确定性 encoder 对应单一状态，G+退化为该状态值；这是单独的 pathwise 接口，不是把(2)中的零概率分母硬设为零。

本稿固定 h0/beta0/rho0/lambda0。如果后继也训练这些偏好/时间参数，必须增加它们的直接导数与误差记录，不能暗中把这些可变项冻结。例如 beta0>0时固定p/v的 envelope有 `partial_beta G+=h0(1-beta0/t)`；隐式Phi的参数变化也有自己的负号项。这与生成质量导数是不同路径，需分别归因。

初始随机性经 G+ 处理也不自动消除“把初态质量移向容易状态”的问题。若研究主张是改善固定输入下的生成 law，应继续保留固定初态/固定语义对照和明确费用；初始 law 的可训练性必须有真实模型含义。本文不能用新的风险聚合替代这个科学判断。

## 8. 最小后继实现和验收清单

独立新 profile 至少需要：一个明确初始聚合值核；同一初始 q/g/D 的完整保存区间；`bhat0,ahat0,delta b0,epsilon a0`；顶层真实rhs和所有lower转置关系；按(11)(12)更新的误差账；相同固定策略的独立值FD两端；旧J与新U分别命名的实际接受门。旧c886 producer/reader任何一件都不应就地替换。

新saved reader可以只核已保存概率、KKT或完整支持条件、所有平方/区间关系、矩阵乘积残差和(11)—(13)，无需重新消元或策略迭代。它必须拒绝把原 nu seed 的数据声称为新 q/D seed。还应保留两条负控制：旧nu seed遗漏初始风险；只保留q对应value路径而遗漏完整 `N^Tg`。

对一个固定量化后的实际位移 Delta，`ghat·Delta > epsilon_g ||Delta||2` 只保证同一点真实一阶方向为正，不保证有限步U提高；没有有效平滑常数时，仍须用候选U下界严格高于共同旧基线上界。若还要求旧J不降，须另保留旧J自身的端点门，不能用新U代替。

**当前完成的是以上有限模型的扩展证明与待实现合同。没有新source运行、初始G+实际、真实encoder导数准入或接受结果；所有这些actual均为null。**
