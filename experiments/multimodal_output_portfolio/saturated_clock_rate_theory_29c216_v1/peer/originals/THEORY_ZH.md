# 独立生成时钟下的饱和径向 NDU：局部速率配置

## 0. 版本与范围

本片定义一个独立的、各向同性的连续时钟风险扩展，版本名为 `independent-clock-radial-saturation.v1`。它不改变已运行标量 C0、MM4/B2/N7、Direct、原费用或已有对角二次配置器。这里没有新数值、模型、native、codec、目标、远端或 Git 执行。

现文已经有独立 clock 的 sqrt(rate) 噪声、同时线性振幅模型、对角预算 QP 及固定活跃面微分。本片补的是饱和风险的真实非二次局部控制问题，不重复这些实现。所查固定文本与原源码身份另见 `SOURCE_PINS.json`；没有把限定文件检索称作全仓不存在其它研究。

固定共同外部时间 t、足够的可见控制状态和一个可微价值函数 V。在合法共同过滤、独立/正交模态局部鞅及适定控制条件下，

\[
d\tau_m=r_mdt,\qquad
dz_m=r_m b_mdt+\sqrt{r_m}\,\sigma_m dW_m.
\]

在当前时空点冻结 V 及其导数、漂移和扩散，设

\[
v_m=\|\sigma_m^T\nabla_{z_m}V\|^2\ge0,
\quad s=v^Tr,\quad
\operatorname{risk}=A\tanh^2\|Z\|=A\tanh^2\sqrt s,
\quad A\ge0.
\]

更一般地，把每个模态的 b_m、sigma_m 嵌入共同状态 X，独立噪声给

\[
\mathcal L^rV=\sum_m r_m\left(b_m\cdot\nabla V+
\tfrac12\operatorname{tr}(\sigma_m\sigma_m^T\nabla^2V)\right),
\quad Z_m=\sqrt{r_m}\sigma_m^T\nabla V.
\]

于是 v_m=||sigma_m^T grad V||²；按模态状态分块时才写成 grad_{z_m}。若剩余预算满足 dbudget=-sum(k_m r_m)dt，生成元还给 -k_m*V_budget 的边际项。上述项与明确的线性运行收益一起构成 a_m；学习 critic 是否准确是外部问题，本片不假定已经有全域误差保证。

这是各向同性风险的明确新定义。分量风险之和、相关异步时钟、或线性振幅 Merton 模型一般不是同一个问题。固定 rho/kappa 等在当前点与 r 无关的项可从局部 argmax 中省去；若它们显式依赖控制，就必须另加其控制项，不能套用本片。

定义

\[
\phi(s)=\tanh^2\sqrt s,\qquad g(s)=-A\phi(s),
\]

并求

\[
J^*=\max_{r\in C}H(r),\qquad
H(r)=a^Tr-\tfrac12r^TDr+g(v^Tr),
\quad C=\{0\le r\le u,\ k^Tr\le B\}.
\tag{P}
\]

k 各分量严格正，u、B 非负；D 是对称正定矩阵，接既有程序时进一步限定 D=diag(d)>0、维数最多4。a 是冻结的真实边际值输入，包含所声明的进度、漂移、曲率、预算机会成本及运行收益，不能用未见目标计算后当成可部署输入。D 是另外明确的二次配置成本/曲率合同，不是饱和风险自动产生的矩阵，也不得与预算机会成本重复计费。

代码沿用单位决策区间，或输入已按区间积分。真实时长 Delta 下，资源为 Delta*k·r，局部 Hamiltonian 价值乘 Delta；一次可避免的启动费 K>=0 在相同现金位置另比较。未做任何物理 wall-time 标定。

## 1. phi 的全域凹性与锐曲率界

### 命题 1

phi 在 [0,infinity) 上光滑，

\[
\phi(0)=0,\quad\phi'(0)=1,\quad\phi''(0)=-4/3,
\]

且所有 s>=0 满足

\[
0\le\phi(s)\le\min(s,1),\qquad
0<\phi'(s)\le1,\qquad
0\le-\phi''(s)\le4/3.
\tag{1}
\]

最后一个上界在 s=0 取等；s>0 时 phi''<0 且 -phi''<4/3。这里 phi'(s)>0 是对每个有限 s；无穷远极限为0。

### 独立初等证明

