# 固定政策下正值 harmonic jump BSDE 的有界存在唯一性充分条件

## 范围

本附录给出一个可直接核验的充分条件：在固定 admissible 政策、严格正且有界的终端效用、非负有界 running utility 与 discount rate 下，含 Brownian 和有限强度 Poisson jumps 的 harmonic 递归效用有唯一有界正解，并给出显式正值区间。

这解决一个明确的数学定义问题，不是神经网络训练全局收敛、政策全局最优、first-passage reset 实现正确或真实多模态性能的证明。本文没有执行新实验，也没有改变 temporal 候选。

标准 Brownian BSDE 的基础来源为 [Pardoux–Peng (1990)](https://www.sciencedirect.com/science/article/pii/0167691190900826)，Brownian 加 Poisson filtration 的相关来源为 [Royer (2006)](https://www.sciencedirect.com/science/article/pii/S0304414906000251)。一般 jump comparison 需要附加条件，参见 [Cohen–Elliott–Pearce (2010)](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/FC700517022BADDBC0DD7B6E94B7E05C/S0001867800050485a.pdf/a-general-comparison-theorem-for-backward-stochastic-differential-equations.pdf)。下面的特例不依赖未经核实的一般 jump comparison：变换后的 driver 不依赖 martingale integrands，故可以直接给出比较证明。

## 1. 概率空间、信息时序和参数

固定有限时域 `0≤t≤T<∞`。在满足通常条件的概率空间上，令 B 为 d维 Brownian motion，N 为与其独立的 Poisson random measure，mark space为 `(E,ℰ)`，确定强度为 `ν(de)dt`，且 `ν(E)<∞`。记 `Ntilde=N−νdt`。filtration取 B、N 的通常增广自然filtration，使所需的平方可积 martingale representation 成立。

已固定政策及其 forward state law。系数 `ell_t,delta_t` 是这一 filtration 下的可预测过程，满足

\[
0\le \ell_t\le L<\infty,\qquad
0\le\delta_t\le D<\infty.
\]

终端值 G 是 `F_T` 可测，且有**事先固定的确定常数**

\[
0<m\le G\le M<\infty\quad\text{a.s.}
\]

这些是假设，不是通过观测结果后重新设置 utility scale 保证的性质。固定政策可以依赖过去可见状态，但不能读取未来创新。本文把其诱导的 `ell,delta,G` 当作已给定数据；若它们又依赖待求 U 的未知反馈结构，则是另一个耦合问题。

一般可预测随机强度的 marked point process 可以在另行保证 martingale representation、非爆炸和相应解空间后研究；这里不将确定有限Poisson强度的证明自动外推到任意点过程，更不把 predictable first-hit boundary 视为 `νdt`。

## 2. BSDE 符号约定与 harmonic driver

采用

\[
dU_t=-f_t\,dt+Z_t\,dB_t+\int_E K_t(e)\,\widetilde N(dt,de),
\qquad U_T=G.
\]

driver在左极限上取值：

\[
f(t,u,z,k)=\ell_t-\delta_tu-
\frac{\|z\|^2}{u}-\int_E\frac{k(e)^2}{u+k(e)}\nu(de).
\tag{1}
\]

要求 `u>0` 以及 `u+k(e)>0` 在相应可预测乘积测度下几乎处处成立。所求解 U 适应且 càdlàg；Z、K可预测，满足

\[
\mathbb E\int_0^T\|Z_t\|^2dt<\infty,
\qquad
\mathbb E\int_0^T\int_E|K_t(e)|^2\nu(de)dt<\infty.
\]

最终构造的 U 和 `U_-+K` 有确定正下界，因此式(1)所有二次项均可积。这里的 K 是**效用值的跳幅**，不是状态reset位移，也不是 `∇V·Γ` 的线性近似。

### 两种倒数记号的符号核对

若 `Y=−1/U`，Itô jump correction 为

\[
-\frac1{U+K}+\frac1U-\frac K{U^2}
=-\frac{K^2}{U^2(U+K)}.
\]

故代入(1)后

\[
dY_t=-\bigl(\ell_tY_{t-}^2+\delta_tY_{t-}\bigr)dt
+\frac{Z_t}{U_{t-}^2}dB_t
+\int_E\frac{K_t(e)}{U_{t-}[U_{t-}+K_t(e)]}\widetilde N(dt,de).
\]

因此 Y 的 BSDE **driver** 为 `ell Y²+delta Y`，其 forward drift 带负号；jump integrand是 `K/[U(U+K)]`，不能替换成 `K/U²`。

为方便正值比较，下面采用 `W=1/U=−Y`。则

\[
dW_t=-g(t,W_{t-})dt+A_t\,dB_t+
\int_EJ_t(e)\widetilde N(dt,de),
\quad W_T=1/G,
\tag{2}
\]

其中

\[
g(t,w)=\delta_tw-\ell_tw^2,
\quad A=-Z/U^2,
\quad J=-K/[U(U+K)].
\tag{3}
\]

变换精确抵消了 Brownian 与 Poisson jump 两项二次修正。不是先忽略 jump correction 再声称标准BSDE。

## 3. 命题及显式界

在上述假设下，存在唯一满足下述界和平方可积 martingale integrands 的解：

\[
\frac1{M+L(T-t)}\le W_t\le\frac{e^{D(T-t)}}m,
\tag{4}
\]

等价地

\[
m e^{-D(T-t)}\le U_t\le M+L(T-t).
\tag{5}
\]

唯一性至少成立于 U 与其倒数均本质有界的正值解类；不声称对不受控的局部解、可接近零的解或不满足可积性的过程也有唯一性。

## 4. 构造：截断只用于证明，所得解不触及截断

取固定常数

\[
\underline w=\frac1{M+LT},\qquad
\overline w=\frac{e^{DT}}m,
\]

定义 projection `c(w)=min(overline_w,max(underline_w,w))`。考虑辅助driver

\[
\widetilde g(t,w)=\delta_tc(w)-\ell_tc(w)^2.
\]

它对w全局Lipschitz，常数可取 `D+2L overline_w`，且有界，终值 `1/G` 平方可积。因此全局Lipschitz BSDE 给出唯一平方可积解。

这一存在性也可由短区间不动点看出：对适应过程w，映射

\[
\Gamma(w)_t=\mathbb E_t\left[\xi+
\int_t^{t_1}\widetilde g(s,w_s)ds\right]
\]

在足够短的区间上由条件期望、Doob不等式及Lipschitz界成为 `S²` 中的压缩。其条件期望martingale依representation分解成B与Ntilde积分。有限次向前一时间区间延拓得到 `[0,T]` 上的解；标准同类估计给出唯一性。

为了得到正界，定义两个全局Lipschitz辅助driver

\[
g_-(w)=-L c(w)^2,
\qquad g_+(w)=D c(w).
\]

对所有实w都有 `g_-≤gtilde≤g_+`。终值分别取 `1/M` 和 `1/m`，对应确定性解为

\[
w_-(t)=1/[M+L(T-t)],
\qquad w_+(t)=e^{D(T-t)}/m.
\]

二者均处于 projection 区间内，直接代入即可核对。下面的比较证明给出 `w_-≤W≤w_+`，于是 `c(W)=W`，辅助解其实就是未截断(2)的解。

**这不是在实验中 clipping 输出的授权。** projection只用于存在性构造，已证明它在所得精确解上处处恒等。数值执行中出现非正效用、下溢或无穷梯度时，仍必须按已登记错误规则处理，不能套用这个证明静默改值。

## 5. 本特例的比较证明

设两个全局Lipschitz、与A/J无关的driver满足 `g_1≥g_2`，终值 `ξ_1≥ξ_2`。对应解差记Δ，令

\[
a_t=\begin{cases}
\dfrac{g_1(t,W^1_{t-})-g_1(t,W^2_{t-})}
{W^1_{t-}-W^2_{t-}},&\Delta_{t-}\ne0,\\
0,&\Delta_{t-}=0,
\end{cases}
\]

\[
r_t=g_1(t,W^2_{t-})-g_2(t,W^2_{t-})\ge0.
\]

a可预测且有界。两BSDE相减得到

\[
d\Delta_t=-(a_t\Delta_{t-}+r_t)dt+d\mathcal M_t.
\]

取正的连续有限变差因子 `C_t=exp(∫_0^t a_s ds)`。因C连续且无martingale部分，乘积公式没有额外jump或quadratic-covariation修正。平方可积性及C的确定上界保证所需积分是真martingale，于是

\[
C_t\Delta_t=\mathbb E_t\left[
C_T(\xi_1-\xi_2)+\int_t^T C_s r_sds\right]\ge0.
\]

故Δ≥0。这里不用把Poisson jump的比较条件照搬Brownian情形：driver没有依赖jump integrand，正因子证明直接成立。由这一结果比较 `g_-、gtilde、g_+` 得到(4)。

任意另外一个本质有界正解且倒数有界，也可在包含两个候选解的固定有界区间上使用同样Lipschitz化与唯一性论证。因此在所声明的解类内唯一。

## 6. 逆变换、mark域及可积性

由W构造 `U=1/W`，并定义

\[
Z=-A/W_-^2,
\qquad
K(e)=\frac1{W_-+J(e)}-\frac1{W_-}
=-\frac{J(e)}{W_-[W_-+J(e)]}.
\]

W路径处处满足(4)。在有限强度Poisson设定下，各实际jump后的W也满足正下界；利用可预测补偿公式，这给出 `W_-+J(e)≥underline_w` 在 `Pdtν` 下几乎处处成立。于是Z、K都是原A、J乘以确定有界因子，仍平方可积。

再对 `1/W` 使用完整Itô–jump公式，得到

\[
dU_t=\left[-\ell_t+\delta_tU_{t-}
+\frac{\|Z_t\|^2}{U_{t-}}
+\int_E\frac{K_t(e)^2}{U_{t-}+K_t(e)}\nu(de)\right]dt
+Z_tdB_t+\int_EK_t(e)\widetilde N(dt,de),
\]

即原式(1)。因为分母均有确定下界，所有driver项均具有所需可积性。

## 7. 与离散harmonic、HJB及边界reset的关系

当 `ell=delta=0` 时，W是终值 `1/G` 的条件期望，因此

\[
U_t=[\mathbb E_t(1/G)]^{-1}.
\]

一般有running utility时，BSDE仍定义递归效用；restriction与解的唯一性给出固定政策下的递归一致性。对控制政策取sup还需要 admissible family 对拼接稳定、状态/filtration正确等条件，本命题没有证明其最优解存在或神经参数全局可求。

对含有限强度状态jump `Γ(s,e)` 的Markov模型，效用jump必须取

\[
K(s,e)=V(s+\Gamma(s,e))-V(s).
\]

若state SDE使用compensated jumps，generator内须保留 `−∇V·Γ` 的补偿；若采用noncompensated finite-intensity convention，合并 harmonic correction 后的jump项为

\[
\int_E\frac{V(s)[V(s+\Gamma)-V(s)]}{V(s+\Gamma)}\nu(de)
=-V(s)^2 L_{\rm jump}(1/V)(s).
\]

### first-passage predictable reset不在本Poisson命题内

连续轨道首次到达障碍的时刻通常可由更低障碍的到达时刻宣布，属于predictable boundary event。它不能无条件赋予普通有限 `νdt` 强度。真实Hepta first-hit/reset模型需要显式边界/impulse匹配及已声明的同时事件规则。

例如无reset费用、无随机reset mark且reset为确定R时，连续价值函数的强制边界匹配为 `V(s_boundary)=V(R(s_boundary))`。若边界处抽取随机mark，则应按已登记递归profile使用条件harmonic匹配；jump费用或折扣需在该边界规则中明确。不能把本附录的Poisson公式直接当作旧interval-end reset核的正确性证明。

### 假设的必要限制

非负running utility是正值界的重要条件。若取确定性 `G=m`、`delta=0`、`ell=−L`，则形式解为 `U_t=m−L(T−t)`，长horizon会达到零，倒数模型失去定义。因此真实费用使instant/running utility可能负时，必须先证明正域可行性或使用另一个事先冻结的profile。任意添加utility offset会改变harmonic风险偏好，不能为了绕过失败而事后调标尺。

本文不覆盖无限活动jump、可预测补偿原子、任意不连续反馈、未给定的U依赖forward耦合、非可积参数、终端值可触零、任意signed NDU或全模态foundation模型训练。
