# 权重稳定性与精确 latent SOCP：独立数学审阅

日期：2026-12-19（America/New_York）。审阅者：hx_math。

审阅身份：

- weight_research 完整数学文稿 Git blob：1740a6d937f14730d07dcaf80dd80945f4779347。
- 作者的纯 JavaScript 常数代码 blob：8b076ac9f067937d7cb0a5b15773e2301ec77022。
- 对象为 V3 两事件四通道盒与新 exact-latent SOCP，不修改冻结 V3。

**结论：主体数学通过。** 曾发现“一般 exposed 行可直接取 B_y 方向”的表述需要修正；作者已在上述完整文稿中改为一般分离向量，等范数互异时才取 B_y。其余关键条件均已写入。以下给出独立核对、一个更紧 CE 界及预算边界反例。

环境离线，本次没有调用 shell、运行训练、数值资格、LP 或 SOCP。只读取 Git blob 并在 functions 的纯 JavaScript 中重算常数。作者文稿中的 27 文件训练态诊断与数值表来自离线前保存记录，本次不重新验证那些原始文件，也不把其摘要重造为新证据。

## 1. 物理 Jacobian 和 Gaussian 极值：通过

使用原 V3 盒：

\[
T=.5,\quad x_r=.17,\quad
x\in[.08,.35],\ \sigma\in[.45,.75],\
r\in[.26,.35],\ \kappa\in[.3,1.5].
\]

令 a=T-r，w=x/(\sigma\sqrt T)，v=(x+x_r)/(\sigma\sqrt a)。用 a 表示剩余时间，避免与后面的 sigmoid 归一化坐标混淆。四通道为

\[
F=(\kappa x^2,\ 2(1-w^2)\Phi(-w)+2w\phi(w),\
2\Phi(-w)+2\Phi(-v),\
w\phi(w)/T+v\phi(v)/a).
\]

对原解析 Jacobian 逐项核对：

\[
\begin{aligned}
&C_x=2\kappa x,\ C_\kappa=x^2,\\
&P_x=-4w\Phi(-w)/(\sigma\sqrt T),\
P_\sigma=4w^2\Phi(-w)/\sigma,\\
&M_x=-2\phi(w)/(\sigma\sqrt T)-2\phi(v)/(\sigma\sqrt a),\\
&M_\sigma=2[w\phi(w)+v\phi(v)]/\sigma,\quad M_r=-v\phi(v)/a,\\
&J_x=\phi(w)(1-w^2)/(\sigma T^{3/2})
+\phi(v)(1-v^2)/(\sigma a^{3/2}),\\
&J_\sigma=-[w\phi(w)(1-w^2)/T+v\phi(v)(1-v^2)/a]/\sigma,\\
&J_r=v\phi(v)(3-v^2)/(2a^2).
\end{aligned}
\]

其余项为零。时间幂、符号和 sigma 因子均正确。

定义

\[
c_0=\phi(0),\quad c_1=\phi(1),\quad
h_1=\sup_{t\ge0}|t(1-t^2)\phi(t)|,\quad
h_3=\sup_{t\ge0}|t(3-t^2)\phi(t)|.
\]

独立求导得到：

- t(1-t²)phi(t) 的导数为 (t⁴-4t²+1)phi(t)，临界点平方 2±sqrt(3)。两处绝对值约 0.132218762560348、0.325812749790599。
- t(3-t²)phi(t) 的导数为 (t⁴-6t²+3)phi(t)，临界点平方 3±sqrt(6)。两处绝对值约 0.550587839500820、0.149562235706640。
- 端点 0、函数零点及无穷远不产生更大值。
- sup |(1-t²)phi(t)|=phi(0)：负支极值为 2phi(sqrt(3))，小于 phi(0)。

因此作者使用的 h1、h3 正确。风险行使用 Mills 界也成立：

\[
\Phi(-w)=\int_w^\infty\phi(t)dt
\le {1\over w}\int_w^\infty t\phi(t)dt={\phi(w)\over w},\qquad w>0.
\]

