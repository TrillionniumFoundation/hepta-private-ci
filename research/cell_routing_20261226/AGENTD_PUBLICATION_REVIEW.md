# 宿主发布入口及两条工程分支的核验

本记录锁定主线 f037cdc0 的合并树。后续主线的变更需要另外核验。完整提交、树、起止时间和各项测试摘要保存在 [agentd_review18.json](agentd_review18.json)。下述操作均使用独立分支。没有修改原 PR，也没有将本地检查标记成远端成功。

## 宿主可以显式接入什么

源码实现见 [cdae1c16 的入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cdae1c166855a40e11fb99e59db673b31e4a1381/codex-rs/hepta-agentd/src/intelligence_ingress_publication.rs)。宿主可通过 AgentdIntelligenceInvocationV1::published_provider_with_product 提供请求、效用、神经元、提示、直觉、上下文和评估七类读取器。目标信封、配置和上下文来自同一个经过认证的发布对象。组装前检查记录对应性和当前提示注册表，组装后再次读注册表。沿用原有截止时间与受限工作线程。此接口不会为普通记录自行构造授权，也不会自动把安装包接到外部服务。

[产品入口测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f950f5753215e301cae6dfa38efbb3d181472c8/codex-rs/hepta-agentd/src/objective_publication_provider_tests.rs)使用开发环境的签名材料。两次同一请求进入观察器，第二次为幂等重放。两次都停在未就绪，权限保持拒绝。撤回注册后第三次被拒，观察数仍为二，暂存数为零，没有运行状态。测试没有演示第三方服务同意训练、工作产物被独立主体消费或外部撤回后模型已遗忘。生产路径继续关闭。

## 编译、行为和撤回

|主线|源码 / 集成|Neuron 通过 / 跳过|Agentd 与学习账本通过 / 跳过|附加功能筛选通过 / 跳过|
|---|---|---:|---:|---:|
|32528c19|660aefdd / 67fa3679|471 / 2|649 / 7|3 / 405 和 16 / 4|
|26686f18|ebf6c4f4 / d528284f|473 / 2|649 / 7|3 / 405 和 16 / 4|
|f037cdc0|3f950f57 / ddf5905f|沿用相同 Rust 树|沿用相同 Rust 树|沿用相同 Rust 树|

源码路径编译。测试所用 codex-rs 目录树在两条工程路径逐次一致。最后一轮主线增加 56 个路径，没有改动 Rust 树和检查工作流，故未把同一批 Rust 结果再计一次。两次编译均在 Agentd 产品测试前构建 CLI 并在产品测试和 Clippy 之后复验同一 CLI 字节。对这三个库分别运行 all-targets Clippy，依赖不参与，警告视为错误。附加功能是显式筛选，不计入默认套件的通过数。

在原磁盘临时目录有过启动测试超时。新试次使用进程所有者独占的 0700 临时目录，位于 Linux tmpfs，未改产品持久化、超时参数或断言。该结果不能推断磁盘等候时间或断电持久性。示例复查命令在源码提交的 codex-rs 下执行，要求已有离线依赖、rustup 工具链、just 和 nextest。

```bash
set -eu
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
export CARGO_TARGET_DIR="$(pwd)/target"
export TMPDIR="$(mktemp -d /tmp/hepta-qualification.XXXXXXXX)"
export TMP="$TMPDIR" TEMP="$TMPDIR" HEPTA_TEST_SOCKET_TMPDIR="$TMPDIR"
export CARGO_BIN_EXE_codex="$CARGO_TARGET_DIR/debug/codex"
just test --locked --offline -p codex-hepta-neuron --test-threads 1 --retries 0
cargo clippy --locked --offline -p codex-hepta-neuron --all-targets --no-deps -- -D warnings
cargo build --locked --offline -p codex-cli --bin codex
sha256sum "$CARGO_BIN_EXE_codex" > "$TMPDIR/cli.sha"
just test --locked --offline -p codex-hepta-agentd -p codex-hepta-learning-ledger --test-threads 1 --retries 0
sha256sum -c "$TMPDIR/cli.sha"
just test --locked --offline -p codex-hepta-agentd --features qualification-cognitive-write --lib runtime::tests::qualification_ --test-threads 1 --retries 0
just test --locked --offline -p codex-hepta-agentd --features qualification-cognitive-write --test cognitive_product_e2e --test plasticity_process_e2e --test runtime_codex_product_e2e --test supervised_two_agents --test supervisord_product_e2e --test queue_capacity_product --test-threads 1 --retries 0
cargo clippy --locked --offline --no-deps -p codex-hepta-agentd -p codex-hepta-learning-ledger --all-targets -- -D warnings
sha256sum -c "$TMPDIR/cli.sha"
```

## 检查失败的逐项归因

* [#8823](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8823) 的 9d03b7c1 在任务 162201329289 报告 observed_text_ingress_test_support.rs 多出一个产品调用者。独立分支已有仅 Unix 测试编译的约束。保持产品调用者清单不变，调用者自测和全集核验均通过。任务 162177471938 的冻结基线与当时活动合并基线不同。这里用固定父提交重新计算合并树。
* [#8838](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8838) 的 4c70ce17 在任务 162313340333 把三份 BUILD.json 交给 Starlark 格式器。独立树使用已有路径筛选并保留真正的 Bazel 输入。格式范围测试 40 项、整仓 just fmt-check 与按基线格式核验均通过。#8824 和 #8836 另有同类格式失败，未将其候选提交当作本次受测树。
* 两个原生检查分片 162201329043、162313340195 返回 124。本次覆盖的是上述所选产品包，未替代整个分片。Windows Bazel、依赖策略、拼写和其他远端结果仍需各自的同环境记录。cargo shear 返回成功但有 14 个警告。
* 两条工程树各自运行了映射、两种文档模式、派生状态、模块注册和三类测试，共 16 个步骤。源码树另有 8 个步骤，包括历史归档回放的 575 项核验。回放不产生新的模型实测。整仓格式单独执行。扩展检查覆盖 16 个步骤，首次打包测试因未设置 CODEX_REPO_ROOT 导入失败。按 .github/actions/setup-ci/action.yml 和 justfile 设置后全部返回 0，其中打包测试 15 项。README 无目录标记，目录步骤跳过实际核对。
* 映射工具明确仅证明源码定位和声明证据。状态中外部证明租约为零。上述核验均不证明生产准入或模型能力增益。
