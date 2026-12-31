# 受控 HCSN 到联合输出 NDU：链式方向、有限步误差与接口合同

状态：SOURCE_ONLY_DRAFT_REVIEW_REQUIRED。本文给出有限 Markov 表示下的组合推导；没有运行候选、参考、模型、训练、HIA emit 或求根。独立审阅与实际资格分别记录。

## 1. 要接通的对象

控制参数方向用标量 \(s\in[0,\tau]\) 表示，实际生成时间间隔为 \(h\ge0\)。在同一个已固定的动作、可见历史和输出语义下，设
\[
G_s=G+sD,\quad b_s=b+s\dot b,\quad E_s=E+s\dot E,\quad C_{y,s}=C_y+s\dot C_y.
\tag{1}
\]
\(G_s\) 是 \(N\) 状态的行生成元；\(b_s\) 是初始概率行向量；\(E_s(j,y)\) 是给定末状态的**完整联合观察**概率，按 \(y\) 归一。每个 \(C_{y,s}\) 的系数在 \([-M,0]\)，\(M>0\)。

此表示有实质前提：实际生成器必须采用这些转移和 emission，或另有真实核与它们之间的误差界。First-passage/reset 的有限状态化还需证明 Markov 充分性，必要时加入年龄、剩余预算及持续 context。单通道解析 flow 或预测概率表不能自动给出这个前提。

一个 \(y\) 可以包含文本/声音/图像/视频的共同输出、付费事件、失败、停止及下一次实际揭示信息。所有依赖共同创新的分量在同一 \(y\) 中；不能擅自把模态边际相乘。隐状态 \(j\) 仅用于后验计算，不因此对 actor 提前公开。

固定参数/动作/版本时，
\[
P_s=e^{hG_s},\quad K_s(i,j,y)=P_s(i,j)E_s(j,y),\quad
m_s(j,y)=\sum_i b_s(i)K_s(i,j,y).
\tag{2}
\]
这与已冻结 JointDirection 的轴顺序 [old_state][next_state][joint_observation] 一致。令 \(q_y=\sum_jm(j,y)\)，正质量时 \(p_y=m_y/q_y\)，\(v_y=p_y^\top C_y p_y\)。两矩及方差为
\[
\mu=\sum_yq_yv_y,\quad S_2=\sum_yq_yv_y^2,\quad V=S_2-\mu^2.
\tag{3}
\]
零支持按已审 mass-adjoint 的可行右方向定义，不能填入虚假的普通 posterior。

## 2. 生成元方向的真实时间公式

以下范数 \(\|A\|_\infty=\max_i\sum_j|A_{ij}|\)，向量用 \(\ell^1\)。记 \(d=\|D\|_\infty\)。由于 \(P_s\) 是随机矩阵，\(\|P_s\|_\infty=1\)。

**命题1。** 对所有保持 (1) 合法的 \(s\)，
\[
F_s:=\partial_sP_s=\int_0^h e^{(h-r)G_s}D e^{rG_s}\,dr,\quad
\|F_s\|_\infty\le hd,\quad
\|\partial_s^2P_s\|_\infty\le h^2d^2.
\tag{4}
\]
证明：对矩阵指数作一次 Duhamel 微分即得积分。第二次微分给有序二重单纯形上的两倍积分；该区域面积 \(h^2/2\)，每个被积算子的范数不超过 \(d^2\)。端点导数取合法右方向；有限矩阵指数本身解析。

令 \(e=\|\dot E\|_\infty\)。对张量 \(K\) 定义行范数
\(\|K\|_{\rm row,1}=\max_i\sum_{j,y}|K(i,j,y)|\)。则
\[
\dot K(i,j,y)=F(i,j)E(j,y)+P(i,j)\dot E(j,y),
\quad \|\dot K\|_{\rm row,1}\le hd+e,
\tag{5}
\]
\[
\|\partial_s^2K_s\|_{\rm row,1}
\le h^2d^2+2hde=:B_K.
\tag{6}
\]
证明对 (2) 用乘积法则；\(E_s\) 的行绝对和为1、二阶方向为0，逐行三角不等式给 (5)–(6)。每个 \(\dot K\) 行和为0。

因此质量方向必须同时含三条来源：
\[
\dot m(j,y)=\sum_i\{\dot b(i)P(i,j)E(j,y)
+b(i)F(i,j)E(j,y)+b(i)P(i,j)\dot E(j,y)\}.
\tag{7}
\]
只更新最后一层 critic、只用 \(F\)、或漏掉 encoder 的 \(\dot b\)，都不是 (1) 的完整方向。


