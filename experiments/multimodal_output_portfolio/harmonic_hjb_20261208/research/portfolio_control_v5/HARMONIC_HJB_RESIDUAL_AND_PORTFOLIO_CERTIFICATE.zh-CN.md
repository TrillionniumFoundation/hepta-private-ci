# Harmonic NDU：连续控制的残差证书与局部组合优化

## 1. 本文补上什么

现有 NON_ENTROPIC_RECURSIVE_NDU_SPEC.zh-CN.md 第 9 节已经给出一个限定的 Brownian、正值有界 NDU 对应及固定政策的适定性条件。本篇继续回答两个具体问题：一个近似 value 与近似动作求解器离最优政策还有多远；什么附加结构才真正产生类似 Merton 的局部协方差组合问题。

这里固定生成器与 encoder 参数 θ。待优化的是该固定条件核上的可行反馈政策。状态必须包含支持 Markov 性所需的共同生成状态、可见信息和资源；压缩是否充分需要另行证明。以下连续定理不证明实际 Hepta 的 first-passage、interval-end reset、离散 codec 或 finite-L 采样器已经收敛到扩散，也不证明 θ 的神经训练全局最优。

Merton 的原问题使用受控扩散、财富约束及动态规划来决定组合。它的特殊闭式依赖对应的状态方程和价值曲率：[Merton, 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)。一般递归偏好可以由随机微分效用刻画，但偏好聚合器及适定性条件本身需要声明：[Duffie and Epstein, 1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本篇下面的具体恒等式、误差界和局部二次问题均给出推导，不将这些文献当作实际 Hepta 资格证明。

## 2. 逆值形式使验收条件更清楚

在声明的 Brownian 模型中，

\[
dS_t=b^a(t,S_t)\,dt+\Sigma^a(t,S_t)\,dB_t,\qquad
\mathcal L^a v=b^a\cdot\nabla v+\tfrac12\operatorname{tr}(A^aD^2v),
\quad A^a=\Sigma^a(\Sigma^a)^\top.
\]

令即时正效用率为 \(\ell^a\)，折现率为 \(\delta^a\)，终局正效用为 G。假设

\[
0<g_-\le G\le g_+,\qquad
0\le\ell^a\le L,\qquad 0\le\delta^a\le D,\qquad T<\infty.
\tag{1}
\]

每条可行政策所需的强解或弱解、条件期望、Brownian 表示和平方可积性均须存在。沿实际政策的 utility 满足已声明的 BSDE

\[
dU_t=-\left(\ell_t-\delta_t U_t-\frac{\|Z_t\|^2}{U_t}\right)dt+Z_t\,dB_t,
\qquad U_T=G.
\tag{2}
\]

取正逆值 \(W=1/U\)。Itô 公式中两个 quadratic-variation 项精确抵消：

\[
dW_t=(\ell_t W_t^2-\delta_tW_t)\,dt+\widetilde Z_t\,dB_t,
\qquad
\widetilde Z_t=-Z_t/U_t^2,\qquad W_T=1/G.
\tag{3}
\]

在固定政策的 Markov 光滑情形，对应半线性方程为

\[
\partial_tW^\pi+\mathcal L^\pi W^\pi+\delta^\pi W^\pi
-\ell^\pi(W^\pi)^2=0.
\tag{4}
\]

最大化 U 等价于最小化 W，所以定义

\[
F^a[v]=\partial_tv+\mathcal L^av+\delta^av-\ell^av^2,\qquad
F_*[v]=\inf_{a\in\mathcal A(t,s)}F^a[v].
\tag{5}
\]

最优逆值的候选 HJB 是 \(F_*[W^*]=0\)，终值为 \(1/G\)。合法集合中的资源与不可行动作必须真实执行，不能由一个损失惩罚代替。

式 (1) 的已证明 utility barriers 给出共同的逆值区间

\[
\frac1{g_++L(T-t)}\le W^\pi_t
\le\frac{e^{D(T-t)}}{g_-}.
\tag{6}
\]

因此可以取全时域共同下界 \(a=1/(g_++LT)>0\)。如果把物理费用直接写成可能为负的 \(\ell\)，或 G 可能非正，本篇证明的条件就不再成立。需要先重建正值 barrier；任意 clamp 会改变目标。

## 3. 可核的政策误差上界

设候选逆值 v 为有界、严格正的 \(C^{1,2}\) 函数，沿所有被比较的可行政策，Itô 积分满足下述取期望所需的可积性。假设对整个已声明的时间、状态和动作域，确有一致界

\[
|v(T,s)-1/G(s)|\le e_T,\qquad |F_*[v](t,s)|\le\varepsilon.
\tag{7}
\]

选出一条实际可实现、可行的政策 \(\widehat\pi\)，满足

\[
F^{\widehat\pi}[v](t,s)\le F_*[v](t,s)+\eta.
\tag{8}
\]

\(\eta\) 是动作优化的误差；它不包括未计算的模型误差。若动作集合的 infimum 没有可实现的 selector，不能假装式 (8) 已经有一条政策满足。

记 \(\tau=T-t\)，以及

\[
I_D(\tau)=
\begin{cases}
(e^{D\tau}-1)/D,&D>0,\\
\tau,&D=0.
\end{cases}
\]

则对于同一可行政策类中的 \(W^*=\inf_\pi W^\pi\)，

\[
0\le W^{\widehat\pi}(t,s)-W^*(t,s)
\le 2e_Te^{D\tau}+(2\varepsilon+\eta)I_D(\tau).
\tag{9}
\]

这不要求先假设真实 \(W^*\) 是光滑神经网络；证明只用候选 v 的 Itô 公式及每条政策的 BSDE。若所有被比较的值都至少为 a，则

\[
0\le U^*(t,s)-U^{\widehat\pi}(t,s)
\le\frac{2e_Te^{D\tau}+(2\varepsilon+\eta)I_D(\tau)}{a^2}.
\tag{10}
\]

同一个 v 也给出一侧 value 界

\[
v-W^*\le e_Te^{D\tau}+\varepsilon I_D(\tau),
\quad
W^{\widehat\pi}-v\le e_Te^{D\tau}+(\varepsilon+\eta)I_D(\tau).
\tag{11}
\]

若任意小动作误差都可由合法 selector 实现，可令 \(\eta\downarrow0\)，得到
\(|v-W^*|\le e_Te^{D\tau}+\varepsilon I_D(\tau)\)。
只拥有某个固定 \(\eta>0\) 政策时，不能省略相应误差。

### 3.1 完整证明

固定任意政策 π，在它的状态路径上令 \(E_s=v(s,S_s)-W^\pi_s\)，以及

\[
k_s=\delta_s^\pi-\ell_s^\pi\{v(s,S_s)+W^\pi_s\}.
\]

由 v 和 \(W^\pi\) 的正性及 \(\ell\ge0\)，有 \(k_s\le D\)。式 (3) 和 Itô 公式给出

\[
dE_s=\{F^\pi[v](s,S_s)-k_sE_s\}\,ds+dM_s.
\]

乘以 \(K_s=\exp(\int_t^s k_r\,dr)\)，积分并取条件期望：

\[
E_t=
E_t^\pi\!\left[
K_T\{v(T,S_T)-1/G(S_T)\}
-\int_t^T K_sF^\pi[v](s,S_s)\,ds
\right].
\tag{12}
\]

有界系数与值、以及声明的随机积分可积性，使停止定位后的期望恒等式可合法去定位。必须保留式 (12) 中积分前面的负号。

对任意 π，\(F^\pi[v]\ge F_*[v]\ge-\varepsilon\)，而 \(0<K_s\le e^{D(s-t)}\)。于是 \(v-W^\pi\le e_Te^{D\tau}+\varepsilon I_D(\tau)\)。对 π 取 supremum 即得到 \(v-W^*\) 的上界。

对 \(\widehat\pi\)，由式 (7)–(8)，\(F^{\widehat\pi}[v]\le\varepsilon+\eta\)。同一恒等式给出 \(W^{\widehat\pi}-v\) 的上界。相加得到式 (9)。最后

\[
U^*-U^{\widehat\pi}
=\frac{W^{\widehat\pi}-W^*}{W^{\widehat\pi}W^*}
\]

给出式 (10)。全域残差为零且终值精确、动作精确时，就得到该固定核与可行政策类上的 verification theorem。

### 3.2 采样训练残差不是式 (7)

训练点上的平均平方 HJB 残差，不能提供全域 sup 残差 \(\varepsilon\)。稀有状态、边界、误选动作和模型外推可能全部没有在训练点出现。合法证书需要可核区间、有限完整状态域、已证明的覆盖与 Lipschitz 余项，或其他真正控制整个声明域的办法。

若只对一个子域有证书，应把离开该子域定义为一个真实停止或切换边界，并提供边界 continuation 的误差。将“退出后启用 baseline”写在注释里而不核其 continuation，并不能消除边界项。

## 4. 合法 STOP 的对应条件

若允许在可见状态即时停止，令 \(h(t,s)=1/G_{\rm stop}(t,s)>0\) 为已含完整交付与费用语义的逆终值。对于合法 STOP 域，最小逆值问题的形式障碍方程为

\[
\min\{h-v,\ F_*[v]\}=0.
\tag{13}
\]

符号可以直接检查：最优逆值不能大于立即 STOP 的 h，因此 \(h-v\ge0\)；任何继续动作不能严格改善已经最优的 v，因此 \(F_*[v]\ge0\)。在继续区域，后者等于零；在停止区域，前者等于零。强制终止状态和没有可行继续动作的边界另施终值，不能对空集合虚构 selector。

一个不依赖错误局部惩罚的近似验收办法是直接要求：

- 在任意比较政策可以停止的地方，\(v-h\le e_B\)；强制终值也满足此一侧界。
- 对所有合法继续动作，\(F^a[v]\ge-\varepsilon\)。
- 候选政策实际停止的地方满足 \(h-v\le e_B\)，实际继续时满足 \(F^{\widehat\pi}[v]\le\varepsilon+\eta\)。

假设所有可行停止时间均不晚于 T，且对应 stopped-BSDE 满足相同条件，那么把式 (12) 积分到各政策自己的停止时间，即可得到

\[
W^{\widehat\pi}-W^*
\le2e_Be^{D(T-t)}+(2\varepsilon+\eta)I_D(T-t).
\tag{14}
\]

这个结论保留真实停止时刻。它没有把不同停止政策的条件核、成本和交付律强行设成相同，也没有把只能在某些状态执行的 STOP 扩展到全域。

实际 Hepta 的随机 duration、jump/reset 或 impulse 如需参与控制，还必须显式加入相应非局部算子，并重新检查边界与联合费用 law。式 (13) 只是当前 Brownian、即时 STOP profile 的结果。

## 5. NDU 下真正的局部组合曲率

将 \(v=1/V\) 代回式 (5)，对每个动作都有精确恒等式

\[
F^a[1/V]=-\frac1{V^2}
\left[
V_t+b^a\cdot\nabla V+
\frac12\operatorname{tr}\!\left(
A^a\left[D^2V-\frac{2\nabla V\nabla V^\top}{V}\right]\right)
+\ell^a-\delta^aV
\right].
\tag{15}
\]

因此 NDU 的局部效用曲率是

\[
M_V=D^2V-\frac{2\nabla V\nabla V^\top}{V}.
\tag{16}
\]

忽略第二项会改变动作排序，即使所有噪声仍为 Gaussian、所有模型参数固定。

### 5.1 同时生成的受控线性噪声组合

只有在实际状态方程确实允许组合权重 w，并满足

\[
b(w)=b_0+\sum_jw_jb_j,\quad
\Sigma(w)=\sum_jw_jS_j,\quad
\ell(w)=\ell_0+\ell_{\rm lin}^\top w,\quad
\delta(w)=\delta_0+\delta_{\rm lin}^\top w,
\tag{17}
\]

其中 \(S_j\) 使用同一个已声明 Brownian 创新向量，局部 Hamiltonian 才化为常数加

\[
d^\top w-\tfrac12 w^\top Qw,\quad
d_j=b_j^\top\nabla V+\ell_{{\rm lin},j}-V\delta_{{\rm lin},j},
\quad Q_{jk}=-\operatorname{tr}(M_VS_jS_k^\top).
\tag{18}
\]

M 对称，故 Q 对称。若 \(M_V\preceq0\)，则

\[
w^\top Qw
=-\operatorname{tr}\!\left[
M_V\Big(\sum_jw_jS_j\Big)\Big(\sum_jw_jS_j\Big)^\top
\right]\ge0,
\]

所以这是凸可行集合上的凹二次最大化。无约束且 \(Q\succ0\) 时 \(w^*=Q^{-1}d\)。对于 simplex，正确条件是

\[
Qw-d+\nu\mathbf1-z=0,\quad
w,z\ge0,\quad\mathbf1^\top w=1,\quad z_jw_j=0.
\tag{19}
\]

再有线性资源约束时，应加入对应的非负乘子。奇异 Q 可能产生多个最优权重；不能总写一个逆矩阵。若 M 不为负半定，Q 是否 PSD 仍须单独检查；若 Q 非 PSD，就不能据这些一阶条件声称全局最优。

式 (18) 是固定时间、状态、value 及真实条件核上的动作子问题。即使每个局部 QP 都精确求解，仍要式 (7) 的 value/模型证据来获得整条政策的保证。它更不是所有 encoder、Hepta 参数和 decoder 的共同凸训练问题。

### 5.2 随机路由与资源时间分配需要使用自己的扩散 law

若实际操作是在每个无穷小步按当前状态的 π 做局部随机化，并已满足 relaxed-control 或相应快切换极限的条件，生成元为 \(\sum_j\pi_j\mathcal L^j\)，其扩散协方差是
\(\sum_j\pi_jS_jS_j^\top\)，不能换成
\((\sum_j\pi_jS_j)(\sum_j\pi_jS_j)^\top\)。
对应 Hamiltonian 对 π 线性，若没有其他约束或正则项，最优一般可以选一个极点。

若只在根时刻抽一次完整政策编号 I，随后始终执行该政策，未扩充的混合状态过程一般不是 Markov，不能用最初的 π 固定加权生成元。应把已知 I 或正确的可见后验 belief 纳入状态。根 coin 之前的整条路径 law 可以做线性混合；这正是 FINITE_POLICY_CALIBRATION_CONVEX_CERTIFICATE.zh-CN.md 的另一个、明确定义的优化问题。

独立生成器按时间份额获得计算时，方差也常按时间线性累计。只有明确的同时受控噪声组合才允许式 (17)。四种模态的名字、encoder 输出四个向量，或观测到四个分数相关，都不足以建立这种状态方程。

## 6. 一个可手算的局部例子

取一维状态，某一点 \(V=2,V_s=1,V_{ss}=-1\)，所以 \(M_V=-2\)。两条真实同时噪声通道为
\(S_1=(1,0), S_2=(1/2,1)\)。令 \(d=(4/3,2)\)，权重属于二元 simplex。则

\[
Q=\begin{pmatrix}2&1\\1&5/2\end{pmatrix}\succ0,\qquad
w^*=(1/3,2/3).
\tag{20}
\]

因为 \(Qw^*=d\)，对任何可行 w，

\[
H(w^*)-H(w)=\tfrac12(w-w^*)^\top Q(w-w^*)\ge0.
\tag{21}
\]

这是一项对整个 simplex 的证书，不是只比较几个抽样权重。若错误删除跨通道协方差，得到的权重会变为 \((11/27,16/27)\)；若错误删去式 (16) 的 NDU 风险项，则变成 \((1/15,14/15)\)。这些都是不同的局部目标。

在正确权重处，同时噪声组合方差为 \(8/9\)，随机路由方差为 \(7/6\)。因此两种操作也不能靠共用一个权重变量就视作同一过程。

这个例子只说明指定局部 law 下的数学结构；没有声称这些 V 的导数或噪声矩阵已经从真实多模态实验中识别。

## 7. 对训练、推理和验收的具体要求

训练时可以拟合正值 continuation 或逆值、可行 actor 与真实受控核；正确的一阶参数梯度仍须保留 encoder 到状态、状态到 actor、Hepta 转移及最终 emission 的所有适用路径。对固定 θ 的 HJB verification 不消除这些训练路径，也不建立优化 θ 的全局收敛。

推理时，只有实际具备式 (17) 的操作才求解对应 QP。若实际执行的是离散行动、query、verify、STOP 或非局部 reset，就使用真实离散或混合算子；不能为了得到 \(Q^{-1}d\) 而换掉执行过程。

生成分布拟合另受 RECURSIVE_PROPERNESS_AND_CALIBRATION.zh-CN.md 的限制。NDU 政策可以改变最终交付 law，正确求得最高 NDU 也不等于恢复真实联合分布。需要保留信息层次正确的 proper risk，或执行有证据的校准约束。

本篇证书应报告四个量：终值／边界误差、全域 Bellman 残差、动作求解误差、以及共同正下界。遗漏任何一项，都不能从“训练 loss 小”直接推到“最优输出组合已求得”。资源预算、费用与停止合法性是政策可行性的前提，也不包含在一个未解释的残差常数中。

## 8. 独立算术检查

配套 verify_harmonic_hjb_certificate.py 以 Fraction 核验多维 Itô 逆变换恒等式、带相关项的动作二次型、完整平方形式的全域最优性，以及零折现、常数即时效用的一状态政策差上界。它不调用神经模型、PDE 求解器、随机采样或优化器。

真实 Hepta 条件核上的 sup 残差、连续近似误差、原始多模态联合校准和大模型性能仍需实际证据。本篇没有将有限算术检查冒充这些证据。