对 x=sqrt(s)>0，记 t=tanh(x)、c=sech²(x)=1-t²。直接微分得

\[
\phi'(s)=\frac{tc}{x},\qquad
-\phi''(s)=\frac{c}{2x^3}\,N(x),\qquad
N(x)=t-x+3xt^2.
\tag{2}
\]

N(0)=0，而且

\[
N'(x)=2t^2+6xtc.
\]

由 0<=t<=x、0<c<=1，

\[
0\le N'(x)\le8x^2,
\qquad 0\le N(x)\le\tfrac83x^3.
\]

代回 (2) 即得曲率范围；x>0 时各正性及上界严格性由 tanh(x)<x、c<1 得出。又 t/x→1、c→1，N'(x)/x²→8，故 N(x)/x³→8/3，从而 phi''(0)=-4/3，phi'(0)=1。tanh²(x) 是零点附近的偶解析函数，其幂级数只有 x 的偶数次，因此组成 phi(s) 后零点是可去的光滑点，不是 sqrt 的尖点。phi<=s、phi<=1 分别来自 t<=x 与 t<=1，导数范围还可由凹性和 phi'(0)=1 得到。

因此

\[
-A\le g'(s)\le0,\qquad
0\le g''(s)\le M:=4A/3.
\tag{3}
\]

g 凸且递减。积分曲率界还给出无需新超越函数的安全关系

\[
\max(0,s-\tfrac23s^2)\le\phi(s)\le\min(s,1),
\quad -A\le g(s)\le0,
\]

\[
-A\le g'(s)\le\min(0,-A+Ms).
\tag{4}
\]

这些界可与严格 primitive 的输出相交。它们不是把粗界当成精确函数值。

## 2. 完整局部梯度、严格凹性的充分条件

固定所有输入时，

\[
\nabla_rH=a-Dr+g'(s)v,
\quad
\nabla_r^2H=-D+g''(s)vv^T.
\tag{5}
\]

所以风险为负值，并不意味着它对速率是凹惩罚：本饱和风险 g 是凸函数，其曲率削弱 -D 的凹性。

### 命题 2

若

\[
D-\frac{4A}{3}vv^T\succ0,
\tag{6}
\]

则 H 在 C 上严格凹，最优速率唯一。记

\[
\chi=1-Mv^TD^{-1}v>0,
\]

则 (6) 与 chi>0 等价，并有

\[
-\nabla^2H\succeq D-Mvv^T\succeq\chi D.
\tag{7}
\]

证明用 Cauchy–Schwarz： (v^Tx)²<=(v^TD^-1v)(x^TDx)。严格正定的 rank-one 判据也由同一式及 x=D^-1v 得到。原对角接口下，v^TD^-1v=sum(v_i²/d_i)，所以充分门完全是可检查的有理不等式。

该条件是充分条件，不是对受约束问题唯一性/凹性的必要条件。零预算、所有上限为零或只有更小可行子空间时，应按实际可行域处理，不因全空间门失败就声称没有最优解。即使 (6) 失败，C 仍紧且非空，H 连续，故全局最优存在；下面的一维全局证书不需要 (6)。

在 (6) 下，若可行 r_hat 的真实目标差<=epsilon，则

\[
\|r_{hat}-r^*\|_D\le\sqrt{2\epsilon/\chi}.
\tag{8}
\]

这是强凹性和最优点变分不等式的直接结果。它可控制最优值对 a 的 envelope 梯度近似，但不是有限网格选择程序的精确导数，也不足以未经核验就声称某个活跃面已稳定。

## 3. 无凹性要求的一维精确全局重写

取一个已证明覆盖全部可行能量的有限 Sbar>=max_C v·r。可直接用

\[
Sbar=\min\left(v^Tu,\ B\max_{i:u_i>0}v_i/k_i\right)
\tag{9}
\]

（空集合时为0）；也可用固定线性背包的精确最大值收紧。覆盖上界必须先由输入证明，不能从已求得候选的能量反推。

对 q∈[0,Sbar]，定义

\[
\alpha(q)=g'(q),\quad c(q)=g(q)-qg'(q),
\quad W(b)=\max_{r\in C}\{b^Tr-\tfrac12r^TDr\}.
\]

g 凸且可微，故每条切线在 g 下方，且在 q=s 处相等：

