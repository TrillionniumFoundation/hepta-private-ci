# 完整生产树组合 Rust 门禁：SOURCE_ONLY

## 固定源与目的
本包只准备正常 CI。被测完整提交为 327f19471198b397e19b570641631da5f84334bd，tree 920e857d961965f8370e0632006b6edd30bd968f。
同一树已包含 selected User profile、Some([]) allowlist、i64 auto-compact 和 stdio TERM 后代清理四项修复。
所有新测试定义及本包 Rust/CI 仍 UNRUN。AuthBus V6、标量 V7 或历史 checkout 的结果不计作这四项通过。
不将本包支持源或审阅计入 canonical 2109/3898；剩余1789不变。

## 八阶段与正常设置
依次运行 app-server、core、cli、protocol、exec-server 五个 scoped just test --locked，再运行完整 just test --locked。
六个 TEST 全部成功后，才执行同五crate的 just fix --locked，然后 just fmt --base 4fc59df288b1a4e7fbc18b65a19c4d2693850c4c。
原 run-nextest.py、local profile、默认features、现有filters/retries和每测试期限均不改；没有跳过、whole-command retry 或 FIX/FMT后重测。
固定 nextest 0.9.111 来自当前正常 rust-ci-full-nextest-platform.yml；这是明确的新环境，不冒用 V7 的0.9.103成绩。
当前正常 setup-ci 和 setup-rusty-v8 原字复用，包括正常 Linux namespace 设置与成对V8 checksum验证；无自造安全开关或假环境。

## 两个分开的 checkout
control 仅检出本包和新workflow；validation完整检出final327，depth8含全部7个祖先及format基准。
源HEAD/tree/完整index/status/binary diff都记录，固定关键合同及9个目标全文读回。
owner不应用旧554+10path overlay，不改HEAD/index，不git add，生产源码只在正常FIX/FMT阶段可被工具改写。
新Cargo target create-only置于RUNNER_TEMP、由run_id唯一命名；16GiB门核实际target文件系统。旧/shared target不删。
所有source/ref发布、marker唯一创建和实际启动由Root负责。本包没有执行或普通ref写。

## 实际前置
沿原真实fixture producer：固定tokenizers wheel、7valid+2invalid、原inspect、完整42成员名单以CONFIG精确数组为准，producer源码不改。
该fixture是qualification-only，不声称production model绑定或本任务神经网络实验。
现有 hepta_ci_runtime_binaries.py 明确 core/app-server 调用四个跨crate二进制；正常Linux full-CI另外预建sandbox。
新RuntimeBinaries用同一 Cargo metadata 和四个 cargo build --locked 的 compiler-artifact 接出5个真实路径：
codex、codex-code-mode-host、test_stdio_server、test_streamable_http_server、codex-linux-sandbox。
两种dash/underscore环境键和HEPTA实际codex键明确设置；不修改Cargo.lock或feature。
每helper完整SHA/大小/物理身份被读回，单件上限沿V7真实修订为2GiB，源码不携带执行文件。

## Cargo正常重建的范围
普通nextest可能重建相同target路径的非测试helper；新控制器明确保各phase前后全文件pin及changed标记。
阶段开始需与最近已记录文件相同；阶段结束可记录正常Cargo新产物而不虚报初始二进制逐字不变。
整个TEST序列的源/锁/路径/所属Cargo target保持固定。它不是每次进程exec的二进制取证监控。
因此结果资格绑定被测源码和实际正常构建流程；不把最后helper字节倒推成所有先前测试使用的同一字节。

## 有真实覆盖的FMT
原format.py完整1300行已读，changed_paths(--base)会合并基准之后的committed paths与正常dirty/untracked。
4fc59d→327f19完整compare为7线性提交、16路径，其中9个Rust路径：
- codex-rs/app-server/src/request_processors/catalog_processor.rs
- codex-rs/app-server/tests/suite/v2/mod.rs
- codex-rs/app-server/tests/suite/v2/skills_config_profile_tests.rs
- codex-rs/cli/tests/mcp_add_remove.rs
- codex-rs/core/src/config/edit/document_helpers.rs
- codex-rs/exec-server/src/connection.rs
- codex-rs/exec-server/src/connection_termination_tests.rs
- codex-rs/hepta-authbus/src/settlement_snapshot_tests.rs
- codex-rs/protocol/src/openai_models.rs
额外AuthBus settlement_snapshot_tests.rs来自正常基准范围，明确纳入FMT；其历史测试结果不替本次full suite。
README/YAML/JSON/research prose仍经过原formatter语言选择，不人为删路径或手改源码。
FIX只允许五crate原有tracked Rust；FMT只允许9固定Rust路径加实际FIX变化。
完整前后内容、原Git before、全部diff/状态均保留。已提交9路径确保FMT不是干净HEAD的空操作。
原工具若意外报告No changed files，owner拒绝将其视作格式化覆盖。

## 首错、未知与保全
沿已审V5 Evidence/双流process owner，完整stdout/stderr、每command INTENT/RETURN、owned group退出/双EOF、原工具非零均保。
每个TEST各有独立原始JUnit；旧JUnit的before身份、after身份与实际刷新明确记录，compile失败时不把上阶段文件当新结果。
首个门失败即停，不执行后门或重试；失败现场source和fixture前缀在剩余预算内继续读，保原首错及次错。
源/配置/worker pin的after复验保留；8GiB是per-process AS而非aggregate；逃逸PGID不冒称已穷尽证明。
setup阶段在owner之前，完整正常日志由GitHub保存；若setup失败且owner未启动，不虚构RESULT或门禁通过。
聚合证据上限、超限已写前缀、最终结果保留余量均明确；不通过删日志/缩小测试菜单取得PASS。

## 源版本与发布
5个旧V5控制全文作为before，7个新控制全文与逐字diff一并保留，validation_io.py原字未变。
每个新运行模块少于500行；SOURCE_STAGE_PLAN列出每次<500新增行的可审普通提交单元。
LAUNCH.template的source_commit仅由Root在完整source staging成功后绑定真实40hex父提交；当前模板不是可派发请求。
根审前不安装、不做AST/import、不执行Rust/CI/H/模型。本文所有界均为合同，未声称实际资源准入或测试成功。
