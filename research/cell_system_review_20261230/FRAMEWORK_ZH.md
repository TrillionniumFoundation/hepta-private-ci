# Hepta framework / cell / RSI 审计交接稿

审计日期：2026-12-30（America/New_York）。执行者：本轮 framework 审计子代理。本文记录源码观察、可落实缺口、两项代码增量及验证限制；不把设计、接口存在、测试源码存在、数学源审通过和产品实证混为一类。

## 0. 版本、覆盖范围与结论

- 生产代码审计基线：`f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc`。
- 共享工作区：`/workspace/scratch/fa4e20ba062a/hepta-private-ci`。初始清洁基线有 34,446 个 tracked files；本轮采用目录/文件清单、关键 crate 的源码与测试阅读、全 `codex-rs/**/*.rs` 符号调用扫描。**没有声称逐行读完 34,446 个文件。**
- 后续固定远端差异核对：`f6e3c952...` → `150d86734f323326bdee2cc64099614ad49a31c8`。GitHub 插件 compare 确认 ahead 15 commits、behind 0、32 个新增文件，全部属于本文第 10 节的两个 research 子树，没有生产 Rust、canonical startup 或 registry 文件变化。[D01]
- 最新追加固定差异：`150d867...` → `6d341283fb8c4eda5b147f77b4c8fb09c7e305ef`，41 commits / 231 个新增文件，详见第 10.5–10.8 节。新发布的动态 leased stem 与有限 belief 实测应准确计入研究进度；生产 Rust 未变化。[G01]
- 已知发布状态：主代理通报 plasticity 时钟修复及文档纠偏已发布为 `c3109d34425fb3356dfc8390369a04545c13ea68`；constructor 修复经过另一个独立审阅者复核。追加资源排查时，主代理通报 PR #8899 最新为 `3cb3ac62`、CI 当时仍在队列。提交/发布由主代理统一负责，本稿不代替其最终发布与 CI 记录。
- 本次新增只读核对没有 checkout/reset/commit/push，没有修改 repo 内容，也没有执行新 research 的 Python、AST、fixture、oracle、矩阵或模型任务。只把交接稿写到明确指定的仓库外路径。

**核心判断：现有框架有值得保留的 cell 状态、typed checkpoint、journal、parent fence、单一 task host、generation replacement 与独立授权基础；没有证据支持“生产系统已经以 cell 为单位完成自主生长、可靠切换和持续自我改进”，更没有实证支持“已完全超过现有 agent 范式”。下一步应接通已有 owner 边界，避免创建第二执行器或把签名/摘要 DTO 当实际效果。**

第 10 节分两段主线增量：第一段补足敏感性源实现与 CTMC 统计推导；最新一段还发布了已执行的动态 HCSN 研究 owner/HIA/恢复和有限 belief 资格。后者改变研究工程成熟度，但尚未改变生产接线与完整 RSI 判断；具体实测和边界分别保留。

## 1. 当前 cell 基础是真实代码，但角色标签不等于已完成的细胞能力

### 1.1 Kernel、checkpoint 与角色

`CellKernelV1` 和 `CellCheckpointV1` 使用 sealed trait。kernel 决定 checkpoint 类型；现有 canonical tick 编码独立于 checkpoint 布局，信号有 Q24 activation/prediction-error 投影。这有利于限制可重放的数值实现和保留类型不变量，也意味着不能把任意外部模型、动态代码或任意 state blob 直接宣布为合法新细胞核。[F01]

当前 `CellFamilyV1` 是 7 family，role 映射共 11 种，不能再把不同叙述层的名字相加成额外 enum。[F02]

| Family | 已有 role |
| --- | --- |
| Perception | Representation |
| Memory | MemoryRead |
| Prediction | Predictor |
| Control | Value、Decision、Planner、Router |
| Action | ActionProposal |
| Verification | Evaluator |
| Learning | Plasticity |
| Communication 的归属 | Communication 必须绑定一个具体 family；不是无 family 的通用 replay 类型 |

`CellRoleKernelV1<K>` 包装原 kernel，不替换其 checkpoint/校准语义。role seal 绑定 scope、objective、参数 bundle、owner/evaluator 分离和 metric profile；角色 evidence 与实际 committed decision、current witness 关联。这比只有 agent 名字或 prompt 分工更扎实，但仅有 enum 和 seal 并不能证明每个角色已经获得成熟的学习算法、自然任务优势或生产调度。[F02][F03]

### 1.2 Population 和现有执行主线

`CellPopulationRunV1` 保留定义集合、版本向量和一个 witnessed journal；其 step 复用已有 prepare → admission/inference.control → decision → commit 路径，支持 pending inference 恢复、journal 恢复、snapshot 和 witnessed checkpoint。staged/deferred 路径还检查 queue age、当前 snapshot 与 writable 状态，不是第二套无约束执行器。[F03][F04]

这些能力足以作为“有状态、可分化、可验证的基本计算单元”的工程底座。是否能成为 RSI 的基本单位，仍取决于第 7 节中的实际 host 接线、选择与采用闭环和实证。

## 2. 已完成的 exact native genesis / parent fence 必须准确计入

不能把“未接到 Agentd live ports”写成“没有 native migration”。本次继续审查确认以下真实接口已经存在。

### 2.1 精确 temporal genesis

`CellPopulationRunV1<W, TemporalTraceConfigV2>` 提供：

- `prepare_split_genesis`：从实际 owner 的当前 witnessed decision 准备 shadow；父分区仍可写。
- `open_with_split_genesis`：在原 journal 实现中一次安装完整 child table，随后使用正常 step/commit 路径。
- `reopen_with_split_genesis`：用原 source/target definitions、固定 genesis identity 和独立 witness 冷恢复。
- `split_genesis_receipt`：返回该迁移 observation；它不是正常 decision receipt，也不是 route/effect 权限。[F05][F06]

当前 exact path 是 **TemporalTraceConfigV2 专用**，child 数量范围为 2–64；每个 child 包含完整 partition 与坐标映射。不能把它外推为 HCSN、Sparse、所有 mixed kernel 的通用精确迁移，也不能把“一个 aggregate child process”与“多个逻辑 child cells”自动视作同一身份。[F07]

### 2.2 父分区 durable fence

`fence_split_genesis` 通过父 run 原有 witnessed journal 记录 fence；`parent_fence_receipt` 检查当前 witness 后读取原 fence。记录绑定 source scope、operation/request、source journal header、observed anchor、definition、frontier、writer epoch、revision、checkpoint 和 genesis identity。[F05][F08]

关键行为不是布尔“已停止”：