\[
g(s)=\max_{q\in[0,Sbar]}[g(q)+g'(q)(s-q)].
\]

因此

\[
\boxed{J^*=\max_{q\in[0,Sbar]}G(q)},\qquad
G(q)=c(q)+W(a+\alpha(q)v).
\tag{10}
\]

这只是交换两个 maximum/supremum，不使用 minimax 定理，也不要求 H 对 r 凹。各域紧、函数连续，最大值达到。q 是切线的**能量位置**，不是事件概率。

当 D 对角时，内层 W 恰好是现有配置器的固定问题：使用 marginal=a+g'(q)v，curvature=d，原 k/u/B，内层 activation_fee=0。一次 K 留在最终分支外，不在每个内层候选中另定义新收费。原 `allocator.py` 可以原字复用；其内层解唯一，但 G(q) 一般不能假定凹、单峰或任一驻点就是全局解。

## 4. 有限切线网格：下界、上界与真正的全局 gap

取固定网格 0=q0<...<qN=Sbar，覆盖半径 delta 为相邻最大间距的一半。Sbar=0 时只用 q0=0，delta=0。固定网格不会因为求得的候选不好而自动加点。

有限切线最大值 **在真实 g 下方**，所以

\[
L_{tan}=\max_jG(q_j)\le J^*.
\tag{11}
\]

仅把切线有限化后做内层 QP，不能称为全局上包络或全局最优。正确上界需要显式余项。由 0<=g''<=M，

\[
0\le g(s)-g(q)-g'(q)(s-q)\le\tfrac12 M(s-q)^2.
\]

对每个可行 s 取最近网格点，故

\[
J^*\le U_{grid}:=\max_jG(q_j)+\tfrac12M\delta^2.
\tag{12}
\]

把各内层最优解 r_j 代入 **真实 H**，并保留可行零向量，定义

\[
L=\max\{0,H(r_0),\ldots,H(r_N)\}.
\]

那么 L>=L_tan，且

\[
0\le J^*-L\le U_{grid}-L\le\tfrac12M\delta^2.
\tag{13}
\]

末项仅在 g/g' 和各内层 QP 精确的语义下成立。若 primitive 仅有严格区间，或内层只有带 gap 的候选，就必须保留这些宽度和内层上界，最终报告实际 U-L；不能仍只报告 M*delta²/2。

另有不依赖最近点 Taylor 项的完整分段上界。由于

\[
c'(q)=-qg''(q)\le0,\qquad g'(q)\text{ 单调不减},
\]

并且 r>=0 使 W(b) 对每个 b 分量单调不减，对任意覆盖小区间 [l,u]：

\[
G(q)\le c(l)+W(a+g'(u)v),\quad q\in[l,u].
\tag{14}
\]

把所有小区间上界取 **maximum** 才覆盖全域；不可取 minimum。可以再把这个完整上界与 U_grid 取 minimum。区间右端的 QP 与节点 QP 相同，可复用已保留的内层结果，不增一轮求解。

### 有理区间和旧 QP 的最小接口

若严格输入给 g(q)∈G_q、g'(q)∈D_q，则 c(q)∈G_q-qD_q。因 q>=0、v>=0，内层上界使用 b=a+D_q.hi*v；而 c 的上界是 G_q.hi-q*D_q.lo。这里两个端点不要求来自同一个真实 derivative 值：它们是有证明的保守组合。

对于任意非负预算乘子 mu，二次内层都有对偶上界

\[
W(b)\le \mu B+\sum_i\max_{0\le x\le u_i}
\{(b_i-\mu k_i)x-\tfrac12d_ix^2\}.
\tag{15}
\]

每一项的最大点为 clip((b_i-mu*k_i)/d_i,0,u_i)。这只需有理运算；原 QP 的 KKT 与互补条件通过时，其原 primal 值等于 (15)。不必再实现一个不同的配置优化器。真实下界仍要对可行候选的实际能量 s=v·r 独立取得 g(s) 的严格区间，不能用切线值假装真实饱和值。

本片 `source/certificate_port.py` 只组合这些输入/见证及精确 Fraction 不等式，调用原 `check_kkt` 验证既有 QP 见证，没有调用原 `solve`、没有超越函数和数值资格。风险区间的 source SHA 只是来源标识；本组合器不会仅凭一个 hash 或合理范围就证明区间真实。返回显式标记 **conditional_on_supplied_risk_enclosures**。未来上游必须另准入严格 primitive 及其原返回。

## 5. 严格曲率时的唯一能量固定点与稳定面微分

令 r(q) 是唯一内层 QP 解，s(q)=v·r(q)。内层最优性不等式相加得：若 alpha2>=alpha1，

\[
0\le v^T(r_2-r_1)\le
(v^TD^{-1}v)(\alpha_2-\alpha_1).
\tag{16}
\]

证明先得 (r2-r1)^T D(r2-r1)<= (alpha2-alpha1)*v^T(r2-r1)，再用 D 加权 Cauchy–Schwarz。等参数时内层严格凹性给同一解。

所以 s(q) 把 [0,Sbar] 映回自身，且 Lipschitz 常数至多 M*v^TD^-1v。chi>0 时是压缩，唯一 q*=s(q*)。在 A>0 且 Sbar>0 时，g''(q)>0，W 因唯一最优解可微，

\[
G'(q)=g''(q)[s(q)-q].
\tag{17}
\]

s(q)-q 严格递减，在两个端点分别非负/非正。因此固定点也是唯一能量最大点（可位于端点）。A=0 或 Sbar=0 时应直接退化到旧 QP，不应宣称 q 总是唯一。这里是数学上的求解路线；本片不新增固定点迭代运行，也不把不满足 chi>0 的情形塞进同一压缩保证。

### 5.1 普通 Jacobian 只在已证明稳定的活跃面上使用

在真实 q*、r* 处设 lambda=g''(s*)，P 是同一内层 QP 对 marginal 的稳定面 Jacobian。原严格面接口要求所有相关界和预算的互补裕量稳定；P 对称半正定且 P<=D^-1。只改变 a 时，必须同时微分能量回授：

\[
dr=P(da+\lambda v\,dq),\qquad dq=v^Tdr.
\]

故

\[
\boxed{J_a=P+
\frac{\lambda}{1-\lambda v^TPv}(Pv)(Pv)^T.}
\tag{18}
\]

分母至少 chi>0。稳定面上的 P 是 D^-1 度量约束投影，可写成 D^-1/2*(I-orthogonal_projection)*D^-1/2，因而 0<=P<=D^-1。VJP 只需原稳定面 P 对 cotangent 与 v 的作用，再加该 rank-one 项。固定 q 后直接复用原 P 会漏掉饱和风险的能量回授。有限网格选择点不是自动满足 q*=s(q*)；不能把 (18) 标成有限网格程序的精确梯度。原 `strict_rates_vjp` 的准入是保守的，遇到它拒绝的退化面也不能因本文公式而绕过其门。

等价地，非线性问题在该点的有效曲率是 D-lambda*vv^T。弱活跃面只保证方向导数时，正确问题是在

\[
\mathcal K=T_C(r^*)\cap\nabla H(r^*)^\perp
\]

上最大化 direction·w - w^T(D-lambda*vv^T)w/2。理由是对 a+t*direction 和 r*+t*w 作二阶展开：一阶可行项 gradH·w<=0，只有等号的 critical cone 能进入最优方向；二阶项正是上述严格凹二次式。固定多面体局部可行锥与统一正曲率保证方向解唯一；这并不要求方向映射对 direction 线性。旧 `rates_directional` 使用对角 D，不能原字当成这个非线性问题的方向导数。切换面、启动开关和原 hard codec 边界须分别保留。

固定约束下，其他参数变化的有效外部驱动项为

\[
da-(dD)r-\phi'(s)v\,dA+g'(s)\,dv
+g''(s)v(r^Tdv).
\tag{19}
\]

仍须通过同一个有效曲率/稳定面系统；k、u、B 若变化还需完整的约束 RHS 与乘子链，不能省略。最优值本身的 envelope 则是

\[
dJ^*=r^Tda-\tfrac12r^T(dD)r-\phi(s)dA+g'(s)r^Tdv
\tag{20}
\]

（固定 C）。这与最优 r 的导数是不同对象。A 在固定偏好比较中保持不变；若学习 A，必须单列新效用语义，不把效用偏好变化当生成质量提高。

## 6. 退化边界与真实启动费用

A=0、v=0 或所有可行能量均为0时，g=0，问题就是原 QP。单个 v_i=0 表示该坐标没有直接风险项，但它仍可通过共同预算耦合其它坐标。B=0 或所有 u_i=0 时只有零速率。phi 在能量0处光滑，不意味着原 SDE 的路径函数 sqrt(r_i) 在 r_i=0 双侧可微。

若 K>=0 是当前决策仍可避免的一次费用，且与 J 使用同一现金位置/单位，含 idle 的最优净值是

\[
N^*=\max(0,J^*-K).
\tag{21}
\]

因此已证 L<=J*<=U 给

\[
\max(0,L-K)\le N^*\le\max(0,U-K).
\]

U<=K 可证选择 idle（相等时明确 idle tie rule）；L>K 可证某个已保存候选优于 idle；区间跨 K 则未解决，不能强判。已经支付的 critic/query/controller 费用属于 sunk cost，不能因随后 idle 就抹掉，也不能放进仍可避免的 K。每个模态有不同启动费、或启动后的最小持续时间，是另一混合离散问题；本片只给单一可避免 K。

这里 idle 是本局部速率配置的零增量参考，不自动等于完整最优停止问题的 Emit。若停止给另一终端收益，仍需将真正的终端收益和 continuation 放回各自实际费用位置比较。不能因局部 J<=K 就省略整个 Bellman 的 Stop 收益或延迟成本。

原递归 NDU 的后置费用不因本局部重写而进入 F^-1 内。经过严格单调 F^-1 后，score 误差乘一次 inverse 灵敏度，真实后置 fee 的系数仍为1。本片连续 Hamiltonian 也不表示有限 h 的 C0 更新与它逐点等价，不证明共享神经网络全局训练或真实输出提升。

## 7. 精确手推反例：正 D 不足，零点局部最优也不足

下面全部是有理常数与解析不等式，没有执行数值例子，也不改变任何旧费用。

先令 x=sqrt(s)<=1/4。因为 tanh(x)<=x，

\[
\frac d{dx}(\tanh x-x+x^3/3)=x^2-\tanh^2x\ge0,
\]

所以 tanh x>=x-x³/3>=(47/48)x，且 sech²x>=15/16。将这些下界代入第1节 N' 并积分，得到 0<=s<=1/16 上

\[
-\phi''(s)\ge\frac{15}{16}
\left[\frac13\left(\frac{47}{48}\right)^2
+\frac{47}{48}\frac{15}{16}\right]
=\frac{21385}{18432}>\frac98.
\tag{22}
\]

定义 H1(r)=r-r²/2-phi(r)。H1(0)=H1'(0)=0，且该小区间 H1''>=1/8，故 H1(1/16)>=1/4096。

取一维参数

\[
A=d=\tfrac14,\quad v=k=u=B=1,
\quad a=\tfrac{1023}{4096},\quad K=\tfrac1{65536}.
\]

真实 H(r)=(1/4)[H1(r)-r/1024] 满足 H'(0)=-1/4096<0。因此 r=0 是严格局部最大点，并满足下界处的一阶 KKT 条件。然而

\[
H(1/16)\ge\tfrac3{65536}>K.
\tag{23}
\]

所以启动后正速率能胜 idle。仅用 q=0 的切线/线性风险 -As 时，内层边际 a-A=-1/4096，旧 QP 会选择0并错误地排除启动。正确严格曲率门也确实失败：d=1/4<4A/3=1/3。

这个反例同时否定“D>0 就使饱和问题凹”“一个局部 KKT 解就全局最优”“只用零能量切线足以判断是否启动”。它不否定原 QP：原 QP 在自己的二次问题上仍精确。线性替代的可用范围只能写成显式近似误差

\[
0\le g(s)+As\le\tfrac23As^2,
\]

再由实际能量范围控制，不能写成原饱和风险相同。

## 8. 当前完成状态与待实际资格

本片完成解析证明、原 QP 的 source-level 接线及条件有理证书组合器。仅执行了文件读写、身份检查和 AST/compile-only；没有导入候选、调用 `solve`、计算风险区间、求网格最优或进行新数值资格。完整新源码身份及读列表由本目录 manifest/handoff 绑定。

下一次若实现严格 primitive/全局求解器，应先固定区间范围、网格、词长、QP 次数、停止门和保全格式，保存每个上游风险原返回及每个内层 QP 全返回，再检验全覆盖 gap。稳定面微分需另有真实最优点/稳定面证据；模型层还需 a/v 来源、真实 rate 到物理状态/输出/费用的接线。以上都不是当前已运行结果。
