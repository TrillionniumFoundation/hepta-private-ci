# 三 crate 工程门 50426317393：共用 fixture 注册缺口与最小修复候选

## 结论

26 个 JUnit 失败均在共用 fixture 的 `attach same owner` 初始化中发生同一 `Fleet(Io ENOENT)`；包括 clock 用例，尚未进入它的时钟断言。源码因果是：fixture 只注册 consumer，却先在同一 Fleet 的未注册 source 路径打开 Memory；Memory 创建 cognitive 子树及上级目录，但不创建 Fleet 的 home、run、manifest 等控制状态。首次自动 attempt 附件随后全量加载 Fleet，读到该不完整 source 目录而拒绝。
候选只修复测试 setup：正常注册 source，使用独立真实 workspace，再以注册返回的 layout 打开 Memory；新增一次完整 Fleet 重开回归。生产 owner、权限、时钟、全量 Fleet 校验和原 26 用例不变。候选没有编译或执行，工程结果仍待 ROOT 固定新源验收。

## 原始工程身份及结果

- 原 run：50426317393；job：155588655119；engineering event：3ab02f1b009bc71ccb839010b476541123ddcebe。
- 测试源：3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183；tree：a423ae90eff68fb5be8a2b07a9a3fa9bc75b09ea。
- 实际 artifact：17289869224；ROOT 已收 ZIP 11,937,603 B，SHA256 6b67f9bf33355618d72856d98a31235463e74cda81e974abe36331e9fca4f547，1231 成员、展开 28,048,134 B。本审不冒领重新验完整 ZIP 的 CRC。
- 本审完整取得并独算原字身份：execution receipt eb555741ada9be73b8279c1e851b08d772d388f8（567191 B）；test stderr 533920ee06de09d912e7364447807a1e4b76405a（491554 B）；JUnit ead3fa5ee72f95a6d48fc6a4726d7a77d9dfa792（252388 B）。
- 已逐项阅读 26 个 failure 及重试诊断、原 stderr summary、phase 和 snapshot 数据；不是以平台灯色推算。

| 阶段 | 原返回 | 原 elapsed 秒 | 原状态 |
| --- | ---: | ---: | --- |
| 同源 codex CLI build | 0 | 824.195191860199 | completed，group_absent=true |
| 三个完整 crate 的 just test | 100 | 873.6569027900696 | completed，group_absent=true |
| just fix | null | 未开始 | not_started |
| just fmt | null | 未开始 | not_started |

测试命令是 `just test --locked -p codex-hepta-neuron -p codex-hepta-ndu -p codex-hepta-agentd --success-output immediate`，没有 fixture filter。JUnit 814 条：788 成功、26 失败；26 条均有原仓 nextest 的一次自动 retry，两次均是同一 setup 错误。nextest 另报 6 skipped，XML 内 skipped 为 0；不得写成全测试范围零跳过。

| JUnit family（含该 crate 的 integration binary） | 报告用例 | 成功 | 失败 |
| --- | ---: | ---: | ---: |
| codex-hepta-agentd | 343 | 317 | 26 |
| codex-hepta-ndu | 153 | 153 | 0 |
| codex-hepta-neuron | 318 | 318 | 0 |

这些数字只绑定原 3a8 测试字节。门整体 `gate_passed=false`；没有 fix/fmt 后像。receipt 顶层 `test_source_unchanged=false` 保留原值；另独立核其 before_build、before_test、final 三快照的 275 个前后身份 tuple 逐一相同、empty patch、clean。这里核的是收据中的完整快照身份数据，没有把该默认 false 改写成 true，也未重新读取每个 ZIP 源成员。

## 精确因果链与当前性

