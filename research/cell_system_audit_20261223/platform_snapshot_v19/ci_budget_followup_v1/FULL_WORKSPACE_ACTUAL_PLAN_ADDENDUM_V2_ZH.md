# CI 全 workspace 分支原日志补记 V2

本补记保留 V1 原报告 6855 B / 9bf30e57b1278b4b5a73976df579d3929123962361e309220903deeba6c46536。只补 root 后续已从完整 cached decoded logs 解析的实际计划，不重新获取或执行日志中的命令。

## 新取得的事实

- shard 3，job 159275636910：原第 503 行，10:42:30.2362969Z；更新后的原第 6880 行，10:54:07.0464330Z。
- shard 1，job 159275637244：原第 532 行，10:43:23.1732906Z；更新后的原第 6909 行，10:58:49.2844912Z。
- 四行都为 full_workspace=true、partition_mode=nextest-hash、full_selected_packages=196，当前 shard packages 长度也为 196。
- 两 job 分别是 hash:4/4 与 hash:2/4，tested=0344d651、base=8ff72549。
- 初始计划各有三条 runtime build：CLI、code-mode-host、rmcp 双 binary；更新后的计划各有四个 runtime_binary_artifacts。
- 这些实际原行由 root 独立读取/解析；本审阅已亲读 fixed planner blob f1a5bcd6fcce0f2087faf0210b66ba9dc8a68400 的 595–880 行，与其执行语义相符。原日志分片索引在研究 ref 8e5896a0fc4f78a5060bd66ee73c4e8146e5a1ba 的 research/cell_system_audit_20261223/platform_snapshot_v19/ci_cancelled_originals/MANIFEST.json。此补记不冒称我重新完整核过两份 6.8 MB 原日志。

## 收紧后的结论

V1 中“须由实际 plan 核定 full workspace”的条件已由这些原行闭合：本次两个非零 shard 确实保留全 196 包范围，分片只作用于 Nextest identifiers，完整 helper 构建也已进入。不能把这些 shard 的冷构建成本理解为四分之一 workspace。源码注释与 120/40 job 预算的不对称因此是与本次运行直接相关的配置问题，而非仅假设分支。

原时间线仍是两个 job 各在开始后 40m13s 出现 cancelled，40m19s 终态，分别测试已开始/仍编译。该吻合支持 job 预算不足的解释；它仍不直接证明 cancellation actor，也不能把取消写成断言失败、OOM 或已完成的套件。

在当前仍运行 jobs 完成或 root 明确策略前，不 push、rerun、取消。后续最小资源修订可考虑将所有 full-workspace shard 的有限 job 冷构建预算与现有 shard 0 对齐；保留全解析、同一 feature 集、原测试名册、每测试期限与原失败。预算值的充足性仍需新一次明确授权结果，不能由本补记保证。

本补记 0 新执行、0 工作树修改、0 CI/ref 操作；V1 原件不变。
