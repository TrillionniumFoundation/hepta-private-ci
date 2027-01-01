# 固定 R19 reset 参数族的 Poisson 缓存与有证据的标量读出 — 003

状态：**独立条件理论；0 新科学执行、0 模型、0 native、0 owner 写入。** 本稿不修改已冻结的四状态六组控制，也不借用原七组 Markov 控制的执行资格。没有测量新的矩阵、速度或任务收益。

**002 记号修正：** 保留原 001 blob afef95ab7f45547f058d0cc0148e3c077a23f5c6。001 第 5 节误将平稳常数 c=π₀u 与原 R19 的物理衰减和混用；本版把指数显式写为 −(a₋+a₊)a，并补齐 γ、a₋/a₊、E/C 定义。其余证明、误差界及 0 执行状态不变。这是需要修正的公式记号，不能把原歧义版本直接用作实现公式。

**003 实现口径补充：** 保留 002 blob a6d71918391215d3a7203f9c420e36466aa68057。第 8.1 节明确整个最终求值图的减/乘/除/加舍入均须覆盖，或证明已由输入界吸收。精确代数公式和其他证明不变，仍为 0 新执行。

## 1. 固定对象及真正共享的部分

固定 R19 的物理参数 D、β、常数时钟 s、h、q，固定活动/年龄分区、尾节点、同一有限输入读出与节点顺序，仅改变 reset 位置 a。令 n 为有限节点数，采用行随机矩阵约定：

\[
Q_a=Q_0+u v_a^\top,\qquad v_a^\top\mathbf1=0.
\]

这里 Q₀ 对应固定基线 reset a₀；u 是共同的输出方向，活动节点 x_i 的 u_i=e^{-qh}L_q(x_i)，年龄节点 z_i<h 的 u_i=e^{-q(h-z_i)}。对有限且合法的节点，0<u_i≤1。a 改变的是输入泛函 vₐ，不意味着所有 vₐ 都互为标量倍数。

设基线及所讨论的新矩阵均是对应源公式的行随机矩阵，基线不可约。以下原始 Poisson 证明可以在每个新矩阵不可约的条件下使用；R19 的正核或第 4 节的共同 reset 分解提供更具体的条件。不能把任意编辑后、未验证为行随机的矩阵套入公式。

奖励/保护向量 r∈Rⁿ 固定，不随 a 改变；其值是该有限链**每一步**的读出。它不是未经说明的固定 T 终端目标、物理每秒速率或整个模型的能力指标。若观察时刻、物理 holding time、奖励定义也随参数变，必须另外声明相应目标。

## 2. 只需 K+1 个基线 Poisson 方程

令基线平稳行为 π₀，π₀Q₀=π₀、π₀1=1。定义

\[
\eta_0=\pi_0r,\qquad c=\pi_0u>0.
\]

固定零均值规范的两个 Poisson 解为

\[
(I-Q_0)\phi=r-\eta_0\mathbf1,\qquad \pi_0\phi=0,
\]
\[
(I-Q_0)\psi=u-c\mathbf1,\qquad \pi_0\psi=0.
\]

有限不可约链的 I−Q₀ 在去常数模式上可逆；即便链有周期，这两个代数方程仍有唯一的零均值解。若用无穷级数构造，则需额外的收缩/混合条件；不能把代数可逆与逐步分布收敛混为一谈。下面 R19 的 uniform minorization 会给出这一额外条件。

对新 reset a，设 πₐ 为其平稳行，记

\[
A_a=v_a^\top\phi,\quad B_a=v_a^\top\psi,\quad d_a=1-B_a.
\]

则

\[
\boxed{\eta_a=\pi_ar
=\eta_0+\frac{cA_a}{d_a}.}
\]

### 2.1 不用形成 πₐ 的直接证明

新平稳性给 πₐ(I−Qₐ)=0，因此

