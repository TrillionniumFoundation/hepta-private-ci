# 固定 law 的 NDU：独立数学复核与曲率界

## 结论和核对范围

原中文稿 283575f103768b17291326bb864aeda8905843f1 的 §8.1–8.3、§9.1–9.3 在其声明条件下成立。§9.4 是另一个连续时间模型的条件性形式展开，不是现有离散神经框架的等价或收敛证明。后续消息提出的 K=1100/2187、Ktree=18700/19683 也是有效的保守界。

这是手工分析证明与精确有理数算术复核；没有运行模型、Python、Rust、H，也没有形式证明器验证。当前 native F64 adjoint 不因此变成区间证书，现有数值结果和 95/96 质量门不变。

实际源码核对范围：joint_ndu_bundle.py 629c309072f0d4a79d86c4131af92b53462667b6 的 graph_spec；actual_ndu_assessment.py 496220f29ebef58f818ae9a0331ce38c8f664295 的 local/recursive；recursive_ndu_adjoint.py 12d44ff17840810bf24348e1d89343cb5563cf9f 的 Profile/local_value/evaluate。前者明确构造 root 的直接 STOP terminal 和下层公共分组；精确 evaluator 对固定 root classes 作 prior 加权；F64 adjoint 自身也声明固定可观察图，并不负责证明信息等价或共享参数可实现性。

## 1. 局部算子

令固定有限概率向量 p_i≥0、Σp_i=1，x∈[0,1]^n，并令

\[
\mu=\sum_i p_i x_i,\quad
U(x)=\mu-\frac14\operatorname{Var}_p(x),\quad
F(r)=\frac98r+\frac1{64}r^3,\quad R(x)=F^{-1}(U(x)).
\]

若从未归一化权重开始，必须逐节点有正总质量，并固定归一化后的概率向量。总质量本身不必相等；仅作整体缩放时算子不变。零权重可保留；零总质量的条件分支不能当成已定义的局部算子。

因为 Var≤μ(1−μ)，有 0≤U≤1。F 严格递增、F(0)=0、F(1)>1，因此 R 唯一且 0≤R≤8/9。记 D=F'(R)=9/8+3R²/64。

隐函数求导给出

\[
R_i=\frac{p_i[1-(x_i-\mu)/2]}D\ge0,\qquad
\sum_iR_i=\frac1D\le L:=\frac89.
\]

故 R 对每个 child 单调，且在该盒域内满足 L∞ Lipschitz 常数 L。该结论关于终端/child 数值，不能直接解释成神经参数 θ 的 Lipschitz 常数。

沿线段 x+td，令 M=||d||∞。在整条线段都位于 [0,1]^n 时，

