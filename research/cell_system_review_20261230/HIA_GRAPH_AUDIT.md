# HIA、细胞图与递归改进：当前源码审计和原生执行增量

审计基线：`adb081b28a1daa46552f022510e37db7a520270b`，日期 2026-12-30。
本次读取主干源码与保留的原始证据，并新增实际 HIA 图回放；历史通过数与本次执行分开计数。

## 1. 结论

Hepta 已有支持异质、持久细胞系统的具体接口，HIA 也已拥有真实机器码数值组件。
当前最需要推进的是**有类型数值内核、实际宿主、学习采用与后继消费之间的连接**。
源文件中的功能族名称、一个七维比较矩阵、一次 native 算术资格分别描述不同对象。
它们不能互相替代为“七类自然智能细胞已全部工作”的证据。

本轮关闭了一个明确的有限执行缺口：先前只有 Python 比较图及其到 HIA 原语的数学映射；
现在对同一冻结图逐坐标执行了 HIA，下一事件真正使用这些原生结果。
全部 32 条轨迹、13,440 次事件和 53,760 次 HIA 调用与预先保存的数学轨迹逐字节一致。

## 2. 当前能力矩阵

| 层次 | 当前可核实状态 | 尚需推进的连接 |
|---|---|---|
| `CellKernelV1` | sealed、类型化 checkpoint、frontier 校验、状态步进和有界读出均已存在。 | 接纳新内核需要真实 checkpoint、确定性重放及完整更新合同。 |
| `CellMixedKernelV1` | 明确支持 Sparse、Temporal V1、Temporal V2 三个 variant；不同状态类型不作隐式转换。 | 这里还没有 HCSN phase variant。role 包装也不会自动创造 HCSN 动力学。 |
| Temporal V2 genesis | 已有 Q61 状态继承、typed genesis、journal 与跨进程冷恢复阶段；最新推导记录了相应实现。 | 不应把旧 `TYPED_SPLIT_PLAN.md` 的未实现描述继续作为当前事实；每种混合／带角色后继路径仍应按具体源码验收。 |
| HCSN 插值与 phase | 既有源码确实加载 HIA shared ELF；phase 覆盖查表、松弛、隐式求解及恢复更新。 | 表构造、buffer 与调用 host 仍存在；尚未成为上述持久 Cell 内核。 |
| Temporal V2 HIA 完整 limb 候选 | 曾通过 Core admission、direct emit 与 encoding check。 | 现存阶段 D 记录因 borrowed-byte 入口不获独立 lowering refinement 而拒绝 evaluate；准备 512 条向量，记录的 native workload 数为 0。本轮未绕过此拒绝。 |
| 固定 gain HIA scalar | 精确六词 ABI、四项资格及独立机器语义检查已有完整冻结证据。 | 资格仅适用指定字节和明确 caller/loader/model 假设。 |
| 固定 gain 的完整有限比较图 | **本轮新增实际 native 回放，32/32 轨迹一致。** | Python 仍负责调度、历史和验证；生产 owner、自然任务、学习及真实网络增益不是本试验对象。 |
| 一般 RSI | 已有可持续改变与候选评价的工程部件。 | 需要同父代、同信息、同预算的继承／重置改进器比较，以及真正独立未来任务上的代际收益。 |

直接源码及证据：

- [sealed kernel](../../codex-rs/hepta-neuron/src/cell_kernel.rs)、[mixed variants](../../codex-rs/hepta-neuron/src/cell_mixed.rs)。
- [最新 typed genesis 推导与状态](../cell_system_review_20261229/continuation_7ecbb/TYPED_GENESIS_DERIVATION.md)。
- [既有 HIA 执行范围](../cell_system_review_20261229/continuation_7ecbb/HIA_EXECUTION_AUDIT.md)。
- [Temporal V2 阶段 D 的实际拒绝与向量数](../cell_system_review_20261229/temporal_v2/hia/EXECUTION.md)。
- [CMOV scalar 完整原始资格](../cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/CMOV_REVIEW.md)。

## 3. 本轮实现和实际执行

新增 [replay_hia_graph.py](../../tools/hcsn/cell_graph_20261229/replay_hia_graph.py)
消费已冻结的 32 条图轨迹。它没有重新选择种子、缩小输入集或修改原 Core/ELF。

1. 先核对 native ELF、canonical Core、独立精化证据和四项资格总结的固定 SHA；
   将已核对的 ELF 字节保存到独立临时目录后才加载，避免检查路径与加载路径之间的源文件变化。
2. 核对归档、源 manifest、每条压缩及解压轨迹的身份；验证全部 32 个 seed/delay/schedule 组合。
3. 对每条轨迹先检查完整初始延迟窗、非负增益、延迟、保持语义、滑动公平性和冻结调度。
4. 每次更新调用 `cell_fixed_gain_step(x,y,x//8,y//8,mode,noise)`；
   所有同事件输入来自同一旧 snapshot，事件结束后统一写入新的历史。
5. 每次返回既与独立整数公式比较，也与旧轨迹比较。
   **后续输入来自刚得到的 native 结果，不从保存的 expected state 反向注入。**
6. 将每次实际调用的六词参数和返回值写入独立压缩原始日志。

| 本次执行项 | 结果 |
|---|---:|
| 新行为回归 | 9 passed，0 skipped |
| 回归中的正常 native 调用 | 151 |
| 回归中的独立 native abort 子进程 | 3，退出码均为 -6 |
| 正式图回放 | 32 条 |
| 正式事件数 | 13,440 |
| 正式图 native 调用 | 53,760 |
| 与旧轨迹的完整 native 状态摘要比较 | 32/32 一致 |
| 正式调用记录解压字节数 | 3,010,560，恰为 53,760 × 56 |
| 本机资格主体 wall | 9.923765116 秒 |
| 含 FFI 的调用 wall 之和 | 0.238840480 秒 |