\[
\pi_a(r-\eta_0\mathbf1)
=\pi_a(I-Q_0)\phi
=(\pi_au)\,v_a^\top\phi.
\]

同样，

\[
\pi_au-c
=\pi_a(I-Q_0)\psi
=(\pi_au)\,v_a^\top\psi,
\]

所以

\[
\boxed{d_a=\frac{c}{\pi_au}>0},\qquad
\pi_au=\frac{c}{d_a}.
\]

代回即得目标公式。正分母不是从一个近似数值“看起来为正”推断出来的；它来自源矩阵有效性、平稳概率和共同方向 u 的严格正性。

取 u_min=min_i u_i>0、u_max=max_i u_i，则

\[
\frac{c}{u_{\max}}\le d_a\le \frac{c}{u_{\min}}.
\]

这也是可用于数值外包围的结构性信息，但 u/c 的界本身必须经过验证。有限节点中的 u_min 可以很小，不能声称该下界在网格扩展或参数改变后仍统一良好。

### 2.2 与锚定逆公式一致

若 Z₀=(I−Q₀+1π₀)⁻¹，则

\[
\phi=Z_0(r-\eta_0\mathbf1),\quad
\psi=Z_0(u-c\mathbf1).
\]

由 Z₀1=1 和 vₐ1=0，Aₐ=vₐZ₀r，Bₐ=vₐZ₀u。这正是完整平稳更新公式左乘 r 后的结果。新公式省掉的是每次形成 πₐ 的 n 个分量；不是省掉基线平稳/Poisson 求解、真实系数求值和误差验证。

## 3. 多奖励和保护目标：共用一个分母

对事先固定的 K 个向量 r_k，各解一次 φ_k，并保存 η₀,k。ψ 只需解一次。每个新位置仅需

\[
A_{a,k}=v_a^\top\phi_k,\qquad B_a=v_a^\top\psi,
\]
\[
\eta_{a,k}=\eta_{0,k}+\frac{cA_{a,k}}{1-B_a}.
\]

这些目标共用物理矩阵、u、π₀、ψ、c、Bₐ。若 r_new 是已保存奖励基底的已知线性组合，Poisson 解和基线读出也可按同样组合取得；若目标超出该线性张成空间，不能声称无需新求解。

特别地，

\[
\eta_{a,k}-\eta_{0,k}=\frac{cA_{a,k}}{d_a}.
\]

由于 c,dₐ>0，改善/退化的符号就是 Aₐ,k 的符号。保护约束可直接对这个差做保守界，而不必把同一个不确定 η₀ 错当两个独立量、重复扩大误差。结论只覆盖所声明有限链的平稳平均目标，不是对每个状态、每条轨迹、固定时间或未列举旧能力的保持证明。

### 3.1 共用 u 不等于一维全局最优化

对每个真实 a，公式均可精确求值；但 Aₐ,k 与 Bₐ 是随 a 变化的真实函数，vₐ 的方向一般变化。不能据此将任意 reset 位置搜索化成同一个 z 的二次投影，更不能把一次端点查询称为全局最优。

只有另有已证明的子族 vₐ=t v_* 时，才有共同坐标

\[
z=\frac{t}{1-t\,v_*^\top\psi},\quad
\eta_{t,k}=\eta_{0,k}+c(v_*^\top\phi_k)z.
\]

例如已明确允许的“两端独立随机 reset”扩展会沿端点弦线，但概率 p 与幅度 t 需要先经此前推导的非线性映射。原确定位置的真实中间 a 不一般在该弦线上。对 z²、p²、a² 的惩罚也是不同目标；不得互相替代后宣称原目标闭合。

## 4. R19 自身提供一个更具体的混合证书

完整 resolvent 的自由项都非负。对固定投影，定义与 a 无关的非负矩阵 W：

- 活动行的自由项是 qF_f(x)+qL_q(x)G_g；
- 年龄行的自由项是 q∫_z^h exp(−q(t−z))g(t)dt。

