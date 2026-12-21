# 持久 MEM：Q24 首事件寄存器与真实研究 owner 接线合同

状态：源码与预定验收合同；实际 B3 / native / owner 执行结果须分别读取对应结果文件。此文件不预先宣布通过。

本切片提供 **write-once / hold / read / reset** 的有界持久状态，不训练写入策略、检索策略或读出头。它是七职责中 MEM 的一种冻结实现。输入已经是有明确来源的 Q24 整数；谁选择 cue、何时允许写入与重置仍由调用者和现有 owner 决定。它不证明任务收益、跨任务学习、RSI、Rust Agentd 采用或云环境执行。

## 1. 直接复用的实现

- [旧 HIA head 构建](../../native_head/build.py)：原 recovered B3、原 `compile_stage`、原 CPU 三缓冲 ABI、原 ELF 链接参数。仅更换本切片源码和模块名。
- [既有 SQLite CellOwner](../../../../scripts/hepta_cells/lifecycle.py)：原 pending intent、事务提交、请求重放、checkpoint 与 restore。新增组件不重写该 owner。
- [原 population typed dispatch](../../../../scripts/hepta_cells/population_owner.py)：新增独立 exact type；原 HIA temporal 和参数化路径保持原合同。
- [组合与 RSI 协议](../../CELL_COMPOSITION_AND_RSI_PROTOCOL_ZH.md)：持久 MEM 的 `q=1` 不属于严格收缩连续子网络的定理范围。

相对链接从本目录解析。完整 checkpoint / request / output 的摘要只是字节身份和一致性绑定，不把它称作认证或许可。研究 owner 仍信任 host component 与回调。

## 2. 形式状态与操作

固定宽度 `1 ≤ w ≤ 64`；`Q=2^24`，每坐标 `m_i∈[-8Q,8Q]∩Z`。闭区间两端包含 `±2^27`，需要 29 位有符号表示，i32 精确容纳。除复制值之外无数值运算、重采样、舍入或饱和。`C=2^63−1` 为元数据上限。

状态为 `(g,e,r,s,p,m)`：固定 kernel generation `g∈[1,C]`，memory epoch `e∈[1,C]`，accepted revision `r∈[0,C]`，最后接受的 request sequence `s∈[r,C]`，present `p∈{0,1}` 与长度 `w` 的向量。要求 `e≤r+1`；`r=0` 必须 `(e,s,p)=(1,0,0)`；空状态必须所有坐标为零。这些是结构可达性的必要条件，不能证明 checkpoint 确由 owner 提交。

命令显式提供 `expected_g/e/r`、正整数 request sequence、target memory epoch。接受前须匹配当前 `g/e/r` 且 sequence 严格大于 `s`。owner 的字符串 request ID 与局部 sequence 分别保留；sequence 不承担请求去重权威。

| opcode | 前提与状态结果 | readout |
|---|---|---|
| WRITE=1 | `p=0`；`m←input`、`p←1`；同一 memory epoch 已写入则拒绝 | 无 |
| HOLD=2 | `p,m` 原整数值逐位复制 | 无 |
| READ=3 | `p,m` 原整数值逐位复制 | `valid=p`，原 `e,m`；空状态返回 invalid 与全零 |
| RESET=4 | `e←e+1`、`p←0`、`m←0` | 无 |

每个接受操作，包括 READ/HOLD，均 `r←r+1,s←request_sequence`；不会声称完整 checkpoint 不变。RESET 是明确遗忘边界。非 WRITE 的输入向量必须全零；非 RESET 的 target epoch 必须等于当前 epoch。更换 kernel generation 需要外层新版本/迁移，不可通过本操作修改。

## 3. CPU ABI 与拒绝零写

固定入口 `f0(readbuf source, mutbuf output, mutbuf workspace) → u32`。CPU 调用为三个 pointer/length 对。可信宿主分配三个**互不重叠**的缓冲区；本 ABI 不检查宿主地址别名，不把该域外情形纳入零写承诺。

所有整数均 little endian。source 和 workspace 各 `64+4w` 字节。

| u64 字索引 | source checkpoint | workspace command |
|---|---|---|
| 0 | schema=1 | schema=1 |
| 1 | width | opcode |
| 2 | kernel generation | expected kernel generation |
| 3 | memory epoch | expected memory epoch |
| 4 | accepted revision | expected revision |
| 5 | last request sequence | request sequence |
| 6 | present | target memory epoch |
| 7 | reserved=0 | reserved=0 |
| 字节 64 起 | w 个 i32 memory 值 | w 个 i32 输入值 |

output 长度严格 `80+8w`：最初 16 字节为 `(read_valid,read_epoch)`，之后为完整 next checkpoint `64+4w` 字节，末尾为 `w` 个 i32 readout。非 READ 时 read prefix 与 readout 全零。READ 空状态的 read_epoch 仍为当前 epoch。

