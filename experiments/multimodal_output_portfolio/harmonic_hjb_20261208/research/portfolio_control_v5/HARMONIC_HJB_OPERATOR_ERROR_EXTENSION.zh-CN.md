# Harmonic HJB：模型算子误差怎样进入政策证书

本增补保持 HARMONIC_HJB_RESIDUAL_AND_PORTFOLIO_CERTIFICATE.zh-CN.md 的数学 profile 与已审字节不变。它回答一个实现问题：实际生成过程的算子 F 与用于拟合 value、选择动作的算子 \(\widehat F\) 不同时，哪些误差必须在验收中另算。

本文仍固定 encoder、生成器参数 θ，仅讨论指定连续正值 Brownian profile 的可行政策。没有把 Hepta 的离散 hit/reset、随机 duration、有限粒子 critic 或整个浮点程序当成已经满足该连续模型。

## 1. 直接误差传播只需两次算子误差

设固定候选逆值 v 满足原稿的正性、有界性、光滑性与可积性条件。真实算子为

\[
F^a[v]=v_t+b^a\cdot\nabla v+\tfrac12\operatorname{tr}(A^aD^2v)
+\delta^a v-\ell^a v^2.
\]

真实和近似问题必须使用相同的合法动作集；实际政策确实可执行。假设对完整声明域

\[
\sup_a|F^a[v]-\widehat F^a[v]|\le\zeta,\qquad
|\inf_a\widehat F^a[v]|\le\widehat\varepsilon,
\]

并有实际可行政策 \(\widehat\pi\) 满足

\[
\widehat F^{\widehat\pi}[v]\le
\inf_a\widehat F^a[v]+\widehat\eta.
\]

终值误差 \(e_T\) 相对于真实 \(1/G\) 而非只相对于近似终值定义。真实折现率满足 \(0\le\delta^a\le D\)，真实即时效用率 \(\ell^a\ge0\)。则

\[
0\le W^{\widehat\pi}-W^*
\le
2e_Te^{D\tau}
+(2\widehat\varepsilon+\widehat\eta+2\zeta)I_D(\tau),
\qquad \tau=T-t.
\tag{1}
\]

证明直接沿用原稿的条件 Itô 恒等式，但分别界定两侧：

\[
F^\pi[v]\ge-\widehat\varepsilon-\zeta
\quad\text{对每个比较政策成立},
\]

\[
F^{\widehat\pi}[v]
\le\widehat\varepsilon+\widehat\eta+\zeta.
\]

前者给出
\(v-W^*\le e_Te^{D\tau}+(\widehat\varepsilon+\zeta)I_D\)，
后者给出
\(W^{\widehat\pi}-v\le e_Te^{D\tau}
+(\widehat\varepsilon+\widehat\eta+\zeta)I_D\)。
相加即得式 (1)。

把原稿的两个假设分别转换成
\(\varepsilon=\widehat\varepsilon+\zeta\) 与
\(\eta=\widehat\eta+2\zeta\)，再代原结论，会产生较松的 \(4\zeta\)。
这个界仍可有效，但对当前直接比较重复计算了算子误差。式 (1) 的两次 \(\zeta\) 分别来自比较政策的下界与候选政策的上界。

若有实际共同逆值下界 \(a>0\)，对应 utility gap 不超过式 (1) 右侧除以 \(a^2\)。D 与 a 均来自真实已声明过程；不能直接用未经误差校准的拟合系数替代。

### 时间依赖的界

若误差上界只随已知时间变化，积分形式为

\[
2e_Te^{D\tau}
+\int_t^T e^{D(s-t)}
\{2\widehat\varepsilon(s)+\widehat\eta(s)+2\zeta(s)\}\,ds.
\tag{2}
\]

状态依赖的经验误差不能直接放进这个确定性式子；需要对所有相关政策可达状态的适当一致界，或保留可证明的各政策条件积分界。

## 2. \(\zeta\) 可以拆成可审查的接口

对同一个真实候选函数 v，若 \(\widehat F\) 只替换过程系数，则

\[
|F^a[v]-\widehat F^a[v]|
\le
\|\Delta b^a\|_2\|\nabla v\|_2
+\tfrac12\|\Delta A^a\|_F\|D^2v\|_F
+|\Delta\delta^a||v|
+|\Delta\ell^a|v^2.
\tag{3}
\]

例如在完整认证域上，已有
\(|v|\le B_0,\|\nabla v\|_2\le B_1,\|D^2v\|_F\le B_2\)
以及各系数误差上界，则可取

\[
\zeta=B_1\epsilon_b+\tfrac12B_2\epsilon_A
+B_0\epsilon_\delta+B_0^2\epsilon_\ell.
\tag{4}
\]

也可以避免范数估计，逐坐标使用

\[
\zeta=
\sum_j|\partial_jv|\epsilon_{b,j}
+\tfrac12\sum_{j,k}|\partial_{jk}v|\epsilon_{A,jk}
+|v|\epsilon_\delta+v^2\epsilon_\ell
\]

