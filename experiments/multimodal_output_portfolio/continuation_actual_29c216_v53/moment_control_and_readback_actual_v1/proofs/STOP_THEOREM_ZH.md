# moment-NDU 的真正提前停止、终止性 commit 与可验证误差界

## 0. 结论及身份范围

对下面明确的 moment-NDU 连续 driver，真正 Stop 在随机时刻结束递归与贴现。选择控制和停止的平滑验证方程是

\[
\boxed{\max\{S-V,\;V_t+\sup_{a\in A(t,x)}[L^aV+f^a(t,x,V,\Sigma^{a\top}\nabla V)]\}=0,\quad V(T,x)=g(x).}
\]

若近似 critic 的终端／障碍误差至多 \(\delta\)，全域上残差及继续域下残差至多 \(\varepsilon\)，则最优值误差为 \(\delta+\varepsilon K_\kappa(T-t)\)；由 actor 误差 \(\varepsilon_a\) 选出的可行策略和真实停止时刻有损失上界

\[
\boxed{2\delta+(2\varepsilon+\varepsilon_a)K_\kappa(T-t),\qquad
K_\kappa(s)=\frac{1-e^{-\kappa s}}\kappa\le\min(s,\kappa^{-1}).}
\]

这里 \(\kappa=\rho-\lambda>0\)。存在立即停止时，不能把 \(\delta\) 统一替成 \(\delta e^{-\kappa(T-t)}\)。若终止 commit 的选择另有误差 \(\varepsilon_c\)，策略界再加 \(\varepsilon_c\)。这些是指定算子、充分状态、可行控制类和全域残差条件下的验证定理；不是 learned world law 的证明、不是 ordinary-B 或 paid-cubic J 的定理，也不是源码已实现 stopping owner 的声明。

本包继承固定061c主仓 moment 算子与先前8c49连续尺度证明的数学身份。所有源文件、旧理论、旧 peer 与实际记录保持原字；本轮只写证明／合同，不执行科学或数值实验。

## 1. 模型、可行性和共同盒

在通常完备 Brownian 滤过上，对非空可行控制类 \(\mathcal A\)，设
\[
dX_s=b^{a_s}(s,X_s)ds+\Sigma^{a_s}(s,X_s)dW_s,
\quad L^av=b^a\cdot\nabla v+\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}D^2v).
\]
每个控制及以下选出的反馈均须有非爆炸、适应且真正可实施的解。资源、owner、未决输出或历史若影响未来，必须包含在状态中；不能仅以神经 embedding 的命名替代充分性。控制的拼接／选择闭包另列为条件，不能从共享参数自动推出。

固定 \(\rho>\lambda\ge0,\beta\ge0\)，且 \(r^a\in[-R,0]\)。driver 为
\[
f^a(t,x,y,z)=r^a(t,x)-\rho y-\lambda\log\cosh y
-\beta(\sqrt{1+|z|^2}-1).
\]
\(f_y\in[-\rho-\lambda,-\kappa]\)，对 z 的全局 Lipschitz 常数为 \(\beta\)。若
\[
S(t,x),g(x)\in[-M,0],\quad S(T,x)\le g(x),\quad
\rho M-\lambda\log\cosh M\ge R,
\]
则常数 -M、0 是随机终端 BSDE 的下／上比较函数：\(f(-M,0)\ge0\)，\(f(0,0)\le0\)。所以其解留在共同盒。这里不需要离散概率解释额外用到的 \(\beta M\le1\)；该条件将在第8节的有限 moment 备份中出现。

为使下列 Itô 验证完整，采用一组具体充分条件：b、Σ、r 在可行状态／控制上有界，候选 v 为有界 \(C^{1,2}\) 且所用导数有界，S 连续，X 连续；或逐项提供可替代这些界的真实局部化、可积性与一致可积条件。仅说“网络光滑”不足以替代这些条件。不在本包证明一般 PDE 有全局经典解。

## 2. 随机终端的定义与稳健表示

控制 a 与停止时刻 \(\tau\in[t,T]\) 的终端是
\[
G_\tau=S(\tau,X_\tau)\mathbf1_{\{\tau<T\}}+g(X_T)\mathbf1_{\{\tau=T\}}.
\]
定义
\[
Y_s^{a,\tau}=G_\tau+\int_s^\tau f^{a_u}(u,X_u,Y_u,Z_u)du-\int_s^\tau Z_u\,dW_u.
\]
这是终止而非“把 r 改成0继续到T”。将 driver 乘 \(\mathbf1_{u<\tau}\)、终端改为 \(G_\tau\) 即可嵌入固定T的 Lipschitz BSDE；\(\tau\) 后 Y 恒等于 \(G_\tau\)、Z=0。先前的加权 Picard 存在唯一性及比较证明适用于这个有界随机终端，且给 \([-M,0]\) 盒。

