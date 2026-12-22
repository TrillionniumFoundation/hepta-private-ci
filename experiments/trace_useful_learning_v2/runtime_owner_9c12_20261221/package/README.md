# §9C.1／§9C.2：显式后代授权与真实持久 g2 readout

2026-12-21，America/New_York。本包由实现代理封存，供 root 独立逐字核验并发布；生成时尚未自行 push。主机原始 Unix 时间戳及其时区文本保留在日志，不改写为用户时区。

**本片已完成并通过正常门槛：C1 的真实双授权来源闭包，以及 C2 真正持有、执行并持久记录 g2 head readout 的 owner。** 最后一次功能门槛执行 62 项全部 PASS，原有 2 个 helper 保持 skipped。之后 scoped just fix 和 just fmt 均 exit 0；最终源相对测试源仅保留一处 Clippy 等价方法引用、13 文件的格式调整。没有格式化后功能重跑，也没有把 g3 后续工作算入这 62 项。

## 1. 交付与精确身份

代码以已完成的 9B 原始 anchor 累计状态为基线。初始化的本地 Git snapshot 只证明文件集合，不冒充上游提交祖先。来源组装记录和基线完整清单在 provenance/；测试与最终完整清单分别在 source-tested/、source-final/。

| 阶段 | 完整 tree | codex tree |
|---|---|---|
| 9B 基线，13,594 路径 | `8a93482db2f40823ed85ddbdb7a16adedb122411` | `0c6ac7368da92e1b0d6964357a185526cdf1ad88` |
| 修后实际功能门槛，13,603 路径 | `3de7cedf61f1988001d000e78bec445c3bb45427` | `23d4d28a90d8e2a42df03806e33b820880fbe118` |
| 最终格式源，13,603 路径 | `45caf5b958603099b5e0ed19745fa2d8d1c53647` | `5ee4032550726466e550087f3015dbf110788a8b` |

[最终 17 路径补丁](source-final/c1-c2-final.patch)为 121,447 B，SHA256 `5f033b77451c164b19d4e1cc4b98a2abab75f91f5e71b7a65c2fa5b444921f46`；[最终全树清单](source-final/FULL_SOURCE_MANIFEST.json)的 SHA256 为 `3c2d20c1afaa2f7c7474554c47edd13123d9cb2a3bd5b9d51b1ab17064630a6e`。[功能门槛全树清单](source-tested/FULL_SOURCE_MANIFEST.json)为 `f4b94a6a96837d1497724cbc395a87f86c0ec50498dd16b4d22bcf7dcb19c6c4`。

本包保存所有 17 份最终变更文件、单一补丁、全部路径的 mode/blob/bytes/SHA256 清单，以及原失败、修订、测试、机械收尾和独立审阅的原件。完整 source 的每项 bytes 与 Git blob 已核对。这个全量文件身份检查不是对 13,603 个文件逐行语义审计的声明。

最终改动含 12 个生产 Rust 文件、3 个测试 Rust 文件以及 Cargo.toml/Cargo.lock。后两者只加入 agentd 对已经存在、已经锁定的 tracing-subscriber 的 dev dependency edge；依赖版本和包来源未变。

## 2. C1：明确授权固定 g1 目标，不借用旧 grant

FixedAnchorRidgeTargetV2 的私有构造要求真实 owner 冷读出的 published g2 与原始 g1 anchor/profile。目标绑定实际 g2 artifact、manifest、payload/head、原 g1 objective、λ、ordered features/actions、数值 normalization、Ledger binding/trust/principal 和 consumer/workspace。它只定义一个精确的 g2→g3 训练目标；target 摘要本身不是 grant，也不是 installed 证明。

DescendantRidgeReplayHostV2 在同一个实际 Memory Arc、consumer 上组合原 V1 scope 和新目标 scope。全部累计 Decision 必须取得新 scope 的真实 Memory grant，并按既有 verifier 获得 exact 原 Generator 的新 relation。原事件、旧 grant 和实际 g2 来源闭包仍是独立的当前义务；没有自动请求授权、签名或用另一现任 key/epoch 代替原 Generator。

PreparedDescendantRidgeInputV2 先消费原 fixed-anchor state，再通过真实 owners 重建原来源，编译新授权声明，并比较完整语义成员、sample 身份、features、targets 和固定 g1 statistics。换 wrapper/续 grant 不会新增同一 Decision；同 key 冲突拒绝，不同 Decision 的相同数值仍保留。source union 明确限制 64。新旧来源分别再读，训练闭包 frontier 与实际 running-g2 frontier 分字段保存。

