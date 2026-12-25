# 固定 2bc 原生门禁独立证据审核

## 结论

五份公开投影与五次原始执行记录一致，未发现确定的统计、身份或终态错误。固定 ROG checkout 上，原四项回归、infer-core 默认完整包、补齐既有可执行程序后的 agentd 默认完整包均实际通过。agentd 首次全包的 failed/100 及三个失败完整保留，后继成功没有改写首次失败。

本结论是对既有日志和收据的独立审核；没有运行测试、构建、原生程序或远端状态查询，没有改动仓库或任何旧证据。**ROG 固定源码的本地门禁通过，不等同于 GitHub required checks 通过，也不等同于 main 已合并、已验证或整个 workspace 已验证。**

## 身份与实际核对范围

- 固定提交：`2bc9037ac0111337f283b1df22600023d3ea4415`。
- 固定 tree：`431565a50162cae89e31144fd08e948e16725483`。
- 原完整清单 FINAL_MANIFEST：`85eb114dc99cbb592da2ea4d103f0a3e893375aea1f523ddbc8c765429bae95b`。
- 全部 163 份原清单成员，合计 2,290,298 字节，逐文件大小与 SHA256 均吻合；公开五文件及 SOURCE_MANIFEST 的原件引用也相符。
- 审核器记录并结束复核 170 个文件身份；从本地不可变 Git 对象另读 22 个源/配置 blob，对照五次执行的首尾身份和原 ignored 源文件。

五次执行均有明确终态，output_complete、output_durable、terminal_publication_confirmed 均为 true；cancelled、timed_out 均为 false。stdout/stderr 保存长度分别与终态 seen/stored 字节数相等，未截断、无流错误，流 manifest 的摘要与公开投影一致。日志中的真实 PASS/FAIL 行、序号和总数经独立解析，不只采用末尾摘要文字。

五次 source_before/source_after 都相同，HEAD/tree 固定为上述 2bc，git_status 为空，关键 Rust、Cargo.lock、Cargo 清单、nextest 配置、justfile 和 launcher 内容均与该固定提交相符。没有将 main 后继的 LocalSet 变更移植到本次受测 checkout，也没有为使测试通过而修改断言或 ignored 配置。

## 五次执行的真实结果

| 执行 | 原作业 ID | 终态 | 实际测试结果 | nextest 阶段秒 | driver 总秒 |
|---|---|---|---|---:|---:|
| 精确四项 lib 回归 | `1a297507bb8-d253-296d` | succeeded / 0 | 4 通过，581 未运行 | 10.989 | 846.187989 |
| infer-core 默认完整包 | `1a297619f57-d253-2af4` | succeeded / 0 | 125 通过，1 原 ignored | 1.598 | 14.953659 |
| agentd 默认完整包 v1 | `1a2976516dc-d253-2b1f` | failed / 100 | 329 通过，3 失败，6 原 ignored | 96.246 | 522.852742 |
| 同版本 codex binary 构建 | `1a297744f25-d253-2bbe` | succeeded / 0 | 构建及 `--version` 成功，不是测试执行 | 不适用 | 709.342463 |
| agentd 默认完整包 v2 | `1a29780e02c-d253-2c41` | succeeded / 0 | 332 通过，6 原 ignored | 104.331 | 108.296525 |

四项命令明确使用 `--lib` 与四个 exact test filter，另外 581 项是未运行项，不能记作通过，也不应把这次定向回归称为三个包全测。三个完整包执行（infer-core、agentd v1/v2）均没有 `--lib` 或 `-E` 测试筛选。infer-core inventory 注册 126 项、2 个 binary，其中一个 binary 没有测试；agentd 注册 338 项、23 个 binary。agentd v1 与 v2 的完整 inventory 字节相同。

“默认完整包”在这里指所记录 profile、平台、默认 feature 的 Nextest 测试集合。它不扩展为其它 feature、显式 ignored profile、doc tests、其它包或其它平台。两次 agentd 与四项回归之间有重复覆盖，不能把表中通过次数简单累加为互不重复的测试数。

固定执行参数仍为 build jobs 1、test threads 1、retries 0；原 launcher 保留 `--no-fail-fast`。仓库默认 slow-timeout 为 30 秒、terminate-after 2，local 继承 default，既有 overrides 未改。保存版本为 Rust 1.96.0、Nextest 0.9.111。driver 总时间包含编译、inventory 与身份核对，不能与 Nextest 测试时间混用，也不能由前后绝对时间差单独归因某一个性能补丁。

## 四项回归及三项失败恢复

| 精确注册测试名 | 首次四项成功日志时间 |
|---|---:|
| `authbus_dispatch::tests::objective_input_tests::objective_input_capture_bounds_before_clone_and_preserves_durable_replay` | 0.341 秒 |
| `authbus_dispatch::tests::objective_input_tests::replay::objective_input_replay_keeps_real_provenance_and_current_explicit_permission` | 0.318 秒 |
| `durable_control::neuron::tests::pending_receipt_budget_is_protected_from_other_appends_and_released_by_result` | 0.159 秒 |
| `neuron_microbatch::tests::full_metrics_wal_rejects_batch_before_backend` | 10.167 秒 |

