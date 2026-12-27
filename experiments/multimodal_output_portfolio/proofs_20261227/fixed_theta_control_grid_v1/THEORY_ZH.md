# 固定参数的连续 NDU 控制：动作网格与全域求解误差

## 0. 本稿证明什么

固定生成器、encoder、偏好与收费参数 \(\theta\)，只优化同一模型的可容许控制。给定一个满足下列条件的有界经典网格解 \(u_\delta\)，证明
\[
0\le V(t,x)-V_\delta(t,x)
\le L_H\delta\,\Phi_{\beta_0}(T-t),
\qquad
\Phi_b(h)=
\begin{cases}(1-e^{-bh})/b,&b>0,\\h,&b=0.\end{cases}
\tag{0.1}
\]
其中 \(V_\delta=u_\delta\) 需要实际可容许的网格最大化控制这一验证条件，不能仅由一个 PDE 文件或 Borel selector 得到。

若网格 Hamiltonian 估计有**全域一致**绝对误差 \(\eta\)，最大化残差不超过 \(\varepsilon\)，且产生的反馈可容许，则其真实策略价值 \(J_{\hat a}\) 满足
\[
0\le V-J_{\hat a}
\le (L_H\delta+2\eta+\varepsilon)\Phi_{\beta_0}(T-t).
\tag{0.2}
\]
下文分别证明“真实网格解上选近似动作”和“给定估计 Hamiltonian 的经典解”两种准确版本。第二种情形不能把 \(J_{\hat a}\) 换成近似 PDE 输出后仍断言左边非负。

这些是控制求解误差，不是神经网络权重训练的全局最优性，不是当前 F64 实验的收敛证明。没有新目标、模型、native、encoder、正常 START 或 Git 操作；末尾程序仅做声明范围内的整数/Fraction 检查。

## 1. 模型、信息与可容许性

承接已完成的 BSDE 稿，保持同一固定 Brownian 坐标系与风险定义。有限时域 \([t,T]\)，状态维 \(d\)、Brownian 维 \(m\)，动作 \(a\in A\subset\mathbb R^q\)，其中 A 非空紧集。给定动作过程后的前向状态与后向效用为
\[
dX_s=b(s,X_s,a_s)ds+\sigma(s,X_s,a_s)dW_s,
\]
\[
Y_s=g(X_T)+\int_s^T f(r,X_r,a_r,Y_r,Z_r)dr
-\int_s^TZ_r^\top dW_r,
\]
\[
f(t,x,a,y,z)=\ell(t,x,a)-\beta(t,x,a)y
-\kappa(t,x,a)y^3-\nu(t,x,a)\sum_{j=1}^{m}\tanh^2z_j.
\tag{1.1}
\]
多维项是分量和；不能替换为 \(\tanh^2\|z\|\)。噪声通道及 \(\sigma\) 的列坐标属于固定模型。

全部假设如下。

1. 使用从确定起点开始的 Brownian 增量自然完备滤过。动作渐进可测，不预知未来创新、隐藏目标或终值。b、\(\sigma\) 联合 Borel、对 \((x,a)\) 连续、统一有界、对 x 统一 Lipschitz；每个给定可容许动作过程的状态有唯一强解。
2. \(|g|\le M\)、\(|\ell|\le L_\ell^0\)。\(\beta,\kappa,\nu\) 是固定外生系数函数，联合 Borel、对 \((x,a)\) 连续且有界，满足 \(\beta\ge\beta_0\ge0\)、\(\kappa,\nu\ge0\)。除 (1.1) 明写项之外，它们不依赖待解 Y/Z。前稿的截断、确定性障碍与比较给唯一 \(S^\infty\times H^2\) 解。
3. 比较的是同一终值、同一费用位置、同一可见信息和参数 \(\theta\)。运行费已经在 \(\ell\) 中；入口等一次性费用若另扣，必须在所有被比较策略中按同一合同处理。为网格求解或观察新增的实际费用不能被忽略。
4. \(\mathcal A_t\) 是所声明信息下全部可容许控制，\(V=\sup_{a\in\mathcal A_t}Y_t^a\)。有限网格控制类 \(\mathcal A_t^\delta\subseteq\mathcal A_t\)，\(V_\delta=\sup_{a\in\mathcal A_t^\delta}Y_t^a\)。如果使用共享有限参数 actor 限制策略类，应另证其可表达本文选择的控制；本文不把逐状态自由动作优化冒充固定神经 actor 的优化。
5. 给定 \(u_\delta\in C^{1,2}\)，且函数、时间导数、空间梯度与 Hessian 一致有界，连续达到相同终值 g。也可在 \(T\) 前经典并有相同统一界，通过 \(T-\epsilon\) 极限处理。本稿不证明该经典解存在；一般硬 codec 终值不自动满足此条件。

