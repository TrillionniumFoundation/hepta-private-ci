# 外部 MCP → Cell 固定源码原生资格对象

## 固定对象与状态

生产源码固定为 `3c3f6e5d33ebc24fe9e3347aceacf2fe3a135707`，
tree `567eaf3f307458c704233ea5f994e9f074ecbf75`。
相对 42ca 的 27 个路径（24 Rust、3 文档）保持原文。本对象只新增五件：
独立 workflow、driver、编排控制、请求 JSON、本说明。

实际 event commit 必须直接以 3c3 为唯一父提交，Git name-status 差量必须恰好是这五个新增路径。
发布到 review 分支不触发；唯一激活分支为
`research/hepta-external-mcp-qualification-20261230-b949`，由 root 单独决定激活。
请求和说明不是运行收据。

计划 **26 项 Rust**：新解析 4、新外部宿主 4、原完整 Native Q24 18。
CLI build 与编排的 12 项 Python 控制分别计数。实际数量只能由本次原始日志确认。

## 完整命令及顺序

以下工作目录为仓库 `codex-rs`。测试均经原 `just test`，保持原 local profile、
重试、超时、无 fail-fast 及 nextest 每项独立进程。

1. `just test --locked -p codex-hepta-neuron --lib trajectory_external_mcp::tests:: --test-threads=1`
2. `cargo build --locked -p codex-cli --bin codex`
3. `env HEPTA_COGNITIVE_TEST_CODEX_EXE=<本次实际构建并复验的绝对路径> just test --locked -p codex-hepta-agentd --test external_mcp_cell --test-threads=1`
4. `env HEPTA_COGNITIVE_TEST_CODEX_EXE=<同一实际构建并复验的绝对路径> just test --locked -p codex-hepta-agentd --test native_q24_encoder --test-threads=1`

同源 CLI 位于受控的 `CARGO_TARGET_DIR/debug/codex`，真实源码、Cargo lock、
内容摘要及 inode/mtime 写入收据。两个宿主目标分别在使用前后复验。
构建未准入或文件变化，相关目标明确 not_started，不借用别的构建。
编译 exit 0 不计测试或模型成功。

在剩余共同预算内，一项解析／测试失败不隐藏其他独立阶段。
四阶段全部严格准入后才依序执行：

- `just fix --locked -p codex-hepta-neuron -p codex-hepta-agentd -p codex-hepta-infer-worker-host`
- `just fmt --base 42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c`

42ca 是本批外部改动之前的真实基底，格式范围包括已经提交的本批源码。
fix/fmt 后不再测试；完整 patch 与变更文件身份保留，不自动 commit/push，也不称已复测。

## 精确测试范围及原失败

新增外部目标四项：

- `actual_external_mcp_trains_one_row_through_separate_q24_and_dual_cell_owners`
- `actual_external_zero_calls_refuse_a_training_observation`
- `actual_external_multiple_calls_refuse_subset_selection`
- `actual_external_failed_call_refuses_a_successful_label`

原 Native Q24 全目标由真实源码计为：

| 模块 | 项数 | 真实覆盖 |
|---|---:|---|
| owner_tests | 10 | current bundle/head、权重正文、选择及资格失效 |
| physical_tests | 1 | 原 Native 输入、双矩阵、FinalUse/WAL、dual owner |
| adoption_tests | 3 | 原两 owner 采用、下一请求、分别撤销两来源 |
| mcp_training_tests | 4 | 原 Native MCP 正例和零／多／失败拒绝 |

请求及 driver 明列全部 26 个函数名和对应 binary。原完整 Native 命令不加函数过滤。
原 MCP 测试不删除、skip、xfail，不改 Worker 名称或工具路由权限。
CI11 source `1526946...` / run `52884739967` / job `163721927327` 的原失败不改写。
即使新增外部四项成功，也不把原 Worker MCP 路径标为闭合。
任何原目标失败，整体资格仍失败或未完成，最终 fix/fmt 不启动。

## 执行证据、预算与兼容

复用原 `hepta_ci_exec.py` 的真实退出、clean source identity 和原始日志。
每个测试阶段要求收据所属日志实际长度与 SHA-256 相同、单个 local nextest run、
正确顺序的 Starting/Summary、指定单 binary、完整预期函数集合各一次 PASS、精确数量、
退出成功。错误、重试、flaky、timeout、缺项／额外项、错 binary 和陈旧日志都不能准入。
这是固定命令的执行证据核对，不是认证任意日志程序的密码学方案。

JUnit 不是必需证据；原 runner 实际产生时才作为附加原件复制，不伪造或复用陈旧报告。
110 分钟单调总预算包括 setup、全部测试/build 和最终处理；job 120 分钟留证。
保留原单命令 64 MiB 输出界和真实进程组退出收据。依赖安装、编译、解析控制、
真实模型／MCP 调用、编码与 Cell 提案各自记录，不把安装或历史 Encoder 成本算成新 PoUW。
这些费用仍不是端到端训练收益测量。

本编排改自固定 `3a173352f87f8c5bde268c4adddf4d8c456e1ac0` 的组件编排。
3c3 的以下原件在 run 前核工作树正文与 HEAD blob，全部保持：

| 原件 | Git blob |
|---|---|
| .github/workflows/hepta-cell-continual-ubuntu-qualification.yml | 43b7603d343ed950afc475d18a4b8b490411e127 |
| scripts/hepta_cell_ubuntu_qualification.py | b381dec2c2dc57ca1ba8085709172495ee9673dd |
| scripts/hepta_ci_exec.py | c9434b3a4afb31f80e323d543936386a2fa738de |
| scripts/run-nextest.py | 1ed63abe84267b320cbfb0123a70aac5507f4595 |
| scripts/format.py | 4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb |
| justfile | a215a76cf407ace9715bca39c20497014e7dd4dc |

沿用原 workspace/include/fixtures、Cargo/Bazel locks、Ubuntu 24.04、
Rust 1.96.0、just 1.51.0、nextest 0.9.103、uv 0.11.3、
原 action commits 与 V8 校验脚本。不新增依赖或精简 manifest，
不改原完整资格和正在执行的 42ca 组件对象。
独审正文及 27 路径源索引另存 docs-only 分支，不加入本五文件对象。

## 资格之外的边界

新正例是真实 ordinary App Server effect owner 的公开 MCP 请求／结果、
实际治理收据、独立 Source/Memory/Replay、选定双矩阵、FinalUse/WAL、
原 dual gate 和可写 Cell owner。没有赋予 model-only Worker 工具执行权。
治理 fixture 明确为 **Shadow**；teacher SSE、参数矩阵和权威材料是测试材料，
不能证明预训练质量、任务收益、Enforce 部署或用户权限。

新外部正例止于 proposal，不宣称外部 publication/adoption/下一请求闭环。
本批不是 workspace、原七阶段或全部 MCP 路径的完整资格。
App Server observed-turn 既有四项和 adoption 三项由另一固定 42ca 对象独立验证；
不能用本次依赖编译代替那四项测试。

公开投影仅去除 result 顶层及 content 块根部 `_meta`；
arguments、structuredContent 和嵌套业务 JSON 保留。
冻结源码首行的笼统措辞不应解释为全面脱敏，公开内容本身也不证明无敏感信息。

已有新回归覆盖成功后真实撤销并拒绝后用，以及原非 dual host 拒绝。
尚未把新外部回归的撤销精确插入 prepare 后、首次物理投影前，
也未另作同 owner source revision 替换；这些留为后继独立回归，
不改变本次固定源，不把静态阅读称作执行通过。
