# HIA / HCSN / WSP 实现审计与 Phase 进程恢复闭合切片

> 本文保留注明基线的审计记录；后续推送、组合测试及当前研发计划见同目录上一级的综合审计。原始完整日志随用户保存的独立证据包提供。

日期：2027-01-01（America/New_York）。固定源码基线：`c163eab353dd98356bfe4a7c7d5dd99355f91943`。

后续固定增量 `6407ddd7...ddf18b23` 的 Gamma 严格默认入口通过、Gaussian HIA assembly 实际失败及原云投影 UNKNOWN 更新，见同目录 `DELTA_DDF18B23_ZH.md`。该增量另有 14 文件字节核对和公开原始 ZIP 独立只读检查，不覆盖或重复本报告的 Rust 测试身份。

## 1. 审计结论

Hepta 已经具备能承载连续动态细胞的真实、泛型、持久化执行骨架。`CellKernelV1`、`CellRoleKernelV1<K>`、`CellOwnerJournalV1<W,K>` 不是纯设计文档；PhaseBelief 已作为 sealed Rust 内核进入原 journal，完整 F64 四相状态、角色绑定、独立 witness、去重和同模型克隆都有可执行实现。当前最需要推进的是若干具体接线和资格，而非重写全部 owner。[S1] [S2] [S3]

现有证据仍不足以证明通用仿生 RSI 或完全超越现有 agent。一个四相概率核并不自动提供开放世界语义、实际动作权限、信用分配和自主采用。需要把以下层次分别验收：动力学和数学合同；有限表示及数值误差；本机 ABI；原 owner 的状态与恢复；真实业务准入；候选生成、未来独立评价、采用、后继使用和回退。

本次实际补上一个明确缺口：**同一受限 Phase shadow clone 在生产者退出后，由另一个全新 OS 进程从原 journal 与 witness 恢复，继续得到与不中断对照逐位一致的完整状态和原回执。** 新测试已由项目规定的 `just test` 执行；整个 `codex-hepta-neuron` 包 507 项通过、1 项既有测试默认跳过，8 个二进制。范围为同一 Linux x86-64 测试二进制、正常退出/重启、fixture inference transport；daemon 实际准入、突然断电、跨设备重放、父代 fencing 和代际回退仍需单独验收。

## 2. 实际实现与已有资格

以下历史数值来自固定基线保留的源文件和原资格报告，本轮没有将其重新运行或重复计为新样本。[S4] [S5]

| 实现 | 已存在的计算/状态 | 已有资格和准确边界 |
| --- | --- | --- |
| Python Phase 模型 | 交替 Erlang-2 驻留的四相有限信念；原三传感器方案保存 25 个 F32 参数 | 原 6,000 条轨迹与新种子确认 6,000 条，共 12,000 个不同 episode；同一轨迹 Python/HIA 重放不增加样本数 |
| scalar HIA profile | 观测乘加/归一化等标量运算走真实 HIA；宿主执行传播与 forecast | 有百万级实际入口调用记录；不能解释为完整递推已在 HIA |
| complete HIA profile | 两传感器、17 个实际 F32 参数、完整传播/观测/evidence/归一化/forecast；一次 200 字节输入、72 字节输出 | 179 个不同数值样例 + 33 个 ABI/域调用；一轮 212 次实际调用，其中 180 成功、32 拒绝。两轮 424 次仍是同一 179 个数值样例 |
| Rust PhaseBelief | sealed kernel；17 F32 bits；完整 `[u64;4]` F64 状态；先对 u64 时间戳求差再转浮点；固定 horizon 仅作只读预测 | 原 journal 的恢复/去重和同模型 full-state clone 已实现；本轮新增真正两个 OS 进程的恢复验证 |
| Gamma 未知 rate | 声明 Gamma 先验下，总跳数与四相联合后验；M=256 时 1,028 个系数槽，带遗漏质量 | 6 条合成轨迹；6,708 个小域 Fraction 系数检查、12 个独立积分预测。系数检查次数不等于独立任务数；尚未进入 HIA/owner |
| Gaussian 参数节点 | sign × 33 × 33 = 2,178 个 F64 槽；观察间离散 hazard | 固定报告为 2,453/2,459 个算术检查和各 65 行表，明确 `candidate forward=0`。条件界表不能记为运行预测或性能实验 |
| R19 确定年龄 | 保留活动/年龄密度及确定年龄原子；常数物理时钟资格已有 726 检查 | 有限 Erlang phases 不可无条件替代确定不应期；一般受控时钟和全域误差仍另属资格 |

