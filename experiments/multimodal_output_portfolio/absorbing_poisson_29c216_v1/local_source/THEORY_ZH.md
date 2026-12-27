# 保存真实端点到吸收 Poisson 时钟：新的局部 exact-real profile

## 1. 已存在接口与本包新增的对象

固定输入是旧 B2 的完整 `RESULT.original.json`，1,311,551 B，SHA256
`1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a`。
只使用 `study.shared` 的两个已曝光开发输入 P18_08、P31_06，且每行只用
Stop 的 static15 输出及四模态各两个 paid 符号端点。其他 static 子集不参与
优化或选择。保存结果中的原模型、生成、codec、native、hard score 均不重跑。

旧 `modal_execution.paid_branch` 给出了真实离散映射及其 Frame/output
身份；旧 `modal_finite_table` 保存完整 payload 身份，旧 `mm4_result._rows`
把对应 hard quality 保存为精确 Fraction。新状态空间是一个活节点与八个
带这些原身份的吸收节点。它不要求将缺失的 400 维扩散矩阵或 Hessian 补造
出来。原 QVI 的16个离散 tick、空间密度方程的 SIGMA 常数以及 scalar native
的两个 x 增量，都不被重命名为真实状态 Brownian σ。

在新 profile 中定义四个独立受控 Poisson 机会时钟。模态 m 的强度是
`r_m >= 0`；首次事件到达时，按该模态两个已保存正 raw F64 权重的**精确
归一化**分布抽取符号，进入对应吸收节点，所有时钟终止。机会时间是新定义
的无量纲时间，不是16 tick、native 微秒或实际 wall time。这里没有执行抽样、
真实硬件并发或新的生成动作。

四个时钟可以同时有正强度。`r` 不要求和为1，也不是原五动作 softmax 的随机
mixture。条件于一次事件，模态概率才是 r_m / sum(r)，其总强度独立决定等待
时间。后一个关系不能抹掉强度与动作概率的区别。

## 2. 费用坐标：一次扣除的恒等式与不可平移的耗散

记保存 hard joint 为 `Ggross`。旧 fee contract 的字段为
`static_total[16]`、`terminal[4]`、`current[4]`、`dynamic_root`、`critic`。
这些是原规范价，不是实测硬件价格。

每行固定

\[
 C=\mathrm{static\_total}_{15}+\mathrm{critic},\qquad
 e_m=\mathrm{dynamic\_root}+\mathrm{current}_m+
       \mathrm{terminal}_m-\mathrm{static\_total}_{15},
 \quad Y_{m,s}=G^{\rm gross}_{m,s}-e_m.
\]

终端未跳时取 `u(T)=Gstop_gross`，新方程求得的值最后才减 C。因此逐路径

\[
Y_{m,s}-C=G^{\rm gross}_{m,s}-\mathrm{terminal}_m
 -\mathrm{current}_m-\mathrm{dynamic\_root}-\mathrm{critic}.
\]

Stop 的 cash 值也是 `Gstop_gross-C`。代码逐项与旧保存的9个
`actual_external_net_fractions` 比较，所有费用原字与 fee identity 同时绑定。
没有以新的 rate cost 替换或放松旧费用。

本恒等式只证明路径现金代数。旧 C0 在不同非线性层的内外扣费，新方程则在
上述固定坐标中施加 `-rho*u-kappa*u^3`。非线性耗散不具现金平移不变性，
不能因此宣称新方程等价于旧有限 C0 递归。若改用完全净 G 为吸收值，应另写
相应坐标中的新方程，不能沿用同一耗散项后声称只是换符号。

新二次强度代价明确规定 `sum(d_m*r_m^2)/2`，本小实验 d_m=1。这是新模型的
utility-rate cost，没有从旧耗时估计，也没有把原每事件费用再扣一次。
rho/kappa/A 固定为原同一根状态保存的三个公开 JSON 数值的精确 binary64
解释，四个 native 记录必须一致。这不是本次重读原 typed capture；该区别在
返回字段中保留。它们在新机会时间模型中作为固定参数，不训练、不重拟合。

## 3. 正确的 a 与非中心二阶矩

对给定活节点值 u，令 delta_m,s=Y_m,s-u，权重 p_m,s 正且和为1。

