# 累计费用缓存的源语义：精确相同条件与全局价值误差界

状态：条件推导与静态源码审查。没有读取新的私有输入，没有执行费用计算、Bellman、H、模型或训练。本文不将完整费用前缀的新齐次目标声明为原 Python Oracle 的逐字复现。

## 1. 固定源码揭示的三个不同计算

原始源码固定为 hepta-private-ci@def96748960a30eaf917bd43a368cfddddfd547f：

- [joint_task.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_task.py)，12845 B，SHA256 51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5；
- [planning.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/planning.py)，12785 B，SHA256 2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687；
- [joint_deploy.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_deploy.py)，4445 B，SHA256 c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26。

本次均完整取得原字节。Oracle.key 不包含 charges 或 elapsed。Oracle._state(key) 调 initial()，然后补 tick、budget、broken、pending、history 和由 sum(duration[:tick]) 产生的 elapsed；它没有恢复 charges，所以内部缓存值递归从 +0 费用前缀开始。

必须区分：

1. **完整状态递归**：每条路径保留 successor 逐次计算的 charges，后续每个动作都消费该实际前缀。
2. **缓存值 V_cache(key)**：_uncached_value 调 q(_state(key))，此状态的 charges 为 +0。
3. **外部 Oracle.q(state)**：第一步使用调用者 state 的实际 charges，未来调用 _value(key(after))。因此它是“当前步完整前缀、后续缓存零前缀”的组合，并非所有层都从零起算。

planning.compile_own 对枚举出的代表状态调用第三种 q，并另行核 Bellman residual。已有 residual 门的通过不能自动证明所有原浮点字相同，也不能证明所有被同一 Markov key 合并的完整状态都产生相同费用。

这里发现的是需要验证的状态商条件，不直接证明原缓存代码造成了观测到的质量下降。

## 2. 原费用函数的精确定义

固定一个非终止动作，令 P 为进入动作时保存的非负 finite binary64 charges，E 为 READ/REPAIR 的额外费用，WAIT 没有这一加法。令

\[
L=\operatorname{RN}(\text{latency\_price}\times\text{duration}),
\quad
A(P)=
\begin{cases}
P,&\mathrm{WAIT},\\
\operatorname{RN}(P+E),&\mathrm{READ/REPAIR},
\end{cases}
\]
\[
B(P)=\operatorname{RN}(A(P)+L),\qquad
f(P)=\operatorname{RN}(B(P)-P).
\]

RN 为 binary64 round-to-nearest, ties-to-even，采用 gradual underflow，且所有返回均有限。运算顺序与 successor 后的 charges 差一致；elapsed 的加法仍执行，但不进入上述费用表达式。

零前缀缓存使用同一函数 f(+0)，不能在逐字论证中随意将它简写为 L：L 可能为负零，而从 +0 开始累积与最终相减会产生正零。下文的费用差在精确实数意义下比较保存的有限字；逐字结论另外处理零的符号。

即使所有输入非负，也没有一般的前缀不变性。例如 P=1，E=2^-60，L=+0，READ 的完整前缀返回 f(P)=+0；零前缀返回 f(+0)=2^-60。这个反例是 RN 舍入的符号推导，本轮没有执行新的控制。

## 3. 足以使全部可达费用逐字相同的共同网格条件

选择一个二进制网格 h=2^k，k>=-1074。对固定六个公开 slot，先以原数值契约取得六个有限 L_t；对每个可用 READ 费用及全局 REPAIR 费用，也保留其原字。把数值为零的正负零都解释为整数系数 0。

假设所有这些非负数都为 h 的非负整数倍。定义实数意义下的保守总费用上界

\[
S=\sum_{t=0}^{5}\bigl(L_t+\max(0,\text{read\_price}_t,\text{repair\_price})\bigr).
\]

仅以此上界做充分条件，不宣称所有组合都合法。要求

\[
S/h\le 2^{53},\qquad S\le\mathrm{MAX}_{F64}.
\]