1. pending admission 不得被绕过；来源必须是当前已提交 state。
2. shadow 准备后 source 若推进，重新构造的 genesis 必须仍等于 `expected_genesis_digest`，否则冲突；不能把旧 shadow 当最新可切换状态。
3. 精确冷重试复用 retained fence 的历史 observed anchor，避免 sibling 推进共享 head 后重建另一个 genesis。
4. 其他 partition 可以继续工作，但共享 storage/witness 的故障边界仍存在。
5. fence observation 不证明 target ready，不发布 route，也不授予 effect 权限。[F08]

仓库已包含 fresh OS process 测试源码：`genesis_and_committed_child_recover_in_a_fresh_os_process`、`parent_fence_is_recovered_before_any_new_work_in_a_fresh_os_process`，以及 torn append、lost witness ACK、source supersession、replay/corruption 等故障测试。这里只确认源码存在及覆盖意图，本环境没有运行它们。[F09][F10]

## 3. 实际运行框架与 canonical startup

### 3.1 应保留的单一执行宿主

`RuntimeTasks` 是已有的 bounded task host，管理取消、join、drain、quarantine 与 retirement。`MAX_TASKS=128`，逻辑 identity/generation 保留，不因 timeout 或 forced abort 自动释放 replacement slot。versioned service replacement 要求精确 predecessor 和已确认 retirement。[F11][F12]

这里的 generation 是 **host-local 执行 fence**，源码明确不把它当 durable writer lease。跨进程恢复仍属于 Supervisor 和各 durable owners。不能以 task spawn 成功证明 child checkpoint 可恢复，也不能以 map 中存在 generation 代替 writer handoff。

`spawn_bound_optional_service` 确实可比较受信 composition 输入与 ABI，再调用同一 task host；它不是选择器、签名验证器、代码加载器或权限发行者。全 Rust 调用扫描只发现定义和两项 ABI 测试使用。生产 TaskFlow constructor 实际调用 `spawn_optional_service_generation`，不是 `spawn_bound_optional_service`。原 `RUNTIME_EXTENSIONS.md` 对该处接线有漂移，本轮已由主代理纠正。[F12][F13]

### 3.2 已接线与未接线应分开

canonical Agentd `runtime.rs` 已有实际 plasticity owner composition，并在已有 RuntimeTasks 中 spawn；shared-terminal owner 和 codex-app-server 也进入该主线。这些不是仅仅声明。[F14]

相反，`AgentdNeuronOwner` 的文档明确它不是 daemon startup activation。全 `codex-rs/**/*.rs` 搜索其名称，发现实现/export 和一个 `type_name` 测试，没有发现真实产品 construction/tick 调用；`CellPopulationRunV1` / `CellRoleKernelV1` 在 Agentd/runtime 源码中也未形成运行接线。`hepta-infer-worker-host` 有 population bridge，不应遗漏，但它没有自动完成 Agentd bootstrap。[F15][F16]

`state.rs::{submit_parameter_plasticity_v1, submit_topology_plasticity_v1}` 是 forwarding 入口；非测试代码中没有发现调用者，因此不能把 named producer 的存在称作自主 proposal 生成与采用闭环。[F17]

live-shell 当前生产 organ graph 只有 status ingress 与 status adapter 两个节点。它提供真实 CNS one-hop dispatch 和 generation replacement，不能与规划中的全部 organs 或 cell population serving graph 等同。[F18]

## 4. Live cell split 的实际边界

### 4.1 Agentd owner 是 orchestrator seam

`CellSplitExecutionOwnerV1` 有 locked ledger、不可变 plan、确定 operation key、pending intent、外部观察、原 receipt 留存、独立 anchor ACK、恢复与 live-ledger 校验。其顺序为 ArtifactCas → StateMigration → ShadowChild → IndependentSelection → FinalUseReady → SupervisorFence → CnsRouteCutover。[F19]

plan 分别绑定逻辑 cell ID、artifact lineage ID、selected candidate ID、storage namespace、scope/objective、baseline/dataset/future window、代际、migration、selection 和 FinalUse。`verify_selected_candidate` 消费独立 verified selection token 作精确绑定检查，自己不产生选择或执行权限。[F19]

全 Rust 搜索 `CellSplitExecutionPortsV1` 的实现，仍只有 `cell_split_owner_tests.rs` 中的 `MockOwners`。没有真实 live ports adapter 安装进 canonical Agentd startup。`CELL_SPLIT_OWNER.md` 本身准确列出尚需接线的 owners，不应把测试桩的“七步完成”作为产品 split 证据。[F20]

### 4.2 现成 owners 与还缺的连接

| 环节 | 现有可复用生产接口 | 剩余缺口 |
| --- | --- | --- |
| Artifact CAS | `LearningArtifactOwnerService::publish`、`acknowledged_publication_receipt`、`current_registry_view`、`revalidate_current_registry_view` | split adapter 必须核 storage binding、真实 bytes、artifact lineage、generation 和 authenticated CURRENT；公开 receipt DTO 不能替代 signed current evidence |
| Native state | 第 2 节 exact temporal genesis / parent fence | 将完整 source/child definitions、genesis identity、clock domain 与 immutable live plan 精确绑定 |
| Child launch/health | `SupervisordClient::{snapshot,start,drain,stop,...}` 与真实 Unix process health | 将 cell logical identity、process identity、spawn/runtime generation、recovered checkpoint/witness 组成具体 readiness observation |
| Writer handoff | `DurableWriterHandoffJournalV1::{create,recover_at_least,advance}` | journal 只记录已观察效果；不能自己证明实际 writer 已 fence、状态已迁移或 route 已发布 |
| 模块拓扑 | `RuntimeModuleSupervisorV1::finalize_topology_candidate` | 私有 registry 上的 staged 原子更新不等于 cell serving route 的外部 effect；需要实际 route owner 接线 |
| 当前 CNS | `HeptaRuntime` / `RuntimeOrgans` / `CnsOrganHostV1` | 当前是同进程只读 host 替换，未提供跨进程按 split operation key 读取 durable route CAS 结果的完整协议 |
| 独立 observer | `CellSplitRecoveryObserverV1`、原 owner witness primitives | 需要独立 authenticated rollback domain；不能从待恢复 journal 自己推导“外部”anchor |

来源：[F21][F22][F23][F24][F25]。

### 4.3 不应误判的两类迁移

