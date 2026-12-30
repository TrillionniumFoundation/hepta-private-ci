# Typed Worker 接线：固定基线、行为覆盖与执行资格

## 状态与范围

本阶段将当前主干已有的泛型 Cell owner 接入原异步 Worker dispatch/readback 路径。
基线为 `76c27c9f4eaaef35b37c26a02ce45646fe375446`，来源为
`147d79f7aa3ddd941b7630b6aea95f3ec3555935`。只移植 7 个
`hepta-infer-worker-host` 文件；逐文件 SHA-256 见 [PORT_IDENTITY.json](PORT_IDENTITY.json)。
生产变更只有 3 个文件，其余 4 个文件用于保留旧测试和加入 typed/独立进程行为测试。
独立源码审阅见 [REVIEW.md](REVIEW.md)。

**本阶段原始 workspace 验证已通过：Neuron 395/395、Worker 191/191，均为 0 跳过。**
这两项为本次固定源码的真实执行结果。CLI 由同一工作区按默认 profile 构建成功，
7 个移植源文件及原 workspace 配置在测试前后保持相同身份。原分支历史结果未计入本次通过数。
本轮先验证完整 Neuron 包，构建真实 CLI 前置依赖，再运行完整 Worker 包；后续 ObjectiveStart
材料传递属于另一个明确记录的源码阶段。

## 关闭的接缝及保留的合同

原主干 `CellPopulationRunV1<W,K>`、opaque preparation 和 journal 已支持 typed kernel，
但 Worker-host 的入口仍只接受默认 Sparse 实例。本移植让同一个 `K` 穿过入口、
`CellPreparedDispatchV1<K>` 和 `CellInputEncoderV1<K>`，直接交给原 owner；不增加第二套 journal、
另一套控制权或新的分化运行时。

| 实际修改 | 代码依据 | 作用 |
| --- | --- | --- |
| `CellSequenceDispatchV1` 增加默认 `K=SparseConfig` | `cell_sequence_bridge_v1.rs:37` | 原 Sparse 类型推断保留，typed checkpoint 不被擦除 |
| 新 typed dispatch，旧 Sparse wrapper 保留 | 同文件 `:65`、`:80` | 旧显式 `::<W>` 调用继续成立；typed 调用使用 `_with_kernel<W,K>` |
| 新 typed recover，旧 Sparse wrapper 保留 | 同文件 `:175`、`:191` | 恢复复用原 Cell owner 和原 control/metrics readback |
| encoder trait 泛型化，Sparse inherent `encode` 保留 | `cell_sequence_input_v1.rs:22`、`:53` | `checkpoint: None` 的旧调用仍能推断；typed 调用保持关联 checkpoint 类型 |
| preparation 校验泛型化 | `cell_sequence_reader_v1.rs:127` | runtime、frontier、原 observation 和 encoded result 的全等校验保留 |

该 reader 只解码已经接纳的不可变 Q24 序列，并不实现文本、图像或音频的自然模态 encoder。
其泛型化不意味着任何未经接纳的 observation 可以直接执行。

执行次序仍为：核对 preparation 与 scope/NDU，检查原 ordinary owner 的 Assigned 状态和
已有 worker/control/attempt 事实，持久化原 pending，然后才进入异步 acquisition。
真实 backend 边界采样和持久化仍发生在 `cell_sequence_bridge_v1.rs:128–152`。
取消等待时留下真实 pending/fence；未知 queue 不填零，也不以恢复时刻补造成本。

恢复只回读原 control/worker 的执行事实，不再次请求 issuer、不重复 Worker 数值 backend。
恢复仍会执行尚未提交的 Cell 状态决定和提交，Cell journal 可以发生相应写入。
已提交的精确重试先命中原 receipt，因而不重新访问 clock/source/readback。

固定两端 `hepta-infer-core` 无差异；新增测试所需的 `bind_role`、Mixed kernel/checkpoint、
Temporal V2、`trace_q61` 与 `open_with_kernel` 均已存在于目标基线。
没有带入来源分支的 split/fence 改动，没有修改 main Q61/genesis/update 合同或任何 Cargo manifest/lock。

## 四项新增行为测试

| 测试 | 覆盖的具体行为 |
| --- | --- |
| `temporal_v2_worker_recovery_preserves_exact_state` | 真实 Worker 运算和 WAL 先持久化，Cell 留 pending；冷重开后精确恢复 V2 checkpoint |
| `role_bound_mixed_worker_recovery_preserves_exact_state` | Role/Mixed 中 Temporal V2 与真实 Sparse sibling 同时存在；目标恢复不改变 sibling partition |
| `temporal_v2_pending_result_recovers_after_sigkill` | producer 在明确 durable pending/result 边界被 SIGKILL；另一 PID consumer 打开原文件完成恢复 |
| `role_bound_mixed_v2_pending_result_recovers_after_sigkill` | 相同进程边界覆盖 Role/Mixed，保留原 cohort、Q61 余位和 sibling |

