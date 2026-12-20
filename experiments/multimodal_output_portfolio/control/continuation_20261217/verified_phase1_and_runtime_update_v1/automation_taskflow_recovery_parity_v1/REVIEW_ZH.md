# TaskFlow 恢复一致性：F27-01/02/03 最小功能修复草案

## 状态、来源与交付边界

本包是三处普通功能修复的静态候选，供 ROOT 在隔离工作副本应用、格式化、编译和执行原有测试门。未执行 Rust、Cargo、Bazel、测试、H、模型或研究代码，未移动 Git ref。固定源码基准为 main 9b849ab60cb26677831b3fcac409317093e9585e，tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2；五个已有目标文件的完整原字节、SHA256 和 Git blob 见 PREIMAGES.json。

原 B27、B28 已冻结文件不改。本包不新增全仓语义覆盖信用，也不把静态修复计作生产修复。B27 的 ROOT 正式接收为 fixed 1343 / DD25 1345；B28 已交付候选 fixed 1393 / DD25 1395，须以 ROOT 独立接收为准。本包只利用两批已经完整读取的相关源码和新增补丁上下文。

同名目标在 DD25 的兼容性依据是此前显式四文件 tree 差分：9b849→dd25 仅改变 hepta-intelligence 的 prompt_delivery / prompt_pipeline 及各自测试；本包五个既有 preimage 因而相同。ROOT 实际应用时仍必须核目标分支 preimage，不将这一历史证明外推至之后的任意 main。

## 1. F27-01：用同一代数表示比较接管代数

原 automation_taskflow.rs 78–81 已把原始 scheduler generation 和 step_attempt 转为 current_fence。850–875 的编码为：

    encoded_generation = (lease_generation - 1) * 1_000_000 + step_attempt

已有上界、checked arithmetic、owner epoch 和 token 构造不变。原 131–144 的过期 Running 接管分支却把原始 lease.lease_generation 与已经编码的 run.generation 比较。当原始 generation 从 2 进入 3 时，旧持久值可为 1_000_001，而新的原始值 3 不大于它；这会在进入 claim_taskflow_run 的完整 fence/history 校验前拒绝正常接管。

候选只把这一比较的左值改为 current_fence.generation。过期条件、Running 限定、owner/token 检查、实际 claim、最大 attempt、历史严格递增、禁止 UNKNOWN 直接接管等均未改。新的表达式比较的正是随后传给 claim_taskflow_run 的 fence。

新增 durable_causal_chain.rs 回归从有效 raw generation 2、attempt 1 开始，在队列联系之前关闭 store，随后到达原租约到期后的固定逻辑时间，再正常冷开、claim_due、materialize、prepare。两个菜单分别为：

| 场景 | 原编码 | 新 raw generation / attempt | 预期新编码 |
|---|---:|---:|---:|
| 跨代冷恢复 | 1,000,001 | 3 / 2 | 2,000,002 |
| 同代新 attempt | 1,000,001 | 2 / 2 | 1,000,002 |

草稿校验 occurrence、client message、run identity 保持、旧 fence 仍拒绝、完整新 run 在第二次冷开后相等；没有 provider 调用或新的 UNKNOWN 释放。原 raw 1→2 的既有恢复测试完整保留，不把它误称为此前完全无测试。

证据：automation_taskflow.rs blob 653713c961a005581434e264d0cc48e803b19633；lifecycle.rs blob 7eb90a5c5c6739435963a7c5edc2c584b099e6d7 的 materialize_occurrence 311–405；store.rs blob 6108778de4e8de48bab5ecc16ffebea338331039 的 claim_due 514–645；原 durable_causal_chain.rs blob da1bbf09fb31b3d1422020b129ee2333eb8824a6。

## 2. F27-02：claim 与既有 reader 消费同一条有效 observation

effect_dispatch_ledger.rs 的 effect_dispatch_attempt（159–191）和 pending reader 已将 reconciliation 与 original observation 按完全相同的 owner_agent_id、run_id、step_id、attempt 四键绑定，并用 COALESCE(r.observation, o.observation) 读取有效观察。原 taskflow.rs claim_taskflow_run（1037–1051）却只 join 原 observation；因此原始 Indeterminate 后已经合法追加 ProvenAbsent reconciliation、取消旧 step 并持久 Requeue 的正常恢复，会继续被当成 unresolved。

候选只在这一 count 查询追加同四键 LEFT JOIN，并对是否 NULL / 是否 proven_absent 都使用既有有效 observation 规则。没有更改 observation 写入、proof、注册 owner 的职责、恢复入口或任何状态写入。

| 原观察 | reconciliation | 本查询消费 | 仍需满足的后续条件 |
|---|---|---|---|
| 无 | 无 | unresolved，拒绝 | 无自动推断 |
| Indeterminate | 无 | unresolved，拒绝 | 不能把未知当缺席 |
| Indeterminate | ProvenAbsent | 已知缺席 | run 必须已持久 Queued；历史 generation 严格递增；epoch、cancel 等原条件全保留 |
| Indeterminate | Succeeded / Failed | 非 ProvenAbsent，拒绝这一接管路径 | 保留原终态恢复方式 |
| ProvenAbsent | 无 | 原先已可恢复的缺席路径 | 同上，旧历史不删除 |

claim 入口的同事务完整 event-chain 核验（1000–1005）、terminal/Indeterminate 拒绝、活动租约 exact tuple 检查、effect_attempts≠0 时必须 Queued、verified previous generation/epoch 约束与 sticky cancel 全保留。