`hepta-runtime/src/cell_split.rs` 提供 candidate-only 多 child 状态迁移 owner；`CellSplitMigrationOwnerV1` 实现已有 `OrganStateMigrationV1` seam。它的 snapshot/prepare/commit/journal CAS 是实质能力，但模块明确不承诺 real process launch、production routing 或另一个有效 writer。Agentd singular plan 与 native 多 child table 的映射需要明确绑定，不应靠 ID 命名或字符串相等推断。[F26]

`RuntimeModuleSupervisorV1` / `DurableWriterHandoffJournalV1` 的非测试使用搜索主要落在自身定义和 export，未发现它们为 canonical Agentd cell split 执行 live effects。Supervisor 的真实进程 lifecycle 本身已存在；“进程 supervisor 存在”和“cell split production composer 存在”是不同事实。[F22][F23][F24]

## 5. Adopt、rollback、readiness 与失败重入

正常 topology apply 的实际顺序是：锁定当前 host → 重验 governed proposal/handoff/generation/graph identity → FinalUse claim → `with_verified_use` → existing host migration/replacement → 成功后更新 cached route。恢复使用不同的 recovery destination，并保持 forward generation transition。[F25][F27]

这支持以下工程判断：

- rollback 不能等同于把 generation 倒回；应以新的受验 generation 恢复前代语义。
- authority 的 nonce 一旦 claim 已经持久化消费；不能把失败简单当“未发生”。[F28]
- cutover 成功但 ACK 丢失时，必须查询 route owner 的提交历史和 FinalUse consumption history；原 grant 此时本来就应已消费。
- `observe=Missing` 必须来自权威 owner；timeout、stale replica、未知 commit outcome 不得返回 Missing 并盲重放。
- parent 已被 durable fence、但 child 或 cutover 未完成时，不能因方便就自动解 fence；应进入明确 recovery 状态。
- `RuntimeOrgans::ensure_ready` 主要表达构造期结果，不能把它扩展解读为所有未来 cell/process/state 的 readiness 证明。[F19][F25]

## 6. 本轮修复及明确撤回的疑点

### 6.1 已发布的 plasticity 异步时钟修复

原异步 command 携带调用方 `now`，排队后仍用旧值做 admission。修复保持 public handle 参数兼容，production `run` 委托私有 `run_with_clock`，在 dequeue 后采样实际 `now_ms`；测试 helper 可注入 clock。clock 失败在调用任一 durable writer 之前结束 owner。

新测试同时排队 parameter/topology，推进 clock 50 → 91 后才启动 owner，检查具体过期错误，以及 registry、anchor、ledger 字节不变；clock failure 检查 channel 关闭和持久状态不变。没有修改 expiry、authority 或 policy 规则。主代理通报该增量和文档纠偏已发布为 `c3109d34425fb3356dfc8390369a04545c13ea68`。[P01]

本子代理实际执行过 scoped `just test` 和 `just fmt`，分别因 cargo/rustfmt 缺失未完成。测试源码存在，不等于本环境已运行通过。

### 6.2 Constructor lifecycle preflight 修复

本次新增 3 文件，共 133 行：生产 `topology_execution.rs` 16 行、`organs_tests.rs` 模块声明 3 行、新 `topology_successor_readiness_tests.rs` 114 行。[P02][P03][P04]

原 `RuntimeTopologySuccessorV1::new` 只检 generation 和 route，接受已经 Ready/Stopped/Quarantined 的 host；但 apply 和 recover 后续都无条件调用 `candidate.start_all`，而该函数只允许全 Registered。此前会在必失败输入上先消费 FinalUse、再 snapshot/rollback。[F27][F28][F29]

修复在 constructor 拒绝任何非 Registered slot，复用 `Runtime(CnsHierarchyError::Runtime(InvalidStartState { organ, state }))`，保留具体原因，不新增错误 enum、不改权限。全部 5 个既有 `new` 调用均在 `organs_tests.rs`，来自 fresh `build_host_generation`；恢复 generation 3 也使用 fresh host，因此没有发现合法 Ready 幂等重入被破坏。

新测试直接复用实际 `build_host_generation` / `StatusOrgan`，检查 Registered 构造不提前启动、正常 start 后可真实 dispatch、Ready/Stopped 拒绝，以及非法 payload 造成真实 HandleFailed/Quarantined 后拒绝。没有 MockOwner 或替代执行器。

| 实际检查 | 结果 |
| --- | --- |
| tracked diff 及新文件 `git diff --no-index --check` | 无空白错误 |
| `just test -p codex-hepta-runtime --lib -E 'test(topology_successor)'` | 已执行；Cargo metadata 阶段 `FileNotFoundError: cargo` |
| `just fmt` | 已执行；`rustfmt` 不存在 |
| Rust 编译/测试完成/格式化完成 | 未完成，不能记通过 |
| 提交、push、branch ref | 本子代理未执行；由主代理负责 |

工具链检查仅查询 PATH 和已知 runtime/cargo 目录，没有下载工具链或启动长作业。`just` 在 `/home/agent/.local/bin/just`；cargo/rustc/rustfmt/rustup 未找到。主代理另有 PR/CI 工作，本文不推断其尚未提供的最终结果。

### 6.3 未做的 speculative 隔离修改

最初检查到：candidate start 失败且 cleanup 失败时，rollback 成功会保留健康 predecessor；migrate 失败路径则同时考虑 cleanup failure。

进一步核对后撤回修改，因为 `TrustedReadOnlyOrganV1` 明确禁止 I/O、capability、spawn 和外部 effect，candidate start 失败发生在 migrate 之前；实际 migration snapshot 只进入 Prepared，writer fence 仍是 predecessor。仅凭只读 candidate cleanup 失败，不能证明出现第二权威写者。没有为机械统一分支而隔离健康前代。[F26][F29]

### 6.4 执行资源的只读阻塞核对（本轮追加）

主代理同轮观察到 desktop 的 host health 为 authenticated / reachable / healthy（424.8 ms），effective flags 允许执行；但实际 `h_process_start` 仍返回 `HIA_OWNER_UNAVAILABLE: job start index unavailable; no new launch`。这说明主机可达不等于作业启动 owner 可用。以下是本子代理继续执行的支持接口观察，未改权限、未换新 key 重启，也未借 shell/PTY 绕过 owner：

| 实际请求 | 本轮返回 | 可以成立的结论 |
|---|---|---|
| `h_host_list({})` | MCP `-32603: MCP request timed out` | 没有取得当前 host inventory；不能据此断言未配置主机 |
| `h_process_list_page({host:"desktop",limit:32})` | MCP `-32603: MCP request timed out` | 没有取得 job id 或 next cursor；不能断言不存在作业 |
| `h_process_status({host:"rog",job_id:"1a2c0c6c1f9-49c7-1347b"})` | MCP `-32603: Internal error` | 对真实历史 Rust 作业的当前状态读回失败 |
| `h_view({path:"ssh://desktop",max_depth:1})` | `INVALID_ARGUMENT: remote file access requires an absolute target path` | 工具实际拒绝 home shorthand；没有建立远端 cwd 或目录事实 |

