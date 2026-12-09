# 从有限 law-state 教师到神经 actor：可传递的证书及表征阻断

## 1. 本文闭合的范围

固定同一个 encoder、完整历史转移核、合法行动集合、路径预算、外部目标 Q、完整 joint-output 核以及 harmonic 偏好。教师 π★ 可以来自已冻结的有限 history-grid 全局求解器。学生只改变这些合法行动上的概率行；学生可以由神经网络给出，但本文组件使用可精确表示的行值，不运行神经训练。

初始输入的 encoder 状态必须相同。所有历史均有合法的学生概率行，包括教师零概率到达的历史。若 STOP 提前出现，用显式吸收状态补齐共同有限时域。源码当前要求这个共同有限时域，并在不满足时拒绝。

本证书不允许同时更新生成器或 encoder。Hepta 重置原子的支撑随参数变化时，两条完整状态路径律甚至可以互相奇异，不能把下面的 actor KL 公式直接当成全参数训练保证。

## 2. 教师占用律下的 KL 已足够控制完整输出律

令 ν★_t 为教师在时刻 t 的完整可观察历史占用律，并定义

\[
d_t=\mathbb E_{h\sim\nu_t^\star}
  \mathrm{KL}(\pi^\star(\cdot\mid h)\Vert\pi_\psi(\cdot\mid h)),
\qquad D=\sum_t d_t.
\]

生成核与初始律相同，路径密度比中的这些因子相消，所以

\[
\mathrm{KL}(P^\star_{\rm path}\Vert P^\psi_{\rm path})=D.
\]

若教师正质量行动被学生赋零质量，则 D=∞，源码拒绝有限证书。教师零占用历史不贡献 D，但学生在这些历史仍须合法且总定义。离开教师常见历史的概率已由整条路径律的距离计入，不能据此允许未定义行为。

对于任意两概率律 P、Q，取 A={dP>dQ}。log-sum 不等式将相对熵降为在 A 上的 Bernoulli 相对熵。固定 q，对 p 的二阶导数为 1/[p(1−p)]≥4，且在 p=q 处值和一阶导数均为零。因此 KL≥2(P(A)−Q(A))²，即

\[
\delta:=\mathrm{TV}(P^\star_{\rm path},P^\psi_{\rm path})
\le\min(1,\sqrt{D/2}).
\]

完整 joint-output 是路径的可测函数，因此其 TV 不大于 δ。这里必须保留文字、声音、图片、视频的联合输出；分别匹配四个边际不能替代这一结论。

对于同一固定 Q、0≤k≤1 的 proper kernel risk

\[
R(P,Q)=\mathbb E_{P\otimes P}k-2\mathbb E_{P\otimes Q}k+
\mathbb E_{Q\otimes Q}k,
\]

乘积律的两次替换给出 |R(Pψ,Q)−R(P★,Q)|≤4δ。源码另用 PSD 核下 0≤R≤2 截断此界。期望路径成本在 [c_min,c_max] 中时，差值不超过 (c_max−c_min)δ。硬路径预算由合法行动 mask 保证，不由这个期望界替代。

## 3. Recursive harmonic 价值传递

令 W=1/U，递推

