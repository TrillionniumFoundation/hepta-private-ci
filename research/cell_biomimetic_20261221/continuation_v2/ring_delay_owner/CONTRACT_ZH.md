# HIA 环形延迟记忆接入原研究 CellOwner：待执行合同 V1

## 1. 本轮边界与固定来源

本切片把已通过真实数值资格的 `cell_ring_delay_q24` 接到原 `scripts/hepta_cells/lifecycle.py` 的 SQLite `CellOwner`。新代码在独立源码投影中开发；旧 pair 的冻结源码、实际 workspace、归档和数据库不变。这里交付源码、接口合同、纯 codec/preflight 检查与待执行的四进程夹具，**冻结时尚未执行本切片的 native/owner 资格**。只有后续真实日志与原数据库可以支持 PASS 结论。

复用的固定数值身份：

| 项目 | 身份 |
|---|---|
| 原数值源码 freeze SHA256 | `a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416` |
| 原 HIA library SHA256 | `aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0` |
| 原库文件 | `libcell_ring_delay_q24.so`，33,576 B |
| 固定 B3 SHA256 | `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a` |
| 原有限数值资格 | 2,185 次实际调用、98 次拒绝零写；本轮只核原 receipt 和字节身份，不重跑 |

原数值合同与证明在 [delay_line/CONTRACT_ZH.md](../delay_line/CONTRACT_ZH.md)。此前另行执行的 2,048 次保存输入资格也不在本轮重新执行。新实现不修改 HIA 源、编译器、原 integer oracle、原数值资格脚本或现有 owner 的 pending 规则。

## 2. 实际接口与分层

`NativeRingDelayRuntime` 只加载上述固定 SHA 的库，调用原 `f0(source, output, workspace)`；三个 buffer 独立分配，保留 source/workspace 原字节和 output poison，检查首尾 guard。成功返回还检查整帧形状、代际、revision、sequence、head/count/slots 与实际 READ 标记。输出来自真实 f0；host 校验不代替 native 调用，也不提供持久 readback。

`NativeRingDelayComponent(runtime, cell_id, episode_id, capacity, lag, kernel_generation)` 是冻结的组件。仅 exact runtime 类型可构造；仅 exact component 类型可通过 population registry。最小路由改动将它限制到 `MEM / persistent_memory / hia_ring_delay_q24 / frozen`。其他职责仍是原有职责，不新增第八类；没有本地参数训练或 adoption 接口。

capacity \(C\in[1,64]\)、固定 lag \(\ell\in[0,C-1]\)、kernel generation \(g\in[1,M]\) 进入 immutable identity，\(M=2^{63}-1\)。cell/run 进入执行 binding 和每份 state。原研究 owner 同时绑定 principal、agent、cell、run、组件 identity、生命周期 epoch、request ID、完整 payload 和 budget。

持久 state 的字段为：

| 字段 | 含义 |
|---|---|
| schema、identity | 固定布局和组件身份 |
| execution_binding | 固定 cell_id 与 episode_id |
| macro_revision | 已提交宏计数，范围 0..M |
| macro_sequence | 调用者的新宏序号，严格前进，允许间隙；不小于 macro_revision |
| checkpoint_hex | 原 HIA 完整 checkpoint，唯一 lowercase hex 表示 |

payload 只有 `schema, operation, owner_epoch, source_state_digest, macro_sequence, value_q24` 六个字段。`source_state_digest` 包含整个 state，因此也绑定原 checkpoint、身份、cell/run 和宏序号，不能只匹配裸数值而覆盖生命周期绑定。SHA 是内容身份，原 owner 的持久状态才提供执行来源；本接口不把调用者自报的 hash 当成权限。

新请求要满足 `owner_epoch == context.epoch`、完整 source digest 相同、macro_sequence 严格前进。历史相同 request 的已提交 receipt 由原 owner 的现有路径返回，不经过组件或重新调用 f0。相同 ID 配不同 payload 仍由原 owner 拒绝。

## 3. 两种宏操作

| operation | native 顺序 | 结果 |
|---|---|---|
| `push_read` | PUSH(value_q24) → READ(固定 lag) | 一个新完整 checkpoint、一个实际 native READ 值 |
| `reset` | RESET | 清空 ring、增加 memory epoch；readout 为 null |

Q24 value 是 builtin Python int，范围 \([-8\cdot2^{24},8\cdot2^{24}]\)，bool 不算 int。RESET 的 value 必须为 0。没有独立 host READ、HOLD 或恢复重算入口；不提交宏时持久 checkpoint 保持不变。

READ 的 lag 按 PUSH 事件计数，而不是总 native 调用、宏数量或墙钟。C=5、lag=4 时，PUSH 第 n 个值后读到第 n−4 个值；前四次历史不足。历史不足是**成功 native READ**：valid=false、value_q24=0、read_epoch 为当前 memory epoch，仍推进原 kernel revision/sequence。第五次如果真正历史值是零，必须是 valid=true、value_q24=0。消费者须使用 valid，不能把不足历史当成真实观测零。