令概率行

\[
w_a^\top f=q\,\mathcal r_a(\Pi f)
=q\,\frac{F_f(a)+L_q(a)G_g}{1-e^{-qh}L_q(a)}.
\]

全 1 输入给 wₐ1=1，因此

\[
\boxed{Q_a=W+u w_a^\top},\qquad
W\ge0,\quad W\mathbf1=\mathbf1-u,\quad
v_a=w_a-w_0.
\]

这里 \(\mathcal r_a\) 是已冻结 reset 桥接稿中的输入泛函，和奖励向量 r 不同。上式保留了活动与已有年龄的完整自由项，不能漏掉年龄质量后再归一化。

取 δ=u_min>0，则每个 Qₐ 满足 Qₐ≥δ 1wₐ。于是其 Dobrushin 收缩系数至多 1−δ：

\[
\|(\mu-\nu)Q_a\|_1\le(1-\delta)\|\mu-\nu\|_1,
\quad
\operatorname{span}(Q_a x)\le(1-\delta)\operatorname{span}(x).
\]

δ=1 是所有行相同的平凡情形；通常 R19 有 0<δ<1。这里 span(x)=max x−min x。同一 δ 可界住这个固定有限节点族中每个矩阵的收缩，但 minorization 的概率行 wₐ 本身随 a 变；不能把它误写成任意跨模型、跨时刻共享同一个环境核。

这个证书不必从所有 n² 个元素中找一个最小元素。u 的解析表达直接给出 δ；实际格式中仍需要严格下界 δ_L>0。活动尾代表变远时 u_min 可以指数变小；这可能使残差证书很松，绝不是均匀、廉价混合的保证。

### 4.1 等价的 renewal-ratio 缓存，可作为另一个已声明算法

由于 ||W||∞≤1−u_min<1，N=(I−W)⁻¹ 存在且非负。平稳方程给

\[
\pi_a(I-W)=(\pi_au)w_a,\quad
\pi_a=\frac{w_aN}{w_aN\mathbf1}.
\]

因此另一个完全等价的标量表达是

\[
\eta_a=\frac{w_a e_r}{w_a t},\qquad
e_r=(I-W)^{-1}r,\quad t=(I-W)^{-1}\mathbf1.
\]

分母正；1/u_max≤t_i≤1/u_min。这个变体可以预解 K+1 个关于共同自由核 W 的系统，而不先构造 π₀。它是这里已有 reset 分解的推论，不是当前已经执行的另一套 solver。若采用它，误差、原件、工作量和 source identity 必须单独固定，不能在一次失败后无记录地切换算法。

## 5. 如何真正复用 R19 泛函，避免每次形成 v 或 π

对任一已保存读出向量 f（例如 φ_k 或 ψ），

\[
v_a^\top f
=q[\mathcal r_a(\Pi f)-\mathcal r_{a_0}(\Pi f)].
\]

右侧只需两个标量泛函，基线项可缓存。固定常数时钟与 q>0 时，物理衰减率定义为

\[
\gamma=\sqrt{\beta^2+4Dqs},\qquad
a_-=\frac{\gamma-\beta}{2D},\quad
a_+=\frac{\gamma+\beta}{2D}.
\]

本稿的 c 始终表示 π₀u，**不能**把它用于上述物理指数。令 a 位于原活动格 [l,u]，读出在该格为 f_j。对于 t≥l，定义原正格系数

\[
E(\rho,\Delta)=\frac{1-e^{-\rho\Delta}}{\rho},\quad \rho>0,\ \Delta\ge0,
\]
\[
C(l,t)=E(a_-,t-l)
-e^{-a_-(t-l)-(a_-+a_+)l}E(a_+,t-l)\ge0.
\]

预先保存各格端点的 P(l)、S(u) 与固定年龄积分 G_f，则

