# 有限概率状态 HCSN 的全局存在、可微性与稳定条件

日期：2026-12-30。本文选择一个明确的有限状态网络对象并给出完整的充分条件。它补充 MODELING.zh.md 中的神经扩展，不把有限状态结论提升为一般连续空间 SDE/PDE、随机 cell 网络精确边际闭合或已经获得的任务优势。本文是解析推导；没有增加拟合、改变 WSP v1 或宣称已运行新的闭环网络。

## 1. 选定的网络对象

令第 i 个 cell 的状态为概率行向量 \(p_i\in\Delta_{d_i}\)，其中有限布局已经包含活动位置、内容和恢复状态。为简明写一个标量读出 \(y_i=p_i c_i\)；多个读出按相同方式堆叠。固定参数时 \(c_i\) 是有限实向量。记所有读出为 y、有限外部输入为 u、记忆向量为 q：

\[
\begin{aligned}
\dot p_i&=p_i Q_i(z_i;\eta),\\
z_i&=e_i(u;\eta)+\sum_j W_{ij}y_j+\sum_\ell H_{i\ell}q_\ell+b_i,\\
\dot q_\ell&=-\lambda_\ell q_\ell+\sum_j B_{\ell j}y_j+\sum_a D_{\ell a}u_a.
\end{aligned}\tag{1}
\]

假设：

1. cell 数、每个 \(d_i\)、记忆项数及状态含义固定；\(p_i(0)\in\Delta_{d_i}\)，q(0) 有限。
2. \(u(t)\) 可测且一致有界，与待微分参数独立，其取值属于一个固定紧域。\(e_i(u;\eta)\) 对 u 为 Borel 可测，对参数在共同开邻域中为 C1；其值及参数导数在整个固定输入域、参数紧集及用于取差商的一个共同小邻域上一致有界。
3. 参数紧集置于一个共同的 C1 开邻域中，各矩阵、读出、初态和 \(\lambda_\ell\) 均在该邻域连续可微；所声明参数域满足 \(\lambda_\ell\ge\lambda_*>0\)。若包含隐式金融边界，则固定同一个连续根分支，定义方程为 C1、该分支上的边界偏导非零；局部隐函数定理给出的 C1 性不能用于随参数切换不同根的规则。
4. 对所有实际可达 z，每个 \(Q_i(z;\eta)\) 为保守生成元：非对角元非负、行和为零；Q 在可达 z 与参数紧域的一个开邻域内对 z、参数连续可微，导数在紧集上有界。也可把 Q 定义在全部有限 z 上并满足这些性质。
5. 此处没有瞬时通量反馈产生的代数环，没有离散状态布局切换、参数相关的事件分支或自适应整数步数。

“实际可达 z”不能靠运行后观察猜测；下一节的显式界给出一个可提前检查的紧域。对于固定参数，generator 条件必须在该完整域成立。采用正率参数化可帮助满足这个条件，但不能省略实现检查。

这里定义的是以概率向量为确定性神经状态的网络。若将 y 改成有限个随机 cell 的即时随机输出，所得随机网络的边际一般不再精确满足(1)。相关性需要更大的联合状态或另外声明的闭合近似。

## 2. 全局存在与有界状态

设 \(|u_a(t)|\le U_a\)，\(C_j=\max_k|c_{jk}|\)，并定义

\[
R_\ell=\sum_j|B_{\ell j}|C_j+\sum_a|D_{\ell a}|U_a.
\]

### 命题 1

在上述条件下，(1) 对每个合法初态有唯一全局绝对连续解，\(p_i(t)\) 始终是概率向量，并且

\[
|q_\ell(t)|\le e^{-\lambda_\ell t}|q_\ell(0)|
+\frac{R_\ell}{\lambda_\ell}(1-e^{-\lambda_\ell t})
\le \max\{|q_\ell(0)|,R_\ell/\lambda_\ell\}.
\tag{2}
\]

因此，固定有限参数下 z、Q 的速率及完整状态都在显式紧域中。这个结论是有界性和全局适定性，不是收缩性、优化收敛或长期任务收益。

**证明。** 输入可测，向量场对状态局部 Lipschitz 且在紧集上一致有界，先得到局部 Carathéodory 解。概率总质量的导数是 \(p_iQ_i\mathbf1=0\)。在坐标 \(p_{ik}=0\) 的单纯形边界，导数为 \(\sum_{j\ne k}p_{ij}Q_{i,jk}\ge0\)，所以单纯形在该局部解存在期间不变。由此 \(|y_j|\le C_j\)，记忆方程的变参数公式直接给出(2)。将此界代入 z 的定义得到统一紧域；完整状态不能在有限时间离开该紧域，局部解可持续延拓到任意有限时刻。唯一性由局部 Lipschitz 性及延拓得到。证毕。

