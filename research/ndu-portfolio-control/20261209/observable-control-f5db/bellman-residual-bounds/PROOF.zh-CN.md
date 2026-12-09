# 随机交付的 harmonic 控制：后验残差与策略损失验证界

## 1. 增量与已有推导的区别

本文固定生成参数、完整观察规则、资源账本和偏好，不论证自然媒体模型的训练收敛。

仓内已有的结果不能重复记作本轮新发现：

- `HEPTA-NDU-FULL-AUDIT.zh-CN.md` §18.2 已总结有限时域 harmonic Bellman 最优性及统一 `Q*` critic 误差导致的策略损失界，§19.1 已总结 TV/Wasserstein 表征误差传播。
- `harmonic-law-grid-b388/PROOF_AND_IMPLEMENTATION.zh-CN.md` §2、§4–6 已给出动作揭示时序、完整 law/preference 状态、有限控制和策略网格误差；§7–8 已区分终局采样与条件递归值。
- `positive-rr-stopped-b388/PROOF.zh-CN.md` 已正确处理真实随机 STOP、终局逆值条件积分与有限活动层数。

本文补的是可直接检验一个已给定 critic 的**后验 Bellman 残差**：不预先假设知道未知 `Q*` 的统一拟合误差，把真实转移、局部聚合器、随机交付和数值积分误差分开，得到值误差、实际贪心策略损失和最优动作的可验证充分条件。基础 Bellman 存在性与已有 Lipschitz 论证在下文重述，使前提完整；不把重述计作新理论。

## 2. 有限资源、完整状态和随机 STOP

### 2.1 预算只在有统一收费下界时给有限深度

令 `s` 为完整公开历史，或已经证明对未来条件核、合法动作、偏好和终值充分的 Markov 状态。状态包括时间、输入记忆、真实 core/decoder 状态与剩余资源。状态空间是标准 Borel 空间，合法动作来自一个固定有限标签集，合法 mask 可测且非空。

初始资源不超过 `B_max`，任何非 STOP 控制步的**实际路径费用**至少 `c_min>0`，没有退款；每条后继保留完整交付预算。则任何路径的非 STOP 步数至多

\[
H\le\lfloor B_{\max}/c_{\min}\rfloor.
\]

若交付必须另外保留固定下界 `d_min`，可用 `floor((B_max-d_min)/c_min)`。这只是逻辑资源步数界，不是实际墙钟或内存界。每步费用仅仅大于零还不够：费用 `2^{-n}` 的无穷序列总和为 1。无收费内部事件、无限首达重置、未终止 decoder，也不能从上述控制步数界推断会终止，必须在所定义的真实核内另行有界或几乎处处终止。

以下按最多 `H` 个继续决策层展开，深度 `H` 强制合法交付。已经 STOP 的路径不继续获得收入、不再运行模型；若为了表示方便补吸收坐标，只能使用 identity 聚合器。

### 2.2 STOP 的值包含尚未揭示的交付随机性

令一次实际交付的条件核为 `D_s(dy)`，输出及评价目标产生正效用 `G(s,y)`，满足

\[
0<G_{\min}\le G(s,y)\le G_{\max}<\infty.
\]

若交付前剩余一个 harmonic 聚合节点，STOP 的逆值为

\[
w_D(s)=g_{D,s}\!\left(\int G(s,y)^{-1}D_s(dy)\right),\qquad
g_{D,s}(z)=\frac{z}{i_D(s)z+\beta_D(s)}. \tag{1}
\]

identity 交付约定是 `i_D=0,beta_D=1`。真实 decoder 费用和状态转移必须已经进入合法性与交付核。若交付内部还有多次信息揭示，先按其实际递归树求值，不能把所有阶段合并成一次条件期望。终局目标可以是固定外部目标下的条件积分，但当前控制器不能提前读取尚未揭示标签。

即使 `i_D=0,beta_D=1`，式 (1) 也是 `E[1/G|s,STOP]`，一般不是 `1/E[G|s,STOP]`。仅在终值由停止时的状态确定时，才可以直接写 `1/G(s)`。

### 2.3 局部动作与正值范围

继续动作 `a` 的真实条件核为 `K_t^a(ds'|s)`，聚合器为

\[
g_{t,s,a}(z)=\frac{z}{i_t(s,a)z+\beta_t(s,a)},\quad
0\le i_t(s,a)\le I,\quad 0<\underline\beta\le\beta_t(s,a)\le\overline\beta<\infty. \tag{2}
\]

