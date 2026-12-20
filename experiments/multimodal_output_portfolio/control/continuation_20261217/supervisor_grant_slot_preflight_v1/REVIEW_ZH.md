# F18-01：signed production grant 使用已借出的 AgentSlot

## 结论与验证等级

固定前像为 `9b849ab60cb26677831b3fcac409317093e9585e`。这份候选修复正常生命周期调用中的 slot 所有权错误：`with_slot` 已将同一 agent 的 slot 从 map 临时取出，grant 回调仍通过 map 版预检再次寻找它。该路径会在首次 Prepared intent 写入之前返回 `UnknownAgent`。结论来自逐行源码审阅，并非已经执行的测试结果。

交付包含 3 个生产仓库路径的完整补丁和前后镜像：`supervisor.rs` 的最小实现调整，现有 `supervisor_tests.rs` 末尾的 3 行模块挂接，以及独立的 `supervisor_signed_grant_tests.rs`。尚未执行 Rust 编译、格式化、测试或 lint；这项 blocker 的状态是“修复候选已准备，等待 ROOT 审核及原 Rust/CI gate”，不能标成验证闭合。

## 真实调用链与发生位置

原 `supervisor.rs` Git blob 为 `0dfc5b92661dda4cae7b93da34614e66f3b867ef`，55,024 B，1,280 行，本轮已独立全文阅读。原 `supervisor_tests.rs` Git blob 为 `6481483e862819f576c7d59e59d64ecc01d46b9c`，81,287 B，2,364 行，本轮亦全文阅读。

| 原文件位置 | 行为 | 对本问题的意义 |
| --- | --- | --- |
| supervisor.rs 546–556 | apply_production_grant 进入 with_slot | 获得当前 slot 的排他可变访问 |
| supervisor.rs 1226–1231 | map.remove → 回调 → map.insert | 回调执行期间，map 中本来就没有该 slot |
| supervisor.rs 557–592 | observed-exit、release、rollback predecessor 和双 verifier 检查 | 原准入顺序必须保留 |
| supervisor.rs 593 | 调用 map 版 preflight_upgrade | 与当前所有权状态不相容 |
| supervisor.rs 404–409 | 刷新 release，读取 registry record，再从 map.get 查 slot | 在正常有效 grant 上得到 UnknownAgent |
| supervisor.rs 617–633 | 计算 revision、构造并持久化 Prepared intent、更新控制状态 | 原错误发生在这些步骤之前 |

`daemon.rs` 的 signed mutation 消费者也已按相关完整段落核对。其 Git blob 为 `eed817dcac736beded62ad83c2cbb908936370e4`。134–139 与 661–673 保留 production-authority/test 编译门及外部固定 verifier；默认非 test 构建不会因为传入一个 verifier 而启用该入口。因此这项修复不是增加一个默认生产授权入口。

## 最小设计与等价边界

新增私有静态 helper `preflight_upgrade_for_slot(agent_id, slot, target, record)`，接收调用者实际拥有的 `&AgentSlot<D::Process>`。helper 的整个原条件检查尾段逐字搬移，没有删减或重排 predicate：

1. pending release change、restart 或非 terminal release transaction 继续拒绝；
2. 明确 active release 必须存在；
3. 相同 release identity 或相同 agent command 继续拒绝；
4. registry lifecycle 必须为 Running；
5. runtime 必须存在；
6. runtime generation 必须等于 registry generation。

map 版 wrapper 仍先 refresh release，再读取 record，随后 map lookup，最后调用同一个 helper。这保留了 wrapper 对无 slot / release 刷新失败时的原错误次序。

grant 回调则在原 preflight 调用的位置，按原顺序再次 refresh release、读取 record，然后把 `with_slot` 已交出的 slot 传给 helper。这里刻意保留原来的第二次 record 读取及 refresh 次数，没有顺手消除读操作，也没有把初次 grant verification 使用的 record 替换成另一个新语义。后续 intent 和 upgrade_slot 仍使用原来的变量及原有顺序。

