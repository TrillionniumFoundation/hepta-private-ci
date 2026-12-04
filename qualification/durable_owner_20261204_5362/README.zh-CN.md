# 原始训练尝试的持久化 owner：独立 raw profile 资格

## 本阶段结论

本阶段在已发布的 `d2b83c515900ec7f7b67701344ea7ef72f12cb6f` 上恢复并接通 **raw、单来源、action-only one-hot** 的原始训练尝试 owner。它把一次真实 `propose` 的结果、普通候选 artifact、原始请求与观察材料一起持久化，并保留实际模型更新 consumer-entry 闭包、独立 witness、冷启动未知状态和文件锁边界。

修复后的原始 Neuron 包资格是 **412 / 412 通过，0 skipped，显式 `--retries 0`**。这关闭的是这一数值持久化切片；不是实际外部 agent 轨迹的生产授权资格，也不是跨用户泛化、学得 Circuit、采用/FinalUse 或 PoUW 已完成的证明。

新增 owner 使用独立的 `cell-head-budgeted-raw-action-only-training-v1` profile、`HPTCTB01` 文件头和 `budgeted-raw` 摘要域。旧 B 原型的 journal、旧的无预算 owner envelope，以及新的 SourceSet / strict retention 不能被静默混用。既有 raw 数值 dataset 的编码保持不变；新增预算不改变现有数值 learner 的成本口径。

## 精确源码与运行身份

| 项目 | 身份或结果 |
| --- | --- |
| 发布父提交 | `d2b83c515900ec7f7b67701344ea7ef72f12cb6f` |
| 父完整 tree | `2511499ba2abab869ee9ed9f0f6fab753ebab407` |
| 原生格式基线 commit | `7290b3a2716bdae55b91829cfc047c80ed22c218`，其 tree 与上述父 tree 完全相等；这是本地格式工具基线，不冒称发布提交 |
| 初次失败的测试输入 tree | `cf884f9506c300693e3fed2a7fb0a50fd3202b2a` |
| 修复后通过完整测试的输入 tree | `cf25353521d84e2fde2af281c53e056650b0cd12` |
| scoped fix / final fmt 后的原生输入 tree | `38da1d602349c83efaa309f92140f62c6f6b09d5` |
| 原生完整 Git 清单 | 11,770 条 mode/type/blob 身份；同时逐字节 SHA-256 核对 18 个变化源码与 9 份冻结研究材料 |
| 最终完整 Git 清单 SHA-256 | `50aea94205923cebc855823b0e37dc827c1bf7e70045425a978f3e2ded0458ea` |
| 运行约束 | 独立 desktop 工作目录；CPUQuota=100%，MemoryMax=4G，TasksMax=128；构建 jobs=2、测试 threads=2；无 GPU |
| Cargo 与工具链 | 原 `Cargo.lock` 未改；`rustc 1.96.0 (ac68faa20 2026-05-25)`；使用仓库 `just test`、`just fix`、`just fmt` |

最终原生 tree 已用本地 Git 索引独立复算相等。后续增加的本资格说明、原始证据封装和独立审阅是文档/证据增量，不改变这 18 个源码的最终字节。最终提交/tree 身份由单独的发布清单绑定，避免在自身内容中写自引用提交号。

### 原始任务与真实成本

| 阶段 | 原始 job ID | 真实结果 |
| --- | --- | --- |
| prepare / 初始格式 | `1a243546f05-e37d-bef7` | exit 0；prepare 27.197261 秒，初始 fmt 1.253848 秒 |
| 初次原包测试 | `1a243550a19-e37d-bf09` | wrapper exit 1，测试 recipe exit 100；411 通过、1 失败、0 skipped；执行 50.404 秒，命令 114.555841 秒；失败项受原 nextest 配置重试一次，仍失败 |
| 首次修复版定向 wrapper | `1a243586455-e37d-bf73` | exit 1，发生在任何 fmt/test 前；输入守卫发现原子传输产生的两个 runtime 协调 sidecar；不是一次已经执行的测试 |
| 实际定向修复验证 | `1a2435a4612-e37d-bfa2` | exit 0；确切 1 项通过、411 项被筛除，`--retries 0`；执行 6.555 秒，命令 44.315298 秒 |
| 修复后完整原包 | `1a2435b1ef8-e37d-bfbc` | exit 0；412 通过、0 skipped，`--retries 0`；执行 35.982 秒，命令 37.338310 秒，子进程 CPU 13.942227 秒 |
| scoped fix / final fmt | `1a2435bf92f-e37d-bfd5` | exit 0；fix 40.587966 秒、子进程 CPU 37.582639 秒；fmt 0.744186 秒、子进程 CPU 0.645256 秒 |

