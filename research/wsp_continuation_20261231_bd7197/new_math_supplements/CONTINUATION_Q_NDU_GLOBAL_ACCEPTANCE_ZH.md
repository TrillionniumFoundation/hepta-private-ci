# Continuation Q 到递归 NDU 的全域验收定理

本稿是独立解析推导，未增加模型、cached-head、native、参考历史、样本或训练调用，未放行候选权重或生产修改。

核心结论：同一真实递归算子的全域 Bellman 残差满足 \(\|V-TV\|_\infty\le\epsilon\) 时，
\[
\|V-V^*\|_\infty\le\frac{\epsilon}{1-\kappa}.
\]
若固定策略的真实一步动作差距 \(\|TV-T_\pi V\|_\infty\le\eta\)，可进一步直接证明
\[
\boxed{\|V^*-V^\pi\|_\infty\le
\frac{2\kappa\epsilon+\eta}{1-\kappa}}.
\]
原拟 \(2\kappa\epsilon/(1-\kappa)^2+\eta/(1-\kappa)\) 也成立，但在这里的残差语义下较松。该定理只认证定义明确的递归目标；与一次性终值 law 的全局 NDU 等价性仍须另证。

## 1. 前提与算子

设 \(\Delta>0,\beta\ge0,M\ge0,\rho>\lambda\ge0,\beta M\le1\)。固定状态、非空允许动作集、真实 belief/transition \(P_{s,a}\)、收益率 \(r(s,a)\)；成本 \(c\) 对应 \(r=-c\)。它们不能随待比较的 \(V\) 暗中改变。

