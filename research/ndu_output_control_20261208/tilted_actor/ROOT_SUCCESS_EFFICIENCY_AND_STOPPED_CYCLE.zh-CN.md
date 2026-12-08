# Root-success 的效率反例与 stopped-cycle 梯度

结论：root-success 的正确期望、有限成本和 L2 界均不推出训练效率。下面给出同一目标、同一完整 root 成本口径下的精确反例，以及不更改接受 law 的另一个 stopped-cycle 估计器。当前 `62575c…` / `13613cc…` native 候选保持原样；新估计器需要独立 profile，特别是达到 cap 时不再保证整个梯度为零。

## 1. 同目标比较与成本口径

一个完整 iid root 返回 `(X,S)`，`0<a≤X≤1`，`ES=0`，`q=EX`，`d=E[XS]=∇q`。独立接受 coin `B|root~Bernoulli(X)`，首次成功索引为 τ。原估计器 `G=-S_τ` 的目标是 `g=-d/q=∇log(1/q)`。

比较采用固定参数点上的 `Var(G) × E[完整 root 数]`，即以完整 iid 估计器平均时的工作归一化方差。每个 scored root 和 value-only root 暂按相同单位成本计算；不利用后者实际可能更便宜的优势。这不是 native wall-time 测量或 SGD 学习曲线预测。root 内成本可与成功相关；全部失败 root 计费，不能只比较成功 root。

## 2. 两动作的最小反例

令 `Y∈{-1,+1}`，`P(Y=+1)=sigmoid(φ)`，在 `p=1/2` 处完整 score 为 `S=Y/2`。固定 payoff `X=c+εY`，取 `c=3/4, ε=1/100`。于是 `q=c,d=ε/2`，且

\[
\operatorname{Var}(G)=\frac{1-\epsilon^2/c^2}{4},\qquad E\tau=1/c.
\]

合法常数 baseline 给 `D=(X-c)S=ε/2`，每个样本都相同。另用完全独立的完整 value-root 流产生 `M~Geom(q)`，返回 `-MD`，仍估计同一个 `g`，而

\[
\operatorname{Var}(-MD)=\frac{\epsilon^2(1-c)}{4c^2},\qquad
E[\mathrm{cost}]=1+1/c.
\]

因此原方案与该独立方案的工作方差比为

\[
\frac{c^2-\epsilon^2}{\epsilon^2(1-c^2)}
=\frac{89984}{7}\approx12854.8571.
\]

这个反例不需要从真实模型得到精确 q；独立几何查询产生其倒数。baseline c 是已声明常数，只用于中心化，不作为未知 q 的 plug-in。`ε→0` 时目标梯度趋零，原估计器的方差趋于 `1/4`。

## 3. 真正 proper-pair 的反例

令 target 固定为 `T=+1`，两输出 `Y1,Y2` 条件 iid Bernoulli，同样在 `p=1/2`。冻结 kernel

\[
k_\lambda(u,v)=1-\lambda\mathbf1\{u\ne v\},\qquad0<\lambda\le1.
\]

其二点 Gram matrix 的特征值是 `λ,2−λ`，严格正定且 characteristic；值在 `[0,1]`。它是合法的冻结 proper kernel，不是把 kernel 参数作为本次优化变量。完整 pair score 是 `S=(Y1+Y2)/2`，canonical reciprocal payoff 为

\[
X=\frac{5-k(Y_1,T)-k(Y_2,T)+k(Y_1,Y_2)}6
=\frac23+\frac\lambda3\mathbf1\{Y_1=Y_2=-1\}.
\]

于是 `q=(8+λ)/12,d=-λ/12`。原 success-only 梯度和 baseline `D=(X-2/3)S` 加独立 `M~Geom(q)` 分别满足

\[
\operatorname{Var}(G)=\frac{32+12\lambda}{144q^2},\qquad
\operatorname{Var}(-MD)=\frac{\lambda^2(7-4q)}{144q^2}.
\]

成本分别为 `1/q` 与 `1+1/q`，工作方差比是

\[
\boxed{\frac{144(8+3\lambda)}{\lambda^2(13-\lambda)(20+\lambda)}.}
\]

