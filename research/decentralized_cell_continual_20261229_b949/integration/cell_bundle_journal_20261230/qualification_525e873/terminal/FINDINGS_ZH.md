# Journal 首次真实资格：保留失败

固定源码 `525e873a94920ab010920fb9d6cf92e0e11fcc18`，tree `d22c8a97073460c0958b77ec85da4b078f486bd0`，生产父 `d18ca70d53e19ff87f9942ba70e70a3058dc5885`。

实际 GitHub push run **52912415100**，attempt **1**，job **163812812662**。终态 **failure**。没有重启此作业。

## 已发生的结果

- 同次 Python 编排控制：12 passed / 0 failed，exit 0。原 log 6294 bytes，SHA256 `45d29529cb088ddb0cc9c997954b7d7fc7ec1bc9dd40fda9e2d905dceccc4fd7`。
- 原 `just test --locked -p codex-hepta-learning-artifacts --lib cell_parameter_bundle_journal --test-threads=1` 成功编译并真实执行。
- 官方 nextest Summary：**13 tests run: 12 passed, 1 failed, 221 skipped**。唯一失败项由原 local/default profile 再尝试一次，两次都失败。没有第二次工作流调用。
- 命令 exit **100**，完整阶段 **17.05399798 秒**；官方测试 Summary 为 **0.086 秒**。两种时间口径不同。
- 全部13项未通过，因此 fix/fmt **未开始**。`POSTPROCESS.patch` 为 0 bytes，原 HEAD/tree/两锁文件保持，工作树无修改或未跟踪文件。
- 真实运行范围仅 bundle canonical journal/file witness；没有模型、MCP、两 owner 联合恢复或真实断电实验。

## 唯一失败的实际定位

完整日志两次均为：

`cell_parameter_bundle_journal::tests::invalid_requests_and_capacity_leave_both_durable_files_unchanged`

在 `cell_parameter_bundle_journal_test_support.rs:7:66` 构造 fixture ID 时 panic：`fixture ID: InvalidCharacter`。

该测试 `request(wrong_scope, "other operation", receipt.head_digest)` 给 `StableId::new` 传入带空格字符串，先于目标 wrong-scope publish 校验就失败。因此不能把这个分支或该测试余下的 replay-at-capacity/最终双文件不变断言报告为实际通过。生产拒绝规则没有被这次失败推翻，也未修改来放行。

最小后继应只把这一个 fixture operation 字符串改成合法、不同的 `operation:other-scope`，保留目标错误 scope、全部断言、原生产源码和13项准入门。后继结果必须绑定新的源码和实际作业；不能覆盖本轮原结果。

## 原件归档核验

原 artifact **18308344340** 的 ZIP 为 **12064 bytes**，SHA256 `af718dc232301a0c70add1209c1e022e45232731e2728e11228e1060d777b93f`。已实际下载、完整解码并检查15成员CRC和每项字节/散列；两份执行回执的原日志、source/run/attempt逐项匹配。原始 ZIP、15成员、完整 job log、实际 run/jobs/artifact元数据均保留。

Rust原日志 **10472 bytes**，SHA256 `94ac4be6d15735db1a7d4e0421d8f5693351f4a697e735bcdda978b9fcfd7caf`。完整 job log **138199 bytes**，SHA256 `3eb439173d667b718972016cde217dc19ca8c4f7f5454843a6c978fb85e32c50`。此归档只回读原件，没有重跑测试。
