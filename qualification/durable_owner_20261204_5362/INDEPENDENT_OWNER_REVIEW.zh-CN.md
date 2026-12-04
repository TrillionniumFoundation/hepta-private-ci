# Budgeted raw durable owner 独立审查与最终字节绑定

2026-12-04。独立审查者完整阅读了原 18 文件候选，此后只读核对限定修复、最终格式化/Clippy 差异及原生执行证据。未运行模型，未自行编译或重跑测试，未修改任何实现文件。本文件只记录审查结论。

## 结论

在当前明确的 **budgeted raw ActionOnly、原始 journal、原始一次 live permit** 范围内，没有发现未解决的功能性 P0/P1。原生测试记录为：首次 **411/412**，保留失败；修复两个测试文件的 fixture 身份后，定向 **1/1**，再完整原包 **412/412、0 skipped、`--retries 0`**。后续 scoped `just fix` 与最终 `just fmt` 均 exit 0；最终相对已测源码仅有预算测试中两处不再使用对象的 clone 消除，没有生产代码变化，**fix/fmt 后未重跑测试**。

这不是生产 Memory source adapter 或 ModelUpdate lease adapter 的端到端资格。Neuron 测试的授权 owner 是明确的 fixture；真实 Agentd/Contracts lease 接入另有独立审查与原生 gate。SourceSet/strict durable input、运行时 adoption、FinalUse、用户收益和 PoUW 不在本轮完成范围。

## 固定身份和原生证据

基线 commit：`d2b83c515900ec7f7b67701344ea7ef72f12cb6f`；tree：`2511499ba2abab869ee9ed9f0f6fab753ebab407`。初始 18 文件审查 manifest SHA-256 为 `3eca7a64d8418c20b2c0fcdede390d6c9bfb83a1212d24ab7a573a87e1df5d37`。

已测 repaired tree（原生 receipt 所报）：`cf25353521d84e2fde2af281c53e056650b0cd12`。最终 tree（原生 receipt 所报）：`38da1d602349c83efaa309f92140f62c6f6b09d5`。审查环境没有这两份临时 native Git tree 对象，因此没有声称在本地执行过两树 `git diff`；以下最终差异通过逐文件 SHA 和反向恢复两处 clone 后命中已测 SHA 独立确认。

证据目录为 `/dev/shm/hepta-durable-native-53623e2a/evidence/`，资格封存时可按同名文件归档。审查者读取了完整 JSON、相关 stderr 与最终源码，以下摘要不覆盖原始失败事实。

| 文件 | 观察结果 | SHA-256 |
|---|---|---|
| `test.json` | 首次 exit 100；command wall 114.555841 s；stderr Summary 为 411 passed、1 failed、0 skipped；原默认配置曾重试失败项 | `89ed5bf27e58afac0f81cfaaa1f28144233b2b23d47167c7aad3aac3dd4f0ccb` |
| `targeted-repair1.json` | 精确选中失败项，`--retries 0`，1 passed，411 因过滤未运行；wall 44.315298 s | `9c6dc11eb1be0fcd0b7dab713fa101009c084a36d54bdb9e72f16d394953f2e5` |
| `test-repair1.json` | 完整原 package，`--retries 0`，412 passed、0 skipped；wall 37.338310 s；candidate before/after 完全相等 | `b4739d2c2d0958101e017f41141e5b30030766ab7fcb52f47bd3cdb60bc3dda1` |
| `fix.json` | `just fix -p codex-hepta-neuron --locked --offline` exit 0；仅一个测试文件变化 | `da6e8e8d611261e6c2b0b4918fe2d6ae28591f6da78998d10a07b297f05cc1f8` |
| `final-format.json` | `just fmt --base HEAD` exit 0；无新增变化 | `0751518e70fd8b6f800e336d6b33ebca9aaa79105537e6529b6eaae6905b69cc` |
| `final.json` | 18 个最终源码 SHA；11770 个 complete Git inventory entries；diff check 0；明确 tests_rerun_after_fix_fmt=false | `f533044b0fc1836258974780d24ccf759559ce81d2ab2081db84e77d88cc13bd` |

