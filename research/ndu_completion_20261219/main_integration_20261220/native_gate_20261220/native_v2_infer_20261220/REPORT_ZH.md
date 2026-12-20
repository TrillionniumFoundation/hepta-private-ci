# 固定 054cc：两包原生门完整结果

本次未插桩门 **失败**：329 项实际执行，325 PASS、2 FAIL、2 TIMEOUT，另有 1 项 skipped。nextest 与原 `just test` 的原始返回码均为 100，外层 native job 也为 100。没有修改 60 秒 watchdog、断言、筛选、线程数或重试次数；没有重新执行本次门来替换失败。

## 源码与实际执行

固定源码为 `054cc78a4c32295b627f464f465b5c44ebefd54d`，tree 为 `f060280a92bba94f7b4be2ef5ddb76e6cba2e198`。493 项 Rust/Cargo/运行配置输入、Cargo.lock、已实际构建的 codex helper 及原 nextest launcher 在执行前后核对一致，工作树保持干净。完整输入清单引用上一阶段的 [SOURCE_MANIFEST.json](../native_v2_helper_20261220/SOURCE_MANIFEST.json)，本门前后核对结果见 [INFER_RESULT.json](INFER_RESULT.json)。

原始命令经过已审旁路 observer 调用仓库原 launcher：`just test -p codex-hepta-infer-core -p codex-hepta-infer-worker-host --test-threads 1 --retries 0`。observer 只记录原 `subprocess.call` 参数和原始返回码，没有安装信号处理器，也没有更改 nextest 参数、watchdog 或测试配置。本次没有阶段计时 overlay。

nextest 总结计时为 250.822 秒；包括编译和仓库包装逻辑的 just 调用耗时为 695.496955 秒。这两个值范围不同，不相加，也不将准备阶段的 fmt/fix 或 helper build 算为测试。

## 实际计数和失败

| 包范围 | PASS | FAIL | TIMEOUT | 实际运行 |
|---|---:|---:|---:|---:|
| infer-core | 117 | 2 | 1 | 120 |
| infer-worker-host（包括集成二进制） | 208 | 0 | 1 | 209 |
| 合计 | 325 | 2 | 2 | 329 |

计数从完整 stderr 的最终 summary 之前逐项重新解析，排除了 summary 后重复列出的失败回顾。每个 ordinal 1–329 恰出现一次；完整逐项结果和分二进制计数见 [TEST_COUNTS.json](TEST_COUNTS.json)。skipped 的 1 项未记入实际运行数或 PASS 数。

两项 FAIL 都在 `journal_reservation_merge_tests.rs:39:35` 的同一准备步骤收到 `InvalidIdentity("native codex extended dispatch binding")`：

- `durable_control::reservation_merge_tests::four_pending_journals_replay_and_release_only_their_own_reservations`：0.262 秒。
- `durable_control::reservation_merge_tests::mixed_reservations_bound_admission_but_allow_all_four_terminal_writes`：0.277 秒。

这两项在准备 native dispatch 时就失败，不能据此声称后续四类 reservation 组合断言已经通过。固定 054cc 的完整失败原件保留；后来对 fixture 的修正及其单独验证属于另一个源码身份。

两项 TIMEOUT 分别为：

- core：`durable_control::neuron::tests::pending_receipt_budget_is_protected_from_other_appends_and_released_by_result`，60.009 秒。
- worker-host：`neuron_microbatch::tests::full_metrics_wal_rejects_batch_before_backend`，60.019 秒。

它们的失败块只有运行开始和超时信息，没有内部阶段计时。仅凭这些信息不能确定环境瓶颈、锁等待、算法成本或其他根因；仍需独立定位，不能归因为环境，也不能靠增大 timeout 宣布闭合。这两项不是旧 331 的两个 objective-input TIMEOUT，后续已冻结的 objective 阶段诊断仅覆盖旧 331 的那两个用例。

## 已实际通过的新增路径

新增 core native-candidate 三例均实际 PASS：精确来源与未知 usage 的准备/提交/重开、错误 principal/revision/bytes 等前置拒绝、source refinement 对准备和 replay 的 fencing。

`native_generation_cli` 的三例也实际 PASS。`executable_runs_and_reopens_a_fixed_portfolio_without_new_provider_calls` 用时 13.787 秒；另外两例覆盖安装后二进制 help 和缺失 profile schema 的前置失败。这里证实的是固定 fixture、mock provider 与真实 CLI 子进程的工程合同；不能据此声称真实大模型输出质量、全模态训练效果或全局最优 NDU 已成立。

## 原件、脱敏与边界

完整 stdout 为 6,188 字节，完整 stderr 为 116,675 字节。stderr 分两块以相同 version 读取，分别核对 chunk SHA，再核对完整 SHA；native 终态确认 `output_complete=true`、`output_durable=true`，没有截断、自动重试或外层 timeout。读取中发生的 SSH/批量文件读取错误保留在私有原始回执，并在公开派生回执中标为读取错误，没有转化为任务重发。

公开 stdout/stderr 保留全部原始行和空白，只替换私有宿主路径、传输地址/别名、邮箱形态字符串和 launch nonce；gzip 是对完整脱敏文本的无损压缩。`ARTIFACT_IDENTITIES.json` 逐件绑定私有原始、脱敏文本、公开包装的字节数和 SHA。公开 exit/witness 是脱敏派生表示；witness 中的 exit SHA 仍指完整私有原始 exit，不认证公开替换后的字节。helper 二进制 SHA 是宿主观测值，未将 565 MB 二进制下载后独立重算。

旧 331 的 1,171 项结果和旧 7fc 编译期 254 保持各自范围；本次结果不能追溯证明旧 254 的根因。signed 单例、objective 阶段诊断以及后来 fixture 修复的验证均另行记录，不并入本次 329 项计数。