上述 ROG job id 来自 `research/cell_system_review_20261229/temporal_v2/VALIDATION.md`：历史命令是 `just test -p codex-hepta-neuron --locked --retries 0`，361 passed / 0 skipped。但它对应另一份已冻结的旧源码，不覆盖本轮 plasticity 或 topology_successor 修复。本轮两个 Rust 验证仍是“未能执行完成”，不以历史成功代替。

已有云入口不是推测：`natural_inputs/content_ndu_gradient_v1/routing/provider_observation/{colab,kaggle}.invocation.json` 记录了 `/home/qian-qi/.local/bin/hepta-compute evaluate --provider colab|kaggle --accelerator cpu --timeout 600 --json`。这两份是既有调用参数，不是本轮已经重新执行的 readiness。历史 `continuation_7ecbb/cloud_graph` 回执在 2026-12-29 UTC 记录 Colab qiqian/sunfo 的 `NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY`、Kaggle 三账号 `HTTP_ERROR`，并明确实验实际在 ROG 执行；另一个 temporal_v2 回执确有较早 Colab 成功，但属于独立数值资格，不是 Rust 编译。当前不能由这些旧记录推出云已不可用或当前已可分配。

**精确阻塞：**本地缺少 Rust toolchain，当前支持的远端启动 owner 不可用，inventory/status 读接口又未给出可恢复的当前验证作业。接下来应恢复同一支持的 HIA owner / retained-job index 或等待当前 PR 对应源码的权威 CI；无需扩建第二执行通道，也没有理由重跑旧科学任务。


## 7. 关键 blocker 与闭合标准

优先级是本审计的工程建议，不是仓库已经正式采纳的 issue 状态。

| ID | 真实缺口 | 最小闭合条件 |
| --- | --- | --- |
| B01 | Agentd 的 neuron/population ownership 未 bootstrap | canonical config 与 named composition 持有真正 journal/witness/inference-control owner；实际运行 tick/step，并有重启测试 |
| B02 | live `CellSplitExecutionPortsV1` adapter 缺失 | 七步分别调用现有真实 owners；真实 receipt/readback；不能用 MockOwners 或新执行器代替 |
| B03 | target readiness 未绑定恢复结果 | 对当前 process/generation、native genesis/checkpoint、clock domain、witness 做实测绑定；死进程与 stale receipt 拒绝 |
| B04 | durable serving-route CAS / lost-ACK readback 未接线 | exact predecessor + operation key + FinalUse effect boundary，重启后能权威查询已提交结果且不重放 |
| B05 | 独立 ledger observer 部署未完成 | 外部 authenticated monotone anchor；同目录另一个文件名不能自动证明独立 rollback domain |
| B06 | singular plan 与完整 native child set 尚未桥接 | 原 source/children definitions 和 canonical migration manifest 进入不可变绑定；不能隐式推断 ID 或遗漏 child |
| B07 | 自主学习 proposal → 独立评估 → 采用未形成生产闭环 | named producer 实际提出有限候选，独立 future-window/no-change control，canary、FinalUse、forward rollback 与账本相接 |
| B08 | kernel/role 的科学能力与通用迁移范围尚未证明 | 每个 kernel 的 typed checkpoint、codec、数值稳定性、状态迁移有对应证明/实验；temporal exact path 不自动泛化 |
| B09 | “超过现有 agent / RSI” 缺乏匹配成本的实证 | 预注册 held-out 任务、同资源预算、失败/回滚/总费用、多个改进周期的真实收益与退化结果均留存 |
| B10 | 本轮 Rust 验证未实际完成 | 有工具链的 CI/目标机执行 scoped tests、fmt、真实 owner crash injection；单有源码测试名不能闭合 |

另有 canonical module registry 的 52/53 漂移：主代理确认保留该事实，不依据 crate 名字臆造 `hepta-compiled-use` 的 owner/domain/module 绑定。此项是 source-of-truth/归属审议问题，不能通过随便补 registry 行来宣称架构闭合。`RuntimeModuleCatalogV1` 实际读取 `docs/modules/MODULES.json`；catalog row 身份本来就不是 executable provenance。[F30]

## 8. 最小连贯架构边界

当前不建议整体推倒重写。建议保留四层边界：

1. **数值 kernel 与 checkpoint**：sealed、typed、可重放；每种 native state layout 有自己的编解码、范围和稳定性证明。
2. **Cell population / state owner**：原 journal、scope、epoch、frontier、pending inference 与 checkpoint/witness；精确 genesis/fence 继续走这条路径。
3. **Organ / runtime lifecycle**：已有 RuntimeTasks、Supervisor、generation、drain、retirement 与实际 route owner；不要为细胞再建一套调度宿主。
4. **演化控制与采用**：proposal、独立 evaluator/observer/selector、canary、FinalUse、durable publish、forward rollback；research 输出本身不直接拥有这些权限。

这允许以现有 7 family/11 roles 做分化研究，不要求先增加更多 enum。所谓“干细胞”应先被定义成具有明确状态、资源预算、可重放执行和受验分化协议的计算单元；某个尚未充分验证的数值核不能仅因生物比喻被指定为永久唯一干细胞。

本稿只给框架结论；最新神经科学与具体 HCSN/各 family 研究由本轮其他审计工作提供，不在这里重复或冒充已经验证的产品能力。

## 9. 下一轮真实集成验证设计

建议在 live adapter 有实现后创建 `hepta-agentd/tests/cell_split_live_owner_recovery.rs`，复用已有 `supervisord_product_e2e.rs` 的真实 daemon/Agentd 进程方式，native state 使用现有 journals。该新测试目标当前尚不存在，下面是可执行的设计，不是已通过记录。