令 \(Y=V(S')\in[-M,0]\)，terminal 子值使用固定边界，在终端状态 T 直接返回该边界值。定义
\[
m=\mathbb EY,\quad v=\operatorname{Var}(Y),\quad b=\sqrt{1+v/\Delta},
\]
\[
F_{s,a}(V)=m-\beta\Delta(b-1)+\Delta r(s,a),\quad
h(u)=(1+\rho\Delta)u+\lambda\Delta\log\cosh u,
\]
\[
Q_V(s,a)=T_aV(s)=h^{-1}F_{s,a}(V),\quad
TV(s)=\sup_{a\in A(s)}T_aV(s).
\]
Continuation Q 必须有上述值语义；raw F、logit 或归一化输出要显式转换。若 \(Y=g(V(S'),S')\)，还须纳入 g 的单调性与 Lipschitz 常数。

D 是值域 \([-M,0]\)、满足固定边界的有界可测函数闭集，配 sup norm。需要各 \(T_a,T,T_\pi\) 保可测并映回 D；D 完备。一般动作空间还需要可测选择条件。

## 2. F 的非负导数与非扩张性

固定有限后继概率 \(p_i\ge0,\sum_i p_i=1\) 时，
\[
\frac{\partial m}{\partial y_i}=p_i,\qquad
\frac{\partial v}{\partial y_i}=2p_i(y_i-m),
\]
\[
\frac{\partial F}{\partial y_i}
=p_i\left[1-\frac{\beta(y_i-m)}b\right].
\]
由 \(y_i-m\le M,b\ge1,\beta M\le1\)，各偏导非负，且
\[
\sum_i\frac{\partial F}{\partial y_i}
=1-\frac\beta b\sum_i p_i(y_i-m)=1.
\]
对盒内两点沿线段积分：
\[
F(y)-F(z)=\int_0^1\sum_iw_i(t)(y_i-z_i)\,dt,\quad
w_i(t)\ge0,\quad\sum_iw_i(t)=1.
\]
所以 F 单调且 \(|F(y)-F(z)|\le\|y-z\|_\infty\)。证明不需要把值平移到盒外。

一般概率核上，
\[
DF_Y[d]=\mathbb E\left[\left(1-\frac{\beta(Y-m)}b\right)d\right].
\]
括号非负、期望为 1，因此同样成立。terminal 坐标固定时，可变 continuation 坐标的导数和至多 1，不必等于 1。若概率核随编辑改变，不能遗漏概率变化项。

## 3. 逆函数与闭域

\[
h'(u)=1+\rho\Delta+\lambda\Delta\tanh u
\ge1+\Delta(\rho-\lambda)>1.
\]
h 严格增加，两端无穷，故逆在实数全域存在、单调且
\[
\kappa=[1+\Delta(\rho-\lambda)]^{-1}<1
\]
是 Lipschitz 常数。若已独立证明输出属于 \([-M,0]\)，更紧常数为
\[
\kappa_D=[1+\Delta(\rho-\lambda\tanh M)]^{-1}.
\]

由 F 单调，\(-M+\Delta r\le F(Y)\le\Delta r\)。一个明确的不变域充分条件是
\[
-\rho M+\lambda\log\cosh M\le r(s,a)\le0,
\]
即 \(0\le c(s,a)\le\rho M-\lambda\log\cosh M\)。若常数后继允许，该条件也必要。它须覆盖每个允许 action/被评价 policy，不能只证明 max T 在盒内。β>0 还要求 \(M\le1/\beta\)，不能只增大 M 覆盖成本。正收益需另证一般区间；未经目标定义允许的事后 clipping 会改变算子。

## 4. Bellman 固定点与 action 选择

每个 \(T_a\) 单调且 \(\|T_aV-T_aW\|_\infty\le\kappa\|V-W\|_\infty\)。利用
\[
|\sup_a f_a-\sup_a g_a|\le\sup_a|f_a-g_a|
\]
得到 T 同样 κ 收缩，故有唯一 \(V^*=TV^*\)。固定策略 π 同样有唯一 \(V^\pi=T_\pi V^\pi\)。因 \(T_\pi\le T\)，从 \(V^*\) 迭代 \(T_\pi\) 单调下降并收敛，故 \(V^\pi\le V^*\)。由候选 V 选出 π 后，评价证明中必须固定 π。

有限动作集可用固定 tie-break 取得 argmax。一般动作空间需要可测 selector；只有 supremum 时，固定点仍可存在，但 exact optimal policy 不一定存在。有统一 η 可测近似 selector 即可使用后面的界。若要把 V* 称为所有历史策略的全局最优，还必须有充分状态、时间一致递归目标和允许策略类的对应。

没有 argmax 的精确例：单 state，β=λ=0、ρ=Δ=M=1、a∈(0,1)、r=−a，则
\(T_a(v)=(v-a)/2,\ Tv=v/2,\ V^*=0\)，但 \(V^a=-a<0\)。在 V*=0 处 gap η=a/2，loss 恰等于 \(\eta/(1-\kappa)\)。

参数随 state/action 变化时，必须有共同
\[
\kappa_*=\sup_{s,a}[1+\Delta_{s,a}(\rho_{s,a}-\lambda_{s,a})]^{-1}<1.
\]
仅点态小于 1 不够：S=N，各 state 自环，β=λ=0、ρ=M=1、Δ_n=1/n、r=0，则
\(TV(n)=nV(n)/(n+1)\)。取 \(V_N(n)=-1_{\{n\ge N\}}\)，其全域值误差为 1，而残差只有 \(1/(N+1)\to0\)。全域收缩因子为 1，故不能套统一残差定理。

## 5. 残差与更紧策略界的完整证明

令 \(\epsilon\ge\|V-TV\|_\infty\)，\(e=\|V-V^*\|_\infty\)。则
\[
e\le\epsilon+\kappa e,\qquad e\le\frac{\epsilon}{1-\kappa}.
\]
若 \(\|TV-T_\pi V\|_\infty\le\eta\)，则
\(\|V-T_\pi V\|_\infty\le\epsilon+\eta\)，所以
\[
d=\|V-V^\pi\|_\infty\le\frac{\epsilon+\eta}{1-\kappa}.
\]
在两个固定点之间插入 TV 与 \(T_\pi V\)：
\[
\begin{aligned}
\|V^*-V^\pi\|_\infty
&=\|TV^*-T_\pi V^\pi\|_\infty\\
&\le\|TV^*-TV\|_\infty+\|TV-T_\pi V\|_\infty
+\|T_\pi V-T_\pi V^\pi\|_\infty\\
&\le\kappa e+\eta+\kappa d\\
&\le\frac{2\kappa\epsilon+\eta}{1-\kappa}.
\end{aligned}
\]
因此 exact greedy 的 loss≤\(2\kappa\epsilon/(1-\kappa)\)。原拟较松式来自先用 value-error→policy 界
\(L\le(2\kappa e+\eta)/(1-\kappa)\)，再代入 e 的残差界。二者都正确，且最终可再与 M 取最小。

例如 κ=.9、ε=.001、η=.0001，值界 .01，原拟策略界 .181，直接策略界 .019。η 必须是实际一步 NDU 值的差距，不能直接拿 raw logit gap 代入。

## 6. 有限 DAG 与无限递归

有限无环图可按拓扑顺序 backward induction，不要求无限时域严格收缩。分层令
\(\epsilon_t=\|V_t-T_tV_{t+1}\|_\infty\)，则
\[
e_t\le\epsilon_t+\kappa_t e_{t+1}.
\]
展开为后续各 ε 的乘积权重和，加 terminal 误差乘积。统一 κ、ε，剩余 N≥1 层、terminal 误差 δ，令 \(S_N=\sum_{j=0}^{N-1}\kappa^j,S_0=0\)，则
\[
e_t\le\epsilon S_N+\kappa^N\delta.
\]
每层 action gap≤η 时，以同样的两策略残差论证得到
\[
\|V_t^*-V_t^\pi\|_\infty
\le2\kappa\epsilon S_{N-1}+\eta S_N+2\kappa^N\delta.
\]
κ=1 时分别是 Nε+δ 与 2(N−1)ε+Nη+2δ，没有分母奇点。

First-Passage/Reset 若产生循环或无限分支，就不是 finite DAG；最终吸收本身不证明统一期限或误差界。需要统一收缩，或另证多步/加权范数收缩、充分 transience，不能用有限缓存的拓扑代替真实系统。

## 7. 数值误差到真实残差的桥

若近似 Q 输出满足全域统一 \(|\widetilde Q-Q_V|\le\xi\)，则
\(\|\widetilde TV-TV\|_\infty\le\xi\)。全域测得残差 \(\widehat\epsilon\) 时，
\[
\epsilon\le\widehat\epsilon+\xi.
\]
对近似 Q 的 \(\eta_{\rm alg}\)-greedy 策略，在真实 Q 下满足
\(\eta\le2\xi+\eta_{\rm alg}\)。因此
\[
\|V^*-V^\pi\|_\infty\le
\frac{2\kappa(\widehat\epsilon+\xi)+2\xi+\eta_{\rm alg}}{1-\kappa}.
\]

同一 β、Δ 下，两 variance 非负时，
\[
|\widetilde F-F|\le
|\widetilde m-m|+\frac\beta2|\widetilde v-v|
+\Delta|\widetilde r-r|.
\]
这是因为 F 对 v 的导数绝对值为 \(\beta/[2\sqrt{1+v/\Delta}]\le\beta/2\)。若逆求解器还满足 \(|h(\widetilde U)-\widetilde F|\le\tau\)，则
\[
|\widetilde U-T_aV|\le\kappa(\tau+|\widetilde F-F|).
\]
raw F 最大化与 Q 最大化只在所有动作共用同一递增 h 时等价；F gap ζ 可转 η≤κζ。action-dependent h/Δ 必须逐动作转换。

## 8. 全域与缓存、编辑后的失效

有限 cache residual 不能认证全域。例如两个自环 state、r=β=λ=0、固定 κ<1，cache 只含 s1，而 V(s1)=0、V(s2)=−M。缓存残差为 0，但全域误差=M。

若额外有经证明的全域 residual Lipschitz 常数 L_R，以及真正覆盖状态域的 δ-net，才可用
\[
\epsilon\le\max_{\rm cache}|V-TV|+L_R\delta.
\]
观测点拟合不证明这两个条件；抽样界还须处理动作覆盖、候选选择和重复检验。

state encoder/Belief 编辑可能破坏充分性或 belief/kernel 身份；First-Passage/Reset 改变 successor law、边界和循环；Call/Put 改变动作语义、支付成本与 tie-break；Continuation Q 改变值语义；NDU 参数 β、ρ、λ、Δ 改变目标、闭域与 κ。tensor shape、state ID 或同一历史样本不是算子同一性证明。只改 readout 时 representation cache 可能仍可用，但值、所有动作残差和新策略覆盖需要重算。

若同一域上确有 \(\|T_{\rm new}V-T_{\rm old}V\|_\infty\le d\)，则
\[
\epsilon_{\rm new}\le\epsilon_{\rm old}+d,\quad
\|V-V^*_{\rm new}\|_\infty\le
\frac{\epsilon_{\rm old}+d}{1-\kappa_{\rm new}}.
\]
若该算子差界对域内所有 V 都成立，两固定点漂移也至多 \(d/(1-\kappa_{\rm new})\)。没有可证明的 d 时，旧证书应失效。

## 9. 局部收缩不自动等于终值 law 的全局最优

以下严格反例满足 β=Δ=ρ=M=1、λ=0、r=0，因而 h(u)=2u、κ=1/2 且闭域不变。

两层树首层等概率进入 A/B；A 再等概率给 terminal −1 或 0，B 总给 0。记
\[
a=T_A=(1-\sqrt5)/4.
\]
递归根值是
\[
U_{\rm rec}=a/4+[1-\sqrt{1+a^2/4}]/2
=-0.0831872668143141.
\]
终值 law 为 P(Y=−1)=1/4、P(Y=0)=3/4。定义一个同样采用两次线性 inverse 总折扣的一次性终值准则 \(G(Y)=F(Y)/4\)，得
\[
G(Y)=(3-\sqrt{19})/16=-0.08493118397129212.
\]
对照 terminal 常数 d=−27/80，两准则均给 d/4=−27/320=−0.084375。因此
\[
G(Y)<d/4<U_{\rm rec}(Y).
\]
一次性终值准则选确定值，递归准则选随机树。

这不是浮点偶然：第一个不等式等价于 \(19>(87/20)^2\)。第二个等价于
\[
207-20\sqrt5>160\sqrt{(35-\sqrt5)/32}.
\]
两侧为正，平方后的差为 \(16849-7480\sqrt5>0\)，因为
\(16849^2-5\cdot7480^2=4{,}136{,}801>0\)。

此例不声明仓内目标恰为 G；它证明正确、单调、收缩的局部算子不能自动建立与任意 terminal-law 全局目标的等价。若全局目标就定义为该 time-consistent recursion，定理直接适用。若目标对整条策略诱导的最终收益 law 一次性计算 NDU，需独立证明时间一致性或加入足够 law/moment state 后重新定义 Bellman 算子。缓存 scalar continuation value 不自动满足这些要求。

同样，若两个历史被映到一个 latent 而真实 posterior/transition 不同，本稿最多认证该合并模型。必须证明状态充分，才能把条件结论转为真实过程的全局策略证书。

## 10. 权重编辑的实际验收接口

近最优证书不自动证明比 parent 提升。要证明新权重优于 parent，可分别固定两策略，得到评价近似 W_new、W_old，并证明各自
\(e_\pi=\|W-T_\pi W\|_\infty\)。在同一真实目标和过程下，任一 state 的改善至少为
\[
W_{\rm new}-W_{\rm old}
-\frac{e_{\pi,\rm new}}{1-\kappa_{\rm new}}
-\frac{e_{\pi,\rm old}}{1-\kappa_{\rm old}}.
\]
该下界超过预设 margin 才能宣布证实改进。另一明确目标是新策略的 regret 上界达到预设阈值。两者不能混淆；区间重叠不能推出提升。若 initial objective 不是起始状态值的线性期望，还须按真实起点聚合方式比较。

一个可审查的验收链是：

1. 冻结 state、action、belief/transition、成本、边界和目标语义。
2. 证明每个允许动作的不变闭域与共同 κ。
3. 将 posterior、数值、head 与逆求解误差合并成全域 ξ。
4. 取得全域 residual 或附带严格覆盖证明的上界。
5. 固定策略，证明真实动作差距 η，计算值和策略质量界。
6. 以已声明的质量标准验收；事务恢复、拒绝与回滚规则独立保持。

真实同 target 的 F32/Q16 stage→read→restore 验证的是参数消费、数值与事务边界，不能替代上述质量前提。本稿也不解除原 12 门、生产 0、失败回滚要求。

## 11. 本轮验证与未完成事项

纯 V8 做了四组确定性标量功能核对：第九节偏好反转、非统一收缩反例、sup 无 argmax 反例、两种策略界常数。数学证明不依赖浮点近似，第九节还给了精确代数不等式。

本稿的模型、cached-head、native、参考历史枚举、panel 行读取、新样本、随机数、训练及生产采用均为 0。没有新增实际 checkpoint 结论，没有通过本稿重新解释既有失败实验，也没有假定 1536 行缓存构成真实状态全域。

待实际系统提供的是：明确的递归/终值目标等价，真实充分状态与固定 law 身份，允许动作和成本闭域，统一 κ，全域残差或有效覆盖，以及可比较的策略收益证书。这些是推导列出的前提，不是已完成实证。