当 `λ=1/100`，该比值精确等于 `12848000000/288811≈44485.8402`。此例完全保留两条 iid 生成、同一个 proper-pair 目标、同一个 log H 梯度及完整失败成本。它证明严重低效可能发生，不证明所有 law 下 root-success 都更差。

## 4. 有限 N 下比较同一个 primitive

令 `r=1-q,f_N=1-r^N`。success-only 在 N 次全失败时返回零，目标为 `f_N g=∇Φ_N(q)`，`Φ_N(q)=Σ_{n=1}^N(1-q)^n/n`。独立方案使用 `M_N=min(M,N)`，全失败也返回计数 N；则 `-M_N D` 恰有同一均值。

\[
E M_N=f_N/q,\qquad
E M_N^2=\frac{2-q-r^N[2+(2N-1)q]}{q^2}.
\]

写 `A=E[XS²]/q,v=ED²`，两者方差分别为

\[
\operatorname{Var}(G_N)=f_N A-f_N^2(d/q)^2,
\quad
\operatorname{Var}(-M_ND)=vEM_N^2-f_N^2(d/q)^2.
\]

完整成本为 `f_N/q` 与 `1+f_N/q`。同 `N=8`，二动作例工作方差比为 `12863.4096`，proper-pair 例为 `44547.3121`。所以此差距不是比较不同 cap 目标造成的。

## 5. 合法的 score 与接受 coin 控制变量

记 `I_j=1{τ≥j}`。可加入 `Σ_{j≤N}I_j α_j S_j`，其中 α_j 只依赖过去或当前 fresh 完整数据 `(x,T)`，并满足相应可积性。因为 `E[S_j|过去,当前数据]=0`，该项均值为零。它不能依赖自己的本次生成轨迹、X 或 score，再冒称普通 score baseline。例 `α_j=X_j` 会把原估计器期望直接消为零。

另有不同机制的合法零均项：给定整份 root，`E[B_j-X_j|root]=0`。于是

\[
-\sum_{j≤N}I_jB_jS_j
+\sum_{j≤N}I_j(B_j-X_j)S_j
+\sum_{j≤N}I_jb_jS_j
=-\sum_{j≤N}I_j(X_j-b_j)S_j. \tag{1}
\]

第一项就是原 success-only 输出；第二项用接受 coin 的条件均值，第三项用合法 score baseline。这里没有把 stopping time 固定后做简单 Rao–Blackwell；stopping time 本身包含 coin，不能据此宣称方差必降。

## 6. 任意正确 root 导数的 stopped-cycle renewal

更一般地，每份 iid root 返回 `(X,D)`，`ED=d=∇q`，不要求 D 与 X 独立，也不要求 `D=XS`。接受 coin 在给定 root 后独立。定义

\[
G_N^{cycle}=-\sum_{j=1}^{\min(\tau,N)}D_j.
\]

第 j 个 root 与此前失败事件独立，故

\[
E G_N^{cycle}=-\sum_{j=1}^N r^{j-1}d=-f_Nd/q=\nabla\Phi_N(q).
\]

无限版本若 `E||D||<∞`，总绝对一阶矩至多 `E||D||/q`，所以同理得到 `∇log H`。这可组合既有正确的固定 schedule generator D，但没有自动证明动态 generator 的全图 D。原 kernel/codec/text 导数资格仍是前置条件。

二阶矩令 `V=E[DDᵀ],a=E[(1-X)D],m_n=EG_n`，`A_n=E[G_nG_nᵀ]`。从 `G_n=-D+(1-B)G'_{n-1}`，有

\[
m_n=-d+r m_{n-1},\qquad
A_n=V-a m_{n-1}^T-m_{n-1}a^T+r A_{n-1}.
\]

取 `h_N=f_N/q`、`L_N=(h_N-Nr^{N-1})/q`，其中 `N≥1`，得到

\[
A_N=h_NV+L_N(ad^T+da^T),\quad
\operatorname{Cov}(G_N)=A_N-h_N^2dd^T.
\]

无限版本的标量或向量 trace 方差为

\[
E\|G-EG\|^2=\frac{E\|D\|^2}{q}
+\frac{2a\cdot d-\|d\|^2}{q^2}. \tag{2}
\]