的全域上界。A 是真实扩散协方差，而非 encoder embedding 的样本协方差。若只掌握相同 Brownian 坐标下的 \(\Sigma\) 误差，可以使用

\[
\|\,\Sigma\Sigma^\top-\widehat\Sigma\widehat\Sigma^\top\,\|_F
\le(\|\Sigma\|_{\rm op}+\|\widehat\Sigma\|_{\rm op})
\|\Sigma-\widehat\Sigma\|_F.
\]

不同噪声表示的因子不能未经坐标对应直接相减；直接认证协方差 A 的误差通常更自然。

若实际计算的 residual 还使用近似时间导数、梯度、Hessian 或 scalar 运算，必须另给其计算误差 \(\zeta_{\rm eval}\)。把它加入式 (3) 的总误差即可，但不能从使用 autograd 或 binary64 本身推断其一致界。本文不把整个浮点/有限 PRNG 程序的普通参数导数称为理想扩散的无偏梯度。

### 终值另算

若拟合误差相对于 \(\widehat G\) 定义为
\(|v(T,s)-1/\widehat G(s)|\le e_{\rm fit}\)，并真正证明

\[
G\ge g_->0,\quad\widehat G\ge\widehat g_->0,\quad
|G-\widehat G|\le\epsilon_G,
\]

则

\[
e_T\le e_{\rm fit}+\frac{\epsilon_G}{g_-\widehat g_-}.
\tag{5}
\]

随机费用和实际交付规则若改变 G，不能只核 decoder 的 raw score。正值域也必须实际成立；clamp 会改变目标而非证明原目标适定。

## 3. 两次算子误差在一般情形下不能降为一次

取有限 horizon \(T=1\)，确定性状态

\[
dS_s=b^a\,ds,\qquad b^-\!=-\zeta,\quad b^+\!=+\zeta,
\]

其中 \(0<\zeta\le1\)，\(\ell=\delta=0\)，真实终值
\(G(S_T)=1/(2+S_T)\)。从 \(S_0=0\) 出发的完整可达域满足
\(|S_s|\le\zeta s\)，所以终值正且有界。

取候选 \(v(s,x)=2+x\)。真实 residual 为
\(F^-[v]=-\zeta,F^+[v]=+\zeta\)。
近似模型把两个 drift 都设为零，于是
\(\widehat F^-=\widehat F^+=0\)：
\(\widehat\varepsilon=\widehat\eta=e_T=0\)，动作 \(+\) 是一个近似最优 tie 选择，真实算子误差正好 \(\zeta\)。

在起点 \((t,0)\)，真实最优政策始终选 \(-\)，候选政策始终选 \(+\)。两者的逆值为

\[
W^*=2-\zeta(1-t),\qquad
W^{\widehat\pi}=2+\zeta(1-t).
\]

真实 gap 恰为 \(2\zeta(1-t)\)，与式 (1) 在 D=0 时相等。替换为一次 \(\zeta(1-t)\) 会失败。这是完整连续可达域上的解析见证，配套 Fraction 程序只检查若干明确参数点的数值恒等式，并不把有限网格当成该解析证明。

## 4. 合法集错误不由小 residual 修复

令 \(\ell^-=0,\ell^+=1\)，\(\delta=0,G=1,T=1\)，无状态转移。
真实动作集含两个动作，但近似问题漏掉 \(+\)，只剩 \(-\)。
取 v=1，保留动作上的近似模型完全正确，近似最小 residual、选择误差和终值误差均为零。

实际候选逆值为 1，真实最优逆值为 \(1/2\)。若误把只对共同动作成立的零算子误差当作式 (1) 的前提，就会错误宣称 gap 为零。

因此预算、交付约束、STOP 合法性和被搜索动作的覆盖属于独立合同。允许近似模型使用不可行动作也会破坏“候选政策实际可实现”的前提。无法完整枚举动作时，可以另外证明动作覆盖或遗漏动作的最优值上界；不能把未搜索到的动作当作已证明不可改善。

## 5. STOP 与证书报告

有合法 STOP 时，比较政策边界要求相对于真实 h 的 \(v-h\) 上界，候选实际停止边界要求真实 \(h-v\) 上界。分别把它们的误差纳入原稿的 \(e_B\)，继续区采用本稿两侧算子界；于是可将式 (14) 中的项替换为

\[
2e_Be^{D\tau}
+(2\widehat\varepsilon+\widehat\eta+2\zeta)I_D(\tau).
\]

仍使用各政策自己的停止时间。若 approximate observer 改变 STOP payoff，需按式 (5) 的方式单独转换。真实 kernel 中的 jump、reset、impulse 或随机 duration 不在本 Brownian 即时 STOP 算子里，必须先扩充实际算子再建立对应的误差合同。

一份可审查的实现至少分别报告：实际合法集与边界、真实正值 barrier、终值/边界误差、候选函数及导数误差、转移/偏好系数误差、全域近似 residual、动作选择误差。这些不能用一个未解释的训练 loss 代替。

