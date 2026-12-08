# V5 recorded Dataset 时间窗口断言修复（PRETEST）

原 V5 `borrowed_recorded_source_cut_rechecks_current_credential_time_without_rehash` 在 `recheck_current_time(99)?` 返回 `Evidence(ValidityWindow)`，未到预期的 101 断言。原生产测试 fixture 同时包含：历史 Evaluator 操作到 55、root-signed trust activation 到 90、leaf credential 到 100。原测试错误地只考虑最后一项。

`ActivatedTrustWindow::require_current` 及此接口的既有端点是 `now > expires_at` 才拒绝。因此修复测试精确验证 90 仍通过、91 时 leaf principal 自身仍有效但完整 current source cut 返回 `Evidence(ValidityWindow)`。不改生产端点、期限、签名、原失败日志或历史事实语义；不把 recorded observation 误当无限 current authorization。

此次只修改测试并将名称改为 `borrowed_recorded_source_cut_rechecks_current_trust_window_without_rehash`。尚未重跑 Rust 测试；需进入下一份冻结源码集成 gate。当前原 V5 结果仍为 1147 项中 1142 PASS、5 FAIL。
