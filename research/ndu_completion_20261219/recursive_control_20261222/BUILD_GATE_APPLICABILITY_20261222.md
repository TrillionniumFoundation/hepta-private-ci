# 构建门适用性修正

日期：2026-12-22（America/New_York）。

固定 main a09f6a410113eea200c5d4651d1c61d8dc7e0fea 的 AGENTS.md 规定：
改变 Cargo.toml 或 Cargo.lock 中的 Rust 依赖时，从仓库根运行 just bazel-lock-update，
并包含对应 MODULE.bazel.lock 更新。该条件不是所有 Rust 源码修改的无条件前置门。

此前 Riccati 实施合同将 Bazel 锁刷新列为首项，原请求按该计划执行。
第一次冷依赖准备达到1800秒上限，原124退出和全部日志保留；第二次用核同私有缓存继续。
两次执行不改写为通过，原请求、终态和全部日志分别保留。

代理已核当前 Riccati 仅修改8个 NDU Rust 文件，Cargo.toml、Cargo.lock 与 BUILD 均未改变。
此前将锁刷新设为必经前置门是计划额外约束，本说明据原规则纠正其适用性。
在最终依赖文件身份核同后，锁刷新记为此 source-only 变更不适用，继续 just test、fix、fmt。
已运行的 Bazel 请求保持原身份和1800秒帽，自然结束；不按PID终止、不无理由再开v3。
若后续实际改变依赖，仍按原条件刷新。

## 后续资格记录

1. 保留确切基线、目标源码、Cargo与BUILD文件的首末身份及实际差异。
2. 有 include_str/include_bytes 等编译期文件输入时，核相应 BUILD 数据接线；该规则与依赖锁刷新不同。
3. 使用 just test -p codex-hepta-ndu 等受影响crate的正常入口，保存原失败与后续修复。
4. 运行受影响crate的 just fix，再运行 just fmt；按仓库要求不在fix/fmt后重跑测试。
5. 未运行、未适用、失败、通过分别记录；执行事实以原H终态和完整stdout/stderr为准。

该说明不改变冻结数学问题、固定回归、源码或原运行证据。
Counted-law 源候选 f1190f23 的未来门说明同样按依赖变更条件执行，原bundle保持原字节。
