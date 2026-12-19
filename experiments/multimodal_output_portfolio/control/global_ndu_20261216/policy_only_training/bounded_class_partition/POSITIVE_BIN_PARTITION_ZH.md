# 受限 teacher 候选的正分箱算子与精确有限聚合

## 1. 目标与本次状态

固定构造稿 3736c521fb499dacdf4317bab1a2a0044112aadb、33 系数 spec e0c7e6ba4d206f49d80087a2fd2826401fa26883、actor 39a098712a83959c9484a92588299a60b7d1aa37 和 joint law 607ec103d97a4abb6fa4805a658b5abbfb5fc996。本页先计算理想实数饱和策略 pi_infinity 的截尾 partition，再沿原路径似然界转移到有限 lambda=500；不修改正在执行的一轮 SGD。

本次新源 bounded_policy_partition_plan.py（97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d）只有整数预算树、符号概率/核因子和 CDF 缓存调用量规划。尚未做 Python AST、import、执行、CDF 求值或积分；没有新 RNG、actor 重放或收益结果。下文向外分箱计算器仍是待实现接口，不把 Decimal 两精度接近当成包络。

## 2. 先按同通道重访消去连续坐标

未重访的通道不演化；固定 frozen62 后，每个通道的 physical law 都只依当前所选 gap 与同一 prompt。全局 elapsed time 不进入 _physical，gamma=1。decoder 只用各通道最后一个 count；旧 count 在重访后被覆盖。

| 骨架组 | 数目 | 要积分的 gap 个数 |
|---|---:|---:|
| 首次 paid STOP | 1 | 0 |
| j 后 paid STOP | 4 | 0 |
| 不同 j,k 后 forced terminal | 8 | 0 |
| TA、TI、AT、IT 后 paid STOP | 4 | 0 |
| AA、II、VV 后 forced terminal | 3 | 1 |
| TT 后 paid STOP | 1 | 1 |
| TTA、TTI、TAT、TIT、ATT、ITT 后 forced terminal | 6 | 1 |
| TTT 后 forced terminal | 1 | 2 |

总计 17 个 0D、10 个 1D、1 个 2D；原 4641 是 count/action 展开数，不是 4641 个二维积分。所有 STOP policy 费保留，forced terminal 不新增 policy 费。尚未有第四次 paid decision。

## 3. 正 count 分组是精确代数聚合

令 rho=0 或 +，分别代表保留的 count 集 {0} 与 {1,...,7}。pi_infinity 仅区分“所有最近 count 为零”与“至少一个最近 count 为正”；它不依正 count 的具体值。分组没有把真实 count law 改成 Bernoulli。

令 W_T(n)=exp[-eta A(n)]、W_W(n)=exp[eta B(n)]，其中 A、B 沿用原式(7)，W_T(0)=W_W(0)=1。终端归一化权重精确分解为

    exp(eta * additional_fees) * product_channel W_role(latest_count).

定义 K_0(u|g)=p_0(u|g)，K_+(u|g)=sum(n=1..7) p_n(u|g)。它们用于之后会被覆盖的 count，不能再乘旧 count 的质量因子。最后一次访问则用

    M_0(g)=P_0(g),
    M_+T(g)=sum(n=1..7) P_n(g) W_T(n),
    M_+W(g)=sum(n=1..7) P_n(g) W_W(n).

所有被丢弃的 N>=8 仍按原统一尾界计回，不重归一化。由此 28 骨架只需 1+4*2+16*4+7*8=129 个正因子图；相同因子继续缓存。新源显式记录每个 kernel 的同通道 input-gap、旧 count 是否覆盖、最终 role，以及每次实际 policy 收费。

## 4. 所有一维项共用六类积分

设初始 gap 为 g0，K_rho^0(u)=K_rho(u|g0)。对 r in {0,+T,+W} 定义

    I[rho,r;G] = integral(epsilon..G) K_rho^0(u) M_r(u) du.