修复后完整测试 stderr SHA-256：`fab3945b054ea19fafd3b7026013d68d0243f936e3994e1024a12458144da3ab`，其中 Summary 的执行窗口为 35.982 s。该窗口与包含调用/准备开销的 command wall 不是同一个统计量，不相加或混写。

## 定位并闭合的审查/测试问题

### 锁子测试的零匹配盲点

原父测试只检查子进程 exit 0；若 libtest 精确过滤名称日后拼错、匹配零条测试，也可能返回 0。修正后共享 `CONTENDER_TEST` 常量用于 `--exact`，父测试同时检查 stdout 的 `running 1 test`、完整测试名和 `1 passed`。实际竞争使用独立 witness 和新文件句柄，拒绝后原 owner 仍保持健康与锁。该修复未改变生产锁实现。

### Fixture 的两份独立 grant 被整个文件摘要耦合

原 fixture 在同一 policy 文件存储 source/update 两个 revision，却对整个文件计算每份 grant 的 authorization digest。改变 update revision 会先改变 source readback，导致 source 阶段返回 `AuthorizationChanged`，无法走到原测试期待的 `ModelUpdateDenied`。

修复将 digest 定义为明确 fixture 域、permission kind、共同完整 use/history 与**当前选择的 grant revision**。原 complete-use 检查、实际 source witnessed history/frontier 检查、revision 0 拒绝和错误期望没有放宽。新增 read count 要求 source 分支停在 `(2,1)`、model 分支实际达到 `(2,2)`。因此这不是改期待值掩盖失败，也没有修改生产授权接口。

两个修复文件的最终 SHA 是 `cell_head_training_test_support.rs` 的 `b9589b58f02a87367047fd9e8346dbb393f7296520375df7b162648b16d2fa30`，以及 `cell_head_training_tests.rs` 的 `cc11fce71ac03104ce07e101be188dcc2b6e6f2b1b824bdf3154989d0648c1f8`。

### 最终 Clippy 两处 clone 消除

`cell_head_training_budget_tests.rs` 仅将 `let mut short = exact.clone();` 改为移动 `exact`，将 `let mut legacy = original.clone();` 改为移动 `original`。两对象此后不再使用；相应预算减少、旧 header 改写、拒绝和文件比较断言不变。

审查者在内存中反向恢复这两行，所得 SHA-256 为 `f59f8d7cfc84e35390a9959fd8898988ee12ebb1864b16270edfb8f65fe920db`，与 repaired full-test receipt 中该文件的已测 SHA 精确相同。最终 SHA 为 `2d85f822adc015442fc13c08c9a083e92b397a4d379abcb99853f410f69dbd9e`。其余 17 个最终文件与完整测试的 candidate-after SHA 相同。此限定差异不要求再启动一次大型测试；同时不能表述为最终字节又跑过 412 tests。

## 原完整审查保留的实现结论

原 learner 保持 lean，不常驻额外 material JSON/action context。preview/admit 显式接收实际 binding/supervision，并以 supervision context、完整 parent、dataset/base/hash 绑定真实借用数据；私有 exporter 使用同一 canonical serializer 按需生成材料，明确拒绝 SingleStatistics、SourceSet、strict retention learner。冷 decode 只处理 scalar observations，不生成 `SharedFeatureBatch`、learner 或 live permit。

新的 owner identity、inputs/use/admission 都绑定 observation 和 frame 两项独立预算；新 header/profile/domain 不与旧无预算 raw journal 混用。bounded writer 在写入/请求扩容前检查 logical size，并检查返回后的实际 retained capacity；decoder/allocator 暂态成本、parent/request clone、file recovery、witness I/O 和 RSS 属于 host。单个材料 1 MiB 上限不能被数值 `524288 + solver_payload` 预算替代，本轮已分别描述。

