# 当前两层物理图的结构性全 cell 收紧

本稿只针对冻结 physical_model `2885a606…` 和 duration-compute gamma1 算子。参数仍是完整 Theta=[-1,1]^3，h=1/4、beta=1/2、P=1/2000、时间价格 C_T=1/1000，外部两请求测度各1/2。最多两次 Flow、一次严格下降 fuel 的 Reset。本文是纸面新证明和实现设计，没有执行数值、项目、模型、H 或 Git。cell v1 的 reader 超时不因本证明升级为通过；v2 的实际由根单独负责。

## 1. 两个有效坐标与完整一层公式

原 primitive 在每条历史上严格保持 T=A=a、I=V=b。写

\[
x=\frac38+\frac{\theta_3}{32},\quad y=\frac12-x,
\quad x\in[11/32,13/32],\quad y\in[3/32,5/32].
\]

动作 A 的两有效份额为(x,y)，动作 B 为(y,x)。它们对(a,b)的更新是

\[
a'=(1-\alpha_a)a+\alpha_a\eta,\qquad
b'=(1-\alpha_b)b+\alpha_b\xi,
\quad(\eta,\xi)=(0,0),(1,0),(0,1),(1,1).
\]

四原子 law 为

\[
p(r)=(r,\tfrac12-r,\tfrac12-r,r),\quad
r_A=\tfrac3{16}+\tfrac a8+\tfrac{\theta_2}{128},\quad
r_B=\tfrac3{16}+\tfrac b8+\tfrac{\theta_2}{128}.
\tag{1}
\]

所有可达状态有 r∈[23/128,41/128]。物理状态不依赖 theta2；law 才依赖它。外部请求测度没有变动。

当 n=0 时，Stop 值为 S(raw)=-1+(raw_a+raw_b)/2-P。Reset 保留 raw，之后只能 Stop，额外付 P，故严格比 Stop 差 P。这是全参数域的支配证明，不是中心标签推测。

因此 n=1 的每个 Flow 的 optimal children 都是 Stop。令 u=alpha_a/2、v=alpha_b/2、U=u+v=1/4，并定义

\[
C=-1+\frac{(1-\alpha_a)a+(1-\alpha_b)b}{2}-2P.
\]

扣除真实 post fee 和 terminal Stop fee 后，四原子净值恰为

\[
Y=C+u\eta+v\xi-P\eta\xi.
\tag{2}
\]

其中最后的 -P eta xi 是原子11比其余原子多一个 post 单位，不可删除。两 Bernoulli 边际仍各为1/2，E[eta xi]=r，故

\[
m=C+\frac U2-Pr,
\quad V=\frac{(u-v)^2}{4}+r(2uv-PU+P^2)-P^2r^2.
\tag{3}
\]

式(3)可直接由四项有理和展开，或由 eta²=eta、xi²=xi 和上述三个矩推得。各原子顺序固定，不交换不同费用。

这个一层 Flow 的真正风险值为

\[
F_{\alpha}(a,b)=-P-hC_T+m-h\beta(S-1),\qquad S=\sqrt{1+V/h}.
\tag{4}
\]

其净值跨度是 U-P=499/2000，因为 u,v>0 且 max(u,v)≤13/64<U-P。因此 beta*span<1，signed 公式确等于 G+；这里不是未经支持资格以 G0 代替 G+。

## 2. 一层最优值的三个结构命题

### 2.1 条件 law 增强相关性严格降低单 Flow 值

对固定 a,b、份额和原费用，

\[
V_r=2uv-PU+P^2(1-2r)>0,
\quad F_r=-P-\frac{\beta V_r}{2S}<0.
\tag{5}
\]

严格号可用有理下界核：2uv≥39/2048、PU=1/8000，且 r<1/2。故增加 theta2 在冻结一层状态下既提高额外11费用的期望，也提高风险项；并不改变无费用 terminal quality 的条件均值。这是 law 与质量含义的区分。

### 2.2 最后一层 Flow 把较大份额给较小坐标

交换 A/B 只交换 u,v，故(3)中除 r 外的方差系数相同。同时

\[
C_A-C_B=-\frac{x-y}{2}(a-b),\quad r_A-r_B=(a-b)/8.
\]