## 3. 有理 uniformization 的两种误差分开传递

选择固定 \(\nu>0\)，覆盖整个参数段的退出率；不能每次随 \(s\) 改 \(\nu\) 后仍沿用下面的方向。令 \(x=\nu h\)、\(R_s=I+G_s/\nu\)。在既有有理 uniformization 合同中，固定非负系数
\[
\ell_n=Lx^n/n!,\quad 0\le L\le e^{-x},\quad
a=\sum_{n=0}^{J}\ell_n,\quad b_1=\sum_{n=0}^{J}n\ell_n,
\]
\[
\widetilde P_s=\sum_{n=0}^{J}\ell_nR_s^n+(1-a)I,\quad
\widetilde F_s=\partial_s\widetilde P_s,\quad
\epsilon_P=1-a,\quad
\epsilon_F=\frac d\nu(x-b_1).
\tag{8}
\]
\(\widetilde P_s\) 对整个段保持随机性。已证明的逐行界是
\[
\operatorname{TV}(P_s(i,\cdot),\widetilde P_s(i,\cdot))\le\epsilon_P,
\quad\|F_s-\widetilde F_s\|_\infty\le\epsilon_F.
\tag{9}
\]
第二项是有号方向的行绝对和界，不再除2。其证明分别使用丢失的 Poisson 质量、以及每个 \(n\) 次矩阵乘积方向的 \(n d/\nu\) 上界。

用同一个真实 \(E_s\) 构造 \(\widetilde K_s\)，并令 \(\widetilde m_s=b_s\widetilde K_s\)。在基点，设 \(d_b=\|\dot b\|_1\)，得到
\[
\|m-\widetilde m\|_1\le\eta:=2\epsilon_P,\qquad
\|\dot m-\dot{\widetilde m}\|_1
\le\zeta:=\epsilon_F+2\epsilon_P(d_b+e).
\tag{10}
\]
证明：给末状态增加同一个行随机 emission 不增加总变差；初始概率混合也不增加它。方向差分解成
\(\dot b(K-\widetilde K)+b[(F-\widetilde F)E+(P-\widetilde P)\dot E]\)，逐项取范数即得。

式 (10) 不包括 learned emission 与真实 emission 的误差。若 \(E\) 本身近似，必须再给其值和方向误差；不能把它们归入 uniformization 的已算尾界。

## 4. 仿射 JointDirection 与真实有限更新的差别

目前核心接收 \(b+s\dot b,\ K+s\dot K,\ C+s\dot C\)，而 \(K_s=e^{h(G+sD)}(E+s\dot E)\) 一般是曲线。二者在 \(s=0\) 的一阶质量/critic 方向一致，但有限步不能直接认作同一生成律。

**命题2。** 假设 \(K^{\rm lin}_s=K_0+s\dot K_0\) 在所用段内也合法，令
\(m^{\rm lin}_s=b_sK^{\rm lin}_s\)。则
\[
\|K_s-K^{\rm lin}_s\|_{\rm row,1}\le\tfrac12s^2B_K,\quad
\|m_s-m^{\rm lin}_s\|_1\le\tfrac12s^2B_K.
\tag{11}
\]
证明：对 (6) 用带积分余项的 Taylor 公式；左乘 \(b_s\) 的范数为1。仿射核心已保留 \((b+s\dot b)(K+s\dot K)\) 的交叉项，无需再人为漏掉或重复添加 \(\dot b\,\dot K\)。

从 \(\widetilde K_0,\dot{\widetilde K}_0\) 建立有理仿射路径时，有两条可选的保守界：
\[
\|m_s-\widetilde m^{\rm lin}_s\|_1
\le 2\epsilon_P+s[\epsilon_F+2\epsilon_P e]+\tfrac12s^2B_K,
\tag{12a}
\]
\[
\|m_s-\widetilde m^{\rm lin}_s\|_1
\le 2\epsilon_P+\tfrac12s^2B_K.
\tag{12b}
\]
(12a) 先比较基点与切向，再加真实曲率余项。(12b) 要求同一固定 \(\nu,L,J\) 的整个 \(\widetilde P_s\) 段合法：其二阶范数不超过
\((d/\nu)^2\sum n(n-1)\ell_n\le h^2d^2\)，故 \(\widetilde K_s\) 也满足 (6)；先将实际曲线与近似曲线比较，再对近似曲线展开即得。两条都左乘同一个 \(b_s\)，因此此处没有额外的 \(d_b\) 项。

