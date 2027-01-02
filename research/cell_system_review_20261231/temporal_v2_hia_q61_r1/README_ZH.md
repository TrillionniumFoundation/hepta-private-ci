# Temporal V2 HIA Q61 原生切片 R1

## 结论与范围

本目录给出真实 HIA 编译、Linux x86-64 执行的 Temporal V2 Q61 标量 transition，以及从初始状态重放完整输入前缀的候选 τ 有限编辑。已闭合的是固定来源的 Q61 算术与最小原生执行路径；生产 Cell 接入、typed checkpoint/ActionCredit 的 owner 时序绑定、原 Cell/NDU 收据、真实任务 NextUse 净收益和 adoption 仍未闭合。

它没有把 Fraction 参考称为 native，没有增加 HIA opcode，没有把连续 shadow 导数当成量化程序实际导数，也没有把任意读出称为 Sparse credit。此前 Temporal credit R1/R2 和 cloud bootstrap 均保持不变。

## 固定源码审计

受审项目为 [747f4508bd3147420d70e255229300176401e75d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/747f4508bd3147420d70e255229300176401e75d)，编译器为 [dc7c2d68440cc030426054e19665b6f20a85290a](https://github.com/TrillionniumFoundation/Hepta/tree/dc7c2d68440cc030426054e19665b6f20a85290a)。逐文件 pins 见 SOURCE_BINDINGS_R1.json 和 COMPILER_SOURCE_EXPORT.json。

| 固定源模块 | 实际路径 | 不能扩大成的结论 |
|---|---|---|
| temporal_trace_v2.rs | Rust i128 Q61 状态、Q24 输出 | 原先已完成 V2 HIA 迁移 |
| hia/neuron_temporal_trace.hepta | V1 Q24 implicit Euler | V2 Q61 等价内核 |
| hia/neuron_temporal_credit.hepta | u64 limbs、商余数、完整时钟处理 | 不加证明即可套用到所有动力学 |
| hcsn_shadow_readout_native.rs | binary64 affine shadow readout | 完整 HCSN 事件、更新和学习动力学已原生化 |
| phase_pair_program.rs / phase_pair_numeric.rs | Rust 相关16状态和程序转移 | 现有4状态 belief 或 pairwise frame 已覆盖完整 PhasePair |
| cell_types.rs / cell.rs | 原 Cell 成本字段和 runtime receipt | 标量 FFI 时间就是生产 NDU 费用 |

## 新执行身份与历史缺口

执行身份为 cell-rsi-d053-hia-temporal-r1-rog-001，配置主机 rog，Linux x86-64 / Python 3.14.4；h durable job 为 1a2d4775145-5600-3e04，幂等键 cell-rsi-d053-hia-temporal-r1-rog-001-execute。权威终态为 exit 0、succeeded、output_complete、output_durable。实际完整执行记录为3.249631610秒；三个阶段含解释器启动分别为 build 2.820287202秒、native 0.115262983秒、原观察器0.265590714秒。

R0曾有两次构建失败及一次成功的工具输出见证，但共享盘满造成复制失败，随后临时环境重连清空了/tmp。R0完整JSON、ELF和调用账本没有恢复；原观察器旧调用未读回终态，保持unknown。EXECUTION_HISTORY.json保留这一事实。R1是新的执行身份，不能伪称恢复R0。没有启动或重放任何Colab请求，也没有Kaggle执行声明。

## 实际自举与目标文件

builder使用原编译器的 build_seed、compile_stage、inspect_selfhost_object。257份导出源码逐份校验长度、SHA256和Git blob，实际加载的42份模块也核对来源。原seed/direct backend与链接器生成B0，再由前代实际执行构建B1、B2、B3；三代都是627843字节，并精确匹配原toolchain lock：

515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a

B3实际编译13函数、344行的v9 HIA kernel。header投影沿用原 hia/build.py::selfhost_object_source。检查得到ELF64 ET_REL、EM_X86_64、唯一导出f0、无未定义符号或外部relocation、有非执行栈注记。

| 产物 | 字节数 | SHA256 |
|---|---:|---|
| kernel source | 17113 | 0d3aad0516afcd6f15dedb3a89029ed5929cf7d1c0f2f41bcf6a3b16b9332362 |
| checked Core | 37315 | 2678e7307cd43ef221a0aa5acd8b567017fe5814b5edbd6197e4d26795f29b53 |
| ELF object | 13512 | bc76887c18b71c0cb1194bd110233961badfd5c1721f8221687396bfad73f36b |
| 实际执行的.text image | 12931 | 82be307dcdc340bb87dfe2fac80a62aed41b0558aa30dc41b3d4f36c750286d8 |

这是明确标注partial source export的研究构建。它不提供完整clean Git checkout、全部产品module inventory或Cargo native link receipt；有限执行和自举复现不等于编译器全域形式化精化证明。

## 实际有限验证

独立oracle直接以Python无界整数计算 trunc0((τS+Δ·drive·2^37)/(τ+Δ))，不复刻native差分乘法、limb长除法和余数修正路径，不加载Fraction或编译器模块。

| 检查 | R1实际结果 |
|---|---:|
| 批次真实native调用 | 4108 |
| 完整112-byte正常回复逐字节匹配独立整数oracle | 4089 |
| 输入、workspace、前后guard检查 | 4108 |
| 非法或容量不足，输出完整不变 | 19 |
| 冻结R2有限编辑响应逐项一致 | 78 |
| 非法完整前缀在任何native调用前拒绝 | 4 |
| 原项目fresh-child观察器另行实际调用 | 10 |
| 新独立任务样本 / 生产owner前缀 / adoption | 0 / 0 / 0 |

正常回复包含900个边界组合、512个固定种子随机输入、5个genesis和2672个面板前缀标量更新。raw算术覆盖dt=u64::MAX；严格正且递增的原时钟前缀最大dt为u64::MAX−1，两者不混称。

16条历史与78个候选复用冻结R2 synthetic_panel，是新native复核而非新独立任务。按最后一步原input prediction的整数MAE：改善32、恶化23、不变23。此目标不同于R2 feedback squared loss，不混用计数。

原观察器另覆盖最大原时钟前缀、正负余数修正、容量不足、先验证后判容量。明确量化反例：τ1000→999时内部Q61状态137301651→137438953，而两个Q24输出均为0；连续非零敏感度不能冒充实际量化响应。

## 成本与资源边界

批次FFI边界wall总计12539392ns，process CPU总计19959255ns；内部验证33503330ns，max RSS 24972KiB。这些计时包含各自时钟/FFI包装边界，没有Rust基线或速度提升结论。

候选宽度W、长度N需W×N次标量调用；实际除法轮数合计382500。64-byte source和112-byte reply是payload，不是总分配。replay_host_wall_ns从validate_history之后开始；候选break-even不摊baseline、其他候选或编译成本。若baseline已存在，以假设单位费用λ计算ΔMAE−λC，报告ΔMAE/C只是参数化阈值，不是实际tariff。

原Cell字段包括model_latency_micros、queue_age_micros、resident_bytes、transient_allocation_bytes、checkpoint_bytes、consumed_input_bytes、truncated_input_bytes。结果中的original_owner_charged_ndu、original_cell_cost_receipt、未来任务收益保持null。

1024×256只是单个前缀形状上限，不能保证最大形状或候选集合总量满足10秒CPU/16MiB文件限额。本次面板符合限制；生产接入需要累计工作量、预算耗尽及失败收据。

## 文件与完整证据

本最小提交保留HIA源、五个runner、编译器与原模型pins、原BUILD/RESULT_NATIVE/ORIGINAL_OBSERVER/EXECUTION字节、执行输入manifest、独立静态复核和推导。三个原结果只改交付文件名，不重序列化内容。没有重复提交257份编译器源码或构建缓存。

完整输入包及原始构建/执行归档另保存在ROG，并已取回工作区和functions.store：

| 归档 | ROG路径 | 字节数 | SHA256 |
|---|---|---:|---|
| 冻结输入 | /home/qian-qi/hepta-cell-rsi-d053ce4c7cc7-hia-temporal-r1-input.json.gz | 1301848 | b5f571f36859882c388b9818a2da93bfa3684025bf50c2b1663ddb68738dfa48 |
| 完整执行 | /home/qian-qi/hepta-cell-rsi-d053ce4c7cc7-hia-temporal-r1-rog-evidence.tar.gz | 1435519 | 486fc7afe9891b60fc2adc21357cfe56e17de02b7bcdafdfa14ad9b3ee2463a5 |
| 核心证据 | /home/qian-qi/hepta-cell-rsi-d053ce4c7cc7-hia-temporal-r1-rog-core.json.gz | 372034 | f530bbb6ee1375373fea6c31fe00748d73f8ff192541d93f60c32c9b8666c8fa |

完整执行归档包含108份普通文件，包括B0/B1/B2/B3、ELF/image、原观察器各次请求/输出/receipt和NATIVE_CALLS.bin。账本SHA为2adb0d33aaf031494a2dbde95b9bc617ff737ca902ab26889a1dfb48d6f26822。其记录格式为little-endian <IIQQQ>：source长度、output长度、返回u64、elapsed_ns、process_cpu_ns，再接source及完整output-capacity bytes。

独立PhasePair agent只读审查了三份源与固定Rust，不运行面板。报告SHA为7d528c46b08c9d800d3b3752a5868f3db5643a11f79d06ed1086ee3f0461f165，未发现新整数/前缀阻断，并提出已在本文保留的成本和资源边界。

下一项有界工作是typed checkpoint/ActionCredit/原owner时序与实际Cell/NDU收据接入。首次生产候选仍须完整前缀重放，独立未来任务验证及原owner执行收据才能将局部算术闭合推进为学习/收益闭合。