由(5)：a<b 时 F_A>F_B，a>b 时 F_A<F_B，相等时两者相等。严格 margin 至少

\[
|a-b|\big((x-y)/2+P/8\big).
\tag{6}
\]

若某完整 cell 上 a-b 的区间严格同号，可以在该 n=1 节点证明一种 Flow 从不最优；若区间穿过0，两动作必须继续保留。该支配没有读取最优标签作为在线输入。

### 2.3 对物理坐标的单调性与 Lipschitz 界

以 A 为例，selected 坐标是 a。直接微分(4)：

\[
\partial_a F_A=\frac{1-x}{2}-\frac P8-\frac{V_r}{32S},
\qquad \partial_bF_A=\frac{1-y}{2}.
\tag{7}
\]

用 0<V_r≤1/32+P²、S≥1，有

\[
\partial_aF_A\ge19/64-P/8-(1/32+P^2)/32>0.
\]

两偏导都小于1/2；B 同理交换坐标。费用常数不依赖 a,b。

当前所有可达 n=1,k=1 节点 b_budget≥5，k=0 节点 b_budget≥4，因此全部一层动作及其终端 Stop 均合法。一层最优值不再随这些可达 budget 数字改变，虽然完整账本仍必须保留。固定 origin、theta2、theta3 时，raw=z 的最优 continuation 是

\[
H_k(a,b)=\max\{S(a,b),F_A(a,b),F_B(a,b),
\;\max(F_A(origin),F_B(origin))-P\text{（仅 }k=1\text{）}\}.
\tag{8}
\]

Reset 后直接 Stop 比原 Stop 差 P，已严格支配，故(8)保留了所有真正可能最优的选项。最后一项对 a,b 为常数。由(7)、Stop 的偏导1/2和有限 max，H_k 分别对 a,b 单调且为1/2-Lipschitz。切换处不需要普通导数。若 raw≠z，Stop 使用 raw，不能偷换为 S(z)；(8)只在随后根四原子确有 raw=z 时使用。

## 3. 所有 optimal 行的新净值振幅 499/2000

考虑 n=2 的任一 Flow。两个有效坐标的四后继为(a0,b0)、(a0+alpha_a,b0)、(a0,b0+alpha_b)、(a0+alpha_a,b0+alpha_b)。四 child 的 raw=z，同一 origin 和 fuel；上述 budget 门保证其一层最优函数为同一个 H_k。写对应值 H00,H10,H01,H11。由(8)，

\[
H00\le H10,H01\le H11,
\quad H10-H00\le\alpha_a/2,\quad H01-H00\le\alpha_b/2,
\]
\[
H11-H10\le\alpha_b/2,\quad H11-H01\le\alpha_a/2,
\quad H11-H00\le1/4.
\tag{9}
\]

真正净 child 是 `(H00-P,H10-P,H01-P,H11-2P)`。逐对检查：相对00的10/01差至多 alpha_a/2、alpha_b/2；11−00∈[-P,1/4-P]；10−11和01−11都至多P，而相反方向由相应单坐标增量减P控制；10与01的差至多max(alpha_a/2,alpha_b/2)。因此

\[
\operatorname{span}(V^*_{child_i}-post_i)
\le D_*:=\max(P,\alpha_a/2,\alpha_b/2,1/4-P)
=\frac{499}{2000}.
\tag{10}
\]

n=1 的同一结论已由(2)直接得到；n=0 没有 Flow。故(10)覆盖当前完整图的每个 optimal Flow 行、每个 theta∈Theta。

**范围至关重要：** 这个收紧使用四个 child 都由同一个最优一层函数 H_k 取值。四个任意不同的 own 子策略可能破坏(9)，不能把 D_* 填到任意固定 own 表、近似数组或残差线段。旧803/800共同域仍用于那些未经本命题资格的对象。中心数值继续用真正 G+；区间端点向量如果因跨 theta 包围而跨度超过 D_*，也不能据此擅称该端点核全支持。

对真实 optimal 行，(10)给出更强合法密度范围

\[
\frac{3501}{4000}\le q_i/p_i\le\frac{4499}{4000},
\quad \sum_iq_i=1,
\tag{11}
\]

