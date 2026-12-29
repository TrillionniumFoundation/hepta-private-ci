# 固定控制域的 encoder 训练误差与可验证上升条件

状态：SOURCE_ONLY。本文只证明并接合已有源码、保存结果和独立曲率稿；没有调用模型、控制求解器、Torch、数值参考、H 或新训练入口，没有修改原参数、学习率、目标或实验排名。

本文区分三个对象：名义实数模型；把源码 binary64 常量当作精确 dyadic 后的连续实数模型；实际逐步浮点网络与求解器。一个对象的解析导数不自动成为另一个对象的机器误差界。下文公式中没有加入人为的目标修正项；所有误差项均用于判断原目标上的变化。

## 1. 固定 Q、坐标和强凹约定

令 s=(z,α)∈R⁸，q∈R²⁰。Q 非空、紧、凸且与 s 无关；f 在所用参数域与 Q 的邻域上 C²。所有范数为固定坐标、固定单位下的 Euclidean 范数或相应算子范数。假定整个所用域上

\[
 -f_{qq}\succeq2\mu I,\quad \mu>0,\qquad
 \|f_{sq}\|\le M,\qquad \|f_{ss}\|\le L_{ss}.                 \tag{1}
\]

μ 是二次余项常数，标准 Hessian 强凹模量为 2μ：
f(s,r)≤f(s,q)+f_q(s,q)·(r−q)−μ||r−q||²。
定义

\[
 q^*(s)=\operatorname*{argmax}_{q\in Q}f(s,q),\qquad
 V(s)=f(s,q^*(s)).                                             \tag{2}
\]

紧性保证存在，强凹性保证唯一；不要求最优点在内点、不要求固定活动集，也不要求 q*(s) 可微。此处的内层强凹性不推出神经参数 θ 上的全局凹性。

实际共享实验的 Q 是 q=(x,y₀,…,y₃)≥0、每个 j 满足 1ᵀx+1ᵀyⱼ≤1。初态 z 不从这个剩余预算扣除。这个事实来自原 common.exact_feasibility；它不是“初态在自然系统中免费”的断言。实际 s 中包含四个 z 和四个 α，不能把四维 z 误差称为八维 s 误差。

## 2. 唯一最优点下的 envelope 导数

先证明 q* 连续。若 sₙ→s，任一最优点子序列在紧 Q 中有收敛子列 qₙ→q̄；由 f 连续和最优不等式，q̄ 在 s 最优。唯一性给 q̄=q*(s)，故整列收敛。

令 q₀=q*(s)、qₕ=q*(s+h)。固定 Q 使两个点在两次比较中均可行，于是

\[
 f(s+h,q_0)-f(s,q_0)
 \le V(s+h)-V(s)
 \le f(s+h,q_h)-f(s,q_h).                                     \tag{3}
\]

在局部紧集上对 s 作一致 Taylor 展开，且 qₕ→q₀，得到

\[
 \boxed{\nabla_sV(s)=f_s(s,q^*(s)).}                            \tag{4}
\]

这是此固定域情形的 Danskin/envelope 结论的直接证明，未对优化器求导。若去掉唯一性，不能保留普通梯度结论：f(s,q)=sq、Q=[−1,1] 给 V(s)=|s|。一般此时方向导数是所有最优 q 的 f_s·h 的最大值；必须另给可微或所用广义导数的条件。

## 3. 控制误差传到完整 z/α 梯度

给定 q̂∈Q、d≥||q̂−q*||，并有同一实数目标在同一 s、q̂ 的保存导数误差
||ĝ_s−f_s(s,q̂)||≤ε_g。沿 Q 中的连线积分 f_sq，结合 (4)，得到

\[
 \boxed{\|\widehat g_s-\nabla_sV(s)\|\le\varepsilon_g+Md.}       \tag{5}
\]

这里 ĝ_s 必须包括两个 head 的所有八个坐标。也可分别取

