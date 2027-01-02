# ACT preparation-only R1：源链接保管修复后的独立准备

本封套准备实际生产源码和两次正式 B3 产品。它不是 ACT 数值资格结果，尚未运行；原 R0 的完整失败以及机械 R1 失败、机械 R2 单次 40 项通过分别保留。

生产母本 f9357e12607725ac29e957b7dc683a20b9009025，tree 5ed8d3e28c275e4c5eafe3f0d786552c7adccc37。23 unique 的三方 overlay 为 b8c52f81566628334e097d14663595c301f5981d，完整 SHA256 9b9e966af47af8bac9ed7a1c947552db1159af81fed3ef8b7aefb6f2d9e14a02；保留 failure49 生产母本，22 候选逐字不变。workflow 的触发父与这份生产母本是不同身份，精确值见 BINDING.json；不把较新主线生产代码覆盖进本次历史母本。

唯一 marker 为 [ACT-PRODUCTION-PREPARATION-R1-ONCE]。入口仅接受 main push / attempt1 / qualification job、完整 manifest、全部精确提交路径和明确 trigger parent。主审最后审定并 CAS 后才能触发，不手动 dispatch/rerun。G 的 Linux 源链接 guard 必须实际通过；其他文件、数值输入、阶段、资源、错误清理与成功验收门保持原样。

实际顺序仍是完整 B3 → scoped fix → 全仓 fmt → Bazel lock update → fmt check → Bazel lock check → 最终完整 B3 → scoped clippy → 保存件 reader。ACT/forecast 应用调用 0，测试 runner 0；bootstrap/compiler 执行按两个原报告单列。最终格式化源码、Git mode、锁与完整 diff 都须保管，并经主审才能绑定后继正式资格。

只有原服务和 cgroup 的完整成功终态、全部阶段、原文件/环境前后核对、保存件 reader、Actions 原 run/job/steps 与完整 artifact 共同通过才接受 preparation。collector 仍拒绝任何本轮 FAILURE 文件，历史拒绝投影特意使用 REJECTION 文件名，未放宽拒绝规则。两 B3 raw+manifest 512 MiB、ZIP 256 MiB、全 evidence 512 MiB、工作 native 树 4 GiB 相互独立，不假定压缩率。

本目录中 README_PREPARATION_R0_ZH.md、CONTROL_REVISION_SCOPE_R1_ZH.md 与原 reference/ 明确保留历史文字。当前操作身份和最新 G 条件以本 README、CONTROL_SOURCE_LINK_REVISION_G_R1_ZH.md、PROTOCOL.json、BINDING.json 和 manifest 为准。checks/G_* 保存已经结束的文件系统机械回归，workflow 不重复执行它们。