\[
P(a)=e^{-a_-(a-l)}P(l)+C(l,a)f_j,
\]
\[
S(a)=E(a_+,u-a)f_j+e^{-a_+(u-a)}S(u),
\]
\[
F_f(a)=\frac{s}{\gamma}
[P(a)+(1-e^{-(a_-+a_+)a})S(a)].
\]

然后用原完整 reset 标量求 \(\mathcal r_a\)。先定位 a 所在格，正指数衰减、E/C 和物理分母
\(B_{\rm phys}(a)=1-e^{-qh}L_q(a)\)
可在 K+1 个读出之间共享；它与平稳更新分母 dₐ=1−vₐψ **不是同一个量**。物理分母下界 1−e^{-qh}>0 也需根据已验证参数与指数界使用。

若限定 0<a≤L，可以沿用原 L≥a 的节点/尾语义条件。a>L 也能按常数尾公式做代数求值，但已超出此前部分弱尾界的假设，不能自动继承其有限时域资格。改变 h 时已有年龄状态的含义变化；改变 D/β/s/q、分区或 readout identity 时，原缓存也不能继续冒用。

### 5.1 明确成本，而非无条件的线性总成本

| 阶段 | 在声明条件下可复用什么 | 必须计入的费用 |
|---|---|---|
| 基线准备 | 同一 Q₀ 或 W、固定 K 个目标 | 基线 π、K+1 个 Poisson/线性系统、条件数/混合证书、残差与源码验证 |
| 扫描缓存 | 固定 φ_k、ψ 及源参数 | 每个读出的 P/S/G，通常 O((K+1)(N+M)) 算术与存储；任意精度位费用另计 |
| 单位置查询 | 同一位置共享物理系数 | 格定位通常 O(log N)，再 O(K+1) 标量算术；特殊函数/严格包围/编码/失效检查另计 |
| 多候选选择 | 固定有限候选位置表 | 候选数量乘查询费用，失败与筛选成本；不证明连续参数全局最优 |
| 安装及使用 | 仅沿原 owner 合同 | 授权、当前性、工件验证、迁移、回滚、真实结果与资源观察 |

稠密分解可需要 O(n³+(K+1)n²) 算术；matrix-free 迭代每步可调用 R19 线性扫描，但迭代次数依赖混合/条件数、目标误差和实际格式。不能把“每次扫描线性”写成“全部预解线性”。本稿未实测任何硬件时间，也不据此宣称胜过 BP、Transformer 或现有专用求解器。

从原 readout 到 φ/ψ 的缓存本身也有大小与保留策略；所有物理/目标/网格/runtime 身份都必须进入失效条件。跨 Cell 不同基底、不同上下文或不同观测模型不能只靠同名参数共享这些缓存。

## 6. 有限精度：先分清真对象、编码对象和实际运算

以下全是**条件外包围**。需要给出真实源模型 Q₀、u、r、wₐ 的有效区间，以及本次实际计算产生的舍入/求解残差界；不能把观察到的一个小残差当作这些条件已经成立。

设 \(\widehat Q_0\) 是声明的编码 Markov 矩阵，且有经过验证的行误差界

\[
e_Q\ge\max_i\sum_j |(Q_0-\widehat Q_0)_{ij}|.
\]

实际浮点算子的某次全 1 输出为 1，不足以证明它对所有输入就是某个精确线性 Markov 矩阵。若使用“理想编码系数矩阵+实际乘加误差”的两层语义，两层误差必须分别加入。R19 的正系数上下算子与归一费用可用于第一层；本稿没有替其完成机器资格。

### 6.1 基线平稳误差、η₀ 和 c

要求 \(\widehat\pi\) 是已验证的归一非负概率行。若其归一只在误差内成立，应先声明一个实际概率解释及转换误差，不能直接借用以下零和界。

取 δ_L>0 为基线 Dobrushin gap 的严格下界，例如上一节 u_min 的严格下界。若 \(\widehat\rho\) 上界住实际残差
\(\|\widehat\pi\widehat Q_0-\widehat\pi\|_1\)，包括残差计算误差，则