记
\[
I(s)=\tfrac12[(1+s)\log(1+s)+(1-s)\log(1-s)],\quad |s|\le1,
\]
\(0\log0=0\)，\(D_\lambda(d)=\lambda I(d/\lambda)\)；λ=0 时仅允许 d=0、代价0。另设
\(C_\beta(\nu)=\beta-\sqrt{\beta^2-|\nu|^2}\)，\(|\nu|\le\beta\)；β=0 同样是 singleton。于是
\[
f=\min_{|d|\le\lambda,|\nu|\le\beta}
\{r-(\rho+d)y+\nu\cdot z+D_\lambda(d)+C_\beta(\nu)\}.
\]
对于固定的 (a,τ)，有精确表示
\[
Y_t^{a,\tau}=\operatorname*{ess\,inf}_{d,\nu}
E_t^{Q^\nu}\!\left[D_{t,\tau}G_\tau+
\int_t^\tau D_{t,s}(r^{a_s}+D_\lambda(d_s)+C_\beta(\nu_s))ds\right],
\quad D_{t,s}=e^{-\int_t^s(\rho+d_u)du}.
\]
测度符号为 \(dQ^\nu/dP=\mathcal E(\int\nu dW)_T\)，故 \(W^{Q^\nu}=W-\int\nu ds\)。ν 有界、τ≤T，Novikov 条件成立。线性 driver 大于等于 f，比较给任意对手值不小于 Y；取 \(d=\lambda\tanh Y\)、\(\nu=-\beta Z/\sqrt{1+|Z|^2}\) 达等号。乘 D 后的线性方程直接给上式，所有积分在 τ 截断。外层选择为 \(\operatorname{ess\,sup}_{a,\tau}\operatorname{ess\,inf}_{d,\nu}\)，这里没有交换 sup/inf，也没有额外 Isaacs 结论。

## 3. 一个同时覆盖精确／近似验证的随机终端恒等式

对候选 v、任意 (a,τ)，令 \(\bar Y_s=v(s,X_s)\)、\(\bar Z_s=\Sigma^{a_s\top}\nabla v(s,X_s)\)，
\[
R_a[v]=v_t+L^av+f^a(t,x,v,\Sigma^{a\top}\nabla v),\quad
\Delta=\bar Y-Y^{a,\tau},\quad\Delta Z=\bar Z-Z.
\]
逐差线性化 \(f(\bar Y,\bar Z)-f(Y,Z)=A_s\Delta+B_s\cdot\Delta Z\)，可选预测系数满足
\(-\rho-\lambda\le A_s\le-\kappa\)、\(|B_s|\le\beta\)。这是差商／线段导数，不需要把真实策略改为新 adversary。

在 \(Q^B\) 下设 \(\Gamma_{t,s}=e^{\int_t^s A_u du}\)，则
\[
d(\Gamma\Delta)=\Gamma R_a[v]ds+\Gamma\Delta Z\,dW^{Q^B},
\]
所以
\[
\boxed{v(t,x)-Y_t^{a,\tau}
=E_t^{Q^B}\!\left[\Gamma_{t,\tau}(v(\tau,X_\tau)-G_\tau)
-\int_t^\tau\Gamma_{t,s}R_{a_s}[v](s,X_s)ds\right].}\tag{1}
\]
注意残差前是负号，\(0<\Gamma_{t,s}\le e^{-\kappa(s-t)}\)。在第1节具体有界条件下，ΓΔ 和残差积分有确定上界，局部鞅属于一致可积类，故可停时并取条件期望；不存在未经说明的局部鞅直接取零步骤。

## 4. 联合选择／停止的 obstacle 验证定理

定义 \(V^*(t,x)=\operatorname{ess\,sup}_{a,\tau}Y_t^{a,\tau}\)。若有满足第1节条件的 V，且
\[
V\ge S,\quad R[V]:=\sup_aR_a[V]\le0,\quad (V-S)R[V]=0,\quad V(T)=g,
\]
则任意 (a,τ) 的终端差非负、残差非正，(1) 给 V≥Y，从而 V≥V*。

再假设存在真正可行的可测反馈 a*，在继续域 C={V>S} 达到 \(R_{a^*}[V]=R[V]=0\)，其闭环 SDE 可解且控制属于原类。取
\(\tau^*=\inf\{s\ge t:V(s,X_s)\le S(s,X_s)\}\wedge T\)。连续性使提前停止时 V=S；到T时 V=g。τ* 之前残差0，(1)给 V=Y^{a*,τ*}，故 V=V*，并得到可执行的“继续时选 a*；首次触障终止”。