这些时间按原始命令范围记录，包含缓存状态和运行环境的影响，不是训练算法加速比，也不是端到端系统成本。1 CPU / 4 GiB 是执行上界，不是测得的峰值占用。

最后的 Clippy 自动修改仅有 `cell_head_training_budget_tests.rs` 两处不再使用对象的复制：`exact.clone()` → `exact`、`original.clone()` → `original`。生产源码与通过 412 项测试时完全相同；遵守原 `AGENTS.md`，没有在 fix/fmt 后再跑测试。原日志仍保留两个非阻断 Clippy 提示，不冒称零警告。

## 实现与真正通过的边界

### 1. 原始材料从私有数值对象导出

`cell_head_update_observations.rs` 统一原有 canonical dataset 编码。learner 不再常驻一份完整 JSON；只在 owner preview 时，依据调用者给出的 binding/supervision 对现有私有原始 batch 做受限导出。

导出同时检查 action-only one-hot、`statistics.is_none()`、`source_retention.is_none()`、原监督与 parent 身份，并用固定旧 raw dataset 域重新计算完整字节长度和摘要。它不是“只比较一个 supervision 摘要”的宽松接口。moments、SourceSet 和 strict-source-retention 对象都不能借一个 raw 参数重新进入这个 owner。

冷材料解析器用于验证 journal 里保留事实的一致性；它不把用户提交的 JSON 变成一个可重新训练的私有 batch，也不发新的 live permit。

### 2. 一个 live permit 对应一个原始尝试

preview 只构建确定材料和 use digest，不写 admission，也不发 permit。admit 从原授权 owner 读取来源使用和模型更新授权，记录原始 admission；随后返回不可复制、不可冷反序列化的 live permit。

`run` 再读来源授权，然后进入强制实现的 `with_model_update`。**真实 `propose`、结果与 attempt 对比、completion 校验、冷 codec 回读及 completion 持久化都在同一个模型 owner consumer-entry 闭包内。** 没有用一个先读授权、随后无保护拟合的默认实现替代这个入口。

权限撤销或改变会消耗该 live permit而不拟合。冷状态继续保持 `AdmittedUnknown`；不能因为“恢复后没有成功结果”就自动补跑一次训练。`NoUpdate` 与实际 fitter/retention 拒绝同样保存原始结果，不伪装成成功候选，也不附不存在的 artifact。

### 3. 独立 witness 与文件恢复

journal 最多保留 admission 与 completion 两个帧。完整写入但调用方未收到确认的帧，可由冷恢复读回并协调 witness；这只是恢复已存在的事实，不授权再次执行。

恢复先核对已经确认的历史，再处理未确认尾部。已经确认的 completion 缺失、被回滚、被截断，不能通过“清理尾部”变成一个新的可训练状态。真正的子进程退出回归覆盖 admission 未知状态及 exact completed readback。

新增竞争测试让另一个子进程持有自己独立有效的 witness，连续两次竞争原 training 文件，从而直接检验 training 文件锁，而非只被同一 witness 锁挡住。失败的 constructor 不释放原持有者的锁。父测试同时验证子进程输出里确切的测试名称、`running 1 test` 和 `1 passed`，排除了 `--exact` 名字错误导致的零项假通过。

### 4. 独立材料与帧预算

`maximum_observation_bytes` 的允许范围是 1 到 1 MiB；`maximum_frame_payload_bytes` 是 1 到 8 MiB。这两者进入 owner identity、完整 use identity 和新 journal header 域。换预算后，旧 journal 不能在不同口径下冷打开。

受限 serializer 在要求增长前检查逻辑长度，分配后检查返回的 `Vec` capacity；完整 admission/completion 帧也有独立上界。原数值 learner 的 working-bytes 仍只描述它承诺的数值工作区。

这**不是总 RSS 预算**。allocator 瞬态、冷 JSON decoder 的暂态分配、`run`/状态对象中的多个有限材料副本、owner I/O、witness/文件系统缓存，以及 preview 之前由宿主保留的原始数据，都还需要宿主预算。本阶段去除了 learner 无条件常驻的材料副本，未把整个系统的内存成本伪装成一个局部计数。

大材料回归通过实际 encoder owner 创建 63 维、16 action、256 train + 256 retention 的合法批次；其 canonical 材料确实超过数值工作区 608,256 字节。测试仅做原始 preview，验证独立材料预算“恰好足够”成功、“少一个字节”拒绝，未给这个大批次伪造训练权限或执行额外拟合。

## 初次失败及修复原因

初次失败是原型 `FixtureAuthority` 把两个独立授权放在同一个持久化 policy 文件里，再把**整份文件**作为两者的授权摘要。修改模型更新 revision 时，来源授权摘要也跟着变化，实际首先触发 `AuthorizationChanged`；它没有走到测试声称验证的 `ModelUpdateDenied` 入口。