这些量在决策时已知。动作揭示的时序必须固定。对于动作相关系数，可用 identity 动作揭示节点再进入动作自己的聚合节点；随机动作在此时序的值是各动作逆值的凸组合。若采用决策前共享 `g`、先混合动作与后继再应用 `g` 的旧 profile，也必须保留该时序。两种约定的随机策略值一般不同，但各自的无额外约束最优动作均可取确定性：前者由线性取最小，后者由 `g` 严格递增取最小。

以下策略损失界针对已声明时序中的确定性策略，因此不交换这些随机化约定。

假设交付逆值有共同范围 `[l_D,u_D]`，其中 `l_D>0`。一个可计算的全部策略值范围是

\[
l_H=l_D,\quad u_H=u_D,
\]
\[
l_t=\min\left\{l_D,\frac{l_{t+1}}{I l_{t+1}+\overline\beta}\right\},\qquad
u_t=\max\left\{u_D,\frac{u_{t+1}}{\underline\beta}\right\}. \tag{3}
\]

有限深度保证所有 `l_t>0,u_t<infinity`。STOP 自己的系数若满足相应有界条件，式 (1) 例如给出 `l_D=1/(I_D+beta_D,max G_max)`、`u_D=1/(beta_D,min G_min)`。以下也允许更紧的、另经验证的共同区间。

## 3. 精确 Bellman 结论及其计算边界

定义动作值算子

\[
Q_{t,a}^{v}(s)=
\begin{cases}
w_D(s),&a=\mathrm{STOP},\\
g_{t,s,a}\left(K_t^a v_{t+1}(s)\right),&a\ne\mathrm{STOP},
\end{cases}
\quad
T_t v(s)=\min_{a\in A_t(s)}Q_{t,a}^{v}(s), \tag{4}
\]

其中 `K_t^a v(s)=integral v(s') K_t^a(ds'|s)`。仅在合法动作中取最小。终端值为 `W_H^*=w_D`。

**定理 1（固定局部模型）。** 在上述前提下，逆向递推 `W_t^*=T_t W^*` 唯一给出有限深度的最优逆值，处处在式 (3) 的区间内；选择达到最小值的第一个合法动作，给出可测确定性最优策略。它在同一真实核、信息时序与逐路径合法性下，优于所有合法历史策略和允许的随机策略。

**证明。** 交付积分和式 (2) 都保持可测性及正有界范围。有限个可测动作值的最小值可测，固定标签顺序解决平局。终端处结论成立。若下一层 `W*` 已是全部续策的最小逆值，任何续策的条件期望均不小于对应的 `K W*`；`g` 严格递增，故其当前动作值不小于式 (4)。当前最小动作与所有后继的最优续策可以拼接。动作随机化不能低于最小端点。逆向归纳证明最优性和范围；边界与有限递推也给出唯一性。完整历史策略已经由状态 `s` 包含，未假定有损 latent 充分。证毕。

这是精确的最优性刻画，不保证每个连续核的积分都可计算。只有在有限状态、可精确积分等额外条件下，才得到有限精确求解程序；有限动作和有限预算本身不使连续状态空间变有限。

## 4. 一个已给定 critic 的一步误差分解

令 `v_t` 是任意已冻结、可测的候选逆值，落在已声明共同区间 `[l_t,u_t]` 内。它可以来自神经 critic；以下结论不假设已经知道 `|v-W*|`。计算出的各动作值记作 `qhat_t(s,a)`。

### 4.1 转移、聚合器和积分误差

对继续动作，假设拥有以下**同时有效**的界：

- `TV(K_t^a, Khat_t^a)<=epsilon_K`，这里 `TV=sup_A |K(A)-Khat(A)|`。
- 对共同续值区间，`sup_z |g(z)-ghat(z)|<=kappa`。
- 数值条件均值 `zhat` 与 `Khat v_{t+1}` 的误差至多 `eta_z`；`zhat` 投影到 `[l_{t+1},u_{t+1}]`，投影不增大此误差。
- 计算 `ghat(zhat)` 后另有绝对算术误差至多 `eta_q`。

由 `g'(z)=beta/(i z+beta)^2`，可用

\[
L_t(s,a)=\frac{\beta_t(s,a)}{(i_t(s,a)l_{t+1}+\beta_t(s,a))^2}. \tag{5}
\]

于是对真实的一步目标 `Q^v`，

\[
|\widehat q_t(s,a)-Q_{t,a}^{v}(s)|\le
\epsilon_t(s,a):=\eta_q+\kappa+
L_t(s,a)\{\eta_z+(u_{t+1}-l_{t+1})\epsilon_K\}. \tag{6}
\]

