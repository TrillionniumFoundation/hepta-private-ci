# Leased HCSN 的 Rust CellKernel 核心切片

`HcsnLeasedConfigV1` 是 `codex-hepta-neuron` 的显式 opt-in kernel，将冻结 leased Stem 的完整数值前向与状态接入现有 `CellKernelV1`、Cell owner、witnessed journal 与 `propose_cell_update`。它不新增执行权限 owner，不代表整个 Hepta 已部署，也不是全模型 HIA 执行证明。

独立 oracle 是 `tools/hcsn/leased_stem_20261230/model.py`，SHA-256 `9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b`。生成器直接调用原 `Stem.step`，没有另写 recurrence 作为 oracle。Rust 不依赖 Python、NumPy 或新增 crate。

## 已执行结果

固定基线为 `2b5e3f2282dc0e17880a15b62428d5bcfd5c70fa`；通过 HeptaRuntime 的 ROG host 实际构建、执行。完整结果与失败记录见 [RUST_RESULTS.json](RUST_RESULTS.json)，原始执行结果、完整日志、精确源码和规范化差异集中保存在[统一执行证据目录](../../../../research/cell_system_review_20261230/validation/leased_rust_cont2/README_ZH.md)，重复副本经 JSON 相等及原始日志逐字节核对后移除。

| 阶段 | 实际结果 | 数值 oracle |
|---|---|---|
| V1 首次编译 | 20 处 E0659 宏歧义，0 项测试执行；失败保留 | 未运行 |
| V1R1 显式宏导入修复后 | 11/11 PASS，372 项未选 | W4/L2 全状态及 probes 共 575 值，最大绝对误差 `6.661338147750939e-16` |
| V2 union 增量 | 8/8 PASS，379 项未选 | 默认 smoke64 的 37,380 个实际 F32 参数，1,664 值，最大绝对误差 `4.440892098500626e-16` |
| 收尾 | scoped just fix 与最终 just fmt 均 exit 0，无范围外源码修改 | 格式化后按 AGENTS 未重跑测试 |

两个 oracle 的阈值始终为预先固定的 `2e-12`。V2 的 8 项包含 smoke64、加强后的新进程恢复父测试、3 项新的 HCSN typed readback、3 项旧 Sparse readback 回归。新进程负例改为保持 deadline 有效并明确要求 `StateTransitionRejected`，避免把过期拒绝误当成 clock 回退拒绝；其完整 state/codec continuation 仍逐字节一致。没有为增加测试数量而重复 575 项 oracle。

11 与 8 不能相加作为互不重复的新测试：V2 重跑了一个有明确剩余风险的父场景，并包含 3 个旧 Sparse 回归；V1 还包括只在父进程调用下有实际意义的子进程入口。测试 wrapper 的墙钟时间包含编译，不是模型吞吐基准。

Clippy 改写了 golden 数据中的 331 个数值文本；独立检查全部 617 个数值 token，原 F64 bits 和整数值均不变。另一处非排版修改仅移除测试里的冗余 clone，生产数值公式未变。首次 V2 包的缩写基线身份也被 runner 在写源码前拒绝，随后只修正包元数据为完整 commit，保留该拒绝记录。

## 明确的数值 profile

| 项目 | 定义 |
|---|---|
| 输入 | 32 个 Q24 数，范围 `[-1,1]`；恰好 256 字节，32 个 big-endian i64 |
| 参数 | 完整 biased input projection、每层 drive/time/gate/out 的全部 F32 参数，F64 标量运算 |
| 有界尺寸 | width 4 至 256、layers 1 至 8；4 条 memory streams，每条固定 15 modes |
| 状态 | 全部 boundary/ready、60 memory modes、cursor、累计物理时间、可选 receipt 及事件位置 |
| 原读出 | 完整 F32 readout，28 行、`width+7` 列，含 hidden/memory/receipt/missing/bias features |
| Cell signal 0 至 27 | 原 28 个 probes 的 Q24 表示，不附加已学习语义声明 |
| Cell signal 28 至 31 | `MEM.level.0`、`MEM.level.1`、`MEM.level.2`、`MEM.level.3` 可观测 normalized-memory 水平 |
| 越界 | 未量化输出超出 `[-8,8]` 即拒绝；范围内 F64 round 转 Q24，不静默 clipping |
| receipt | `LatestNumericSign` 时第 0 输入只能为 -1、0、1；非零值覆盖 receipt，是程序化知识 |

