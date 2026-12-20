# Q24 CellHead 的动作约束编辑与量化余量

本推导针对 `CellHeadV1` 的实际整数算术，不假定浮点求解器的成功状态构成准入。源码基线为 `7b19b2269f57776d464d0f5364dd601a2765ba2b:codex-rs/hepta-neuron/src/cell_head.rs`。固定 encoder、输入坐标、动作顺序、cell、generation、value/uncertainty 行和 abstain threshold；仅编辑动作行的共同有限坐标集合，包含 bias 时计为一个坐标。

## 1. 实际计算与更新约定

记 Q=2^24。参数和输入的整数编码分别为 w、b、x，真实数值为 w/Q、b/Q、x/Q。第 a 行实际执行

\[
A_a=b_aQ+\sum_k w_{ak}x_k,\qquad
s_a=\operatorname{trunc}_0(A_a/Q),
\]

其中 accumulator 使用 checked i128，最后一次除法向零截断。参数、输入和输出需满足各自原有范围，超限直接拒绝；不裁剪参数或输出来制造通过结果。真实动作分数为 s_a/Q。令

\[
z_a=A_a/Q^2.
\]

则 |s_a/Q-z_a|<1/Q。单次共同整数除法与每项乘积先除后累加不同，参考实现必须匹配前者。

提案的有理数增量 δ 表示真实权重增量。材料化约定为先计算 Qδ，再使用 nearest-even 得到整数 d，最后令 w'=w+d。它对增量取整，不能悄悄换成对 w+Qδ 取整，因为 tie 时奇偶性不同。该约定满足

\[
|d/Q-\delta|\le 1/(2Q).
\]

检查算术范围先于乘法/累加，不能用溢出后的结果继续推理。若整数 d 已确定，发出 δ=d/Q 的提案可使第二次材料化保持同一整数。

## 2. 单行量化误差

将可编辑特征和可选 bias 组成向量 φ_M，其中普通特征为 x_k/Q、bias 坐标恒为 1。连续理想更新为

\[
z_a^*=z_a+\langle\delta_a,\phi_M\rangle.
\]

每行量化后的连续值 \(\hat z_a\) 满足

\[
|\hat z_a-z_a^*|
\le E(x):=\frac{\|\phi_M\|_1}{2Q}.
\]

证明：逐坐标舍入误差乘以对应输入，应用三角不等式。再计实际末次向零截断，有

\[
|s'_a/Q-z_a^*|<E(x)+1/Q.
\]

该界对指定输入成立。若整个许可域内每个可编辑输入绝对值有界于 R_k，则用 \(\sum R_k/(2Q)\) 得到域内统一量化界。它只计算量化误差；表示错误、目标错误和实际增量 δ 的功能影响不在此项中。

## 3. 足够余量保证最终整数动作

目标动作 t，要求 native 整数分数对每个其他动作 a 至少领先 m，m 是正整数。若连续提案满足

\[
z_t^*-z_a^*\ge \frac{m+2}{Q}+2E(x)
\quad\text{对所有 }a\ne t,
\]

则量化并执行后 \(s'_t-s'_a\ge m\)，所以 t 是唯一 winner。

证明：两个动作分别引入不超过 E 的权重舍入误差，末次截断分别有小于 1/Q 的误差。因而整数差除以 Q 至少达到声明的 m/Q 下界。这里保守保留 2/Q；异号数向零截断的两项误差不能一般缩成一项。例如连续分数 0.9/Q、−0.9/Q 的输出都为零。

旧任务保护可令 t 为 parent 的唯一 winner，新增任务则使用明确的监督目标。此合同保护指定输入上的动作及声明 margin，不能冒称保护全部 logits，也不替代先前 \(G\Delta^T=0\) 的精确读出合同。parent 无唯一 winner 或本来 abstain 时，应显式处理该策略语义，不静默删掉这些数据后声称全体保留。

value/uncertainty 行和 threshold 的字节不变，且 encoder/input/generation 不变时，其原生输出和 abstain 状态逐点相同。这一结论仍要求实际整 head evaluate 成功，所有动作行的输出范围都通过。

## 4. 无 BP 的候选生成问题

对固定 mask 和冻结样本，可将以下条件写为线性不等式：目标动作的各对分数差满足上述 margin；所有动作分数满足量化后范围所需的保守余量；新参数在原 CellHead 参数界内。引入 t，要求 −t≤δ_ak≤t，并最小化 t，得到一个线性规划。

这里的 LP 是候选生成器。浮点 HiGHS 返回 success 不等于真实整数准入；返回 infeasible 也不等于独立的精确不相容证明。接受过程必须依次为：

1. 将有限浮点提案明确量化为整数更新，并检查参数与 mask。
2. 对声明输入用任意精度整数重算共同 accumulator 与向零除法。
3. 由真实 Rust `CellHeadV1::new` 重新验证 digest 与完整参数，再用原 `evaluate` 验证所有 guards、targets、value、uncertainty 和 abstain。
4. 真实候选 bytes 进入实际 artifact evaluator 与采用 owner。生成器自身不授予发布、采用、奖励或生产权限。

LP 训练点或 guard 点不能自动充当未来未见任务。构造受控软件案例只核验实现、量化和路由合同；模型效用需要另外冻结真实数据、独立评价单位和完整资源成本。

## 5. 受保护 margin 区域

对于任意固定输入，连续实际更新的单行绝对变化不超过

\[
B(x)=\max_a\sum_{k\in M}|\delta_{ak}\phi_k(x)|.
\]

使用 \(B(x)+E(x)+2/Q\) 可保守控制 parent 与 candidate 的实际每行分数差（两个 native 截断分别计入）。因此，只要 parent 实际 winner-gap 大于两倍该界，winner 保持。对输入域使用对应统一 R_k 可得统一的受保护 margin 区域。处在决策边界附近的输入需要实际检查，不能由有限 guard 自动外推。

这一结论解释了两种情况：足够小的更新可能完全不改变动作；要求所有输入的全部 logits 精确不变，可能比业务实际需要的动作保留更强。两种合同必须明确命名并分别验证，不能在遇到失败后把原合同换成较弱条件。

## 6. 原始来源与实现版本

- 原 CellHead 算术：上述固定 Git commit 的 `cell_head.rs`。
- 候选优化接口：SciPy `linprog(method='highs')` 官方文档，https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs.html 。当前本地环境 SciPy 1.17.0；候选结果须记录实际执行版本。
- 本推导不引用或依赖先前 final 集合来作新盲测结论；所有数据身份与用途由各执行协议分别声明。
