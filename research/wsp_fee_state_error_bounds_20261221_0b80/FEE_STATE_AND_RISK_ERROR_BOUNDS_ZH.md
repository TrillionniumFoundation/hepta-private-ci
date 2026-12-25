# 费用充分状态、Owner 原字绑定与风险价值误差界

本项是固定源码和数学推导。没有新增真实 305 图读取、Actor、实际 DP/PMF、拟合或云请求。原 Colab support preflight 仍为 UNKNOWN，本文不把理论上界替代实际支持规模和原字核验。下文的概率与支付均相对于声明的模型；费用绑定不证明模型转移、decoder 或真实市场分布正确。

## 1. 必须区分的四种费用/支付对象

1. **公开价格的实数理想值**：把每个保存的 binary64 价格、duration 字当作精确有理数，再精确计算价格乘时长和总和。
2. **Owner 的 charges 字**：successor 按源程序顺序进行浮点乘法、加法，最后保留一个 binary64。
3. **规范图累计费**：law_graph 保存每条边的浮点 fee 字，评价器将各字转为 Fraction，再精确相加。
4. **Owner 返回的 utility 字**：evaluate_terminal 还执行 reward−charges 的最终浮点减法。它与“精确整数 reward 减 charges 字的有理解释”也须区分。

本文主要绑定第 2、3 项，再给第 1、4 项的额外误差。不能把同一个乘法或加法误差在共享的两个语义之间重复计数。

## 2. 源码事实与输入边界

固定 joint_task.successor 对 READ 先加 read_price，对 REPAIR 先加 repair_price，然后每个继续动作再加 latency_price×duration。终点 STOP/两个 SUBMIT 在这些收费操作之前返回。每次继续 tick 加一，初始 tick=0、deadline=6，因此每条完整路径至多六个继续边、至多十二次 charges 加法、六次 latency 乘法。

Owner.step 直接调用这个 successor。原 legacy public_features 的 X[3] 确实是 state.charges，joint public_features 保留该字段。这个事实只表明有费用输入，**不表明费用语义已经和规范图绑定，也不证明 head 有足够的费用响应能力**。

两个不同的状态构造不能混为一谈：

- Oracle._state 从 initial 重建时没有恢复 charges，保留零；其 key 也省略 charges。这是该 Oracle 剩余均值递推的源码语义。
- 实际保存 raw law 的 run_audit.law_graph 接受枚举的完整 states，保存 fee=after.charges−state.charges。planning.enumerate_states(full_state=True) 用完整 canonical(state) 作键；allowed_context.own_graph 明确检查完整 public-successor 支持及原状态身份。

因此不能根据 Oracle._state 的零费用，声称所有保存图的边都是从零费用构造。后者必须按实际 full-state 编译链检查。

value_core.word 先验证有限数字，再以 Fraction(float(value)) 保留该 binary64 字的精确值；parse_law 对转移质量另作精确行归一化，但不改变 fee 字。complete_pmf 沿边精确相加费用，并在终点拆为真正的 1−fee、−1−fee 或 STOP=−fee。

以上源身份列于配套 FEE_SOURCE_IDENTITY.json。本项只读这些源文件，没有打开真实世界/public 数值或模型权重。

## 3. 一个直接的望远镜绑定定理

对同一完整图的一条路径，令 q_i 为第 i 个状态 charges 字的精确有理解释；保存的边费为 c_i。必须先验证边的 before/after 状态原字、action、successor 来源均与 Owner 合同一致。

定义精确的单边残差

$$
\epsilon_i=c_i-(q_{i+1}-q_i).
$$

若规范累计从 f_0 开始，则恒有

$$
F_{\rm canonical}=f_0+\sum_i c_i
 =q_T+(f_0-q_0)+\sum_i\epsilon_i.
$$

这只是逐项代入后的望远镜消去，不依赖转移概率。特别地，若 f_0=q_0 且所有保存边满足