原先只理解 28 probes 的消费者不能将新增 4 坐标误读为第八个细胞家族。Runtime 同时绑定 32 输入/32 signal 宽度、专用 encoder、完整参数、readout、normalization 与 generation。

本切片采用 leased 的 **normalized 15-mode lowpass**：`q_new=exp(-rho*elapsed)*q_old-expm1(-rho*elapsed)*boundary_last`。它不采用 raw 111-mode theta convolution 的 `-expm1(-rho*dt)/rho` gain，不能复用其 checkpoint。15 个有序 rates 与正权重的全部 F64 bits 纳入 core identity，权重和在明确 F64 容差内为 1。两个 oracle 使用原 `from_tolerance(0.05)` 的实际谱。

## 两类时钟

每个事件执行原 renewal flow；其内部 tau 来自 time projection 与 `dt_min/dt_max`。即使外部时间不增加，boundary/ready 也继续演化。物理 memory 的 elapsed 来自 Cell tick 的非递减 monotonic microseconds 差值。

第一 tick 的物理 elapsed 为 0，并保存整数 timestamp 为 origin。同 timestamp 事件合法；回退、零 timestamp、每步超过 1,000,000 秒、序号跳跃均拒绝。**权威时钟是 u64 timestamp。** `physical_time` 沿用 Python 的 F64 逐步相加，只是观测量，不承诺长历史下等于整数差的一次换算。

冷恢复保留 origin、last time 与全部状态，不将 elapsed 归零。后续必须继续同一 host clock epoch。Codec 导入不授权把状态放入任意新 owner；显式 reset、新 lineage 与跨 epoch 迁移仍属现有 host 生命周期。Python 可接收任意 F64 秒，本 Cell profile 是整数微秒格；clock organ 接入需明确量化误差及身份绑定。

## 完整状态、codec 与 identity

Model 采用 immutable Arc，保存所有参数的原始 bits。Core digest 绑定 input projection、各层全部参数、初态、内部时长、residual scale、rms epsilon、receipt 模式、rates/weights 顺序及 Rust arithmetic profile。Readout 单独有 digest，完整 model digest 绑定两者。

Checkpoint 另外绑定 config、scope、objective、body、predecessor、input、sequence、origin、last time。Codec 由有界 model 推导唯一允许长度，先检查长度/checksum，再检查 count、profile、有限性及状态域，随后分配状态。大小为 `808+16*L*W` 字节；W4/L2 为 936 字节，W64/L2 为 2,856 字节，最大允许 profile 为 33,576 字节。

Checksum 不是签名、权限、新鲜性或 owner 身份。现有 journal 的文件锁、独立 witness、admission table 和 lineage 继续负责生命周期。Codec 保留 F64 bits，没有引入 Q48 假精确转换。

F64 exp/expm1 依赖实际工具链和数学实现。Identity 包含 OS/architecture 与算法版本，没有穷尽所有 libm/compiler 环境差异；逐位恢复结论限定同一数值执行环境。Journal 重算核对已提交 digest 可拒绝发现的 drift，但不是任意环境的逐位复现证明。

## Owner 与 update

Owner 保存真实 typed checkpoint，不将完整状态压成 Sparse activation。Journal 提交验证和冷 replay 调用 kernel 重建状态并比较 digest，全部 boundary/ready/memory/receipt/clocks 参与。

`with_readout` 只创建 immutable candidate。相同 core state 在新 readout 下数学上可继续，但完整 config/generation/bundle/owner admission 仍绑定旧定义，不能跳过活跃版本采纳。测试经现有 `propose_cell_update` 检查 candidate 元数据、预算，并比较 proposal 前后 snapshot、journal bytes、witness bytes。