完整 HIA 的 posterior/evidence/forecast 最大误差分别记录为 `6.77e-15`、`5.66e-15`、`2.00e-15`，资格阈值 `2e-11`；按明确左结合顺序的宿主转写有 1,611 个输出位模式一致。此转写对照不是实际 Rust 二进制对照，也不是机器舍入的全输入证明。[S4]

### 干细胞选择

基础接口应统一生命周期和可组合合同，同时保留不同状态解释。PhaseBelief 适合作为已知有限动力的预测细胞；Gamma 适合显式参数不确定性的候选；R19 适合必须保存真实年龄的过程。它们的共同点可以是 scope、状态/时钟/后端身份、输入合同、资源、提议和 witness，不应强行共用同一个最小数值状态。

七类功能 family 可以继续使用，但 family 数量不是动力内核数量，也不是每类已经获得真实语义能力。当前 `CellMixedKernelV1` 仅枚举 Sparse、Temporal、TemporalV2；Phase 与 Program 有各自泛型 journal 支持，尚未成为同一个 mixed enum 的变体。后续若需要异构器官共用一份 journal，应增加显式的 typed variant/codec/准入测试；若仅需要多个独立 owner 协作，先复用已有边界即可。[S6]

## 3. HIA“原生”的三个不同层次

### 3.1 完整 Phase 确实执行本机数值计算

`tools/hcsn/phase_type_stem_20270101/native_full.py` 通过固定 Hepta 编译器生成共享对象；Python 负责源/产物身份、位模式搬运、I/O 和结果域检查。候选的传播、两路 likelihood、归一化和 forecast 在 HIA 中运行，并非宿主 NumPy 替代模型。[S7]

该构建回执同时明确：

- `whole_numeric_recurrence_native=true`；
- `source_compiler_self_hosted=false`；
- `owner_integration=false`；
- `backend_refinement_proved=false`。

这些声明可以同时成立。算法运行在本机机器码，并不意味着源码编译链已完全自举，也不意味着 Rust owner 正在调用它。

### 3.2 现有 Rust Phase owner 使用 Rust 数值核

`phase_belief_cell.rs` 直接实现概率传播和观测更新；本轮运行的真实恢复测试消费的是这个 kernel。`hepta-neuron/Cargo.toml` 的 `hia-native` feature 虽已启用 Sparse、Temporal、binary64-affine 等模块，尚没有 Phase 对应项。[S1] [S8]

Rust 的 kernel 是纯函数：首次合法事件建立时间锚；后续先推进到真实观测时刻，再更新后验。checkpoint 保存完整概率位模式，Q24 仅作读出。时间戳上限内先整数相减，避免大绝对时间落在 F64 后丢失微秒。runtime 和 clock epoch 是显式身份；从任意新进程取一个新的单调时钟零点不能继承旧 epoch。

### 3.3 研究 `.so` 与生产 `.a` 不能直接互换

| 项目 | complete Phase 研究 profile | 现有 `utils/hia-native` admitted profile |
| --- | --- | --- |
| C ABI | source 指针/长度、output 指针/长度，共四参 | 再加 workspace 指针/长度，共六参 |
| 返回语义 | `u64` 的高位 ABI 状态 + 低位 core 状态，0 为成功 | 写入字节数或既有拒绝 sentinel |
| 产物 | `.so`、core/source/build JSON 身份 | namespaced `.o`、静态 `.a`、`.link` 和完整构建回执 |
| 编译器身份 | 固定研究 `809f3523…` 路径 | `hia/toolchain.json` 固定 `dc7c2d68440cc030426054e19665b6f20a85290a` |
| 准入 | 研究 wrapper 自己核对完整数值产物 | `cargo_build.rs::link_native` 检查源/工具链/编译器、B1/B2/B3 固定点、对象/归档/链接身份并把已核对字节复制进 OUT_DIR |

因此添加一个 extern 声明或把 `.so` 重新命名为 archive 都不能满足当前生产合同。`borrowed::invoke` 的六参调用和返回码解释也不能原样套到四参入口。[S7] [S9] [S10]

### 最小可行接入清单

