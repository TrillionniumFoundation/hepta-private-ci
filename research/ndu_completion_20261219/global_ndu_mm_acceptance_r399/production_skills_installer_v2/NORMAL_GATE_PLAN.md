# 正常验证合同（SOURCE_ONLY）

被测基线必须是生产 1dcf16b1e5c05787ab189c563d4bf74d0392bbef 的完整 checkout 加本包五路径后像；Root 发布后换成真实最终生产 commit/tree 并全路径守卫，不能只装五文件到旧 working tree。CWD 三路径已包含在1dcf。不得复用此前 authbus/MCP/scalar/combined CI 的结果作为本次通过。

依赖/规则：
- 根 AGENTS.md faa57cc0…完整文本已读；相应 ancestor AGENTS 缺席原404保留。
- Rust 1.96.0；原 Cargo.lock 8b4a4939…423057B不变，tokio1.55.1。std File lock API 的准确1.96源码随包。
- codex-skills 无新依赖；其三个回归全stdlib +已有pretty_assertions。
- codex-skills-extension 既有非optional codex-exec-server 正常依赖启用 Tokio rt-multi-thread，故 spawn_blocking 所需 rt 来自正常依赖，不借测试包才开。dev原已有tempfile与Tokio runtime/macros；源码/上游说明随包。
- 原 BUILD.bazel/defs 的 src/**/*.rs 含 sibling tests，不改目标和features。core新增调用是已公开 re-export的同HostSkillsService类型，不新增包依赖。

从完整源码根用原 just 接口，正常 TEST 全做完才 FIX/FMT：
1. just test -p codex-skills
2. just test -p codex-skills-extension
3. just test -p codex-core
4. just test
5. just fix -p codex-skills -p codex-skills-extension -p codex-core
6. just fmt --base <真实本次修复前父commit>（先以原 formatter 正式接口核绑定；不能改index/HEAD伪造变化。）

保持原 run-nextest 默认profile/filters/retries/features/安全环境和实际fixture/binary前置；完整full-suite需要的真实Cargo JSON artifact/fixtures按当前审定owner准备，不用本包测试源码冒充准备完成。前门失败保全原stdout/stderr/JUnit/retries/终态，按既定顺序停止，不跳过失败进入后门。FIX/FMT后不重跑TEST；记录变更归属与精确diff，普通ref仍Root唯一负责。

六新fixture：codex-skills三条（marker recheck、open failure、failed replacement unlock），skills-extension三条（Config等待、Cwd等待、eager兼容）。原933行host tests/原CWD两真实FS失效回归/原fingerprint test全保，不通过删旧断言得到成功。

新增锁由std在当前平台实现；Linux正常门不能自动证明Windows/macOS物理锁实际通过。CI不得用禁V8sandbox/改retry/关features来降全套门。全过程正常测试仍UNRUN，本包没有执行或派发任何门。
