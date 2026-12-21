# 两个持久寄存器、一个原有 CellOwner：执行前合同 v1

## 1. 本切片解决的范围

`fair_budget_study` 的 `mem2` 原先只执行 Python 数值参考。这里把 first/latest 对应到**两个独立的 width=1 HIA kernel 实例**，复用已资格的 Q24 库，由原有研究 `CellOwner` 管理**一份组合状态**。每次宏事件最终只调用原有 `_settle` 一次，在同一 SQLite 事务中提交完整 pair 和 receipt。

这是两个 kernel 实例共用一个 durable owner。没有第二个 owner，没有跨 owner 的事务协议，没有分布式原子性结论。组件没有新的 host authority、读回许可或接受资格回调。它也没有把研究 Python owner 换成 Rust Agentd owner。

执行前状态：纯 codec／规划测试可以在本地运行；本目录出现 source、harness 或 PASS 的纯参考检查**不代表**真实 HIA＋owner 四阶段已经执行。真实执行结果必须另行保存进程退出码、原 SQLite、逐事件记录及源清单。

## 2. 固定的数值输入

复用 `../persistent_memory/` 的九份数值输入及原库，不改 emitter、HIA 源、runtime、单寄存器组件或原 lifecycle。资格库 SHA256 为 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`；B3 image SHA256 为 `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`。执行器先核原 `BUILD_RESULT.json`、173-call `QUALIFICATION.json`、九份原源文件及库本体，再加载库。

每个 kernel checkpoint：8 个 u64 header + 1 个 i32 Q24，68 bytes。两个 slot 按 `first, latest` 排序，分别保留 generation、memory epoch、revision、request sequence、present 和 value。两个 header 的 memory epoch / revision 不要求相等；latest 每次更新多一次 RESET，这是其历史的一部分。

公平实验原输入为 int16 整数 `code ∈ [-2048,2048]`，值为 `code/2048`。本切片只使用精确转换

\[
q_{24}=\mathrm{code}\times 8192.
\]

没有 float→Q24 舍入，也没有把 Q24 改成 Q12。组件允许原 ABI 的完整 `[-8·2^24,8·2^24]` 整数域；所选科学输入只使用其中 `[-2^24,2^24]`。

## 3. 宏事件与冻结边界

新增 `scripts/hepta_cells/native_persistent_pair.py` 中的精确类型 `NativePersistentPairComponent`，family=`persistent_memory`，kernel=`hia_first_latest_pair_q24`，只允许 MEM/frozen。`population.py`、`population_owner.py` 只增加这个明确的 exact-type 路由，并复用原 frozen transition 约束。

identity 绑定原库 digest、ABI、两个固定 generation、两个 width、slot 顺序、调度版本、Q24 编码和 state schema。原 owner 的 partition 绑定 principal/agent/cell/run。组合状态额外保存 cell/run execution binding，拒绝换 run 的同名组件。owner lifecycle epoch 与每个 kernel 的 memory epoch、generation 是三个不同概念。

宏 payload 有且只有：

| 字段 | 语义 |
|---|---|
| `schema` | 固定宏命令版本 |
| `owner_epoch` | 当前原 owner lifecycle epoch |
| `source_pair_digest` | 有序完整组合状态的 digest，包含宏序号、身份和 execution binding |
| `macro_sequence` | 严格大于保留宏序号的正整数 |
| `global_reset`、`write` | 严格 bool；外部给定的可观察门控 |
| `value_q24` | 严格 int、在 ABI 范围内；无 WRITE 时也检查，但不写入 kernel |
| `read_first`、`read_latest` | 严格 bool；是否执行实际 READ |

组合状态保留两份 checkpoint hex、`macro_revision`、`macro_sequence`、identity 和 execution binding。每个成功宏只增加一次 macro revision，即使它没有 native 操作；对应的 source-pair digest 仍会改变。每个 kernel 的 native request sequence 独立取该 kernel 的下一 revision。

调用顺序固定如下，不允许把重叠 RESET 合并：

| 条件 | 顺序执行的 proposal |
|---|---|
| `global_reset` | first RESET；latest RESET |
| `write` 且 first 在该次全局 RESET 后为空 | first WRITE |
| `write` | latest RESET；latest WRITE |
| `read_first` | first READ |
| `read_latest` | latest READ |

每宏最多 7 次原 `f0` 调用。没有 gate、没有 read 的事件不 dispatch HOLD；它仍有一次 owner intent/settlement 和宏元数据更新。两个 READ 只在原实验的 8/16/32/64/128 capture 时执行。验证器为对账只读 SQLite 的额外观察不是模型 readout，不冒充免费 native READ。

## 4. 第一次 native 之前的完整预检

先验证现有 pair 的 schema、identity、cell/run、两个 canonical checkpoint、固定 generation 和宏边界。两个 `present` 在完成边界必须一致；first memory epoch 不大于 latest。初始宏必须是完整初始状态。每个 kernel sequence=revision，first revision≤3·macro revision，latest revision≤4·macro revision。

随后验证整个 payload 的字段集合、精确类型、范围、source-pair digest、owner epoch 和宏序号。计划器先生成**全部**子调用的 metadata 和 command bytes，再执行任何 native：

1. 整个宏的 revision/sequence 容量检查；
2. 每个 slot 的全部 revision 增量与 RESET epoch 增量检查；
3. 所有 68-byte command 的 generation/source revision/source epoch/target epoch 固定；
4. work=`1+2·native_calls`，至多 15；
5. 输入、下一状态和最大可能输出的 JSON 字节预算检查。

例如 latest 的当前 revision=`MAX−1`，一个 RESET 能执行而后续 WRITE 会溢出，则**整个宏在第一次 native 前拒绝**。不先 RESET 再发现 WRITE 无法执行。所有 counter 最大值为 `2^63−1`，不会依赖整数回绕。

最大输出预检使用完整操作 trace、64 字符 digest、最长整数/布尔编码和对应 READ 结果上界。68-byte checkpoint hex 长度固定，因此可以在尚未执行 native 时确定下一状态的 JSON 长度。既有 owner deadline 仍然是在返回时检查的 elapsed 上界；这里不声称对 native/SQLite 提供抢占式实时调度保证。

已知预检拒绝返回原 pair 和 `native_calls=0`；原 owner 会记录一次拒绝 receipt，消耗 1 work unit。若预算小到连拒绝 receipt 都不能编码，原 owner 保留 pending，仍没有 native 调用。状态损坏、native 异常/未知返回、预算外结果或中途进程死亡同样不能被当成已提交宏。

## 5. 原 owner 的 admission、提交和恢复

[`lifecycle.py`](../../../../scripts/hepta_cells/lifecycle.py) 的原 `step` 在组件前已经检查身份、population exact type、空闲状态、intent 容量和完整 work reservation，并把 pending intent 持久化。这里不修改这些检查。

组件用两份局部 working checkpoint 执行 HIA proposal。HIA 不持有持久 owner 状态，子调用之后没有 SQLite UPDATE。只有全部子调用与后验布局/readout检查完成，才返回一份 `StepResult`。原 `_settle` 在同一事务中更新 pair JSON、intent receipt、owner sequence 和 work 账本。失败不会只提交 first 或只提交 latest。

相同原 request ID＋原参数先由原 owner 返回旧 receipt，组件不会再次执行。因此历史重放可以跨后续状态和 lifecycle restore，并且增加 0 native calls。新的请求必须带当前 owner epoch 和 source-pair digest；restore 可以恢复旧 memory revision，但不能让新请求沿用旧 owner epoch。

本 runtime 没有 durable native readback。若已经完成若干 proposal、尚未 settle 就中断，旧 pair 保留，原 intent 保留 pending，完整 reservation 保留。原 same-request、新请求、checkpoint 和返回 `None` 的未知 readback 都不能自动重跑。`PENDING_NATIVE_RETURN.json` 是故障注入的观测证据，不是 owner 可以据以放行的 readback。

信任域：原 Python host、源码、进程和组件调用约定可信；runtime 在一个进程内串行使用。现有可变诊断 counter 不是防恶意同进程调用的隔离边界。宏期间检测 counter 变化只能把不一致转为 pending，不提供跨线程线性化或进程安全沙箱。

## 6. exact first/latest 性质

取从一次 accepted global reset 之后（或初始状态起）到当前 accepted 宏为止的 WRITE 事件下标集合 `W`。在 counter 容量足够、没有未决宏、库符合原整数 ABI 时，归纳得到：

\[
\mathrm{present}_{first}=\mathrm{present}_{latest}=\mathbf1[W\ne\varnothing],
\]

\[
first=\begin{cases}0&W=\varnothing\\q_{\min W}&W\ne\varnothing,\end{cases}
\qquad
latest=\begin{cases}0&W=\varnothing\\q_{\max W}&W\ne\varnothing.\end{cases}
\]

证明分三类：RESET 清空两个寄存器；首次 WRITE 同时确定 first 和 latest；以后 WRITE 只 RESET→WRITE latest，first 保留。无 WRITE 的普通宏与 READ 都复制原整数 payload；native header 可以增长，value 不做衰减乘法。所有值均为原 i32 比特精确复制，误差为零。显式 RESET 改变记忆区间；owner restore 改变历史起点，分别受其合同约束。

这是一种 q=1 的持久状态，不属于统一严格收缩网络的长期遗忘界。它证明的是受给定门控控制的确定性存储，不证明学会了什么时候写/读/忘、任务泛化、整个 agent 稳定或 RSI。

## 7. 预先固定的四进程验证

`fair_inputs.py` 只读既有 40 个数据文件：8 个 `test_raw.npz`＋32 个完整首序列 CSV。它核固定的 8 seeds、4 families、128 events、5 captures、int16/boolean 布局，并从原事件下标直接选 first/latest，与原 CSV 逐行比较。输出新的输入 pin 到科学原件目录以外；不生成 RNG 数据、不导入训练器、不 fit。

执行器要求显式 `--expected-fair-pin-sha256`，并在每个正常阶段前后核原件。原学习实验曾有元数据收尾故障，不能假设它原目录存在完整最终 MANIFEST；这个 40 文件 pin 只固定本切片实际消费的原件，不改写或冒充原学习实验结果。

| 独立进程 | 实际目标／固定期望 |
|---|---|
| `live` | 32 个独立 run×128 事件=4096 个 accepted 科学宏；逐项 state/readout/command-count 对账；主 lifecycle 与 pending fixture 各两次 WRITE；3 次 native=0 的预检拒绝；历史 replay=0；expected exit 0 |
| `cold` | 重新打开原 DB；32 个科学尾请求＋1 个历史请求 replay=0；主 pair READ；真实 checkpoint restore；旧 owner epoch 新请求拒绝；新 epoch READ；总计 4 native calls；expected exit 0 |
| `pending-kill` | 原 pending fixture 已有非空 pair；宏先 global RESET 两个，再 first WRITE，再 latest RESET；第 4 次真实 native 返回后 `os._exit(79)`，未执行 latest WRITE、未 settle；expected exit 79 |
| `pending-cold` | 再开原 DB，验证 first/latest 都仍为中断前的旧 pair；pending、reservation、owner sequence 保留；四条原 owner 操作拒绝；native=0；expected exit 0 |

故障注入只包裹新增 pair 组件的 `_native_proposal`，先实际调用原实现，记录真实源/命令/返回，然后退出。没有替换原 `f0`、原 runtime、原 owner 或制造 fake `StepResult`。原 SQLite 和日志均保留；发生不符合期望的退出就停止，不自动重试本数据目录。

记科学部分的实际 native 次数为 `N`：

\[
N=2R+F+2W+2C,
\]

其中 R 是 global reset 数，F 是重置区间中的 first 新写数，W 是 WRITE 数，C=32·5 是 capture 事件数。四阶段完成时预期 4106 个 committed 宏，其中 4102 accepted、4 个预检拒绝；科学4096＋生命周期 accepted6。committed native 次数 `N+22`，中断但未提交的 native 次数4。总 committed work=`4150+2N`，pending 另保留16的 reservation。

## 8. 成本口径：292B 不是完整组件

| 项目 | 范围和上界 |
|---|---|
| 两个原始 checkpoint | 136B，其中数值 payload 8B、kernel metadata 128B |
| 完整计划的 command bytes | 最多7×68=476B，首 native 前已构造 |
| 一个实际 native 调用的三个 ABI buffer | source68＋command68＋output88=224B |
| 原 runtime 实际三个 ctypes allocation | 上项＋每 buffer 前后16B guard 和终止 NUL，共323B；同一时刻只执行一个 f0 |
| 组合 JSON | 两个 checkpoint 的 hex 字符串272字符，加 schema/identity/run/macro metadata；逐事件记录实际字节数 |
| receipt／输出 | 包含 source/next pair digest、逐 native trace、readouts、成本和原 owner 注解；记录实际 JSON 字节数 |
| Python、SQLite、commit copies | 额外存在；没有用上述固定 ABI 字节之和代表它们 |

既有公平报告的292B只是“两份 raw checkpoint＋一个 workspace＋一个 output”的理想串行投影。这里还会同时保留原 JSON、working pair、所有计划命令、返回 bytes、guarded buffers、SQLite 缓存和 receipt。因此不把292B写成当前完整组件内存占用。

每事件记录真实 `native_ns`、原 owner 测到的 component invocation time、外部 `owner.step` roundtrip，以及两者之差（owner/framework开销）。只读 SQL inspection 单独记时，JSONL 记录及整个进程的成本在 phase wall/CPU/RSS 中报告。whole-process RSS 包含既有输入、Python/NumPy、SQLite 和证据，不冒充组件专属峰值。重放不会重复扣旧 receipt 内的 native/component 时间。

这些计时是本验证负载的实测，不与原批量 NumPy 学习报告混成同硬件、同调度、同预算速度胜出。此切片没有再训练 head，没有改变科学模型排序，也没有因此消除其余生产接入或 RSI blocker。
