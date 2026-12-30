# Typed Worker 最小移植：独立源码审阅

目标基线：`76c27c9f4eaaef35b37c26a02ce45646fe375446`。
来源提交：`147d79f7aa3ddd941b7630b6aea95f3ec3555935`。
审查对象：本轮 `hepta-infer-worker-host` 的 7 个文件，不包含来源分支的其他实现。
本审阅读取两端 Git 对象、实际工作树差异及其原 owner 调用链；未运行编译、测试、模型或历史实验，未编辑生产源码。

## 1. 结论

**未发现该最小移植新增的可确认语义缺陷，也未发现必须带入来源分支其他 neuron／split／fence 改动的依赖。**
工作树中 7 个移植文件已独立逐字节核对，全部等于上述来源提交。
它把当前主干已有的 typed Cell owner 接到已有异步 Worker dispatch／readback 路径，保持原 Sparse API。

本结论是源码审阅，不是构建或运行通过声明。实际提交、原 workspace 编译／测试及其精确数量由实现方与协调方的执行回执负责。
原分支保存的通过数不能转记为本次执行；本报告也不把接口移植解释为默认 provider 已安装、自然模态 encoder 已实现或真实任务学习链已闭合。

## 2. 实际移植与依赖范围

| 文件 | 本次内容 |
|---|---|
| `cell_sequence_bridge_v1.rs` | dispatch 结构增加默认 `K=SparseConfig`；增加 typed dispatch／recover 方法，原 Sparse 方法委托它们 |
| `cell_sequence_input_v1.rs` | canonical sequence encoder 实现泛型化；保留 Sparse inherent `encode`，避免旧 `checkpoint: None` 调用失去类型推断 |
| `cell_sequence_reader_v1.rs` | `validate_prepared` 接受 `CellPreparedDispatchV1<K>`；实际运行时与输入核对逻辑保持 |
| `cell_sequence_bridge_tests.rs` | 登记 typed 测试子模块；删除已被 inherent 方法替代的未用 trait import |
| `sequence_reader_provider_integration_tests.rs` | 仅扩展测试 `HostRoot`，允许独立子进程打开同一保留目录 |
| `cell_sequence_bridge_typed_tests.rs` | Temporal V2 与 Role/Mixed 的真实 Worker、两类数值 WAL、Cell journal／witness 和冷重开测试 |
| `cell_sequence_bridge_process_tests.rs` | 同一测试 executable 的独立 producer／consumer，producer 在已知 durable pending 边界被 SIGKILL 后恢复 |

生产修改限于前三个文件。固定两端 `hepta-infer-core` 无差异。
来源分支中 `cell_role.rs` 新增的 `CellTemporalSplitKernelV1` 实现，以及
`temporal_trace_v2_codec.rs` 的 split-source／split-exact 泛型化，均不是这七个文件使用的 API。
新的 Worker 测试只依赖目标基线已有的 `bind_role`、`CellMixedKernelV1`、`CellMixedCheckpointV1`、
`TemporalTraceConfigV2`、`trace_q61` 和 `open_with_kernel`。
不需要改变 main 的 Q61、genesis、父代 fence、journal 编码或本轮已有 population update 合同。

审阅时生产目录的 tracked 差异仅为上述 5 个已有 Worker-host 文件，另有这 2 个新增测试文件；
未发现 neuron、types、infer-core 或 Cargo manifest 的移植差异。
逐文件移植身份由 [PORT_IDENTITY.json](PORT_IDENTITY.json) 保存；本审阅独立读取文件重新比对了来源字节。

## 3. Sparse 兼容与类型绑定

以下兼容条件在实际差异中保留：

- `CellSequenceDispatchV1<'a,'source>` 仍默认 Sparse；已有未显式写 `K` 的调用不会变成另一种 kernel。
- 原 `dispatch_prepared_cell<W>`、`recover_cell_step<W>` 签名保留，包含显式 `::<W>` 的旧调用形式。
- typed 方法使用 `_with_kernel<W,K>`，同一个 `K` 同时约束 run 和 opaque preparation，没有借助 Sparse 中转、动态向下转型或 checkpoint 字节擦除。
- `CellInputEncoderV1<K>` 保留相同 `K` 的 checkpoint 关联类型。typed owner 通过泛型 trait 调用；直接 typed encoder 调用可以使用明确的 trait／UFCS 形式。
- Sparse 的 inherent `encode` 明确委托原 `CellInputEncoderV1<SparseConfig>`，使 `checkpoint: None` 的旧调用仍可推断。

该 reader 是对**已接纳、不可变 Q24 序列**的 canonical 输入解码器，不是新的文本／视觉／音频 encoder，也不自己接纳来源。
它不依赖 kernel checkpoint 生成特征，因此可对现有 `K` 使用同一只读解码逻辑；checkpoint 与状态方程仍由原 typed owner 校验。

输入仍核对 frontier、encoder digest、完整序列身份、expiry、shape、values、mask、coordinates、最大尺寸和尾部字节，
并重建 `ImmutableFeatureSequenceV3` 后与已接纳对象比较。
`reader.validate_prepared` 继续校验模型运行时 tuple、feature request、源 frontier、原 observation 与 encoded result 全等。
泛型化没有把任意 observation 变成可执行的已接纳特征。

## 4. pending、异步边界与真实成本

实际 typed 方法保留原执行顺序：

