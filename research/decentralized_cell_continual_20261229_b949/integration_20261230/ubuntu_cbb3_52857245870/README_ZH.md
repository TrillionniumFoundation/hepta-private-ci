# cbb3 Ubuntu 原生资格：1042 通过、1 失败

固定受测提交 `cbb3af528ec0bba8b62988fe08da9ab83ae01b73`，tree `734c397c9e8c9f6333603e6066ea5a0350274ee7`。
实际 push run [52857245870](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52857245870)，attempt 1，job `163629537656`。
创建于 2026-12-30 22:55:35 UTC；最终 run 更新 23:15:11 UTC，结论 **failure**。
结果只属于这个 Linux 源和环境，不回填 Mac e468 未知作业或 b05 失败。

| 阶段 | 真实测试口径 | 含编译阶段秒数 | 退出码 |
| --- | --- | ---: | ---: |
| Python 编排控制 | 11 passed；独立于 Rust | 0.217 | 0 |
| semantic/publication/campaign 3 targets | 32 passed，0 skipped | 430.890 | 0 |
| Neuron 整 crate | 457 passed，0 skipped | 23.740 | 0 |
| learning-artifacts 整 crate | 219 passed，2 skipped | 36.829 | 0 |
| Agentd 完整 lib | 330 passed，0 skipped | 53.832 | 0 |
| 同源 CLI build | 编译成功，不计测试数 | 288.241 | 0 |
| Native trajectory / Replay / Cell 3 targets | 2 passed，1 failed，0 skipped | 18.557 | 100 |
| worker capture 定向 | 2 passed，176 skipped by filter | 23.913 | 0 |

Rust 共 1043 个唯一测试执行，1042 passed、1 failed。失败测试按原 nextest 配置自动执行两次，重试不计作两个独立测试。worker 的 176 项是范围筛选，不是整 crate 通过。artifacts 的 2 项既有跳过单独保留。

## 实际失败

唯一失败为 `native_replay_cell_head::actual_native_replay_reaches_current_head_and_writable_cell_update_owner`。
两次 nextest 观测为 0.837s / 0.826s；测试内部结果 0.81s / 0.80s，stderr 都是 `Error: InvalidConfig`。没有具体 panic 行，不编造栈。
静态定位：该源真实 `SparseConfig::digest` 要求 width 在 5..=256；fixture `NativeCellState` 传 width 4 / top_k 1，在 `native.digest()?` 即可触发该错误。修复及复验属于后继提交，本次仍记失败。

原 256-node owner 压力回归实际 PASS 16.352s。私有阶段日志到 257-capacity 完成为 15.654689123s，其中 256-view 93.33023ms，257-view 93.310666ms；原发布次数和 60s 规则未变。这不是跨机器性能比较。4096-entry 验签 memo 容量回归为 29.242s，仍执行严格验证。

## 证据与边界

`JOB_163629537656.log` 是 GitHub 工具取回的完整解码作业日志。
`*.from_job_log.json` 从真实标准输出逐行提取原始 JSON 字符串，保留原命令、源/树、时限、耗时、退出码、计数及阶段日志 SHA256；未声称从 ZIP 解包得到这些文件的原字节。
artifact 18286172594 为 103309 bytes，GitHub 报告的 ZIP SHA256 和下载回执身份单独保留。
云执行器恢复后，已从官方 artifact 下载实际 ZIP，独立核验 103309 bytes 和 SHA256 `d838c9c288a4fdeec79078a425e6151c359e55d7d28340bfa9c9cc3bc7572f1b`，并逐项校验 28 个成员的 CRC/长度/SHA256。原 ZIP 已作为 `cell_ubuntu_cbb3_52857245870.zip` 固化，15 个原 JSON 文件原字节另存 `artifact_records/`；完整阶段日志保留在 ZIP，核对与各阶段原记录的长度和摘要相同。8 个原阶段 JSON 与此前 stdout 记录解析值全部一致。

**纠正上一封存点的未验证假设：原 ZIP 没有 JUnit/XML。** 本 workflow 以原 nextest stdout 汇总计数，未收存 JUnit；因此这里不声明 JUnit 已保存或由日志重造 XML。该证据缺口不改变原日志中的 1042 passed / 1 failed，但不能回填为现存的 JUnit 原件。

原 `CLI_BINARY.json` 与 `CLI_AFTER_NATIVE.json` 一致：同源 CLI 为 563573520 bytes，SHA256 `07cf57528cc502636478cf98e9b59210d7231b55f939323076f8d42c0539d565`。本库保存的是原身份回执，未把该 563 MB 可执行文件本体加入证据。完整独立回读见 `ARTIFACT_VERIFICATION.json`。

全部阶段结束后源码仍 clean，提交/树、Cargo.lock 和 MODULE.bazel.lock 未变。
Native 阶段失败，因此 scoped fix / fmt **未启动**，最终 patch 为空；没有格式化后再测试。
本记录不把 fixture 资格解释为外部模型质量、无条件训练收益、生产默认接入或 PoUW 授权。