前两项定义于 `cell_sequence_bridge_typed_tests.rs:380–404`，后两项定义于
`cell_sequence_bridge_process_tests.rs:338–359`。测试夹具构造真实 control WAL、metrics WAL、
Cell journal 和 witness，并运行原数值 backend；authority、role 和 issuer 安装材料由测试显式构造。
它们没有安装普通产品入口的默认 provider。

断言比较完整 checkpoint、version vector 和 sibling snapshot，保留 Q61 中不为零的低位，
并检查原 control/metrics 字节和 execution count 不增加。`original_bytes` 专指 control/metrics，
不代表 Cell 提交文件不变。已有 Sparse 测试继续检查 Assigned、deadline、queue、取消 pending
及旧两 WAL 冷恢复路径，没有被替换或弱化。

独立进程测试使用同一个测试 executable 的 producer/consumer；该覆盖只针对所测试的持久化边界。
它不证明任意断电位置、介质损坏、跨 build 升级或跨机器恢复。
reader/input 的源码字节参与 profile digest，因此 Sparse 源码 API 兼容也不代表跨 build profile 身份兼容。

## 原始 workspace 验证环境

通过 HeptaRuntime 的配置主机别名 `rog` 执行，独立任务根为
`/home/qian-qi/hepta-cell-main-0a2c-20261230`。`source`、`build-target` 和 `cargo-home`
均为本任务独立目录。只读复用原缓存内容后复制到本任务目录，没有覆盖原 source 或写入原 target。
有界构建配置为 `CARGO_BUILD_JOBS=4`、nice 10；Rust 1.96.0，just 1.58.0，nextest 0.9.154。

使用原 workspace、默认 Cargo features、原 Cargo.lock 和仓库 `just test` 的 local profile。
未裁剪生产依赖，未将 control/reader/worker 替换为 stub，未采用小型替代 harness。
每轮测试前核对 HEAD、7 个源文件 SHA、Git 变更集合及 workspace/工具配置文件，成功完成后再次核对。

实际执行命令：

```text
just test -p codex-hepta-neuron --locked --offline --retries 0
cargo build -p codex-cli --bin codex --locked --offline
just test -p codex-hepta-infer-worker-host --locked --offline --retries 0 \
  --test-threads 2 --success-output immediate
```

Worker 验证覆盖完整包，但不应报告为整个 workspace 通过。
Worker 的真实 Agentd/App Server 测试要求源码构建的 CLI；实际执行显式设置
`HEPTA_COGNITIVE_TEST_CODEX_EXE` 指向本阶段同一固定源码构建的可执行文件，并记录文件 SHA-256。
早先计划的 Cell bridge 过滤命令尚未执行；后续资格任务直接运行整个 Worker 包。
第一阶段已有的 395 项结果是另一个来源一致的三 crate harness；本阶段如取得原 workspace
回执，会作为明确的新增资格，不改写第一阶段历史执行事实。

## 执行结果与完整证据

| 本次执行 | 结果 | nextest 测试时间 | 命令完整耗时 | 原始日志 |
| --- | --- | --- | --- | --- |
| Neuron 完整包 | 395/395，0 skipped | 6.982 秒 | 19.059 秒 | [neuron-full-v4.log](validation/neuron-full-v4.log) |
| 当前源码 CLI 默认 dev 构建 | exit 0 | 不适用 | 266.080 秒 | [codex-cli-build-v4.log](validation/codex-cli-build-v4.log) |
| Worker 完整包 | 191/191，0 skipped；2 slow | 233.333 秒 | 459.166 秒 | [worker-full-v4.log](validation/worker-full-v4.log) |

执行回执为 [PHASE2_VALIDATION_V4.json](validation/PHASE2_VALIDATION_V4.json)，
SHA-256 `58b7eaacb6d8fcdb6b8a9d0f278a11e71e5f6b33f0a53becb6781e7bc6eb2bfa`。
原 Cargo.lock 为 `7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`。
原始 workspace manifests、锁、工具链和执行脚本的身份均在该回执中，测试后再次比对通过。

CLI 大小为 1,458,361,728 字节，SHA-256 为
`f69b559249e3071964c1373b1c89db62e473e6f4ec701950a3465cd4f640056a`。
CLI 是真实 Agentd/App Server 测试的前置可执行文件。Cell 数值测试自己的 executable/profile
身份单独出现在原始日志中，二者没有混作一个身份。

四项新增 typed 测试全部通过。独立进程恢复实际观察到 producer/consumer PID
`545032 → 545649` 与 `545363 → 546184`，两组均保留完整
`q61 = 1441151880680718721`、`q61_low_bits = 137361113473`，记录
`completed_executions = 2`、`new_issuer_contacts = 0`、control/metrics 字节不变与 sibling 不变。
这是一次明确持久化边界的同 executable 进程恢复结果，包含仍需进行的 Cell 状态提交。

完整证据集合见 [MANIFEST.json](validation/MANIFEST.json)，包括前三轮依赖阶段失败的原始日志，
没有截断或移除失败。单文件超过 500 KiB 的索引恢复结果使用 `mtime=0` 的 gzip；清单同时保存
原始字节数/SHA、压缩字节数/SHA，并已核对解压一致性。23 个证据文件及清单共 806,468 字节。
所有原始副本仍保留在 ROG 本任务根。证据封存后，仅清除了本任务的可再生 incremental 缓存，
保留编译依赖、CLI 与测试可执行文件；空间由 4,977,393,664 字节恢复到 21,585,551,360 字节。