$$
\operatorname{Fraction}(\mathrm{fee\ word})
 =\operatorname{Fraction}(\mathrm{after.charges})
  -\operatorname{Fraction}(\mathrm{before.charges}),
$$

那么每一条合法路径的规范费与 Owner charges 完全相等。这里不是用容忍度说“足够接近”，而是有理数等式。

若有些边不相等，保存每边精确 epsilon 后，仍可给完整路径的区间或绝对误差。原 latency 乘法和 charges 加法已经共同包含在两端 q_i 中；对这个特定比较再次加上它们的舍入误差，会重复计费。

**本项尚未核验真实 305 图的这些等式，所以没有宣称 epsilon 全为零。**

## 4. 不要求逐边零误差的机器算术上界

下述上界有明确的机器假设：输入和中间量是有限 binary64，round-to-nearest ties-to-even，渐进下溢，没有 FTZ/DAZ，没有改变这条费用表达式的额外融合或重排，没有溢出。令

$$
u=2^{-53},\qquad \kappa=2^{-1075}.
$$

对一次无溢出的正确舍入操作，精确结果 x 与保存结果 RN(x) 满足

$$
|\operatorname{RN}(x)-x|\le u|x|+\kappa.
$$

正常数区间的半个相邻间距给相对项，次正规区间的半个最小间距给绝对项。kappa 在此是精确有理上界，不需要把它存成一个非零 binary64。

非负费用和单调舍入使 q_{i+1}≥q_i≥0。若保存 fee 就是一次 RN(q_{i+1}−q_i)，则

$$
|\epsilon_i|\le u(q_{i+1}-q_i)+\kappa,\qquad
\left|\sum_i\epsilon_i\right|
 \le u(q_T-q_0)+H\kappa,\quad H\le6.
$$

最后一步利用所有真实增量非负且精确求和为 q_T−q_0。这是图边差语义的上界，不是一般“把所有浮点费用误差忽略”的结论。

一个可直接核的充分条件是：q_i=0，或 q_i≤q_{i+1}≤2q_i；这时两个 binary64 的差可精确表示。更一般的边也可能恰好可表示，最直接的实际检查仍是第 3 节 Fraction 等式。

仅由“价格有限且非负”不能推断整个程序无溢出。源码允许有限 latency_price 与 duration≤2，但乘积或累计仍可能溢出；正式绑定必须检查全部相关中间量，或先给足以排除溢出的公开价格上界。FTZ/DAZ 或其他舍入模式也不能套上述 RNE 界。

### 一个纯代数反例

从 charges=0 出发，先加 1，再加 2^54，两个数均可精确表示。第二次 Owner 加法舍入到 q_2=2^54；精确的后继差为 2^54−1，保存该差时 ties-to-even 又取 c_2=2^54。第一条 c_1=1。因此规范 Fraction 总和为 2^54+1，而 Owner charges 是 2^54。

这说明保存边增量不必自动望远镜到 Owner 原字。该例没有调用模型、图生成器或计算程序，也不声称真实数据包含这种价格。

## 5. 若目标是公开价格的理想精确总和

另定义 latency 乘积 l_t=RN(L d_t)，L、d_t 都解释为保存字的精确值。READ/REPAIR 价格 r_t 已是保存字；在适用动作之外 r_t=0。

Owner 是依次把 r_t 和 l_t 加入 charges，而理想总和使用 r_t+L d_t。乘积误差满足

$$
|l_t-Ld_t|\le uLd_t+\kappa.
$$

对 m≤12 次实际加法，把将被加入的非负保存数记为 a_j，精确部分和 S_j=q_0+\sum_{k\le j}a_k。设 E_j 为浮点部分和与 S_j 的误差上界，则可递推

$$
E_0=0,\qquad
E_j=(1+u)E_{j-1}+uS_j+\kappa.
$$

因此，若 S_j≤S_max，

$$
E_m\le((1+u)^m-1)S_{\max}
 +\kappa\sum_{j=0}^{m-1}(1+u)^j.
$$

