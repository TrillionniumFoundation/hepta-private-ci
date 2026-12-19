# TT 后同状态四动作的真实 partition 区间

本页只定义冻结 teacher 的一个有限状态 family。它不修改原训练、三次 inconclusive、joint v1 失败或 v2 编码修复；没有执行新的 CDF、LP、actor、RNG、native 或训练。目标是提供 action-value 的真实来源，然后消费既有有理赔率选择器，而不是继续测试任意 synthetic q words。

## 1. 固定来源与可观测状态

固定 actor 为 `39a098712a83959c9484a92588299a60b7d1aa37`，collector/scorer 为 `ab1ab98344b197e59ffae591afb2c5a2ec3bfba3`，teacher plan 为 `d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c`，一次训练 entry 为 `f4bb6270d3d64887a20a66021149886129a082c5`。采用其理想实数 profile：gamma=1、eta=7/10、统一资源单价 rho=1/100、固定 psi、公开输入符号决定 one-hot teacher。实际 F64 费用、sigmoid 和采样 law 的全域误差不由本页证明。

16 个输入为 {-7/8,-3/8,3/8,7/8} 的原笛卡尔积，次序不变。连续执行两次 T 后，保留状态

\[
s=(x,k=2,b=6,n_T=n,g_T=g;\ n_A=n_I=n_V=0,
g_A=g_I=g_V=g_0),\quad g_0=\log(1+e^{-7/10}). \tag{1}
\]

这里 b 是含 decoder reserve 的总剩余资源；actor 的 free remaining 为4，累计 physical time 可保留在 trace 中，但固定 psi 的未来系数、费用、decoder均不再依赖它。当前 n 是最近一次 count，不能换成累计 count 或 ever-hit 标志。

当前 family 为 n=0..7 和原九个半开 gap bins (ell,u]，范围 epsilon=10^-6 到29。原 killed/reset joint density 对每个有限 n 和 g>0 为正，两次 T 的条件核也非退化，合法 softmax 为正，因此每个开 bin 与各 n 的联合状态在 TT 前缀下可有正概率。端点没有额外原子。本页不覆盖当前 n>=8 或 gap 域外，也不声称完整预算状态覆盖。

同 prompt、同 gap 的所有通道共用冻结物理系数：

\[
\mu=.3\tanh(.05(39/40-g)+.03\tanh x_0),\quad
\sigma=.65+.03\operatorname{sigmoid}(.1\tanh x_1),\quad
t=.8+.05\operatorname{sigmoid}(.05(39/40-g)). \tag{2}
\]

这些系数不读 count 或85个 policy 参数。未访问通道没有 passive 演化。因此无需把前两次的隐藏噪声带入下一段 law；给定当前 state 后的独立增量合同仍须保持。

## 2. 第三次 policy 和终端费用

第三次 policy 真实消费1后，legal mask 为 T/A/I/STOP，V 不合法。T 再消费2，A/I 再消费3；都因剩余资源不能再付 policy+最小 refinement 而 forced-terminal，无第四次 policy。STOP 同样消费了本次 policy。decoder reserve 只消费一次。

令 h=eta*rho=7/1000。以预算势 Y(s)=exp(-h*b)Z(s) 归一化，STOP/T/A/I 完成后的未花费资源分别为3/1/0/0；它们不能被统一删去。静态 STOP bypass 的零 policy 费用不适用于这个已发生的第三次决策。

## 3. 外部 teacher 的精确乘积分解

令 a=1/(1+e^2)，o(n)=sigmoid(4*tanh(n)-2)。实际外部质量为

\[
Q_j(\mathbf n)=1-\tfrac14\sum_i(o(n_i)-1_{i=j})^2,
\quad Q_0=1-\tfrac14[(1-a)^2+3a^2]. \tag{3}
\]

这里 Q_0 指全零 count 的共同质量，不是 target index。定义

\[
A(n)=\tfrac14[(1-a)^2-(1-o(n))^2],\quad
B(n)=\tfrac14[o(n)^2-a^2],\quad D=(1-2a)/4,
\]
\[
w_t(n)=e^{-\eta A(n)},\quad w_w(n)=e^{\eta B(n)},\quad C=e^{-\eta Q_0}. \tag{4}
\]

两角色在 n=0 的权重均为1，极限分别为 exp(-eta D)、exp(eta D)。质量的平方和是加性的，因此 exp(-eta Q)=C*w_t(n_j)*prod_{i!=j}w_w(n_i)。这不是把模态输出当线性自融资资产，也不是把 policy 概率当质量。

设 r_i 是通道 i 相对 target 的角色，M_r(x,g)=E[w_r(N)|x,g]，期望包含全部 N>=0。同状态四个动作的真实 normalized partition 是

\[
q_S=e^{-3h}Cw_{r_T}(n),\qquad
q_T=e^{-h}CM_{r_T}(x,g), \tag{5}
\]
\[
q_A=Cw_{r_T}(n)M_{r_A}(x,g_0),\qquad
q_I=Cw_{r_T}(n)M_{r_I}(x,g_0). \tag{6}
\]

T 覆盖旧 count，所以 q_T 不乘旧 w(n)。A/I 保留 T count，必须乘它。target 是 T 或 V 时，A/I 同为 wrong、物理 law 相同，故 q_A=q_I；target A/I 时没有这项相等性。

