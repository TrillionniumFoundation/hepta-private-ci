# 多层 raw-log action/context CE 的条件误差组合

## 0. 本片新增什么

本片提供一个实际写出的、尚未执行的有限图组合器。它消费已冻结严格 CE 区间 API 的完整返回，以 gamma.hi 和 posterior 包络 M.hi 形成节点界；不再把固定 policy 一侧统一替换为 max-support 误差。最优动作比较仍是 max，因此那一侧保留 max。

新的源码不实现 exp/log，不执行模型、native、target 或策略推断。它不会从训练损失产生真实 ε，也不会自行证明所有反事实状态都在共同单调域。所有返回无条件标 `actual_certificate=False`。来源是保存词所定义的实数表达，而不是生产 IEEE 运算图。

必须先选择两种不同语义之一，不能混用后继结果：

1. `normalized`：每个 action/context CE 都使用固定 log 词的规范化概率，比较该真实策略与同一问题的规范化最优控制。条件成立时 regret R≥0。
2. `raw_log_words`：最优比较侧仍规范化，policy 侧每个 CE 都保留原 raw mass。比较量 D=V*−Wraw 是有符号差，不再是同一概率优化问题内的 regret。它可以为负，接口绝不自动截为零；`normalized_policy_regret_upper` 返回 None。

对于一个只有共同 Stop 的节点，规范化差为零；raw 差恰为 b=(log W)/4。此前严格接口 C05 的 raw 0.7、normalized 0.2 对应 b=-0.5，正是不能统一设置零下界的例子。本片只用这一恒等作语义说明，不重跑旧案例。

## 1. 共同有限问题的前提

给定有限有向无环图，按后继先于父节点的顺序排列。节点是 terminal、control 或 fixed-context。所有被比较的真实问题共享：固定物理状态/参数 owner、可行动作集合、受控转移/递归驱动、终端函数、信息滤过和费用位置；policy 的 log 词在整次比较中固定。

每个 continuation 的真实映射 T_a 在共同域上单调，且对所有需要比较的后继向量有

\[
|T_a(v)-T_a(U_{next})|\le L_a\max_j|v_j-U_j|,
\qquad 0\le L_a\le1.
\]

Stop 无后继且 L_0=0。该式需覆盖最优及 policy 所有竞争分支，不只是实际选中的路径。有限图是声明的比较模型；源码检查 DAG 与节点形状，不能证明其等于全部真实可达图。若合并历史到同一个节点，还须独立证明状态充分性。

V* 使用这个有限模型中各状态可独立选择的 full-simplex 控制；CE 的最优可取 max。它是对共享 NN 参数可达策略类的放宽参考，不是证明某个共享参数向量达到该最优。剩余资源、停止时刻及可见信息若影响可行动作，必须已经进入节点状态与 allowed 集合。

给定 exact Fraction 近似动作值 q_a、锚点 U、局部误差 ε_a≥0，使
\(|q_a-T_a(U_{next})|\le ε_a\)。这里 ε_a 已包含正确位置的任何局部 score/求根误差；若原误差在 C0 inverse 内，已经只乘过一次灵敏度。inverse 外费用不能再乘该系数。

本节点真实共同后置费 c 与估计 ĉ 满足 |c−ĉ|≤ζ，并在最优和 policy 两侧是**同一个 c**。每个 terminal 的两问题共享同一真实 g，给定 |g−U|≤e。若实际费用不同，本片接口拒绝该合同，而不是删除差异。

在这些前提下，从 terminal 逆归纳：规范化 action CE≤max，T 与 context CE 单调，故每个节点的规范化 V*≥Vπ。只有这项同问题最优性证明支持 normalized 模式的非负下界；raw 模式没有这项次序证明。

## 2. 一次严格 CE 返回的含义

η=4。支持非空，固定有限 log 词 ℓ 规范化为 π_a=exp(ℓ_a)/Σexp(ℓ)。记

