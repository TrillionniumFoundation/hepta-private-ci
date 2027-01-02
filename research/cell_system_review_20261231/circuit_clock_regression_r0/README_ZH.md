# Circuit V2：拒绝新写入的时钟回退，保持终态只读回放

固定验证基线为 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。修改三个原文件：`codex-rs/hepta-automation/src/circuit_v2.rs`、`tests/circuit_v2.rs`、`tests/circuit_v2/recovery_boundary_tests.rs`。实际补丁见 [circuit-v2-final.patch](circuit-v2-final.patch)。

## 行为变化

`claim_next_circuit_activation_v2` 在写入前拒绝早于原run或activation更新时间的 `now_ms`。新completion同样核对两个时间floor，避免恢复推进run后，旧时间的完成操作再写入。相同毫秒仍可用；这些检查继续使用原owner的时间和租约语义。

已经完成且内容完全匹配的completion仍走原只读回放分支。它不会因为较早的观察时间或过期lease产生新的写入、再次派发或后继activation。时间回退被拒绝时，完整run和activation保持不变，冷重开后也是如此。

## 实际验证

在HeptaRuntime的Mac arm64隔离检出中，使用仓库锁定Rust 1.96.0、just 1.58.0和nextest 0.9.143。三个base blob、传输补丁和最终三个源文件均绑定完整摘要；未修改Cargo.lock、features或编译flags。构建并发为2，target和TMPDIR均属于本任务。

| 命令 | 实际结果 |
|---|---|
| `just test -p codex-hepta-automation --test circuit_v2` | 10 passed、0 skipped、exit 0 |
| `just test -p codex-hepta-automation` | 169 passed、0 skipped、16 binaries、exit 0 |
| `just fmt` | exit 0，三个修改文件字节未变化 |
| `git diff --check` | 通过，仍只有预期三个文件修改 |

10个目标用例属于包级覆盖的一部分，不能相加成179个不同测试。fmt后没有重测。该资格对应Mac默认features下的automation包，未声称整个workspace、其他feature或全部Linux/HIA路径通过。

新增两个测试覆盖首次claim/complete时间回退、reconcile只推进run时间后的拒绝、完整状态不变及冷重开恢复。原终态回放矩阵扩展到更早时间并保持只读。完整成功日志：[circuit-v2-test-attempt3.log](circuit-v2-test-attempt3.log)、[automation-package-test.log](automation-package-test.log)。源身份与最终检查：[source-verification.json](source-verification.json)、[final-verification.json](final-verification.json)。

## 原失败与恢复

前两次目标构建在测试执行前分别因稀疏检出遗漏 `hia/cargo_build.rs` 和 `docs/modules/MODULES.json` 退出101。补齐同一固定基线的构建期源依赖后才进行第三次目标运行；原失败日志和结果保持。一次start响应解析问题通过原idempotency key恢复，返回reused=true、retried_launch=false，没有重复启动未知作业。

[runtime-jobs.json](runtime-jobs.json) 保留原job身份与终态；[manifest.json](manifest.json) 给出完整原件摘要。此修复闭合的是具体时钟写入边界，普通Agentd Circuit接线、并行frontier/join与全run累计成本仍按框架审计分别验收。
