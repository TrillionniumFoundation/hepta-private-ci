# 普通任务入口的实际动作评估

[此前的候选](FORECAST_JOIN.md) · [五份改动与启动测试的身份](host_selection.json) · [独立核对程序](host_selection.py)

**本次修复了启动组合检查和显式 Cell 分支的评估选择。** 测试中，同一份合法的预置材料原来可以在没有取得动作评估端口时使 Cell 提交一次并进入 Ready。现在同样的输入在首次提交前被拒绝。另有一项让实际 Cell 将原动作 A 改成 B，确认评估端恰好收到一次 B 的真实绑定，最后准备的动作也是 B。

## 哪些地方变了

1. [config.rs](../../codex-rs/hepta-agentd/src/config.rs) 和 [runtime.rs](../../codex-rs/hepta-agentd/src/runtime.rs) 补齐[来源版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/68d5180bbc9602e38489528eb76b3cc565b6a800)的配置检查、入口调用和测试注册。原来按模块名取文件时遗漏了这两处接线。保留本分支原有的学习运行时。检查先于运行时取走服务、创建套接字或启动后台工作。
2. 配置同时含有 runner 和 invocation provider 时继续后面的检查。两者同时未装也保留原检查，单独启用的策略宿主仍可单独配置。只传一方立即报缺失的组件。五项[启动测试](../../codex-rs/hepta-agentd/src/intelligence_startup_tests.rs)逐项比较启动前后文件与目录、检查套接字不存在并重取原写锁。完整组合只验证能到达下一个已有配置条件。
3. [显式入口](../../codex-rs/hepta-agentd/src/intelligence_ingress.rs)沿用身份、代次、运行围栏和主体作用域校验。明确选择 CommittedCell 时，提供方若返回空端口，会得到 `agentd.intelligence.selected_evaluation_required`。此前只覆盖了返回错误的情况。默认 Supplied 以及低层准备接口的兼容行为保留。
4. 在 [host_path](../../codex-rs/hepta-agentd/src/intelligence_host_path_tests.rs) 中，提交后按真实编译上下文和选中项取得材料。核对运行、目标、快照、上下文回执、合法集合及实际选中项。测试复用了[按需签发的测试评估者](../../codex-rs/hepta-agentd/src/intelligence_selected_evaluation_tests.rs)。一个成功用例完全没有预置材料。另一个用例保留 A 的有效材料，实际选择 B，并共用一次激活的评估身份。运行时在调用已打开的端口时仍可能遇到失败。此时此前的 Cell 提交可保留，不能据此认定已经采用。

**兼容性影响。** [当前命令行](../../codex-rs/hepta-agentd/src/main.rs)的三项 `--intelligence-authority-*` 参数只能安装 runner。仅由这些参数组成的配置现在会在启动时被拒绝。普通默认配置没有自动安装新的提供方。该版本的生产任务仍需要有权宿主传入真实的七方输入、决策与评估所有者、可用的授权和记录。本轮没有由守护进程自行签发独立证明。外部样本 B 的独立打分与这里验证动作 B 的身份属于两个不同问题。

## 逐阶段检查

基线 [78eb0693](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/78eb06933a5efba626910c22e210fafa5b52a2b7)，构建前复核了 10,577 个常规构建文件。中间两项研究提交未改动 Rust 树。Rust 1.96.0，nextest 0.9.154，锁定依赖与匹配的 V8 预构建，单编译任务和单测试线程，不重试。

| 阶段 | 实际结果 |
|---|---|
| 只接入配置与启动 | cargo check --tests 成功，定向 10/10 |
| 新测试初版配旧入口 | 5/7。A、B 两份测试材料各自取时间导致评估者认证字段不一致，另有空端口仍被接受 |
| 共用激活时间，旧入口 | 6/7。唯一失败是空端口，意外返回 Ready，已提交 1 次 |
| 修改入口后 | 41/41，其中含原 5 项启动、6 项宿主和 1 项持久化代次用例 |
| Agentd 整包 | 401/401，另 12 项默认跳过。此前 394 的计数不含 5 项启动测试和此次新增的 2 项 |

测试后执行了限于 Agentd 的 just fix，排除两份无关自动修改。随后在独立索引对所改文件执行 just fmt。五个发布文件均与测试时逐字节相同，未再次运行测试。静态检查仍报告已有警告。

测试覆盖受控宿主内部的真实提交、动作生成、上下文编译和证据核对。外部打分者、模型来源仍有测试构造。没有测量生产请求的延迟和质量，也没有把这轮验证折算为七类 Cell 的净收益或多代自我改进。

## 可重放的差分

在本提交的两个全新检出副本中运行。旧入口副本只替换 `intelligence_ingress.rs` 为上面基线版本，保留同样的配置检查和新测试。按[此处](FORECAST_JOIN.md)准备环境和 V8。命令分别在对应副本的 `codex-rs` 下执行。日志放在检出副本外，禁用着色。第一条命令预期报告非零退出及上述唯一失败。后三条在修复副本中执行，最终摘要应与[记录](host_selection.json)完全一致。

~~~bash
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TERM_COLOR=never NEXTEST_TEST_THREADS=1 NEXTEST_RETRIES=0
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1 host_path canonical_runner_uses_the_durable_running_generation_and_fence >"$D/control" 2>&1

just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1 intelligence_startup_tests host_path canonical_runner_uses_the_durable_running_generation_and_fence selected_evaluation >"$D/focused" 2>&1
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1 >"$D/all" 2>&1
python3 -B -S ../research/seven_cell_robust_credit/host_selection.py hepta-agentd/src "$D/control" "$D/focused" "$D/all" | cmp - ../research/seven_cell_robust_credit/host_selection.json
~~~
