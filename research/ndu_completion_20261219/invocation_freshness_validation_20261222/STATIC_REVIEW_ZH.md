# 补充静态审阅范围

ndu_theory 在 981c815 发布之后全文补读 freshness 的 365 行变更、DESIGN、runner、worker 与新测试，未发现确定剩余错误。此项是执行后静态补审，不写成发布前独立门禁，也不替代实际测试。

已核范围：初始 current 与 prepare 共用实际阻塞 worker 的 permit；final 验证在第一次 await 后重新进入同一 pool，继续使用同一绝对 deadline；调用前、worker 前后和 await 后检查截止；超时 abort 不会释放仍在执行阻塞闭包的 permit；池满返回 Busy；final oracle 保留原 frontier 校验。三个测试场景覆盖初始/末端阻塞 I/O 与 prepare 后 frontier 漂移的设计。

边界：不是内核 I/O 可抢占终止保证；不覆盖所有其他同步入口或完整成本事件账本。预声明 candidate_id 与动态选择仍必须严格相等，这组代码没有放宽认证/信任或 wire budgets。实际测试尚未通过。