以及 law 余切振幅

\[
\operatorname{span}\psi\le M_*:=D_*(1+D_*/4)
=\frac{4241001}{16000000}.
\tag{12}
\]

这里先使用全支持资格：固定真实 m、S 时，f(v)=v-beta(v-m)^2/(2S) 在真实值区间上的导数至少1-beta*D_*>0。因此 psi 的最大和最小确在最大和最小 v 端点取得；两端相减才给出(12)的振幅界。q 是 continuation 导数，psi 是概率切向余切，两者仍不可互换。

## 4. 两个全域支配关系及终点方向界

### 4.1 根 Reset 可全域严格删除

原根 z 已等于 origin，Reset 不改 raw 或 clock，只减少 fuel/budget 并付 P。将任意根 Reset 后的可行策略嵌入未 Reset 的根，直接执行该策略的第一个 Stop/Flow，并在以后忽略额外 fuel 和预算。所有状态、law、费用和质量相同，只有初始 Reset 费用被省去。gamma1 的现金等变性保证值增加恰好 P。故根 Reset 比全最优值至少差 P。

这是完整 history policy 的嵌入，不声称某共享神经 actor 自动能执行这种策略。n=1 的 Reset 可能恢复有利状态，不能一起删除。完整实际图和账本仍可保留；这里只允许上界算法使用严格支配证书。

### 4.2 terminal quality 的共享参数方向界

设 origin 坐标和 c=a0+b0，差 delta=a0-b0；两个请求分别有 c=1/2、3/4，delta分别落在[-1/16,1/16]、[3/16,5/16]。令 d=x-y∈[3/16,5/16]。

对 theta1，连续两次相同动作时，质量导数绝对值为

\[
|(1-x)^2-(1-y)^2|/64=3d/128\le15/2048.
\]

AB/BA 两次不同动作的 retention 乘积相同，该方向的质量导数为0；仅一次 Flow 的界为 d/64≤5/1024。Reset 后最后一次 Flow 重新从同 theta origin 开始，或者保留先前 raw，均不超过两步共同界。初始 raw 的导数为0。因此所有完整历史的 Stop 质量满足

\[
|\partial_1g|\le15/2048,\qquad \partial_2g=0.
\tag{13}
\]

对 theta3，x'=1/32、y'=-1/32。两次 AA 的 `64*partial_3 g` 等于

\[
dc-\tfrac32\delta+(\tfrac12-d)\eta_1+\eta_2
 -(\tfrac12+d)\xi_1-\xi_2.
\]

其绝对值至多 `3/2+|3delta/2+d(1-c)|`，对两请求共同至多131/64；BB交换坐标给同界。两次 AB 或 BA 的绝对值至多 `2+d(1-c)≤69/32`，故

\[
|\partial_3g|\le69/2048.
\tag{14}
\]

仅一次 Flow 的上界为 `(1+|delta|)/64≤21/1024`，Reset 保留／重置分支同样不超过(14)。这逐历史证明了终点界，不从有限采样最大值外推。

law 的旧 theta1/theta2 L1 界仍成立：每次 Flow 分别≤1/64、1/32。theta3可更紧：第一个 Flow 前 z=origin，故该 law 的 theta3 导数为0。第二个 Flow 前若刚 Reset，导数仍为0；否则只经过一次 Flow，

\[
|\partial_3z_m|=|e_m-origin_m|/32\le25/1024,
\quad \|\partial_3p\|_1\le25/2048.
\tag{15}
\]

所以每条路径至多一个 theta3敏感 law；不能把它按两次 Flow 各加一次。

## 5. 可直接替换旧统一L的更紧全盒定理

**定理。** 对当前完整 optimal 值 J*，允许所有合法 history反馈以及 Bellman 动作切换，有

\[
|J^*(\theta)-J^*(\eta)|\le
\sum_{j=1}^3\widetilde L_j|\theta_j-\eta_j|,
\tag{16}
\]

其中

\[
\begin{aligned}
\widetilde L_1&=15/2048+M_*/64=11741001/1024000000,\\
\widetilde L_2&=M_*/32=4241001/512000000,\\
\widetilde L_3&=69/2048+25M_*/4096=92561001/2621440000.
\end{aligned}
\tag{17}
\]