\[
\epsilon_\pi=\min\left\{2,\frac{\widehat\rho+e_Q}{\delta_L}\right\}
\quad\Longrightarrow\quad
\|\widehat\pi-\pi_0\|_1\le\epsilon_\pi.
\]

证明：令 e=\(\widehat\pi-\pi_0\)，则 e1=0 且
e=eQ₀−(\(\widehat\pi Q_0-\widehat\pi\))。
利用零和行的 L1 收缩并移项即可。

若 \(\|r-\widehat r\|_\infty\le\epsilon_r\)、\(\|u-\widehat u\|_\infty\le\epsilon_u\)，并分别有实际 dot 舍入界 ε_dot,η、ε_dot,c，则对计算的中心值 \(\widehat\eta_0,\widehat c\)，

\[
\epsilon_{\eta_0}
\le \tfrac12\operatorname{span}(\widehat r)\epsilon_\pi
+\epsilon_r+\epsilon_{\rm dot,\eta},
\]
\[
\epsilon_c
\le \tfrac12\operatorname{span}(\widehat u)\epsilon_\pi
+\epsilon_u+\epsilon_{\rm dot,c}.
\]

零和误差与 span 的 1/2 系数来自把向量减去其最大最小值的中点。计算 \(\widehat\pi\widehat Q_0\) 的实际行作用/转置应用仍有费用，不能因为已有列向扫描就把它记为零。

### 6.2 Poisson 残差只需控制 span，不必放大任意规范常数

令 \(\widehat\phi\) 为保存的近似向量，不要求它恰好满足零均值。定义可计算残差

\[
\widehat g_\phi=
\widehat r-\widehat\eta_0\mathbf1
-(I-\widehat Q_0)\widehat\phi.
\]

实际保存的残差记为 \(\widetilde g_\phi\)，要求 \(\|\widetilde g_\phi-\widehat g_\phi\|_\infty\le\epsilon_{\rm res,\phi}\)。由于 Q₀ 与 \(\widehat Q_0\) 行和均为 1，

\[
\operatorname{span}[(Q_0-\widehat Q_0)\widehat\phi]
\le e_Q\operatorname{span}(\widehat\phi).
\]

故可以取

\[
S_\phi=
\frac{\operatorname{span}(\widetilde g_\phi)
+2\epsilon_{\rm res,\phi}+2\epsilon_r
+e_Q\operatorname{span}(\widehat\phi)}
{\delta_L}
\]

使 \(\operatorname{span}(\phi-\widehat\phi)\le S_\phi\)。同理，

\[
S_\psi=
\frac{\operatorname{span}(\widetilde g_\psi)
+2\epsilon_{\rm res,\psi}+2\epsilon_u
+e_Q\operatorname{span}(\widehat\psi)}
{\delta_L},
\]

其中 \(\widehat g_\psi=\widehat u-\widehat c1-(I-\widehat Q_0)\widehat\psi\)，\(\widetilde g_\psi\) 是实际保存的残差，并有相同定义的逐分量误差界 \(\epsilon_{\rm res,\psi}\)。

证明可以直接用 seminorm：若 (I−Q₀)e=g，则
span(e)≤(1−δ_L)span(e)+span(g)。
η/c 的中心误差是常数向量，在 span 中消失；这不意味着它们在最终绝对读出中没有误差。若 \(\widehat Q_0\) 没有同样的精确行和，上式 e_Q span 的改进不能用；应先建立合法语义，或退回经过证明的 \(2e_Q\|\widehat\phi\|_\infty\) 型界并单独计行和误差。

## 7. 新位置的 A/B 外包围可以不显式形成 v

对保存的 \(\widehat\phi_k\)，由源 R19 的区间系数与完整 reset 公式，直接得到

\[
J_{a,k}\supset
w_a^\top\widehat\phi_k-w_0^\top\widehat\phi_k.
\]

