# C6 独立审阅补充：foreign owner fixture 的真实身份修正

结论：candidate-v2 的修正针对测试前提，未修改生产权限合同。实际重新读取两个候选清单、完整修订测试、publisher fixture、targeted gate 的 START/RESULT/完整日志及原 job 权威终态后，未发现该修订的确定性阻断。原 C6 静态审阅保持不变；本补充不冒充重新运行测试，也不扩大 Linux、吞吐并行或全局 owner 唯一性资格。

## 1. 精确读取与差异

V1 清单 SHA256：`7f760be4b0cbc9d2995bd5672c72f556b558f5721d2d1c0f748972e644b9574e`。V2 清单 SHA256：`8bb907c5aac6847d5c89fa4c2278f030d726168ff25b6b68a42e62b6d4685305`。独立逐项比较 8 个 path 的 bytes/SHA/blob，唯一变化是 `codex-rs/hepta-agentd/tests/support/shared_ridge_detached_fit.rs`；6 个生产文件及另一个测试 hook 原字不变。[SOURCE_COMPARE.json](SOURCE_COMPARE.json)与[最小 diff](fixture-only.diff)保留结果。

新测试文件 19,322 字节，SHA256 `079b2f04e9ec9fdd55156565fe35dad0cc044fcf34e87033d815ce5dc288710f`。固定 candidate-v2 whole tree 为 `f73ac7e76f8933c3f68cacf8b362847566c968ed`，codex tree 为 `ae1e0e9584ba9dce8aec4a980eeac36d0d29993b`。本补充只覆盖该修订阶段，后续 scoped fix/fmt 身份应由最终封包单列。

## 2. 原负例为什么不成立

V1 在 `detached_completion_rejects_changed_sources_epoch_reopen_and_real_owner` 中创建第二个确定性的 `Ready::new(500)`，只因其使用另一个临时 root 就要求 completion 拒绝。

现有真实身份合同并不把 Artifact 根目录字符串视为逻辑 owner 身份。C5 的 native registration 绑定实际 readout 文件对、Memory/Ledger 域、selector/artifact trust，以及 owner 当前已验证 receipt 的 `storage_binding`；Artifact service 同时复验当前 registry head、records、trust 与恢复状态。两个 fixture 如果使用同一可信配置和同一签名 registry 内容，另一个临时目录并不足以证明它们处于不同逻辑 Artifact owner 域。因此原断言不能支持新增生产拒绝，更不能据此加入对象地址比较，否则会妨碍真实 A/B 冷恢复中的新进程对象。

这不等于声称任意复制出的不同 root 都自动拥有合法的单 writer 权限，也不证明全局 storage_binding 分配正确；它仅说明该负例没有构造出它所声称的身份差异。

## 3. V2 现在构造了什么

新负例实际创建 `PublicationFixture`，将可信启动配置的 storage_binding 设为不同值，通过真实 `LearningArtifactOwnerService::open` 打开 owner，再经真实 `owner.publish` 发布同一 g1、g2 模型。它随后读取实际 current view、调用真实 `revalidate_current_registry_view`，断言返回 binding 等于其启动配置且不同于 registered owner 捕获的 binding，同时断言模型 manifest 相等。

我额外取得并按 SHA 核对了 `terminal_publication_owner.rs` 全文件（12,502 字节，SHA256 `24368aab96d4cc1d0b992e596d911466e8bd68bfc153e46427900157c96ff138`），并完整审阅其 `parameter_request`。该函数明确将 operation_id 设为 manifest.artifact_id，因此新测试用 operation_id 查询 registry manifest 的索引与真实发布一致；不是随意用另一个业务 ID 查询。该 fixture 使用测试 signer 构造合法签名，证明接线，不代表生产 issuer 已由测试自授。

完成上述正向身份准备后，新测试只在 completion 传入这个确实不同的 Artifact storage 域；输入候选与原 descendant 保持原 owner 的真实对象。它要求 completion 返回错误、原 history 不变、原 registry 仍为两条，且此 fail-closed 路径使原 consumer 的 version 不可用。其他 old/new source、epoch、reopen、foreign slot 分支没有改动。

## 4. 实际 targeted gate，不能扩大记数

权威 job 为 `1a29caafb19-d253-8a44`；独立 `h_process_status` 返回 `state=succeeded`、`exit_code=0`、`cancelled=false`、`timed_out=false`、output durable/complete true。实际命令是正常 `just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 2 -E <精确函数名>`，平台为 main 的 aarch64-apple-darwin、Rust 1.96.0；没有通过 `cargo test` 或替代 harness。

完整 gate.log 为 43,647 字节，SHA256 `d78fd60aec9f8d9338651bb523b7746153d0980a14e3cda22427a081c9aa2ec9`。其末尾 Nextest run `861b7b1f-1f9a-4363-bb51-35f6de2f1438` 明确为 **1 PASS / 88 skipped**，测试调度墙钟 2.542 秒；外层 RESULT 为 exit 0、16.919589959 秒，源码变更列表为空。RESULT SHA256 为 `abff17a2893b299e75e23e76ac36b71ced68b08eaa593e2ee338bf29f719e11c`。[原日志](gate/gate.log)、[START](gate/START.json)、[RESULT](gate/RESULT.json)及 native read receipts 均保存。

该一项测试内部包含六个场景，但不能计作六项 Nextest PASS。原完整门槛作者记录为 84 PASS / 1 FAIL / 4 skipped，foreign_owner 原断言两次自动尝试均失败，原记录应继续保留；本次仅修正并复跑上述一项。不能把两个阶段拼写成一份“完整同源 85 PASS”的原生单次日志，也不能把原第一轮未留存的 native JUnit 重建成原始 XML。最终组合资格可明确列出两个阶段与唯一测试差异。

## 5. 保留的边界

本次只读审阅没有编译、执行测试、改候选源或改旧报告。原审阅关于实际 worker 生命周期/permit、完成结果不占 CPU-job permit、普通 inference tail 与模型 epoch 分离的结论及范围保留。same-process reopen 时旧真实 worker 尚占配额、再次 prepare 必须 Busy 的独立场景仍未新增，不应声称已实测。

修订没有解决或承诺任意新文件对的全局 namespace 唯一性，也不授予 g4、分布式排他、数值吞吐同时执行或跨平台资格。它准确补上了一个原测试没有实际建立的负例前提。
