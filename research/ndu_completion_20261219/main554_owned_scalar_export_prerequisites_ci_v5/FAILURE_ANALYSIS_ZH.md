# V3 原始失败的前置依赖诊断

状态：只读保存数据和固定源码审阅。没有重跑原 CI、测试、fixture 或模型。

## 原始运行

- run 53277051667；job 164990857742。
- 原 artifact ZIP 9178994 B / SHA256 5653124c9d86668bc6296cbf3ab2e787fdb7cd061ae8a86b12af93507eb3010e，共 250 个成员。
- Library：libfile_fde3_f-b635593e8ec08191aa28c32ccf565525_8da960a3c0b48191a74898256d846263。
- Root 完整保存件核对 920 项，已发布 research commit 2825a842（此处仅引用 Root 提供的缩写，不据此前缀构造完整 SHA）。
- 本次作者完整读同一 ZIP、核完整 SHA，并解析原 RESULT、JUnit 与完整外层 stderr；没有下载另一 artifact 或制造新终态。

原 just test 返回 100，只有 TEST entered，FIX/FMT 均未进入。JUnit 记录 1054 个运行病例，23 failures、0 errors；1031 项通过。原 nextest 另报告 35 skipped。23 个失败均有原 failure 与原 rerunFailure。四个新增 scalar_export 回归已经通过，整体测试失败仍不变。

## 十二项 fixture 缺失

共同真实调用链为 canonical_generation 的 start_with_memory_reservation → GenerationFixture::load。固定 main554：
- objective_memory_canonical_generation_tests.rs blob acf28a0da693c0f15b167c81abd6d0761a72f438。
- objective_memory_canonical_generation_fixture.rs blob 16be1f96dd0824a78ad12f4d1ca10198d7d9932f。

后者首先读取 HEPTA_CANONICAL_GENERATION_QUALIFICATION_INPUT 和 HEPTA_CANONICAL_GENERATION_QUALIFICATION_SHA256，随后对真实文件、三 assets、实际 Python/producer/manifest 进行原严格检查。原十二项两次尝试均报 “environment variable not found”。该通用错误单独不能断言两个名字中的具体首次缺项；原 V3 workflow/controller 没有生成或注入两者，是已读源码事实。

完整固定 blocking-ci.yml blob ade68b778448f5c2cb92abcdd1deb803bf10405c 原本有显式 Prepare canonical Agentd fixture inputs 步骤，调用原 hia/prepare_agentd_fixture_inputs.py。V3 自定义入口未包含此正常前置。正确修复是执行原完整 producer，而不是给空文件/假 SHA、改变 fixture loader、跳过十二项或移除身份检查。

## 十一项真实 codex 缺失

十个 agentd native terminal integration 病例及一个 infer-worker-host 真实 app-server 病例寻找 codex。原 utils/cargo-bin/src/lib.rs blob 10b2bf6ea20dea2b1f588cf52b437c3c8773bbb1 先用声明环境，再检查实际测试 executable 相邻目录。日志明确目标 validation/codex-rs/target/debug/codex 不存在。

固定 scripts/hepta_ci_runtime_binaries.py blob 96ddaaa079d549c89335b9af5868105df4c23be6 已将 infer-worker-host 的跨包 runtime binary 依赖列为 codex，owner 为 codex-cli/cli/Cargo.toml。标准命令是 cargo build --locked -p codex-cli --bin codex --message-format=json-render-diagnostics。它从 cargo metadata 与真实 compiler-artifact 接 executable、SHA，再生成 CARGO_BIN_EXE_codex / HEPTA_COGNITIVE_TEST_CODEX_EXE。V3 只执行两 crate 的 just test，未执行该前置，不会因为选择了消费者 tests 就自动构建另一个 package 的 bin。

原 scripts/run-nextest.py blob d6c66d5de62b45279bd88ba1f58b4fcdf6e7ef9d 只负责原 metadata 策略和正常 nextest 调用，不含这两项准备。不得修改它的选择或 retries 来掩盖失败。

## 最小正确后继

1. 固定原完整 main554 checkout 和十个已审后像；保留真实 staged dirty diff。
2. 在 STAGED 后受控运行原 fixture producer；保存完整输出/归档，实际读取后才绑定环境。
3. 正常 metadata 与 locked codex-cli build；从实际 artifact identity 和完整文件 hash 绑定消费者。
4. 原两 crate TEST、原 agentd FIX、原 fmt 及全部原预算不变。准备后/TEST 前后严格核同来源。
5. 不直接调用 hepta_ci_dependencies.py --run，因为其 clean HEAD 前提与本任务真实 dirty 验证合同不同；复用正常实际协议不等于取消那个标准入口的守卫。

新 V5 只关闭“自定义控制遗漏已存在标准前置”的实现缺口。尚未实际证实 wheel 网络、冷 build 资源、完整测试或正常后处理会成功；不将此源码当运行通过。原 H/Colab UNKNOWN、V3 失败和独立 V4 actual 均不改变。