两项独立静审发现的问题已在首次实际门槛前修复，并保留原候选与修订：

- 原 helper 可能在后续 await 前恢复 loaded；只在 Err 后关闭不覆盖 Future drop。新入口用 RidgeParentUseGuardV2，首次 await 前建立，只有完整成功才 commit。
- 值相等的 Memory receipt 不等于同一实际 store 组合。新 target、parent 与 prepared 保留实际 Arc，并在新组合/复验入口检查 Arc::ptr_eq。冷重开必须重新从真实 owner 构造对象；没有序列化 Arc 或从 sidecar 铸造权限。

持续使用还显式重验保留的 g1/g2 manifest 时间窗，再保留真实 registry、Memory、Ledger 和 loaded-head 检查。该两代链仍不接纳任意 trained ancestor，也没有放宽 V1 首跳 guard。

## 3. C2：运行真实 head 的有限 readout owner

RidgeReadoutSlotV1::open 接收真实 CurrentPublishedRidgeParent 和 host 已拥有的 journal/witness File，当前来源检查通过后，持有实际 loaded head。Memory 进程内约束使用真实 Arc；持久 namespace 来自实际 owner ID 和 CognitiveStore 路径。它不提供同路径数据库的独立 rollback 证明，也不把路径摘要称作物理文件句柄身份。

begin 要求完整 version/CAS 与 no pending，读取当前 owners、验证真实 features，再持久追加 Begin；此时没有 forward。complete 从 slot 取出实际 parent/loaded，要求票据的 binding、epoch、begin anchor、operation ID、request digest 全部一致，再经真实 loaded.with_head 调用 profile.features_for_head 与 head.evaluate。实际来源后复验成功才提交 Complete 和返回输出。错误或已进入的 Future 取消关闭消费者。

readback 不重新 forward。它要求原 operation/request/features 精确相同，再读取当前 owners，才返回原 native 输出和 receipt。已提交结果遇到来源撤回时，错误携带原 committed receipt，但不给出输出；history 仍能辨认此前事实。advance_epoch 仅为同模型 writer fence，不是参数采用。

新实现服务的是实际 g2 readout head，没有完整 CellDefinition。因此不称完整 Cell 安装或 canonical CNS 切换；旧 population version vector、Selection、ACK 和历史 manifest 仍不代替模型安装 authority。

## 4. 持久性和失败关闭边界

journal 与 witness 分别登记真实文件身份，再取锁；同文件对、单文件重叠、交换角色和 dup 句柄在再次加锁/解锁之前拒绝。Unix 用 dev/inode 并要求私有 regular single-link 文件；Windows 分支有 volume/file-index 与 reparse 校验，但本包不声称 Windows 实跑。进程内登记只覆盖该 slot family；host 对原生句柄的排他所有权合同仍适用。

持久 header 绑定实际文件对、逻辑模型 binding 和容量。每个 frame anchor 绑定 header digest；完整 Version 的 checkpoint 才构成文件对上的 CAS，单独提取 binding 或 epoch 不够。复制原字到新 inode 会拒绝；没有声明透明跨文件迁移。

journal append 先置 poisoned，写入并同步原生文件，再作独立 witness 的逐序 +1 CAS，成功后才更新内存。恢复逐帧验证完整转换与真实 witness 前缀：

- 一个完整但未 ACK 的 Complete 可以补 witness；原输出、原 receipt 保留，不重做 forward。
- 只有 Begin 的 live reopen 写 Aborted，再递增 epoch；原 pending ticket 不可悄悄重试。
- 部分尾部只在已证实的 witness 前缀后截断；完整坏帧、缺少已确认前缀或不被支持的多尾状态拒绝。
- History::recover 提供历史，不加载 head、不授予使用、不推进 live epoch。
- 每次 begin 预留三条记录，覆盖 Begin、Complete/Aborted、下一恢复 epoch；pending reopen 预留两条。有效容量 3 可 bootstrap，却无法承诺一次 begin；容量 4 的真实用例覆盖完整恢复。
- 最大 4096 条记录和 16 MiB journal 是有限合同，容量耗尽会拒绝；不是无限历史服务。

旧 witness 的损坏、两个文件都被外部替换、同路径 Memory rollback 等没有被这一片普遍解决。Memory 用内部墙钟，Ledger/artifact 用每次调用传入的 now；两轮真实 owner 观测不是跨存储原子撤回 fence。未 poll 的 Future 尚未执行入口；进程崩溃也不执行 Rust Drop。这些边界与已进入 Future 的取消必须分开。