新增 authorized_effect.rs 回归复用原有效授权 fixture 和受控 provider driver；它记录一次实际库调用的 Indeterminate outcome，冷开后确认 UNKNOWN 下 claim 仍拒绝且完整 run 不变，然后经 recover_authorized_taskflow_effect 的既有 owner 事实入口提供固定 absence proof。随后确认旧 step 的 observation 仍为 Indeterminate、final_outcome 为 Cancelled，原 fence 与新 proof 保留，run 已持久 Queued 并清除租约。第二次冷开后先确认旧 fence 仍拒绝，最后只有新的合法 fence 才可 claim；旧 settled receipt 完整相等，driver.calls 保持 1。

测试 fixture 代表受控注册 owner 的事实输入，不声称对外部 provider 的现实 absence 作了证明。原 BeforeProviderContact 测试和原 Indeterminate→Succeeded 测试均不改；新增场景正好填补两者之间的冷恢复缺口。没有重放 provider、制造许可、扩展权限或删除历史。

证据：taskflow.rs blob 58ed59765077e9f7a9580eb78e7b6bdf0065425a；effect_dispatch_ledger.rs blob 46f85c1052b6d444229a1304cb87def38414db75；authorized_effect.rs blob 7a34e096893b859ebd20496af360c1c7ff87def4 的 663–714、1143–1179、1373–1460；原测试 blob cd38411236e725b4c81e40af5e034dfcc40d2071。

## 3. F27-03：可选结构回放与 durable writer 的状态域一致

原 taskflow.rs 1490–1526 的 base writer 已允许 Queued、Running、Indeterminate 上的 RequeueProvenAbsent 与 CancelProvenAbsent。原 taskflow_kernel.rs 412–442 的可选 read-only replay 仅允许前两个状态，因而会拒绝 base writer 可合法持久化的历史。

候选只给这两个 replay 分支补入 Indeterminate，并将两条错误文案与 base writer 一致。proof digest 格式检查、事件链连续性、state digest、revision、owner/generation envelope、只读事务、feature 默认关闭均未改。新增 sibling taskflow_kernel_tests.rs 只在原可选模块的 cfg(test) 下编译。

不能直接把现有 UnknownQueue 的两个 integration tests 当作这一回归：scheduler.rs 147–225 的未知 enqueue 路径记录 dispatch uncertainty，但没有把 run 从 Running 改成 Indeterminate；而 automation 的 requeue/cancel helper 当前明确只接受 Running。这两个现有用例完整保留。本候选没有为测试放宽它们的业务条件。

新的资格回归是 crate 内部的 writer/replay parity 测试：正常注册 owner、定义、创建、claim、Start、Indeterminate，然后在租约已到期的逻辑时间通过现有 crate-private trusted writer 分别记录两项 absence transition。测试先验证公开 apply_taskflow_command 仍拒绝两项 transition，且 run 无变化；随后合法 writer 按 exact historical owner tuple 写入，关闭数据库并冷开，执行完整 replay，比较完整 structural preview 与 durable base projection，并确认 replay 没有写副作用。两条路径各有 5 个 durable events。

该 unit fixture 验的是基础 writer 的已有合法状态合同及回放一致性，不是从公网证明 absence，也不把 crate-private 测试入口变成产品公开 API。F27-02 的 integration 回归负责实际 registered-owner recovery 消费链。默认产品 feature 不开启资格模块。

证据：taskflow.rs 1108–1155、1255–1283、1490–1526；taskflow_kernel.rs blob 6ff5ffa99b044e3cde266e34f770401ad09b7690 的 145–221、412–442；lib.rs blob 8426af206280fa2963e0553d26ba510c3fd183a3 的 opt-in module；Cargo.toml blob 4a5f0fa0db6a0f27d685012c89f87d0406f2f41b。

## 4. 改动范围与接线

共五个既有文件加一个新的测试模块。三个 production 文件仅更正比较、有效 observation 查询和可选 replay 状态域；两个既有 integration test 文件只追加普通回归；新 unit 文件通过显式 sibling path 接入可选模块。无 public API、schema、migration、依赖、Cargo.lock、资源预算、timeout、retry 或测试过滤改动。

既有 automation_taskflow.rs / taskflow.rs 已超过 AGENTS 的新功能文件规模建议；这里是在原函数内作单行/局部 SQL 修正，拆分会扩大无关 diff，因此保留原布局。新的资格测试单独成模块，既有长 integration fixtures 复用原 helper，不复制授权实现。原测试文件内容作为完整前缀逐字保留。

BUILD.bazel 原 src glob 包含新增 Rust 文件；默认构建不会开启资格 feature。原手工资格 integration target 仍仅执行其 tests/taskflow_kernel.rs，不应把它的通过记录当成新增 unit fixture 的运行证据。ROOT 需要执行带 taskflow-structural-qualification 的 crate 测试门，以覆盖新增 unit test。此事实在 GATE_PLAN_ZH.md 单列。

## 5. 静态检查和待实际验证

本包只对完整 preimage/postimage、最小文本替换、原测试前缀、新模块接线、diff 重建和文件哈希作 metadata 检查。没有 parse/import/AST/编译 Rust 或启动测试。正常 Git immutable blob 的完整回读仅证明交付字节，不证明 Rust 功能通过。

ROOT 应按 GATE_PLAN_ZH.md 核实际分支五个 preimage，应用六文件 patch，遵循根 AGENTS 的 just fmt / just test 要求，并保持默认与资格两种 feature 运行证据分开。只有实际 gate 结果可把本草案升级为已验证修复；失败须保留，不以静态推理替代。