1. **冻结生产入口。** 保留完整研究算术图，为生产新增三借用缓冲区 `f0` wrapper；定义 workspace 使用、200/72 字节 schema、成功写入字节数和拒绝映射。旧研究资格仍绑定其原入口，新增 wrapper 要单独验收。
2. **验证固定生产编译器能力。** 先用当前 `dc7c2d68…` 对完整 graph 编译，确认 v9 运算、函数调用、代码和 workspace 上限。当前文件检查表明生产 builder 能处理 v8/v9，但不据此推断它必能处理本 graph。若需要另一编译器 profile，应作为独立版本准入，不能无证据改写全仓锁。
3. **接入原静态产物流程。** 新增例如 `hia/neuron_phase_belief.hepta`，更新受影响 module 清单和必要 Bazel 输入，走现有 producer/object/archive/link receipts。保留 exact source/runtime identity。
4. **增加薄 Rust wrapper。** `utils/hia-native` 的 Cargo feature、build 注册、lib 导出和 dedicated wrapper；保持输入只读、输出及 workspace 独占借用、reject-before-write。新增二进制 ABI/域测试，不能用 Rust mock closure 当 native 调用资格。
5. **新增显式后端身份。** `hepta-neuron` 序列化完整 prior bits、17 F32 words、两路 observation code、整数 elapsed/horizon，读取完整九个 F64 输出。后端选择必须进入实际 config/runtime identity；不能在同一旧 journal identity 下静默换数值实现。Rust/HIA 跨后端继承若有任一位不同，要用新 profile/代际或已验证迁移。
6. **逐层验收原 owner。** 首先对现有 179 个边界样例做实际 Rust/HIA 二进制数值对照；然后用 HIA backend 跑原 typed journal 的提交、两个 OS 进程恢复、重放、拒绝、待定推理和不变性测试；最后增加 daemon descriptor/loader、真实 inference tuple、时钟和资源校准、shadow 运行与受控采用。

这里最少涉及 HIA source/build/toolchain inventory、utils HIA feature/wrapper、Phase backend adapter 及其真实测试；无需先重写 `CellKernelV1` trait 或普通 CJ03 journal 格式。本次仅做可行性审计，未声称完成这些适配。

## 4. WSP 和参数场的真实边界

直接赋权已经有受限、可执行成果，尤其适合可写成明确状态空间和输出约束的程序/信念/读出结构。168 个 F32 的 finite-belief bank 可以导出、装载、计算和局部编辑；已知模型参数可以直接编译成权重。这个结果支持规格到参数的可审查编译路线。[S11]

它的已冻结六族、1,536 条记录质量门却没有通过。aggregate base/candidate 都是 1,362 正确，fast 为 1,252；但 gate 是逐族保持/提升，base 在 markov_iid 下降 4.6875 个百分点，candidate 在 high_hazard 另下降 3.90625 个百分点。aggregate 改善不能覆盖保护族回退。镜像对共享随机过程，1,536 条记录只对应 768 个种子单位。[S11]

当前生产 Rust `compile_affine_weight_edit_v1` 更精确地限定为冻结特征的 affine head 编辑：求解 `A * delta^T = R`，用两次重正交的 row QR，检查秩、残差、信赖域和 target/decoder 事件语义。其 minimum-norm 性质是已声明线性约束下的代表选择；保护约束只保护给出的行。caller 提供的 checkpoint/encoder/decoder/objective digest 尚需实际 owner 校验，函数本身不会采用候选或证明下游收益。[S12]

对任意历史参数场，端点/有限观察不保证可识别。后续方法论宜明确区分：可识别物理参数估计、有限行为规格的可行参数编译、固定度量下最小改动代表、以及未知语义能力的学习。它们可以合作，但不同证明不能互相代替。[S4]

## 5. 本轮实际修改与验证

### 源文件

- `codex-rs/hepta-neuron/src/cell_phase_belief_clone_tests.rs`：仅增加独立 sibling test module 注册。
- `codex-rs/hepta-neuron/src/cell_phase_belief_process_tests.rs`：新建 449 行真实进程测试，复用既有 `CellOwnerJournalV1`、`FileAnchorWitnessStore`、clone genesis 和 fixture inference port。

生产者先执行两次真实 parent commit，再从当前 witnessed checkpoint 构造两个完整子代；restart/control 两组使用同一 genesis。restart 左子代提交一次后退出；control 持续提交右子代作为不中断对照。消费者只拿原 journal/witness、源/目标定义及 identity，在读比较报告之前完成恢复；它没有源 parent、外部 checkpoint import 或另造 owner。

