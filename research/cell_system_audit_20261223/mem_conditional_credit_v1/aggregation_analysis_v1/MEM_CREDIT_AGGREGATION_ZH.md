# MEM 信用聚合：步长尺度、两次舍入与精确候选检查

本节补充当前 mem.direct-bias-quarter.q24.v1 的条件信用推导。四个固定算例已用 JavaScript BigInt 完成精确整数核对；原始程序和结果分别见 verify_mem_credit_aggregation_v1.cjs、EXACT_COUNTEREXAMPLES_V1.json。没有调用 Reader、HIA 原生函数、Rust 测试或正式实验数据。

**正确的单次信用值、来源绑定和幂等消费，仍不能推出累计候选一定改善损失。** 学习率必须与目标采用“总和”还是“均值”保持一致；有限精度还需要单独处理。当前适配器只输出数值候选，不修改 CURRENT，不给予采用权限。本文不更改已冻结的 V1 数值规则或正在执行的正式实验。

## 1. 被证明的对象

记 \(Q=2^{24}\)。同一个完整父参数身份下，合法参数为

\[
\theta=k/Q,\qquad k\in4\mathbb Z,\quad |k|\le Q.
\]

写入核实际计算 \(m=\theta/4\)。由于 \(k\) 是 4 的倍数，这次除法在 Q24 上没有舍入误差。考虑 \(N\ge1\) 个不同、已确认的 READ/use，它们引用同一个父参数及其实际写入值，固定目标 \(y_i\in[-1/4,1/4]\)，条件代理损失为

\[
F_N(\theta)=\sum_{i=1}^{N}(\theta/4-y_i)^2.
\]

这里的导数是该连续条件代理在合法参数格点上的导数；目标和其他状态保持固定。它不是离散舍入映射的普通导数，也没有包含目标随策略变化、跨版本祖先依赖或 NDU 聚合器本身的导数。

\[
G_N(\theta)=\frac{N\theta}{8}-\frac12\sum_i y_i,\qquad
F_N''(\theta)=\frac N8.
\]

总和目标的光滑常数 \(L_N=N/8\) 随累计样本数增长。8 个未结 use 的容量上限、8 个 live origin 的上限，均不能代替同父参数已经累计消费的 \(N\)。

## 2. 无舍入的固定步长反例

令 \(N=64\)、\(\theta=0\)，全部 \(y_i=1/64\)。每个 use 的精确信用为 \(-1/128\)，累计值为 \(-1/2\)。选择当前允许范围内的 \(\eta=1\)，候选为

\[
\theta'=1/2,\qquad
F_{64}(0)=1/64,\qquad F_{64}(1/2)=49/64.
\]

所有数值都能在 Q24 中精确表示，两次舍入都没有误差，裁剪也没有触发；损失仍增加到 49 倍。反例针对“任意累计次数下固定步长都保证下降”的主张，不代表运行中的模型产生了该结果。

同样的输入，\(\eta=1/8\) 给出精确最优值 \(\theta'=1/16\)，损失为零；\(\eta=1/4\) 给出 \(\theta'=1/8\)，损失与原来相等。四个算例中的前三个逐项验证了这些值。

## 3. 连续条件下的步长范围

对精确梯度以及区间 \(C=[-1,1]\)，令
\(z=\Pi_C(\theta-\eta G_N(\theta))\)。
投影最优性给出
\(G_N(\theta)(z-\theta)\le-(z-\theta)^2/\eta\)。
再使用上述二次函数的精确展开，

\[
F_N(z)-F_N(\theta)
\le-\left(\frac1\eta-\frac N{16}\right)(z-\theta)^2.
\]

因此 \(0<\eta\le16/N\) 保证该连续投影步不增大条件总和损失；\(\eta\le8/N\) 留有通常的一阶下降余量。等号范围可能只给出相等损失，不能写成严格改进。零步长单独处理，直接保持原参数。

若目标定义为平均损失 \(F_N/N\)，其曲率是 \(1/8\)，应使用平均信用，而不是把总和信用送入同一个步长。改变总和/均值会改变算法；不能在观察结果后悄悄归一化，也不能把这种变化算作原冻结协议的成功。

## 4. V1 两次舍入及其误差界

令 \(y_{i,q}=Qy_i\)、\(m_q=k/4\)。实际输出梯度整数
\(g_{i,q}=2(m_q-y_{i,q})\)，原生 trace 返回

\[
c_{i,q}=\operatorname{RNE}(g_{i,q}/4),\qquad C_q=\sum_i c_{i,q}.
\]

每项相对精确条件参数梯度至多相差半个 Q24 单位，因此

\[
|C_q/Q-G_N(\theta)|\le \frac{N}{2Q}.
\]

这是确定性最坏情况界。没有独立、零均值误差假设时，不能把 \(N\) 换成 \(\sqrt N\)。

对于 \(\eta=\eta_q/Q\)，V1 保持原规则：