再加各个乘积误差即可把 Owner charges 与理想公开价格总和绑定。一个不依赖隐藏标签的松上界是

$$
S_{\max}=q_0+
\sum_{t=0}^{5}\max(\mathrm{read\_price}_t,\mathrm{repair\_price})
+\sum_{t=0}^{5} l_t.
$$

它故意忽略部分动作互斥和预算约束，因而可能松，但仍是合法公开信息。若需要更紧界，应另登记成本，不暗中扫描真实图后把结果当事前界。

这里的界针对一个固定 public 世界：l_t 使用完整六项公开 duration 与同一 latency_price，是所有到达 tick=t 的合法继续动作共享的确定值。提前终止的路径仅少用非负项，故该 S_max 对该世界全部允许路径/动作统一成立；不能把某条已观测路径的部分 duration 当成全策略上界。若要跨世界统一使用，还须对各世界的这个界再取上界，或使用事前注册的公开参数域，本文没有实际扫描 305 个世界。

这节描述的是**不同的价格语义**。若只比较 Owner charges 与现存 raw-fee 规范和，应使用第 3、4 节，而不是把本节的乘法/加法误差再加一遍。

## 6. 最终 utility 字还有一次舍入

令 Z∈{−1,0,+1} 是真正支付结果，Owner 的数学总回报为 R_O=Z−q_T。源函数返回的浮点 utility 还满足

$$
\widehat R_O=\operatorname{RN}(Z-q_T),\qquad
|\widehat R_O-R_O|\le u|Z-q_T|+\kappa
 \le u(1+q_T)+\kappa.
$$

STOP 的 −q_T 本身精确可表示，可以使用更紧的零误差。若 NDU 实际消费的是这个 utility 字，需把这一项纳入与规范二元 PMF 的比较；若消费的是定义好的精确数学支付，则不应再计这项。

这也不同于旧 terminal_rewards 中“先舍入 2p−1 的条件均值”。完整风险分布须以实际 Z 的二元结果为准，不能通过一个 posterior 均值恢复尾部分布。

## 7. 固定 eta/lambda 下的充分状态

先固定公共日程、合法动作、允许的转移/观测模型、支付语义和有限 lambda≥0。令 s 保存足以确定未来合法性与条件分布的物理/信息状态；保留完整完成观测历史总是比未经证明的压缩更安全。费用是已知历史量，不需要读取未来真实标签。