检查覆盖：完整 snapshots 与 raw F64 bits；journal/witness 原字节摘要；不同 OS PIDs；原 operation replay 零 encoder/model 调用；改 observation 冲突；错 frontier、错实际 F32 权重和错 genesis 身份拒绝；拒绝后文件不变；正确重新打开后继续得到与不中断对照同样状态/回执；子代隔离；大于 `2^63` 的微秒整数时间及低于 Q24 的状态残余。

### 实际门

| 门 | 实际结果 |
| --- | --- |
| 首次新测试编译 | 失败 101：新文件缺少 `pretty_assertions::assert_eq` 显式 import；已修正，没有把编译失败计为恢复失败或通过 |
| targeted v2 | 1 passed；生产者 PID 1532916、消费者 PID 1532918；job `1a2d0a513fd-5600-f0` |
| 完整包 | 507 passed、1 既有 default skip；8 binaries；job `1a2d0a5b4c2-5600-f7`；nextest 测试阶段 8.666 秒 |
| `just fix -p codex-hepta-neuron` | exit 0；既有 warning 保留，无额外文件变化；job `1a2d0a6107b-5600-fc` |
| `just fmt` | exit 0；只格式化本次新测试；job `1a2d0a6937c-5600-103` |

工具链 `rustc 1.96.0 (ac68faa20 2026-05-25)`。测试二进制 SHA-256 `cc6461d93ad65b449dc720e59a1c4c296801fc30320c2a863988f203cb2b7979`。新测试执行时源码 SHA-256 `c67da0526a9f0744dd49bb9e988aabd8352c03780b366acb1395a829a89e52d2`；格式后源码 `0e8658e20091aab370a22503d7aeb83feab8fb359334b9a780908991d3f9090c`。按根 AGENTS 要求，没有在 fix/fmt 后重新测试；分别保留 tested/final 身份。

可应用补丁为 `phase_process_recovery.patch`，SHA-256 `0348f709c566023f4fd30c541dc398f21ae39d19b3a2f9ca70696d614e5ec260`；在父任务当前 checkout 上 `git apply --check` 成功。本子任务没有修改或推送远端。

原始证据：`PHASE_TARGETED_GATE.json`、`PHASE_PROCESS_EVIDENCE.json`、`PHASE_PACKAGE_GATE.json`、`PHASE_FIX_FMT_GATE.json`、`PHASE_FINAL_SOURCE_MANIFEST.json`。这些 JSON 中的大 u64 时钟使用 Python 无损解析，未经过 JavaScript number 重编码。

## 6. 应继续关闭的具体 blocker

优先级一是 Phase 的 HIA 实际消费和真实运行 tuple/loader。当前已经分别有数学模型、本机数值核、Rust owner，接起来需要一致后端身份、ABI 和冷恢复证据。

优先级二是分化的语义与切换。现有 shadow clone 保留相同模型下完整四相状态并绑定新 scope/generation；parent 仍可写，尚未证明参数变更、父代 fencing、路由切换或代际回退。追溯更改模型要用历史重放或已证迁移；仅未来切换生成律时可以从已声明时刻和合法初始 belief 开始，但必须保存该事件语义。

优先级三是实际自主采用闭环。真实 source/decoder/风险/资源评价先冻结，候选由系统提出，经独立未来任务与保护集门评价，采用后有真实后继调用，并保留拒绝和回退。新子代共享同源历史，不能互当独立验证者。

已有 N2B57 冻结候选记录为 797 执行、779 通过、18 失败，必选 54 项中 14 项失败。它属于特定冻结候选，不代表本轮当前主干全仓测试，也不能被本轮 Phase 507 通过覆盖。仓库 blocker registry 中旧 UNKNOWN 和其他数值/真实任务门同样要保留各自身份。[S5]

## 固定源码与记录

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/phase_belief_cell.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/cell_journal_phase_clone.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/phase_belief_clone.rs
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/research/hcsn/20270101_phase_type_stem/INTEGRATION_PROGRESS_ZH.md
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/research/hcsn/BLOCKER_REGISTRY_20270101_ZH.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/cell_mixed.rs
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/tools/hcsn/phase_type_stem_20270101/native_full.py
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/Cargo.toml
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/utils/hia-native/src/borrowed.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/hia/cargo_build.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/research/hcsn_stem_weight_programming_20261231/HCSN_Direct_Weights_Research_20261231_ZH.md
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/weight_edit.rs