## 5. 实际测试及原始失败

[修订说明](REPAIR_AND_VALIDATION_9C_20261221_ZH.md)保存三项失败的原因、修复前后、事件观察机制及期限边界。第一轮绝不改写成通过。

| 实际事件 | 权威 job | 结果 |
|---|---|---|
| 首次 normal gate，含冷编译 | 1a29c21bd22-d253-7e38 | exit 100；61 run，58 PASS、3 FAIL；2 skipped |
| 修后 normal gate | 1a29c370495-d253-7f6c | exit 0；62 run，62 PASS；2 skipped |
| scoped just fix | 1a29c396f46-d253-7f9b | exit 0 |
| just fmt | 1a29c3fd816-d253-8029 | exit 0 |
| 最终全源冻结 | 1a29c4097f4-d253-803c | exit 0，13,603 路径逐项核对 |

普通门槛使用 `just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 2`；未传 --nocapture。仓库 local profile 的默认 retry/watchdog 未更改。两项 skipped 是原有被忽略的辅助入口，不算本轮新增 PASS。JUnit 列出执行的 62 项并报告 skipped=0，控制台在测试选择范围另报 2 skipped；两种口径原样保存。[逐项执行清单](GATE_CASES_V1.json)来自原 JUnit，不将日志/JUnit/总结重复计算为多轮验证。

新增 18 个用例的实际覆盖：

| 范围 | 已运行场景 |
|---|---|
| C1，8 项 | 完整原样本/矩保留；新 relation 与原 recipient；wrapper 去重/缺成员/冲突；新旧 grant 独立撤回；另一真实 Memory 的相等 receipt 拒绝；旧 helper 已返回后的真实 Future 取消；64-source union；准备成功后跨越祖先期限关闭 |
| C2，10 项 | 真实 forward、同进程 owner 冷重开、原结果读回、epoch ABA；持久 pending 与容量预留；dup/单文件重叠不解锁原 owner；完整 Complete 丢 ACK；partial tail/witness prefix；撤回后已提交历史；错实际 Memory/artifact owner 与祖先过期；forward 后真实 Future 取消；Ledger correction/unlearning；错 Ledger binding 与容量 3 拒绝 |

两项最初的取消测试误以为能读取 SQL statement 事件；实际 Memory 配置关闭了它们。修订不打开生产 SQL 日志，而给新 scope read 与 post-forward check 加无数据字段的常规 phase span。现有 SQLx Command 携带 span 到真实 worker；测试私有 Layer 观察实际 worker 进入该阶段，有界等待并通过 Drop 释放，在此前已经完成旧 helper/forward 后取消实际公共 Future。它不是固定 sleep、固定 poll 次数或替代 owner。

原到期断言用 expires_at=60、now=60，但真实合同允许等号；这一失败本身不是越期接受的动态证据。另从代码发现持续 parent 检查未显式重验保留的祖先时间窗，故补原 validator 复验。新测试同时覆盖 60 合法与 70 拒绝，child 的期限 500 未改。

C1 早期的取消 RAII/Memory Arc 静审修订、readback 错误保留 receipt 的修订，以及 Memory 内部时钟的注释校准都保留原候选和独立 diff。冻结脚本另有一次 entries/files schema 写错的 exit 1，未改生产源码或启动 Rust；原错误记录也保留。

## 6. 收尾与资源口径

功能门槛后只执行限定 crate 的 `just fix -p codex-hepta-agentd --locked --offline` 与 `just fmt`。Clippy 原样生成两文件补丁：无关 compaction 的两处 PoisonError 方法引用恢复为测试原字；新 descendant source 的一处 `map(|row| row.training_row())` 改为同方法引用并保留。

[Clippy 原始差分](fix/clippy-generated.patch)、before/after 和 [明确取舍](fmt/CLIPPY_RECONCILIATION.json)保留。这一处不是 rustfmt 产生；不能把所有最终改变说成仅格式。随后 formatter 选择 15 个 Rust 文件，实际改变 13 个；每份格式前后原字、SHA256 及精确工具身份在 [fmt 记录](fmt/RESULT.json)。所用 Rustfmt 1.9.0-stable 来自 Rust 1.96.0，参数为 --edition 2024、imports_granularity=Item,skip_children=true；真实 crate cwd 和配置 SHA 均保存。