证明不能使用“所有任意策略都满足D_*”这个错误前提。正确路线如下：父定理先已给 optimal 数组全盒 Lipschitz；沿每条坐标线它们绝对连续。几乎处处可对活动分支写链式，真实 optimal continuation 行满足(10)，因而 q非负且和1，直接 law 项受 M_*||dp||_1/2 控制。有限 max 的几乎处处导数由活动动作导数控制；不在并列点强行求普通导数。沿有限 rank 递推，q传递形成概率质量，Reset单位传递，Stop终止；每条路径至多两个 Flow、一次 Reset。

theta1的 law 项至多2*M_*/128=M_*/64；theta2至多2*M_*/64=M_*/32；theta3由(15)只有一次，至多25M_*/4096。加上(13)(14)的终端项，再以固定mu平均，不放大界。最后沿盒内坐标折线路径积分得到(16)。

这三个常数逐坐标小于旧统一L。它们仍是全Theta的解析界，而不是只在现有九个中心成立。由已完整准入的中心 optimal upper 与 own lower，可在**不生成新图、不新求根**的保存算术层重新计算

\[
\widetilde U_C=\min(0,\widetilde U_{parent},U_c+\sum_j\widetilde L_jr_j).
\tag{18}
\]

全 cover 保持原样，parent 继承必须重新按同一树顺序核；新结果仍报告真实 gap/HOLD。若原 producer或reader未完整通过，不得拿其失败前缀充作已准入中心输入。

## 6. 局部上界可先绕过粗 TV 项

### 6.1 对 law 坐标 r 的凸性给出精确端点最大化

对固定净值向量 w，真正 G+(p,w) 对 p 为凸函数，含概率约束截断的情形也成立。一个直接证明使用鲁棒球形式：可行集由 q≥0、sum q=1、tau≥0 和

\[
\sum_i q_i^2/p_i+h\tau^2\le1+h\beta^2
\]

给出，目标是 q·w+h beta-h tau。透视项 q_i²/p_i 对(q_i,p_i)联合凸，故混合两个最优可行点给混合 p 下的可行点和目标均值，从而 G+(p_mix,w)≤混合的两个值。p=0时采用闭透视定义；当前 law 实际严格为正。

现在某 cell 上 r∈[r_l,r_u]，每个真实 optimal child 净值属于[a_i,b_i]。全域单调性与上述凸性给

\[
G^+(p(r(\theta)),w(\theta))
\le\max\{G^+(p(r_l),b),G^+(p(r_u),b)\}.
\tag{19}
\]

因此全 cell Flow upper 可由两个真实 G+ endpoint 核给出，不必另加 M*TV 惩罚。r 与 w 的相关性被放松，可能变松但仍合法。这不是假设最优值对 theta 凸，也不是只取八个 theta 角点的值。

**不能反向误用：** 凸函数的最小值不必在端点，所以 `min(两端点)` 不是对应 lower。首版可以用共同状态域下界、Stop lower 或独立有效的 TV／切线 lower；只有 upper 进入(19)。任何端点向量 b 的跨度可能超过真实 D_*，其数值必须继续用完整概率约束核，不能以(10)强行套 signed 公式。

### 6.2 物理 polynomial 的全 cell 范围可以精确求出

对每个固定历史，origin 对 theta1 仿射，alpha 对 theta3 仿射，Reset 回 origin，最多两次 Flow。因此所有 z/raw 的坐标多项式均可写为

\[
\sum_{i=0}^1\sum_{j=0}^2 c_{ij}\theta_1^i\theta_3^j,
\tag{20}
\]

完全不依赖 theta2。对任一 theta3，该式对 theta1 仿射，因此在 theta1 的两端之一取得最值。固定这两端后，只剩一个有理二次多项式；检查 theta3 两端和区间内的有理 stationary 点 -B/(2A) 即得到精确 scalar 范围。A=0时只查端点，不除0。这是解析多项式极值，非有限点采样外推。

