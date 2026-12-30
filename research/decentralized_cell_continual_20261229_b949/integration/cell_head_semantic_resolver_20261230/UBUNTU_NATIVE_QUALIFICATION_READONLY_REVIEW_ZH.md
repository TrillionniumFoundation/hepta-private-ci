# 独立 Ubuntu GitHub-hosted 资格路线：只读可行性核查

## 结论与范围

固定读取 `3203dd6426d298c3fe6efedd87f31b9f3ee4725f` 的工作流、toolchain、justfile、runner setup、nextest 和 package 依赖。工程上可以为下一固定统一源安排独立的 `ubuntu-24.04` source-head 资格任务，限定新增 semantic consumer 与直接受影响的 publication 回归；它不依赖断开的 h tunnel 或 Mac 目录。

本审查没有创建、编辑、触发或重跑 workflow，没有检查组织 Actions 配额/策略是否最终允许此次执行，也没有取得任何 Ubuntu native 结果。Mac e468 原六阶段唯一派发 key 和未知回执保持不动。GitHub-hosted 的新源验证不能替代原派发对账，也不是四 seed 科学实验、训练质量或收益证明。

## 仓库已有支持及不能直接照搬的部分

[工作流策略](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3203dd6426d298c3fe6efedd87f31b9f3ee4725f/.github/workflows/README.md) 明确：scoped Hepta native 测试在精确 source head 执行；它不证明后来 main 的合并版本。PR 的通用 Bazel 和 Cargo merge 检查仍另有职责，本路线不替换它们。

blocking-ci.yml 的 Hepta native shard 已使用 ubuntu-24.04、2 个 Cargo build jobs、关闭 incremental 和 debug symbols、原 just/nextest、实际 V8 准备和日志上传。hepta-artifact-storage.yml、hepta-objective-product-composition.yml 也有 hosted Ubuntu owner/Agentd 资格先例。

现有 blocking-ci 只在 PR 或 main push 自动触发；研究分支普通 push 不会自动获得这一 job。部分旧 deep qualification 仍直接调用 cargo test，与当前 AGENTS 的 just test 要求不一致，不照搬。hepta-artifact-storage 的手动入口只从 PR 字段取 SOURCE_SHA/BASE_SHA，非 PR dispatch 可能为空并被其绑定检查拒绝；不能把这个现有文件的存在当成可直接手动成功执行的证明。

## 最小新增源码测试批次

就已读 3203 的改变，三个 target 覆盖新 resolver 和被提取的真实 published-head consumer。可在一条 Cargo/nextest 调用中共享编译：

```sh
just test --locked -p codex-hepta-agentd \
  --test cell_head_semantics \
  --test cell_head_publication \
  --test cell_head_campaign_publication
```

root 就绪的下一固定源可能包含第 20 项或 provider/config 新回归；必须先读取那一 SHA 的真实 target，再将其加入明确清单，不能预报不存在的测试名或数量。若后继确实改变 hepta-neuron 的 generation/config 生产代码，增加：

```sh
just test --locked -p codex-hepta-neuron
```

这三个 semantic/publication target 是实际 artifact owner/CURRENT/bundle/数值 consumer 夹具，不要求先构建 codex CLI。native_turn_replay 是另一目标，它要求同源 source-built codex；本最小批次不把这个尚未执行的条件混入，也不把已通过其他目标算成 Replay 通过。

不运行全 workspace、all-features 或无关 scientific job，不改源代码来缩减 workspace。保留原 Cargo.lock、完整 codex-rs 工作区、根 justfile/scripts、docs/include/fixture 和 patches；若用正常 sparse checkout，要覆盖实际编译资源，不能再省略 include_str 依赖。

## 原有固定工具和 runner 前置

