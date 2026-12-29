# 有界可学习质量读出：源码候选与适用范围

本包是独立数值研究候选，尚未导入或运行。它不是已经通过的模型改进，也不是训练、生成或部署授权。原 425/427 源码作为逐字基线保存；新模块使用不同名字和 profile。

## 1. 当前瓶颈和实际接线

每个 full400 状态包含 boundary8、每 cell 的 active40、age8、escape1。八个质量守恒约束使内点状态流形维数为 `400−8=392`。原 `natural400_readout.forward` 输出 boundary 的八个仿射坐标，以及每 cell 一个固定质量一阶矩的 `2m−1`。

在固定权重、内点、实数仿射解释下，boundary 部分秩为 8，每 cell 非常数矩各提供一个独立质量方向，局部总秩为 16，核维数为 376。这不是说这些方向在所有未来状态、所有干预或完整日志中永远不可观察。实际 F64 图和 hard codec 还必须另验，不能把连续微分结论直接解释为机器字等价。

427 的真正前向链是 `natural400_walsh_core.forward → composed.forward → readout.forward → 四个原头`。反向在 `natural400_walsh_adjoint.proposal_pullback` 将每 node 的读出条与 actor/kernel 的 boundary 条合并为四状态 seed，再逆序传播全部物理边；所有 root carry 汇总后，`initial.pullback` 恰一次，再合并旧 input bridge 和 direct embedding/missing 条。

新包同时修改读出、composition、core Owner/Tree/node 绑定、反向、参数枚举、方向的参数盒及 opt-in native objective 入口。只换一个 `readout.py` 不足以完成这些接线。

## 2. 精确定义

记 `m[c,k]` 为每 cell 的 49 个质量词，排列为 active40、age8、escape1。保留原 boundary8 和原末八维 `h_old[j]`。新增

\[
\phi_{jck}\in[-1,1],\qquad j,c=0,\ldots,7,\quad k=0,\ldots,48,
\]

共 3136 个势参数，另有八个 `λ_j∈[0,1]`。定义

\[
\mu_j=\frac18\sum_{c=0}^7\sum_{k=0}^{48}\phi_{jck}m_{ck},\qquad
h_j=(1-\lambda_j)h^{old}_j+\lambda_j\mu_j.
\]

这是八个作用于所有八个 cell 的势，不是每 cell 一个局部势，也不是增加 head 维数。新的 head 输入仍为 16。actor 仍只消费原 boundary8、encoded5、clock2；kernel/C0 的原 boundary 接口不变。

原 17 块自然参数 825327 词，加 Walsh 的 792 词，共 20 块 826119 词；再加本片 3144 词，总计 **22 块、829263 个实数坐标**。坐标数不是可辨识参数数量，更不是独立有效样本数量。

## 3. 质量容差、范围与零端点

旧 State 允许约 `−2e−14` 的负质量和 `1e−9` 的 F64 质量误差，不能无条件把它当精确概率分布。本 profile 保留旧准入，再额外逐个读取质量的 F64 原词，以 `as_integer_ratio` 和共同分母 `2^1074` 计算精确绝对质量和，要求每 cell

\[
\sum_k |m_{ck}|\le1+2^{-28}.
\]

这是质量 L1 范数，也可称符号测度的总变差范数；不是两个概率分布之间的 TV 距离。另有单词 `|m|≤2` 的显式有界门。一个词的分母指数至多 1074，49 项整数累加有确定的有限位长；不做质量剪裁或归一化。

因此保存词的实数解释严格满足

\[
|\mu_j|\le\frac18\sum_c\sum_k|m_{ck}|\le1+2^{-28}.
\]

实际混合输出还独立检查 `|feature|≤1+2^-24`。这是实际 F64 返回的准入门，不宣称它是整个旧 NumPy 图的严格外包。原 composition 已使用受来源约束的头部计算路径，本片继续保留同一四头算术片段，不放宽原独立 `heads.forward` 的 feature-box API。

当某个 `λ_j` 为 `+0` 或 `−0` 时，前向直接保留旧输出相应原字，不执行加零混合；`λ_j=1` 时直接复制 learned endpoint。**零端点等价只对额外准入通过的共同域成立。** 前八维始终复制原读出原字。

即使所有 λ 为零，仍计算真实 μ，用于 trainable λ 的单侧导数，不能把 mixture gradient 清零。该额外运算照样计费。`extend_owner` 保留旧 `initial_weights` 对象及其 mode，不能通过会强制 `trainable_mixture` 的通用工厂偷偷改变旧初态。

## 4. 完整 VJP

对 batch 样本 i，记末八维余切为 `b_ij`。新参数的反向为

\[
\bar\phi_{jck}=\frac{\lambda_j}{8}\sum_i b_{ij}m_{ick},\qquad
\bar\lambda_j=\sum_i b_{ij}(\mu_{ij}-h^{old}_{ij}).
\]

质量 seed 是旧读出使用 `(1−λ_j)b_ij` 的条，加上

\[
\Delta\bar m_{ick}=\frac18\sum_j b_{ij}\lambda_j\phi_{jck}.
\]

boundary8 的条仍用原读出。新 `pullback` 返回四个状态数组及 potentials/mix 两个梯度块，既不丢弃 FIFO/escape，也不把它们压成 boundary 梯度。

