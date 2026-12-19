# 单标量首次命中或时钟结束：联合参考接口

## 1. 实现范围与状态

本目录新增一个固定 mode、常系数、单标量 Brownian neuron 的段接口。给定合法初始 gap g=b-v>0，连续过程在第一次达到 barrier b、请求时钟 h 或剩余终端时间 T_rem 三者的最早时刻结束；命中且尚未终端时立即重置为0。它返回联合 duration、hit mark、post-gap、运行/事件资源和效用。它不模拟命中后的同段未来，不调用 policy、decoder、RNG 或自动微分。

现有 [initial-gap kernel](../initial_gap_20261217/initial_gap_kernel.py) 已实现固定时长的 joint count/gap；现有 renewal waiting-time 原语已实现常系数 first-passage waiting law。本接口复用前者的 bridge event 与 survival endpoint，并补齐独立 truncated waiting time、停止优先级及段账本。它不改这些冻结源，也不把 native active40、多个相关 neuron、被动通道演化或 mode-switching 的全部联合 law 宣称已实现。portfolio 的 time-sharing 与 simultaneous-noise 语义沿用 [THEORY_ZH §5](../../THEORY_ZH.md)。

上层付费控制与 HJB/边界条件见 [BUDGETED_RESET_CONTROL_ZH.md](../BUDGETED_RESET_CONTROL_ZH.md)。本页只给其 one-hit/clock 采样接口，不产生已证明的 partition enclosure。

## 2. 实数模型与联合采样理由

令 Delta_s=mu*s+sigma*W_s，初始距离为 g，tau=inf{s:Delta_s>=g}。首次命中 CDF 为

H_g(s)=Phi((mu*s-g)/(sigma*sqrt(s)))+exp(2*mu*g/sigma^2)*Phi((-mu*s-g)/(sigma*sqrt(s)))。

调用已冻结 bridge kernel 到有效时钟 h=min(hold,T_rem)，只使用 I=1{auxiliary_count>0}。若 I=0，保留它返回的 terminal gap；这是原 Brownian 路径在尚未命中条件下的 killed endpoint。若 I=1，丢弃 auxiliary_count 的具体值、auxiliary_gap、endpoint_increment、bridge maximum 等命中后的未来信息，改用独立 U_time 通过 H_g(tau)=U_time*H_g(h) 生成首次命中时间，并把 post-voltage 设为0、post-gap设为b。

在理想实数运算且三个输入 bases 分别为独立标准正态、Exp(1)、Uniform(0,1) 时：

- P(I=1,tau in ds)=H_g(h)*d[H_g(s)/H_g(h)]=dH_g(s)，0<s<h。
- P(I=0,V_h in A) 保留原 bridge 的完整 killed-endpoint 分布。
- hit 后状态确定，因此以上两分支给出所需的单段联合 law，常系数 running/hit 成本是该联合样本的函数。

现有固定时长(count,gap) score/VJP不能直接移作本接口的梯度。hit分支需要first-passage时间密度、survival分支需要killed密度；参数相关clock/support及path/score分工还须独立验收，本实现不提供这些梯度。

这里没有把 hit time 与 survival endpoint 强行独立。它们属于互斥分支；在 hit 分支重新采样 tau 时，原 clock endpoint 不再是输出。若另一个相关通道的状态也需在 tau 处返回，这个构造不够，必须另有该联合停止分布。

完整调用者负责输入独立性。代码不能根据三个数字验证它们来自独立随机源。有限位 RNG、F64 参数/算术和反演误差也不能被上述理想实数论证抹去。

## 3. API 与数值准入

one_hit_or_clock 为纯函数，physical/base 参数只接受 finite Python float；scalar-only，不广播。第一版固定域：

| 参数 | 准入范围 |
| --- | --- |
| initial_gap | [1/16,2] |
| mu | [-1,1] |
| sigma | [1/2,2] |
| barrier | [1/4,2] |
| hold | [1/16,2] |
| remaining_time | (0,16]；有效 clock 可任意小且严格为正 |
| normal | 有限 F64 |
| bridge_exponential | 有限、严格正 F64 |
| time_uniform | (0,1]；1仅用于边界见证 |

这是有拒绝出口的数值 profile，不是对域内每个 base 都保证成功。既有 bridge 的 finite/count-cap 检查仍生效；极端量级、CDF越界、CDF非单调观测、target为零/次正规、内部uniform舍入成clock target或反演未达到固定准则会失败。参数越域不能 clip；失败样本不能丢弃或静默重采后仍称原 population law。极短有效时钟的 no-hit 分支不调用CDF，可正常结束；hit 但CDF/target下溢仍整体失败。post-gap 或 Fraction 位长仍可能超出下一次调用的首版数值域，调用者必须保留该失败而不能冒称最优STOP；本次只消除剩余时长1/16下限造成的额外不闭合。

所有资源、效用率和事件收费输入是 Fraction，分子/分母最多256 bit。内部保留量最多4096 bit。它们表达声明的账本单位，不是实测CPU用时、FLOPs、自然模型费用或 HIA u64 ABI。

## 4. 固定反演规则与尚未建立的误差界

H 用两个非负 erfc 项及 math.fsum 求值，不相减，不把小量默认为0。有效 clock 的 CDF 和 U_time*H(clock) 必须是正规正 F64。CDF反演最多64次；每次继续求值之前，若现有下端点已满足下段全部原验收条件，就以 existing_criteria_met 停止，不再作不必要的细分。否则中点必须严格位于当前端点之间，无法进展时以 adjacent_floats 停止。每次观察到的 CDF 必须介于当前两端的已算值之间。

