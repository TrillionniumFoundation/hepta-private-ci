# 同一 live ledger 的 parameter admission：第一阶段

本阶段把原 parameter admission 算法提取为接收原始 `LedgerSnapshot` 的 crate-private core。旧 `DurableLedger` 公共入口继续取得自身快照后调用相同算法；所有 artifact、owner evidence、coverage、签名、proposal writer 与独立 anchor 检查保留。

目标是让后续 live `LedgerWriter` owner 在原同步写锁内执行快照读取、witness 检查和 proposal 提交。这个提交本身尚未安装该 live producer，不能据此声称新模型已被采用。

## 实际资格

固定原工作区 `f25c2162f232cf465fdef2f5d3611442e92595ec`，叠加已发布 Credit 源 `cb1e2feb2485e917822c8f76b384d2d315d8c618`，保留全部 190 个 workspace members、原 manifests 与 lock。Rust 1.96.0，`just test` 执行 Agentd library 的指定过滤范围，**42 passed / 246 skipped / 1 binary**。随后 scoped `just fix` 成功，4 个候选源及 manifests 均未变。无关 clippy 两行改动另存后恢复。

新增测试先让已有签名 no-change fixture 经提取出的 core 成功提交；随后推进同一原 ledger，再用旧 signed admission 提交，必须拒绝且 proposal registry / anchor 保持第一笔。fixture 证明的是快照与签名接线，不是外部任务完成或新权重收益。

## 后续真实断点

- live owner 在同一 writer guard 内调用该 core，以及 State/producer 的显式选择接线。
- 原生 Model/Parameters artifact 与新 Cell 的有效模型、状态、成本身份。
- ordinary worker 的真实调用、独立 Observer / allocator 来源、有效结果与后续 adoption。
- Temporal eligibility derivative 和多模态能力仍需独立实现及测量。

完整命令、源 SHA256 与公开资格边界见 `QUALIFICATION.json`。私有主机与原始作业日志保存在独立证据文件中。
