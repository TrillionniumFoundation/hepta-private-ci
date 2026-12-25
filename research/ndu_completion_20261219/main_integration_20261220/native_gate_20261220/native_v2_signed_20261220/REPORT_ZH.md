# 固定 054cc：signed 单例完整失败结果

本次精确选择的 signed 用例 **实际失败**：1 项运行，0 PASS、1 FAIL，334 skipped。原 nextest、原 just 和 native job 的退出码均为 100，没有自动重试、修改断言或更改 watchdog。未执行的 334 项不能计作本次验证通过。

## 固定输入与实际调用

源码固定为 `054cc78a4c32295b627f464f465b5c44ebefd54d`，tree 为 `f060280a92bba94f7b4be2ef5ddb76e6cba2e198`。本次采用相同的 493 项输入清单、Cargo.lock、codex helper、原仓库 launcher 和已审原始返回码 observer，执行前后身份全部一致。工作树保持干净，没有阶段计时 overlay。输入清单见 [SOURCE_MANIFEST.json](../native_v2_helper_20261220/SOURCE_MANIFEST.json)，本门核对见 [SIGNED_RESULT.json](SIGNED_RESULT.json)。

实际命令为 `just test -p codex-hepta-agentd -E 'test(=intelligence_product::tests::signed::intuition_cannot_select_an_ndu_rejected_candidate)' --test-threads 1 --retries 0`，通过已审 observer 设置 Python launcher。实际日志显示 23 个测试二进制中选择了 1 项；本记录采用真实执行结果计数。

编译器报告本次编译用时 6 分 57 秒。原 just 调用总耗时为 428.648220 秒；nextest 总结为 0.074 秒；目标用例单项耗时为 0.040 秒。三者计量范围不同，不累加。

## 失败位置和证据边界

`intelligence_product::tests::signed::intuition_cannot_select_an_ndu_rejected_candidate` 在 `hepta-agentd/src/intelligence_product_signed_tests.rs:198:5` 的原始 `matches!` 断言失败，断言期待 `Err(AgentdIntelligenceProductError::Canonical(CanonicalIntelligenceError::PortFailure { stage: CanonicalStageV1::IntuitionDecided, class: CanonicalPortFailureClassV1::Rejected, .. }))`。

原始 stderr 没有打印 `result` 的实际变体或值。因此本份执行证据只能确认该期望未满足，不能推断实际是其他错误、提前失败或成功返回。源码已经包含此前三行候选排序修复；本次用例仍失败。后续静态定位、增加失败值说明或修复另行绑定源码，不回写这份 054cc 记录。

## 完整原件与公开表示

完整 stdout 为 6,463 字节，SHA256 `ece0ac9ca62deffc1019aa7b529197ebde53a202b65681f57f2f58e4f9fbdf78`。完整 stderr 为 59,140 字节，SHA256 `302b19bbd332ff4c84b43c6fb1712777478ee46ece70354b9d0675f94f4d14f5`。完整文件读取结果逐件核对字节数及 SHA；native 终态明确日志完整、持久、未截断、无自动重试或外层 timeout。期间读取 SSH 失败只记为回收错误，没有重新提交测试。

公开日志保留全部原始行和空白，替换私有宿主路径、传输地址/别名、邮箱形态字符串和 launch nonce 后做无损 gzip。公开 exit/witness 是派生表示，witness 中的 exit SHA 仍绑定私有原始 exit；`ARTIFACT_IDENTITIES.json` 记录每件原始、脱敏及包装身份。helper SHA 是宿主观测值，没有下载整个二进制后另行重算。

本次单例与此前两包 329 项门分别计数。另行执行的 objective 阶段诊断采用插桩源码，不能改写本次 signed 失败，也不能充当未插桩源的通过证据。旧 7fc 编译期 254 的根因仍未确定。
