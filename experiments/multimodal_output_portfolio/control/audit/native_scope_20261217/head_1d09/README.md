# 原生四分片已通过；整体 CI 仍有独立阻断

本目录归档 PR #8583 的提交 `1d09b070c5e15400890483171d53275154f5d289` 的实际结果。该提交将 main `215ae819345d0211b512edcbfbe59a03176ee4b8` 合并到了研究分支，tree 为 `5de401e26502ed4026d122df5e875df5e82e7523`。它不代表之后 main（例如 `07c9e395975298ac25d63885cd376c6a5548d489`）也已接受同一套测试。

## 原始运行及恢复方式

[blocking run 50012982639](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50012982639)、[V8 canary 50012982272](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50012982272)、[architecture 50012982284](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50012982284) 都是原 attempt 1。此归档没有启动、重试或修改任何构建、测试或科学工作负载。

四份 ZIP 是 GitHub 原始产物，保留原始包装回执、cargo-impact 配置、完整命令日志和磁盘准备/完成记录。临时环境中断后再次下载的是同四个 artifact ID；大小、SHA256 与先前观测一致。恢复检查只读这些原件，未把“重新下载”写成“重新运行测试”。完整文件映射见 [DELIVERY_MANIFEST.json](DELIVERY_MANIFEST.json)。

## 四个原生分片的实际结果

| 分片 | 原 job | artifact ID | 通过标识 | 原命令墙钟秒 |
|---|---:|---:|---:|---:|
| 0 | 154188868225 | 17105549125 | 5302 | 2341.994860616 |
| 1 | 154188868290 | 17105007680 | 5086 | 1838.643244870 |
| 2 | 154188868231 | 17106665967 | 5221 | 2305.959923715 |
| 3 | 154188868181 | 17106836563 | 5269 | 3135.592685153 |

四片都保留完整的 196 个选定 workspace packages 和相同 coverage digest `3b486f369cfdcf7fe30634d61eae192a23800cfb94e3287fc9ed946f0e1d0bcb`；执行分区分别为 `hash:1/4` 至 `hash:4/4`。原 3600 秒命令上限没有改变。四个包装回执均 exit 0、未超时、无输出截断；执行前后 commit/tree 相同且 clean。

从原始日志抽取的 `(binary_id, test_name)` 标识逐片无重复，四片两两不交，并集是 **20,878 个通过标识**。完整列表保存在 [passed_test_identities.json.gz](passed_test_identities.json.gz)。[native_verification.json](native_verification.json) 保留源码身份、包列表、原回执、nextest 原始摘要和重试信息；[archive_verification.json](archive_verification.json) 保留 ZIP 及全部成员的大小/散列。只读复核程序是 [verify_recovered_archives.py](verify_recovered_archives.py)。

分片 2 的 `codex-core unified_exec::tests::terminating_initial_exec_command_rechecks_initial_response_state` 曾 TRY 1 FAIL，随后按原配置 RETRY 2/2，并 TRY 2 PASS；nextest 将其标为 1 flaky。首次失败没有删除，不能把该运行描述为“从无失败尝试”。各片的 skipped 数含分区及原过滤因素；仅凭总数差不能推断其原因或声称所有被忽略测试也执行过。

原生分区 fixture 亦实际成功：33 个测试，四桶 13/6/8/6；它核对 union、互斥、workspace feature 合流、ignored 语义，并保留极小单测试分区的原生 no-tests 退出 [4,0,4,4]。完整原 step 输出见 [native_fixture_original.log](native_fixture_original.log)。

### 断言启用证据的补充复核

最初的只读 verifier 启动参数没有 `-O`，但未记录继承的 `PYTHONOPTIMIZE` 或 `sys.flags.optimize`，因此不能追溯声称原运行的每个 assert 都被启用。该历史记录和原源码 `410b546caca8de4ddf43bf5249bb0e07198d5007` 保持不变。

随后先冻结 [协议](assertion_recheck/PROTOCOL.json) 与 [prospective runner](assertion_recheck/prospective_runner.py)，仅将本地已有的同四个 ZIP 和原 verifier 复制到新的 create-only 目录，作**一次产物复核**。使用 Python `-I -B`，在 runpy 前以显式异常分支检查 optimize=0、isolated=1、ignore_environment=1、单 CPU affinity、256 MiB 地址空间与 CPU 5/6 秒上限，墙钟上限 10 秒。实际 Python 3.12.16、exit 0、optimize 0，墙钟 0.668115589 秒，最大 RSS 49,252 KiB；新 verification JSON 和完整 identity gzip 的 SHA256 与前述归档逐字节相同。没有下载、重跑 CI/科学工作或改变容限。