| 场景 | 必须观察的结果 |
| --- | --- |
| 正常 split | 全部 child genesis 一次落地；父 journal fence；真实 route 只切一次；独立 observer 认可 exact terminal head |
| shadow 后 source 推进 | 旧 expected genesis 拒绝；route 不变；不允许旧 checkpoint promotion |
| pending parent inference | native fence 拒绝；进程 healthy 不替代 quiescence |
| 第二 child 非法/失败 | 不发布部分 child-ready 集合；保留实际 journal/witness bytes 和原 route |
| child ready 后退出 | effect boundary 重读 readiness 失败；历史 receipt 不证明当前存活 |
| Supervisor epoch/generation 变化 | stale fence 拒绝；旧进程 readiness 不可转用 |
| FinalUse 在步骤 5 与 7 之间失效 | 不执行 route CAS；已 fence 的 parent 保持明确恢复状态，不自动解 fence |
| CAS 已生效但 ACK 丢失后重启 | 按同一 operation key 权威 readback；不重复迁移、launch、claim 或 route mutation |
| ledger/observer 被回滚或损坏 | 保留证据并拒绝恢复；不从损坏 journal 重建“外部”witness |
| fresh OS process 冷恢复 | parent fence 仍挡新写；child 和 route 从真实 owners 的持久状态重建 |

现有 scoped 验证入口：

```bash
cd codex-rs
just test -p codex-hepta-runtime --lib -E 'test(topology_successor)'
just test -p codex-hepta-neuron --lib -E 'test(cell_temporal_split) | test(cell_parent_fence)'
just test -p codex-hepta-agentd --test supervisord_product_e2e
```

第一条已尝试并被缺少 Cargo 阻塞；后两条只列为已有测试的下一步入口。本轮没有为了模拟 40 小时工作而启动长空转实验。

## 10. 固定 main delta：15 commits / 32 新文件

### 10.1 读取范围和版本

只读 GitHub 插件按固定 `150d86734f323326bdee2cc64099614ad49a31c8` 取文件，compare 基线固定为 `f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc`。32 文件全部新增，分布在：

- `research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/`，含保留的 V1 history、V2 source/freeze/locations/review、源实现与 qualification reference。
- `research/ndu_portfolio_continuation_20261229/theory_drafts_v1/exact_semigroup_rare_moments_v1/`，含推导正文、manifest 和独立 math review。[D01]

本次读了 12 个主要文本文件：API/scope、method/bounds、qualification plan、author V2 revision、joint root review、source candidate/freeze、core/work 源、exact-semigroup 正文/manifest/root review。没有重新读 history/v1 的全部副本，也没有取大数据或执行 Python。下文对 review 的 PASS 采用“仓库记录的源审结论”措辞，不伪装成本轮运行通过。

### 10.2 Joint mass sensitivity：实质增量和严格模型域

包的核心是 `directional_moments(JointDirection, deadline_ns, operation_limit)`：在一个已声明动作的有限联合核中，由合法方向 `(b,K,db,dK)` 计算分支质量及一、二阶原矩、方差的一阶单侧方向。其 critic 固定为 `v_y(p)=p^T C_y p`，代码用 `(C+C^T)p`，并未信任调用者填写的 gradient。[D02][D03][D04]

范围如下：

- N、Y 均在 1..4；M=4；联合核 K，不将重复模态当独立似然相乘。
- b/K 规范化；方向切向和为零；给出 0<tau<=1，并验证整个右侧仿射路径的端点合法性。
- C 在本方向固定，系数在 [-4,0]；不含 dC，也不是一般神经 critic 的梯度验证。
- 精确 Fraction，输入分子/分母上限 64 bits，已约分中间结果上限 524288 bits；受信单线程 API，不是任意不受信 wire 解码器。
- 正质量分支不做 epsilon 截零；零质量的一阶 support birth 与零一阶质量分开；后者不排除二阶新生。
- 未包含 NDU 逆函数、风险平方根、clip/动作切换完整导数、优化更新或 HCSN 训练接线。[D02][D03]

V2 的作者修订仅 3 行，将位宽门中的 `abs(integer).bit_length()` 改成直接 `integer.bit_length()`，避免拒绝超长负整数前先构造 abs 副本。输入 Fraction 的调用前构造费用、primitive 内不可抢占、外层监督/最终输出耗时仍不属于已闭合能力。[D05][D06]

资格计划为 8 正例 + 18 拒绝例，26 candidate calls + 8 独立 polynomial-reference calls。2321 attempts、2569 reference arithmetic steps、R17 在 attempt 1501 拒绝均为**纸面预期**，不是执行结果；attempts 不是 CPU/MAC/FLOP、native W 或真实费用。[D07]

最新独立 review 记录 `PASS_SOURCE_IMPLEMENTATION_AND_MATH_WITH_SCOPE`，required revisions 为空；同时明确 AST/import/candidate/oracle/fixture/model/science 执行全部为 0，真正 runner/RUN/transport 尚待准备。原 source freeze 的 PENDING/SOURCE_ONLY 字段是较早作者阶段记录；后续 root source-review 并未把它变成实测资格。[D08][D09]

**对本轮结论的影响：**可作为 LEARN/VERIFY 在有限联合模型上的精确方向核和 oracle 基础；不能证明真实 encoder/HCSN 输出确为 b/K/db/dK，不能证明自然校准、全成本、实际更新收益或执行权限。输出 `DENY_ALL` 字符串只是范围标记，不是 owner capability。

### 10.3 Exact semigroup rare moments：统计推导适用域

新正文以真实有限 CTMC 的末状态样本 `X_Delta ~ exp(Delta Q^u)(x,·)` 替换旧 Euler 行的稀有变化统计步骤。固定完整源状态 x、整个区间的合法 mode u、时间不变 Q、已知离开率上界 q_*，于是末状态变化概率不超过首次离开概率 `1-exp(-q_x Delta)`，再由此控制中心化继续值的两矩方差。多跳后返回 x 不被误当作没有跳转。[D10]

在每个事先声明条目有固定 n 个正确条件 IID 联合末状态副本、继续值对更晚阶段信息可测、总条目数 J 冻结的前提下，正文用 Bernstein 与 8J 尾并集得到半径 `a_Delta`，再传播到**相同精确半群离散任务**的 policy-value/optimal-value 误差。条件包括共同 clock、完整 feasible mode/后继/终端、确定费用和共同盒域；并假定 rho>lambda>=0、beta>=0、beta M<=1。[D10]

正文给出 `n Delta / log(8J/alpha) -> infinity` 的充分统计缩放；它不是最优下界，也不是已经测得的数据效率。固定 alpha 只给逐网格概率事件，不能自动推出依概率收敛或跨全部网格的保证。[D10]

最容易被错误外推的三个限制被正文明确保留：

1. 未分层的隐藏初始 belief 即使 Q=0，也可保留 O(1) 方差；固定 x 的稀有界不能直接套到 belief 混合。
2. 不跳转时仍有随机 emission，或对稀有观察条件化再归一化，可能消除稀有因子；不能把该半径当每条 posterior history 的误差半径。
3. 末状态回到 x 不能推出零事件、零路径费用；端点样本不提供全部 trajectory cost，未知费用不得填零。[D10]

