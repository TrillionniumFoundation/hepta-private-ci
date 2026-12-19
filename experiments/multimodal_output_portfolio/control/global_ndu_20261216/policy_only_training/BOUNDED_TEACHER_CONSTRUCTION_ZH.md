# 受限 85 维 teacher 策略的显式构造与确定性判号接口

## 1. 已闭合的构造与尚待判定的收益

本页给出原 85 维 policy 类内的一个有限参数候选：33 个非零整数系数，其余 policy 系数为零，62 个环境/encoder/decoder 参数保持冻结。对原训练和 heldout 两个 prompt 网格，候选到一个仍然随机的饱和 softmax 策略具有统一路径似然误差界。

尚未证明这个候选优于 static STOP。剩余判断被缩成：28 条合法终止动作骨架、有限 count 求和、最多二维 gap 积分及明确遗漏尾界。本文没有运行新的采样、训练、模型或数值积分，不改变已冻结的一轮 SGD、seed、样本数或接受规则。新候选不是那一轮 SGD 的替换或额外参赛者。

固定源码和目标：

- actor：39a098712a83959c9484a92588299a60b7d1aa37；
- initial-gap law：607ec103d97a4abb6fa4805a658b5abbfb5fc996；
- [ONE_ROUND_PLAN_ZH.md](ONE_ROUND_PLAN_ZH.md)：d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c；
- 可测确定策略的已有存在性证明：2419154c4476ae877d37ffbaff97223adf0e949e；
- 有界 logits 的表达类限制：dbe19dccdefd8d427f8ff44b7bee019111f4a249。

使用上述计划的恒定 eta=7/10、gamma=1、固定外部 one-hot 平方对齐质量和全部原费用；这是 joint-root entropic NDU 子类。理想连续 Brownian/reset law 与实际 F64 sampler 的误差仍是不同问题。本文不把一般 recursive NDU 或自然四模态质量纳入结论。

## 2. 直接位于原参数布局内的构造

原 feature 的前两维为 z=tanh(x)；第 10..13 维为 tanh(n_i)，n_i 是各通道最近一次的 count。令

\[
C=\sum_{i=0}^{3}\tanh n_i,\qquad \tau=11/25.
\]

四通道对应输入象限的符号向量为
s_0=(-1,-1), s_1=(-1,1), s_2=(1,-1), s_3=(1,1)。给定斜率 lambda，设置 raw logits

\[
r_j=\lambda(s_j^\top z-\tau-4C),\quad j=0,\ldots,3,
\qquad r_{\mathrm{STOP}}=\lambda(C-1/2).                 \tag{1}
\]

实际 logits 继续使用原源码的 ell=(3/2)tanh(r)，合法 mask 和收费全部不变。lambda=500 时，16×5 policy 矩阵的非零行为：

| feature 行 | TEXT | AUDIO | IMAGE | VIDEO | STOP |
|---|---:|---:|---:|---:|---:|
| 0 | -500 | -500 | 500 | 500 | 0 |
| 1 | -500 | 500 | -500 | 500 | 0 |
| 10、11、12、13，各行 | -2000 | -2000 | -2000 | -2000 | 500 |
| bias | -220 | -220 | -220 | -220 | -250 |

其余行全零，共 33 个非零系数；按原 row-major 布局填入 theta[42:127]。候选不读取外部 target tensor；输入象限本身是部署可见信息，构造使用的是已声明 teacher 与输入的关系。

这不是“曾经命中就吸收”。最近正 count 可在一次泄漏 refinement 后被新 count=0 覆盖，之后策略重新进入 C=0 模式。若 C=0 而 target action 因预算不合法，饱和极限在其余合法动作间为 uniform；不能补造确定 STOP。

## 3. 两个网格上的统一 raw margin

在 0<=x<=7/8 上，

\[
x-x^3/3\le\tanh x\le x-x^3/3+2x^5/15.                 \tag{2}
\]

下界来自 tanh(x)<=x 后积分 tanh'(x)>=1-x^2；再用该非负下界平方，积分 1-(x-x^3/3)^2 并丢弃负的七次项得到上界。