成功返回 output 的字节数；拒绝保留 output **每一个字节**，且 source/workspace 始终只读：

| 返回值 | 含义 |
|---|---|
| `0xffffffff` | 形状、schema、范围、保留字段、规范零或 target epoch 不符 |
| `0xfffffffe` | `g/e/r` 不匹配，或 request sequence 已过期 |
| `0xfffffffd` | 已写入状态拒绝再次 WRITE |
| `0xfffffffc` | revision 已达上限，或 RESET 的 epoch 已达上限 |

验证优先序固定：header/shape/结构 → **所有** source/input 坐标 → `g/e/r` → 计数耗尽 → sequence → target epoch → occupied WRITE → 输出。耗尽检查先于 sequence，故 revision 到上限的合法框架返回 exhausted。源中任意最后坐标不合法也必须零写；不能边校验边输出。

最大 source 与 command 各 320B，output 592B，总计 1232B。读写索引分别最高 319 与 591。元数据先限至 `C`，随后最多做 `C+1≤2^63` 的无符号结构校验；接受更新之前再拒绝耗尽。宽度算术最多 592，无未校验的长循环或整数溢出路径。输入 i32 经有符号扩展读取，再保留低 32 位写回，负值逐位一致。

## 4. 精确保留与有界性的简单证明

初始 `p=0,m=0,e=1,r=s=0` 满足不变条件。首次成功 WRITE 后 `p=1,m=c`，其中 `c` 已逐坐标检查范围。之后，在没有 RESET 的任意有限接受序列中：HOLD/READ 仅复制 `p,m`；再次 WRITE 被拒绝且不产生候选；所有其他拒绝保持原状态。故归纳得到每次有效 READ 的 Q24 整数向量都**恰为 c**，误差为零，与此前 HOLD 次数无关。此处不是浮点近似结论，也不是从有限测试外推无限时间；执行次数仍受计数、存储和预算上限约束。

RESET 清空向量并将 epoch 加一；下一次 WRITE 建立新的归纳起点。范围由输入检查、逐位复制和清零维持；revision/sequence/epoch 由先校验后更新保持有界。源 checkpoint 结构校验使该证明不依赖 runtime 把非法状态默认为合法。

本寄存器故意保留不衰减方向，即 payload 上 HOLD 的增益为 1；它并不满足统一严格收缩 `ρ<1`。这与先前首 cue 任务的收缩记忆限制一致，但不证明一个 agent 的长期状态稳定或已学会选择有用记忆。

## 5. SQLite owner 的实际边界

后续 adapter 使用 distinct frozen `NativePersistentMemoryComponent`，population 只允许 `MEM / persistent_memory / hia_first_cue_q24 / frozen`。其他六职责在本功能 fixture 中使用明确标记的占位组件，不能据此宣称七职责共同闭环。

组件把原始 checkpoint bytes 以 canonical hex 放进 JSON state，固定 identity、宽度、generation、实际 library SHA 与 cell/run execution binding。payload 另绑定真实 `StepContext.epoch` 和当前 checkpoint SHA。**owner epoch** 是原 SQLite 生命周期代数；**memory epoch** 是 HIA RESET 的局部遗忘代数；**kernel generation** 是固定代码/配置版本。三者不能互相代替。

提交后复开同一数据库，由原 owner 恢复 state、population 和请求回执。相同 request ID+原参数通过原 `CellOwner.step` 返回历史回执，native call counter 不增。不同 request ID 的旧 checkpoint/owner epoch 绑定返回显式 rejected output，原 state 保留。请求内容冲突仍由原 owner 拒绝，不修改其 fingerprint 规则。

没有持久 native readback store：若 f0 完成后、SQLite 提交前进程死亡，原 intent 仍 pending。下一进程不得猜测执行结果、自动再运行或假造 readback。保留 pending 与 reservation，明确要求真实外部 readback 或另行生命周期恢复。本切片关闭的是**已提交后的恢复、重放与陈旧请求隔离**，不声称所有崩溃点恰好一次执行。

## 6. 预定验证与成本

`cases.py` 固定边界列表，`reference.py` 为独立 Python 整数规格。`verify_native.py` 只调用真实 B3 编译的 `.so`，逐次保存前后全字节、状态码、输入/guard 不变、native_ns。实际比较全部 output，不只比较读出值。另固定首 cue trajectory 和计数上限邻域，不按结果筛选案例。

独立 owner harness 将分别保存 live/cold 阶段的请求、checkpoint、SQLite 数据库、call 计数、重放回执和 stale/pending 拒绝。冷阶段必须新进程读取 live 保留的数据；不得新造 owner 或重新写入首 cue。数值 native 测试、Python owner 生命周期、原生 Rust owner 与科学收益是四个不同主张。

成本分列编译 wall、native call/native_ns、component work units、owner IO 与阶段 wall/CPU。首 cue 功能确定性测试没有学习 seed，不做显著性结论。