| 项目 | 现有固定值/来源 |
| --- | --- |
| Runner | ubuntu-24.04；blocking-ci native shard 与 deep qualification 均已有 |
| Rust | codex-rs/rust-toolchain.toml 固定 1.96.0，components 为 clippy/rustfmt/rust-src |
| Rust action | dtolnay/rust-toolchain@d86e0fa8f147d6539442c26a61ebba8becc19489，rust-ci 使用的 1.96.0 pin |
| Checkout | actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd；精确 source SHA，persist-credentials:false |
| 测试工具 action | taiki-e/install-action@44c6d64aa62cd779e873306675c7a58e86d6d532 |
| 测试工具版本 | just@1.51.0,nextest@0.9.103，沿用 blocking-ci 的固定值 |
| DotSlash | facebook/install-dotslash@1e4e7b3e07eaca387acb98f1d4720e0bee8dbb6a；既有 setup 将其安装至稳定 /usr/local/bin |
| Upload | actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02，blocking-ci 使用的 pin |
| 系统前置 | build-essential、bubblewrap、libcap-dev、pkg-config；原 Linux native job 启用 unprivileged user namespaces，并处理 Ubuntu AppArmor userns 开关 |
| 构建环境 | CARGO_BUILD_JOBS=2；CARGO_INCREMENTAL=0；CARGO_PROFILE_DEV_DEBUG=0；CARGO_PROFILE_TEST_DEBUG=0 |
| Git dependencies | setup-ci-tools 设置 CARGO_NET_GIT_FETCH_WITH_CLI=true |
| Python | 原 scripts 需要 Python 3.11+ 的 tomllib；应实际记录 python3 --version，不能换为未验证简化脚本 |

只调用 setup-ci 会安装 just 和 DotSlash，但不安装 nextest；因此仍需显式固定 nextest。也可直接复用 blocking-ci 的安装步骤。不要把 Mac 的 just1.58/nextest0.9.146 冒写成现有 CI pin。

根 justfile 实际设置工作目录为 codex-rs，test recipe 通过 scripts/run-nextest.py 执行 cargo nextest run --no-fail-fast，固定 RUST_MIN_STACK=8388608 和 NEXTEST_PROFILE=local。局部 metadata 优化不改变 Cargo 编译目标和特性。

原 nextest default/local 是 30 秒 period、terminate-after=2、重试1次；已有专属 durable-capacity overrides 保留。不要为新源码扩展单测试时限或跳过原超时用例。CI job 的冷构建总时限与单测试 watchdog 分开；blocking-ci 已有 120 分钟冷构建 shard 的先例，但不能保证本次 hosted runner 实际耗时。

## V8 是 Agentd 的真实依赖前置

Agentd 依赖 codex-app-server，并有 worker 等实际 dev-dependencies，不能假定这是纯小型数学 crate。必须使用原 scripts/hepta_ci_v8.py，在 CODEX_REPO_ROOT 和 PYTHONPATH=scripts、GITHUB_ENV 正确设置下准备一对经过 SHA256 校验的 archive/bindings；脚本按实际 rustc host 与 Cargo.lock 解析，不能仅设置一个覆盖变量。