若对整个参数紧集讨论，应在(2)中使用矩阵/读出的统一界和 \(\lambda_*\)。不能把小但正的速率直接取为零而保留该有界性结论。正 \(\lambda_\ell\) 只保证每个模态衰减，含有符号 H、B 的输入输出卷积不自动为正核；正谱还需要相应系数非负。即使实现正谱，\(\sum w_\ell/\lambda_\ell\) 也可以很大；当有限谱逼近非 \(L^1\) 长尾核时，这个上界未必随状态数一致有界。

## 3. 可微流与实际 BP 的对象

把所有 p、q 坐标按固定顺序排为列向量 s，写 \(\dot s=\mathcal F(s,u,\eta)\)。命题1给出的紧域使状态、参数导数在任意固定观察区间 [0,T] 上有统一界。在初态和参数光滑、输入固定的条件下，解对参数连续可微，并满足

\[
\dot S=D_s\mathcal F\,S+D_\eta\mathcal F,\qquad
S(0)=\partial_\eta s(0).
\tag{3}
\]

一种直接证明是对两个参数解相减，使用积分形式和 Grönwall 界控制差商，再用 \(D_s\mathcal F,D_\eta\mathcal F\) 对几乎处处时间的状态/参数连续性，结合一致有界的支配收敛使积分余项趋零，极限唯一满足线性方程(3)。可测的时间输入不需要对时间可微或与参数联合连续，但要求上述状态/参数导数界对允许输入一致。

例如 \(\|D_s\mathcal F\|\le L\)、\(\|D_\eta\mathcal F\|\le G\) 时，

\[
\|S(t)\|\le e^{Lt}\|S(0)\|+
\begin{cases}
G(e^{Lt}-1)/L,&L>0,\\
Gt,&L=0.
\end{cases}\tag{4}
\]

这是有限时间存在界；它允许很大的敏感度，不能被解释为消除了梯度爆炸或消失。

对于标量目标
\[
\mathcal J=\Phi(s(T),\eta)+\int_0^T\ell(s(t),u(t),\eta)\,dt,
\]
还要求终值函数 \(\Phi\) 在所用状态/参数开邻域为 C1；运行损失沿给定输入对时间可测、对(s,\(\eta\))为 C1，其值与偏导在所用有限时域由可积函数一致控制。在这些条件下，列向量伴随满足
\[
-\dot a=(D_s\mathcal F)^\top a+\partial_s\ell,\qquad
a(T)=\partial_s\Phi,
\]
并有
\[
\partial_\eta\mathcal J=
\partial_\eta\Phi+a(0)^\top\partial_\eta s(0)
+\int_0^T\bigl(\partial_\eta\ell+a^\top D_\eta\mathcal F\bigr)\,dt.
\tag{5}
\]

这里的参数偏导在状态固定时取值。概率和记忆必须共同进入 s，不能冻结 q 后仍把所得梯度称为完整网络梯度。离散计算图的 autograd、连续(3)/(5)与严格浮点梯度包含界是不同层次；目前固定网格接口覆盖其明确声明的离散对象。

## 4. Call 的“恢复”含义需要单独定义

在活动半轴，若 A 随安全距离 x 非减、触界风险 D 随 x 非增，且基准项与输入暂不依赖 x，则

\[
m(x)=m_0+k_AA(x)-k_DD(x)+g,\qquad k_A,k_D\ge0
\]
满足
\[
m'(x)=k_AA'(x)-k_DD'(x)\ge0.
\tag{6}
\]

