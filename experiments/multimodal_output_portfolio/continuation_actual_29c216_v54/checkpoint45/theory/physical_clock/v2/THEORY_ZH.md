# 将有限 DS 输出组合接到连续 NDU：时钟、风险与一致性

## 1. 数学目标与原件范围

冻结 DS 的一次 flow 使用十六原子条件 law、h=1/4、β=1/2、γ=4/5、三种份额和有限 Stop/reset。“物理 ticks”“风险 h”“一次 kernel 的 DURATION”是不同字段。现有源码及策略改进定理定义了一个明确的有限控制问题；把它解释成同一个连续 NDU 问题的离散化，还需给出时钟、转移矩、折扣和费用的共同标度。

本稿证明这个桥的充分条件、精确局部误差界和三个错误标度的反例。v2 根据独立审阅补明全动作一致性所需的 Hamiltonian 有界条件，并增加更弱假设下的控制 supremum 误差界。它继承既有 G/G+ 对偶与 q/g 微分，不将这些公式重新宣称为新发现。原 DS 的输入、参数、费用、源码和实际结果保持不变。本稿没有观测到 DS 转移满足下述小步长矩条件；多步长轨迹资格仍需真实执行。

这里的时间是生成过程的模型时钟。墙时、token 数、物理 tick 与模型时间之间的关系必须声明并测量，不能因字段同名而自动等同。

## 2. 风险时钟与物理时钟

令 Δ>0 为模型时间步，ν²>0 为效用方差率标度，c≥0 为效用惩罚率。同一个条件请求、当前状态下，孩子值 v 和转移概率 p 满足

\[
m=p\cdot v,\quad Z=\operatorname{Var}_p(v),\quad
S=\sqrt{1+Z/(\nu^2\Delta)},\qquad
\mathcal G_\Delta(p,v)=m-c\Delta(S-1). \tag{1}
\]

与既有 \(G_{h,\beta}=m-h\beta(\sqrt{1+Z/h}-1)\) 的映射为

\[
h=\nu^2\Delta,\qquad \beta=c/\nu^2. \tag{2}
\]

只给 h、β 尚未唯一指定物理 Δ；还需 ν²。无量纲规范 ν²=1 可以声明 Δ=h，但不能称为已测得的物理对应。改变 ν² 会改变风险形状。

一种一致量纲为：v、m 是效用，Δ 是时间，ν² 是效用平方/时间，c 是效用/时间。原浮点词、风险有理数和资源计费单位须分别保存。

固定 Δ,c,ν² 时，完整切向微分为

\[
q_i=p_i\left(1-\frac{c(v_i-m)}{\nu^2S}\right),\quad
g_i=v_i-\frac{c(v_i-m)^2}{2\nu^2S},\quad
d\mathcal G=\sum_iq_i\,dv_i+\sum_i g_i\,dp_i,\quad \sum_i dp_i=0. \tag{3}
\]

若 actor 还控制时间或风险参数，固定 p,v 的偏导为

\[
\partial_\Delta\mathcal G=-\frac{c(S-1)^2}{2S},\quad
\partial_c\mathcal G=-\Delta(S-1),\quad
\partial_{\nu^2}\mathcal G=\frac{cZ}{2(\nu^2)^2S}. \tag{4}
\]

**证明。** 对 \(S^2=1+Z/(\nu^2\Delta)\) 直接微分，并用
\((S-1)-(S^2-1)/(2S)=(S-1)^2/(2S)\) 化简时间项。式 (3) 来自完整方差微分；概率必须在单纯形切向内。□

式 (4) 不是生成时间的总边际效用。完整时间梯度还包括
\(q\cdot\partial_\Delta v+g\cdot\partial_\Delta p\)，以及折扣、费用、状态和可行域的相应项。固定 Δ 的现有实验不自动得到自由时间控制。

## 3. 转移核的一致性合同

令 \(P_\Delta^a(s,\cdot)\) 是合法动作 a 的真实生成转移核，φ 是测试值函数。要求在声明的状态和动作域上