1. 校验 reader／prepared，核对 context 的完整 scope digest 与 NDU snapshot。
2. 冻结原 feature plan，并读取既有 ordinary owner／worker 事实。
3. 拒绝既有结果、已有 feature record、尝试记录、metrics 记录或非 `Assigned` owner；旧事实不能充当 fresh dispatch。
4. 调用原 run 的 `admit_deferred_step`，通过原 journal／witness 保存 pending，初始 queue measurement 为 None。
5. 才进入异步 issuer acquisition；原 FinalUse、source 和 worker/control intent 合同继续执行。
6. 在真实 backend 边界调用 `sample_deferred_dispatch`；同步数值返回后保存这份原始采样，二者之间不新增 await。
7. 沿原 recover／decide／commit 完成 Cell 状态，而不另建 owner。

取消 issuer wait 时 pending 和 acquisition fence 保留；未知 queue 不改为零、不替换成恢复时墙钟、不重新派发。
若数值或 WAL 路径返回错误，已获得的真实采样仍按原规则记录；不确定 journal 写失败保持优先，需原修复路径处理。
原主机必须在恢复后继续提供同一 Cell clock epoch，本移植没有增加跨机器／跨启动时间换算。

## 5. 恢复是否重执行

**恢复不会重新请求 issuer 或执行 Worker 的模型／数值 backend。恢复仍会执行尚未提交的 Cell 状态决定与提交。**
不能把“不重复 Worker 推理”扩张成“恢复过程没有任何计算或状态写入”。

源码链为：

`recover_cell_step_with_kernel` → `CellPopulationRunV1::recover_step`
→ `recover_cell_inference` → 原 `CellSequenceReadbackV1`
→ `recover_neuron_feature_v2`。

这里的 control 与 worker 均为不可变借用。原 readback 校验 ordinary request、reservation、assignment、
worker identity/generation/scope、runtime、feature receipt，以及 metrics 中已记录的 execution digest。
没有原 receipt 或完整执行事实时返回 None／pending；没有 acquisition、重执行、reset 或换 cohort 的路径。

`recover_cell_inference` 再核对原 pending、完整输入 digest、snapshot、deadline 和原 queue measurement。
它通过 `ReceiptPort` 返回已有 feature receipt；该适配器不调用 backend。
之后原 `decide_cell`／`commit_cell_step` 才计算并提交对应 kernel 的下一状态。

已经提交的精确重试在原 journal `lookup` 命中后直接返回 receipt，早于 clock、encoder 和 readback。
因此不能为了移植而把 context／source 的新鲜性检查搬到该历史重试之前；
它返回的是既有精确操作记录，不是允许过期来源进行新执行。
冲突输入、未知 scope 和不匹配的 operation digest 仍由原 owner 拒绝。

## 6. 测试源码所覆盖的关键性质

既有 Sparse 测试继续覆盖非 Assigned 拒绝、deadline／queue 检查、取消 issuer wait 后的未测量 pending，
以及原两 WAL 结果的冷恢复。实际移植没有删除或弱化这些测试。

新增的四个测试为：

| 测试 | 源码覆盖 |
|---|---|
| `temporal_v2_worker_recovery_preserves_exact_state` | Worker 结果真实持久化、Cell 保留 pending、冷读原结果、V2 Q61 低位精确保持、version vector 不变 |
| `role_bound_mixed_worker_recovery_preserves_exact_state` | Role/Mixed 队列中真实 Temporal V2 与 Sparse sibling checkpoint；恢复目标不改变另一 partition |
| `temporal_v2_pending_result_recovers_after_sigkill` | producer 持有 owner／锁，在已知 durable result／Cell pending 边界被 SIGKILL；不同 PID consumer 用同一 executable 恢复 |
| `role_bound_mixed_v2_pending_result_recovers_after_sigkill` | 相同进程边界覆盖 Role/Mixed，保持 Q61 余位、同 cohort 和 sibling 状态 |

关键断言检查原 control／metrics 文件字节不变、numerical execution count 不增加、issuer listener 无新连接，
以及第二次精确重试连 clock 都不访问。
Q61 断言先保证预期值存在非零低位，再校验完整 i128 状态，避免只测 Q24 投影掩盖精度退化。
Cell journal 在完成 pending 提交时可以发生预期写入；测试中的 `original_bytes` 仅指 control 和 metrics，
不应误报为“所有 Cell 持久文件都不变”。

SIGKILL 测试针对一个明确持久化边界，且 producer／consumer 为同一 executable。
它不证明任意断电点、介质故障、跨 build 升级或跨机器恢复。
authority／role／issuer 配置由测试显式构造，因此它不证明默认发布入口已经具备这些安装材料。

## 7. 审阅边界与交付判断

本次未发现需阻止该最小移植的源码问题。已有 owner 的读写、pending、成本和类型边界得以保留；
role-bound mixed 测试不要求移植分支的 role split 新协议。
应按该范围进行真实构建与执行资格，不能以分支历史通过数替代目标源码测试。

本轮可关闭的是“已有 typed kernel 无法跨此 Worker-host API 接缝”的局部接口缺口。
默认 ordinary provider 安装、真正的模态编码、真实 learner、独立 outcome、后继采用与下一请求消费仍是另外的工作。
本报告没有宣称这些任务已经完成。

## 固定源码依据

- [来源 Worker bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/147d79f7aa3ddd941b7630b6aea95f3ec3555935/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)、[typed 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/147d79f7aa3ddd941b7630b6aea95f3ec3555935/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_typed_tests.rs)、[独立进程测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/147d79f7aa3ddd941b7630b6aea95f3ec3555935/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_process_tests.rs)。
- [目标基线的 population 恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-neuron/src/cell_population.rs)、[pending owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-neuron/src/cell_population_staged.rs)、[Cell receipt 回读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-neuron/src/cell_inference.rs)。
- [目标基线的 control／worker 回读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs)。
