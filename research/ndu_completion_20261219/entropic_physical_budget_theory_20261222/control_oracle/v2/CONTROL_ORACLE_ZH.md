# 可线性化 NDU 的增广控制 oracle：物理费用、归一化与可验证界

## 1. 问题、信息与解域

本稿承接固定变换的 Brownian BSDE 子类，推导一个可实现的控制 oracle 合同。它不是一般 NDU、连续全策略最优化或神经网络权重全局最优的完成声明。下文先取固定、递减的 \(C^2\) 变换 \(\phi:I\to J\)，\(\phi'\ne0\)。对递增变换，可先改用 \(-\phi\)，相应截距 \(\beta\) 改为 \(-\beta\)、\(\alpha\) 不变；不能仍按未改变的目标做最小化。

原生成元须已经在指定域证明为
\[
f(t,h,y,z,a)=\frac{\alpha(t,h,a)\phi(y)+\beta(t,h,a)}{\phi'(y)}
+\frac{\phi''(y)}{2\phi'(y)}\|z\|^2.
\]
固定策略下的线性化、条件期望表示及逆变换范围，以既有修订稿为前提。本稿不重新假设它们对任意生成元成立。

固定一个 epoch 的物理概率 \(P\)、过滤和合法行动规则。令 \(S\) 是包含全部必要、实际可观察信息的充分状态；无法证明有限维 Markov 性时，以下 \(s\) 应换成完整合法历史 \(h\)。先考虑
\[
dS_t=\mu(t,S_t,a_t)dt+\sigma(t,S_t,a_t)dB_t,\qquad
dD_t=\alpha(t,S_t,a_t)D_tdt,\quad D_t>0.
\tag{1}
\]
物理成本为 \(m\) 维可加量
\[
C_{t:T}=\int_t^T c(u,S_u,a_u)du+c_T(S_T).
\]
非可加成本、剩余许可或路径依赖必须先纳入充分状态，不能把缺失变量留给一个形式上的 Markov HJB。

对一个控制段内固定的 \(\lambda\in\mathbb R_+^m\)，定义
\[
W(t,s,d;\lambda)=\inf_{\pi\in\mathcal A_{t,s}}
E^\pi_{t,s,d}\!\left[
D_T\phi(g(S_T))+\int_t^T D_u\beta(u,S_u,a_u)du
+\lambda^\top C_{t:T}\right].
\tag{2}
\]
这里 \(E_{t,s,d}\) 是在已给初始信息下的条件问题，绝非未经限定的无条件根值；根处规范化取 \(D_0=1\)。初始输入尚未揭示时，必须保留其真实 chance 节点、揭示时刻及共同总预算。

本文各项结论分别使用下列条件：

- 控制可预测、非预见，只使用实际信息；允许按观察历史拼接合法后继政策，并有条件可测的 \(\varepsilon\)-最优选择。固定共享参数政策类一般不满足这种拼接闭包。
- 受控状态方程在所用政策类中有适定解；\(\int|\alpha|dt<\infty\) 几乎处处，使有限变差 \(D=d\exp(\int\alpha)\) 为有限正数。目标绝对可积，且所讨论的最小值有限。
- 用条件期望或验证定理时，相关随机积分是真鞅，或局部化后有足以交换极限和期望的一致可积界。仅“局部鞅”不足以删去其期望。
- 所有用作真实效用候选的政策须保持原线性 BSDE 解在 \(J=\phi(I)\)，并满足逆变换后的原解类。带价格的 \(W\) 本身不必在 \(J\)，不得对它直接取逆作为效用。
- 政策类及行动菜单不能暗含未知未来、隐藏 \(D\) 或未公布的抽签信息。若为方便求下界而扩大到一个非法或未证逆域的控制类，只能明确标为 oracle 松弛，不能把所得政策当可行候选。

若逆域许可或其他全程约束不在充分状态中，原合法类可能不满足拼接，DPP 就是待证明的条件，而不是可由线性化自动得到的事实。\(D\) 取无量纲时，\(\alpha\) 的单位为时间倒数，\(\beta\) 为变换值/时间，\(\lambda_i\) 为变换值/第 \(i\) 种物理成本；后续归一化不改变物理费用的单位。

## 2. 增广状态 DPP 与有限变差 HJB

在上述条件下，对合法停止时刻 \(t\le\tau\le T\)，
\[
W(t,s,d;\lambda)=\inf_\pi E^\pi_{t,s,d}
\left[\int_t^\tau(D_u\beta_u+\lambda^\top c_u)du
+W(\tau,S_\tau,D_\tau;\lambda)\right].
\tag{3}
\]
一方向：任意完整政策的条件后继费用不小于相同信息下的后继下确界，取期望再取下确界。反方向：先固定前段政策，再按 \((\tau,S_\tau,D_\tau)\) 可测地拼接 \(\varepsilon\)-最优后继，最后令 \(\varepsilon\downarrow0\)。这也说明为何共享参数限制或隐藏状态可能破坏等式。

令
\[
\mathcal L_S^a v=\mu^a\cdot v_s+
\tfrac12\operatorname{tr}(\sigma^a(\sigma^a)^\top v_{ss}).
\]
点态 HJB 还需要短时局部生成元一致性，不能仅从值函数光滑、适定、可积和政策拼接推出。在下面的相应一致性成立时，短时 DPP 给出
\[
0=W_t+\inf_{a\in A(t,s)}
\{\mathcal L_S^a W+\alpha^a d W_d+d\beta^a+\lambda^\top c^a\},
\quad
W(T,s,d;\lambda)=d\phi(g(s))+\lambda^\top c_T(s).
\tag{4}
\]
时间导数与空间导数是在固定参数 \(\lambda\) 下求的。终端物理成本没有被 \(d\) 乘上。

原 v1 的光滑性推论有反例。唯一动作、\(S\) 常量、\(\alpha=c=c_T=0\)、\(D=d\)、\(\phi(y)=1/y\)、\(g=1\)，而 \(\beta(t)=1_{\{t=t_*\}}\)、\(t_*\in(0,T)\)。时间积分恒为0，故值函数 \(W=d\) 光滑、逆域合法；但 \(t_*\) 处(4)左侧为 \(d>0\)。仅改变系数在一个零测集上的取值就可改变形式上的点态 HJB，不能把积分表示自动提升为逐点等式。

精确的一致性条件可表述如下。令 \(x=(s,d)\)、\(r^a=d\beta^a+\lambda^\top c^a\)、\(\mathcal L_X^a=\mathcal L_S^a+\alpha^a d\partial_d\)，并对短时合法控制定义
\[
\mathcal T_hv(t,x)=\inf_{\pi_{[t,t+h]}}
E^\pi_{t,x}\!\left[\int_t^{t+h}r^{a_u}(u,X_u)du+v(t+h,X_{t+h})\right].
\]
在所讨论的 \(t<T,x\) 处，需要
\[
\lim_{h\downarrow0}\frac{\mathcal T_hv(t,x)-v(t,x)}h
=v_t(t,x)+\inf_{a\in A(t,s)}
\{\mathcal L_X^av(t,x)+r^a(t,x)\}
\tag{4a}
\]
至少对 \(v=W\) 成立。此时(3)给 \(\mathcal T_hW=W\)，立即推出(4)。这明确列出所需的 inf/短时极限一致性，没有把它藏在“有经典导数”中。

一个可逐项验证的充分子类是：固定有限动作集 \(A\)，所有短时可预测 \(A\)-值控制及每个常值控制都合法；\(\mu,\sigma,\alpha,\beta,c\) 在短时条带上对时间/状态有一致连续性和统一界；\(v_t,v_x,v_{xx}\) 在初始 \(d\) 的可达正 \(D\) 条带及全部 \(s\) 上有界且一致连续，并满足 Itô 期望公式。仍假设原状态方程适定。这里 \(x\) 是(1)的有限维充分 Markov 状态；历史版 DPP 不能只换一个变量名就获得普通偏导 HJB。有限变差 \(D\) 在短时条带中由有界 \(\alpha\) 确定地夹在 \(d e^{-\bar\alpha h_0}\) 与 \(d e^{\bar\alpha h_0}\) 之间。

证明：有界漂移、扩散和 Itô 等距给出，均匀于所有短时控制和 \(0\le u\le h\)，
\(E|X_{t+u}-x|^2\le C(h+h^2)\)。
令 \(F^a=v_t+\mathcal L_X^av+r^a\)。有限 \(A\) 和上述条件使全部 \(F^a\) 共同有界且一致连续；先按 \(|X_{t+u}-x|\le\epsilon\) 与其补集分开，再用该二阶矩界，得到
\[
\sup_\pi\left|E^\pi\int_t^{t+h}
[F^{a_u}(u,X_u)-F^{a_u}(t,x)]du\right|=o(h).
\tag{4b}
\]
这个 \(o(h)\) 对控制统一。于是任意控制的期望增量至少为
\(h\min_{a\in A}F^a(t,x)+o(h)\)；选取达到这个有限最小值的合法常值控制，给出相反上界。两边夹逼恰证(4a)，所以不需要未经证明地交换 inf 与极限。

更一般的状态依赖菜单、非紧动作集或只有可测系数的模型，必须另证相应(4a)；此有限子类的证明不覆盖它们。若只得到时间几乎处处的关系，就只能声明该范围，不能沿用逐点等式。下面的条件验证定理和第6节单侧残差证明是直接从所假定的微分不等式积分，不依赖原 v1 的错误光滑性推论。

验证方向可直接证明：若光滑 \(v\) 满足终端条件及(4)，则对每个合法 \(a\)，
\(v_t+\mathcal L_{S,D}^a v+D\beta+\lambda^\top c\ge0\)。
积分并使用真鞅条件，得到 \(v\le J^\pi\) 对所有政策成立。若存在合法可测选择使等号沿轨道成立，则其费用等于 \(v\)，故 \(v=W\)。没有光滑性或选择器时，本稿不自行宣称经典解存在；黏性解的 DPP、比较和状态边界需另立条件。

## 3. 联合齐次性和归一化 PDE

对固定的同一合法控制，写 \(D_u=dQ_u\)、\(Q_t=1\)。其目标是
\[
d\,E^\pi[Q_T\phi(g)+\int_t^TQ_u\beta_u du]
+\lambda^\top E^\pi[C].
\]
若比较不同 \(d,\lambda\) 时采用同一适应控制类，或反馈类对 \(D\) 的常数缩放有双射，则取下确界给出
\[
W(t,s,d;\lambda)=d\,w(t,s,\xi),\qquad
\xi=\lambda/d,\qquad w(t,s,\xi)=W(t,s,1;\xi).
\tag{5}
\]
例如原菜单依赖绝对 \(D\) 的阈值、状态核依赖绝对 \(D\)，或一个固定参数反馈网络不能重参数化时，不可直接使用该齐次性。公式(5)是联合缩放 \((d,\lambda)\) 的结论，不是说固定 \(\lambda\) 下 \(W\) 对 \(d\) 线性。

在光滑处，链式法则给出
\[
W_t=dw_t,\quad W_s=dw_s,\quad W_{ss}=dw_{ss},
\qquad W_d=w-\xi^\top w_\xi.
\]
代入(4)并除以正数 \(d\)，得到
\[
0=w_t+\inf_a\left\{
\mathcal L_S^a w+\alpha^a(w-\xi^\top w_\xi)
+\beta^a+\xi^\top c^a\right\},
\qquad
w(T,s,\xi)=\phi(g(s))+\xi^\top c_T(s).
\tag{6}
\]
物理价格为 \(\xi^\top c\)，不是 \(\alpha\xi^\top c\) 或 \(q\xi^\top c\)。同一内层问题的 \(\lambda\) 不变，但
\(d\xi_t=-\alpha_t\xi_tdt\)。
因此 \(-\alpha\xi^\top w_\xi\) 正是价格状态的输运项；不能把 \(\xi\) 当可独立重新优化的控制。

符号对照：常数 \(\alpha=a\)、\(\beta=c=0\)、\(\phi(g)=1,c_T=1\) 时，
\(W=d e^{a(T-t)}+\lambda\)，
\(w=e^{a(T-t)}+\xi\)。
它满足(6)；删掉 \(-a\xi w_\xi\) 会留下非零的 \(a\xi\)，是确定错误。

对固定 \(t,s\)，\(w\) 是一族关于 \(\xi\) 的仿射函数的下包络，故为凹函数，但一般不可微。这个结论由“每列目标仿射、取下确界”直接得到，不赋予 HJB 额外光滑性。零价格分量在动力学下保持为零，边界导数应按相应域处理。

## 4. 离散 \(q>0\) 的正确递推

给定有限时域 \(k=0,\ldots,H\)，在选择动作后，由同一个物理联合核产生
\((h',q,\zeta,c)\)，其中 \(q>0\)，且下一状态 \(d'=dq\)。\(q,\zeta,c,h'\) 可以相关；不得拆成独立边缘期望。增广 Bellman 算子为
\[
W_k(h,d;\lambda)=\inf_a E\left[
d\zeta+\lambda^\top c+W_{k+1}(h',dq;\lambda)\mid h,a\right],
\quad
W_H(h,d;\lambda)=d\phi(g(h))+\lambda^\top c_T(h).
\tag{7}
\]
在同样的缩放条件下，恰有
\[
w_k(h,\xi)=\inf_a E\left[
\zeta+\xi^\top c+q\,w_{k+1}(h',\xi/q)\mid h,a\right].
\tag{8}
\]
证明是把(5)代入(7)，注意 \(\lambda/(dq)=\xi/q\)，然后除以 \(d\)；无近似、无换测度。

若从连续问题精确分块，所需联合变量是
\(q=D_{t_{k+1}}/D_{t_k}\)、
\(\zeta=\int_{t_k}^{t_{k+1}}(D_u/D_{t_k})\beta_u du\)、
\(c=\int_{t_k}^{t_{k+1}}c_u du\)。
阶段“动作”须表示该段全部允许的适应控制，才可能保持原控制类。改为步内常值动作、Euler 核或有限动作网格后，只是相应离散/受限类的递推；连续模型误差需另证。

费用反例：一段内 \(d=\lambda=1,q=2,\zeta=0,c=1\)，终端 \(\phi(g)=1,c_T=0\)。正确目标是 \(1+2=3\)；把物理费用也放进 \(q\) 的乘数会得到 \(2(1+1)=4\)。

信息反例：某阶段 \(D\in\{1,4\}\) 各半但未被控制器观察；行动 A 的后续目标为 \(D\)，B 为 \(D/2+1\)。合法共同选择的最小期望是 \(9/4\)；先看隐藏的 \(D\) 再选 A/B 会得到 \(2\)。若 \(q\) 或累计因子不可观察，不能在(8)中偷偷按实际 \(\xi\) 分支；须用正确的信念状态或保持共同行动约束。

## 5. 全状态、全行动残差给出内层下界

记(7)的算子为 \(T_k\)，真实值为 \(W_k\)。若在完整合法可达域内有统一有限界
\[
|\widehat W_H-G_H|\le\varepsilon_H,\qquad
|\widehat W_k-T_k\widehat W_{k+1}|\le\varepsilon_k,
\tag{9}
\]
其中 \(G_H=d\phi(g)+\lambda^\top c_T\)，则
\[
|\widehat W_0-W_0|\le\sum_{k=0}^H\varepsilon_k,\qquad
\ell(\lambda)=\widehat W_0-\sum_{k=0}^H\varepsilon_k\le W_0.
\tag{10}
\]
证明：在统一范数下，物理条件期望与取下确界使 \(T_k\) 为 1-Lipschitz；阶段成本相减后消失。逐层三角不等式后退归纳即可。这里 \(q\) 已进入下一增广状态，不是乘在整个 \(W\) 算子外面的折现系数。

只求下界时，可用更弱的单侧门：
\(\widehat W_H\le G_H+\varepsilon_H\)，且对每个合法动作
\[
\widehat W_k(h,d)\le
E[d\zeta+\lambda^\top c+\widehat W_{k+1}(h',dq)\mid h,a]
+\varepsilon_k.
\tag{11}
\]
沿任意合法政策取条件期望并相加，得到同一(10)。仅在一个候选动作上成立，不能替代“所有动作”；动作最小化的未证误差也不能遗漏。

若用归一化近似 \(\widehat W=d\widehat w\)，同状态上严格有
\[
\widehat W-T^W\widehat W
=d\,(\widehat w-T^w\widehat w).
\tag{12}
\]
因此归一化残差界 \(\delta_k(h,\lambda/d)\) 必须转换为
\(\varepsilon_k\ge\sup_{\mathrm{reachable}}d\,\delta_k(h,\lambda/d)\)。
有限变差情形若已证明所有合法控制均满足 \(|\alpha|\le A\)，则 \(D_t\le d_0e^{A(t-t_0)}\) 可用。采样轨道的最大 \(D\) 不是这个全域界。

最小反例：单步 \(q=2\)，终端归一化真值为1，取 \(\widehat w_H=2,\widehat w_0=4\)。初始增广真值为2，归一化终端误差为1，但若直接扣1得到下界3，就超过真值；实际终端 \(D=2\)，应扣2。

样本残差、部分行动库、有限网格或未涵盖全部后继的检查不能作全策略下界。若使用放大的策略类，其有效 oracle 下界仍可作为原类的较弱下界；缩小类的内层最小值则通常是上界，方向相反。任何覆盖、可积、残差或求解未完成，应保留未决，不能以已有候选值替代证书。

## 6. 连续残差的对应界及其额外条件

令 \(v(t,s,d)\) 足够光滑并满足验证所需可积性。若对全可达状态和每一合法动作
\[
v_t+\mathcal L_{S,D}^a v+d\beta^a+\lambda^\top c^a\ge-\epsilon(t,s,d,a),
\qquad
v(T,s,d)\le G_T(s,d)+\epsilon_T(s,d),
\tag{13}
\]
其中误差非负，则 Itô 公式沿任意政策给出
\[
v(t,s,d)\le J^\pi(t,s,d;\lambda)
+E^\pi\!\left[\epsilon_T+\int_t^T\epsilon_u du\right].
\tag{14}
\]
如果右侧误差对全部合法政策有已证有限上界 \(B_\epsilon\)，
\(\ell=v(t,s,d)-B_\epsilon\) 就是内层下界。确定的全域界
\(\epsilon_u\le\bar\epsilon(u),\epsilon_T\le\bar\epsilon_T\)
给出 \(B_\epsilon=\bar\epsilon_T+\int_t^T\bar\epsilon(u)du\)。

证明：由(13)得终端值加运行费用不小于初始 \(v\) 减误差积分，再用终端单侧界；真鞅项期望为零。域截断的出口、状态边界和终端误差也须有相应界，不能在离开数值网格时无声删除轨道。

这不是从离散样本自动继承的 PDE 误差结论。带随机 \(D\) 时即使噪声系数有界，\(D\) 的支持也可能无确定有限上界；需要全策略可积误差包络，而不是按样本最大值给证书。

## 7. 可行 master、全策略 oracle 与一般逆函数间隙

在固定初始信息、\(D_0=1\) 下，令每个合法政策的无价格列为
\[
u_\pi=E^\pi[D_T\phi(g)+\int_0^TD\beta\,dt],
\qquad c_\pi=E^\pi[C].
\]
根抽签独立于未来环境，在允许时刻揭示，且根采用同一 \(\phi\) 的 chance 聚合器时，混合 \(x\) 的值与成本是 \(\sum x_\pi u_\pi,\sum x_\pi c_\pi\)。非线性混合选择开销须单独建模；不能为了保住 LP 把它删掉。

若有全合法策略 oracle 下界
\(\ell(\lambda)\le\inf_\pi(u_\pi+\lambda^\top c_\pi)\)，则
\[
L=\ell(\lambda)-\lambda^\top b\le u^\star.
\tag{15}
\]
证明：对任意物理可行混合，oracle 下界不大于混合的带价格值；减去 \(\lambda^\top b\)，再用 \(\lambda\ge0,\sum xc_\pi\le b\)。这里只用弱对偶，不要求连续全策略强对偶或最优乘子存在。

有限列 master 给出真实可行混合时，若采用向外的成本上界保证可行、采用变换值上界求和得到 \(U_{\rm bd}\)，就有
\[
L\le u^\star\le u_{\rm cand}\le U_{\rm bd}.
\]
部分列库自己的对偶只认证该库，不能冒充全策略的(15)。若所有列均精确且库完整，相应有限 LP 强对偶才适用；区间保守 master 是另一个明确的保守问题。

设 \([L,U_{\rm bd}]\subset J\)，\(\psi=\phi^{-1}\) 递减。则
\[
0\le Y^\star-Y_{\rm cand}
\le\psi(L)-\psi(U_{\rm bd}).
\tag{16}
\]
即使最优政策未取得，区间内部的下确界与 \(\psi\) 的连续性也给相应效用上确界。具体界为：

- \(\phi(y)=1/y\)：\(1/L-1/U_{\rm bd}\)，必须 \(L>0\)。
- \(\phi(y)=e^{-\eta y}\)：\(\log(U_{\rm bd}/L)/\eta\)，必须 \(L>0\)。
- \(\phi(y)=-\log y\)：\(e^{-L}-e^{-U_{\rm bd}}\)，不要求正的变换值。

一般逆函数、幂或指数须按实际单调方向向外计算。若 \(L>U_{\rm bd}\)、端点不在 \(J\)，或候选逆变换过程未获合法性证据，就不能截断数字后宣布效用间隙通过。

## 8. 若 \(D\) 本身含 Brownian 噪声

这是区别于(1)的新模型，不能直接沿用有限变差 PDE。设共同噪声维数相同，
\[
dD=D\alpha\,dt+D\theta^\top dB,\qquad
D=d\exp\!\left(\int(\alpha-\tfrac12\|\theta\|^2)dt+\int\theta^\top dB\right)>0,
\tag{17}
\]
并保持目标(2)、缩放政策类及所需存在/可积条件。增广生成元在(4)之外增加
\[
\tfrac12d^2\|\theta\|^2W_{dd}
+d(\sigma\theta)\cdot W_{sd}.
\tag{18}
\]
第二项来自同一 Brownian 驱动的交叉变差，不是独立噪声的两个边缘生成元之和。

由(5)直接求导，
\[
W_{dd}=\frac1d\,\xi^\top w_{\xi\xi}\xi,\qquad
W_{sd}=w_s-w_{s\xi}\xi.
\]
所以归一化 PDE 是
\[
0=w_t+\inf_a\left\{
\mathcal L_S^a w+\alpha(w-\xi^\top w_\xi)+\beta+\xi^\top c
+\tfrac12\|\theta\|^2\xi^\top w_{\xi\xi}\xi
+(\sigma\theta)\cdot(w_s-w_{s\xi}\xi)\right\}.
\tag{19}
\]
终端条件仍为(6)。所有系数均在同一当前状态/动作取值。

作为值函数的逐点 HJB，(19)仍须对这一带共同噪声的增广扩散另证第2节的短时一致性；有限变差子类的充分条件不能未经检查地移用。这里的生成元与归一化代数并不凭 \(C^2\) 自动证明值函数满足逐点方程。

独立校验：对固定 \(\lambda\)，Itô 公式给
\(d\xi=(-\alpha+\|\theta\|^2)\xi dt-\xi\theta^\top dB\)。
在乘积 \(D w(S,\xi)\) 中，交叉项的一阶 \(\xi\) 部分为
\(-D\|\theta\|^2\xi^\top w_\xi dt\)，恰好抵消 \(\xi\) 漂移的额外部分，留下(19)。不能再额外添加一遍 \(\|\theta\|^2\xi^\top w_\xi\)。

测试函数 \(W(s,d)=sd\) 的 \(W_{sd}=1\)，明确产生 \(d\sigma\theta\)；删掉交叉项即便在这个线性测试上也不对。若两噪声独立，交叉项消失，但 \(W_{dd}\) 项仍保留。上述导数证明要求对应域内的 \(C^2\) 正则性；不据此保证受控值函数光滑。

若 \(\lambda\) 在段内变动、系数依赖绝对 \(D\)、存在额外隐藏噪声或跳变，需重推。尤其本段不是把原 Brownian BSDE 的有限变差积分因子任意替换成(17)后的自动等价声明。跳变需要联合非局部生成元，本稿未闭合该扩展。

## 9. 最薄的可实现接口

以下是数据和数学职责划分，不新增 owner、运行器或已执行资格。

| 接口 | 必要输入 | 必须输出及边界 |
|---|---|---|
| Epoch | 固定 \(\phi,I,J,\alpha,\beta\)、物理核、状态信息、动作许可、成本单位、根揭示合同 | 共同身份；变更后受影响列与误差证书失效 |
| ColumnEvaluation | 一个完整合法政策和初始分布 | 无价格 \(u_\pi\)、物理 \(c_\pi\) 的完整值或向外区间，逆域/信息/完整性事实 |
| InnerOracle | epoch、固定 \(\lambda\)、完整合法控制类 | 可行候选与独立的 \(\ell(\lambda)\)；没有全域证书时只报候选，不报全策略 lower |
| MasterMixture | 当前合法列及预算 \(b\) | 可行权重、成本上包、\(U_{\rm bd}\)；只认证所用列库 |
| CertificateStop | 同 epoch 的 \(L,U_{\rm bd},J\) | 变换间隙与实际逆函数间隙；未闭合条件保持未决 |
| OuterTraining | 明确的 epoch 更新规则 | 新核/权重/变换后重新计算受影响列，不能继承旧全策略证书 |

有限、完整、有限支持的离散树可按(7)或(8)后退枚举全部合法动作。若输入和 \(\phi\) 值均为有理数，先用精确有理数保存分支质量、成本和 \(\xi\) 键；不能经浮点键合并不同价格状态。无后继信息的动作在 chance 节点之前选；平局可以保留任意合法最优行动，不虚构唯一性。

实际数据流可依次为：固定 epoch 和预算；求当前有限 master；给内层 oracle 一个固定价格；完整评估新合法政策并加入列；计算可行上界与全策略下界；仅在逆域和指定 gap 合同都通过时停止。没有有效下界时，这仍是改进候选的程序，不是全局最优算法。对于连续状态，要另外实现能证明(13)的残差/边界包络，不能把上述有限枚举接口当作已经存在的连续求解器。

每次记录访问的完整节点/动作/联合支持、算术或区间操作、源与输入身份、实际费用及失败位置；不能把未来尚未发生的评估计成已经取得的证据。至少分开三类费用：部署政策本身的物理 \(C\)，训练/候选评估成本，oracle/master 的求解成本。若某种部署选择开销确实属于政策执行，应在相应根边界或列中计一次；其余研究费用不擅自塞进或删出原预算。

同一次 inner oracle 的 \(\lambda\) 固定，归一化的 \(\xi\) 由当前已知 \(D\) 决定；外层只能在完成该次结果后另选价格。更新 encoder、generator、联合核或 \(\phi\) 会改变列的含义，旧数值不能仅因参数名未变而复用。固定物理核下的 policy-score 公式也不能替代这些直接依赖项或证明共享权重的全局最优。

## 10. 完整性与已有来源

本稿数学推导的初始信息、固定变换和逆域合同绑定：
/home/qian-qi/.cache/ndu-general-ndu-bsde-linearization-282018167c22-v1/review_v2/GENERAL_BSDE_LINEARIZATION_ZH.md；
19,114 B，SHA256 32227e0d40037d64a6c7475acc388e09f49a0f879b670648f0ef8e5437fc6495。

冻结 CRRA 参考源码仅作为既有接口背景，保持不改：
/home/qian-qi/.cache/ndu-crra-physical-budget-reference-282018167c22-v1/SOURCE_MANIFEST.json；
1,822 B，SHA256 8d698985ec61dac91b0eec68ab0852eee1465bd1631995b58df4b04fcef6ca5e。
其单预算、有限有理列实现不是本稿多成本连续 oracle 的现成完成证据，也未在本次执行。

共同噪声归一化的导数与交叉项另获理论代理纯符号窄核；该反馈只核上述代数与固定 \(\lambda\)、\(D>0\)、正则性条件，未读本正文，不计为全文独审。

本稿及本次修订仅涉及来源读取、数学推导和 create-only 文稿、patch、范围记录及清单保存；没有 H 进程、AST、import、LP、模型、BSDE/PDE、SMT、Native、安装或 Git 操作。原 review_v1、冻结 CRRA 源、旧证明、执行结果和公共准入门均保持不改。