由 0<=Q<=1 及剩余 slack 0..3，每个 q 属于 [exp(-721/1000),1]，从 e<3 得严格大于1/3。同状态共同正归一化不改变动作排序或 CE regret，但不能用它更换跨 prompt 的训练目标。

## 4. 原缓存到完整概率行

只读原17件：16 prompt JSON 和 result `593ab9a193a92cf5ab392d3dba66e5f9f3592d18`。源 provenance 为 primitive44ce、row c3e5、symbolic97cc、aggregator6d45；原 inventory `80955dc549b63dbb2815e045ecf37361a82a7ee6` 和 transport `fad3a81029b35e79b93d54991fefce78bcce9804`。输入 SHA 由调用者的冻结 manifest 提供，不能由文件自报认证。

每 prompt 使用 initial_row 和九个 gap_rows；它们已经给出全条件输入 gap 区间上的 P0..P7、m=mu*t、q=sigma^2*t 及 C/D 缓存。令 barrier B0=39/40，则

\[
p_8=P(N\ge8)=D(-7B_0)+
e^{2m(g+7B_0)/q}[1-C(7B_0)]. \tag{7}
\]

只复用缓存的两个 CDF 值，重新向外算 image exponential；0 新 CDF 不等于0所有数值计算。构造稿3736第7节给所有正 gap 上的统一 count tail

\[
0\le p_8\le 2\bar\Phi(10)<1/(5\,2^{50})=:d_N. \tag{8}
\]

这个界只用于未来 N>=8，依赖冻结 |mu|、sigma、t 的全域范围，不要求当前 g<=15。第九个概率不是任意遗漏罚分：同一真实 row 满足 sum_{n=0}^7 Pn+p8=1。

target tail 权重落在 [exp(-eta D),w_t(7)]；wrong tail 在 [w_w(7),exp(eta D)]。对九个未加权概率 boxes 加精确总质量1，以已有 Fraction boxed-row LP 对这些正权重求 min/max，即得 M_r 的合法包络。可再与旧 zero+weighted marginal+显式 tail、以及角色全局范围相交；空交即失败。

最终 gap 已由完整 count marginal 积掉，不能另加或丢弃 gap tail。这里不使用原候选 F 的全局3delta、不做0..7重归一化，也不把 payoff-weighted M 当概率。当前 family 未覆盖的 n/g 与未来 tail 是两个不同问题。

## 5. 支配关系只作为语义验收

非 target 且当前 count=0 的 refinement 满足 q_i>=exp(h*c_i)q_S>q_S。A/I 的 wrong 角色自动满足；T 仅在 n=0 且非 target 时满足。正 wrong count 的 T 可被新 count0擦除，因此不能一概剪枝。既有 bounded-softmax 要求每个合法动作正概率，支配关系也不允许从 legal mask 删动作。

## 6. 导向量化与有理选择器

固定 Delta=1/65535。将每个实数 q 包络的 Decimal 端点视为精确有理数，并与精确 [1/3,1] 相交后取 floor(lower/Delta)、ceil(upper/Delta)。不要先把1/3舍入成 Decimal 再宣称 floor>=21845。五槽顺序 T/A/I/V/STOP，inactive V 固定65535，mask23；所有 words 合法 u16。

Rlo=20085/1000<exp(3)<Rhi=20086/1000，T_R(q)=min_{p in P_R}p*q。分别在 lower words 使用 Rhi，在 upper words 使用 Rlo：

\[
L=\Delta T_{Rhi}(l)\le Z^*=T_{e^3}(q)
\le p_{lo}\cdot q\le\Delta T_{Rlo}(u)=U. \tag{9}
\]

p_lo 是 upper-word 选择器返回的完整分布，满足更严格赔率 Rlo，因此真实局部类可行。L>=1/3。由 (9)，该分布相对局部 exact-odds 最优的真实 CE regret 不超过

\[
\tau=\eta^{-1}\log(U/L). \tag{10}
\]

该结论只针对当前同一 state 的局部赔率集合，不证明1152状态的这些分布可由一套 shared85 同时表达。未界定的 state 不能外推全局 Bellman gap。原 fixed129terms/有限lambda候选也不参与 (9)。

复用冻结 `rational_odds_oracle.py` e335a8eed002888d9738c77beadea55c263623a6 的16个合法 corners 和 canonical tie。所有 packed/ABI words 保留 Python int 或十进制字符串，不经 JavaScript Number。host reference 与实际 native whole-u64 回值必须分别标记；未调用 native 不能声称新1152状态已通过 HIA。

## 7. 首次执行前固定规模

16*(initial+9gap)=160物理行，320个缓存 CDF 读取、160次 tail image exp；每个 gap 只求 T 角色，initial 按 A/I 所需角色复用，共168次九概率 LP/336 extrema。状态数16*9*8=1152，合法动作 q 共4608，两个赔率端点请求共2304，每请求4合法动作/16 corners。所有 count-tail、费用、role、同状态q、quantized words、selector分布及tau的实际范围应可逐行审计。

输出复用每 prompt 的 q catalog，states 只存 catalog index 与 selector记录，不能重复长端点造成无意义膨胀。任何 deadline、输入身份、概率box、域、空交或原件容量异常使整次不完整；不得丢状态、补假q或改mask。资源与原件上限由 root 在看完源码后单独冻结，不借本页授权执行。

本页给出的确定性下界只说明 q 和 local regret 表达有定义。首次实际区间宽度、selector high sets、tau 数值均未计算；原训练 accepted=false 与自然多模态未准入状态保持。