\[
 e_z=\varepsilon_z+M_zd,\quad e_\alpha=\varepsilon_\alpha+M_\alpha d,
 \qquad e_s\le\sqrt{e_z^2+e_\alpha^2}.                         \tag{6}
\]

原 P160 包围模型确实产生 initial_gradient 和 alpha_gradient 两组区间。但其原 saved_initial_envelope_gradient_error_upper 的数值误差输入是 error_z；原 α 没有对应保存浮点 partial。这一已保存的四维量不能充当 (5) 的 ε_g。父 mixed-Hessian 解析常数可以覆盖 (z,α)，这也不能替代缺失的 ε_α。另一菜单的四个 M0–M3 点也不能直接替代原共享训练的全部 context/θ/q。

反例：f((z,α),q)=−2+α−q²、Q=[−1,1]，Eθ=(0,θ)。q*=0，精确 z partial 为零，但 θ 的真实梯度为 1。完美的 z-only 误差界仍没有给出完整参数梯度。

## 4. 从已保存支撑 gap 或 dual residual 取得 d

记 g=f_q(s,q̂)、r=q*−q̂。最优点的一阶条件 f_q(s,q*)·(q̂−q*)≤0 和强反单调性给

\[
 2\mu\|r\|^2
 \le [g-f_q(s,q^*)]\cdot r
 \le g\cdot r
 \le\Gamma(q̂),\qquad
 \Gamma(q̂)=\max_{q\in Q}g\cdot(q-q̂).                         \tag{7}
\]

所以真实 Γ 的上界 Γ⁺、真实 μ 的正下界 μ⁻ 给

\[
 d_\Gamma=\sqrt{\Gamma^+/(2\mu^-)}.                            \tag{8}
\]

可行性不可删：f(s,q)=−(q−s)²、Q=[1,2]、s=0，错误使用不可行 q̂=0 时 g=0、形式上的 Γ=0，然而 q*=1，f_s(s,q*)=2。这说明忽略可行性会同时破坏距离与梯度结论。

对 Q={q≥0:Aq≤b}，取任意 λ≥0、ν≥0，定义

\[
 n=A^T\lambda-\nu,\quad R\ge\|g-n\|,\quad
 \epsilon=\lambda^T(b-Aq̂)+\nu^Tq̂\ge0.                        \tag{9}
\]

由于 n·r≤ε，(7) 给 2μ||r||²≤R||r||+ε。故保存的完整 true-gradient 区间、精确乘子和所有互补 slack 产生

\[
 d_{\rm dual}=
 \frac{R+\sqrt{R^2+8\mu^-\epsilon}}{4\mu^-},\qquad
 d=\min(d_\Gamma,d_{\rm dual}).                               \tag{10}
\]

机器接合应对根式和除法向外包围；每个被取 min 的上界须独立有效，且同目标、同 q̂、同单位。旧 saved F64 梯度可用于选择乘子，不是它等于真实 g 的前提。原 dual 后处理保留了 λ·slack 与 ν·q̂，本稿不改变它。

若漏掉 ε，f(q)=−(q−1)²、Q=[0,1]、q̂=0、μ=1、g=2、λ=2 会给 R=0 但真实距离 1。完整 ε=2 正确返回 d≤1。

## 5. 优化器和 envelope 的一致 Lipschitz 界

记 q=q*(s)、q′=q*(s′)、d_q=q−q′。两点最优变分不等式给
[f_q(s,q)−f_q(s′,q′)]·d_q≥0。按同一 s 拆分此差，使用 (1)，得到
2μ||d_q||²≤M||s−s′||||d_q||，因此