合适的仿射半径必须实际验证。对每个有理基值 \(z\in[0,1]\) 和方向 \(w\)，同时要求 \(0\le z+\tau w\le1\)；\(w<0\) 给 \(\tau\le z/(-w)\)，\(w>0\) 给 \(\tau\le(1-z)/w\)。\(b\)、\(K\) 和 critic 盒端点共同取最小允许半径。物理非负曲线在基点为0时只能有非负右导数，但这不免除有理近似及端点的检查。

当前 JointDirection 限 \(N,Y\le4\)、输入 Fraction 分子/分母各64位、\(0<\tau\le1\)。uniformization 返回的有理数不一定符合64位入口。组合层必须明示拒绝无法精确表示的输入，或另行实现并证明带误差的量化；不能把 Python 大 Fraction 能装下等同于当前接口已经接通。任意小合法数学半径也未必有该64位域内的正有理代表。


## 5. 不除稀有概率的值误差

对同一组固定 \(C_y\in[-M,0]^{N\times N}\)，把零质量分支的 \(qv\) 与 \(qv^2\) 延拓为0。令 \(g=(C+C^\top)p\)。正支持的质量梯度为
\[
\nabla_m(qv)=g-v\mathbf1,\qquad
\nabla_m(qv^2)=2vg-3v^2\mathbf1.
\tag{13}
\]
因 \(v\in[-M,0]\)、\(g_i\in[-2M,0]\)，第一式绝对值不超过 \(2M\)。写 \(z=-g_i\in[0,2M]\)、\(t=-v\in[0,M]\)，第二式为 \(2tz-3t^2\)，在 \([-3M^2,4M^2/3]\) 中，故绝对值不超过 \(3M^2\)。

**命题3。** 两个总质量为1的非负联合质量阵 \(m,\widetilde m\)，若 \(\|m-\widetilde m\|_1\le\eta\)，则
\[
|\mu-\widetilde\mu|\le E_\mu:=2M\eta,\quad
|S_2-\widetilde S_2|\le E_2:=3M^2\eta,\quad
|V-\widetilde V|\le E_V:=7M^2\eta.
\tag{14}
\]
证明沿二者的线段积分 (13)。某分支在整段为零时其项恒为零；仅在端点为零时，由 \(|qv|\le Mq,\ |qv^2|\le M^2q\) 连续延拓。方差再用 \(|\mu+\widetilde\mu|\le2M\)。此值界不需要每个 \(q_y\) 的正下界。