\[
W_t(h)=F_h\big(\mathbb E[W_{t+1}(H')\mid h]\big),
\quad F_h(z)=\frac{z}{i_hz+\beta_h},\quad i_h\ge0,\ \beta_h>0.
\]

在共同正包络 m_t≤W_t≤M_t 上，取

\[
L_t=\sup_{h:\,|h|=t}\frac{\beta_h}{(i_hm_{t+1}+\beta_h)^2},
\quad C_t=\Big(\prod_{s=0}^{t}L_s\Big)(M_{t+1}-m_{t+1}).
\]

在两个条件均值间加减教师行动下的学生 continuation，有

\[
e_t(h)\le L_t\left(
\mathbb E_{\pi^\star,K}[e_{t+1}(H')\mid h]
+(M_{t+1}-m_{t+1})\mathrm{TV}(\pi^\star_h,\pi_{\psi,h})\right).
\]

展开并用前述 Bernoulli 论证和 Jensen/Cauchy–Schwarz：

\[
|W_\psi-W_\star|
\le\sum_tC_t\sqrt{d_t/2}
\le\sqrt{\tfrac12(\sum_t C_t^2)D}.
\]

每项也可截为 C_t，并将总界截到根包络宽度。正下界 m_0 给出
|Uψ−U★|≤|Wψ−W★|/m_0²。源码保留实际逐层 KL，避免丢掉哪些决策层需要精度的信息。

例如固定三层 i=1/16、β=1、G∈[1,2] 时，W 的根包络为 [16/35,16/19]；三个 C 为 4352/11025、8448/20825、512/1225。这些是该明确偏好 profile 的数值，不能套到不同运行收益或随机停止定义。

## 4. 约束余量与“全局”含义

教师风险距离 cap 有余量 η>0 时，充分条件 D≤η²/8 保证学生不穿越该 cap。没有余量时，再小的非零误差界也不能证明可行。期望成本约束同样需要相应余量，或直接用源码精确计算的学生风险/成本确认。

若教师在有限族中的最优性缺口至多 ε_teacher，则

\[
W_\psi-V^\star_{\rm finite}\le\varepsilon_{\rm teacher}+E_W.
\]

学生若不属于该有限族，左侧可为负；不能把它宣称为非负“最优性 gap”。若要与更大的连续策略类比较，必须另加经过证明的 grid/class approximation gap，并保持比较的可行集一致。已求出的有限族零 gap 不能替代这个步骤。

有限输入目录上的占用加权 KL 也不等于未知输入泛化保证。教师若用 TEST 的目标条件律生成蒸馏标签，就已改变训练/测试分工；源码证书不赋予这样做的科学正当性。

## 5. 表征压缩造成不可训练消除的误差

让学生只见 r(h)，并把时间、合法支持和明确行动对齐纳入 r。对于同一组 g，教师占用质量为 w_g，最优共享行是

\[
q_g(a)=\frac{\sum_{h:r(h)=g}\nu^\star(h)\pi^\star(a\mid h)}{w_g}.
\]

直接展开对数可得

\[
\sum_h\nu^\star(h)\mathrm{KL}(\pi^\star_h\Vert\pi_{\psi,r(h)})
=D_{\rm rep}+\sum_gw_g\mathrm{KL}(q_g\Vert\pi_{\psi,g}),
\]

其中 D_rep=Σ_hν★(h)KL(π★_h||q_r(h))。若该值为正，优化器不能消除由观察压缩造成的损失。源码要求显式 action_alignment，防止把不同合法支持仅因宽度相同就当作相同 actor 行。

冻结的两阶段完整 joint-output 例中，教师先选择 a0，观察 bit0/bit1 的概率为 3/4、1/4，然后分别选择不同输出。教师 P=Q=(3/4,0,0,1/4)，risk=0，成本=5/4，W=11824/19433。若丢掉观察 bit 而共享第二阶段行，KL 最优共享行是 (3/4,1/4)：

* 不可消除 KL 为 −(3/4)log(3/4)−(1/4)log(1/4)≈0.5623351446188084；
* 学生 joint law 为 (9/16,3/16,3/16,1/16)，风险=9/64，成本仍为5/4；
* 更强地，在首层固定 a0 的所有共享第二层行 (1−r,r) 中，风险恒为 5/4(r−1/10)²+9/80，其最小值 9/80 仍超过 cap=1/16。

最后一条只针对所声明的固定首层；没有宣称它涵盖任意修改首层的策略。完整历史表征的 D_rep 精确为零。

## 6. 可执行组件与接入

运行 `python components.py`。组件在四个学生上同时核查精确输出律、成本、harmonic 值、路径 KL 与逐层 KL 链式等式的有理向外区间、三个传递界以及压缩反例。所有核查已通过。计数为0条神经路径、0次优化器更新。

实际接入先冻结 Hepta generator/encoder，在 FIT 条件输入上产生有限控制教师；用教师可观测完整历史蒸馏同一合法 mask 下的 actor。记录每层占用 KL 与支持遗漏；对 representation 不足单列 D_rep。最终性能仍须以新的独立条件输出律评估，并沿已冻结 admission/e-process 约束确认。这个步骤连接有限 law-state 最优策略和可执行 actor，但没有证明整个神经生成器的全局最优。