该资格对应 `76c27c9f + Worker 7 文件` 的冻结阶段。后续 ObjectiveStart 与数值头属于另行记录的源码阶段。
最终统一资格已完成。Phase3 加入 9 个 ObjectiveStart 文件后，原 workspace 中 Agentd 334、Worker 191 项通过，合并命令报告 6 项原有 ignored。Phase4 再加入 15 个数值 head 文件后，Neuron 410、Intelligence 118、Agentd 334、Worker 191 项通过：最终 31 文件源码阶段共 1053 passed、6 ignored。各阶段的重复回归不能相加为不同测试的总数。

完整后续证据分别见 [Phase3 manifest](../objective_handoff_integration/validation/MANIFEST.json)、[Phase4 manifest](../numeric_head_integration/validation/MANIFEST.json) 和 [最终格式/lint manifest](../numeric_head_integration/final_validation/MANIFEST.json)。Phase4 的 30 项原 donor 新测试逐项匹配真实 PASS 行；6 ignored 的名称由同 profile 的三个真实测试 executable 以 `--list --ignored` 读回，未执行这些 ignored 项，见 [忽略项及原因](../objective_handoff_integration/IGNORED_TESTS.json)。

最终四包 scoped `just fix`、`just fmt` 均 exit 0。Clippy 自动修改了范围外基线 `compaction_checkpoint_host.rs` 的两处等价方法引用；已保留修复后原文和 patch，再恢复该文件的原 HEAD 字节，并再次完成 `just fmt`。最终 31 个 port 文件与测试时逐字节相同，完整 SHA、原锁与配置身份见 [最终源码回执](../numeric_head_integration/final_validation/FINAL_SOURCE_RECONCILIATION.json)。没有在 fix/fmt 后重跑测试。原始 lint 日志保留 106 个 warning 标题、57 类消息，可能跨 target 重复；本报告不宣称零 warning。

全部 Cargo/汇总任务终态、完整证据取回本地并核对 SHA 后，已按授权删除仅本任务的可再生 `build-target`，回收分配空间 27,291,004,928 字节；源码、Cargo cache、原会话缓存与全部证据保留。详见 [最终回收记录](resource_evidence/FINAL_BUILD_TARGET_CLEANUP.json)。这一最后清理发生在上述资格与二进制身份封存之后。

## 已观察到的基础设施结果

1. 本地 partial-clone 的 shared clone 因缺少 promisor 对象失败；已记录失败，未归因于源码。
2. 从原配置远端只取固定基线的独立 checkout 成功，7 文件移植 SHA 全等。
3. 首次原 workspace 在线运行在 `log` 的 crates.io 索引下载处超时，exit 101，尚未编译/执行测试。
4. 离线重试证实原全局缓存与任务副本都缺少相应索引，也在编译前 exit 101。
5. 直接官方索引请求随后返回 200；仅调整 Cargo HTTP 传输环境的重试仍在 `heck` 索引处超时，
   期间 Cargo 已补充部分真实缓存，但尚未编译。
6. 只读核查旧任务发现额外 crate archive 副本，已只复制本任务缺少的 701 个原锁包
   （189,436,968 字节），复制前后逐个核对原锁 checksum；原锁 1,305 个 registry 版本的 archive 均可用。
7. 索引已由受控官方响应恢复：[restore_registry_index.py](restore_registry_index.py)
   以 4 并发保留原始 crates.io JSON、ETag、响应 hash 和锁中每个 version/checksum 的核对记录，
   按 Cargo 官方 SummariesCache 格式写入本任务私有缓存。1,155 个包名中验证既有 270 个、恢复 885 个，失败 0；
   覆盖原锁 1,305 个 registry 版本。既有 Cargo 生成的 serde 缓存用于核对格式。
   最终仍由真实 Cargo `--locked --offline` 读取、解析和编译；未改变 registry、manifest、lock、features、
   测试实现或断言。不能把缓存恢复成功当作测试通过。

准备记录为任务根 `PREPARED.json`；各轮 `PHASE2_VALIDATION*.json` 与对应日志保留全部失败及最终结果。
具体 job/key、硬件和缓存发现见 [RESOURCE_DISCOVERY.json](RESOURCE_DISCOVERY.json)。

当前没有本轮 Colab/Kaggle 执行回执。准确的资源范围是第一阶段本地 CPU，随后本阶段 h→ROG；
当前工具目录与已连接主机别名中未找到可提交的 Colab/Kaggle 接口，不能据此推断其他环境也没有这些资源。

## 仍然开放的产品缺口

本移植可关闭 typed kernel 跨 Worker-host 接口的局部接线缺口。
默认 ordinary provider、自然模态 encoder、真实 learner、独立 outcome、候选采用与下一请求消费，
仍需各自的实现和可证伪实验。本阶段不把接口可执行性当作学习能力、RSI 或超越现有 agent 的证据。