测试中的 native 调用没有加到正式图回放计数里。
wall 覆盖本机数据检查、加载、执行、精确验证与日志处理至结果序列化之前，
不包含其他研究、模型、云端排队或整个会话成本。
这是单机复现的观测值；没有同预算性能对照，因此不宣称加速或净优化收益。

测试覆盖真正的行为边界：同步旧 snapshot、旧读与 round-robin、非法调度／延迟／公平性、
合理但错误的保存状态、错误 native 输出、输入越界、ELF 字节变化拒载，以及伪 witness／非法 mode 的隔离 abort。
检查使用显式异常，在 `python -O` 下不会被删去。

原始记录：[RESULT.json](hia_native_graph/execution/RESULT.json)、
[NATIVE_CALLS.bin.gz](hia_native_graph/execution/NATIVE_CALLS.bin.gz)、
[TESTS.log](hia_native_graph/TESTS.log)。

新日志的原始 SHA-256 为 `bded7187b8edb8cf84c24f72b7d7ba784f63c8a246a87fd46d69149a11a0c59f`。
记录按 RESULT 中轨迹顺序、事件顺序、active 坐标顺序排列。
每条记录为 little-endian 的 `x,y,qx,qy,mode,noise,result` 七个 u64。

## 4. 图稳定性与分化理论的成立范围

当前 [异步共同增益推导](../cell_system_review_20261229/continuation_7ecbb/ASYNC_THEORY.md)
与 [gain_bounds.py](../../tools/hcsn/cell_graph_20261229/gain_bounds.py)
使用非负误差上界矩阵，不是可以带符号抵消的神经连接权重。
它要求所有允许模式共享同一个正权重向量，满足 `G_t w ≤ q w`、`0 ≤ q < 1`；
延迟最多 D 个逻辑事件，任何连续 B 次转移均刷新每个坐标，其他坐标严格 HOLD。
这些条件下，以 `S=R/(1-q)` 和完整初始延迟窗的超额误差 M0，可得

\[
e_i(t)/w_i\le S+q^{\lfloor t/(B+D)\rfloor}M_0.
\]

本次固定原语的两种模式系数和均为 3/4。
实际整数 noise 在 0…8，向上舍入误差至多 7/8，故原来的保守 R=9、S=36 仍成立。
原语完整 u32 状态 box 在最大合法 noise 下闭合；这不意味着该较大 noise 仍可使用 S=36。

需要保留的实质条件包括：

- 分别稳定的模式不能推出任意切换稳定；两个 nilpotent 模式交替也可放大误差。
- 固定维度理论不自动覆盖出生、剪枝、重置或参数继承。
- [矩形迁移理论](../cell_system_review_20261229/graph_composition_v2/THEORY_V2_ZH.md)
  要把迁移 H 和后续活动 F 组合成 `G=F H`，误差项为 `F d+b`。
  跨版本权重必须与物理单位绑定并上下有界，防止权重膨胀掩盖真实发散。
- 精确记忆 HOLD 可具有增益 1；应该使用有界记忆误差驱动活动状态的界，
  不能要求所有持久事实都随时间收缩。地址／写入／RESET 的分支变化另有义务。
- 公平性和延迟以逻辑事件计，不是实际墙钟或网络拥塞保证。
- 从真实学习内核获得全域有效 G、R 和迁移误差，仍需处理 gate、reset、量化与学习状态。

本次实际回放加强的是 host 与数值原语的有限组合证据。
独立 scalar refinement 依然是原来的冻结检查结果；本轮没有重新运行求解器，
也没有将有限 53,760 次调用改称为新全域形式化证明。

## 5. 与研究收益和 RSI 的关系

原始图的 synchronous 每次事件更新七坐标，round-robin 更新一坐标。
相同事件数不是相同工作量；原图和本轮均没有把横轴比较当作等成本速度胜出。
七维坐标数也不是七个功能族的自然任务实现。

已有 shared-stem、有限 NDU、记忆和自然模态研究应分别按原对象评价。
例如固定已知模型中的策略不劣性需要已知转移、共同收缩及正确数值 enclosure；
它不直接保证带估计误差的真实 Cell 网络中未来收益提高。
同理，只有继承与重置改进器在同父代／同信息／同预算条件下产生可区分后代，
再在未用于选择的新 episode 中改善净效用，才能支持改进器本身变好。

下一项开发应将已有状态类型、数值语义、后继参数与实际消费者绑定起来，
按 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 的任务合同逐族验收。
保留现有 owner、journal 和恢复链；按角色需求使用异质内核、时间尺度与可塑性规则。
HIA 用于已经冻结语义的数值路径，并逐步扩展到批处理和调度；
每次迁移都应同时交付明确 ABI、机器资格、host 行为和自然任务评价。

## 6. 复现

在 Linux x86-64 的仓库根目录运行，Python 标准库即可：

```sh
python3 -B -m unittest discover -s tools/hcsn/cell_graph_20261229 -p test_replay_hia_graph.py -v
python3 -B tools/hcsn/cell_graph_20261229/replay_hia_graph.py --output /tmp/hepta-native-graph-replay
```

输出目录必须不存在，避免覆盖旧记录。
原始 HIA 资格文档的 SysV caller、loader、模型／solver、顺序执行等假设保持。
本 runner 仅在匹配 Linux x86-64 SysV 的主机执行该 ELF；其他平台的资格须单独完成。