一宏的两次 f0 都是 proposal。组件只在两次返回且全部校验完成后交回一个 `StepResult`；仅原 owner `_settle` 把整个 state 与 receipt 一次提交到 SQLite。PUSH 的中间 checkpoint 不写入 owner。无效返回、guard 变化、异常或进程退出均不能部分提交。

## 4. 宏边界、计数与容量的可核验关系

从一个初始或显式恢复的完整 checkpoint 出发，设已保留的宏历史中 PUSH→READ 宏为 p 个，RESET 为 z 个，则：

\[
m=p+z,\qquad r=2p+z,\qquad e=1+z.
\]

因此完整宏边界满足：

\[
m\le r\le2m,\qquad e=2m-r+1,\qquad s=r.
\]

这里 m 是 macro_revision；r/e/s 是原 kernel revision、memory epoch、request sequence。本 profile 的 kernel sequence 每步加 1，虽然原数值 ABI 允许间隙，组件只使用这个更窄的 profile。上述关系在初始状态、完整 PUSH→READ、完整 RESET 下直接保持；restore 恢复的是整份旧 m/r/e/s，再由 owner 增加独立的生命周期 epoch。单独 PUSH 后的帧不能冒充已完成 PUSH→READ 宏，因为 m/r/e 的关系不满足。

仅上述等式仍不足以约束 ring 中的实际历史长度。由 p=r−m、z=2m−r，宏层另外检查：

- 若 z=0，从未 RESET，必须 `count=min(p,C)`、`head=p mod C`。
- 若 z>0，最近一次 RESET 后的最低 PUSH 数是 `count`（未满）或 `C+head`（已满），它不得大于 p。

例如 C=5、m=2、r=3、e=2 的 profile 只有一次 PUSH→READ 和一次 RESET，不能保存两项当前历史；m=2、r=4、e=1 从未 RESET，则必须有两项历史，不能只剩一项。两种在宽泛数值 ABI 下可解析的帧均由本宏 profile 拒绝。

原 kernel 对 capacity/head/count/未用槽/数值范围的所有结构检查仍保留。宏层的可达性条件不认证任意外来帧就是本 owner 历史，也不等于完整历史日志。原 owner 保留的 checkpoint 与请求绑定承担来源责任。

首个 native 调用之前，完整宏已经完成以下检查：

1. frozen identity/cell/run、source frame、owner epoch、source-state digest、宏序号和精确字段类型。
2. m<M；若宏有 n 次 native 操作，r≤M−n、s≤M−n；RESET 还需 e<M。尤其 r=M−1 时 PUSH 本来可以成功，但后续 READ 无法再推进，所以整个 PUSH→READ 在任何调用之前拒绝。
3. 先构造全部 1 或 2 份 command 的 expected generation/epoch/revision/new sequence/target epoch，并检查完整逻辑 work 与 input/state/output JSON 上界。
4. 第 2 次命令依据已预检的第 1 次 metadata 后继构造；实际第 1 次输出必须逐项匹配该后继，才允许第 2 次调用。

所有计数和数据解析使用有界整数；不会通过回绕取得下一代际。恢复后即使裸 checkpoint 再次与历史相同，旧 owner_epoch 的新请求仍拒绝；旧历史 request ID 只能取回既有 receipt。

## 5. 预算、字节和耗时口径

每个宏的逻辑 work 定义为：

\[
W(C,n)=1+(C+1)n.
\]

这是反映 capacity 遍历的**逻辑账本单位**，不是硬件周期、FLOPs 或速度模型。原 kernel 校验并复制全部 C 个槽，runtime 又检查实际整帧，因此不能把两个调用说成常数总成本。C=5 时 PUSH→READ 为 13，RESET 为 7，已知 native 前拒绝为 1。真实 owner fixture 每请求预留 16；所有成功或已知拒绝由原 settlement 按结果结算，pending 保留完整 16，不按“已完成一半”退还。

| 范围 | 字节 |
|---|---:|
| 原 kernel checkpoint | 64+4C |
| 单次 output | 84+4C |
| 单份 command | 72 |
| 同时活跃的三段 ABI 原载荷 | 220+8C；C=5 时 260 |
| 实际 ctypes 三 buffer 分配量，含 32 B guard 与各自 NUL | 319+8C；C=5 时 359 |
| 预先保留的全部 command | 72n；PUSH→READ 为 144 |

这些数值没有包含 Python 对象、多个 bytes 副本、hex/JSON、owner 的状态/意图/receipt、SQLite WAL、旧 checkpoint、IPC 或进程 RSS。待执行脚本逐宏保存 input/state/output/receipt canonical JSON 的实际字节、native_ns、组件计时、owner roundtrip、owner 框架差值以及额外只读 inspection 时间；各进程另记录 wall、CPU、整进程峰值 RSS 和关闭后的 DB 大小。不能把 260 B 或 359 B 称为完整组件内存。