若每边规范费为 c_e(s,a)，累积为精确加法，则增广状态 (s,f) 足够：终点效用依赖 f，继续更新为 (s',f+c_e)。同一个物理 s 下不同 f 不能一般合并，因为 hinge 相对位置会改变风险动作。

固定 eta 时还可用一个相对费用坐标 x=f−eta：

$$
u_{\eta,\lambda}(Z-f)
 =-\eta+\{Z-x-\lambda(x-Z)_+\}.
$$

eta 是对所有完整策略共同的常数，故控制只需 x 与固定 lambda；x 随边费加法更新。若 eta 或 lambda 在回合中改变，改变规则也是控制上下文，不能继续把它们当同一冻结问题。

对于 **Owner 原字支付**，完整原状态本来包含 q=charges，这个字已足以承载费用部分的 Markov 状态。对于 **规范 Fraction 支付**，若未证明第 3 节路径独立性，完整原状态的 q 也未必能恢复精确 f，需要保留 f、相对 x，或一个等价的精确残差。

更一般地，若存在函数 g(s)，使全部合法边满足 c_e=g(s')−g(s)，则规范 f 可由当前 s 恢复，不必额外扩展费用轴。q 本身满足该条件是第 3 节逐边零残差情形。反之，不能只因 X[3] 存在就省掉证明。

混合两个确定策略时，根部 policy_id 应整回合保持；它也属于控制状态。每步重新以同一概率抽签通常改变未来费用分布。

## 8. 固定策略下，费用误差如何传到价值

比较两个费用语义时，先用相同合法历史和相同动作定义同一个策略，耦合同一个终端 Z。转移/观测 law 和支付标签核必须相同；本文不把费用量化引起的 duration 动力学变化也算成纯费用误差。

若两累计费 F、F' 满足逐路径 |F−F'|≤D，则逐路径

$$
|R-R'|\le D,\qquad
|(L-\eta)_+-(L'-\eta)_+|\le D,
$$

其中 L=F−Z。于是固定 eta/lambda 的支撑价值满足

$$
|J_{\eta,\lambda}(\pi)-J'_{\eta,\lambda}(\pi)|
\le(1+\lambda)\mathbb E_\pi D.
$$

均值回报误差和固定 eta 的期望 hinge 误差分别至多为 E[D]。若只知道统一路径界 D≤D_max，则用 D_max；若已知更紧的策略占用加权上界，可以保留它，但其计算成本和策略身份需登记。

## 9. CVaR 的统一路径界不需要尾概率放大

对 0≤alpha<1，损失 CVaR 具有单调性和常数平移等变性。因此若 |L−L'|≤D_max 几乎处处，

$$
|\operatorname{CVaR}_\alpha(L)-
  \operatorname{CVaR}_\alpha(L')|\le D_{\max}.
$$

证明是 L'−D_max≤L≤L'+D_max，分别应用单调性与平移等变性。不要把这个统一路径界无必要地放大成 D_max/(1−alpha)。

若只有平均绝对误差 E|L−L'|≤D_1，则由同一 eta 的 hinge 表达式可得

$$
|\operatorname{CVaR}_\alpha(L)-
  \operatorname{CVaR}_\alpha(L')|
\le D_1/(1-\alpha).
$$

两个界同时可用时取较小者。alpha=0 时 CVaR 就是均值损失。

要保守地满足真实风险预算 b，可在近似模型使用 b−D_max。比较 candidate 与 baseline 的零退化门时，二者各自有误差：应比较 candidate 风险上界与 baseline 风险下界；两个同样的绝对界可能合成 2D_max，不能只给一方扣误差。

## 10. 连续费用、离散网格与代价

若同一边 e 的两个费用相差至多 delta_e，则

$$
D(\omega)\le\sum_{e\in\omega}\delta_e.
$$

H≤6 时，统一 delta_e≤delta 给 D_max≤6delta。若对每个边费使用最近的步长 Delta 网格，单边误差≤Delta/2，因此 D_max≤3Delta。向上取整每边则同一轨迹的近似费用单向不低估，误差小于 H Delta；它给较低的均值回报与较高的损失风险，属于同策略的保守界。

若改为每次更新后量化累计状态，

$$
\widehat f_{t+1}=Q_\Delta(\widehat f_t+c_t),
$$

每步仍会累计至多 Delta/2 的误差，不能误写成全过程只差 Delta/2。只有每次从精确 f_t 重新取整才有单次 Delta/2 界，而那需要保留或重建精确累计量，并未免费消除状态成本。

若存在已注册的 F_max，网格费用层数可由 floor(F_max/Delta)+2 保守控制。价格没有足够上界时，单凭固定 deadline 不能声称网格规模小。任何量化 Delta、预算收紧和候选选择必须先冻结；本项没有据曝光结果选择它们。

费用替代只作用于声明的费用核。如果把 duration 本身改为网格，它还会改变 CTMC 转移或观测时刻，必须另行分析 law 误差，不能继续只用上述费用 Lipschitz 界。

## 11. 最优值、动作变化与不能外推的部分

在同一个允许的历史策略类中，若所有策略都有统一支撑目标误差≤E，那么

$$
|V^*-V'^*|\le E.
$$

若 pi' 在近似问题中仅次优 epsilon_opt，则真实问题的 regret≤2E+epsilon_opt。这里“同一策略类”很关键：若费用网格额外合并了会影响未来 law 的状态、或策略容量被缩小，不能自动套这个结论。对仅改变确定累计费用、而物理 law 不变的有限任务，可把两种账本都视为同一完整历史的函数，再分别证明各自 Markov 表示足够。

这也是固定 eta/lambda **支撑目标**的误差界，不是紧 CVaR 硬约束最优均值的无条件连续性结论。约束可行集可能因极小的风险误差改变；应明确收紧预算后是否仍可行，不能用一个固定 lambda 的 regret 界宣称完整受约束问题已解决。

对一个现成的非最优神经策略，改变 X[3] 会改变分数并可能触发 argmax 跳变。此时两条真实轨迹可能分岔，不能把固定同策略/同轨迹的 D 界直接当作收益变化界。

若只改变 renewal E6 输入的费用坐标、其余输入完全相同，在实数网络中，tanh 的 Lipschitz 常数为 1，因此第 j 个 head logit/分数的局部全局上界可取

$$
K_j=\sum_k |W_{2,jk}W_{1,k,3}|.
$$

三个 continuation 分数变化≤K_j|delta f|；概率 sigmoid 加 clip 的 Lipschitz 常数≤1/4，故两个终点分数变化≤K_3|delta f|/2。STOP 不变。若原获胜分数对每个竞争动作的间隔都大于两者误差界之和，动作保持；否则需要真实验收。本文没有读取实际 W1/W2 计算这些常数，且实数网络界还须增加实际浮点前向误差，不能当作原字推理证明。GRU 的 bank 还依赖 pub，不能直接套这个仅 renewal 的费用单坐标界。

## 12. 不用近似常数也能给终点费用区间条件

固定有限 lambda，设费用/eta 绑定给 x=f−eta 的区间 [l,h]。解析风险偏移为

$$
\gamma(x)=
\frac{\frac{\lambda}{2}(1-|x|)_+}
 {1+\frac{\lambda}{2}\operatorname{clip}(x+1,0,2)}.
$$

它在 (−1,0) 单调上升，在 (0,1) 单调下降，两侧为零，峰值 gamma(0)=lambda/(lambda+2)。因此区间最小值是两个端点 gamma 的较小者；最大值是在包含零时取峰值，否则取端点较大值。由精确有理端点即可算包络，无需新标签。

记这些上下界为 gamma_min、gamma_max。对确定 p、d=2p−1：

- d>gamma_max 保证所有费用实例都选正向提交；
- −d>gamma_max 保证所有费用实例都选负向提交；
- |d|≤gamma_min 保证 STOP 在所有费用实例下为最佳终点，等号由 STOP 优先；严格小于给正的终点间隔。

其余情况是这些充分条件未决定，不应自动解释为不可识别或最优性失败。若同时有 p∈[p_lo,p_hi]，可分别以 2p_lo−1、1−2p_hi 和区间内最大 |2p−1| 给对应的统一充分条件。这不是对整个不确定 law 的完整 minimax 规划，也不覆盖 Continuation。

## 13. 可执行绑定合同，尚未执行

后续正式事件至少需要：

1. 固定 successor、full-state 枚举、law_graph、fee parser 与终点支付的源身份；声明 float 类型、舍入和下溢/溢出合同。
2. 固定 public、完整状态/合法 mask、边索引、初始 charges 和 fee 原字；含形式零概率边，不能按评估 truth 支持筛选。
3. 逐边保存 q_before、q_after、fee 字的身份和精确 epsilon；核验实际 successor 与图边相同。若只用 source 数学界而未作逐边匹配，要如实降低结论范围。
4. 指定目标是 Owner 数学支付、Owner utility 字、公开价格理想值还是现有规范 PMF；禁止默默切换。
5. 对照相同 law 与相同策略，先给均值/hinge/CVaR 误差，再处理不同策略、容量、未知价格及模型误差。

额外计算的 CPU、内存和调用价格未注册时仍是 unknown，不可从本任务的 synthetic latency_price 推出真实资源价格。本项闭合的是费用语义与误差推导，未闭合实际 305 风险收益、生产 NDU 或未知云请求。