每个 G 只有 2*3=6 个共享积分；需要 G=15 和 29。费用和 policy 概率是正系数，其他初访通道的 M_r(g0) 是共同常量。

| 一维骨架 | 共享项的来源 | 上端 |
|---|---|---:|
| AA、II、VV；TT 然后 STOP | 第一 count 用 K_rho，覆盖后的 count 用 M_r | 15 |
| TTA、TTI | 第一 T 用 K_rho；第二 T 用 M_r；末尾新通道 M(g0) 可提出 | 15 |
| TAT、TIT | 第一 T 用 K_rho；中间新通道 M(g0) 可提出；末尾 T 用 M_r | 15 |
| ATT、ITT | 首通道 M(g0) 可提出；第二步 T 用 K_rho；末尾 T 用 M_r | 29 |

ATT/ITT 的被保留 gap 来自全局第二段，故保留原 G2=29，不能为方便静默换成15。所有实际状态转移依赖仍在 M_r(u) 中。

TTT 只需一个两层正算子。令 a_rho 为第二次在五个合法动作中选择 T 的概率，b_rho 为第三次在 {T,A,I,STOP} 中选择 T 的概率。令 r(T) 是 T 相对当前 target 的角色，则其贡献为

    exp(eta*.09) * pi_first(T)
      * integral(epsilon..15) [sum_rho a_rho K_rho^0(u)]
      * {integral(epsilon..29) [sum_rho b_rho K_rho(v|u)]
                                [M_0(v)+M_+r(T)(v)] dv} du.

第二次 T 的 count 会被第三次覆盖，所以内层 K 不乘其质量。第三次 count 已用完整 gap marginal 积掉。实现时无需独立二维 quadrature：给每个 u 箱构造到 v 箱的概率区间，再做两次正期望。

## 5. Gaussian 差与闭式分箱质量

固定输入 gap g，记 m=mu*h、q=sigma^2*h、s=sqrt(q)、d=n*b+g、b=39/40。原 joint density 精确等于：

- n=0 的全轴，或 n>=1 且 u<=b：
  p_n(u)=phi_q(d-u-m)-exp(2md/q)*phi_q(d+u+m)；
- n>=1 且 u>b：
  p_n(u)=exp(2m(d-b)/q)*phi_q(d+u-2b+m)
         -exp(2md/q)*phi_q(d+u+m)。

第一式来自 (d-u-m)^2+4du=(d+u+m)^2-4md；第二式来自原两指数之和简化为2du。跨 b 的箱必须拆开。

定义同一输入 row 的缓存：

    C(t)=Phi((t+g+m)/s),  D(t)=Phi((t-g+m)/s),
    B_n=exp[2m(g+n*b)/q],  n=0..7.

对箱 [l,h]，Delta 表示端点 h 值减 l 值：

    low_mass_n = Delta D(u-n*b) - B_n * Delta C(u+n*b);
    high_mass_n = B_(n-1) * Delta C(u+(n-2)*b)
                  - B_n * Delta C(u+n*b).

count marginal 也复用同一缓存：

    F(g+n*b)=D(-n*b)+B_n*(1-C(n*b));
    P0=1-F(g), Pn=F(g+(n-1)*b)-F(g+n*b).

这些是解析恒等式，不需要对 density 本身数值积分。Gaussian 差可能相消；合法区间须与非负性及已证明的 count-mass 上界求交，空交集则失败。不能把一个近似负数直接 clip 成零后声称误差已闭合。

## 6. 正分箱算子的真正外包络合同

每个输入箱 I 内，按冻结 physical 公式给 uniform 区间：

    mu(g)=.3*tanh(.05*(b-g)+.03*z0),
    sigma=.65+.03*sigmoid(.1*z1),
    h(g)=.8+.05*sigmoid(.05*(b-g)).