独立 review 记录 `PASS_SOURCE_MATH_WITH_SCOPE`，15 项限定检查、无 required revisions；sampling、matrix/probability evaluation、Python/模型/science 都为 0。没有执行入口、采样器或数值实现。natural IID、真实 Q、物理成本、encoder/control sufficiency 仍未建立。[D11][D12]

**对本轮结论的影响：**这是特定完整模型下的条件统计方法进展，可能指导未来 VERIFY/CTRL 的验收预算；不证明自然语料满足条件 IID，不证明 HCSN 或真实 agent 具有该 Q，也不改变 B01–B10 的 production/RSI 闭合状态。

### 10.4 第一段差异结论（截至 150d867）

新增研究应记为“有条件的理论/源实现进展”，不是新生产能力或新实验胜利。compare 没有生产源码变化；两项最新 review 明示实际执行计数为 0。因此无需撤回本轮“已有基础、缺少真实 owner 接线与连续改进实证”的框架判断；应更新研究成熟度记录，并继续保留模型域、实验空缺与费用 unknown。

### 10.5 第二段固定 main delta：150d867 → 6d341283

GitHub compare 固定 base 为 `150d86734f323326bdee2cc64099614ad49a31c8`，head 为 `6d341283fb8c4eda5b147f77b4c8fb09c7e305ef`：ahead 41 commits、behind 0、231 文件全部 added。205 份位于 `research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1/`，26 份位于 `tools/hcsn/leased_stem_20261230/`。没有 `codex-rs/` 文件变化，也没有 `tools/hcsn/streaming_theta_20261230/` 变化，与本轮 8 份 Rust 文件无路径重叠。[G01]

完整 compare structured JSON 保存在 `/workspace/scratch/fa4e20ba062a/main_delta_150_6d.json`，231 个实际路径逐行保存在 `main_delta_150_6d.paths`。本子代理固定 ref 取回并阅读新增范围内的关键源码与结果；25 份原文保存在 `main_delta_6d_readback/`，两个 READBACK manifest 给出 blob 与远端 URL，25 份本地字节的 Git blob identity 均与返回值一致。没有重跑旧实验、加载 NPZ 执行模型或修改仓库。原始 NPZ 本次未下载/重新验算；其大小、摘要和冷消费者结果依据固定版本的原回执。

### 10.6 Leased stem：必须计入的真实研究工程增量

新增目录已经超出接口草稿：它提供实际两层、宽 64、32 维数值输入/28 维输出的动态消费者、37,380 个 F32 参数和 30 个 F64 记忆参数；保存的 NPZ 记录为 156,746 字节。核心包含 b/ready、四组 15 模 theta 记忆和显式回执槽。现有 direct stem、theta memory 和受保护读出求解器被复用，参数由确定性构造/人工规则赋值，不是本轮训练所得。这个进度应当更新，不能继续称为“只有静态头或没有动态持久模型”。[G02][G03][G09]

| 机制 | 新源码的实际接线 | 实证及边界 |
|---|---|---|
| 完整状态和身份 | `model.py:89–127,149–173` 将核心参数、记忆谱、配置、encoder、backend、runtime 指纹及 exact-receipt 标志绑定 core_id；读出和输出契约进入 model identity | b、ready、theta、cursor、physical_time、receipt 与 receipt_cursor 全量保存/校验；不是只保存投影 |
| 事件事务、去重 | `owner.py:47–87,158–184` 使用 SQLite WAL/FULL、BEGIN IMMEDIATE；同事务写入输入、输出、完整新状态 | 同序号相同请求返回原输出；不同请求拒绝；源测试与已发布日志包含事务中断、状态不变及冲突输入 |
| 采纳与旧租约 | `owner.py:186–207` 检查 expected epoch 和 candidate.parent，调用可信 evaluator 后才发布；session 记录固定 model/epoch | 已有 episode 保留旧版，新 episode 消费活动版；两独立 SQLite 连接的竞争采纳只有一个胜者，但该竞争测试是两个线程，不应称为跨主机共识 |
| 续接、迁移、分裂 | `owner.py:209–271` 同 core 才复用状态；变 core 时重放完整保留输入及祖先前缀；divide 克隆父 episode 实际租用的完整 frontier | 重放不重复外部动作；缺失、损坏、连续性错误撤销事务。研究角色是字符串/数值读出，尚未接上生产 sealed role/authority |
| 回滚与撤销 | `owner.py:273–296` 回滚活动版本影响新租约；revoke 在下一次模型读取时阻断旧租约 | 两者语义区分成立；不是回滚所有旧 episode，也没有跨进程工具执行 fencing |
| 真 HIA 状态算术 | `hia_kernel.py:68–107,139–187` 验证固定 compiler/reference，直接生成机器码共享库，ctypes 调两个 u64/binary64 导出；`model.py:187–229` 的 b/a 和 theta 仿射更新实际进入核 | 属于状态算术原生化；系数、exp、矩阵投影、读出、exact 规则与 SQLite 事务仍在 Python/NumPy，非 whole-model HIA |
| 跨进程崩溃与消费 | `qualify.py:32–120,143–200` 启动新的 Python 进程，收到未提交 INSERT 标记后 kill/wait，再新进程恢复；另开 NPZ 消费进程 | 原回执记录 -9、4 会话、64 次续接与连续执行完全一致；NPZ 冷进程消费使用新的 in-memory Owner，文件数据库冷恢复由独立 crash 实验覆盖 |

以上来源为固定原文及已发布回执，不声称本子代理刚重新执行。[G04][G15][G16] 具体结果包括：

- `PROFILE_REVIEW.json` 与两份 log 记录 20 项 owner/migration、4 项 profile 测试通过；本子代理核对了实际日志和已取回 model/owner/test_owner/test_migration 的 SHA256，与该 review 对应。格式门仍明确失败：当时部分快照没有 codex-rs 目录，不能将该条算作 fmt 通过。[G07]
- `HIA_KERNEL_QUALIFICATION.json` 记录 41,248 次正常原生调用、16 个直接原生 NaN/Inf abort 控制、6 个 host-side 拒绝；本子代理核对 hia_kernel.py 与测试源码 SHA256。512 个 Fraction 舍入检查使用既有硬件对照输出，不是额外 1,024 次 native 调用，不能重复累计。[G05][G06]
- `JOINT_RESULTS.json` 单独记录 24 步、316 个连续状态标量、9,024 次原生调用的逐位 NumPy 对照，另有上述 cold crash / artifact consumer。共享投影和门值数学仍属于同一宿主实现，逐位相同不能当成整个算法的独立数值正确性证明。[G09]
- 独立数值记录包括 1,972 组系数域、165 组 100 位矩阵指数、630 组 RK4 对照。它们支持有限所测域；同驱动单元收缩、F64 近似、整网反馈稳定仍应分别论证。[G03][G08]