交叉项保留 cost/acceptance 与 D 的相关性，不能用独立 geometric multiplier 的二阶矩代替。对 proper-pair `X≥1/2,q≥2/3`，写 `v=E||D||²`，由 `||a||≤√v/2,||d||≤√v`，得到所有固定 N 及无限版本的充分界

\[
E\|G_N^{cycle}\|^2≤v/q+v/q^2≤15v/4.
\]

当前全部失败 root 已经保存 X 与 score 时，可以只用这些原字节重算式 (1)，无新增神经调用。但这是新的派生分析和新梯度 profile：cap 全失败时一般非零；不得写回原 success-only packet。选择 baseline、方法或报道指标如看过同一资格结果，必须如实说明，不能把事后筛选说成预注册独立验证。

## 7. 接既有 own-excluded proper gradient

既有 proper 文稿已经证明：记 `a_i=E_text k(Y_i,T),b=E_text k(Y1,Y2)`，actor-only 的合法 own-excluded root 导数为

\[
D_{own}=\{(b-a_1)S_1+(b-a_2)S_2\}/6.
\]

这不是本次新发现。给定 data 与另一条轨迹，自己的完整 score 均值为零；因此扣除另一轨 target 项是合法的。新的部分仅是把该 root D 放进第 6 节的停止组合。直接与 `D_center=(X-2/3)(S1+S2)` 比较，

\[
G_{own}^{cycle}=G_{center}^{cycle}
+\sum_{j≤\min(\tau,N)}\{(1-a_{2,j})S_{1,j}+(1-a_{1,j})S_{2,j}\}/6.
\]

两路径的 score 必须是真正各自完整的 actor score，不能用 joint score 任意拆分。对冻结 actor、每条路径至多 H 个 score 且每步范数≤B，`E||S_i||²≤HB²`，由 `|b-a_i|≤1` 和平方三角界，`E||D_own||²≤HB²/9`。所以

\[
\boxed{E\|G_{own,N}^{cycle}\|^2≤5HB^2/12.}
\]

这是一个充分二阶矩界，不是所有 law 下相对其他估计器的方差支配。

在第 3 节二值例，`D_own` 于 `(++,+-,-+,--)` 分别为 `(0,-λ/12,-λ/12,-λ/6)`。可直接算得

\[
v=\lambda^2/96,\quad a=-\lambda(2-\lambda)/72,\quad
\operatorname{Var}(G_{own}^{cycle})=\frac{\lambda^2(16-5\lambda)}{3456q^2}.
\]

同例普通 centered-cycle 的方差为 `λ²(7-λ)/(432q²)`，成本均 `1/q`。这些改进发生在该明确 law，不取代实际四祖先/真实媒体的资格，更不能证明最终训练或最优控制收益。

## 8. 实际精确核验与决策

`root_success_efficiency_reference.py`（122 行，SHA `efb03c1236377f165c80c233fc1a0d731fcf3a4f4379b8043a79fbd084725ced`）已经实际完成 Fraction 核验；结果 SHA `dcceb9a29649f0114b4d477c5bf28644bbd2f27a0d91eed48de6320d091a0e32`。它只含上述两个 law、N8 的逐 root coin 分支二阶递推、合法 score-CV / cycle 均值、非法当前 X baseline 反例及常数 payoff 极限；没有随机采样、神经、optimizer、provider 或扩大有限网格。

独立增量 `own_excluded_cycle_reference.py`（72 行，SHA `c2c73abd6a0fa2de17ef5fe621fb87973fdb9955c4fb1f52be4e1afe55d1245f`）也实际通过同一个 proper-pair law 的逐 outcome identity、N8 条件 coin 矩递推、闭式 renewal 二阶矩及上界。结果 SHA `5dacd56d998e34b957461c3fff3ace5f90ab757f7a3bdae203a19093bf212847`，没有改写第一个参考的源码或原结果。

因此 root-success 应作为正确性与归一化接口候选，不应仅凭无 critic / 无偏 / L2 宣称训练默认。未来方法比较至少保持同一 Φ_N 或明确说明目标尺度差异，计入全部失败 root、数据、评分、codec、backprop 与留存成本，并在预先声明的独立数据上比较梯度误差、工作方差和实际优化效果。原 18-update 三臂不因本推导改变。