如果可见滤过小于完整状态滤过，所有选择的反馈还须在可见信息下可实施，或先证明所用状态是充分滤波状态。否则完整状态问题只是信息放宽，不能把其等号直接移给现实 controller。

## 2. Hamiltonian、动作覆盖与显式 Lipschitz 条件

对固定 jet \((r,p,Q)\) 定义
\[
H(t,x,a;r,p,Q)=b(t,x,a)\cdot p
+\tfrac12\operatorname{tr}[\sigma\sigma^\top(t,x,a)Q]
+\ell-\beta r-\kappa r^3
-\nu\mathcal R(\sigma^\top p),
\quad\mathcal R(z)=\sum_j\tanh^2z_j.
\tag{2.1}
\]
写 \(H_u(t,x,a)=H(t,x,a;u,D_xu,D_x^2u)\)。取有限 \(A_\delta\subset A\)，满足
\[
\forall a\in A\ \exists a_\delta\in A_\delta:
\|a-a_\delta\|_2\le\delta.
\tag{2.2}
\]
仅需沿当前给定经典函数的 jet 有统一界
\[
|H_u(t,x,a)-H_u(t,x,a')|
\le L_H\|a-a'\|_2
\quad\text{对所有 }(t,x),a,a'.
\tag{2.3}
\]
紧 A 和逐点连续本身不保证全时空统一 Lipschitz 常数；(2.3) 是单独前提。

一个可直接核查的充分条件为：\(|u|\le R\)、\(\|Du\|_2\le P\)、\(\|D^2u\|_F\le Q_0\)、\(\|\sigma\|_F\le S\)，各系数对动作的全域 Lipschitz 常数分别为 \(L_b,L_\sigma,L_\ell,L_\beta,L_\kappa,L_\nu\)，且 \(\nu\le\bar\nu\)。因为
\[
\|\nabla\mathcal R(z)\|_2\le D_m:=\frac{4\sqrt m}{3\sqrt3},
\quad0\le\mathcal R(z)\le m,
\]
以及
\(\|\sigma\sigma^\top-\sigma'\sigma'^\top\|_F
\le(\|\sigma\|_F+\|\sigma'\|_F)\|\sigma-\sigma'\|_F\)，可取
\[
L_H=L_bP+S L_\sigma Q_0+L_\ell
+R L_\beta+R^3L_\kappa+mL_\nu
+\bar\nu D_m L_\sigma P.
\tag{2.4}
\]
这要求固定模型的实际系数界；一次训练 MSE 或几个 FD 不提供这些统一常数。

**网格 Hamiltonian 缺陷。** 对任何给定 \((t,x)\)，任取 a 并用 (2.2) 找 \(a_\delta\)：
\[
H_u(a)\le H_u(a_\delta)+L_H\delta
\le\max_{b\in A_\delta}H_u(b)+L_H\delta.
\]
取上确界，且 \(A_\delta\subset A\)，得
\[
0\le\sup_{a\in A}H_u(a)-\max_{b\in A_\delta}H_u(b)
\le L_H\delta.
\tag{2.5}
\]
不要求 H 对动作凹。

## 3. 从经典网格解到全局控制误差

假设
\[
\partial_tu_\delta+\max_{a\in A_\delta}H_{u_\delta}(t,x,a)=0,
\qquad u_\delta(T,x)=g(x).
\tag{3.1}
\]
并且存在可容许网格控制，沿其真实状态路径取得该最大值，或存在一族可容许控制的沿轨迹最大化残差一致趋零。经典 Itô/BSDE 验证于是给
\[
u_\delta=V_\delta\le V.
\tag{3.2}
\]
有限动作可按最小索引打破 tie，使选择 Borel；但 Borel 并不自动保证闭环 SDE 有解。这里沿用前稿的反馈可容许条件：闭环状态存在适应解，控制属于允许信息下的类。闭环系数有界且对状态一致 Lipschitz 是一个足够条件。没有证明该条件时，不能仅凭 (3.1) 断言 (3.2)。

下面证明上界，不假设连续动作 HJB 已有经典解。令
\[
R_\delta(t,x)=\partial_tu_\delta+\sup_AH_{u_\delta},
\quad0\le R_\delta\le c:=L_H\delta.
\tag{3.3}
\]
driver 的 y 耗散给出关键平移关系。对 \(e\ge0\)，任意实数 r，
\[
f(r+e,z)-f(r,z)
=-\beta e-\kappa e(3r^2+3re+e^2)
\le-\beta_0e,
\tag{3.4}
\]
因为 \(3r^2+3re+e^2=3(r+e/2)^2+e^2/4\ge0\)。因此即使 \(u_\delta\) 为负也成立，不能只用“正值上的 cubic 单调”代替。

取确定性时间障碍
\[
e(t)=c\Phi_{\beta_0}(T-t),\qquad
e(T)=0,\quad e'(t)=\beta_0e(t)-c.
\tag{3.5}
\]
\(w=u_\delta+e\) 的空间导数与 \(u_\delta\) 相同，故 z 也相同。由 (3.3)–(3.5)，
\[
\partial_tw+\sup_AH_w
\le R_\delta+e'-\beta_0e\le0.
\tag{3.6}
\]
对任意可容许 a 沿其状态应用 Itô，\(w(s,X_s)\) 的 BSDE driver 是原 f 加非负残差
\(-[w_t+H_w(a)]\)。终值仍为 g。使用有界解上的标量 BSDE 比较，得到 \(J_a\le w(t,x)\)。取所有 a 的上确界，结合 (3.2)：
\[
\boxed{0\le V-V_\delta\le L_H\delta\Phi_{\beta_0}(T-t).}
\tag{3.7}
\]
\(\beta_0=0\) 时即 \(L_H\delta(T-t)\)。若 \(\beta_0>0\)，还可用较松的
\(L_H\delta\min\{T-t,1/\beta_0\}\)。这来自真正 y 耗散，没有把 diffusion 或风险项误当折现率。

时变一致残差 \(c(s)\ge0\) 可用
\[
e(t)=\int_t^T e^{-\beta_0(s-t)}c(s)ds.
\tag{3.8}
\]
连续 c 给经典时间障碍；仅可测有界 c 时用绝对连续时间 Itô 或确定性积分 BSDE 障碍。此时仍不需要一般 DPP。

## 4. 加入全域估计误差与有限最大化残差

### 4.1 真实网格解上的近似动作选择

沿同一个 \(u_\delta\) 的 jet，对所有 \((t,x)\) 和每个网格动作 j 有
\[
|\widehat H_j-H_j|\le\eta,
\qquad
\max_j\widehat H_j-\widehat H_{\hat a}\le\varepsilon,
\quad\hat a\in A_\delta.
\tag{4.1}
\]
这是全域 uniform absolute error，不是均方误差。三步三角不等式给
\[
\max_jH_j
\le\max_j\widehat H_j+\eta
\le\widehat H_{\hat a}+\varepsilon+\eta
\le H_{\hat a}+2\eta+\varepsilon.
\tag{4.2}
\]
因此真实网格残差 \(r=\max_jH_j-H_{\hat a}\) 属于 \([0,d]\)，其中 \(d=2\eta+\varepsilon\)。两个 eta 分别来自最优动作估计与被选动作估计；一般不能减成一个。

要求 \(\hat a\) 产生可容许控制。令 \(e_d=d\Phi_{\beta_0}(T-t)\)、\(v_-=u_\delta-e_d\)。利用
\(H(r-e_d)-H(r)\ge\beta_0e_d\)，得到
\[
\partial_tv_-+H_{v_-}(\hat a)
\ge-r-e_d'+\beta_0e_d=-r+d\ge0.
\tag{4.3}
\]
故沿该同一控制，比较给 \(v_-\le J_{\hat a}\le u_\delta\)。再结合 (3.7)：
\[
\boxed{0\le V-J_{\hat a}
\le (L_H\delta+2\eta+\varepsilon)\Phi_{\beta_0}(T-t).}
\tag{4.4}
\]
策略的真实价值而非估计分数是左边的对象；本式也保留了该策略的全部固定成本。

### 4.2 给定的是估计 Hamiltonian 的经典解

设给定有界经典 \(\hat u\)，它满足
\[
\hat u_t+\max_j\widehat H_j(t,x;\hat u,D\hat u,D^2\hat u)=0,
\quad\hat u(T)=g,
\tag{4.5}
\]
并在这个**同一 jet**上满足动作 Lipschitz \(L_H\)、网格估计界 eta 及选择残差 epsilon。则
\[
\hat u_t+\sup_AH_{\hat u}\le L_H\delta+\eta,
\qquad
\hat u_t+H_{\hat u}(\hat a)\ge-\eta-\varepsilon.
\tag{4.6}
\]
对第一式加 \((L_H\delta+\eta)\Phi\) 作上障碍，对第二式减 \((\eta+\varepsilon)\Phi\) 作该可容许策略的下障碍，得到
\[
J_{\hat a}\ge\hat u-(\eta+\varepsilon)\Phi,
\qquad
V\le\hat u+(L_H\delta+\eta)\Phi.
\tag{4.7}
\]
所以真实策略仍满足 (4.4)。这个版本不需要把 \(\hat u\) 误称真实网格价值，但依然需要给定经典解、uniform 误差和可容许选择。

反之，**不能**一般写 \(0\le V-\hat u\)。取无动力学、g=0、真实 \(H=0\)、估计 \(\widehat H=\eta>0\)，则 \(\hat u=\eta(T-t)>V=0\)。若另有可容许的真实网格 argmax，可以通过下障碍得到
\[
-\eta\Phi\le V-\hat u\le(L_H\delta+\eta)\Phi,
\tag{4.8}
\]
但这是有符号的函数逼近界。若 (4.5) 也只近似满足，其 PDE residual 必须另外有全域界；不能悄悄包含在未定义的“优化误差”内。

### 4.3 为什么训练 MSE 不够

在概率 \(10^{-6}\) 的区域让误差为 100，其余为零，MSE 仅为 \(10^{-2}\)，但 sup 误差为 100。甚至可让该区域不在训练支持上，使训练 MSE 为零而全域误差任意大。控制器会改变访问分布，并选择各动作中被高估者。因此训练/验证 MSE、有限 FD、样本点精确匹配都不能独立提供 (4.1)。必须另证所有要求时空点与网格动作上的一致 bound，或明确只在一个已证明事件/可达域上声明条件结论。

## 5. simplex 整数网格：计数与覆盖的完整证明

对 q 个连续非负份额、总量为1，令
\[
\Delta_{q-1}=\{a\in\mathbb R^q:a_i\ge0,\ \sum_i a_i=1\},
\quad
G_{q,K}=\{n/K:n_i\in\mathbb Z_{\ge0},\ \sum_i n_i=K\}.
\tag{5.1}
\]
q=4 可表示四模态花满单位预算；四模态合计允许小于1时，用第5项表示未分配 slack，对应 q=5。这不是把随机 actor 概率自动解释成资源分配；实际 action→生成元与费用仍须定义。

**计数。** 将 K 个同类单位与 q−1 个分隔符排成长度 K+q−1 的串，分隔符位置与非负整数解一一对应。因此
\[
|G_{q,K}|=\binom{K+q-1}{q-1}.
\tag{5.2}
\]
特别地 q=4,K=16 为 \(\binom{19}{3}=969\)；q=5,K=16 为
\[
\boxed{\binom{20}{4}=4845.}
\tag{5.3}
\]
这只计动作候选数，不包含时间/状态网格、模型调用或持久化费用。

**floor 覆盖。** 给定任意 a，对前 q−1 项置 \(n_i=\lfloor Ka_i\rfloor\)，最后一项取 \(n_q=K-\sum_{i<q}n_i\)。由于前 q−1 项之和不大于1，\(n_q\ge0\)，故 \(n/K\in G_{q,K}\)。令
\(d_i=a_i-n_i/K\in[0,1/K)\)，则最后坐标误差为
\(n_q/K-a_q=\sum_{i<q}d_i\)。于是
\[
\|a-n/K\|_2^2
=\sum_{i<q}d_i^2+\left(\sum_{i<q}d_i\right)^2
\le\frac{(q-1)+(q-1)^2}{K^2}
=\frac{q(q-1)}{K^2}.
\tag{5.4}
\]
所以可取
\[
\boxed{\delta=\sqrt{q(q-1)}/K.}
\tag{5.5}
\]
当 q=5,K=16，\(\delta^2=5/64\)，也可用方便的有理上界 \(\delta\le9/32\)；q=4,K=16 可用 \(\delta\le7/32\)。对 q=5 的四个物理份额，丢掉 slack 坐标只会减小 Euclidean 误差。带不同单位/尺度的动作应在声明的加权范数下重新给 Lipschitz 与覆盖常数，不能沿用无量纲结果而不换算。

## 6. tanh 平方风险不保证凹；KKT 不是一般全局最优判据

看一维动作 \(a\in[0,1]\)、\(\sigma(a)=1+a\)、\(p=1,Q=0,r=0\)、b=ell=0、\(\nu>0\)。Hamiltonian 的动作项是
\[
H(a)=-\nu\tanh^2(1+a),
\quad
H''(a)=2\nu\operatorname{sech}^2(1+a)
\left[3\tanh^2(1+a)-1\right]>0.
\tag{6.1}
\]
严格性无需机器 tanh：指数正项展开给 \(e^2>1+2+2=5\)，所以
\(\tanh1=(e^2-1)/(e^2+1)>2/3>1/\sqrt3\)；tanh 单调。故 (6.1) 在整个动作区间严格凸，已经排除一般凹性保证。这个 jet 可来自有界光滑测试函数 \(u(x)=\tanh x\) 在 x=0 的值/梯度/Hessian，不需要假设一个无界线性 value。

进一步，允许有界线性运行项 \(\ell(a)=ca\)，其中
\(c=2\nu\tanh(3/2)\operatorname{sech}^2(3/2)\)。则 a*=1/2 满足一阶 KKT 驻点条件，而二阶导仍正，是严格局部最小点。因而仅报告 KKT/一阶驻点不能提供全局最大化误差 epsilon。这里没有质疑 KKT 在另已证明凹性和可行集条件下的充分性；只是该 driver 结构本身不提供那些条件。

## 7. 硬预算、策略拼接与离散时间的边界

对状态/剩余预算相关的可行集 \(A(t,x,B)\)，需要逐点证明
\[
A_\delta(t,x,B)\subseteq A(t,x,B),\qquad
\sup_{a\in A(t,x,B)}\operatorname{dist}(a,A_\delta(t,x,B))\le\delta,
\tag{7.1}
\]
还要保证选择可测和闭环预算状态可行。简单取 \(G_{q,K}\cap A(t,x,B)\) 不自动覆盖：可行集若是含某个非有理坐标的单点，与所有此整数网格的交都为空。把余数塞进最后一个物理模态可能违反该模态容量；使用 slack 可保持一个总量约束，但不能代替其他 state/viability 条件的证明。

本文用每个已给定控制的 BSDE 比较和经典函数验证，没有声称一般 DPP。如果另用逐状态最大化或 Bellman 拼接去构造实现，控制类必须允许依可见历史拼接，且保持预算、信息、参数共享约束。有限参数共享 actor 或预先固定统一动作类未必包含这样的任意拼接，不能据此宣称权重全局最优。

若要与原 h-scaled C0 的时间离散结果合并，只能在其全域单调步长、统一光滑导数和一致截断误差等额外条件下写
\[
|U_{h,\delta}-V|\le C_\delta h+L_H\delta\Phi_{\beta_0}(T-t)
\tag{7.2}
\]
（再按实际策略误差加入相应项）。联合 \(h,\delta\to0\) 还需 \(C_\delta\)、\(L_H\) 的统一控制；有限动作 max 可能破坏光滑性，因此不能默认这些常数与 delta 无关。原文的一维两点时间方案也不是未加证明的多维空间离散方案。

动作 max 与当前实验中的固定随机 policy action CE 是不同算子。把 CE 的概率 simplex 取网格，不会自动得到四模态连续资源生成元。硬 codec、经典解存在、一般粘性比较、部分可观测状态充分性、实际 IEEE 全图误差和新模态训练正净收益，都仍需各自的证据。

## 8. 可复核范围与承接来源

本稿为上述固定条件下的原创推导，没有新增外源搜索。概率适定性/比较与反馈条件承接：

- `repo_audit_continuous_ndu_bsde_verification_v1/THEORY_ZH.md`，16,363 B，SHA256 `8e743fb18f95dc1768ddbc9480bdfa8b6adaa5049134de2568ed0fd879312400`。
- 其 `MATHEMATICAL_CONTRACT.json`，4,451 B，SHA256 `e1c70cda74460339a466fba0bb208b2144c6143540576726ed3939312bc947a0`。
- `root_ndu_time_scaling_v1/TIME_SCALING_AND_MONOTONICITY_ZH.md`，7,183 B，SHA256 `d3329c12e4a971596c9d502e5fffec4e037d31cb2a1f9c4f078826eb33a4a58a`。

这些原稿未修改；此前已读的原始研究 URLs 只按原 reference 文件保留，不声称本轮重新检索。`exact_checks.py` 用标准库整数与 Fraction 检查有限网格计数、floor 误差恒等式、2eta+epsilon 的有限代数实例及声明的有理范围；它不代替对全部实数点的证明，不调用 exp/log/tanh、模型、native、目标或训练。
