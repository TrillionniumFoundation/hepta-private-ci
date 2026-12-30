# Terminal 当前 dataset 准入与多前驱消费限制

日期：2026-12-30。源码后继：`128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f`，tree `b42ad6f7ad9947a299b8afef0c0eee6dffe6a98b`，分支 `fix/terminal-current-provenance-20261230-b949`。实现提交为 `46cbeba8c0e5532ad7902f7a9a981e5cc1a541e7`，parent `47b09f2bad27206a91bafb4b6885181c6b03a97f`。

**状态：代码与三项原生回归已经固定发布，六个文件逐个读回相等；隔离原格式入口与 diff 检查完成。编译与测试执行仍待现有单队列，未记为通过。**

## 1. 静态调用链确认的两个遗漏

原 `PublishedTerminalArtifactV1::load` 与 `LoadedPublishedTerminalV1::predict` 使用 `validate_artifact_manifest_v2` 检查 manifest 的形状、摘要和有效期。其 CURRENT 来自真实 artifact owner，但在这一消费路径中，没有把已持久化的 V2 manifest 交给 owner 当前的 `DatasetWithdrawalRegistry::admit_manifest`。[原 terminal consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/src/shared_terminal_publication.rs)

`LearningArtifactOwnerService::current_registry_view` 读取真实签名 CURRENT；`revalidate_current_registry_view` 核对 recovery、当前 head、storage binding 和 trust。这些方法没有接收某个 V2 manifest，因此不等价于逐 artifact dataset 准入。实际 eligibility 检查位于 `DatasetWithdrawalRegistry::admit_manifest`。[actual owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L162-L210) · [dataset admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/closure_v2.rs#L334-L358)

Memory Replay 撤回、Ledger dataset 收据变化和 artifact owner 已安装的 dataset 撤回是不同条件。保留前两者的检查并不能覆盖第三者。此结论来自完整相关调用路径；不是声称已观察生产损失或支付绕过。

另一个遗漏与 CellHead 相同：V2 多个 artifact 前驱被兼容投影成 V1 `None`，而 terminal consumer 没有明确拒绝这种无法表达的图。完整 V2 声明仍在调用方请求/内存 transaction snapshot；当时磁盘 checkpoint 只保留承诺与 V1 投影，不包含可独立冷读的完整正文。消费器把 V1 投影视为足够的依赖图是另一个问题。[原投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L547-L570)

## 2. 实现范围

新 `require_current_manifest` 共用于 terminal load、predict 及 cold-load 后重验：

- 对多于一个 artifact 前驱返回明确的 compatibility predecessor graph 错误。
- 使用传入的原实际 artifact owner 当前 withdrawal registry 准入完整 V2 manifest，并与原已验证 manifest 精确比较。
- predict 先移走 cache，再执行这一检查；失败保持关闭。
- `AgentdSharedReplayHostV1::load_with_ledger_check` 在读取 pinned 文件和最终 source/ledger await 完成后，再用新的 host 时间检查 manifest，防止该等待延长其有效窗口。

依据：[common consumer checks](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f/codex-rs/hepta-agentd/src/shared_terminal_publication.rs) · [actual host call sites](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f/codex-rs/hepta-agentd/src/shared_terminal_cell.rs#L354-L445)

只有两个生产源文件发生变化；其余四个文件是原测试模块注册、fixture 的明确参数和三项回归。生产公开 API 不变，内部 terminal load/predict 额外持有本来就已在宿主调用点可用的 actual owner 引用。请求/transaction snapshot 中的原 V2 声明、publication append、历史 ACK、dataset 来源和 lineage 保持原规则。没有新增授权 registry、伪布尔许可、替代签名或调宽 generation 比较。

这仍是 V1 消费范围的明确拒绝，不是 V2 多边 reader 的实现。它也不认证外部 withdrawal frontier 的签发和传播；该 frontier 继续由原 trusted host 的实际安装接口提供。

## 3. 三项真实 Native dispatch 回归

目标：

```text
just test -p codex-hepta-agentd --lib shared_terminal_runtime::publication_admission_tests
```

| 测试末端名 | 覆盖与断言 |
| --- | --- |
| `native_terminal_dataset_withdrawal_refuses_load_and_closes_cached_prediction` | 真实 publish、cold load、合法数值 predict；随后安装该 artifact 所依赖 dataset 的撤回。再次核对 Memory grant 与原 Ledger dataset/Decision 关系仍合法，要求新的 cold load 和旧 cache 的 predict 都返回 WithdrawnDataset；resident cache 消失，旧 handle 再用返回 model is not resident；Ledger 和 artifact registry 记录不变，原 ACK 仍可读 |
| `native_terminal_unrelated_withdrawal_preserves_current_load_and_numeric_output` | 发布后安装不相关 dataset 的撤回，原 Native cold load 和 predict 仍返回真实两动作模型的 ONE 数值与 DENY_ALL，原 ACK 保留 |
| `native_terminal_multi_parent_sidecar_is_retained_but_cold_load_is_refused` | 使用原真实 publication preview 与签名 CURRENT 发布含两项已声明 fixture 前驱的请求；确认调用方声明与 dataset 未被改写、V1 投影为 None，再要求实际 cold load 拒绝；该测试不证明磁盘完整正文可冷读，不创建 resident model，保留发布记录和 ACK |

测试直接调用原 `SharedTerminalRuntimeOwnerV1::execute` 的 `Request::Publish/Load/Predict` 分支，使用同一个真实 Memory、Ledger writer、签名 artifact owner、snapshot 与 payload 文件。它覆盖生产类型的 dispatch 与 owner 方法，未声称覆盖外部 socket/消息队列、全进程冷启动或全网撤回分发。[测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f/codex-rs/hepta-agentd/src/shared_terminal_publication_admission_tests.rs) · [Native dispatch](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs#L420)

fixture 的模型来自原真实 TrainBound 两动作拟合，而数据、身份、签名与撤回通知均明确属于功能验证 fixture。这三项非时间测试均显式请求 3600 秒 Replay lease，以隔离 dataset 与 lineage 准入条件；原 source-expiry 测试的 `SourceWindowFixture::new()` 仍保持五秒真实窗口。本组不增加过期等待。[source fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f/codex-rs/hepta-agentd/src/shared_terminal_source_expiry_test_support.rs) · [原 request preview](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f/codex-rs/hepta-agentd/src/shared_terminal_runtime_training_tests.rs#L396)

这些测试尚未执行。静态源码遗漏与待执行的回归是不同证据，不能把测试代码存在记为实测结果。

## 4. 格式、发布与后续验证

隔离格式目录为 `/Users/qianqi/hepta-terminal-current-provenance-format-20261230-b949`；durable job `1a2c8253deb-49c7-25cbe`。未改原 formatter/justfile；`just fmt` 和 `git diff --check` 均 exit 0。完整 stdout 25,783 bytes、stderr 0，已按 byte cursors 全部读取；formatter export SHA-256 为 `45a5da81c288dc72827d491841c1bf9990073282e8ad15a503b032dea083c5cb`。这不是构建或测试。

父提交 7f1e 保留原六文件实现与回归，128eb 只把多前驱案例改为同样的长 lease。该一文件修订的独立 formatter job 为 `1a2c82990b1-49c7-25dce`，原 `just fmt` 与 diff check 均 exit 0，完整 stdout/stderr 为 4,861/0 bytes，export SHA-256 为 `b27dcc91941bb3d4c7a5280a96c9586346bd46b6505107bd042d846a5c8d2d52`。

统一验证者已报告 e992 原生编译中的 E0432：Agentd 未声明 pretty_assertions 依赖。128eb 仍含这类测试导入，协调方案是在最终组合树仅删除六处导入并使用标准 assert_eq，不新增依赖、不改 lock。该编译诊断由 provider_integration 的统一队列提供，此处不重复启动或代替其完整日志。本分支编译和测试仍未通过验证。

源码以原 GitHub connector immutable tree/commit 加非强制 expected-head CAS 发布；原代码 parent 为 47b。统一队列可将这六个精确文件组合到已有 source，随后运行上述新 target 与已排队的 source-expiry、terminal owner、原 Native training 回归。队列应保留最终组合 source SHA、实际测试清单与退出码，继续遵循项目的 `just test` 后 scoped fix/fmt 顺序。

同目录 `TERMINAL_CURRENT_ADMISSION_EVIDENCE.json` 记录完整 formatter 步骤输出、六个源文件 bytes/lines/SHA-256/Git blob、固定提交与 pending 状态。真正的 V2 多边消费、production campaign adoption、外部 trajectory semantic/source 授权和跨 owner 原子 FinalUse 均未在本补丁中实现。


## 2026-12-30 完整正文勘误与后继

此前“V2 sidecar 保留”不能解释为普通 owner 已持久化可独立冷读的完整正文。48a 的 checkpoint 只保存声明/事务承诺与 receipts；原请求/transaction snapshot 才保留完整 manifest/admission。后继 97a941f 首次加入此普通 owner 正文持久化，7a9430d 接通有界同 kind/objective 版本祖先消费；这是源码状态，原生编译/测试仍待统一队列，生产 adoption、lifecycle publisher 和跨 kind Circuit 未闭合。完整范围、证据和限制见 [V2_OWNER_BODY_DAG.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7bfba49c317c788f0df3ace89758373b6d904724/research/decentralized_cell_continual_20261229_b949/diagnostics/campaign_owner_boundaries_20261230/V2_OWNER_BODY_DAG.zh-CN.md)。原格式和测试待执行记录保持历史原貌，不事后改写为通过。