\[
d_q=\operatorname{RNE}(\eta_qC_q/Q),\qquad
k'=4\operatorname{RNE}\!\left(
\operatorname{clip}(k-d_q,-Q,Q)/4\right).
\]

先做步长乘积的整数舍入，再投影到 4 的倍数；两步不能合并。区间裁剪非扩张，末次格点舍入最多改变两个 Q24 单位，因此相对精确连续投影的误差满足

\[
|\theta'-z|\le \varepsilon_N=\frac{\eta N+5}{2Q}.
\]

三个来源分别是累计信用误差、乘积舍入的半个单位和格点舍入的两个单位。该界是保守上界，不宣称每次达到。四个 BigInt 算例同时验证了该界对应的精确整数不等式。

整个区间内 \(|F_N'|\le N/4\)，所以连续下降式可保留为带显式加性误差的上界：

\[
F_N(\theta')-F_N(\theta)
\le-\left(\frac1\eta-\frac N{16}\right)(z-\theta)^2
+\frac N4\varepsilon_N.
\]

这个界不保证有限精度下每一次更新都严格下降。

## 5. 满足连续步长条件仍可出现微小上升

第四个算例取整数参数 \(k=4\)，8 个目标整数
\((-1,-1,2,2,1,1,1,0)\)，以及 \(\eta_q=Q\)。

实际写入值 \(m_q=1\)，输出梯度为
\((4,4,-2,-2,0,0,0,2)\)，RNE 后的信用为
\((1,1,0,0,0,0,0,0)\)。因此 \(C_q=2\)、\(d_q=2\)，最终格点舍入令 \(k'=0\)。

这里 \(\eta=1=8/N\)，满足上一节更保守的连续条件；但实际损失由 \(11/Q^2\) 变为 \(13/Q^2\)。增量是精确的 \(2/Q^2\)。量化尺度上的上升必须按量化误差处理，不能用连续下降定理直接抹去，也不能把这个极小增量夸大成端到端失效。

## 6. 不增加原生调用的精确候选检查

对于这个特定代理，原始合法目标和父写入值已经保留。令
\(S_q=\sum_i y_{i,q}\)、\(m'_q=k'/4\)，则有完全精确的整数恒等式

\[
Q^2[F_N(\theta')-F_N(\theta)]
=(m'_q-m_q)[N(m'_q+m_q)-2S_q].
\]

它不需要重新执行 Reader 或 HIA。实现时应从已经确认的 unique use/outcome 记录重放 \(N,S_q\)，使用 checked 整数运算；不能让重复 ACK 再增加一次样本数。不能把任意传入的 \(N,S_q\) 当成有来源的统计量。

这适合后续增加独立的候选诊断或采用条件：

- 保留同一父参数身份下的 unique-use 数量、目标总和及完整原始记录。
- 固定总和或均值目标，以及与之匹配的学习率规则。
- 在合法训练/选择数据上检查精确代理差值；正式 E 数据仍不参与候选构造和选择。
- 再检查独立任务评价、资源成本和回滚要求。训练代理下降不能代替泛化评价。
- 在新版协议中声明规则变更，并保留当前 V1 候选和结果。

目前 V1 适配器与 companion owner 的职责仍是来源保持、一次消费、原始返回保留、累计检查和候选编码。该 owner 尚未完成编译与真实原生纵向验证，本节的算术结果不增加其已通过的运行测试数量。

## 7. 对 NDU 和七类细胞的含义

本文的 \(F_N\) 不是全局 NDU。如果权重 \(a_i(\theta)\)、目标、状态分布或继续价值也依赖参数，仅保留 \(\sum_i a_iD_\theta\ell_i\) 会漏掉其它导数项。例如

\[
D_\theta\sum_i a_i\ell_i
=\sum_i a_iD_\theta\ell_i+\sum_i\ell_iD_\theta a_i.
\]

下一步 LEARN 应分别检验信用来源、数值更新、固定代理、独立任务和改进器跨代收益。MEM 保留因果材料，CTRL 固定预算和采用窗口，VERIFY 执行独立评价，LEARN 生成候选；这与七类功能角色的架构分工一致，但不构成生物学上恰好需要七类细胞的证明。

## 关联材料与复现

在支持 BigInt 的 Node.js 上运行同目录的
\`node verify_mem_credit_aggregation_v1.cjs\`，可输出全部四个算例。root 本次实际运行的是该文件同一函数体，位于 tools 的 JavaScript isolate 内；CommonJS 导出及打印包装没有参与算术。原始结果单列整数分子与分母，未使用浮点近似。

- [固定实现规格与边界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f626c2611d418cd0a5d3cdb2f6986571d4fa73b6/research/cell_system_audit_20261223/mem_conditional_credit_v1/specification)
- [固定 HIA 写入核源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3683197001ebea93a83be891f0d79604adc9e586/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/candidate_v1)
- [实际文本生成和类型检查原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/77ecd4b9f9e4c8ed82dc9155597ef75e481b3d04/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/render_v1)