\[
R''=\frac{-\operatorname{Var}_p(d)/2-(3R/32)(R')^2}{D}\le0.
\]

这里 U''=−Var_p(d)/2，F''(R)=3R/32。又有 Var_p(d)≤M²、|R'|≤LM、F''(R)≤1/12，得到

\[
0\le-R''\le K M^2,\qquad
K=\frac89\left[\frac12+\frac1{12}\left(\frac89\right)^2\right]
=\frac{1100}{2187}.
\]

因此 R 凹，但此证明不提供强凹性；零权重和若干退化方向不应被排除后假称有严格曲率下界。

## 2. 两层递归与直接 STOP

令根输入 y_j(t) 为直接 terminal 或一个局部 R 的输出。直接 terminal 满足 |y_j'|≤M、y_j''=0；下层 R 满足 |y_j'|≤LM≤M 和 −KM²≤y_j''≤0。根的链式法则为

\[
\mathcal R''=y'^{\!T}\nabla^2R_{\rm root}\,y'
+\sum_j (R_{\rm root})_j\,y_j''.
\]

第一项在 [−KM²,0]，第二项在 [−LKM²,0]，因为根各偏导非负且总和≤L。所以

\[
0\le-\mathcal R''\le K_{\rm tree}M^2,\qquad
K_{\rm tree}=(1+L)K=\frac{18700}{19683}.
\]

同一链式法则给出 terminal 梯度非负、总和≤L。固定 root-class prior 的凸组合保留凹性、L 和 Ktree；无需把公共状态别名拆成独立可控节点。若图深度、公共分区或条件 law 改变，需要重新证明，不能沿用本条固定图推导。

## 3. 真实终端变化与参数 chart

设 φ、φ+δ 都在同一盒域，所有归一化条件 law、图、profile、公共分区和 prior 固定，g=∇φℛ(φ) 为精确梯度。Taylor 积分余项及凹性给出

\[
g^\top\delta-\frac{K_{\rm tree}}2\|\delta\|_\infty^2
\le\mathcal R(\phi+\delta)-\mathcal R(\phi)
\le g^\top\delta.
\]

任意明确声明的矩阵 J 和实际参数位移 s 都可以作为 chart；定义完整的终端失配 e=δ−Js。这里 J 不必被冒称为 exact Jacobian，只要 e 确实包含其所有失配。由 ||g||₁≤L，

\[
\Delta\mathcal R\ge
(J^\top g)^\top s-L\|e\|_\infty
-\frac{K_{\rm tree}}2\|\delta\|_\infty^2.
\]

所有终端坐标都必须参与 e 的定义，不能省略不利坐标、把目标 conditioned 的梯度当成在线 policy，或从 endpoint 单独恢复后把缺失状态视为零。该式只归因固定 law 的真实 payoff 变化；不证明共享 θ 凹性、全局最优或 96 项质量可行性。

若实际取得的是浮点 ĝ，只有在另外证明 ||g−ĝ||₁≤εg 时，才可写

\[
\Delta\mathcal R\ge
(J^\top\hat g)^\top s-\varepsilon_g\|Js\|_\infty
-L\|e\|_\infty-\frac{K_{\rm tree}}2\|\delta\|_\infty^2.
\]

上式仍以精确计算其右侧为条件。若点积或范数采用浮点，需要再加入相应的保守算术误差。native adjoint 的一个小 residual 不自动提供该 εg；小训练 loss 也不提供 uniform 梯度误差。若权重 law 本身变化，e 只描述终端失配，不会自动补偿这个额外效应。

## 4. 原 §8 的 law 误差与 Q32 边界

在同一 child 坐标集和同一域内，对两个概率向量 p,q，定义 TV=½Σ|p_i−q_i|。固定 child 数值时，mean 差≤TV、second moment 差≤TV，mean² 差≤2TV，因此 variance 差≤3TV。结合 inverse 的 1/a Lipschitz 性，

\[
|R_q(x)-R_p(x)|\le\frac{1+3\alpha}{a}\operatorname{TV}(p,q)
=\frac{14}{9}\operatorname{TV}(p,q).
\]

这是有效的保守常数，不宣称最锐利。与 child 稳定性相加得到原 §8.3 的 8/9·L∞+14/9·TV。

这里 TV 是该局部算子的完整、已归一化条件 law 的 TV。不能不经传播分析就把原始 logits 距离、未归一化 edge mass 差或全树边缘 leaf TV 直接代入每个条件节点。特别是条件分组质量很小时，归一化可放大差异；公共分区变化也不受固定图引理保护。对两层图，需分别控制根 law 和每个相关条件 law，并沿已证明的单调/Lipschitz 关系传播。

若 Q32 仅令每个终端变化≤2^-33，且 law、图、分区不变、两端均在原域，则整个固定递归的误差≤2^-33；两组比较保守扣除 2^-32 正确。它不授权把已冻结的 Q32 目标换成另一个目标。

## 5. 原 §9 的动态控制边界

有限 Bellman 命题的证明成立于已完整声明的 admissible 控制类：状态/公共 history 足以决定转移、效用和合法动作；策略非预知；各后继 continuation 可以拼接；递归效用单调且 sup 可达到。先由单调性证明任何可行策略≤递推上界，再借拼接达到上界。缺乏拼接时，后半步并不成立。

当前同一 θ、原 θ0 radius、保护块和跨状态的 96 项质量门有耦合；逐状态独立 argmax 不自动对应同一个可行 θ。只有固定模型/decoder 的策略放松也不能自动给整个可训练 encoder/flow/head 类提供 upper bound。

若所有相关状态/动作满足 |Qhat−Q*|≤εt，选取误差≤ηt，则即时 regret≤2εt+ηt；按局部 continuation 常数 Lt 递推，Dt≤2εt+ηt+Lt Dt+1。终端误差为零时的乘积加权和公式正确。若 εt 已经是相对真实 Q* 的完整 uniform 误差，不应重复加入同一 law 误差；若只认证其某个组成，则必须单列未覆盖项。

§9.4 的 PDE 只在新声明的 diffusion 缩放、时间步依赖 inverse、光滑解与对控制一致的余项等条件下形式成立。存在唯一性、state constraints、verification/comparison、离散近似收敛及与当前离散模型的等价都未由该展开证明。此复核不改变原文这些未完成状态。