| 执行 | 总 wall 秒 | child user CPU 秒 | child system CPU 秒 | Darwin child maxrss B |
|---|---:|---:|---:|---:|
| 首轮 normal gate | 420.719506 | 595.503037 | 80.271853 | 3,764,158,464 |
| 修后 normal gate | 46.433252 | 30.492939 | 8.330643 | 3,866,984,448 |
| scoped fix | 227.181032 | 307.618974 | 64.775753 | 1,894,629,376 |
| fmt | 0.670363 | 0.179138 | 0.189347 | 32,489,472 |

原始精度在各 RESULT。Nextest 仅测试部分分别 31.554/29.020 秒，不能与整个命令 wall 混淆；maxrss 是系统子进程高水位，不是分配量或进程树总和。使用独立 main target、nice 15、Cargo jobs=2、Rust 1.96、原工具路径和离线锁定依赖。新工作先读实际资源与清理记录，未恢复旧已退休 target，未第三次启动被取消的 ROG baseline。所有 warning 与原失败均保留。

## 7. 独立审阅与完整证据

独立报告均保留生成时原文、实际读源 pins 和各自明确的范围；它们是静态审阅，不重复计为功能执行。

| 独立材料 | 本包位置 | 对应范围 |
|---|---|---|
| 9C 最小路径设计 | reviews/INDEPENDENT_DESIGN_REVIEW_9C_20261221_ZH.md | 固定 anchor、明确授权、真实 readout 消费路径 |
| C1 协议与取消/Memory 修订审阅 | reviews/collection/runtime-owner-9c1-9c2-static-review-v1/ | 原协议、core-v1 缺口与 core-v2 关闭 |
| journal 协议前置审阅 | reviews/collection/joint_9c_protocol_review_v1/ | 文件对、witness 容量、恢复不变量 |
| C2 facade 静审 | reviews/hepta-readout-facade-static-review-d01ae8c518bc-v1.md | 真实 forward/readback、取消、Memory/时间边界 |
| C2 durable 静审 | reviews/durable/INDEPENDENT_9C2_DURABILITY_REVIEW_20261221_ZH.md | 五文件 v1 原字及实际持久原语 |
| root 修订与门槛核验 | reviews/hepta-9c12-root-review-d01ae8c518bc-v1.md | 实际 62 项日志、权威 exit 0、完整 repair diff |

[协议](PROTOCOL_9C1_9C2_V1.md)和[实现范围补充](IMPLEMENTATION_SCOPE_ADDENDUM_9C_V1.md)写于门槛前；其“待测”状态是当时事实，原件不覆盖。当前结果以本 README、实际 gates 和最终源码清单为准。

MANIFEST.json 列出每个包内文件的 bytes/SHA256，不列自身以避免循环；外部 receipt 再绑定 manifest 与 tar archive。包内不包含 build target、私有 Git index 或缓存。source-original-failed/、source-tested/、source-final/ 提供可逐字复核的候选及变更源，drafts/ 保留更早未经测试的原候选。它们不是多份独立重复实验。

## 8. 尚未由本片证明的目标

这里闭合的是两个明确的工程切片，不能据此声称用户完整 foundation-model 目标或所有 blocker 已闭合。

- 下一 C3 必须从真实 slot/current epoch 进入固定 g1 数值 solve，保留实际 g2 非 action 行与阈值，再产生明确 g3 身份。C1 的目标 descriptor/Prepared 不能单独变成 installed authority。
- 下一 C4 必须绑定完整新旧来源、原签名和实际 payload，通过真实 artifact owner 发布与冷恢复；B 侧不能重新 fit/sign/publish 来伪造恢复。
- 下一 C5 必须在真正持有并服务模型的注册 readout owner 上作明确授权、当前 CAS/noPending、持久采用及崩溃恢复。Selection 或 metadata token 不自行执行模型替换。
- 参数没有变化和没有新增行不同。后续不能因 action 参数相同丢掉新增的合法成员、累计矩或来源义务。
- 新 slot 的重开用例是同进程关闭/重开真实 owners；测试 Ledger 恢复会重建 fixture trust 签名。既有 separate_process_restore 通过只覆盖其原模型路径，不自动证明新的 slot 跨进程/Windows/Linux。
- 跨实际文件对 ticket、多完整未 ACK 尾的拒绝已有静态检查，尚未各自增加专门运行场景；不能将其列成新增 PASS。
- 双文件同时回滚、Memory 同路径历史替换、完整 Cell/CNS/多机状态同步、全网 PoUW 经济有效性、跨大模型蒸馏泛化和基础模型涌现不属于这组测试的证明结论。

这份交付没有新增模型训练实验，没有改变密码学算法，没有将未知取消归因于用户或维护系统。完整研究目标由后续独立切片继续推进。