该精确 Cargo.lock 的 v8 为 150.4.0。已经只读查询 [OpenAI 官方 release](https://github.com/openai/codex/releases/tag/rusty-v8-v150.4.0)，实际返回非 draft 的 prerelease，包含 x86_64-unknown-linux-gnu 所需三个资产：

| 资产 | Release 元数据大小 | 元数据 SHA256 |
| --- | ---: | --- |
| librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz | 29366352 | a35c75d1f26e6a983885a45b33490a4ebe54f05050568b32b89cfb421b30b583 |
| src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs | 39884 | 7727826ae479bdb645e807239fb12d1f8e2e23de7a6cf16f5ee592690d1d8506 |
| rusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.sha256 | 262 | 6774b42c9424c098c72a805c08d4e94be17c591cf02b1dc2633060255a8a61be |

这里确认的是 release API 元数据存在，没有下载并自行验算上述字节。真实 CI 的既有 resolver 会检查 checksum 清单恰好覆盖两文件、下载后实际计算 SHA256，再同时设置 RUSTY_V8_ARCHIVE/RUSTY_V8_SRC_BINDING_PATH。原代码不会用空库或临时 binding 代替。

## 身份与结果保留

源任务应仅绑定最终统一 research 分支的精确 commit/tree，并限制真实改动路径。不能仅匹配一个宽 research/** 模式就把所有研究实验重跑。source-head 结果不宣称 tested merge；本次不构造 synthetic merge。

原 scripts/hepta_ci_exec.py 可记录精确 HEAD/tree/parents、干净源码、命令、开始/结束、日志和退出码。使用时需设置 SOURCE_SHA、TESTED_SHA 为同一准确 SHA，HEPTA_CI_LANE=source-head，输出在 RUNNER_TEMP 而非 Git checkout。minimum-tests 应非零并核对实际测试列表/summary；编译成功但无测试执行不算通过。该 wrapper 有独立总时间上界，应与批准的 job 冷构建范围一致，不改变 nextest 单测时限。

保留原 stdout/stderr 或 wrapper 原始 log、JSON、JUnit、Cargo.lock/MODULE.bazel.lock SHA、工具版本、runner OS/CPU/磁盘观测和 before/after tracked diff；always 上传失败日志。未知/中断/running 不写成 passed，且输出目录不能使执行前后源码身份发生变化。Linux 新结果只归该准确 commit，不覆盖 Mac 原 e468 回执。

现有 .github/scripts/hepta_runner_disk.py 仅在 GitHub-hosted Linux 清理已列出的可再安装 SDK，并保留工作区/缓存保护检查和最少 6 GiB 空间门。若复用须保持原保护逻辑，不能将它转用到用户 Mac；只读前后磁盘记录也应保留。

本批无锁变化时不重新生成锁。未来真实依赖变更仍须按 AGENTS 运行既有 Bazel lock gate。CI 检查本身不做自动 fix/推送；开发分支按原规则在必要测试后 scoped just fix/just fmt 收尾。

## 精确核查源

| 路径 | Git blob |
| --- | --- |
| .github/workflows/README.md | fc12b78ae36d6b14baecf4b188490f85f3c59bdc |
| .github/workflows/blocking-ci.yml | a37c11e515baeaf8f10ca149d7244e471c8a23ea |
| .github/workflows/hepta-artifact-storage.yml | b6e05d76c3ee4b5e94994937bef77278bb6a1c22 |
| .github/workflows/hepta-objective-product-composition.yml | cb8ccf4b403aef6aef4825930e4a4a1c5d67cc1c |
| .github/workflows/rust-ci.yml | 21f1393d5e1ab6b22d64977edf580c6018dac6db |
| .github/actions/setup-ci/action.yml | ccd232e35fde522d8cf55d6aa5af572c08bad75e |
| .github/actions/setup-ci-tools/action.yml | ecb26b73caab18887fccef990bfc269ea75058f4 |
| codex-rs/rust-toolchain.toml | 917d2492264a35bc9c0feaef41878d8825870866 |
| justfile | a215a76cf407ace9715bca39c20497014e7dd4dc |
| scripts/run-nextest.py | 1ed63abe84267b320cbfb0123a70aac5507f4595 |
| codex-rs/.config/nextest.toml | b4d157a15341bce7a32d6a1eb7003787d3ede138 |
| scripts/hepta_ci_v8.py | ec37399ea946a839e6161f3076eff3c291b52091 |
| scripts/codex_package/v8.py | 66ecb6351e870a44c9a2d1694ad3eb0dc32365a2 |
| scripts/hepta_ci_exec.py | c9434b3a4afb31f80e323d543936386a2fa738de |
| .github/scripts/hepta_runner_disk.py | 4729a895f3ea317f43036ec9f39d8e6de8cbb36e |