\[
 \boxed{\|q^*(s)-q^*(s')\|\le {M\over2\mu}\|s-s'\|.}          \tag{11}
\]

再对 (4) 的两个输入分别变化，便有

\[
 \boxed{\|\nabla V(s)-\nabla V(s')\|
 \le L_V\|s-s'\|,\qquad L_V=L_{ss}+{M^2\over2\mu}.}          \tag{12}
\]

常数必须覆盖比较的整条 s 线段及 Q，而非只在一个候选最优点成立。固定 Q 的边界活动集切换不妨碍上述 C¹,¹ 结论。仅在内点及相应可微条件下，才可另写 Hessian 公式 V_ss=f_ss−f_sq f_qq⁻¹ f_qs；本文的证明不依赖它。

无一致正 μ 时 (11) 可失效：f(s,q)=sq−q⁴、Q=[−1,1]，小 s 的唯一最优点 q*=(s/4)^(1/3) 不在零点 Lipschitz。

## 6. Encoder Jacobian、实际状态和直接成本

令 s=Eθ(x)，x 为固定公开输入，J=DθEθ(x) 为真实连续模型的 8×80 Jacobian。设保存/近似 Ĵ 满足 ||Ĵ−J||≤ε_J、||Ĵ||≤K̂，且 ||∇V(s)||≤G。对 ĝθ=Ĵᵀĝ_s，直接加减 Ĵᵀ∇V 得

\[
 \boxed{\|\widehat g_\theta-\nabla_\theta(V\circ E)(\theta)\|
 \le\widehat K(\varepsilon_g+Md)+\varepsilon_JG.}              \tag{13}
\]

若所保存前向状态为 ŝ，距所选精确 Eθ(x) 至多 ε_E，且 q̂、导数误差实际绑定在 ŝ，则还必须加入

\[
 e_s=\varepsilon_g+Md+L_V\varepsilon_E.                        \tag{14}
\]

这里距离 d 针对 ŝ 下的最优控制；L_V 连接 ŝ 与 Eθ，需两者及连线属于声明域。若输入 x 也近似或依赖 θ，必须把输入误差/路径另外纳入，不能把固定 x 的 J 当作完整网络导数。

实际 Torch VJP 的乘加也是舍入运算。若保存 ĝθ 并非精确实数 Ĵᵀĝ_s，应以 ε_apply 覆盖这一差。若原目标还有直接 θ 项，其导数误差另记 ε_direct。完整可用式为

\[
 \boxed{\varepsilon_\theta=
 \widehat K(\varepsilon_g+Md+L_V\varepsilon_E)
 +\varepsilon_JG+\varepsilon_{\rm apply}+\varepsilon_{\rm direct}.} \tag{15}
\]

这几个量可以有统一误差传播实现，不要求把实际自动微分必然分解为唯一的 Ĵ；但必须对其整体给出相等或上界，不能把缺项填零。

### 6.1 直接成本的合法位置

若声明的原数学目标确为 F(θ)=V(Eθ)−C_enc(θ)，则直接项是 −∇C_enc，数值误差为 ε_direct；后面的平滑常数还要加 L_C。反例 V(Eθ)=θ、C_enc=2θ，内部 value 上升但真实 F=−θ 下降。

若真实 encoder/初始化费发生在某个 NDU driver 内，或改变 clock/预算/可行动作，就必须在那个位置建模，不能在非线性递归后任意减一个外部 C。更一般 f=f(θ,s,q) 时，固定 Q 的 envelope 梯度为 f_θ+Jᵀf_s；两条路径都要保留。本文不会把原 remaining-budget 实验的初始化范围说明改写成零物理成本。

## 7. 真实参数段上的平滑上升下界

设所用 θ 线段上 ||J||≤K、||J(θ′)−J(θ)||≤H_E||θ′−θ||，且对应 s 域满足 (12) 和 ||∇V||≤G。链式法则和三角不等式给

\[
 \boxed{L_\theta\le K^2L_V+H_EG}                              \tag{16}
\]

（有外部直接成本时再加 L_C）。证明：J′ᵀg′−Jᵀg=J′ᵀ(g′−g)+(J′−J)ᵀg；E 的 Lipschitz 常数≤K。此论证不需要 V 处处二阶可微。

对任意预先确定的方向 v 和 η≥0，只要实际线段仍在上述域，积分梯度并使用 (15) 得

\[
 \boxed{F(\theta+\eta v)-F(\theta)
 \ge\eta(\widehat g_\theta\cdot v-\varepsilon_\theta\|v\|)
       -{L_\theta\eta^2\over2}\|v\|^2.}                     \tag{17}
\]

当 a=ĝθ·v−εθ||v||>0、v≠0、Lθ>0 时，0<η<2a/(Lθ||v||²) 保证严格上升；Lθ=0 时任意仍在域内的 η>0 即可。v=0 无严格上升结论。取 v=ĝθ 时需 ||ĝθ||>εθ 才有正一阶余量。

若真实更新含量化、裁剪或舍入，应直接使用已实施 Δ=θ_new−θ：

\[
 F(\theta+\Delta)-F(\theta)
 \ge\widehat g_\theta\cdot\Delta-\varepsilon_\theta\|\Delta\|
       -{L_\theta\over2}\|\Delta\|^2.                         \tag{18}
\]

Lθ 必须覆盖这条实际段。反例 F(x,y)=−2+x+y−32(y−x/4)²，原点计划走 (1,1/4)，沿计划段梯度恒为 (1,1)，L=1 有效；实际量化为 (1,0) 后，误用原 L 会给上升下界 1/2，真实变化却为 −1。两个段上的值仍在 [−4,0]，值域本身不能修复该错误。

### 7.1 固定长度最陡，不等于原四步轨迹的因果解释

精确梯度 g 在 ||v|| 固定时由 Cauchy–Schwarz 最大化 g·v，且只有与 g 同向时取等号。这是一阶性质；不比较不同实际步长的四步最终值。原两臂相同 LR 也没有固定 ||Δ||。

已保存数据的唯一后处理确认：两个 seed 只有 step0 的 80 个 θ word 完全相同；step1–3 均跨 θ。全部 32 条原 clip_factor=1。omitted_denominator 的方向与 joint 不同，同时步长更长；两 seed 的原最终 train/eval 排名均仍是 wrong 高于 joint。该负排名完整保留，未更改 LR=1/4、目标或菜单。后处理中的 joint 梯度是保存的数值梯度；将它称为精确 g 还需要 (15) 的误差接合。本定理不倒推原四步结果，也不以别点 joint 梯度冒充 wrong 点的方向对照。

## 8. 实际共享网络的完整 Jacobian 行公式

已全文核 network.py、config.py 与 data.py。真实结构是 3→6 tanh 主干，两个 6→4 affine head，各接 sigmoid；参数次序为 trunk.weight(6×3)、trunk.bias(6)、z_head.weight(4×6)、z_head.bias(4)、alpha_head.weight(4×6)、alpha_head.bias(4)，共 80 个。输入只有 public_observation，不含样本 id、split 或实现事件。四个实际公开输入是 (1,±1/2,±1/2) 的固定组合，每个精确满足 ||x||²=3/2。

为不与控制 x 混淆，本节用 ξ 表示这个三维公开输入。令
a=Wξ+b、h=tanh a，head ℓ 的 logit 为 tℓ=wℓᵀh+bℓ，uℓ=σ(tℓ)，sℓ=Aℓ+Bℓuℓ，ℓ=1,…,8。前四个 z 的 A=0、B=1/2；名义小数实数模型后四个 α 的 A=2/15、B=4/15。定义
dℓ=Bℓuℓ(1−uℓ)、rℓj=wℓj(1−hⱼ²)。

一个输出的非零参数导数恰为

\[
 \partial_{W_{jk}}s_\ell=d_\ell r_{\ell j}\xi_k,\quad
 \partial_{b_j}s_\ell=d_\ell r_{\ell j},\quad
 \partial_{w_{\ell j}}s_\ell=d_\ell h_j,\quad
 \partial_{b_\ell}s_\ell=d_\ell.                              \tag{19}
\]

其他 head 的参数导数为零，故**每行精确平方范数**为

\[
 \boxed{\|J_\ell\|^2
 =d_\ell^2\left[{5\over2}\sum_{j=1}^6
       w_{\ell j}^2(1-h_j^2)^2+1+\sum_{j=1}^6h_j^2\right].}  \tag{20}
\]

完整 ||J||_F² 是八行之和，||J||op≤||J||F。共享主干不是八份独立参数。对输出 cotangent aℓ，主干 bias 的梯度为
(1−hⱼ²)Σℓ aℓdℓwℓj，weight 再乘 ξ；各 head 为 aℓdℓ(h,1)。因此必须先加总 z 与 α 两条路径对同一主干的贡献。忽略 α 不只是遗漏 alpha_head，还会改变 trunk 的梯度。

### 8.1 1/8 与 1/15 的精确适用范围

σ′=u(1−u)≤1/4。所以名义实数网络 d_z≤1/8，d_α≤1/15。源码 LENGTH=1.5 是精确 dyadic，但 ALPHA_L_SPAN=0.4 不是精确 2/5：

\[
 0.4_{\rm f64}={3602879701896397\over2^{53}}
 ={2\over5}+{1\over5\,2^{53}}.
\]

若固定源码常量的真实 binary64 words，再把运算解释为连续实数运算，则 α 行的严格上界是

\[
 {B_\alpha\over4}
 ={3602879701896397\over6\,2^{53}}
 ={1\over15}+{1\over15\,2^{54}},                              \tag{21}
\]

略大于 1/15。ALPHA_L_MIN 的 dyadic 偏差还影响实际输出位置，但不影响这一直接幅度导数。整体 Torch 程序另外有 tanh/sigmoid 与乘加/除法舍入，(19)–(21) 不称为离散浮点映射的普通导数，也未覆盖其 ε_E、ε_J、ε_apply。宽域 αL≤5/8 可容纳名义 3/5 和上述常量偏差；实际数值状态仍须按自己的域门检查。

### 8.2 可由参数段提供的 K 与 H_E

若所考虑真实参数段上每个 head 满足 ||wℓ||≤Wℓ，则 |hⱼ|≤1、|1−hⱼ²|≤1 给

\[
 K^2\le K_F^2:=\sum_{\ell=1}^8
 (B_\ell/4)^2\left[{5\over2}W_\ell^2+7\right].                \tag{22}
\]

对参数直线段，可用两个端点 head norm 的最大值作为 Wℓ；这是范数凸性的结果，不要求引入新的 clipping 或正则化。若没有 head norm 限制，则不存在此架构的全局统一 K：取隐藏激活零、head logit 零而让 wℓ 任意增大，trunk 导数即可任意大。

还可给出显式 Jacobian Lipschitz 界。记 pre-head logit tℓ 的梯度 gℓ。它的 Hessian 只有每个 trunk 行自身与 trunk/head 交叉块：

\[
 \|D^2t_\ell\|_F^2
 =({5\over2})^2\sum_jw_{\ell j}^2[\tanh''(a_j)]^2
   +5\sum_j[\tanh'(a_j)]^2.
\]

|tanh″|≤4/(3√3)、|σ″|≤1/(6√3)，分别由 h∈[−1,1] 上的 2|h|(1−h²) 和 u∈[0,1] 上的 u(1−u)|1−2u| 极值直接求得。于是

\[
 H_\ell:={B_\ell\over6\sqrt3}
             ({5\over2}W_\ell^2+7)
       +{B_\ell\over4}\sqrt{{100\over27}W_\ell^2+30}
 \quad\hbox{满足}\quad \|D^2s_\ell\|_{op}\le H_\ell,
\]
\[
 \boxed{H_E\le\sqrt{\sum_{\ell=1}^8H_\ell^2}.}               \tag{23}
\]

证明使用 D²sℓ=Bℓσ″(tℓ)gℓgℓᵀ+dℓD²tℓ，再逐行积分。该界只需 head norm 有界，tanh 导数的界对 trunk 权重任意有限值有效。若要实际输出有理上界，应给根式外向值；本文未为任何新参数段运行这些数值。