因此，更大安全距离提高漂移、更多风险降低漂移，呈现增量正反馈；平衡是否存在及净漂移方向仍取决于基准项和驱动。它本身并不提供回到静息点的稳定恢复力。若有内点平衡且 \(m'>0\)，该平衡在确定性标量动力学中是不稳定的；仅称其为“equity restoring force”不能改变这一点。

一个可明确分析的扩展是加入泄漏：

\[
m(x)=-\kappa(x-x_{\rm rest})+k_AA(x)-k_DD(x)+g,
\]
若在所讨论区间 \(I\subset(0,\infty)\) 上 \(0\le A'\le L_A\)、\(-L_D\le D'\le0\)，且
\[
\gamma=\kappa-k_AL_A-k_DL_D>0,
\tag{7}
\]
则 \(m'\le-\gamma\)。两条轨迹使用同一实际加性驱动 g(t)、同一常数扩散系数和同一个 Brownian 路径。停止时间取二者任一离开 I、触界或重置的最早时刻；在该停止时间之前有
\[
|X_t-\widetilde X_t|\le e^{-\gamma t}|X_0-\widetilde X_0|.
\tag{8}
\]
证明是同噪声相减后噪声消失，差值满足由均值定理控制的标量方程。

(8)不跨越异步触界与恢复事件；非恒定扩散也需要额外项。它不是整个脉冲系统的长期收缩证明。连续空间全局非爆炸、吸收和再注入仍需 MODELING.zh.md 所列的独立条件。泄漏强度、参考点和特征变换都是新神经设计参数，不能归到原金融论文的定价结论。

## 5. 一个可检查的有限网络收缩条件

本节先消去只有一个状态的平凡 cell：其概率恒为1、概率差恒为0，常量读出可并入其他驱动项。对于维数至少2的保守生成元 Q，定义
\[
\alpha(Q)=\min_{a\ne b}\left(q_{ab}+q_{ba}
+\sum_{k\notin\{a,b\}}\min(q_{ak},q_{bk})\right).
\tag{9}
\]
它非负。记 \(r=\max_a(-q_{aa})\)。若 r>0，可取 \(0<h\le1/(2r)\)；此时 P=I+hQ 为随机矩阵，且对角元不小于任何非对角元。每对行的重叠概率至少 \(h\alpha(Q)\)。若 r=0，则 Q=0、P=I，结论直接成立。将任意零和向量写为等质量的正、负部分，得到
\[
\|vP\|_1\le(1-h\alpha(Q))\|v\|_1.
\tag{10}
\]
取微分极限，得到固定或时间依赖 Q 在其零和切空间的瞬时收缩上界。这里只用有限随机矩阵的行重叠，没有使用独立 cell 假设。

比较的两组初态须共用一个由(2)构造的不变域：记忆坐标界取两组初值界的较大者，概率坐标包含整个相应单纯形。再假设在这个同时覆盖两个解的完整共同域内
\[
\alpha(Q_i(z))\ge a_i,\quad
\|Q_i(z)-Q_i(\widetilde z)\|_\infty\le L_i|z-\widetilde z|,
\]
其中矩阵 \(\infty\) 范数为最大绝对行和，\(a_i\ge0\)。令
\[
c_i^{\rm osc}=\tfrac12(\max c_i-\min c_i),
\quad u_i^\Delta=\|p_i-\widetilde p_i\|_1,
\quad v_\ell^\Delta=|q_\ell-\widetilde q_\ell|.
\]
两个解使用相同外部输入、相同参数。由于两个概率向量的差为零和，
\[
|y_i-\widetilde y_i|\le c_i^{\rm osc}u_i^\Delta.
\]
把 \(\dot p_i-\dot{\widetilde p}_i\) 分解为
\[
(p_i-\widetilde p_i)Q_i(z_i)
+\widetilde p_i\bigl(Q_i(z_i)-Q_i(\widetilde z_i)\bigr),
\]
结合(10)、\(\|\widetilde p_i\|_1=1\)，先得到几乎处处的导数比较；相应积分不等式给出以下 Dini 上界，不要求输入对时间可微：
\[
\begin{aligned}
D^+u_i^\Delta&\le-a_i u_i^\Delta+
L_i\sum_j|W_{ij}|c_j^{\rm osc}u_j^\Delta+
L_i\sum_\ell|H_{i\ell}|v_\ell^\Delta,\\
D^+v_\ell^\Delta&\le-\lambda_\ell v_\ell^\Delta+
\sum_j|B_{\ell j}|c_j^{\rm osc}u_j^\Delta.
\end{aligned}\tag{11}
\]

记右侧为 Metzler 矩阵 M 乘非负差值向量 d。若实际存在 \(\omega>0,\gamma>0\) 满足
\[
M\omega\le-\gamma\omega,
\tag{12}
\]
则
\[
\max_k\frac{d_k(t)}{\omega_k}
\le e^{-\gamma t}\max_k\frac{d_k(0)}{\omega_k}.
\tag{13}
\]
证明：对当前加权最大坐标应用(11)，非对角系数非负使其他坐标可由同一最大值上界，再代入(12)。这是一条包含记忆反馈的充分条件，明确展示混合速率、泄漏和耦合增益的竞争。

它不是所有不可约 generator 都能通过的判据。稀疏邻接链可能有 \(\alpha(Q)=0\)，即使多步传播最终混合；此时(12)可能不给信息，不能反推系统不稳定，也不能暗中增加额外随机刷新来让条件成立。若希望利用有限时间混合而非瞬时行重叠，须另推导对应的窗口条件。

## 6. 与本轮实际交付的关系

本稿闭合一个明确数学对象的合同：在列出的有限布局、正衰减、受界输入与光滑合法率条件下，全局存在、状态有界和固定时域可微性成立；(12)另给可验证的充分收缩门。

现有仿射外部 Q 的传播、区间续算、敏感度和新的固定网格 autograd 都只处理各自明确的子问题。它们尚未实例化并验证(1)中所有闭环参数，也没有为真实网络算出满足(12)的 \(\omega,\gamma\)。因此这不是新的端到端训练成绩、连续空间收敛证明或 HIA 全链执行结果。

正文相关接口见 [MODELING.zh.md](MODELING.zh.md)、[SENSITIVITY_THEORY.zh.md](SENSITIVITY_THEORY.zh.md)；实际固定特征编辑及负结果见 [WSP_SPEECH_RESULTS.zh.md](WSP_SPEECH_RESULTS.zh.md)。有限谱和无限长尾的边界见 [THETA_PFT_REVIEW.zh.md](THETA_PFT_REVIEW.zh.md)。