初始 charges 必须为原任务的 +0。这些条件均可在保存字的整数/dyadic 表示中检查，不需要神经前向或梯度。

**定理。** 在上述条件及同一 RN 契约下，每条原合法六 tick 路径的所有累计费用加法与最终费用相减均精确；每个动作的完整前缀费用 f(P) 与零前缀费用 f(+0) 逐 binary64 字相同。

**证明。** 归纳假定 P 是已消费费用的精确和，P/h 为非负整数且不超过 S/h。非负性保证 READ/REPAIR 的中间和 P+E，以及加入 L 后的和 P+E+L，都不超过 S；WAIT 省略 E。同一网格上 0 到 2^53 的整数乘 h，在有限范围内可由 binary64 精确表示：小于 2^53 的整数至多 53 个有效位，端点 2^53 是二的幂；k>=-1074 排除超出次正规网格的精度要求。因此每个 RN 加法返回精确结果，新的 P 仍满足归纳条件。

相减的精确结果为 E+L，或 WAIT 的 L。其整数系数也不超过 2^53 且在有限范围内，所以 RN 相减同样精确。对零前缀使用相同论证得到相同非零字。若结果为零，所有可达 charges 从 +0 经非负加法得到 +0 或正数，RN-even 的完全相消结果为 +0；即使某个原费用或 L 为 -0，两条路径的最终费用仍同为 +0。故逐字相同。证毕。

这里逐字相同的对象仅是 edge_fee。完整 after_charges、elapsed 和整条五字 trace 不要求相同；零前缀缓存显然不保留原路径的累计费用。

实际检查可选择所有非零费用字的最大共同二进制网格；使用更细的 h 只会让该充分门更保守。没有通过此门只代表不能使用这条快捷证明，不表示费用不同、图错误或模型退化。非负性很关键；含正负抵消费用时，这个累计上界证明不适用。

这只解决费用对 P 的依赖。原概率计算、过滤归一化、BLAS 顺序、terminal/exp、DAG 归约、完整错误门和源身份仍须分别一致。它也不能删除神经输入中的 charges：原 43 项公开特征直接包含该数，H49 仍可能依赖它。

## 4. 条件不成立时：先算局部差，不训练

若已取得某条实际路径的 P，可在相同文字运算顺序下分别计算 f(P) 与 f(+0)，保留两条完整 RN 返回序列，随后按精确 dyadic 解释计算

\[
\delta_e(P)=|f(P)-f(+0)|.
\]

这个差直接度量费用缓存这一项，不涉及头参数。每个原返回和失败前缀必须先保留；有限性失败时不输出数值保证。

也可以用有界舍入残差给不执行另一条完整路径的保守界。设

\[
a=A(P),\ b=B(P),\quad a_0=A(+0),\ b_0=B(+0).
\]

对 READ/REPAIR，令对应两个加法及相减的精确误差分别为

\[
r_1=a-(P+E),\quad r_2=b-(a+L),\quad r_3=f(P)-(b-P),
\]
\[
r_{10}=a_0-E,\quad r_{20}=b_0-(a_0+L),\quad
r_{30}=f(+0)-b_0.
\]

则精确恒等式为

\[
f(P)-f(+0)=r_1+r_2+r_3-r_{10}-r_{20}-r_{30}.
\]

WAIT 删除两条 r_1 项。这一恒等式允许有符号抵消；把右侧各项绝对值相加只是较保守的上界。原 L 的乘法舍入被固定为两边共有的返回字，因而在这个费用缓存差里抵消；这不证明 L 等于实数 latency×duration。

不需要把很小的数值差解释成已经无害。决定其是否影响策略，还需要局部动作间隔和全局访问权重。

## 5. 对全部合法动作的价值传播

为了单独隔离费用缓存，先固定**相同的**有限无环展开树、合法动作集合、终止值和非负分支权重 w_e。同一 Markov key 可以在这里出现多个完整状态；不预先合并其 P。所有公式先把返回的浮点系数作为精确实数，暂不加入新的 DP 舍入。