C=0 时，正确象限的投影至少为

\[
2\tanh(1/4)\ge47/96.
\]

错误象限最大的两个候选分别满足

\[
\tanh(3/4)-\tanh(1/4)\le3043/7680<2/5,
\]
\[
\tanh(7/8)-\tanh(3/8)\le29709/81920<2/5.
\]

因此 (1) 内括号的绝对值统一大于 m=1/25：正确 action 为正，其余 refinement 和 STOP 为负。若 C>0，则整数非负 count 给 C>=tanh(1)>3/4；STOP 括号大于 1/4，全部 refinement 括号小于 2-11/25-3=-36/25。结论覆盖两个网格上所有可能 count 历史，包括较大 count，并不要求 gap 有界。

定义 pi_infinity：将这些非零 raw 符号替换成合法 logits ±3/2，仍按原 mask 做 softmax。这是一个明确的随机策略，最优偏好动作概率仍受 e^3/(e^3+K-1) 限制。

## 4. 有限参数到饱和随机策略的统一误差

对任意合法历史与 action，

\[
|\ell_\lambda-\ell_\infty|\le d_\lambda
=3e^{-2\lambda m}.
\]

log-sum-exp 对 infinity norm 为 1-Lipschitz，故
|log pi_lambda(a|H)-log pi_infinity(a|H)|<=2d_lambda。B14 在支付 init 和 decoder reserve 后只有 10 单位，且每次 refinement 至少连同 policy 消耗 3 单位；实际 paid decision 最多 3 次。因此共同历史坐标下

\[
e^{-\varepsilon_\lambda}
\le {dP_\lambda\over dP_\infty}
\le e^{\varepsilon_\lambda},\qquad
\varepsilon_\lambda=6d_\lambda.                       \tag{3}
\]

条件 physical law 对给定历史/action 不依赖 phi，故没有额外 dynamics ratio。强制终止没有 policy factor。对同一正有限 trajectory partition Z，(3) 给

\[
|\mathrm{CE}_\eta(\pi_\lambda)-\mathrm{CE}_\eta(\pi_\infty)|
\le\varepsilon_\lambda/\eta.                          \tag{4}
\]

lambda=500 时 epsilon_lambda=18e^-40。还可完全有理地取

\[
\varepsilon_\lambda<\alpha={9\over2^{55}}.             \tag{5}
\]

因为 e>8/3 且 3^5<2^8，所以 e^40>2^56。于是任意正归一化 partition F 满足

\[
(1-\alpha)F_\infty\le F_{500}
\le {F_\infty\over1-\alpha}.                          \tag{6}
\]

这些是实数策略的界；整数参数可精确存储并不证明浮点 tanh、categorical 或 reset sampler 的统一数值误差。

## 5. 精确待判目标与全部终止骨架

记 a=sigmoid(-2)，o(n)=sigmoid(4 tanh(n)-2)。static STOP 的初始质量 Q_0 与 prompt 象限无关，净回报 R_0=Q_0-.04 为常数。对 target j，

\[
Q-Q_0=A(n_j)-\sum_{i\ne j}B(n_i),
\]
\[
A(n)=\tfrac14[(1-a)^2-(1-o(n))^2],\qquad
B(n)=\tfrac14[o(n)^2-a^2].                            \tag{7}
\]

令 c 为 init/decoder 以外、已实际支付的 policy/refinement 费用。终端归一化权重为

\[
w(n,c)=\exp\{\eta c-\eta(Q-Q_0)\}.
\]

fixed-policy 递归先按原预算判 forced terminal；否则先收 .01 policy fee，再以 pi 选择 STOP 或合法 refinement，所选 refinement 再收原 fee 并按完整 count/gap law 更新。所有转移均为正期望，终端值为 w。decoder 只实际支付一次，其与 static 相同的 .02 已抵消；不能重复收费或省掉显式 STOP 的 policy fee。

对任一固定 16 点 prompt 网格 X，