原盒保证 w>0。进而 |P_x|<=4c0/(\sigma_min sqrt(T))，|P_sigma|<=4c1/\sigma_min。

## 2. 全局 G 界与多 population：通过

令 D=diag(.27,.30,.09,1.2)，G(z)=F(l+D sigmoid(z))。为避免符号冲突，下列 mathcal U 是物理导数上界矩阵，后文 R 是 latent 增量。

作者的逐项界 |D_theta F|<=mathcal U 独立重算如下：

| 行 | x | sigma | r | kappa |
|---|---:|---:|---:|---:|
| C | 1.05 | 0 | 0 | 0.1225 |
| P | 5.015018520424500 | 2.150850884614608 | 0 | 0 |
| M | 7.085573876783387 | 2.150850884614608 | 1.613138163460956 | 0 |
| J | 17.767724648782707 | 6.274912218189316 | 12.235285322240433 | 0 |

其中 a_min=.15、sigma_min=.45；每项来自前述精确导数、Gaussian 极值及三角不等式。

由 sigmoid'<=1/4，

\[
|D_zG|\le\mathcal U D/4.
\]

对任意向量 h，逐项有 |D_zG h|<=(mathcal U D/4)|h|，所以

\[
L_G\le\|\mathcal U D/4\|_2\le\|\mathcal U D/4\|_F.
\]

独立 JS 结果：

\[
\boxed{\|\mathcal U D/4\|_F=1.4624347853080537.}
\]

与作者 1.4624347853080535 仅有浮点末位差。符号式构成证明，小数是数值展示；本次未作区间算术认证，未来硬预算实现应使用有向上余量的常数。

G 若为多个 population 的直接拼接，其 Jacobian 为 block diagonal，欧氏 operator norm 取各 block 范数的最大值，**没有额外 sqrt(populations) 因子**。输入共享已经由 z=Ax 和 ||Delta A x|| 计入。该结论不覆盖另加 LayerNorm 或任意层间耦合。

## 3. 二阶矩与数据依赖编辑：通过，但条件不可省略

令信息集 D 包含全部训练/选择信息、随机种子、固定 readout 与已执行编辑。Delta A 可以是 D 的函数。一般正确形式为

\[
M_D=E[xx^T\mid D],\qquad
E[\|\Delta A x\|_2^2\mid D]
=\operatorname{tr}(\Delta A M_D\Delta A^T)
=\|\Delta A M_D^{1/2}\|_F^2.
\]

要求相应二阶矩有限。fresh x 独立于 D 时，M_D 等于固定的原始二阶矩 Sigma=E[xx^T]。非零均值时必须使用

\[
\Sigma=\operatorname{Cov}(x)+E[x]E[x]^T.
\]

作者已明确这一点。当前合成分布的独立 fresh 标准正态输入给出 Sigma=I，因此条件于训练所得编辑，期望 latent 扰动能量等于 ||Delta A||_F²。

若用 PSD 预算度量 M，只有 M=Sigma 或 Sigma≼M 时，||Delta A M^(1/2)||_F 才直接上界上述人口能量。若 M=LL^T，正确因子为 Delta A L；对称平方根没有转置歧义。

仅代入训练经验矩阵没有人口保证。12 样本、32 维输入下经验矩阵秩不足：可在其零空间取任意大的编辑，经验能量仍为零，而独立标准正态新输入的能量增大。需要另证人口矩阵支配关系或统计误差界。

已参与方法开发的 heldout 不能再被视为独立于全部开发信息的 fresh 输入。点态 Lipschitz 界仍成立，但不能把上述期望结论追认为独立泛化评估。

## 4. 固定 B/b 的 CE 预算：作者界通过，可进一步收紧

固定 B、bias 时，

\[
E[\|\Delta\mathrm{logit}\|_2^2\mid D]
\le\|B\|_2^2L_G^2\|\Delta A M_D^{1/2}\|_F^2.
\]

CE 的 logit 梯度 p-e_y 满足 ||p-e_y||_2<=sqrt(2)，所以作者给出的