**证明。** TV 定义给出有界函数积分差至多其范围宽度乘 `epsilon_K`，不是另一个未声明的 TV 规范。三角不等式依次分离算术误差、聚合器差、条件均值差，再用式 (5)。证毕。

若近似聚合器也明确满足 `ihat>=0`、`betahat>=betahat_lower>0`，并且知道
`|i-ihat|<=epsilon_i`、`|beta-betahat|<=epsilon_beta`，可取

\[
\kappa\le\frac{u_{t+1}^2\epsilon_i+u_{t+1}\epsilon_\beta}
{\underline\beta\,\underline{\widehat\beta}}, \tag{7}
\]

因为在这个近似 profile 的额外正性前提下，两分母分别至少为 `beta_lower`、`betahat_lower`。
若允许负的 `ihat`，仅凭系数距离界不能使用式 (7)，必须另给实际分母的严格正下界并重新求 `kappa`。
实际固定 profile 无系数误差时 `kappa=0`。

### 4.2 随机交付误差必须单列

若简单 STOP 的真实/近似交付核 TV 差至多 `epsilon_D`，且真实/近似终局效用均在 `[G_min,G_max]`、逐点差至多 `eta_G`，则逆终值误差至多 `eta_G/G_min^2`。因此对式 (1) 可取

\[
\epsilon_t(s,\mathrm{STOP})\le\eta_{q,D}+\kappa_D+
L_D\left\{\eta_{z,D}+\frac{\eta_G}{G_{\min}^2}
+\left(\frac1{G_{\min}}-\frac1{G_{\max}}\right)\epsilon_D\right\}. \tag{8}
\]

这不会把尚未交付的随机媒体改成当前已知分数。若交付本身为多阶段递归，用同样误差递推先求其界。

## 5. 后验残差、最优值误差和策略损失

选定可测确定性策略 `pi_t(s)`。可由如下实际计算量形成两种残差上界：

\[
r_t(s)=\left|v_t(s)-\min_a\widehat q_t(s,a)\right|
+\max_a\epsilon_t(s,a), \tag{9}
\]
\[
r_t^\pi(s)=|v_t(s)-\widehat q_t(s,\pi_t(s))|
+\epsilon_t(s,\pi_t(s)). \tag{10}
\]

它们分别界定 `|v_t-T_t v|` 和 `|v_t-Q_pi^v|`。终端只需 `|v_H-w_D|<=R_H`，可以由交付回执和式 (8) 构造。令 `R_t=sup_s r_t(s)`、`R_t^pi=sup_s r_t^pi(s)`，`L_t` 为全部合法继续动作式 (5) 的上界，`L_t^pi` 为所选继续动作的上界；只有 STOP 时对应的 `L` 为零。

**定理 2（后验值误差与部署策略损失）。** 递推

\[
E_H=F_H=R_H,\qquad
E_t=R_t+L_t E_{t+1},\qquad
F_t=R_t^\pi+L_t^\pi F_{t+1} \tag{11}
\]

给出

\[
\|v_t-W_t^*\|_\infty\le E_t,\qquad
\|v_t-W_t^\pi\|_\infty\le F_t,
\]
\[
0\le W_t^\pi(s)-W_t^*(s)\le E_t+F_t. \tag{12}
\]

**证明。** 有限个实数取最小是 sup norm 下的 1-Lipschitz 操作。对任何两个共同区间内的续值 `v,w`，STOP 差为零；继续动作之差至多 `L_t(s,a) K_t^a|v-w|`。从而 `|T v-T w|<=L_t ||v-w||_infinity`。把 `v-Tv` 与 `Tv-TW*` 相加，得到式 (11) 的 `E` 归纳；把 `v-Q_pi^v` 与 `Q_pi^v-Q_pi^{Wpi}` 相加，得到 `F` 归纳。式 (12) 的上界由三角不等式，下界由定理 1。证毕。

例如

\[
E_t=\sum_{j=t}^{H-1}\left(\prod_{k=t}^{j-1}L_k\right)R_j
+\left(\prod_{k=t}^{H-1}L_k\right)R_H, \tag{13}
\]

空乘积为 1。不能删掉这些乘积：当 `i=0,beta=1/2` 时 `g(z)=2z`，误差逐层放大。常用的 `beta=1,i>=0` profile 才有 `L<=1`，此时可简化成残差之和。