仍可 Flow 的节点之前最多经过一次 Flow。其 selected z 至多是 theta1/theta3 的双仿射式，加上 theta2/128 后的 r 是三变量 multi-affine，故在 cell 八角点取得上下界。其概率导数也可由完整系数直接精确包围。

质量 g=-1+(a+b)/2 必须先在系数层相加，再求范围，以保留 origin 中 theta1 正负抵消。先对 a/b 分别取盒再相加会安全但更松。reader 应独立从局部乘法和 Reset/raw 关系重建系数；不信任 producer 的系数或“角点全覆盖”标签。

将(20)物理精确范围、n0/n1结构、(19)的四原子 law 上端、共同值域及严格支配结合，按rank后向给每格的 interval upper。最后与(18)、旧已验parent upper取min；每一项都须独立有效，空交拒绝。该路线不需要先实现通用LP，仍直接改善连续全覆盖证书。

## 7. 可以证明的导数符号与不能越过的边界

### 7.1 theta2：一层确定，根两层仍需检查

一层 F 的 theta2 导数为 F_r/128<0，Stop不依赖 theta2，Reset回 origin 的一层值同样不增；固定物理 history 的 n=1 optimal 值因而对 theta2 不增。

对根四个净 child 值，定义 u=w10-w00、v=w01-w00、d=w00-w10-w01+w11。利用对称边际，

\[
m=w00+(u+v)/2+rd,
\quad V_r=2uv+d(u+v)+d^2(1-2r),
\]
\[
\partial_rG^+=\psi00-\psi10-\psi01+\psi11
=d-\frac{\beta}{2S}\{2uv+d(u+v)+d^2(1-2r)\}.
\tag{21}
\]

因此根动作的总 theta2 导数是 `sum q_i*partial_2 V*_child_i + (partial_r G+)/128`。第一项非正；若某 cell 能把(21)的 upper 证为非正，则该动作在该 cell 上也不增。对所有可能最优动作都成立时，Bellman max 同样不增；否则必须继续保留 theta2 全范围，不能由一层结论直接删掉该轴。

一个诊断说明为何单调 child 和小振幅还不够：取固定四值 `(-1/5,-3/20,-3/20,-9/100)`、r=1/4，则 u=v=1/20、d=1/100、V_r=121/20000，beta=1/2、S≥1给

\[
\partial_rG^+\ge1/100-121/80000=679/80000>0.
\]

该向量的跨度11/100很小且按坐标递增；可扩展为局部单调、分别1/2-Lipschitz的 continuation。这只是反驳“上述两项一般结构已足够”的纸面反例，不声称它是本原语实际产生的 root 行。当前图的更强符号仍应靠完整真实(8)／(21)的 cell 证书证明。

### 7.2 theta3：均衡状态和失衡状态的方向可以相反

对冻结一层 a,b，最好的 Flow 将高份额 x 给 min(a,b)。保持选中坐标 law r 不变而对 x 微分，

\[
\partial_xF_{best}=\frac{|a-b|}{2}
-\frac{\beta}{2S}\frac{(x-y)(1-2r)}4.
\tag{22}
\]

均衡 a=b 时严格为负：进一步不均分只增风险。若 `|a-b|≥beta*(x-y)*(1-2r)/(4S)` 则非负。可用有理区间对该门给严格 sign；例如右侧在全域至多205/8192。因此不能从一个固定策略在中心的 theta3 梯度宣布整个盒向同一方向改善。

在 n=1 history 中，a,b 往往已依赖 theta3。其**总**导数还要加(7)乘真实 a/b 总方向；(22)只是冻结物理状态的直接份额项，不能取代总链式。

### 7.3 对称性也有严格范围

第一个请求的 raw0 两坐标相同。交换 a/b、A/B、10/01历史，把 theta1换成-theta1，保留 law、费用、clock和质量，建立完整策略类的一一对应。因此第一请求 optimal 值是 theta1 的偶函数。第二请求 raw0 不对称，整个两请求目标不据此变成偶函数；固定 Q4 own 策略也不自动具有这个对称性。

上述 sign、对称和支配都是全 cell 证明的候选工具。当前没有新的 sign 实际、没有新参数选择或训练改善。最优值允许 max 切换；无论局部导数多小，都不得替代完整 cover、可行 own lower 和真实剩余gap。
