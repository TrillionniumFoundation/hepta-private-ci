# 1348 固定源码的原生验证记录（包含未闭合失败）

本目录记录 2026-12-30 在用户 Mac 上实际执行的原生 Rust 验证。**本轮没有整体通过，也没有宣称普通 AI agent/MCP 的生产训练闭环已完成。** 所有通过、超时、测试夹具失败均保留原始日志，不把后继修复的源码状态提前记为通过。

## 精确源码与运行环境

- 源提交：`1348b181d54615afa0bd6aba4c30b104e034c953`；tree：`2918a3ae6899f6cdb9ba8315b5dfde6b38382c9f`。
- 两个父提交分别保留 `37dcc39` 的最终 deadline 拒绝修复，以及 `c36e31` 的主线 Neuron fence/typed split/genesis/journal 兼容代码。
- 工作树：`/Users/qianqi/hepta-continuation-b949-provider-library-20261230`。独立共享构建缓存：`/Users/qianqi/hepta-continuation-b949-cargo-target-20261230`。
- macOS 26.6.2 arm64，Rust/Cargo 1.96.0，just 1.58.0，nextest 0.9.146。实际命令均经原仓库 `just test`，`CARGO_BUILD_JOBS=2`；未创建缩减 workspace、改 Cargo.lock 或提高 nextest 超时。
- `SOURCE.json` 包含 131 个变化文件的 Git 身份、前轮 11 个封存格式文件、原 Cargo.lock 和 docs include 文件身份。每阶段前后检查固定 HEAD/tree 与 tracked clean。
- Cargo.lock SHA256：`7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`。原 `docs/modules/MODULES.json` 保留，未通过删除 include 绕过编译。
- 测试记录时间为 UTC（19:36–19:46）；对应用户 America/New_York 当日 14:36–14:46。

## 结果及实际范围

| 阶段 | 实际执行与结果 | 未包含的范围 |
|---|---|---|
| 01 Neuron 完整 crate | 446/446 通过，7 binaries，0 skipped；exit 0 | 不表示 Agentd/provider 或模型质量已通过 |
| 02 learning-artifacts 完整 crate | 201 执行：200 通过，1 超时，2 skipped；exit 100 | 不能称完整 crate 通过 |
| 03 Agentd 三组 lib 筛选 | 31/31 通过，269 filtered/skipped；exit 0 | 没有包含真实 AuthBus ObjectiveStart socket 测试 |
| 04 六个 owner/Cell 集成目标 | 24/24 通过，1 skipped；exit 0 | 不是全 Agentd 测试 |
| 05 实际 ObjectiveStart 入口筛选 | 10 执行、0 通过、10 失败，290 filtered；exit 100 | 全部在 socket bind 失败，业务断言尚未执行 |

完整 argv、时长、日志字节数、日志 SHA256、tracked 状态分别保存在每个阶段 JSON，完整输出在同名 log。未将 nextest retry 当作新的测试项数。

最初队列在阶段 02 失败后停止，**其中阶段 03/04 当时并未运行**。随后在源码未变的独立任务执行了阶段 03/04。核对已执行测试名称后发现入口测试注册在 `authbus_dispatch::tests::objective_input_tests` 下，因此另开阶段 05；没有把 `objective_runtime` 的单元覆盖误认为入口覆盖。

## 已验证的具体行为

Neuron 完整 crate 覆盖本轮保留的有限 ridge/trajectory/campaign/codec 和主线 owner fences。Agentd 31 项筛选覆盖动态 selected-evaluation 的原有 qualification/use 绑定、ActivatedTrust/currentness、既有 prebuilt/admission、真实 Prompt registry 读取，以及 `ready_owner_work_polled_after_the_shared_deadline_cannot_prepare_a_run`：已完成的真实 7-owner 工作在总 deadline 后才被 poll 时返回 TimedOut，实际用时 2.101 秒。

六个集成目标为 `cell_head_publication`、`cell_head_update_publication`、`cell_head_trajectory_publication`、`cell_head_campaign_publication`、`terminal_cell_owner`、`decision_replay_binding`。其中新增真实 V2 多父正文冷载、来源撤回、anchor-only 重建及目标/父正文缺失或篡改后的拒绝消费确实执行。测试仍使用明确授权的夹具；不能由此推导默认 daemon 已安装完整 ordinary provider。

## 未闭合 1：真实 256-node owner 边界超时

失败测试：

`owner_service::tests::dependency_view::real_owner_dag_enforces_node_bound_at_256_without_recursive_stack_growth`

该测试两次由仓库原 nextest 60 秒规则终止（60.009 / 60.043 秒）。整阶段 140.097 秒；nextest 122.054 秒。另一个真实 edge-bound 测试通过，耗时 35.056 秒。原始超时无分段诊断，因此本记录不猜测成本发生在 257 次发布准备、publish 或最终 view。

后继工作正在分别优化同次 CURRENT 的已验证 registry 复用、Register 索引和 registry 祖先状态传播，并给原边界测试增加私有阶段计时。后继未在本目录源码上执行，不记为超时已修复。保留 257 次真实发布、原节点/边界和原超时，不以放大时限替代修复。

## 未闭合 2：macOS 真实 socket 测试夹具路径过长

阶段 05 的 10 项测试（含 canonical material、Prompt owner 枚举、selected-evaluator hook 和既有 capture/replay）均在 `objective_input_tests.rs:232` 的真实 control socket bind 失败：

`InvalidInput: path must be shorter than SUN_LEN`

共用 `Fixture::with_profile` 使用 macOS 默认 `/private/var/folders/.../T` 临时目录，叠加 Fleet socket 路径后过长。每项默认两次尝试，完整日志保留 20 次同类错误。尚未执行到这些入口的业务验证，不能称 material/hooks 已原生通过。

独立测试夹具修复已发布为 `26e7139ccbdab850bc3d7d53ffeb83ff7a338cdf`，仅在 macOS 使用私有随机 `tempfile::tempdir_in("/tmp")`，随后仍 canonicalize 并设 0700；其他系统不变，生产 socket 限制不变。该后继已精确回读但尚未原生复测，不能修改本目录失败结果。

## 证据及下一轮边界

`EVIDENCE_MANIFEST.json` 给出原 11 个测试/SOURCE 文件的精确长度、SHA256 与 Git blob。三个 terminal JSON 记录运行 supervisor 的最终状态、输出完整且持久化、未截断。三个 QUEUE 脚本为实际启动内容，后续复现应使用新目录/记录名，避免覆盖原始证据。

`ROUND2_STATIC_REVIEW.json` 保留 V2 正文顺序、历史 ACK 不补造正文、current-state/receipt 绑定以及 selected-evaluator deadline 的静态审查与后续运行关联。

本轮因上述失败仍未最终 `just fix`/`just fmt`；没有把前轮 a1aeb 的封存格式结果当作本轮结果。下一固定源须保留原 late-poll 意图，同时适配更长的预算 permit 生命周期，并包含 fixture、owner 优化和新量化反例测试。成功条件是实际原生结果和明确范围；尚未证明权重编辑能全面替代 BP、自发形成通用 foundation model，或任何生产奖励收益。