agentd v1 的三个原失败均包含明确的 `NotFound { name: "codex" ... }`，缺失的既有二进制程序是共同的前置依赖问题。对应测试在相同 inventory 中位置不变，v2 分别实际通过：

| binary / 注册测试名 | v1 | v2 |
|---|---:|---:|
| `native_terminal_capture_driver` / `actual_driver_captures_censored_evidence_and_recovers_cancelled_reply` | FAIL，0.069 秒 | PASS，1.566 秒 |
| `native_terminal_capture_durable_driver` / `actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends` | FAIL，0.177 秒 | PASS，1.582 秒 |
| `native_terminal_capture_durable_history` / `cold_history_preserves_outcome_ack_without_claiming_relation_admission` | FAIL，0.170 秒 | PASS，1.393 秒 |

中间唯一的前置构建命令是 `cargo build --locked -p codex-cli --bin codex`，使用相同提交。收据记载产物大小 1,457,398,856 字节，SHA256 为 `0b7e55b38e8af4ef170612be8a0a366b29f474da69fbe58c595063d3cb2caf84`，版本命令 exit 0。v2 的执行前后都引用并核验同一构建收据与 binary 身份。本审核核对这些首尾收据及其绑定，没有重新下载、哈希或启动远端 1.46 GB binary。

## 七个 ignored 的真实名称与原因

实际 inventory 中被忽略的集合恰为下列七项。每项都核对了固定 Git 源、保留源副本、编译后 inventory 的 ignored 标记、完整注册名和原原因字符串。

| 包 / 注册测试名 | 原因 |
|---|---|
| infer-core / `durable_control::history_tests::bounded_single_writer_history_emits_append_update_recovery_memory_and_disk_curve` | `explicit bounded real-filesystem history measurement` |
| agentd / `real_agentd_external_gpt53_spark_read_only_smoke` | `set HEPTA_EXTERNAL_CODEX_AUTH_JSON to run the bounded GPT-5.3 Spark provider smoke` |
| agentd / `real_agentd_loopback_provider_read_only_smoke` | `set HEPTA_LOCAL_PROVIDER_BASE_URL and HEPTA_LOCAL_PROVIDER_MODEL for a loopback model smoke` |
| agentd / `real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends` | `requires the explicit qualification-cognitive-write profile; local-development keeps remember/correct/forget disabled` |
| agentd / `two_real_agentd_app_servers_never_cross_recall` | `requires the explicit qualification-cognitive-write profile; default/local binary keeps cognitive writes disabled` |
| agentd / `optional_module_process_entrypoint` | `subprocess entrypoint; invoked by the parent regression with exact arguments` |
| agentd / `durable_owner_history_and_concurrent_training_profile` | `explicit local-host history/concurrent training profile, not an SLO` |

两个 cognitive-write 项使用原有 `#[cfg_attr(not(feature = "qualification-cognitive-write"), ignore = ...)]`，不是普通无条件 `#[ignore]`。本次默认 feature 的编译 inventory 确认这两个条件忽略实际生效。ignored 项没有被计入通过；也没有为增加通过数量而临时启用需要外部 provider、写入资格或历史测量的额外执行。

## 后续执行边界与审核留痕

在本次被审的五个 driver 中，每个只运行其明确的门禁或前置构建，成功后收集产物、身份、缓存/版本元数据和终态，没有成功后自动扩测。审计本身没有创建任何新的原生 job，没有合并 main、更新 required check 或更改旧作业状态。历史取消、OOM 后 unknown 等证据仍保留原身份，不能由本次后继成功改写。

公开文稿引用的格式与 Bazel lock 更新有其单独证据目录；本审核不把那两项增加为本轮新执行。GitHub/main 门禁需按它们自己的提交和平台终态判断，本目录提供的五个 ROG 终态不能替代。

审核器首跑因仅解析 `#[ignore]` 而遗漏条件 `cfg_attr`，在原因匹配处停止，exit 1。首跑源、完整 stdout/stderr 和 EXECUTION.json 原样保留；AUDITOR_CORRECTION.json 记录了只读解析器的最小修正。修正后证据审核 exit 0，0.402598 秒，1,478 项检查通过；没有重新执行任何项目测试或构建，也没有变更输入证据。该审核器自身修正不属于项目门禁重试。

完整机器结论在 AUDIT.json，已读文件与固定 Git blob 身份均列于其中；EXECUTION_v2.json 绑定最终审核的实际命令、时间、退出码与日志。MANIFEST.json 绑定本目录全部交付。审核完成后停止写入，供统一归档。