mu 与 h 对 g 单调下降，可先用端点；m=mu*h 的乘积仍需合法区间乘法，不能假设任意符号下乘积继续单调。q=sigma^2*h 必须严格正。每个 C/D 调用包住 I 中全部 g；初始 g0 与 z=tanh(prompt) 也要由真实向外 primitive 包围。表中的两个 CDF 端点是复合 normal argument 整体区间的两端，不是仅取 physical g 的两端后假设全部复合式单调。

对某 row 的 count-group/gap-bin 概率 p_i，保存同时成立的 l_i<=p_i<=u_i，以及保留质量 M_L<=sum_i p_i<=M_U<=1。另置未保留 tail 质量 1-sum_i p_i，使完整未加权 row 的质量为1。不能把 M_+T、M_+W 这类带 payoff 权重的量当成归一概率；不使用独立上端和大于1的量当成一条概率 row，也不重归一化。

若 child 在该箱有非负 [v_i^-,v_i^+]，一个可实现的严格范围是：

    lower = min sum_i p_i*v_i^-,
    upper = max sum_i p_i*v_i^+,

其中优化只在上述盒与共同质量约束内。可从 p=l 开始，对 lower 补足 max(0,M_L-sum l) 的质量并按 v^- 从小到大分配，对 upper 分配 min(M_U,sum u)-sum l 并按 v^+ 从大到小分配。全部是有理加减与排序；实际 row 位于这个外放集合，故有效。输入若不可行须报错。额外 count-group 质量约束可以后收紧，不得把未实现的约束宣称已用。

这样 constant child 恢复的是保留质量乘 constant；不会把截尾 row 伪装成总质量1。policy 系数可并入 child，仍先对未乘 policy 的真实 transition row 施加概率约束。两层 TTT 由内到外传播，所有一维项共享相同 marginal 区间。

## 7. primitive 的最小可证路线

首先检查仓库现有严格 primitive；Decimal 参考值或两精度一致只能作工程交叉检查。若无合适外包，可采用：

1. pi 用 Machin 公式 16 atan(1/5)-4 atan(1/239) 的有理交错级数上下界。
2. sqrt 用整数 isqrt 网格向外包络；倒数反转正上下端。
3. exp 在固定紧参数域先二分缩放至 |x|<=1，用 Taylor 有理余项，再以区间平方还原；tanh/sigmoid 用其正分母表示。
4. 对 0<=x<=10，
   Phi(x)=1/2+(1/sqrt(2*pi))*sum(k=0..N)(-1)^k*x^(2k+1)/(2^k*k!*(2k+1))。
   积分 Taylor 余项绝对值不超过
   x^(2N+3)/(2^(N+1)*(N+1)!*(2N+3))，再乘正 normalizer 上界，且符号为(-1)^(N+1)。
   可事前固定 N=192 或256；不把某一个 x 上的数值接近替代余项。
5. x<0 用对称性；x>=10 可用 Mills 与已证明 barPhi(10) 界给 tail 区间。CDF 参数区间用单调端点，不在区间内部抽样。
6. log1p 只用于初始 g0 的精确实数定义，可用 atanh 级数和明确尾界。

Fraction 的成本可能明显大于 Decimal。若以后改用 Decimal 定向舍入，必须逐运算给真正上下舍入并核异常/上下溢出；本页没有实现或测出该加速。共同尾界粗时可先保持有效而返回 inconclusive。

## 8. CDF 缓存的具体调用量

对网格 b*j/2^level 并插入 epsilon、15、29，所有 C(t)、D(t) 以有理 offset t 缓存。高段第一项只换 offset，不新增一种特殊函数。row 也直接给其输入箱的全部 count marginal，因此 6 个一维积分不再各算一次 CDF。

下表是纯 BigInt/Fraction 索引规划的计数，不是一次 Python gate、积分或时间测量：

| level | 到15的箱数 | 到29的箱数 | 每个 full row 的唯一 CDF 区间调用 | 每 prompt | 固定16 prompt |
|---:|---:|---:|---:|---:|---:|
| 0 | 16 | 31 | 110 | 2110 | 33760 |
| 1 | 31 | 61 | 184 | 6368 | 101888 |
| 2 | 62 | 120 | 330 | 21718 | 347488 |
| 3 | 124 | 239 | 624 | 79840 | 1277440 |
| 4 | 247 | 477 | 1212 | 304256 | 4868096 |