\[
P_\Delta^a\varphi=\varphi+\Delta L^a\varphi+\Delta\epsilon_m, \tag{5}
\]
\[
\operatorname{Var}_{P_\Delta^a}(\varphi)/\Delta
=\Gamma^a\varphi+\epsilon_\Gamma,\qquad \Gamma^a\varphi\ge0, \tag{6}
\]

并且两误差随 Δ→0 一致趋零。若主张控制 supremum 的一致性，余项必须覆盖整个动作集合，不能只核被选中的动作。

这些条件针对同一当前状态的条件分布。固定请求 μ 的跨请求方差不能混入 (6)。给定输入的随机 encoder 初态可以有一个明确的初始风险层，但不能把同一初始不确定性在每个物理步重复计入。

若 Markov 生成元对 φ 和 φ² 均有弱展开，则

\[
\Gamma^a\varphi=L^a(\varphi^2)-2\varphi L^a\varphi. \tag{7}
\]

它直接来自期望展开和方差恒等式，不要求各模态独立。

对 \(dS=b^a dt+\sigma^a dW\)，

\[
L^a\varphi=b^a\cdot\nabla\varphi+
\tfrac12\operatorname{tr}(\sigma^a(\sigma^a)^\top D^2\varphi),\qquad
\Gamma^a\varphi=\|(\sigma^a)^\top\nabla\varphi\|^2. \tag{8}
\]

有界三阶测试函数、统一的一阶/二阶增量矩展开和
\(E\|\delta S\|^3=o(\Delta)\) 是推出 (5)–(6) 的一组充分条件。对另有有限强度跳核 Λ 的完整弱展开，

\[
\Gamma^a\varphi=
\|(\sigma^a)^\top\nabla\varphi\|^2+
\int[\varphi(s+\xi)-\varphi(s)]^2\Lambda^a(s,d\xi). \tag{9}
\]

扩散和跳跃贡献进入同一个平方根；分别罚一次一般改变效用。First-passage 边界 reset 不自动等于有限强度 Poisson jump，须使用真实边界/干预条件或另证生成元域。

## 4. 折扣和费用一致的 Bellman 步

固定折扣率 ρ≥0、净运行效用率 r，定义

\[
T_\Delta^a\varphi
=\frac{\mathcal G_\Delta(P_\Delta^a,\varphi)+\Delta r(s,a)}
{1+\rho\Delta}. \tag{10}
\]

有理折扣便于连接现有向外区间算术；指数折扣有同一一阶极限。记

\[
H^a\varphi=L^a\varphi+r-\rho\varphi
-c\left(\sqrt{1+\Gamma^a\varphi/\nu^2}-1\right). \tag{11}
\]

**定理 1（局部一致性及有限误差）。** 在 (5)–(6) 下，

\[
\left|\frac{T_\Delta^a\varphi-\varphi}{\Delta}-H^a\varphi\right|
\le
\frac{|\epsilon_m|+\frac{c}{2\nu^2}|\epsilon_\Gamma|
+\rho\Delta|H^a\varphi|}{1+\rho\Delta}. \tag{12}
\]