若 `v_t=min_a qhat_t` 且所选策略精确贪心，式 (9)–(10) 的拟合项均为零，故 `R_t<=sup epsilon_t`、`R_t^pi<=sup epsilon_selected`。这把 critic 自洽性、模型误差和实际选中动作的误差直接转换成损失界，而不需要先知道未知 `Q*`。若动作选择只在 `eta_select` 范围内贪心，式 (10) 另外增加 `eta_select` 即可。

### 5.1 动作间隙的可验证充分条件

令

\[
b_t(s,a)=\begin{cases}
\epsilon_t(s,\mathrm{STOP}),&a=\mathrm{STOP},\\
\epsilon_t(s,a)+L_t(s,a)E_{t+1},&a\ne\mathrm{STOP}.
\end{cases} \tag{14}
\]

那么真正的最优续策动作值 `Q_a^{W*}` 落在 `[qhat_a-b_a,qhat_a+b_a]`。若某个合法动作 `a_hat` 满足

\[
\widehat q_{a_{\mathrm{hat}}}+b_{a_{\mathrm{hat}}}
\le\min_{a\ne a_{\mathrm{hat}}}(\widehat q_a-b_a), \tag{15}
\]

它就是该状态的一个真正最优动作；仅有一个合法动作时条件自动满足。对所有相关状态满足式 (15) 并执行该选择，得到最优策略。证明直接比较各真实动作值区间。

只用式 (6) 而漏掉 `L E_next`，最多证明对候选续值 `v` 的一步贪心，不能证明对 `W*` 的最优性。即使一步积分完全准确，错误的未来 critic 仍可能选错动作。式 (15) 因而也明确了 STOP 与继续动作之间不能只比较两个点预测。

## 6. 实例内部与输入总体的效用换算

单实例效用损失由式 (12) 得

\[
0\le U_t^*(s)-U_t^\pi(s)
=\frac{W_t^\pi(s)-W_t^*(s)}{W_t^*(s)W_t^\pi(s)}
\le\frac{E_t+F_t}{l_t^2}. \tag{16}
\]

若冻结输入人口为 `mu`，采用实例内部先递归、人口根再聚合的目标

\[
J^\pi=E_{O\sim\mu}W_0^\pi(O),\qquad
\mathcal U^\pi=i_{\mathrm{root}}+\beta_{\mathrm{root}}/J^\pi,\quad\beta_{\mathrm{root}}>0,
\]

则 `Jpi-J*<=E_0+F_0`，效用损失界为 `beta_root(E_0+F_0)/l_0^2`。若有按输入的误差界，可先取其人口均值再换算；不能改成平均每个输入的倒数。

更紧的后验换算是：令 `vbar=E_mu v_0`。当 `vbar-E_0>0` 时，

\[
\mathcal U^*-\mathcal U^\pi
\le\beta_{\mathrm{root}}
\left(\frac1{\overline v-E_0}-\frac1{\overline v+F_0}\right). \tag{17}
\]

它来自 `J*>=vbar-E_0` 与 `Jpi<=vbar+F_0`；若下界不为正，应使用式 (16) 的已知正范围，而不能把负分母代入。

## 7. 明确排除的情况与少量精确核验

这些界要求合法支持、观察结构、输入人口和目标一致，并且一步误差对所有相关状态/动作同时成立。训练 MSE、访问过的少数 rollout、经验平均残差，不自动满足这些前提。用近似费用或近似合法 mask 扩大支持，也不继承逐路径预算保证。

全局 joint MMD 平方依赖完整输出 law，跨输入期望风险上限也耦合不同路径。它们不属于式 (4) 的固定单路径局部目标。要处理这些条件，需要已证明等价的 law/preference 状态或其他全局方法；把 kernel mean 暂时固定，只给线性化内层，不使本定理自动覆盖原始约束问题。

随附标准库 `Fraction` 程序核验五类有限见证：

1. 随机 STOP 使用 `E[1/G]` 与使用 `1/E[G]` 会选出不同动作。
2. 正费用没有统一下界时，有限总预算允许几何序列的无限多个步骤。
3. `beta<1` 时 harmonic 一步误差可放大，不能无条件声称收缩。
4. 两输出的零 MMD 风险约束要求随机混合，局部确定性 Bellman 最优可违反约束。
5. 一个两继续层模型枚举全部 12 个确定性策略，独立核对最优值；对有转移/聚合器/交付误差的 critic 检查式 (6)、(11)、(12)、(14)，并保留“只看一步积分准确仍选错动作”的精确反例。

这些核验用于发现公式或实现错误；一般定理来自上文证明。没有神经调用、随机抽样、模型训练、部署接受或自然任务性能结论。