**能力收益的真实来源。** 初始留出 120 例为 63→110→120，新种子确认 180 例为 76→106→180，分别对应解析父版、手改阈值、exact receipt 修订。最终 ACT 的四行在 `task.py:50–61` 被清空后仅指向 receipt、missingness、常数；`model.py:230–234` 由输入坐标 0 的 -1/0/+1 人工回执直接更新该槽。连续 HCSN 虽完整执行，但最终动作不依赖它；独立有限状态机基线所有案例均正确。首四组参与修订，新种子确认仍是同一任务家族。故这是已知回执合同内的记忆修复/版本与状态管理证据，不是连续 HCSN 的因果能力增益、自然感知、跨任务泛化或自主 RSI。[G02][G09][G10]

**与既有 Rust owner 的边界。** 此处 lease 是 episode 对某模型/epoch 的锁版；并无 expiry/renewal、生产工具权限、独立 Outcome attestation、CellSplitExecutionPorts live adapter 或 durable route CAS 接线。adopt 接受同进程可信 Evaluation callback，数据库摘要不能检测整库回滚；split 在研究数据库中分出可继续并行运行的数值 episode，不等价于生产分区父写者 fence。新增包因此不能闭合第 7 节 B01–B10 中的生产 owner/路由/独立评价项，也不替代已经完成的 TemporalTrace exact genesis/parent fence。

**最小接入方向应相应收窄。** 复用这个已执行的状态合同和 HIA 算术，给现有 kernel/worker-host 明确定版的 core/model/state schema 与输入输出适配；保留 Rust journal、genesis/fence、FinalUse、同一 RuntimeTasks host 和 canonical authority。把 head-only 兼容、core 变化完整重放、未提交事件崩溃、祖先历史缺失、回退下一新租约等案例迁入真实生产路径，并绑定独立 readiness/route/Outcome。不要把研究 SQLite Owner 提升成第二套生产授权注册表。下一项能力实验要让连续状态对未见组合任务有可测因果作用，同时对照冻结/删除连续状态、精确状态机和键值基线；这与本轮数值实现优化是互补的验证问题。

### 10.7 Exact finite belief 28：新发布的真实执行证据

205 份新文件记录一次已经完成的有限合成联合模型资格，不是上一段 joint-mass sensitivity 的 8+18 源计划。固定源码仍引用基线 f6e3c952 下的 43 份 source_drafts；新增的是本地执行、输出、运输记录和独立读回。[G11]

原 QUALIFICATION 的 `passed=true`，28 次 update = 8 个功能案例 + 20 个预期拒绝，8 个独立整数参考，5,463 项资格检查。TERMINAL_GATE 明确还需退出零和后续留存检查，不能单取其 passed；本轮同时读取了宿主权威 EXEC_TOOL_STATUS（session 33543，exit 0、一次提交/零自动重试）和 ROOT_ACTUAL_READBACK（PASS_EXACT_FINITE_SYNTHETIC_BELIEF28、owned-tree ECHILD、128 份原件/1,756,440 B、43 科学源与 10 运输源身份一致）。这足以将该有限资格的已发布状态更新为“有实际执行与独立读回”，但不表示本子代理重新完整校验了 128 原件。[G12][G13][G14]

范围仍为 `EXACT_FINITE_SYNTHETIC_JOINT_MODEL_ONLY`：model_calls/native_calls/numerical_root_calls/weight_updates 都为 0，actual_encoder_connected 与 critic_evaluated 为 false；calibration_coverage、natural_kernel_error、learned_prior_error、integer_limb_work、physical_cost 仍为 null。聚合 cgroup 内存也未验证。这个新实测不能关闭自然联合模型、真实学习成本、encoder/critic、模型提升或 production RSI 接线缺口。

### 10.8 更新后的框架判断

截至固定 head 6d341283，应表述为“有运行过的动态 HCSN 研究 stem、持久 episode owner、原生状态算术、精确回执修复、跨进程恢复，以及有限合成 belief 资格”；不能再笼统归为全是 source-only。与此同时，新目录没有改动生产 Rust 主线，没有形成生产 live split / readiness / route / independent Outcome 闭环，也没有使连续 HCSN 的状态对开放任务成功具备已证明的因果贡献。原框架应保留并接线，新增研究包提供了更具体的接入对象和测试合同；完整 RSI 与超过现有 agent 范式仍未得到实证。


## 11. 证据索引与复核入口

F 类链接固定为生产审计基线 f6e3c952；P 类说明本轮补丁；D 类固定为第一段增量 head 150d867；G 类固定为第二段 head 6d341283。行号用于定位，不暗示整份文件或整个仓库均已被重新执行验证。