\[
C_\pi(q)=-\tfrac14\log\sum_a\pi_a e^{-4q_a},\quad
b=\tfrac14\log\sum_a e^{\ell_a},\quad C^{raw}(q)=C_\pi(q)-b.
\]

对 e≥0，严格 API 给出完整包围：中心 CE、b、γ=max_allowed q−Cπ(q)、

\[
M_\pi(e;q)=\tfrac14\log\sum_a w_a(q)e^{4e_a},
\qquad w_a(q)\propto\pi_a e^{-4q_a},
\]

以及 Cπ(q−e)、Cπ(q+e)。固定 π 下下侧偏差恰为 M；上侧偏差不超过 M，且 M≤max_support e。中心 posterior 仅出现在完整指数平均里，并未被当作全误差盒的线性导数上界。

本源码也从原四个 LSE 的 lower/upper-box 结果直接得到 raw 盒端值 -A−/4、-A+/4。这样保留 normalized CE 与 b 的相关性，不必再用两个独立宽区间相减。所有原严格返回仍同行保留。

## 3. control 节点：精细 direct 界

后继已有两侧误差上界 E*j、EPj（P 表示本次选择的 normalized 或 raw policy 语义）。冻结的 `action_errors` 给出

\[
e_a^*=ε_a+L_a\max_jE_j^*,\qquad
e_a^P=ε_a+L_a\max_jE_j^P.
\]

Stop 的 max 空集为 0。禁用动作不进入最优 max 或 policy 支持。设 θ=0（normalized）或 θ=b（raw）。真实值满足

\[
V^*=\max_a T_a(V^*_{next})-c,
\quad V^P=C_\pi((T_a(V^P_{next}))_a)-\theta-c.
\]

故

\[
V^*-V^P
\le \gamma+\max_a e_a^*+M_\pi(e^P;q)+\theta.
\]

源码使用 gamma.hi、M.hi，并在 raw 模式加 b.hi。b 可以为负；这个上界并不自动非负。当前锚点残差与当前共同 fee 不参与这一直接差：两边确实共享同一 c。

还有一个通常更紧的整盒上界：

\[
V^*-V^P
\le \max_a(q_a+e_a^*)-
      [C_\pi(q-e^P)-\theta].
\]

源码取严格 lower-box 值的下端，从而向外包围该上界。两条有效上界可以取 min。对应下界是

\[
\max_a(q_a-e_a^*)-[C_\pi(q+e^P)-\theta].
\]

normalized 模式按第 1 节的同问题最优性将下界与 0 取 max；raw 模式不作此操作。若菜单只剩同一个 Stop，直接使用已证恒等：normalized 差区间为 [0,0]，raw 差区间为 b 的严格区间。

### 向更高层返回值误差

为了给父节点输入，源码还返回两侧真实值的区间：

\[
V^*\in[\max(q-e^*)-\hat c-\zeta,
         \max(q+e^*)-\hat c+\zeta],
\]

\[
V^P\in[C_\pi(q-e^P)-\theta-\hat c-\zeta,
         C_\pi(q+e^P)-\theta-\hat c+\zeta].
\]

严格端点向外代入，再计算它们到同一 U 的最大距离作为新的 E*、EP。该方式保留 posterior 非均匀性，也可以比 r+γ+M+|b|+ζ 更紧。父节点仍按各后继分别传播；当前 fee 误差虽在本层 direct 比较中消去，却仍影响绝对值包络，不能无条件从祖先的非线性 C0 中删除。

## 4. context 节点：没有额外 γ

context 的固定规范化 law 为 μ，由其自己的保存 log 词确定。它没有动作 max，不优化 context 分布。令 q_i 为各孩子的锚点，误差向量分别为 e*、eP。真实值为

\[
V^*=C_\mu(V_i^*)-c,
\quad V^P=C_\mu(V_i^P)-\theta_{ctx}-c.
\]

则

\[
V^*-V^P\le M_\mu(e^*;q)+M_\mu(e^P;q)+\theta_{ctx}.
\]