定义同一固定偏好的局部 NDU：
\[
\Phi_\Delta(\mu,V)=\mu-\beta\Delta(\sqrt{1+V/\Delta}-1),\quad \Delta>0,\ \beta\ge0,
\]
\[
H(u)=(1+\rho)u+\lambda\log\cosh u,\quad
\rho>\lambda\ge0,\quad \kappa=1+\rho-\lambda>0,\quad
U=\Pi_{[-M,0]}H^{-1}(\Phi_\Delta-c).
\tag{15}
\]
若两侧使用同一个确定费用 \(c\)，则
\[
|U-\widetilde U|
\le\min\{M,\kappa^{-1}(2M+\tfrac72\beta M^2)\eta\}.
\tag{16}
\]
证明 \(|\partial_V\Phi_\Delta|\le\beta/2\)、\(H'\ge\kappa\)，投影非扩张。费用误差 \(e_c\) 另加到括号内。\(h\) 是实际生成时间，\(\Delta\) 是此风险公式的时间参数；只有任务已绑定同一时钟时才能令它们相等。不能因本文使用 (15) 而改写既有实验的 backup 时钟。

将 (10) 或 (11)–(12) 代入 (16)，得到有理核误差与有限参数步长各自对局部 NDU 的显式影响。它们不是未知自然校准误差或完整 host 费用的替代。

## 6. 方向误差必须另处理稀有支持

进一步假设所有比较分支都有 \(q_y,\widetilde q_y\ge q_*>0\)，两边使用相同 \(C_y,\dot C_y\)。令
\[
L_C=\max_{y,i,j}|\dot C_y(i,j)|,\quad
T=\|\dot{\widetilde m}\|_1,\quad
\|m-\widetilde m\|_1\le\eta,\quad
\|\dot m-\dot{\widetilde m}\|_1\le\zeta.
\]
逐分支 \(e_y=\|m_y-\widetilde m_y\|_1\) 满足
\[
\|p_y-\widetilde p_y\|_1\le 2e_y/q_*.
\tag{17}
\]

**命题4。** 记 \(D_\mu,D_2,D_V\) 为真实方向，波浪号为有理近似方向，则
\[
|D_\mu-\widetilde D_\mu|
\le A_\mu:=2M\zeta+(8MT/q_*+3L_C)\eta,
\tag{18}
\]
\[
|D_2-\widetilde D_2|
\le A_2:=3M^2\zeta+(48M^2T/q_*+14ML_C)\eta,
\tag{19}
\]
\[
|D_V-\widetilde D_V|
\le A_V:=A_2+2M A_\mu+2|\widetilde D_\mu|E_\mu.
\tag{20}
\]
证明：(17) 来自加减未归一化质量，及 \(|q-\widetilde q|\le e_y\)。
\(\|g-\widetilde g\|_\infty,|v-\widetilde v|\le2M\|p-\widetilde p\|_1\)，故两质量梯度 (13) 的差分别至多 \(4M\|p-\widetilde p\|_1\) 与 \(24M^2\|p-\widetilde p\|_1\)。
质量方向差用 (13) 的 \(2M,3M^2\) 界；梯度差乘原近似方向质量，按 \(\sum_y e_y\|\dot{\widetilde m}_y\|_1\le\eta T\) 求和。

显式 critic 方向为 \(qr,\ 2qvr\)，其中 \(r=p^\top\dot C p\)。令 \(g_C=(C+C^\top)p\)、\(g_D=(\dot C+\dot C^\top)p\)。这两项对质量的梯度分别为
\(g_D-r\mathbf1\) 和 \(2r g_C+2v g_D-6vr\mathbf1\)，范数至多 \(3L_C,14ML_C\)。积分后补上 (18)–(19) 的显式项。(20) 来自 \(D_V=D_2-2\mu D_\mu\)。

正下界可以通过确有依据的近似质量和总质量误差取得，例如
\(q_*=\min_y\widetilde q_y-\eta>0\) 是保守充分条件。若此量非正，本段不产生方向误差保证；(14)–(16) 的值界仍可用。支持新生可由 exact core 单独处理，但两不同核的统一梯度传输不能据此绕过稀有支持问题。


## 7. 方向进入 NDU 根，以及多步控制的附加条件

当两侧未投影的根都严格处于 \((-M,0)\)，并且使用相同费用及其方向时，令
\[
a(V)=\frac{\beta}{2\sqrt{1+V/\Delta}},\quad
A=D_\mu-a(V)D_V-\dot c,\quad DU=A/H'(U).
\tag{21}
\]
取 \(E_U=(E_\mu+\beta E_V/2)/\kappa\)，则
\[
|A-\widetilde A|\le E_A:=
 A_\mu+\frac\beta2 A_V+\frac{\beta}{4\Delta}|\widetilde D_V|E_V,
\]
\[
|DU-D\widetilde U|\le E_A/\kappa+
 |\widetilde A|\lambda E_U/\kappa^2.
\tag{22}
\]
证明 \(|a'|\le\beta/(4\Delta)\)，且 \(H''(u)=\lambda\,\operatorname{sech}^2u\) 的绝对值不超过 \(\lambda\)。对 (21) 分子和倒数分母分别作差即可。在投影边界，须使用对应可行方向和 clip 的分段规则；不能把 (22) 延伸成跨边界普通 Jacobian 的保证。值误差 (16) 仍然成立。

对于完整有限历史树，(2)–(22) 可以逐节点使用。得到根任务的优化还必须同时满足：

1. 每个 critic 真正表示该节点的下游 continuation，或带有完整的值/方向近似误差；只提高可训练 critic 的自评分不构成任务改善。
2. 下一步输入、观察、动作和实际生成时钟保持非预见性；共同依赖、成本、失败和停止均在联合结果中。
3. 若用单调 Bellman 倒推，需要 \(\beta M\le1\) 这一充分条件，或另证适用域内的单调性；局部 (14)–(22) 本身不要求该充分条件。
4. 有限动作的唯一最优分支可沿该分支传方向；多个活跃最优动作时，右方向取活跃动作完整方向的最大值。不能只对一个任意 tie-break 的动作求普通梯度。
5. 参数改变可行动作、支持合同、初始输入语义或预算时，先处理该变化；它不能被一个局部平滑方向隐藏。

多模态 allocation \(a\) 驱动 \(G(a)\)、\(E(a)\) 或计算/解码资源时，使用其真实联合输出 law。另一份 exact-allocation 论文的 \(a^\top X\) 凹优化代理只在共同场景下线性合成真实效用的执行语义成立时适用。随机只选一个模态的 lottery、同时生成多个输出、分配 decoder 预算是不同的物理映射，必须分别绑定；不能用同一协方差公式代替它们的定义。

## 8. 一个冻结即可复核的组合实例

以下是下一次组合实验的源码设计依据，尚未运行。取 \(N=Y=2,\ h=1/4,\nu=2,\tau\le1\)，
\[
G=\begin{pmatrix}-1&1\\1&-1\end{pmatrix},\
D=\begin{pmatrix}-1&1\\0&0\end{pmatrix},\
b=(1/2,1/2),\ \dot b=(1/8,-1/8),
\]
\[
E=\begin{pmatrix}3/4&1/4\\1/4&3/4\end{pmatrix},\
\dot E=\begin{pmatrix}1/8&-1/8\\-1/8&1/8\end{pmatrix}.
\tag{23}
\]
两个 \(y\) 表示两种联合观察标签，隐状态仍不公开。设
\[
C_0=-\begin{pmatrix}1&2\\2&3\end{pmatrix},\
C_1=-\begin{pmatrix}3&2\\2&1\end{pmatrix},\
\dot C_0=\dot C_1=\tfrac18\mathbf1\mathbf1^\top.
\tag{24}
\]
所有物理概率和 critic 端点在 \([0,1]\) 与 \([-4,0]\) 中。仿射 \(K\) 的具体端点和64位输入仍在组装时独立验证。

候选固定 uniformization \(J=3\)、交错指数下界阶数7，\(x=1/2\)。这些均在已冻结核心合同内，不依运行结果选择。独立参考可使用两状态链的解析形式：令 \(z=e^{-1/2}\)，
\[
P=\tfrac12\begin{pmatrix}1+z&1-z\\1-z&1+z\end{pmatrix},\quad
F_{01}=(2-z)/8,\quad F_{10}=(-2+3z)/8,\quad
F_{00}=-F_{01},\quad F_{11}=-F_{10}.
\tag{25}
\]
证明使用 \(G_s\) 的退出率 \(1+s,1\)，对
\(P_{01}(s)=\frac{1+s}{2+s}(1-e^{-(2+s)/4})\)、
\(P_{10}(s)=\frac1{2+s}(1-e^{-(2+s)/4})\) 直接微分。
参考应以预固定的有理指数上下界保留 (25) 的区间，不重用候选 uniformization 递推、不通过浮点容差宣布精确相等。

组合实验应保存原 \(P,F,E,\dot E,b,\dot b,C,\dot C\)、组装 \(K,\dot K\)、共同半径、所有质量/critic 分解以及 (10)、(14)、(18)–(22) 的误差对象。解析物理模型的有理近似误差和候选代数错误分开核对。此两状态实例检验接口和方向传播；自然全模态输出质量需要实际 encoder/decoder、完整策略、固定评分及同任务成本另行验证。

## 9. 精确依据与实现状态

- 已审 trainable critic 核心冻结：SHA256 cf793fbe5119e75547ce99ca574296d4397c0fee6c3bd36cde1e61480f86b651；JointDirection 合同 SHA256 068fc69b819ad26fd3e2187e10add83edb9886611d197e3d7bec619de4c4b6a7；核心 SHA256 35d38abdd82327495ed4ebcc0b4defd055f4f1d85c71aeeca4be757a2b360fcb。
- 有理 uniformization 核心冻结：SHA256 43aef9b4d281b39c158db60cc4c005d8cc269b99dd0eab5d2b7468022603bc45。其数学依据 [CTMC_UNIFORMIZATION_TRANSFER_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4aa4c1411d19313149cc4f67e4ec3a8383fe1ce8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/ctmc_uniformization_transfer_v1/CTMC_UNIFORMIZATION_TRANSFER_V1_ZH.md)，Git blob dad7aa477cb4569e51f68acc5abb7477447fb55f。
- 关于真实生成核、encoder 充分性与共同完整策略比较，使用已读 [ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4aa4c1411d19313149cc4f67e4ec3a8383fe1ce8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md)，Git blob 0d6f41ee0610d68493c59c4934fa2ee7cd4ccd78，17910B，SHA256 f1b0de9c4d9dc09a1f89f07854eda9c7af5f63252ac7a0bb0249aa2ce6ffb6f6。
- 本文没有把新组合层标为已经实现，也没有提高或替换现有64位输入门、预算、执行状态、负结果或未知费用。HIA 的后续职责是相同接口下的受界数值核与状态生命周期；需要另行建立浮点/定点误差及原生路径的一致性。

