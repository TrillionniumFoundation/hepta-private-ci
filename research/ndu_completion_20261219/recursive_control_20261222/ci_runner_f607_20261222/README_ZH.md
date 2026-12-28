# f607 原始 CI 阻塞

提交 f607f1d8464fac190aa1aae909edffc96a949dfd 的 job 161517159159 在 Fence 首步失败。尚未 checkout，Blob size 检查脚本未执行。原日志完整保留，raw时间戳照录。

失败原因是 initial_inventory 无法验证 loopback/service_addon/unreviewed_executable，随后保护证据检查也失败。runner 报告 Azure ubuntu-24.04，image 20261129.29.1。此结果保持 failure；没有更改 Fence、allowlist、顺序或重派 job。

已检查 [上游 issue223](https://github.com/openai/fence/issues/223) 和正式 v0.18.1 的 [troubleshooting](https://github.com/openai/fence/blob/fa69ef17b95e88d026d46a6a4f5428c375095cfc/docs/troubleshooting.md)。这些现有材料没有建立本次具体 runner 身份失败的修复；一次 fresh runner 成功也不能证明原身份。

独立字节检查将 PR 的48个路径与此前完整资格的 post-fmt 捕获接合，全部小于512000 B，最大419881 B。它不是原CI脚本已经成功的证明，也不替换失败的 runner 门。其他排队的 CI 不预填结果。

实际 job：[日志入口](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52230514412/job/161517159159)。源码/Rust正常门与此托管 runner 问题分别保留。