\[
F_\pi={1\over16}\sum_{x\in X}E_\pi[w\mid x],\qquad
\mathrm{CE}_\pi-\mathrm{CE}_{static}=-\eta^{-1}\log F_\pi. \tag{8}
\]

训练网格与 heldout 网格分别求 (8)。不得把它替换成平均 conditional CE。

全部动作骨架可由整数预算直接列尽：

| 终止形式 | 数目 | 原因 |
|---|---:|---|
| 第一次 paid STOP | 1 | 尚未 refinement |
| 一次 refinement 后 paid STOP | 4 | 第二决策全部四通道仍合法 |
| 两次 refinement 后 forced terminal | 11 | 两次 channel cost 之和>=6 |
| 两次 refinement 后第三次 paid STOP | 5 | 两次 channel cost 之和<=5 |
| 三次 refinement 后 forced terminal | 7 | TTT、TTA、TTI、TAT、TIT、ATT、ITT |

总计 28。B14 下不会到第四次 policy decision，H4 guard 不是这些路径的终止原因。

## 6. 精确 law 与至多二维积分

某段的常系数由本段进入 gap g 和 prompt 按冻结 actor 计算，b=39/40，q=sigma^2 h。令 phi_q 为 N(0,q) 密度，d=nb+g，z=d-u-mu h。源码对应的理想 joint density 为

\[
p_n(u)=\phi_q(z)(1-e^{-2du/q}),\quad n=0
\ \text{或}\ (n\ge1,\ u\le b),                        \tag{9}
\]
\[
p_n(u)=\phi_q(z)e^{-2d_0(u-b)/q}
(1-e^{-2b(u+d_0)/q}),\quad n\ge1,\ u>b,
\quad d_0=(n-1)b+g.                                  \tag{10}
\]

两段在 u=b 分界；确定性积分应在此处分开。count marginal 可直接使用 first-passage CDF

\[
F(s)=\bar\Phi((s-\mu h)/(\sigma\sqrt h))
+e^{2\mu s/\sigma^2}\bar\Phi((s+\mu h)/(\sigma\sqrt h)),
\]
\[
P(N=0)=1-F(g),\quad
P(N=n)=F(g+(n-1)b)-F(g+nb),\ n\ge1.                   \tag{11}
\]

后续物理参数依新 gap 改变；重访不能沿用首次命中率，也不能把 count law 改成 Bernoulli。

本候选和 pi_infinity 均只读 prompt 和 counts，不读 gap；decoder 也只读 counts。故一个 channel 的 gap 只有在同一路径后来再次访问该 channel 时才需保留。最后一次 refinement 的 gap 可用 (11) 积掉；TTT 最多保留前两次 gap，其他骨架最多一次。这给至多二维的真正连续积分，而非忽略状态依赖。

## 7. 可机械核查的遗漏尾界

以下只是积分区域的误差账本，不改变采样 law。保留每次 count=0..7；仅对以后需要重访的 gap 保留 epsilon<=u<=G_k，其中

\[
\epsilon=10^{-6},\qquad (G_1,G_2,G_3)=(15,29,43).
\]

冻结 actor 在所有 gap 上满足
|mu|<3/10、13/20<sigma<17/25、4/5<h<17/20，
所以 q>1/3、sigma sqrt(h)<63/100、|mu|h<51/200。

**大 count。** N>=8 要求本段最大增量至少 g+7b。扣去最大正 drift 后，标准 Brownian 最大值阈值大于
(7b-51/200)/(63/100)>10，因此每段概率<=2 barPhi(10)。

**大 gap。** 令 B=sup_{0<=s<=1}|W_s|。直接由 running maximum/reset count 的定义，

\[
U'\le\max(b,g)+2|mu|h+2\sigma\sqrt h\,B
<\max(b,g)+.51+1.26B.                                \tag{12}
\]

初始 g<.404。B<=10 时，三段分别落入上述 G_k；每段上尾由 reflection union bound 给 <=4 barPhi(10)。未访问 channel 不演化，其旧 gap 上界更小。