**证明。** 令 \(B_\Delta=\operatorname{Var}(\varphi')/\Delta\ge0\)。代入 (5) 得精确式

\[
\frac{T_\Delta^a\varphi-\varphi}{\Delta}
=\frac{H^a\varphi+\epsilon_m-
c\{\sqrt{1+B_\Delta/\nu^2}-\sqrt{1+\Gamma^a\varphi/\nu^2}\}}
{1+\rho\Delta}.
\]

根式对非负自变量的导数至多 \(1/(2\nu^2)\)，故 (12) 成立。对每个固定状态/动作，误差趋零且 H 有限即给局部一致性。若 ρ>0 并主张整个状态/动作域的一致收敛，还须要求该域上 \(\sup_{s,a}|H^a\varphi|<\infty\)；当 ρ=0 时，这个附加条件不为式 (12) 所必需。□

**全动作误差与控制 supremum 的区别。** 若采用逐动作一致误差，再用
\(|\sup_a x_a-\sup_a y_a|\le\sup_a|x_a-y_a|\)，需要上段的 Hamiltonian 一致有界条件。单独要求 (5)–(6) 的余项一致趋零不足以消去式 (12) 的 \(\rho\Delta|H^a\varphi|\)。

反例取 identity 转移核、φ=0、ρ=1、动作 a≥0 和 r(a)=−a。两个矩余项恒为零，但 \(H^a\varphi=-a\)，逐动作误差为 \(a\Delta/(1+\Delta)\)，对所有动作取 supremum 为无穷。有限动作集合配合有界声明域，或显式统一系数界，可以排除这个问题。

对于只要求最优控制算子的一致性，可以利用所有动作共有的正分母得到更弱的充分条件。固定当前状态，令
\[
M=\sup_aH^a\varphi\in\mathbb R,\qquad
E_\Delta=\sup_a\left\{|\epsilon_m|+
\frac{c}{2\nu^2}|\epsilon_\Gamma|\right\}<\infty .
\]
写出前述精确等式为
\((T_\Delta^a\varphi-\varphi)/\Delta
=(H^a\varphi+e_\Delta^a)/(1+\rho\Delta)\)，其中
\(|e_\Delta^a|\le E_\Delta\)。于是
\[
\left|\frac{\sup_aT_\Delta^a\varphi-\varphi}{\Delta}
-M\right|
\le\frac{E_\Delta+\rho\Delta|M|}{1+\rho\Delta}. \tag{12a}
\]
证明只用 \(|\sup_a(H^a\varphi+e_\Delta^a)-M|\le E_\Delta\) 和共同正分母，不要求 H 的统一下界。对状态域也要一致时，另需 \(\sup_s|M(s)|<\infty\)（ρ=0 时同样可省），以及 EΔ 在状态上统一趋零。上面的反例里 M=0，最优控制算子的误差确为零，说明这两个结论不能混用。

这不单独证明全局数值收敛；仍需稳定性、终端/边界一致性、比较原理和状态/策略近似条件。

若真实孩子值位于 K=[L,U]、D=U−L，且

\[
cD/\nu^2\le1, \tag{13}
\]

则 (3) 给 q≥0、Σq=1，沿盒内线段积分给风险算子保序和 sup 范数 1-Lipschitz；T 的系数为 \(1/(1+\rho\Delta)\)。当前 DS 的 D=17/16、β=1/2 有严格余量 15/32。这证明当前有限算子的合法域保序，不能代替多 Δ 的真实矩资格。

flow 成本若是运行率 k，应以 Δk 收取。费用在 discount 内外的精确位置仍按有限合同；只有费用按 Δ 缩放时，两种位置差才为二阶。entry、emit、reset 可以保留真实一次性费用，用 entry_paid、持久输出和 reset fuel 追踪并只扣一次。

## 5. 三个错误标度的反例

### 5.1 固定风险 h，细化物理 Δ，会改变风险生成元

二原子对称转移 \(v_\pm=v_0\pm\sigma\sqrt\Delta\) 有 m=v0、Var=σ²Δ。若 h=Δ，

\[
(G_{h,\beta}-v_0)/\Delta=-\beta(\sqrt{1+\sigma^2}-1). \tag{14}
\]

若固定 h=h0>0，仅让物理 Δ→0，

\[
(G_{h_0,\beta}-v_0)/\Delta\to-\beta\sigma^2/2. \tag{15}
\]

**证明。** 对根式有理化：
\[
\frac{h_0}{\Delta}(\sqrt{1+\sigma^2\Delta/h_0}-1)
=\frac{\sigma^2}{\sqrt{1+\sigma^2\Delta/h_0}+1}.
\]
取 σ²=3，两个极限系数为 −β 与 −3β/2，严格不同。□

因此，改变 tick 数或 duration 而不连接风险 h，不一定只是在提高同一模型的求解精度。

### 5.2 固定 γ=4/5，物理 Δ趋零，折扣率不有限

无噪声和运行收益时，对非零常数 φ=v0，

\[
(T_\Delta\varphi-\varphi)/\Delta=-v_0/(5\Delta). \tag{16}
\]

当前 γ=4/5 可在声明 Δ=1/4、ρ=1 时对应 (10)；之后若改变 Δ，应按同一 ρ 重算 γ，并同时保持真实转移的时钟桥。

### 5.3 每个数值网格点固定扣 decision fee

固定 P>0 每步扣一次产生 −P/Δ 的局部率，固定总时间内费用随网格数发散。合法模型可以按 Δ 收运行率，或保留真实离散调用时刻与每次调用成本，形成混合/事件控制。不能为了连续极限静默删除真实执行成本。

以上反例不要求当前有限 DS 改写参数。它们规定新的连续 profile 如何保持同一目标，旧实验继续按原费用、h 和 γ 比较。

## 6. 同一物理过程的时钟重参数化

固定局部变换 dt=a du、a>0 下，漂移/协方差率和有限跳强度乘 a，扩散系数乘 √a。保持累计效用和同一有限物理步，需要

\[
c_u=ac_t,\quad \nu_u^2=a\nu_t^2,\quad \rho_u=a\rho_t,\quad
r_u=ar_t,\quad \Delta_t=a\Delta_u. \tag{17}
\]

于是 h_u=h_t、β_u=β_t，且 c_uΔ_u=c_tΔ_t、ρ_uΔ_u=ρ_tΔ_t。在同一端点 law 下，(1)、(10) 的有限步值严格相同。

对状态/控制依赖的 a，还需适应时钟、预算过程与相应时间变换条件；这里不将固定局部代数证明外推成一般随机时间变换定理。改变时钟标签也不会免费增加 GPU 计算或消除资源账。

## 7. 输出组合的连续方程和 encoder 初值

在满足上述合同的扩散模型中，可定义

\[
dS_t=b_\theta(S_t,\alpha_t,X)dt+
\sigma_\theta(S_t,\alpha_t,X)dW_t,\qquad S_0=E_\theta(X),
\]

并显式带剩余预算、已发输出、缺失模态、entry/reset 状态和模型时钟。控制份额属于注册可行集合；它改变 held drive 和未来条件 law，完整导数按 q/g 与真实物理 VJP 接线。

在足够光滑且动态规划成立的条件下，局部方程为

\[
0=\partial_tV+\sup_{\alpha\in A(s)}
\left\{r^\alpha-\rho V+L^\alpha V-
c(\sqrt{1+\Gamma^\alpha V/\nu^2}-1)\right\}. \tag{18}
\]

带 Stop 和有限 fuel reset 时，条件性障碍形式为

\[
\max\{H_{\rm stop}-V,\ \mathcal MV-V,\
\partial_tV+\sup_\alpha H^\alpha V\}=0,\qquad
\mathcal MV(s)=V(R(s))-\kappa(s). \tag{19}
\]

reset 可达域、终端可否 reset、fuel 下降和保留的 raw/output 均须与真实模型一致。这里没有证明一般边界的经典解存在、完整 viscosity 比较原理或连续最优控制可实现。

Merton 类比在此落实为生成状态、有限资源分配和递归效用的动态控制结构。输出质量、风险和成本须来自真实生成过程；金融自融资条件或某个金融模型的封闭形式解不能替代这个转移核。

## 8. 实现次序与 HIA

先冻结新 clock profile，记录 Δ、ν²、c、ρ、h/β、physical tick 映射和每项费用的 rate/once/event 类型。随后在相同输入、模型和控制下，保存多个 Δ 的完整条件转移，验证 (5)–(6) 及其余项，保留十六原子联合相关结构。再选择扩散、有限跳跃或有真实调用费的混合模型，落实边界条件，接入时间/份额/状态/encoder 的真实导数。

候选仍需完整自身策略下界、对照上界、固定请求外层和真实 hard 输出验收。未资格的生成矩、hard codec 或状态梯度误差不得填零。

HIA 可承载显式时钟数据 ABI、参数检查、风险/伴随算子及状态/资源变更。语言本身不证明转移矩、encoder 充分性、质量可识别性或全局最优。本稿没有新增 HIA 指令、native 性能或训练 actual。

本稿给出与连续 NDU 一致的时间、风险、折扣、费用桥的数学规格。真实 DS 的多步长矩资格、连续动作与端到端学习仍由各自实验闭合。