在每个 node，core adjoint 累加两块 readout 参数梯度，把四状态梯度加入原 `carry[path]`；原全部物理边仍各反传一次，root 再调用一次 Walsh initial pullback。direct embedding/missing 与旧 input bridge 仍各加一次。对 λ 全零的共同域，旧状态 VJP 使用原算术条且不附加零质量数组；新 λ 梯度仍保留。

这些是连续实数表达式的 ambient VJP。盒约束的投影、准入开关、IEEE round、argmax、媒体整数化都没有被声称可微。对 λ=0/1，优化可用单侧可行方向；通用中心差分只在预先声明的内点运行。

## 5. 一个明确可区分的方向

取每 cell 的 active40 和 age8 均为 `1/64`，escape 为 `1/4`。在一个 cell 的 active bins 2、7、12 上加上 `±ε(1,−2,1)`，其中 `ε=1/256`。

三项权重原字分别为 `1/16,3/16,5/16`，所以质量变化与原一阶矩变化均为零。两侧仍是非负、总质量为一的状态，boundary 不变。原读出的实数仿射解释看不见这个方向。

令一个新势仅在该 cell 的这三个位置取 `(1,−1,1)`，其余为零，并令该输出 λ=1。两个 learned 输出之差为

\[
\frac18(2\varepsilon)(1+2+1)=\varepsilon=1/256.
\]

本包的纯资格草案同时保留原 F64 读出差异，旧瞬时 null 只按事前固定舍入容差核查；不把实数 null 当作任意 BLAS 实现的逐字或 hard-byte 保证。

## 6. 仍然存在的表示限制

固定 Φ、λ 后，新瞬时读出仍只有 16 维，局部秩至多 16，392 维内点流形上仍至少有 376 维核。它改变可见方向，不能消灭所有状态瓶颈；退化的势还可能降低秩。

若只观察固定深度二的 21 个终点读出，在存在该轨迹导数的共同局部区域，最多有 336 个标量，初态方向上的局部核仍至少 56 维。这个计数不等于全局信息不足证明，更不包含完整物理 trace、更多观测时刻或更多干预。

当前 actor 和 C0 仍看原 boundary 接口。因此，本片提高 decoder 对质量形状的响应，并没有顺带让 actor 直接看到新的质量特征。未来若加入中途的 mass trajectory 读出，需要另扩 `q.pullback` 的中时四状态 seed；现有中时接口只有 boundary8，而本片只使用每条边的末时完整四状态 carry。

## 7. 成本与比较

每个实际读出 row 额外包含 3136 次标量乘法、3128 次点积加法、8 次 `/8`，以及 392 次 F64 质量解码和有界整数累加。每个内点 λ 再有两次乘法与一次加法/row，以及一次共享标量补数；λ=1 是复制。它们是数学运算数，不是 CPU 指令数或已校准时间。前后校验、hash、copy、记录器成本还须实测。

全部 21 个候选终点在离线树中都计算读出，因此按实际 `21N` 读出计数；static 是 N。旧 initial/readout/head/physical 成本没有被删除。`work()` 继续拒绝把旧 tariff 当作新完整部署成本，`QUALITY_TARIFF_ADMITTED=False`。

首个公平比较应包含相同新 Φ、λ 的静态直接读出。原 λ0、同参数新 static、同参数新 dynamic 是不同问题。若只改变 Φ、λ 而保持原二十块不变，物理轨迹、boundary、actor/kernel law 与 C0 state 映射均沿原接口；收益变化才可归因于 decoder 表示。若之后做二十二块联合优化，仍需共同参考评价器及独立外部 CE，不可用可操控的内部状态系数改变评价尺后直接宣称偏好效用提高。

公开研究初值、原 train8/eval8 与原 N2 资格材料都已暴露，不是新泛化数据。新样本方案应在读取新 targets 之前另冻；本包没有任何数据读取入口。

## 8. 资格边界和最小下一步

`readout_pure_cases.qualify(retain,before_compute)` 是八个固定小数组组：零端点、明确 null 方向、独立 Fraction 前向/VJP、原负容差与 signed zero、两个参数盒拒绝、L1 helper 拒绝、tape 改字拒绝。计划 20 次包装调用，其中 16 次正常返回、4 次预期拒绝；请求/返回或异常各一份、八份 case 报告和最终结果，共 49 份记录。实际失败不得用计划数补齐。

Fraction 参考只从输入 F64 词独立计算实数表达式，不调用新旧 forward/pullback。比较容差事前固定为绝对和相对各 `2^-38`。纯组没有物理 rollout、head matmul、native C0、目标读取或训练；通过也不能代替完整树反向资格。

本次交付含可调用的完整树/参数/反向接线和上述小数组资格源码，**没有新的 outer 发布/执行授权器**。下一步先根审并给这八组准备最小已验证 recorder/normal 执行闭包，再另冻完整图资格：新 λ0 树对照原已保存完整树，非零 λ 树的二十二块+embedding 联合方向与完整 native C0 反向，及同信息新 static。复用保存 baseline，不重跑旧整套资格。具体科学预算及成功阈值须在其执行前独立固定，不能把本包 AST 结果当作数值成功。