修复只涉及两个测试文件：授权摘要改为明确的 fixture domain、权限种类、共同 complete-use/history 和该项权限自己的 revision。policy 仍从原 fixture 文件读取，来源 witnessed history/frontier 检查保留。四个分支的错误期望没有放宽，并增加 source 分支读取次数 `(2,1)`、model 分支 `(2,2)` 的断言，保证确实到达对应入口。生产 `run` 未修改。

原子写入这些修复时，传输工具保留了两个受保护的协调 sidecar。第一次定向 wrapper 的全输入守卫因此在运行前拒绝。后续 runner 只显式记录这两个确切的 untracked runtime 路径，完整核对所有 tracked 变化和 27 个实际输入；不读取、不删除协调 sidecar，也没有全局忽略未知文件。该次 wrapper 失败与原始单项失败均保留在证据里。

## 测试范围与仍开放的系统问题

新模块在原 395 项基础上增加 17 个测试入口，合计 412。其中 `crash_child` 与 `contender_child` 是由父测试启动的子进程入口；在普通 suite 无对应参数时直接返回，不把它们额外计作两份独立故障场景证据。真正故障/竞争行为由父测试断言退出码、输出、锁和原始状态。

已验证的场景包含：原始候选与 artifact 冷读、真实 NoUpdate/retention/fitter 结果、两项权限分别拒绝、admit 后撤销/改变、错误原始 readback、数值请求预算冲突、preview 不写入、不绕过模型 consumer 入口、两个帧的丢失确认恢复、确认历史回滚拒绝、大材料/帧少一字节预算、旧格式/错误域/新来源集合 profile 拒绝、真实进程退出、独立 witness 下的文件锁竞争。

以下并没有被这 18 个 Neuron 文件关闭：

- 实际 Memory / 外部轨迹来源权限的生产 adapter。测试策略文件不是 AuthorityRegistry，也不是实际用户授权。
- **preview 已读取并导出私有观察，admit 才读取 source-use 授权。** 宿主必须事先具有覆盖原始读取、编码和 preview 的真实源许可；后读的一次授权不能追认先前的数据处理。
- 来源授权检查与模型 consumer-entry 不是跨 owner 的原子事务。真正的来源消费 fence、撤销竞争和异步 Memory 桥接仍需生产接线。
- 原始 B stronger adapter 的实际 `AuthorityLeaseVerifier.with_verified_use(token, closure)` 接线及其生产资格，由后续 Agentd 切片独立完成；不能引用这里的 fixture trait 通过来替代。
- SourceSet / strict per-source retention 的 durable 材料 profile 尚未实现。本 raw owner 对它们显式拒绝，既有数值 API 与逐来源 gate 保留原语义。
- 跨用户冻结 B 的新任务增益、长期旧能力保持、等预算 learned Circuit、真实采用与 FinalUse、可验证有用工作结算，没有由此次 journal 资格证明。

真实 source adapter 的路径与缺口见 [SOURCE_ADAPTER_PLAN.zh-CN.md](SOURCE_ADAPTER_PLAN.zh-CN.md)。逐来源保留约束下的可行性与路由推导见 `retention_feasibility/`；其中的数学复算不是 Rust 原生资格。

## 原始证据与复现

`native_receipt.json` 给出原始任务、源码 SHA、命令范围、真实失败和最终限定；`native_evidence_manifest.json` 绑定分片和每个归档成员。每片最多 256 KiB，保持原仓库 512,000 字节 blob gate，不修改 allowlist。

运行 `python qualification/durable_owner_20261204_5362/verify_native_evidence.py` 可重组并逐成员校验归档；加 `--extract-to <新目录>` 可在校验后提取。归档包含原始 stdout/stderr、任务 API 回执、完整 Git blob 清单、测试时/最终源码、初始输入重建材料、原型来源清单及精确 runner。

解包后执行 `python reconstruct_packet.py <含父提交的仓库> <新输出.json>`，可从已发布父提交的精确 31 个 blob 和本次原始 27 文件重建初始输入 JSON；SHA-256 必须等于 `07f1645b557df3b6d11c39c5cce9b88f34767fb4a75b0d13ee9b5957ad290d70`。本次也已复算其 gzip 字节等于原传输包；跨 zlib 版本以解压后的精确 JSON 为规范身份。

原包测试命令是 `just test -p codex-hepta-neuron --locked --offline --test-threads 2 --retries 0`。复现应使用独立完整源码树和明确的资源约束，避免把本轮的后验文档、更早的缓存资格或另一个 profile 混入当前源码身份。