测试 update port 返回实际物化的 readout candidate digest，但它是明确的 fixture adapter，不是训练优化器或部署的数据 owner。Typed split/successor/live adoption 未被伪泛化。联合切片将现有 `CellOwnerJournalReadbackV1` 泛型化为 K、默认仍为 Sparse：真实共享文件锁、witness 复查、CJ03 限制以及不修复/不确认日志的行为保持原样。3 个新的 typed readback 测试确认完整 state bits、pending request、错误 profile 拒绝与只读不写 witness，3 个旧 Sparse 回归也实际通过。

## 预先固定的资格

小 profile 固定 W4/L2、5 事件、exact receipt enabled；全部 boundary/ready/memory/features/probes 共 **575** 个 F64 值，绝对误差上限 **2e-12**。包含零 elapsed、同物理时间、1 秒、不规则时长和 receipt 覆盖。它不能代表默认 W64 smoke 对齐。

独立 smoke generator 调用原 `Stem.direct("smoke")`，保留 **37,380** 个实际 F32 参数（35,392 core、1,988 readout）、6 个 dynamics 参数、15 rates/weights、默认 residual scale 和 receipt-disabled 模式。模型 9a43c8…、affine source `f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f` 及所有相关 sources 固定在 `SMOKE64_REFERENCE.json`。

Smoke64 固定 elapsed `[0,0,1,17.375]` 秒，每事件比较 128 boundary、128 ready、60 memory、71 features、28 probes、physical_time，共 **1,664** 项，绝对阈值同为预定 **2e-12**。Fixture 为 164,204 字节，原记录 SHA-256 `e18780523ade101fde349499ed04ecaafec9c3bd6b0cd1d175d1b6d69815966c`。环境切换后的重建须单独核对，不能冒充原文件回收。Rust 还走 W64 CellKernel step 和 typed codec；Bazel 显式声明 fixture compile_data。

另外验证非法长度/count/NaN/checksum/profile/encoder、clock 回退、输出 overflow、head candidate core 保留但不自动采纳。真实 File + FileAnchorWitnessStore 流程执行 prepare → control receipt → decide → commit，随后冷打开、读 witnessed checkpoint，并验证重试不二次 dispatch。

新进程测试实际启动同一 Rust 测试二进制的子进程，打开 prefix journal、核对完整 codec 并继续第三事件。父进程在启动前预计算完整 checkpoint bytes，子进程须逐字节相同，父进程再打开 journal 也须一致。普通 suite 中子进程入口无参数时直接返回；真实恢复由父测试触发且检查输出文件，入口 no-op 不是独立恢复证据。

执行遵循 AGENTS 的 just fmt、scoped just test、必要 crate 回归及 scoped just fix/fmt。具体执行身份、失败记录、pass 数及实际误差另行记录。生成 oracle 不等于 Rust PASS，不为通过而放宽阈值。首次真实编译已发现 E0659 宏歧义并保存失败记录，修复仅为 owner/update 子测试显式导入 pretty_assertions::assert_eq。

## 剩余生产接入距离

Cell pipeline 从 NeuronInferenceControlPort 获取 drive/prediction，再运行 kernel。Owner 测试中的 NumericControl 是 test-only numeric passthrough provider，不是部署 backend。真实 numeric32 encoder 已实现；生产仍需匹配的 numeric admission provider 或经审查的本地输入路径与 provenance。

完整 leased forward 发生在 kernel 内，journal 提交验证和冷 replay 会重算。测试 latency、内存上报、policy calibration 都是 fixture 数据，不能当作生产性能。必须实际计量 host wall time、kernel/validation/replay 工作量、内存和 deadline，并接入既有资源 owner。

还需完成部署入口、clock-organ binding、任务校准、受控 readout adoption、typed history/split/successor、运行环境版本绑定和独立 HIA backend 资格。本阶段不是全模型 HIA。现有理论已覆盖固定谱/固定参数下全层下三角加权 max-norm 实数收缩，同时保留 F64 相邻固定点反例；不能声称 F64 严格收缩、RSI 全任务收敛或超越所有既有 agent 范式。