\[
a_m(u)=\sum_s p_{m,s}\delta_{m,s},\qquad
v_m(u)=\sum_s p_{m,s}\delta_{m,s}^2.
\]

补偿 Poisson 跳鞅的可预测二次变差率是 `sum r_m*v_m`，不是条件方差
`sum r_m*Var(Y_m)`，也不是 `sum r_m*a_m^2`。代码同时保存
`v = Var(delta)+a^2` 的完整精确值。

新增饱和风险为

\[
 g(s)=-A\tanh^2\sqrt{s},\qquad s\ge0.
\]

它满足 `g(0)=0`、`g'(0)=-A`、`-A<=g'<=0`、`0<=g''<=4A/3`。这里直接复用
已冻结的严格有理 sqrt/exp/risk 实现。其 s<=1024、exp 参数绝对值<=64、
固定192 bit、固定64项余项门均未扩大。极小正 s 使固定 sqrt 下界为0时仍拒绝。

本包**只在**保存的 `u_anchor=Gstop_gross` 计算 a、v 与局部全局 rate 证书。
这是真实保存 payoff 到 Hamiltonian 系数的闭合接口，不是已解真实值函数，
也不把旧 action Q 或 critic score 当作 a。

## 4. 连续模型方程与比较前提

新的终端时域模型可定义为

\[
\partial_t u+H(u;Y)=0,\quad u(T)=G_{\rm stop}^{\rm gross},
\]
\[
H(u;Y)=\max_{r\in K}\left\{
 \sum_m r_m a_m(u)-\frac12\sum_m d_m r_m^2
 -\rho u-\kappa u^3+g\!\left(\sum_m r_m v_m(u)\right)\right\}.
\]

K 是固定紧集，含0，所有强度非负；d>0，rho/kappa/A>=0。固定 Y、law、参数与
费用。有限支撑与紧强度域使 H 在每个有限 u 盒上 Lipschitz，最大值存在。令
剩余时间 s=T-t，则 `du/ds=H(u;Y)`，不要把这个符号写反。

在共同盒 [l,b]，要求全部 Y 与终端在盒内且 l<=0<=b。每个固定 r 的 child
导数为