\[
E[|\Delta\mathrm{CE}|\mid D]
\le\sqrt2\|B\|_2L_G\|\Delta A M_D^{1/2}\|_F
\]

正确。

可定义更紧的、对共同 logit 平移不敏感的固定读出常数

\[
\beta_B=\max_{y,j}\|B_y-B_j\|_2.
\]

因为

\[
B^T(p-e_y)=\sum_{j\ne y}p_j(B_j-B_y)^T,
\]

raw-feature 梯度范数至多 beta_B。因此还有

\[
\boxed{E[|\Delta\mathrm{CE}|\mid D]
\le\beta_B L_G\|\Delta A M_D^{1/2}\|_F.}
\]

此界逐标签成立，不要求 y 独立于 x。三个正交、范数20的读出行给出 beta_B=20sqrt(2)；32个范数20的行可用 beta_B<=40，或实际最大行差。

这些是**相对 anchor 的输出/损失变化预算**，不证明变化方向正确、风险低于 anchor、良好校准或有用的训练改善。若 B/b 同时修改，必须加入其变化项，不能继续套用只改 A 的公式。

累计约束 ||(A-A_ref)M^(1/2)||_F<=rho 可给出与步数无关的 anchor 预算；仅逐步限制增量没有同样的累计结论。

## 5. exact-latent SOCP：约束与整条路径均通过

设 Q 列正交归一，P=I-QQ^T、S=PX、K=S†。当前 Z=AX，p=sigmoid(Z) 逐坐标在 (0,1)。变量 R=Delta Z，J_G,i=D_zG(Z_i)。作者问题为

\[
\begin{aligned}
\max_{R,\gamma}\ &\gamma,\qquad \gamma\ge0,\\
R&=RKS,\\
\log{1-p\over2-p}\le R&\le\log{1+p\over p},\\
(B_{y_i}-B_j)J_{G,i}R_i&\ge\gamma\quad(\forall i,\ j\ne y_i),\\
\|[(A-A_{\rm ref})+RK]M^{1/2}\|_F&\le\rho .
\end{aligned}
\]

盒、row-space、margin 为仿射约束；向量化后的最后一项为标准二阶锥约束。有限盒也使 gamma 有界。当前 A 在预算球内时 R=0、gamma=0 可行。

### 精确半 slack

要求 sigmoid(z+r)>=p/2 且 1-sigmoid(z+r)>=(1-p)/2，利用逆 sigmoid 的单调性，恰好得到

\[
\log((1-p)/(2-p))\le r\le\log((1+p)/p).
\]

0 严格位于该盒内。alpha R 对 alpha∈[0,1] 仍在盒中，因此真实 sigmoid 后两侧 slack 至少保留一半。这是有限增量恒等变换，不是物理方向的一阶约束。

更保守的统一充分条件 |r|<=log(2) 也成立：两侧 slack 变化比均不小于 exp(-|r|)。作者的精确盒不需要该替代。

### 可实现性与保护

KQ=0，KX=KS；结合 R=RKS，

\[
\Delta A=RK,\quad \Delta AX=R,\quad \Delta AQ=0.
\]

因此 A_alpha=A+alpha RK 满足 A_alpha X=AX+alpha R、A_alpha Q=AQ。保护的是 span(Q) 上的当前 latent；若 AQ=A_ref Q，则保持 anchor 在该子空间的输出。

### 累计预算

当前点及 alpha=1 端点均在同一 anchor 球内时，范数凸性给出

\[
\|[(A-A_{\rm ref})+\alpha RK]M^{1/2}\|_F
\le(1-\alpha)\|(A-A_{\rm ref})M^{1/2}\|_F
+\alpha\|[(A-A_{\rm ref})+RK]M^{1/2}\|_F
\le\rho.
\]

所以保护、盒及累计预算对整条实际回溯路径成立，消除了早先物理一阶权重速度预算的有限步缺口。未来浮点实现仍要检查实际 slack、row-space/保护残差和累计范数。

