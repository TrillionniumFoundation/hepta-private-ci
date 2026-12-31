# 连续时间有限状态 NDU 控制：取得、网格收敛与模型误差 V1

状态：SOURCE_ONLY。本文是精确实数下的独立数学推导；没有运行算式、候选、模型、数值根、训练或新的控制程序。全部证明以本节固定问题为准。原项目的 Δ=1、8 个 generation 槽加 1 个 setup 层、原费用、原失败与实际结果均不修改。

## 0. 风险时标和问题身份

本文使用
\[
\Phi_\nu(v)=E_\nu v-\beta\{\sqrt{1+\operatorname{Var}_\nu v}-1\}.
\]
它在步长 \(d\) 上不再乘 \(d\)，也不把方差除以 \(d\)。当转移方差为 \(O(d)\) 时，风险的一阶项是 \(-\beta d\Gamma/2\)。

项目既存 continuous_ndu_portfolio_source_v2 讨论过另一族 \(-\beta d(\sqrt{1+\operatorname{Var}/d}-1)\)，其局部极限为 \(-\beta(\sqrt{1+\Gamma}-1)\)。两族在 \(d=1\) 相同，在 \(d\ne1\) 一般不同。本稿明确建立前一族的新时间细化合同，不修订或借用后一族的极限结论。固定非退化终端 law 不能反复重贴为越来越小的条件时间步。

时间和效用采用预先固定的归一化单位；\(c\) 是每单位时间的确定、可预测费用率，\(dc\) 才是本槽费用。一次 setup、随机费用和实际失败费用须另有真实时点及联合律，不由运行率替代。

## 1. 有限模型与精确算子

取 \(M>0\)、\(\rho>\lambda\ge0\)、\(\beta\ge0\)、\(\beta M\le1\)，记
\[
a_0=\rho-\lambda>0,\quad r_0(z)=\rho z+\lambda\log\cosh z,\quad
K=[-M,0]^n,\quad 0\le R\le\rho M-\lambda\log\cosh M.
\]
显式要求 \(\beta\ge0\)：仅写 \(\beta M\le1\) 而允许任意负 \(\beta\)，不足以支持以下风险单调性、混合比较和余项方向。

状态集 \(S=\{1,\ldots,n\}\) 有限；每个状态的动作集 \(A_i\) 有限、非空，选择固定顺序用于并列解。给定时间不变的率
\[
q^a_{ij}\ge0\ (j\ne i),\quad
\ell_i^a=\sum_{j\ne i}q^a_{ij}\le\Lambda<\infty,\quad
q^a_{ii}=-\ell_i^a,\quad c_i^a\in[0,R].
\]
终值 \(G\in K\)。预算、版本、已付 setup、已观察历史若影响合法动作、率、费用或终值，必须包含在状态中；本定理不把缺失状态默认为充分。