V_full 保留全部实际 P；V_zero 是把每个完整节点的费用改为 f(+0) 的递归。若原缓存 key 的其他来源字段确实足以产生相同终止值和权重，V_zero 才可进一步视为 V_cache 的展开。该前提不由 key 名称自动成立。

设终止动作的费用扰动为 0，按逆拓扑定义

\[
E(s,a)=\sum_{e\in(s,a)}w_e\,[\delta_e(P_s)+E(s_e)],
\qquad
E(s)=\max_{a\text{合法}}E(s,a).
\]

终止动作取 E(s,a)=0。由三角不等式及

\[
|\max_a x_a-\max_a y_a|\le\max_a|x_a-y_a|
\]

归纳得到所有状态与合法动作的保证：

\[
|Q_{\rm full}(s,a)-Q_{\rm zero}(s,a)|\le E(s,a),
\quad
|V_{\rm full}(s)-V_{\rm zero}(s)|\le E(s).
\]

更强地，该 E 同时界定每个相同完整策略在两个费用目标下的值差。因此由 zero 目标最优策略转到 full 目标时，初值损失至多 2E(root)。这是条件上界，并不保证严格正增益。

对原外部 Oracle.q(state) 的组合语义，当前一步已经消费相同 f(P)，所以它与 Q_full 的当前步误差界可收紧为

\[
E_{\rm reported}(s,a)=\sum_e w_e E(s_e).
\]

当前费用差不应重复计入。但只有核实原递归采用同一权重、终止值和 key 展开后才能套用；原安装环境的 RN DP 仍有独立残差。

这些递推不要求分支权重和为 1。若没有经过证明的行和上界，就不能擅自将它缩写成“最多六步，所以至多 6δ”。原存表的容差也不是精确行和等于 1 的证明。

## 6. 动作、数值身份与状态修复的验收

给定 full 参考的动作下上界，最低 action ID 打破平手的规则保持：

- 胜者的下界必须严格高于所有更低 ID 竞争者的上界；
- 对更高 ID 竞争者，非严格高于已经足够；
- 缺少这种间隔时，保留动作未知，或使用上述值损失界，不能默认相同。

若要解释原机器 DP 值，另为两边保留实际 RN 乘加相对精确递推的点态残差，并用相同非负有限图传播。若过滤或 emission 也变了，需要额外的转移/终止误差；本费用证明没有为新的 exact-map Bellman 消除那些差异。

elapsed 的两种来源也须分清。Oracle._state 使用 sum(duration[:tick])，完整 successor 按动作逐次加 duration。原费用式、legality 和 posterior 不读取 elapsed，因此该字段差异不直接进入本费用缓存界；但 legacy_public_features 的第 2 项使用保存的 elapsed/9，原神经路径可能产生不同 H。本文没有认证 Python sum 的具体版本算法，也没有用重算的时间覆盖保存字段。

## 7. 对 Weight-Space Programming 的具体用途与未完成项

一个 Agent 可以先提出可证伪的故障假设：“教师值缓存把某个实际依赖历史的浮点费用当成了状态无关量”。随后按以下条件推进：

1. 固定原源与完整状态字段，先尝试共同网格的精确前缀不变性证明；
2. 若证明成功，把这一项从缺陷候选中排除，保留原权重；
3. 若证明不足，对已有路径计算原费用差和动作/价值界，不用新训练补偿未确认的语义误差；
4. 只有确认差异影响真实目标，再分别比较状态/执行语义修复与参数修复，防止混为一个消融臂。

本轮只完成源级推导。没有实际私有费用字通过网格门，没有新 δ 或 E 数值，没有证明原缓存造成质量下降，也没有将新混合 Bellman 目标改称原任务。后续实现应复用现有 literal64 和 bounded dyadic，输出包含源身份、完整返回前缀、费用目标及不确定项的证书；任何 Runtime 集成和模型收益仍需单独验证。