J 必须包括两处泛函求值、缓存 P/S/G、指数、物理分母和实际运算误差。u、物理参数、网格、readout 与 baseline 的身份必须一致；区间只表示同一源对象的不确定性，不能假造相互独立的参数取值。

由于 vₐ=wₐ−w₀ 是两个概率行之差，vₐ1=0、||vₐ||₁≤2，

\[
|v_a^\top(\phi_k-\widehat\phi_k)|
\le \tfrac12\|v_a\|_1 S_{\phi_k}\le S_{\phi_k}.
\]

因此

\[
A_{a,k}\in J_{a,k}+[-S_{\phi_k},S_{\phi_k}],
\]
\[
B_a\in J_{a,\psi}+[-S_\psi,S_\psi].
\]

如果另有更小的严格 \(\|v_a\|_1\) 上界，可用其替代 2；没有则保留 2。这个做法避免为每个 a 形成 n 维 v，也不需要对近似 v 强行“补最后一项”以假装精确质量为零。

若确实形成了 \(\widehat v\)，并已知 \(\|v-\widehat v\|_1\le\epsilon_v\)，一个可用的显式界是

\[
\epsilon_A\le
\tfrac12(\|\widehat v\|_1+\epsilon_v)S_\phi
+\tfrac12\epsilon_v\operatorname{span}(\widehat\phi)
+\epsilon_{\rm dot,A},
\]

但第二个 1/2 span 项要求 \(\widehat v1=0\) 也成立。否则必须将该项换成
\(\epsilon_v\|\widehat\phi\|_\infty\)，或给出有误差计账的重中心化。B 同理。近似向量上的规范变换不能被无条件当成精确不变性。

## 8. 最终区间、显式误差界与拒绝条件

用 E₀,k、C、A_k、B 表示以上得到的真值区间，令 D=1−B。若 D 的严格下界大于 0，则

\[
\boxed{\eta_{a,k}\in E_{0,k}+C\,A_k/D}
\]

按向外舍入的区间运算解释。乘积在四个端点中取 extrema，正分母也按完整符号处理；A 可以跨零，不允许默认奖励非负。区间依赖会使界变松，但不使其失去外包围性。

如果 D 的原区间含 0，不能截掉负值后继续。只有另有已验证的源性质与 C/u 界，才可把它与

\[
[c_L/u_{\max,U},\,c_U/u_{\min,L}]
\]

相交；交集必须非空且有严格正下界。C 本身也可与真实概率加权范围 \([u_{\min,L},u_{\max,U}]\) 相交。空交集表示证书互相冲突，必须拒绝。没有这些结构证书则直接拒绝或返回未确定，不能用一个“足够小的正数”替代分母。

对于已验证的这个固定有限 R19 族，dₐ 理论上不会为零。数值过程出现零/负分母，不能未经检查命名为物理相变；首先是来源、求解、误差证书或实际算术未达到可接受条件。

### 8.1 中心值的显式绝对误差

如果有
|η₀−η̂₀|≤εη、|c−ĉ|≤εc、|A−Â|≤εA、|B−B̂|≤εB，
且 \(\widehat d=1-\widehat B\)、\(d_L=\widehat d-\epsilon_B>0\)，则

\[
\left|\eta_a-\left(\widehat\eta_0+
\frac{\widehat c\,\widehat A}{\widehat d}\right)\right|
\le \epsilon_\eta+
\frac{|\widehat c|\epsilon_A+|\widehat A|\epsilon_c+\epsilon_c\epsilon_A}{d_L}
+\frac{|\widehat c\widehat A|\epsilon_B}{d_L\widehat d}.
\]

这是代数误差界；其中 d̂=1−B̂ 和 ĉÂ 按精确实数解释。实际实现中，减法、乘法、除法以及最终加法的整个求值图若有舍入，都必须另给误差并合成，或证明相应误差已被输入区间吸收；不得只计最后的除法/加法。推导是先拆分真实与近似分子，再用
|1/d−1/d̂|≤εB/(d_L d̂)。
不需要假设四种误差独立。