对 \(d>0\) 定义
\[
h_d(u)=u+d r_0(u),\quad g_d=h_d^{-1},\quad
C_d=\frac1{1+a_0d},\quad \psi(z)=z-\frac{\beta z^2}{2}.
\]
因 \(h'_d(u)\ge1+a_0d\)，它在实线上严格递增且满射，\(g_d\) 全局 Lipschitz 常数至多 \(C_d\)。

任意已知概率行 \(P_i^a\) 下定义
\[
B_d^a(v)_i=g_d\{\Phi_{P_i^a}(v)-dc_i^a\},\qquad
(B_dv)_i=\max_{a\in A_i}B_d^a(v)_i .
\]
以下网格专用概率行取 Euler 行
\[
P_{ij}^{a,d}=dq^a_{ij}\ (j\ne i),\qquad
P_{ii}^{a,d}=1-d\ell_i^a,
\quad 0<d\le1,\ d\Lambda\le1.
\]
若 \(\Lambda=0\)，后一限制自动成立。此行是本稿定义的网格转移，并非把真实连续链 \(e^{dQ^a}\) 的有限步律写成完全相同。

## 2. 一步盒保持、单调性和收缩

有限 law 概率 \(p_j\)、均值 \(\mu\)、方差 \(v_\nu\) 的偏导为
\[
\frac{\partial\Phi}{\partial v_j}
=p_j\left[1-\frac{\beta(v_j-\mu)}{\sqrt{1+v_\nu}}\right]\ge0,\qquad
\sum_j\frac{\partial\Phi}{\partial v_j}=1.
\]
这里 \(v_j-\mu\le M\)、\(\sqrt{1+v_\nu}\ge1\)，零概率项的偏导为零。沿盒内线段积分得到 \(\Phi\) 的单调性和 \(\|\cdot\|_\infty\) 非扩张性。常数 law 的 \(\Phi\) 就是该常数，因此 \(-M\le\Phi(v)\le0\)。

于是
\[
h_d(-M)=-M-d(\rho M-\lambda\log\cosh M)
\le -M-dR\le\Phi(v)-dc_i^a\le0=h_d(0).
\]
严格递增逆函数给 \(B_d^a(K)\subset K\)。它单调且
\[
\|B_d^av-B_d^aw\|_\infty\le C_d\|v-w\|_\infty.
\]
同一合法动作集逐坐标取最大，保持盒、单调性和同一 \(C_d\)。该结论需要动作、概率和费用作为已知问题固定；不能让它们随待比较值向量变化却仍直接使用本界。

## 3. 有限状态生成元：全局适定性

定义
\[
F_i^a(v)=\sum_{j\ne i}q^a_{ij}\psi(v_j-v_i)-c_i^a-r_0(v_i),
\qquad F_i(v)=\max_{a\in A_i}F_i^a(v).
\]
在盒内，\(\psi'(z)=1-\beta z\in[1-\beta M,1+\beta M]\)。因此 \(F\) cooperative：固定 \(v_i=w_i\)、\(v_j\le w_j\ (j\ne i)\) 时，\(F_i(v)\le F_i(w)\)。

可直接核验的一致常数是
\[
L_F=2\Lambda(1+\beta M)+\rho+\lambda,\qquad
K_F=\Lambda(M+\beta M^2/2)+R+\rho M+\lambda\log\cosh M .
\]
对 \(v,w\in K\)，每个差 \(v_j-v_i\) 的变化至多 \(2\|v-w\|_\infty\)，且 \(|(\log\cosh)'|\le1\)，故
\(\|F(v)-F(w)\|_\infty\le L_F\|v-w\|_\infty\)；同时 \(\|F(v)\|_\infty\le K_F\)。各固定动作向量场也满足这些界。

当 \(v_i=0\) 时，\(v_j-v_i\le0\) 且 \(\psi(v_j-v_i)\le0\)，所以每个 \(F_i^a(v)\le0\)。
当 \(v_i=-M\) 时，\(0\le z=v_j+M\le M\)，
\(\psi(z)=z(1-\beta z/2)\ge0\)，所以
\[
F_i^a(v)\ge -R+\rho M-\lambda\log\cosh M\ge0.
\]
每个面上的向量场均指入盒。局部 Lipschitz ODE 的标准首出时间/比较论证给盒不变；盒紧且向量场有界，局部解可延续到任意有限时间。

**定理1。** 剩余时间问题
\[
u'(t)=F(u(t)),\qquad u(0)=G
\]
存在唯一全局 \(C^1\) 解，且 \(u(t)\in K\)。这里 \(t\) 是到终端的剩余时长；若改用日历时间 \(s=T-t\)，PDE 时间导数的符号随之反向。

## 4. 可测 Markov 反馈的值与精确取得

连续部分的可容许反馈为 \(\alpha_i:[0,T]\to A_i\) 的任意可测函数族；它在剩余时间 \(t\)、当前状态 \(i\) 选动作。定义其值 \(w^\alpha\) 为
\[
(w_i^\alpha)'(t)=F_i^{\alpha_i(t)}(w^\alpha(t)),\qquad w^\alpha(0)=G .
\]
这是本稿明确的递归值定义，不额外声称已构建某个自然过程的统计效用。右端对时间可测、对值向量连续并一致局部 Lipschitz，故 Carathéodory 解唯一、绝对连续；相同向内条件使它留在 \(K\)。

cooperative 比较给 \(w^\alpha(t)\le u(t)\)：固定控制的右端逐坐标不超过 \(F\)，两者初值相同，故子解不能越过最优方程的解。
取
\[
\alpha_i^*(t)=\operatorname{firstargmax}_{a\in A_i}F_i^a(u(t)).
\]
有限个连续函数的首次最大选择是 Borel 可测的；例如其选中第 \(k\) 项的集合由对较早项严格大于、对较后项大于等于的有限交组成。于是 \(u\) 本身满足该固定可测反馈的 Carathéodory 方程。唯一性给
\[
u(t)=w^{\alpha^*}(t),\qquad
u_i(T)=\sup_{\alpha\ {\rm measurable\ Markov}}w_i^\alpha(T).
\]
它是逐状态精确取得，不是神经 actor 参数空间的全局优化结论。若使用可测 relaxed 控制，在同一时点混合给定 \(F_i^a\)，右端为凸组合，仍不超过最大值；不得因此把与后继相关的随机收费改成平均收费。

## 5. 连续收缩：最大坐标差证明

设两解采用同一最优 \(F\)，或同一可测反馈 \(\alpha(t)\)，令 \(m=\|v-w\|_\infty\)。若正向最大差由 \(i\) 取得，\(v_i-w_i=m\ge0\)，则
\[
(v_j-v_i)-(w_j-w_i)\le0 .
\]
\(\psi\) 单调，故每个同动作的跳变项差不为正；最优方程选 \(v\) 处最大动作，并用 \(w\) 处最大值至少为同动作值，仍得同一上界。又由 \((\log\cosh)'=\tanh\ge-1\)，
\[
F_i(v)-F_i(w)\le-\rho m+\lambda m=-a_0m .
\]
负向最大差交换两解。有限维最大函数的上 Dini 导数因此满足 \(D^+m(t)\le-a_0m(t)\)；可测反馈时在几乎处处使用同式并积分。故
\[
\|u(t;G)-u(t;H)\|_\infty\le e^{-a_0t}\|G-H\|_\infty .
\]
不能把“同一反馈”删去后，对任意两套不同控制仍声称这个无费用差的收缩式。

## 6. 网格 DP 覆盖全部非预见历史策略

给定 \(T=Nd\)，\(U_0=G,\ U_{k+1}=B_dU_k\)。每个历史节点只允许使用当时的观察；其下一个状态律必须正是当前状态/动作的 \(P^{a,d}\)，即时费用为该已知动作的 \(dc_i^a\)。所有策略均采用同一嵌套算子、同一时钟和同一终值。

后退归纳：任意历史策略在某个后继状态的剩余值不超过对应 \(U_k\)；\(\Phi\) 和 \(g_d\) 单调，因此其当前值不超过 \(B_dU_k\)。逐状态首次最大动作给出达到等号的 Markov 网格策略。这覆盖全部符合上述条件的历史依赖、非预见策略，不要求策略预先只依赖当前状态。

允许同槽内私有随机化也不提高最大值。若动作混合法为 \(\nu=\sum_a\theta_a\nu_a\)，则
\[
\operatorname{Var}_{\nu}v
=\sum_a\theta_a\operatorname{Var}_{\nu_a}v+
\operatorname{Var}_{\theta}(E_{\nu_a}v).
\]
函数 \(f(x)=\sqrt{1+x}-1\) 递增且凹，故
\(f(\operatorname{Var}_{\nu}v)\ge\sum_a\theta_af(\operatorname{Var}_{\nu_a}v)\)，从而
\[
\Phi_{\nu}(v)-d\sum_a\theta_ac_i^a
\le\sum_a\theta_a(\Phi_{\nu_a}(v)-dc_i^a)
\le\max_a(\Phi_{\nu_a}(v)-dc_i^a).
\]
对同一 \(g_d\) 取逆即可。此比较使用同一槽的完整混合法；若随机化已被观察再决策，则逐已观察分支使用前述后退上界。不得为随机化额外插入一次 \(h_d^{-1}\) 或风险层。费用被随机放入终值时属于另一个联合律合同，不能用上式的外部平均费偷换。

## 7. 局部一致性和显式 \(O(d)\) 全局误差

固定 \(i,a,v\in K\)，记
\[
Qv=\sum_{j\ne i}q^a_{ij}(v_j-v_i),\qquad
\Gamma=\sum_{j\ne i}q^a_{ij}(v_j-v_i)^2 .
\]
Euler 行的精确恒等式为
\[
E_Pv=v_i+dQv,\qquad
\operatorname{Var}_Pv=d\Gamma-d^2(Qv)^2 .
\]
合法概率保证方差非负，且 \(|Qv|\le\Lambda M,\ 0\le\operatorname{Var}_Pv\le d\Lambda M^2\)。

对 \(x\ge0\)，二阶 Taylor 积分余项给
\[
\sqrt{1+x}-1=x/2-r(x),\qquad 0\le r(x)\le x^2/8 .
\]
因此
\[
\Phi_P(v)=v_i+d[Qv-\beta\Gamma/2]+\varepsilon_\Phi,\qquad
0\le\varepsilon_\Phi\le C_\Phi d^2,\quad
C_\Phi=\beta\Lambda^2(M^2/2+M^4/8).
\]
这里第一项误差 \(\beta d^2(Qv)^2/2\) 与平方根余项均为非负；漏掉前者会错误缩小常数。

令 \(b=B_d^a(v)_i\)，则
\[
h_d(b)-h_d(v_i)=dF_i^a(v)+\varepsilon_\Phi,\qquad
|b-v_i|\le C_d(dK_F+C_\Phi d^2)\le dK_F+C_\Phi d^2.
\]
取 \(L_r=\rho+\lambda\)，使用 \(r_0\) 的 Lipschitz 界及 \(d\le1\)，
\[
|b-v_i-dF_i^a(v)|
\le C_\Phi d^2+dL_r|b-v_i|
\le C_Bd^2,\quad
C_B=C_\Phi(1+L_r)+L_rK_F .
\]
同坐标最大值之差不超过逐动作最大差，故对最优 \(B_d,F\) 也成立。

连续解的局部余项满足
\[
\|u(t+d)-u(t)-dF(u(t))\|_\infty
\le\int_0^dL_FK_Fs\,ds=\tfrac12L_FK_Fd^2 .
\]
记 \(D=C_B+L_FK_F/2\)，得到
\(\|B_du(t)-u(t+d)\|_\infty\le Dd^2\)。
一步收缩给 \(e_{k+1}\le C_de_k+Dd^2,\ e_0=0\)，于是

**定理2。**
\[
\boxed{\ \|U_N-u(T)\|_\infty
\le Dd^2\frac{1-C_d^N}{1-C_d}\le DTd\ } .
\]
这是真正覆盖完整有限模型的全局值误差，无须引入 \(e^{L_FT}\) 放大。非均匀合法步长、最大步长 \(d_*\) 时，同理有 \(D\sum_kd_k^2\le DTd_*\)。

以上是精确实数算子。若实际每一步还有统一算子误差 \(\epsilon_k\)，在所有近似值同盒或已合法投影的前提下另加 \(\sum_{k=0}^{N-1}C_d^{N-1-k}\epsilon_k\)；初值误差另加 \(C_d^NE_0\)。浮点 residual、Decimal 高精度数值和真实向外误差证明须分别记录，未知舍入误差不能填零。

## 8. 跳率和费用误差的连续传播

比较相同状态、动作标签、终值域、\(\rho,\lambda,\beta\) 的两模型；两者均满足盒条件。要求对每个 \(i,a\)
\[
\sum_{j\ne i}|q^a_{ij}-\widehat q^a_{ij}|\le\eta_q,\qquad
|c_i^a-\widehat c_i^a|\le\eta_c .
\]
这是 off-diagonal 率的 \(L^1\) 约定，不是未注明倍数的概率 TV。对同一盒内 \(v\)，
\[
\|F(v)-\widehat F(v)\|_\infty\le
\delta_F=(M+\beta M^2/2)\eta_q+\eta_c ,
\]
因为 \(|\psi(z)|\le M+\beta M^2/2\)，同动作比较后再取最大不会放大。

将第5节的最大坐标差论证加上该一致扰动项，得
\(D^+E(t)\le-a_0E(t)+\delta_F\)。由积分因子，

**定理3。**
\[
\boxed{\ E(t)\le e^{-a_0t}E_0+
\frac{1-e^{-a_0t}}{a_0}\delta_F\ } .
\]
最优值以及同一可测 Markov 反馈在两模型中的值均适用。若近似模型最优反馈共同可行且所有这些误差条件有效，其真实策略损失至多 \(2E(T)\)：分别比较两最优值及该同一反馈值，再用近似模型内的取得。此为条件命题；没有真实率/费用的一致界时，不产生可发表的数值 regret bound。

动作集合改变、未知失败支出、状态别名、未建模 reset 或预算准入不匹配不由一个小 \(\eta_q\) 自动吸收。已测计数/单路径成功不证明 \(\eta_q,\eta_c\)；未知 \(W\)、host CU、条件核误差保持未知。

## 9. 一般状态的局部 HJB 与 reset 边界

本节仅给局部一致性，不将有限状态定理直接推广成一般扩散的全局适定性或 viscosity 收敛。需对光滑测试函数 \(\varphi(t,x)\)、所考察控制一致具有
\[
E[\varphi(t+d,X')]=\varphi+d(\varphi_t+\mathcal A^a\varphi)+o(d),\qquad
\operatorname{Var}[\varphi(t+d,X')]=d\Gamma^a\varphi+o(d).
\]
代入本稿 \(\Phi,h_d\)，得到局部 HJB
\[
V_t+\sup_a\{\mathcal A^aV-c^a-\tfrac\beta2\Gamma^aV\}
-\rho V-\lambda\log\cosh V=0,\qquad V(T,\cdot)=G .
\]
取 sup 需要余项对可行动作一致、适当可测性/取得条件；一般终端、状态约束和边界仍需独立比较及存在定理。

对扩散协方差矩阵 \(\Sigma^a=\sigma^a\sigma^{a\top}\) 与有限强度 reset 率核 \(q_x^a(dz)\)，
\[
\mathcal A^aV=b^a\!\cdot\nabla V+\tfrac12\operatorname{tr}(\Sigma^aD^2V)
+\int[V(R^a(x,z))-V(x)]\,q_x^a(dz),
\]
\[
\Gamma^aV=\mathcal A^a(V^2)-2V\mathcal A^aV
=\nabla V^\top\Sigma^a\nabla V+
\int[V(R^a(x,z))-V(x)]^2q_x^a(dz).
\]
漂移项逐项抵消；平方差必须使用同一 reset 后继。局部矩式需要非爆炸、可积性及适用的生成元域，不能只根据状态更新代码写出一个率便宣称成立。

可预测的 first-passage 边界通常不是 \(O(d)\) 概率的有限强度跳变，尤其靠近边界时不能套上述展开。若边界发生真正瞬时随机 reset，必须另定完整传递，例如已知即时费用 \(k_\partial^a\) 时
\[
V^-(t,x)=\max_a\{\Phi_{K_x^a}(V^+(t,R))-k_\partial^a\}.
\]
随机费用则需以 \((R,K_\partial)\) 的联合律处理 \(\Phi(V^+(t,R)-K_\partial)\)，不能拆成均值收费。必须检查进入 \(\Phi\) 的值域及传递结果均满足所用盒，排除无穷瞬时循环；不兼容时边界问题不在定理范围内。真实无耗时传递不凭空加一个 \(g_1\) 或折现层。

耗时 setup、初始化或恢复必须保留其真实 duration、成功/失败、费用和后继信息。不能将有耗时动作压成零时间边界，也不能用额外风险层或虚构时钟纠正缺失费用。旧8+1任务仍按原合同评价。

## 10. 局部 Merton 特例：严格凹二次控制

设标量财富/资源状态 \(w>0\)，控制 \(\pi\in K_\pi\subset\mathbb R^m\)，其中 \(K_\pi\) 为非空闭凸集。给定
\[
dw=w(r+\pi^\top b)\,dt+w\pi^\top\Sigma^{1/2}dW,\qquad
c=c_0+k^\top\pi ,
\]
\(\Sigma\) 对称半正定。在光滑局部价值 \(V(t,w)\) 上，没有额外 reset 时
\(\Gamma V=w^2V_w^2\pi^\top\Sigma\pi\)。
将 Itô 二阶项和风险项一起保留，控制相关 Hamiltonian 恰为
\[
\ell^\top\pi-\tfrac12\pi^\top A\pi,\qquad
\ell=wV_w b-k,\qquad
A=w^2(\beta V_w^2-V_{ww})\Sigma .
\]
若 \(A\) 正定，完成平方得唯一最大点
\[
\boxed{\ \pi^*=\operatorname{proj}^{A}_{K_\pi}(A^{-1}\ell)
=\arg\min_{\pi\in K_\pi}(\pi-A^{-1}\ell)^\top A(\pi-A^{-1}\ell)\ } .
\]
证明：正定二次距离严格凸且 coercive，在任意非空闭凸集上取得唯一最小值。等价最优条件是
\((\ell-A\pi^*)^\top(\pi-\pi^*)\le0\) 对所有 \(\pi\in K_\pi\)。无约束时为 \(A^{-1}\ell\)；约束情形是 \(A\)-度量投影，一般不是逐坐标裁剪或普通欧氏投影。

\(A\succeq0\) 但不正定时，可能不唯一或沿零曲率方向无界；不定时不能使用该投影解。若希望套用值域/费用论证，还必须在实际可行域上核 \(0\le c_0+k^\top\pi\le R\)。局部二次解本身不证明无界财富域的 PDE 解存在、边界合适、完整路径可积或全网参数全局最优。它也不是旧“方差除以d”时标下平方根 Hamiltonian 的解析式。

## 11. 实现边界与逐项自核

本稿的有限状态结论在明确模型内完整：盒内唯一值、可测反馈精确取得、全网格历史策略的DP最优、显式一致性误差及共同模型扰动界。局部 HJB、reset 和 Merton 公式只有其单独声明的范围。
实际接入仍需：encoder 对合法动作/费用/终值/转移的充分性或明确 lumpability；真实 \(q\) 与联合后继/费用校准；资源/版本/失败状态完整编码；事件敏感性与梯度合法性；数值向外误差及完整图的 HIA 执行。HCSN 的平均流、程序记录的 stem events 或一个局部梯度不识别真实跳率和 \(\Gamma\)。
有限模型最优不等于自然总体最优；真实神经训练、自然模态质量、HCSN可微首达事件、8+1动态owner与全图HIA均未由本稿完成。本文不生成运行结果或把旧失败费用置零。

随稿 SELF_CHECK_V1.json 记录逐式纸面核对与未执行范围；它是作者自核，独立数学peer另存，不冒称独审或实际数值资格。

## 12. 已核文献定位

以下仅沿用项目已核的刊出身份作为研究背景；本文的具体算子、常数和有限状态证明在上文独立给出，不声称这些论文已证明该具体 NDU。

1. Merton, R. C. (1971), *Optimum consumption and portfolio rules in a continuous-time model*, Journal of Economic Theory 3(4), 373–413. [DOI:10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531(71)90038-X)。
2. Duffie, D. and Epstein, L. G. (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394. [作者公开论文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。
3. Bandini, E. (2019), SIAM Journal on Control and Optimization 57(6), 3767–3798. [DOI:10.1137/18M1171205](https://doi.org/10.1137/18M1171205)。一般PDMP/控制背景不替代本文对可预测边界和实际HCSN的额外条件。