这个 helper 有两个真实调用者。它没有新增公共 API、信任输入或 test-only 生产函数。现有大模块只做原检查的提取和原调用点修正；全部新测试放在独立文件。源码替换的精确反向校验可逐字恢复完整原 supervisor.rs，其余所有字节不变。

## 回归候选

新测试沿用已存在的 TestFleet、FakeDriver、FakeControl、admitted_release 和 finish_release_drain。真实 release catalog 安装/准入及 durable intent/journal 文件路径均由现有 fixture 构建；FakeDriver 只模拟进程生命周期，不执行安装文件、网络请求或外部子进程。

`signed_upgrade_and_rollback_use_the_owned_slot` 使用独立的 H7 与 production grant 固定测试密钥，调用现有 signer/verifier API，没有替换 verifier。Reload 对应 Upgrade，Rollback 对应 Rollback，回滚 envelope 带实际前驱 artifact digest。测试分别断言：

- wrapper 预检成功之后，正式 grant 也能在借出的 slot 上进入 Queued；
- receipt 全字段、磁盘 Queued intent、Draining journal 及 grant digest 绑定一致；
- 控制 revision 只推进一次，slot 回到 map；
- 正常 drain / exit / health 序列完成后，durable receipt 与 journal 分别进入 Committed 和 RolledBack，current/previous release 正确；
- 无关 peer 的进程身份、spawn generation、control revision、release 和操作计数不变。

`signed_grant_retains_preflight_rejections_before_intent` 每种情形建立独立正常 Running fixture，然后设置明确的内部生命周期状态：RestartPending、ReleaseChangePending、非 terminal transaction、NotRunning、StaleRuntime、MissingRuntime。每个 grant 的签名及 CAS 来自该 fixture 当时的实际 record / snapshot，因而不会仅因为随意伪造 grant 而在更早验证处分流。测试要求返回原状态错误类型，控制 revision / slot / release 状态保持，磁盘没有新 signed intent，原 journal 不变，FakeDriver 没有新增 drain / stop / kill / spawn。

这六种是内部状态门的 unit regression，不声称穷举并发、故障注入或真实 OS 进程行为。源中未改的签名验证继续由其原测试承担；本次不重复扩大密码学测试范围。

## 独立未闭合的错误分类问题

P 最先指出、此次已读取对应源码的另一个问题必须独立保留：原 supervisor.rs 650–654 在 upgrade_slot 成功返回之后才写 Queued intent，该写入失败会转换成 Invalid；daemon.rs 722–727 却给所有 apply_production_grant 错误传 `mutation_started=false`，其 1209–1215 将 Invalid 映射成 invalid_transition。源码允许存在“已进入 drain / journal 流程之后，后续持久化失败”的路径。

本补丁没有改这条失败语义，也没有执行故障复现或宣称实际观测到了这种状态。它需要独立设计可靠的 effect-boundary / uncertainty 分类，不能因 F18-01 修通而将所有错误都解释成未开始。原生产资格、租约和恢复准入仍不能放宽。

## 集成与回退

ROOT 应在自己的目标基线上核对 2 个前像 blob，确认新测试路径不存在，再应用完整补丁。若前像发生变化，应按实际新版本复核，不应强制覆盖。具体 pins 见 SOURCE_IDENTITIES.json；精确替换见 SOURCE_DELTA.json。

这是 Rust 源码修复，不涉及 SQL migration、schema oracle、grant 上限或 durable journal 格式。源码回退可以使用记录的完整前像；但回退二进制不会撤销已经获授权并进入状态机的真实操作。实际进程及未终结 intent 仍按既有恢复合同处理，不将代码回退描述为事务回滚。

ROOT 后续执行 `just fmt`、`just test -p codex-hepta-supervisor` 及原 CI 的 lint / platform gate。当前包只证明静态变更范围、输入来源和完整字节身份，不替代上述 gate。F16-02 容量推导保留为独立工作，不混入本修复。