1. `shared_terminal_runtime_test_support.rs` 原 blob 22af0fb6680f111e96a8bf503263d7f69644f9fe：130–139 只注册 consumer …032；179–184 对 source …031 直接 `CognitiveStore::open(&fleet.layout().agent(&source_id))`；219–220 才进入自动附件。
2. `hepta-paths/src/fleet.rs` 30d3a88e199578ace3e2fb0387e86d0c467e3806：cognitive 路径为 agent_root/cognitive，home 为同一 agent_root/home。
3. `hepta-memory/src/cognitive_store.rs` c37247fd02ca80a048bc735d1e92709f26b5c836：321–356 的 open 在 322 调 create_private_directory；1692–1710 用 create_dir_all，仅准备 cognitive 树。它不是 Fleet register。
4. `shared_terminal_attempt_bootstrap.rs` 9161c698166c3ed3cea1ba30df2b2fbd03b5fb20：新存储缺失分支先调用 self.registry.load()，之后才允许 Starting/1 的 create-new。
5. `hepta-fleet/src/registry.rs` 0cfc1a98ee43af7513810a21ad3a9c50c40f9cd8：load 枚举每个非 staging agent，load_agent 按 agent_root、home、run 等顺序验证；未注册 source 的 home 首先缺失。register 则先写齐全部目录、agent.toml、initial lifecycle 和 release，再原子发布。
6. `intuition_policy.rs` 1cb7ac1d96134ea35f5fda4aaaab702f40376461 的 clock 测试在 1061 先构造同一 Fixture，1063 后才执行 writer-lock/clock 检查；因此本次不能归因为时钟算法。
7. 当前固定 548ab1007ab50f83ef38b7e2714ad8bd0cd10bcf 的 support/config/bootstrap/registry/Memory 原文已正常 Git 读取，分别与失败源身份一致。两待改文件均有实际当前前像；未利用可能截断的大 compare 列表宣称全树未变。

## 候选与必要回归

- support：22af0fb6680f111e96a8bf503263d7f69644f9fe → 4ca48c359de539063afced4416202e8e91eb834e，318 行/12651 B。source 仍为同一个 …031；独立 source-workspace 是 canonical 临时根下、与 consumer workspace 互不包含的 sibling。使用原 FleetRegistry::register、AgentManifest、ResourceBudget 和 WorkspaceBinding；不手写假 manifest。
- tests：0c60411a40bd0ea8019be298038011502bc5af76 → 951733238cbbe569379f747c7411dd726099bfd9，482 行/18135 B。原 437 行逐字保留，仅插入 45 行新用例。
- 改动合计 +61/−1，非机械 62 行；生产 Rust 0 行。未添加 dependency、skip、环境改写或额外权限。
- 新叶：`intuition_policy::shared_terminal_runtime_tests::native_source_memory_preserves_a_complete_reloadable_fleet`。通过真实 Fixture、FleetRegistry::open_existing 与 load 重开，比较完整 snapshot 和 source AgentRecord，核 Memory 路径/owner、consumer layout、两 workspace 隔离，以及 consumer Running/source Stopped；不是模拟目录成功。
- 原恢复、缺历史拒绝、owner 同 Arc、权限和 clock 断言完整保留。source 只完成正常注册，不伪称已启动源 Agentd 或给 Memory 访问添加 grant。
- 本 crate 实际 Cargo.toml 75b207828f8d29d9eab70aed62ece44ddbf05337 未列 pretty_assertions；沿既有 assert_eq，不为这次 fixture 修复增加 dependency。
- 完整候选源已 create_blob 并原字读回；精确二处替换双向恢复前像，统一 patch 单独保存。未运行候选、AST、编译、test/fix/fmt，未操作 H 或 refs。

## 后续验收与剩余限制

ROOT 应先 fresh 核两前像后独立应用，再把新源纳入正常完整 Agentd 工程门（如继续联合门则仍全三个 crate），保全部旧叶和新增叶；不只过滤这 26 条，不把旧 Neuron/NDU 成功转移为新 source 整门通过。
测试之后仍按原约定做 scoped fix/fmt，保原日志、JUnit、前后字节和真实 patch；后处理不得冒称已经重新测试。未声称这个 setup 修复会保证后续业务断言全过，修复之后首次进入的真实业务路径仍由正式门验证。
本次纯数据 checks 是原件身份、XML 计数、52 次失败同因、快照 tuple 和文本重放，不是执行回归。完整 source 阅读范围见 SOURCE_IDENTITIES.json；Memory 大模块等仅覆盖列明的实际函数范围，不扩称全仓语义审计完成。