runtime 的 success 校验会检查返回槽和 READ 值，不返回自己计算的替代值。这部分 host 成本必须保留在组件总成本里。即使一次测试数值核很快，也不能据此推断完整 owner 路径或相对其他模型的性能。

## 6. 小型四进程实际资格计划

本轮资格只验证新增生命周期连接，不重跑原 2185/2048 数值资格，不读新科学数据、不拟合模型、不重新评分。

固定 profile 为 C=5、lag=4、generation=7。主序列先 PUSH→READ `[0,Q,-Q,2Q,-2Q,3Q]`，第五项保存真实 restore checkpoint；再 RESET 和 PUSH→READ(7Q)。零值与不足历史、第一次满环和覆盖因此都有明确观察。pending 分区先通过五次 PUSH→READ 写入 `[Q,2Q,3Q,4Q,5Q]`，使中断前状态确实非空。

| 阶段 | 计划行为 | 预声明 native 次数 | 预期退出 |
|---|---|---:|---:|
| live | 主序列 7 个 PUSH→READ +1 RESET；3 个 known refusal；pending 基线 5 个 PUSH→READ | 25 | 0 |
| cold | 新进程恢复同 DB；3 条旧 receipt 零调用；新 PUSH→READ(8Q)；显式 restore；旧 epoch 新请求拒绝；新 epoch PUSH→READ(6Q)；再重放新旧 receipt | 4 | 0 |
| pending-kill | 新进程在原 pending 分区执行 PUSH(6Q)，真实返回后、READ 前 `os._exit(79)` | 1，未提交 | 79 |
| pending-cold | 第四进程恢复原 DB，拒绝同请求、新请求、checkpoint、未知 readback | 0 | 0 |

若全部实际观察与计划一致，应有 19 committed=15 accepted+4 known refusal，accepted 中 14 个 PUSH→READ 和 1 个 RESET；29 committed native，另 1 pending native；committed work=14×13+7+4=193，pending 预留 16。它们目前只是预声明，实际报告必须来自进程和数据库。其余六个职责为未调用的占位组件，不算整个七职责系统通过资格。

注入通过包装本新组件 `_native_proposal` 实现，先调用原真实 native runtime，记录实际 source/command/output/status、native_ns、PID 和仍保留的旧 state，然后退出。不能用 mock f0、Python 参考输出或伪造 readback 替代这一步。父驱动在下一进程打开数据库之前，另行完整复制当时的 main/WAL/SHM 原文件并记录 size/SHA。pending-cold 继续使用原 SQLite，不用拷贝生成一个新 owner 状态。

原 `reconcile(..., lambda _: None)` 只是“未知 readback”拒绝探针；不会提供一个构造的成功结果。即便本 kernel 是纯函数，原 owner 的 pending 规则仍禁止自动重跑。source/history 只读观察用于验证和下一请求的 source binding，不作为任务的免费 READ 特征。

## 7. 文件与成功判据

| 文件 | 作用 |
|---|---|
| scripts/hepta_cells/native_ring_runtime.py | 固定库、准确 wire parser、独立缓冲区、原输入/guard/完成帧检查 |
| scripts/hepta_cells/native_ring_delay.py | 冻结 profile、完整宏预检、两 proposal 后交回一个 StepResult |
| population.py / population_owner.py 最小新增 route | 原研究 owner 的 exact-type MEM/frozen admission |
| owner_fixture.py | 固定来源、原 owner population、明确输入与 source freeze |
| verify_owner.py | 四个真实进程、原 SQLite、受控退出和成本记录 |
| run_four_phases.py | 一次全新目录运行；首个意外失败即停止，原日志保留；不重试、不覆盖 |
| check_owner_evidence.py | 只读原 DB，使用原独立整数规范核对每个真实 receipt 与中断 proposal；不构造 owner 或加载库 |
| test_contract.py | 纯 codec/preflight 测试，不执行 native/owner |

成功需同时满足：固定 source/旧数值源/原 library 身份未变，四个不同 PID 的实际退出符合计划，全部 accepted checkpoint 与 READ 位模式符合独立整数规范，原 SQLite 精确对应每份 retained receipt，错误与历史重放不加 native 调用，恢复后的 owner epoch 正确，中断保留旧完整 state 和 pending，所有费用从实际原件重算，无未知阶段被补跑。

即便上述成功，结论仍只覆盖本研究 owner 的具体有限生命周期。它不是多 owner 原子协议，不是 Rust owner/daemon 资格，不是学得的门控，不证明任务收益、一般 agent 稳定或 RSI。所有 CPU/native、owner 总路径和学术质量结论分别记账。
