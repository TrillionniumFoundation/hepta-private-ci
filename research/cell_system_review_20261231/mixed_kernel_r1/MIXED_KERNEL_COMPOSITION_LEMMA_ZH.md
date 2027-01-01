# 异构 Cell 的组合条件：共同协议与独立状态语义

本文给出当前混合分派源码的条件性数学说明，并把结论映射到待执行的测试。它不是 Rust 编译器证明、完整 journal 实现证明或系统能力实验。

审阅源码为 `cell_mixed.rs`，10,131 字节，SHA256 `305676ef021c2ac1a9e8669e8eee16717e421e6b4c169d654a15770914679c7f`，Git 对象身份 `2ea607e51b03818713ec5869bcaca66268f0fc4e`。新增 Program 与 PhaseBelief 两个变体，原 Sparse、Temporal、TemporalV2 保留。此处五种 kernel 表示与七个功能族、十一种角色处在不同层次。

## 1. 分派保持引理

令 K 是五种具体 kernel 之一，C_K 是其配置空间，S_K 是其 checkpoint 空间，X 是既有 `CellKernelTickV1` 的输入空间。把具体一步写作

\[
T_K:C_K\times X\times(S_K\cup\{\bot\})
\longrightarrow (S_K\times Y)\cup E.
\]

Y 表示既有信号，E 表示既有错误。这里的函数是数学抽象：结论假定具体实现对完整输入与原状态产生确定结果，在同一运行语义下执行，所需 Box 分配成功，且没有 panic、进程中断或未纳入输入的外部状态变化。\(\bot\) 表示没有先前 checkpoint，而非一个可以与任意具体状态互换的零向量。

定义配置注入 \(J_K:C_K\to C_{mixed}\) 和状态注入 \(I_K:S_K\to S_{mixed}\)，它们分别增加相应枚举变体。类型正确的投影 \(P_K\) 去掉这个变体与 Box；遇到其他变体时返回 `StateTransitionRejected`。

**命题。** 对任意配置 c、输入 x 和同类型先前状态 s，当前源码的混合一步满足

\[
T_{mixed}(J_K(c),x,I_K(s))=
\begin{cases}
(I_K(s'),y),&T_K(c,x,s)=(s',y),\\
e,&T_K(c,x,s)=e.
\end{cases}
\]

没有先前状态时，右侧与左侧均采用 \(\bot\)。对于错误类型 \(I_L(s)\)，\(L\ne K\)，混合一步在调用具体 kernel 之前返回类型拒绝。

**证明。** 对配置枚举作五分支穷举。每个分支先以 `previous.map(P_K).transpose()?` 取得具体状态，再以同一 input 引用调用原 `config.step`，最后只用相应变体包裹 next，原 signal 逐值返回。`?` 保留原错误。`None` 经 `map` 与 `transpose` 仍为 `None`；错误变体在投影处返回错误，因而不会到达具体 `step`。所有分支具有相同结构，不改变 kernel 的数值与状态更新公式；额外枚举分派和 Box 分配的成本不由此等式量化。证毕。

同样的分支检查给出两个直接结论：`validate_runtime` 完整委托具体配置；`validate_frontier` 在正确投影后完整委托具体配置。它们不会把 PhaseBelief 的浮点相位概率先量化成 Sparse 状态，也不会把 Program 的离散状态解释成连续信念。

## 2. 有限序列推论

给定固定 kernel/config 与同一有限输入序列 \(x_1,\ldots,x_n\)，若每一步满足上述前提，则混合执行的每个 checkpoint 都是具体执行 checkpoint 的同变体注入，信号与首次错误相同。

证明按序列长度归纳。初始状态为同一具体状态的注入，或两边均无状态。归纳步骤直接应用分派保持引理；若出现错误，两边在同一步取得同一错误，无需为错误之后虚构状态。

对每个成功状态，源码的 `digest`、`sequence`、`bounded_encoded_bytes` 分支均返回具体 checkpoint 对应方法的结果。这只表明当前接口返回值保持一致。它不证明 allocator 的峰值 RSS 相同，也不把枚举、Box、配置表、journal 索引或 transport 的内存费用纳入已编码字节数。

`into_sparse_checkpoint` 仅接受 Sparse；包括新增两种 kernel 在内的其余变体返回 `IncompatibleBundle`。因此，多种 kernel 可以共享协议，但共同协议没有授予跨状态空间的强制转换。

## 3. 多分区交错与恢复的额外前提

要从这个局部引理推出 journal 中的等价恢复，还需要既有 owner 实现兑现下列条件：每个分区绑定原配置与类型；重放使用原记录的完整输入和顺序；跨分区记录不会悄悄替换该分区状态；原 witness、writer epoch、版本、输入身份与成本校验仍执行；有外部推理时使用原 operation 的执行回执或原结果读回，而非追加一次推理。

在这些条件成立、每个分区收到相同局部输入子序列时，可以对全局记录前缀归纳：本条记录只更新其所属分区，再对该分区应用上述引理，其他分区状态保持原值。结论是各分区的具体状态相符；不声称不同分区顺序可任意交换，也不声称两个具有不同分区表的 journal 整文件字节相同。

全局调度、共享预算、跨细胞消息或随机环境可能影响后续输入，因而“各 kernel 可组合”本身不能推出“任意拓扑与调度下行为不变”。学习器修改 kernel、参数或状态 schema 也超出固定配置前提，必须另走显式版本迁移与采用路径。

截止时间属于原操作合同。恢复时仍使用原 deadline；若决定或提交时已经逾期，就应保持原晚到结果的 abstain 和 `DENY_ALL`，而不能借重新打开 journal 生成新的时间额度。这一性质依赖 owner 的原操作身份和恢复实现，不能仅由枚举分派证明。

## 4. 对应的六项执行验证

Program 和 PhaseBelief 各有三个具体用例：交错执行并与纯类型参考比较；错误 checkpoint/frontier 或改变配置表的拒绝；原 pending operation 的恢复。比较覆盖完整 checkpoint 与逻辑 receipt，使用实际文件关闭后重开，并核对 transport 执行次数、读回次数以及原 journal/witness 是否在拒绝后保持原样。

PhaseBelief 的恢复例保留初始物理时点10、后续观察时点400010和原deadline400100。把 deadline 增加1的请求应在读 transport 前被拒绝；合法原身份读回后，晚到决定应 abstain，checkpoint 的物理时点仍为400010。这里验证的是四相已知参数状态；未知速率 Gamma 联合后验、Gaussian 连续先验、真实后台重启、GPU/NPU和外部动作均需自己的执行材料。

这些六例为非静态行为提供验证，不能由本文或格式器通过代替。本文形成时，新候选已完成实际格式化，首次 crate 测试仍等待固定依赖准备与 Clippy 完成；最终执行结果应另以冻结源码和原 JUnit 记录。

## 5. 对干细胞选择的含义

可复用的干细胞基座应定义观察、提议、状态、成本、身份、恢复与版本采用协议，同时允许不同的充分状态和转移规律。这里已经给出一种局部可检查的组合构造：保留具体 kernel，以带类型的和类型组织多分区系统。它使新增动力核不必重写 owner/journal，也避免为了表面统一而丢失连续年龄或离散程序状态。

分化数量应由任务需要、状态充分性与可测成本决定。五种当前 Rust kernel 不等于五个完整功能族，新增两个枚举变体也不等于完成两种智能能力。系统级 RSI 仍需要改进器产生可归因的新版本，经过独立任务评价与原 owner 采用，并在未来多代带来计入探索、失败和部署成本后的收益。
