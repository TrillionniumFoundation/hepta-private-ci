# Rust 主链 V2：原始测试通过，完整验证链在 FIX 后拒绝

## 实际结论

[原始 GitHub Actions 运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53271964125) 的 job 为 164974463491，attempt 为 1。整体结果保持 `FAILED_OR_INCOMPLETE`。

| 阶段 | 原始结果 | 可确认的范围 |
| --- | --- | --- |
| TEST | 退出 0；319 项运行并通过；runner 报告另有 1 项跳过 | 固定 main554 加三个精确修改后文件 |
| FIX | 命令退出 0 | 正常 Clippy 又修改了两个包内已跟踪 Rust 文件 |
| AFTER_FIX 检查 | 拒绝额外路径和源代码差分 | 旧合同只声明原三个目标 |
| FMT | 未进入 | 无格式化成功或后处理测试结论 |

原始 JUnit 包含 319 个 case，failure、error、rerunFailure 均为 0。runner 报告的 1 项 skip 不在这个 JUnit 中，不能将两种计数口径合并。

## 已闭合的原缺陷

V1 的 `owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen` 在这次原始 TEST 中通过。该修复仅调整 Unix 测试 fixture 的 create_new、权限及写入同步，保留被测试生产逻辑。

下列三个新增绑定回归在相同原始 TEST 中通过：

- `evaluated_dispositions_bind_both_actual_manifest_generations`
- `evaluated_dispositions_bind_proposer_and_metric_cell`
- `exact_evaluation_keeps_original_retain_quarantine_and_rollback_path`

## FIX 后为什么拒绝

额外修改位于 `codex-rs/hepta-learning-artifacts/src/owner_publication_capacity.rs` 与 `owner_publication_history_tests.rs`。第一处是保持短路求值顺序的嵌套 if 到 let-chain 变换；第二处移除 Copy 值的多余 clone。

两个文件合计完整 unstaged diff 为 1662 字节，SHA-256 为 `859afefa71f35986ff798d878ca208e4d83822f603f7611e4e3d54c5dc88f10d`。原三个目标的内容、HEAD、暂存差分、24 项构建输入和控制输入均保持不变。拒绝原因是旧合同的路径作用域，不是原目标 after SHA 漂移。

下一版在运行前声明正常 FIX 所属包内的固定 Git Rust 对象集合，并把 FMT 限于其开始前的真实 dirty 路径。这个新合同不追认 V2 为通过；TEST 也不会自动覆盖 FIX/FMT 后的新字节。

## 原始数据与只读复核

完整原始 ZIP 为 8,988,442 字节，SHA-256 为 `043fca69237620a249931613d4c9fe44ca3f33fdebc4c2500a7ac48947371e79`，313 个成员。保存于 Library 的 `NDU_Production_CI_V2_53271964125_Original.zip`，原 workflow artifact 为 18454629405。

独立于正常测试的保存数据读取程序完成 1156 项检查，覆盖全部 313 个成员、312 个结果前缀、69 条原命令的双流 EOF/退出/所属进程组结束、七个快照的构建输入、原目标和控制输入、上述回归及精确失败边界。该读取没有运行 Rust、formatter、solver 或模型。

同目录保留原只读程序全文、原输出全文、原控制配置和可追溯 Library/Git 指针。只读程序的绝对输入路径记录原执行布局；重新阅读归档时需将原文件放在该布局，不应把读取程序称为一次新的生产验证。

## 与全模态 NDU 目标的关系

本次闭合生产评价绑定与 durable drain 回归，不构成全模态收益、净成本结算或模型权重改进的证据。新的 owned-scalar exporter 位于独立生产提交中，等待它自己的 agentd 与 infer-worker-host 正常验证链。

`CONTROL_CONFIG.original.json` 使用单行精确文本容器；取其 `content` 字符串的 UTF-8 字节可恢复原 10,605 字节配置。恢复后已核对其原 SHA-256，没有把重新排版的文件冒称为原件。