每个区间 CDF 最多要两次标量端点包络；表内未计每次级数项、其他 primitive、排序、区间算术与归档。两个原网格分别计算时总量加倍。缓存键必须包括 prompt、input-gap 区间、精度/primitive版本和 C/D offset，不能只按 offset 跨不同 row 复用。

因此不应一开始执行高分辨率完整矩阵。可先用小的共同 mesh，并把低概率大 gap 箱作为有严格质量和 child 上界的整箱保留；按对最终 F 区间宽度的贡献细分。细分规则、最大调用量和返回 inconclusive 必须首次执行前冻结，不改变候选、费用或截尾范围。

## 9. 可用的对称性与不允许的替代

AUDIO 与 IMAGE 成本同为3，且冻结环境和 decoder 的通道参数相同，所以在同一 prompt 下可以同步交换这两个 channel 与 target 标签来复用代数结构。若 target 是 T 或 V，两者同为 wrong，可把对应骨架的相同系数合并。

不能因此合并实际不同 prompt 的积分。mu 使用 z0、sigma 使用 z1，函数和系数不同；符号翻转、坐标交换均没有给出相同物理 law 的证明。每个网格的16个 prompt 保留，最多共享符号模板及独立证明相同的常量。

TTT 在 target=A/I 时，三个 T 动作因子分别为 q5,q5,q4（qK=1/(exp(3)+K-1)）；target=V 时前两个为 q5，第三个不超过1/4。故不细算时，可先分别用 3*q5^2*q4 和 3*q5^2/4 作该整骨架的正上界。这个3已经包住完整终端权重，不再重复乘费用。target=T 的 TTT 不能套此小泄漏上界。是否这些粗范围足以判号仍未知。

## 10. 首次运行的最小判号与交付

每个 prompt 分别输出 0D、共享1D、TTT 三组的正上下界，并保存 row 质量可行性、primitive余项、mesh与调用量。总体取原16点均值。原遗漏贡献继续加 3*delta_dom，有限参数转移继续用 alpha=9/2^55：

- 若 U_tr+3*delta_dom < 1-alpha，才证明该固定 lambda500 候选的理想模型 CE 优于 static；
- 若 (1-alpha)*L_tr > 1，才证明这个候选劣于 static；
- 其余为 inconclusive，不能说整个85维类无收益。

这不是实际 F64 sampler 的结果，也不是待完成 SGD 候选的评价。调用预算与运行资源需在数值实现可审后冻结；本页仅给具体共享结构与成本估算，不提出新的长实验或放宽原试验资源。


## 11. 本次16点 normalized mixture 的必要理由

原 frozen teacher 在 static STOP 时，四个 head 均为 a0=sigmoid(-2)，完全不依 prompt；one-hot target 不论属于哪个象限，都有 Qstatic=1-[(1-a0)^2+3*a0^2]/4。init 与 decoder 合计同为 .04，所以 Rstatic 对全部16个 prompt 是同一个常数。于是 F_x=exp(eta*Rstatic) Z_x，uniform mean_x F_x 恰是 joint-root partition 与同一 static partition 的比值。本页的无权平均因此合法；不能把任意 prompt-dependent static 的各自比值无权平均，冒充其 joint-root CE 比较。

本次可执行候选严格解释 construction 的理想实数常数：b=39/40、g0=log(1+exp(-7/10))、mu 系数3/10等。不声称这些数与 Python .9/.15/.7 的逐字浮点运算相同；有限 lambda 转移也只在同一理想 physical law 下成立。首次数值协议仅对原 heldout16 做一次固定 coarse enclosure，不额外跑训练网格，不自动加密；若最终区间跨1，结论就是 inconclusive。