若 U_time<1，返回 computed bracket 的下端点，必须严格处于(0,h)；区间宽不超过16*ulp(h)，归一化计算残差 [U_time*Hhat(h)-Hhat(t)]/Hhat(h) 不超过2^-40。达到64次但未满足这些条件同样失败。U_time=1直接返回h，记录独立的 boundary stop-rule。

返回的 computed_bracket 是计算CDF的搜索记录；它不自动包含真实分位数。libm_error_bound=null、true_quantile_enclosure_verified=false 始终保留。源码常量中的桥SHA仅是引用元数据；运行时外部gate还须核实际载入字节，source_identity_verified_here=false不会伪装这种核验。

若将来独立给定 |Hhat(t)-H(t)|<=epsilon_t、|Hhat(h)-H(h)|<=epsilon_h，则本次真实CDF残差有

|H(t)-U_time*H(h)| <= |Hhat(t)-U_time*Hhat(h)|+epsilon_t+U_time*epsilon_h。

还需真实密度在所用根区间内下界 m>0，才可把右侧除m得到 time-error bound。当前实现不提供这些全域常数，也不把有限 Decimal 对照扩称全域 F64 证明。bridge event 的算术误差是另一项，不能被 quantile residual 代替。

Fraction.from_float(elapsed) 只精确记录这次数值算法返回时刻的费用；它不是对真随机 tau 的成本外向区间。remaining_time_fraction保留输入F64 horizon减返回F64 elapsed的精确差，remaining_time则是该差再舍入成F64供下一次调用；这不是实数总时钟误差证明。若另有同一分支的 |tau_hat-tau|<=epsilon，running resource/utility 的差才可分别由相应固定率乘epsilon控制。分支错误或终端tie的误分类须另计。

## 5. 资源、效用与终端优先级

available_resource 是外层已支付 policy/action entry 开销后的总余额，仍含 emission_reserve。调用前要求

available_resource-emission_reserve >= running_resource_rate*h+hit_resource。

实际bridge/CDF反演、Fraction运算、metadata和记录的CPU开销须由调用者另行测量/计费，不能从此段物理账本推得免费计算。该准入覆盖所选段的最坏 running/hit 费用；它拒绝某个 action 不代表全部 actions 不可行。外层合法 support、强制STOP、正policy调用费或其他non-Zeno条件均由已声明的控制协议负责。

实际段费用=running_resource_rate*elapsed+1{reset_applied}*hit_resource。reserve保持不动，终端 decoder 也不在本核执行。segment utility=running_utility_rate*elapsed+1{reset_applied}*hit_utility；entry/emission效用收费不再扣第二次。上层终端必须实际调用/记账decoder并恰好消费一次reserve。

时钟h等于剩余终端时间时，终端优先：

- no-hit走到h：terminal=true，保留survival post-gap。
- hit且tau<h：reset，事件资源/效用实际计入；本段结束后再作新决策。
- U_time=1且hit：tau=h，只返回terminal-boundary、gap=0、voltage=b，不重置、不收hit费用。
- 普通decision clock h<T_rem的U_time=1命中：hit优先，重置并收费。

最后两种等时在连续理想bases下为零概率，只是固定边界合同。若某离散RNG给U_time=1正概率，必须把该离散law及其偏差写入协议，不能宣称零概率。新mode或新barrier需重新给合法状态、fresh independent bases；旧随机等待/未来endpoint不能继续复用。移动barrier使当前状态已越界时，需要独立的即时事件规则，本核不替它决定。

## 6. 前瞻工程验收

状态：原kernel 954557 的 run_01 已真实执行并失败：near_certain 的U_time=1/2触发 computed CDF lost bracket monotonicity，完整JSON保留16个先前quantile记录、groups=[]。原件42639B，SHA256=43bb402cd97e77341457371592b4c2900485c08f59bba9160e92d4d8454bb379。当前修复只在继续细分前使用原有验收条件提前停止，阈值/cohort不变；是否关闭本次失败须另经同固定gate的修复回归，不能把旧失败改记成功。新候选只有AST，未import/运行。以下证据范围保持不变，执行仍须root单次有界授权：

1. 固定physical profiles与uniforms，独立Decimal Machin-pi/erf级数核reflection CDF与所返回tau的条件CDF残差；不是再调用实现的math.erfc。
2. survival分支与冻结bridge端点逐字值相等；hit分支只暴露first-hit状态，替换auxiliary future而保持hit时结果不变。
3. ordinary-clock、terminal-first、u=1边界，包含同一base的相反优先级。
4. Fraction独立账本：运行/事件费用、reserve、entry/emission零重复、效用与remaining time。
5. 中途换mode后使用新的显式bases；原auxiliary future字段不存在；不检查或声称多通道联合law。
6. remaining_time=1e-12的no-hit以及remaining_time=1e-20、normal=1e10的强制hit/CDF下溢拒绝；其他所有预声明域/资源/反演拒绝，源码与依赖前后SHA，失败原件、无重试、无RNG/模型/native执行。

科学训练、自然模态输出、held-mode PDE enclosure、全域 libm 证明和一般NDU最优控制不属于这次工程gate。