- [F01] Cell kernel/checkpoint/tick：[cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_kernel.rs#L16-L84)
- [F02] Family、role binding、seal：[cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_role.rs#L27-L200)
- [F03] Population 执行与 observation：[cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_population.rs#L45-L274)
- [F04] Deferred/staged 路径：[cell_population_staged.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_population_staged.rs)
- [F05] Population native genesis/fence API：[cell_population_genesis.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_population_genesis.rs#L29-L116)
- [F06] Actual journal genesis/reopen：[cell_journal_genesis.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_journal_genesis.rs#L61-L119)
- [F07] Exact temporal source/target contract：[cell_split_typed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_split_typed.rs#L26-L153)；[64-child cap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_split.rs#L18)
- [F08] Source journal fence：[cell_journal_fence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_journal_fence.rs#L11-L134)
- [F09] Genesis OS-process test：[cell_temporal_split_process_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_temporal_split_process_tests.rs#L287)
- [F10] Parent fence OS-process test：[cell_parent_fence_process_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_parent_fence_process_tests.rs#L223)
- [F11] Bounded task host：[runtime_tasks.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/runtime_tasks.rs#L29-L177)
- [F12] ABI/generation/retirement boundary：[runtime_service_generations.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/runtime_service_generations.rs#L1-L173)
- [F13] Actual TaskFlow constructor：[automation_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/automation_service.rs#L74-L85)
- [F14] Canonical Agentd composition：[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/runtime.rs#L248-L306)
- [F15] Named neuron owner boundary：[neuron_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/neuron_runtime.rs#L1-L65)；[type-name test](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/neuron_runtime_tests.rs#L40-L41)
- [F16] Existing worker population bridge：[cell_sequence_bridge_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)
- [F17] Forwarding proposal APIs：[state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/state.rs#L245-L279)
- [F18] Actual two-node organ graph：[organs.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-runtime/src/organs.rs#L231-L278)
- [F19] Plan/ports/ledger/re-entry：[cell_split_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/cell_split_owner.rs)
- [F20] Declared activation gaps：[CELL_SPLIT_OWNER.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md#L112-L127)；[MockOwners implementation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs#L89)
- [F21] Actual artifact service：[owner_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-learning-artifacts/src/owner_service.rs)；[CURRENT read-twice boundary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs#L81-L103)
- [F22] Actual supervisor client：[daemon_client.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-supervisor/src/daemon_client.rs#L52-L180)
- [F23] Handoff journal does not perform effects：[writer_handoff.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-supervisor/src/writer_handoff.rs#L1-L11)；[recover_at_least/advance](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-supervisor/src/writer_handoff.rs#L294-L417)
- [F24] Module topology state machine：[module_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-supervisor/src/module_runtime.rs#L365-L440)
- [F25] Actual local route owner/apply/recover：[organs.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-runtime/src/organs.rs#L56-L194)
- [F26] Candidate-only migration：[cell_split.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-runtime/src/cell_split.rs#L1-L9)；[snapshot/migrate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-runtime/src/cell_split.rs#L469-L605)
- [F27] Topology validation and original constructor：[topology_execution.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-runtime/src/topology_execution.rs)
- [F28] Durable FinalUse consumption：[final_use_claim.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-contracts/src/final_use_claim.rs#L110-L124)
- [F29] Read-only handler contract/start/recovery：[organ_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-control-plane/src/organ_runtime.rs)
- [F30] Runtime-consumed canonical registry projection：[module_catalog.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-fleet/src/module_catalog.rs#L1-L66)
- [P01] 主代理通报发布：[c3109d34425fb3356dfc8390369a04545c13ea68](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c3109d34425fb3356dfc8390369a04545c13ea68)
- [P02] Constructor 工作区文件：[topology_execution.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3cb3ac62cab8768c3f8a98e84fd738d6242649fb/codex-rs/hepta-runtime/src/topology_execution.rs)
- [P03] 测试模块声明：[organs_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3cb3ac62cab8768c3f8a98e84fd738d6242649fb/codex-rs/hepta-runtime/src/organs_tests.rs)
- [P04] 新行为测试：[topology_successor_readiness_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3cb3ac62cab8768c3f8a98e84fd738d6242649fb/codex-rs/hepta-runtime/src/topology_successor_readiness_tests.rs)
- [D01] 固定 compare：[f6e3c952...150d8673](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc...150d86734f323326bdee2cc64099614ad49a31c8)
- [D02] Joint API/scope：[API_AND_SCOPE_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/API_AND_SCOPE_V1_ZH.md)
- [D03] Joint 方法/界：[METHOD_AND_BOUNDS_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/METHOD_AND_BOUNDS_V1_ZH.md)
- [D04] Joint core 实现：[core.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/science_repo/joint_mass_sensitivity_v1/core.py)
- [D05] 作者 V2 位宽修订：[AUTHOR_BIT_GATE_REVISION_V2.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/AUTHOR_BIT_GATE_REVISION_V2.md)
- [D06] Work/deadline 源实现：[work.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/science_repo/joint_mass_sensitivity_v1/work.py)
- [D07] 尚未执行的 8+18 资格计划：[QUALIFICATION_PLAN_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/QUALIFICATION_PLAN_V1_ZH.md)
- [D08] Joint 独立 source review：[ROOT_INDEPENDENT_SOURCE_REVIEW_V2.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/ROOT_INDEPENDENT_SOURCE_REVIEW_V2.json)
- [D09] 作者 source candidate/freeze：[SOURCE_CANDIDATE_V2.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/SOURCE_CANDIDATE_V2.json)；[SOURCE_FREEZE_V2.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/SOURCE_FREEZE_V2.json)
- [D10] CTMC 精确半群统计推导：[EXACT_SEMIGROUP_RARE_MOMENTS_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/exact_semigroup_rare_moments_v1/EXACT_SEMIGROUP_RARE_MOMENTS_V1_ZH.md)
- [D11] 独立 math review：[ROOT_INDEPENDENT_MATH_REVIEW_V1.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/exact_semigroup_rare_moments_v1/ROOT_INDEPENDENT_MATH_REVIEW_V1.json)
- [D12] CTMC source-only manifest：[DRAFT_SOURCE_MANIFEST_V1.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/exact_semigroup_rare_moments_v1/DRAFT_SOURCE_MANIFEST_V1.json)
- [G01] 第二段固定 compare：[第二段固定 compare](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/150d86734f323326bdee2cc64099614ad49a31c8...6d341283fb8c4eda5b147f77b4c8fb09c7e305ef)
- [G02] Leased stem 当前范围：[Leased stem 当前范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/README_ZH.md)
- [G03] 数学条件、两种时钟、状态与边界：[数学条件、两种时钟、状态与边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/MATHEMATICS_ZH.md)
- [G04] 真实 SQLite owner：[真实 SQLite owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/owner.py)
- [G05] HIA native 编译与调用适配：[HIA native 编译与调用适配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/hia_kernel.py)
- [G06] HIA 算术资格：[HIA 算术资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/HIA_KERNEL_QUALIFICATION.json)
- [G07] 24 项测试与格式门记录：[24 项测试与格式门记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/PROFILE_REVIEW.json)
- [G08] 独立数值结果：[独立数值结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/INDEPENDENT_NUMERICS.json)
- [G09] 联合回执、native 与冷进程结果：[联合回执、native 与冷进程结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/JOINT_RESULTS.json)
- [G10] 显式任务、直接赋权与独立状态机：[显式任务、直接赋权与独立状态机](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/task.py)
- [G11] 有限 belief 实际资格说明：[有限 belief 实际资格说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1/README_ZH.md)
- [G12] 科学资格原报告：[科学资格原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1/actual/results/science/QUALIFICATION.json)
- [G13] 宿主权威退出回执：[宿主权威退出回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1/host/EXEC_TOOL_STATUS_V1.json)
- [G14] 独立 ROOT 原件验收：[独立 ROOT 原件验收](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1/reviews/root/ROOT_ACTUAL_READBACK_V1.json)
- [G15] 动态核心、状态、后端与读出：[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/model.py)
- [G16] 原生轨迹、真实子进程崩溃与 artifact 消费入口：[qualify.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/qualify.py)