这里限制在 Delta A=RK 的最小 Frobenius 范数实现族。对一般 M，不应额外声称它也在所有同 latent 效果的编辑中最小化加权风险范数。

## 6. 正 gamma 的条件性存在：通过

充分条件是：

1. S 满列秩，因此 KS=I。
2. 每例 J_G,i 可逆。
3. 每个真类行存在严格分离向量 v_i，即 (B_yi-B_j)v_i>0。
4. 当前 A 在累计预算球**严格内部**。
5. p 各坐标严格位于 (0,1)，样本和至少两个类别均有限。

令 R_i^0=J_G,i^-1 v_i。有限样本/类别给出共同严格正的最小线性 margin。盒在0附近有开邻域，预算当前有严格余量，因此充分小共同 c>0 使 R=cR^0 同时满足盒与预算；KS=I 使 row-space 自动满足。取 gamma 为缩放后的最小 margin 即得正可行解。

当前等范数互异读出可以直接取 v_i=B_yi^T：

\[
(B_{y_i}-B_j)B_{y_i}^T=\tfrac12\|B_{y_i}-B_j\|^2>0.
\]

一般 exposed 行不一定以自身为分离方向。一维 B_y=1、B_j=2 时 y 行 exposed，但 (B_y-B_j)B_y=-1；分离向量可取 v=-1。作者完整blob已明确修正。

S 非满列秩时必须直接满足相容方向约束，不能继续宣称任意逐样本目标可实现。重复冲突输入和 protected collision 仍可阻断正方向。

## 7. 严格预算内点不可删：一个精确反例

取单输入 x=1、Q为空、M=1、A_ref=0，当前 A=rho e_1，恰位于权重球边界。假设当前 J_G 可逆，固定两个读出行为

\[
v=J_G^{-T}e_1,\quad B_y=v^T,\quad B_j=-v^T.
\]

这两行等范数且互异，S 满列秩。严格 margin 约束要求

\[
(B_y-B_j)J_GR=2e_1^TR>0,
\]

即 R_1>0。但实际端点预算要求

\[
\|\rho e_1+R\|^2\le\rho^2
\quad\Rightarrow\quad 2\rho R_1+\|R\|^2\le0,
\]

排除 R_1>0。该构造可直接使用本盒在 z=rho e_1 处的可逆 J_G，因此不是仅由奇异算子造成的反例。

边界上可能存在可行下降方向，但没有一般保证。不能通过放宽原预算、改变保护目标或放松门槛将此真实停滞抹去。

## 8. 真实下降与范围

gamma>0 仅保证起点的所有真实 margin 导数为正。每例 CE 的导数为

\[
L_i'(0)=-\sum_{j\ne y_i}\pi_{ij}m_{ij}'(0)
\le-(1-\pi_{iy_i})\gamma<0.
\]

有限样本/类别和 G 光滑性给出充分小的共同正步长，使真实 margin、CE 和固定 Armijo 系数通过。仍须实际非线性回溯；局部存在性不保证有限候选网格或浮点下降 guard 能接受，也不保证8步、全局收敛或速度优势。

这里的优化结构不专属于 HCSN：对一般可微 G，只要相应点的 J_G 可逆（或存在所需可实现正 margin 方向），同样的 row-space、保护、范数球和局部下降论证成立。精确半 slack 盒来自有界 sigmoid 参数化；其他参数化需要其对应的精确可行域。HCSN 在本稿提供的是显式算子/Jacobian、可计算的全局常数及物理盒解释，不能据此宣称独有训练优势、统计优势或对 Transformer/BP 的速度优势。

本次可确认的进展是：**精确 latent 盒与累计二阶矩预算将半 slack、可实现性、保护及输出稳定性合入一个凸方向问题，真实 margin/CE 留给可审计回溯。**

未关闭：实测求解器费用和数值残差、预算半径的预先确定、非满秩/边界失败行为、未见任务上的选择与泛化、多层或全模态 credit assignment。本文没有运行或声称完成任何新 CPU 资格、HAR 训练或 SOCP 实验。