原 permit 先重读 source，再把 admission equality、真实 fit、attempt readback、completion 验证/编码/持久化放在 mandatory `with_model_update` 闭包内。没有 readback-only fallback；新授权不能偷偷替代原 admission，拒绝/未知状态不通过冷恢复重拟合。完成后的 artifact 仍 DENY_ALL，cold decode/执行数值 head 不等于已获运行时 adoption。

测试新增 17 个注册入口，包含进程退出 helper/父测试、两个入口边界、三个预算/域测试及独立 witness 的锁竞争。大材料测试由实际 SignedOffset/Encoder owner 产生有界 512 条训练/保留输入，进行 preview 与容量验证，没有运行大模型或声称是真实用户数据。原包其他测试仍运行，测试数量不是扩大本 profile 能力范围的证明。

## 18 个最终源码 hash

以下均为 `codex-rs/hepta-neuron/src/` 下相对路径。审查者已逐项计算实际工作树 SHA，与 `final.json` 全部一致。

| 文件 | 最终 SHA-256 |
|---|---|
| `cell_head_training.rs` | `c5c19e7653381726912663f6b454bc2abad682d89798a14c2880b24e01c5cbaf` |
| `cell_head_training_boundary_tests.rs` | `41c41c8ae7b83232671c7fc834fb3ae6cf67c16e2f5f807d1ad1a8b5a088bb3b` |
| `cell_head_training_budget.rs` | `2a620df66dbef7b8acc95555a1cd19af28e41ddedffe9b6a74acb6283cde977c` |
| `cell_head_training_budget_tests.rs` | `2d85f822adc015442fc13c08c9a083e92b397a4d379abcb99853f410f69dbd9e` |
| `cell_head_training_codec.rs` | `b0594cdfb45b549e2b2b72419de6953d94cbb5460890fafe6adda9ff61c08ad5` |
| `cell_head_training_completion.rs` | `14eddd91567c12c64609b877339e48fc289caf1dba76a7ea190c3d7147c5f843` |
| `cell_head_training_crash_tests.rs` | `56f6fb948e43beb58daaf91934d1452c30457a826fbba13b30716720066cd52d` |
| `cell_head_training_lock_tests.rs` | `d4b78a088b68e4a620541b784d47d0abf314ddf1ba8a74837adcf3667789a800` |
| `cell_head_training_material.rs` | `abe6a3618f2c6cee81ff1bf115f8aedb30707636935df80c741e2d54d35a06c9` |
| `cell_head_training_storage.rs` | `0b932ab453b9ba7436879a397c992b6cb4357b7bd4fe96bfc67ccac565b60cca` |
| `cell_head_training_test_support.rs` | `b9589b58f02a87367047fd9e8346dbb393f7296520375df7b162648b16d2fa30` |
| `cell_head_training_tests.rs` | `cc11fce71ac03104ce07e101be188dcc2b6e6f2b1b824bdf3154989d0648c1f8` |
| `cell_head_training_types.rs` | `acffdf91ffb3001de502e44a568b4783f77814e3aa26f8fc3a35753e7ee55853` |
| `cell_head_update.rs` | `dd5408a2e30efecf63fdeb56292d09032f16b97a5b541aee9a570011034d878c` |
| `cell_head_update_data.rs` | `63dabe99f42714ba76bfb8b9165de6161d6f7feef89ebe83040338146175c768` |
| `cell_head_update_observations.rs` | `79197f900c179dfb65e66e8e90c67d788ae7c44540f59e2157871a87a8ea4406` |
| `cell_head_update_request.rs` | `174945be4d5a4490a10c968fc63e9961a378bdc59edaf5da58955c4de5100298` |
| `lib.rs` | `0484cf5943b8561cc64cf82152e32e76f999a6926869462c0f39687b1ad2a677` |

剩余边界继续明确：contexts 不是用户/grants；源 readback 与另一个模型 owner 的 ConsumerEntry 不原子化；原 file/witness 路由不构成跨复制宿主的全局 exactly-once；真实 moments 构造需要先前合法源处理范围及预算；独立 per-group SSE 非真实用户效益，所有组共同有益的非零更新也不一定存在。