**接近零的 gap。** 在尚未丢失的前缀上 g<=43。若 n<=7、0<u<epsilon<b，则 d<50，(9)、q>1/3 和 phi_q<=1 给 p_n(u)<=300u。八个 count 求和并积分，每段遗漏概率<=1200 epsilon^2。

最多三段，union bound 给

\[
P(\text{被省略的区域})
\le\delta_{\rm dom}
=3600\epsilon^2+18\bar\Phi(10)
< {9\over2500000000}+{9\over5\,2^{50}}.                \tag{13}
\]

这里用 Mills bound barPhi(10)<=phi(10)/10<2^-50/10。只截去会重访的 gap 时，被省略事件是上述事件的子集，仍用同一保守界。其余 gap 按完整 marginal 积分，不增加维度。

额外费用 c<=.10，Q,Q_0∈[0,1]，因此 0<w<=e^.77<3。被省略部分对 F 的贡献至多 3 delta_dom。若对保留域得到合法向外积分包络 [L_tr,U_tr]，

\[
F_\infty\in[L_{\rm tr},\,U_{\rm tr}+3\delta_{\rm dom}]. \tag{14}
\]

所有省略概率都以正质量误差计回；没有重归一化、clip、删去失败样本或将 count tail 当成概率零。

## 8. 一次确定性判号需要做什么

为本候选证明真实类内正收益，充分条件是

\[
U_{\rm tr}+3\delta_{\rm dom}<1-\alpha.                 \tag{15}
\]

由 (6)、(8)，这会同时给有限 lambda=500 候选的严格 CE 下界。若 (1-alpha)L_tr>1，则可判该有限候选劣于 static；这不证明整个 85 维类无法获益。区间跨过 1 则如实未能判定。

未来一次确定性验证应在首次运行前冻结：两个原网格、28 骨架、count 0..7、epsilon/G_k、候选系数、原费用、所有数值 primitive 的向外误差、积分细分规则及硬工作量上限。n=0..7 后每 prompt 至多 4641 条 count/action 组合；可按递归共享子表达式。至少需要：

- 对 exp、tanh、sqrt、normal tail 的真正区间包络；
- 在 u=b 处分段，并对至多二维紧域给有残差的积分包络；
- 将所有 coefficient、policy probability、density 和求和舍入包含在 [L_tr,U_tr]；
- 达到工作量上限后允许返回 inconclusive，不改 theta、grid、费用或截尾范围再试。

Gauss 32/64 相合、较高精度重算或 Monte Carlo 误差条本身都不能替代这一积分残差证明。本文未声称上述 interval implementation 已存在或已执行。

首次命中率的解析下界可以收紧：sigmoid 的 1/4-Lipschitz 性给初始 sigma>21259/32000，且 h>33/40；与 g<101/250 联合有 g/(sigma sqrt h)<67/100。由 mu>0 及
e^-y<=1-y+y^2/2，

\[
P(N\ge1)>
1-\tfrac45\{t-t^3/6+t^5/40\}
=\tfrac12+{2102224679\over1500000000000},
\quad t=67/100.                                      \tag{16}
\]

这仍不足以替代 (14)：重访时 gap 与下一次命中率相关，正 count 也会被覆盖；wrong-channel 泄漏带来的质量损失和所有后续 policy 费用都要保留。把所有重访命中率仅放宽到 [0,1] 可建立保守的有限状态上界，但它丢失了当前所需的续接信息。本文不据这种放宽宣称正或负收益。

## 9. 本次新增结果与执行边界

新增的是原类内的显式有限候选、两网格统一 margin、路径似然到 CE 的误差、以及全合法终止树的可验证 partition 判号合同。原可测确定策略的存在性不再被直接代入 bounded-softmax 类。

上述系数和有理常数仅做了源码阅读与纯整数代数核对；没有新增 rollout、oracle cohort 或数值积分。原 512→一步 SGD→独立 heldout 的一次真实训练继续按原计划执行，其收益与本构造的收益是分别需要证据的命题。