完整原 [receipt](assertion_recheck/receipt.json)、[stdout](assertion_recheck/stdout.txt)、[stderr](assertion_recheck/stderr.txt) 和 [launch observation](assertion_recheck/launch_observation.json) 均保留。物化 runner 时工具仅多加了一个末尾 LF，故 [实际执行源码](assertion_recheck/executed_runner.py) 与预冻结源码分开归档，未假称二者 byte-identical；原 verifier 与四个 ZIP 则完全同 SHA。这个来源细节与缺口闭合判断见 [evidence_closure.json](assertion_recheck/evidence_closure.json)。

## 协方差执行项的当前提交结论

已读取当前提交的模块链接与调用路径，逐项匹配原日志：6/6 covariance PSD 准入测试、7/7 resource portfolio 测试通过；整个 `codex-hepta-prompt-optimizer` 观察到 53/53 PASS。该 crate 没有 FAIL、SKIP、FLAKY 或 TRY 记录。六项包括奇异/零方差准入、边界外一个 raw unit、非 PSD 矩阵、整数算术耗尽拒绝及 21,952 个小型对称 3×3 矩阵枚举。

这足以用现有完整原生运行确认**当前提交的协方差测试已经执行通过**。[covariance_execution_review.json](covariance_execution_review.json) 包含精确源码 blob、全部 53 条原始测试行及完整四份 Actions 日志的散列。旧的单独 covariance job 仍保持 unobserved 历史状态，本归档没有伪造它的终态。

## 尚未闭合的整体门槛

architecture 三个 job、native 四片、cargo-deny、contract、Rust format 等已观察到成功，但 blocking required aggregate 没有通过，整体不能标绿或称为 merge-ready。

V8 canary 的十个实际失败 build job 都在 BuildBuddy RBE capabilities / repository mapping 阶段发生 gRPC UNAVAILABLE，退出 37；它们未提供 V8 断言失败或通过结果。另有取消/未获 runner 的矩阵项。完整十份原日志与冻结分类器审查分别保存在 [canary_original_job_logs.json](canary_original_job_logs.json) 和 [canary_classifier_review.json](canary_classifier_review.json)。

此前怀疑 `ci-v8` 遗漏 native allowlist 的诊断已被源码否定：它明确列在 REMOTE_EXECUTION_CONFIGS，现有 classifier test 要求私有凭据下使用 generic RBE。仅加入 native allowlist 不会覆盖该优先分支；改成 native 执行会改变当前合同。因此没有基于该错误假设修改配置或吞掉失败。

SDK 与部分 Ubuntu Bazel job 在实际编译中达到原 180 分钟 job cap；Windows Bazel shard 2 达到原 60 分钟 job cap。原日志显示未完成动作/测试，不能把它们称为仅排队或已通过。required aggregate 保留 bazel/repo-checks abandoned 与 sdk cancelled 的拒绝，见 [ci_required_original.log](ci_required_original.log)、[windows_aggregate_original.log](windows_aggregate_original.log) 及 [workflow_job_metadata.json](workflow_job_metadata.json)。完整原始取消日志另保存为 cancelled_original_job_154188868271.log（SDK）、cancelled_original_job_154188868946.log（Ubuntu Bazel test）和 cancelled_original_job_154188868803.log（Windows shard 2），逐文件大小与 SHA 见交付清单。本次没有放宽 deadline、删减测试、取消别人的运行或重触发同一工作。

## 与先前运行的关系

先前 `8c87ca2bb688ae98e62c6e4bdc77b698c5a0f7cc` 运行是 20,871 个通过加 1 个 sandbox feature 合流断言失败，其 ZIP 和失败回执继续作为历史事实保留。后续 `17216fa...` 修复再合入已审 main 215ae819，得到本目录的 1d09。这里的新原生通过结果关闭的是实际已修复代码的执行项，不抹除旧失败，也不把独立 canary/整体聚合门槛自动视为通过。