紧致动作集、连续目标可帮助取得可测 argmax，但不能自动保证反馈闭环存在、owner 允许 commit 或共享参数策略可逐状态拼接。若只能获得已资格的近似反馈，用下一节。若动作与扩散都受控制，不得把所有控制族悄悄替成同一固定状态过程上的一个普通 reflected BSDE。

## 5. 固定控制的 reflected BSDE 对应：明确条件性

对一个固定可行 a，若存在有界连续的 (Y,Z,K)，满足 Z∈H²、连续递增 K、K_T∈L²，且
\[
Y_s=g(X_T)+\int_s^T f^a(u,Y_u,Z_u)du+K_T-K_s-\int_s^T Z_u dW_u,
\quad Y_s\ge S(s,X_s),\quad\int_t^T(Y_s-S(s,X_s))dK_s=0,
\]
则 Y 恰为该固定控制下的递归最优停止值。证明：与任意 \(Y^{a,\tau}\) 线性化得到
\[
Y_t-Y_t^{a,\tau}=E_t^{Q^B}[\Gamma_{t,\tau}(Y_\tau-G_\tau)+\int_t^\tau\Gamma_{t,s}dK_s]\ge0.
\]
首次接触 τ* 前，Skorokhod 条件令 K 不增加；K 连续使接触点也无原子增量，终端差为0，故达等号。K_T 的 L² 与有界 B 的密度矩保证 Q 下可积，连同有界 Y 给所需一致可积。

这里证明的是对应与验证，不把一般 reflected BSDE/PDE 的存在性当作已证新结果。若已有足够光滑的固定控制 obstacle 解，可令 \(dK=-R_a[V]ds\) 直接构造；否则其存在性与正则性需独立建立。跳跃障碍／非连续路径不能无条件沿用本首次接触等式。

## 6. 真正早停的近似 critic／actor 界

给定非负 \(\delta_S,\delta_T,\varepsilon,\varepsilon_a\)，令 \(\delta=\max(\delta_S,\delta_T)\)。要求：

1. 对 t<T，\(v\ge S-\delta_S\)，且 \(|v(T)-g|\le\delta_T\)。
2. **全可行域**有 \(R[v]\le\varepsilon\)，包括停止区域；不能只在样本或继续区检查这个上界。
3. 在 \(C_\delta=\{v-S>\delta_S\}\) 上有 \(R[v]\ge-\varepsilon\)。
4. 已可实施反馈 \(\hat a\) 在该继续域满足 \(R[v]-R_{\hat a}[v]\le\varepsilon_a\)。

采用 \(\hat\tau=\inf\{s\ge t:v(s,X_s)-S(s,X_s)\le\delta_S\}\wedge T\)。它是停止时刻；连续性给提前停止时 v-S≤δS。任意策略的终端差下界 -δ、上残差≤ε，由(1)得
\[
Y_t^{a,\tau}\le v(t,x)+\delta+\varepsilon K_\kappa(T-t).
\]
所选策略在停止前 \(R_{\hat a}\ge-\varepsilon-\varepsilon_a\)，终端差上界 δ，故
\[
Y_t^{\hat a,\hat\tau}\ge v(t,x)-\delta-(\varepsilon+\varepsilon_a)K_\kappa(T-t).
\]
于是
\[
v-\delta-(\varepsilon+\varepsilon_a)K_\kappa\le
Y^{\hat a,\hat\tau}\le V^*\le v+\delta+\varepsilon K_\kappa,
\]
\[
0\le V^*-Y^{\hat a,\hat\tau}\le2\delta+(2\varepsilon+\varepsilon_a)K_\kappa.
\]
若 εa=0，即得 \(|V^*-v|\le\delta+\varepsilon\min(T-t,1/\kappa)\)。这不是把任意 loss 的期望当作全域残差；原模型、条件律、source 身份、状态充分性及 machine rounding 必须另有合法误差输入。

更紧的确定上界也可保留。定义
\[
U_\kappa(\delta,c,\theta)=\max\{\delta,\delta e^{-\kappa\theta}+cK_\kappa(\theta)\}.
\]
因为对任意随机长度 ξ∈[0,θ]，\(\delta\Gamma+c\int\Gamma\le\delta e^{-\kappa\xi}+cK_\kappa(\xi)\)，而右侧单调或常数，其最大值在端点，所以可将上界 δ+εK 换成 U(δ,ε,θ)，下界误差换成 U(δ,ε+εa,θ)，策略差界为两者之和。若 τ 被固定为T，才恢复原来终端误差的 \(e^{-\kappa\theta}\) 衰减。