若只判断相对基线的保持或改善，可直接对 C A_k/D 作界，免去同一 E₀,k 的重复使用。只有其严格下界超过事前固定阈值，才是这个固定平均目标下的已证裕量。它不自动成为真实收益置信区间。

### 8.2 拒绝条件必须属于具体实现合同

至少在以下情况不给出已资格的数值或更新：

- 源模型/网格/任务/readout/runtime 身份不匹配，或 reset 改变了未声明的状态语义；
- 原概率/非负/质量或当前状态证书缺失；
- u_min 或混合 gap 无严格正下界，Poisson 解的存在/误差没有其他已证明证书；
- 系数、残差、基线或输入误差只靠经验小量，没有可用上界；
- 非有限值、过宽区间、分母未证正、结构区间冲突，或固定保护裕量无法区分正负；
- 超过已冻结算术、字节、求解/查询数量或时间预算；
- 外部奖励/成本本身没有合法来源，或试图把此读出验证升级为 owner 采用权限。

“未能证明”不等于真实模型必然退化；正确状态是拒绝/不确定。相反，一个源内数学裕量也不等于未覆盖任务或未来分布的保持。

## 9. 能闭合与不能闭合的距离

本稿把“任意真实 reset 端点的整条平稳更新”缩成有限固定目标的 Poisson 缓存与标量泛函。它还给出了源内共同 reset 分解所产生的正分母及混合证书，并允许把查询、基线求解、模型/格式和保护裕量误差一同外包围。它不需要在每个 a 查询时重新构造 πₐ 或新解 K 个系统。

它没有解决原 R19 固定初态/固定物理时刻/预平滑读出的完整误差，也没有把任意 a 搜索变为同一个方向的凸问题。确定不应期仍不是有限固定 CTMC；随机 reset 仍是另一个合同。新观测模型、任务奖励或基底的学习需要独立数据与训练证据，不能从这个解析查询公式推导为零成本或全面无 BP。

后续若实现，最小接口应绑定共同源 generation、固定目标基底、缓存 φ/ψ 或 renewal-ratio 解、混合/残差证书、候选 a 和完整区间结果；原 owner 自己决定是否接纳其合法候选。本稿没有创建这种接口或执行任何 adoption。不能把论文中的“可计算”登记成工具已上线。

## 10. 固定来源与本稿身份

- R19 正扫描、有限投影、完整 reset/已有年龄、算术包围：
  [THEORY_ZH.md@8774b736](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/tools/hcsn/stateful_linear_operator_20261231_r19/THEORY_ZH.md)，blob 25a0e409b27d01750916501f776e905643a69628。
- R18 完整状态与实际物理 reset：
  [STATEFUL_RESOLVENT_ZH.md@8774b736](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/tools/hcsn/stateful_resolvent_20261231_r18/STATEFUL_RESOLVENT_ZH.md)，blob 0f387b0d38d78d73595c796fe69a029cdcade303。
- 独立 reset 桥接稿：blob 29e4794efe45c4107e3f7e1716758242b8642fbd。
- 有限 Markov 秩一理论：blob 3a405a0d0e36473b5f000f53a00842f1af9b1195。
- 四状态控制候选独立冻结：source e41905304ed70480046de13e7ebb68d1051dcfbd、protocol 3d18d36b0b9fdb0c4d913812b4143caa8d54ecce。本稿没有修改或执行它们。

本稿的证明为对这些固定源公式的独立推导。线性 Poisson 方程、Dobrushin 收缩、renewal reward 与区间误差分析属于经典工具；本稿不声称发明这些一般方法。这里的新范围是把它们明确连到原 R19 的共同 reset 方向、实际泛函缓存和可拒绝的有限精度合同。