这里最优侧也使用固定 μ，故可用 M 而不是 max；没有新的 γ。严格上界采用两项 M.hi 与本地 bctx.hi。另用
\(C_\mu(q+e^*)-[C_\mu(q-e^P)-\theta_{ctx}]\)
的整盒区间端点收紧，上下界及绝对值误差按第 3 节同样方式构造。

两侧孩子误差向量若逐字相同，源码复用同一严格返回；否则分别计算。这仅是相同输入的算术复用，不重新生成 policy 或复用旧物理 primal/handle。

## 5. 非统一 raw 偏移如何传播

每个节点都保存本地 b 区间。它已经进入本节点的 raw-policy 值区间及 EP；父节点接收的是逐孩子的 EP，并通过自己的 T 或 M 传播。因此 b1、b2 不被先合并成平均偏移，也不擅自换成全树共同现金项。

最简单的两行根 context 已能说明问题：若行值原本是 v_i，行偏移 b_i，则

\[
C_\mu(v-b)-C_\mu(v)
=-\tfrac14\log\sum_i w_i(v)e^{4b_i},
\]

而不是 -Σμ_i b_i。中间还有 C0 时，更不能靠 CE 的平移性把 b_i 挪过 inverse。新接口通过值包络避免此错误；使用绝对孩子误差可能丢失有利符号，但仍保留每个孩子不同的幅度。局部 direct 比较中的 b 则保留有符号上端。

相同的 root log 常数只有在两个被比较输出都确实携带它时才可消去。本片最优参考规范化、raw policy 不规范化，所以本地 bctx 不消去。

## 6. 1 至 7 个 context 的严格组合

现严格 action API 固定五槽。1 至 5 个 context 用 None 填充无支持槽，并完全忽略该 action API 产生的 γ；这不是给 context 添加动作选择。

6 或 7 个 context 用固定的 5+(n−5) 两叶分组。对每个完整 LSE，先分别严格包围两个组的 logsumexp，随后利用 LSE 对每个参数单调，把两个下端、两个上端分别传给同一个冻结 LSE API。因为

\[
\log\sum_{i=1}^{n}e^{x_i}
=\log(e^{L_1}+e^{L_2}),
\]

这给完整实数和的向外包围；没有把近似 midpoint 当精确 group log，没有插入新的概率归一化、费用或物理 context。

每个叶和父端点调用都须通过原 span≤64 门。原始七项的 span≤64 本身不保证所有分组端点仍通过；失败就拒绝，不改范围或增加精度。新增七项组合没有继承旧七组资格的 2^-120 宽度结论，也尚未执行资格。

## 7. 有限图归纳、实际输入与 IEEE 边界

terminal 共享真实 g，给定误差直接成立。假设全部孩子区间有效，action 的 Lipschitz/局部误差得到 e*、eP，再由正 CE 的整盒单调性得到本节点的真实值区间；context 同理。按拓扑顺序归纳，根区间及有符号比较界成立。DAG 重用只在该 node 确实是同一个完整条件状态时合法。

代码最多接 64 节点、五动作、每 continuation 至多 16 后继、每 context 至多 7 后继。它检查前序引用、schema、重复/未使用节点、Stop 后继、Fraction 类型和非扩张 L；这些检查不能认证真实系统的共同域或状态充分性。

生产 IEEE 输出还需另一个桥。若某层机器输出相对上述实数 raw 值有 δ∈[δ−,δ+]，该层 policy 值区间应加此区间，comparison 差相应减去它；在祖先处仍按该层完整值误差传播。即使采用 normalized log law，加入有符号机器误差后的比较也不能自动保留非负下界。本版**没有**输入或认证这一 IEEE 误差通道，明确返回 `production_IEEE_error_included=False`；不得把缺失误差默认为已证零。

若尚缺实际 ε、所有允许分支的共同域、真实费用一致性或 complete state/history 对应，则本输出只能是“若这些输入前提成立，则界成立”。本片不提供接受真实策略的自动 PASS，不把目标侧收益表用作可见部署 critic，也不证明共享 NN 的全局优化。