## 7. 为什么终端贴现不能统一保留；终止 commit 的范围

取 ρ=1、λ=β=0、r=-1、S=g=-1/2。长度 s 的继续值为 -1+e^-s/2，立即停止最优，V=-1/2。将 S 与 g 同时加 δ∈(0,1/2]，立即停止仍最优，值恰增 δ，任意长 T 都不会把这项误差缩为 δe^-T。这是纸面反例，本包未另跑数值。

若 commit 立即结束本轮递归，给已明确定义的终端 map C(t,x,b)，包含该 profile 的一次费用与输出义务，设 S=max_b C。必须有可行、可测的 commit 选择；不能把所有 action 的值和原费用口径重写。若所选 \(\hat b\) 满足 \(S-C(\hat b)\le\varepsilon_c\)，(1) 的所选终端差上界由 δ 变为 δ+εc，故策略损失至多
\[
2\delta+\varepsilon_c+(2\varepsilon+\varepsilon_a)K_\kappa.
\]
在原 map 已扣费用后，不再往 r 或终端重复扣。此数学 terminal commit 不自动证明产品 currentness／journal／witness 已原子提交。

commit 若 reset 状态后继续，需另有干预算子 \(\mathcal M\)、真实转移／费用／rank／预算及防止无限即时干预的条件。形式上的 QVI `max{S-V,MV-V,R[V]}=0` 不等于本包已给一般 reset 定理。尤其若 M 只是1-Lipschitz即时 reset，max(M,continuation) 不自动保持继续算子的严格收缩；免费 identity reset 使障碍项恒0，是直接退化例。

## 8. 同一 moment 备份的有限停止算法与误差传播

这部分只针对原有限 moment 算子的精确实数模型。固定合法计数概率 p，child 值在 [-M,0]，βM≤1，并满足前述容量条件。原 RHS 对 child 的偏导为
\[
p_i\left[1-\frac{\beta(v_i-m)}{\sqrt{1+\operatorname{var}(v)/h}}\right]\ge0,
\]
偏导和1；隐式反函数分母≥1+hκ，所以原 \(B_h^a\) 单调、盒内 \(q_h=(1+h\kappa)^{-1}\) 收缩。

新有限停止算子只是
\[
(T_hv)(x)=\max\{S(x),\max_a B_h^av(x)\}.
\]
固定 S 不依赖 v，故 T_h 同样单调、保持共同盒且 q_h 收缩。有限 horizon 从 g 后向遍历：先计算全动作原备份，再与真实 S 比较；相等可固定选择 Stop。矩形策略类与充分状态下，这就是该有限模型的递归最优停止；stationary 有限模型按收缩迭代有唯一固定点。它没有新增 reset，也没有证明真实条件律或连续自由边界离散误差。

误差递推还要求真值与近似后续向量均留在同一 [-M,0] 盒，不能把盒内收缩偷偷用于盒外输入。如果实现的障碍误差≤δS、每次 continuation backup 误差≤εh，终端≤δT，则
\[
E_k\le\max\{\delta_S,q_hE_{k+1}+\varepsilon_h\},\quad E_N\le\delta_T.
\]
对所有可能停止层展开；各层的障碍误差只贴现到那一层，不能全部贴现到 N。用 δ=max(δS,δT) 得
\(E_0\le\delta+\varepsilon_h\sum_{j=0}^{N-1}q_h^j\)。若原 RHS 的 rate 误差≤hε，则反函数给 εh≤q_h hε，故
\[
E_0\le\delta+\varepsilon\frac{1-q_h^N}{\kappa}
\le\delta+\varepsilon\min(Nh,1/\kappa).
\]
其他 oracle／舍入／动作搜索误差必须另计，不默认包含在 εh。共享 encoder／共享参数策略不具有自动的逐状态矩形性：上式可给更大矩形控制类的上界，但不能把独立 argmax 拼接成某个既有共享参数网络。

## 9. 验证顺序与本次未执行内容

先固定算子与 utility 原点、r／费用、充分状态、admissible control 和真正终止 map；再证明共同盒、反馈可实施性与全域残差／障碍误差；随后才用上界批准 actor/critic/stop 策略。区间重叠或误差条件不明时保留未决，不能以有限案例替代全域。

本包没有运行 BSDE、PDE、finite-grid、模型、codec、native、HIA 或 commit，也没有改 main／paid-cubic／ordinary-B 源。所有新 actual 为 null。原根脚本的数值实验与本定理的解析条件分别记录。