\[
 \frac{\partial h_r}{\partial Y_{m,s}}
 =r_m p_{m,s}\{1+2(Y_{m,s}-u)g'(s_r)\}.
\]

由 `-A<=g'<=0`，`2A(b-l)<=1` 足以保证所有 child 导数非负，允许边界为0；
这只是充分门，不是必要条件。固定 law/coefficient 时

\[
 \partial_u h_r=-\sum_{m,s}\partial_{Y_{m,s}}h_r-\rho-3\kappa u^2
 \le-\rho.
\]

所以最大值 H 也保留同一单调衰减率。若固定参数随 u/状态/控制而变，必须额外
加入其导数；上述不等式不能自动沿用。

本包采用宽松且固定的新盒 [-1/4,1]，实际先验门要求每个 `0<=e_m<=1/4`、
全部原 gross 在[0,1]、以及 `2A*5/4<=1`。每一条都实际返回并检查，不把旧
`whole_box_checks` 当成新门。r=0 给 H(l)>=0；全部 Y<=b 给 H(b)<=0。因此
**最优 H 的**盒不变。不能推广为任意固定非优策略的盒不变：其二次强度费用
可能使下边界导数负。反馈误差比较若涉及非优策略，需另给其共同不变盒。

r=0 表示等待；当 u>0 时仍受 `-rho*u-kappa*u^3` 耗散。它不是立即 Stop。
本 profile 无中途停止选择；若要在每个时刻 Emit，应另加 obstacle/停止问题。
本次局部证书也不自动产生在线控制或 adopt 决策。

在双方解均留在共同盒、同 law/系数/费用/控制域时，可取
`Lambda=sum rate_upper`、`R=b-l`、`L_Y=Lambda*(1+2AR)`。
固定 payoff 扰动 eps_Y 与终端误差 eps_T 满足

\[
 e(s)\le e^{-\rho s}\epsilon_T+
 L_Y\epsilon_Y\frac{1-e^{-\rho s}}{\rho},
\]

rho=0 按极限读为 eps_T+s*L_Y*eps_Y。附加有界 Hamiltonian 求解误差 eps_H
可在同一积分项中再加 eps_H。它是条件性有限时域界，不是本包已经完成的 ODE
积分证明；本包没有执行 Euler 或任何 ODE 求解。

## 5. 原资源账本与新强度域

原 `modal_path_budget` 与 `modal_recording` 两份 stdlib 源逐字继承。用固定
4 text slots 的原 prefix/controller/finish/branch/fixed_limits，重算原 budget
metadata hash 并要求等于每行已保存 `budget_prefix_identity`。剩余额为
`R_l=limits_l-prefix_l-controller_l-finish_l`。

若 R_l=0 且某分支 c_lm>0，则该分支强度上限置0，不能除零或忽略该维。其余
可用分支令 `k_m=max_{l:R_l>0} c_lm/R_l`，要求 k_m>0。取

\[
 K=\{0\le r_m\le\bar r_m\le1,\quad\sum_m k_m r_m\le1\}.
\]

于是每个资源轴 `sum c_lm*r_m<=R_l`。该单预算嵌入保守，可能缩小原多面体。
它是新单位机会时间的强度预算，不是硬件速率校准；one-jump 模型最多发生一次
真实选择事件，单事件成本另由原选择路径上界保障。离线旧24端点的全枚举成本
始终另账，绝不被重新标成只花一条路径。

## 6. 固定全局局部证书与有理表示误差

定义控制部分 `F(r)=a·r-sum(d*r^2)/2+g(v·r)`。原硬得分精确 Fraction 产生
的 a、v 不截断。为兼容原 QP 256bit 输入门，另取24bit最近 dyadic代表
`abar,vbar`（正中点向正无穷，vbar>=0），完整保存原值和差额。令

\[
E=\sum_m\bar r_m\{|a_m-\bar a_m|+A|v_m-\bar v_m|\}.
\]

因两能量均非负、`|g'|<=A`，对所有 K 中 r，`|F(r)-Fbar(r)|<=E`。
所以代表模型全局包围 [L,U] 给真实控制最优值 `[max(0,L-E),U+E]`；代表候选
的真实 gap 不超过 `U-L+2E`。该 E 真正加入最终证书，不用代表值冒充原值。

设 `Sbar=min(vbar·rupper, B*max(vbar_m/k_m))`。正能量时只用端点在内的33个
固定等距 q，0能量时只用一个0。每 q 取得严格 g/g' 区间，以 g'_upper*vbar
形成原 exact QP，完整保存其 KKT/dual。再用该返回的实际能量重新求 g 严格界，
才形成可行候选下界；不把 tangent 目标误作真实 Fbar。

上界取三者交集：

1. 每个 q 的 `g_upper-q*g'_lower+QP_dual` 最大值，加
   `(4A/3)*(Sbar/64)^2/2` 的固定覆盖 Taylor 余项；
2. 每个相邻区间的左端 c 上界加右端 QP dual（g 凸，c=g-qg'递减，QP值递增）；
3. 忽略 g<=0、所有容量约束得到 `sum(max(abar,0)^2/(2d))`。

零向量总可行，值0。若非零代表候选下界不超过 E，推荐0并保留实际 gap。
最终真实上界还与直接使用 exact a 的 `sum(max(a,0)^2/(2d))` 相交；特别是
所有 exact a 非正时，可精确认证控制最优值0，而不是让表示误差伪造正增益。
所有返回均可为 idle/未决，不设置人为正增益成功门。rho/kappa 项与 r 无关，只
在完整 Hamiltonian 界最后加一次。common C 不再次进入 Hamiltonian。

## 7. 明确没有闭合的范围

没有新模型/codec/native/target 调用，没有原图 IEEE 全误差包围，没有 hard
codec 梯度，没有新 σ/Hessian，没有 ODE/全时域策略执行。原 JSON/public
projection与原 typed journal 是不同证据层；本次只完整读固定 JSON原字，
其保存 Frame/payload/phase identities 作来源绑定，不再扫439MB journal或
重读192 payload。原实际成功及完整typed/归档准入由已完成上游审阅和 root
授权承担，不能由一个 `durable:true` 元数据字段独立重证。

新分支 payoff 是已曝光开发硬收益，不能作为未来未知目标的在线免费 oracle。
运行后最多建立这两行保存端点新模型的局部数学证书，不能追认 N7 泛化、
同时硬件资源最优、原全模型最优或生产部署。
