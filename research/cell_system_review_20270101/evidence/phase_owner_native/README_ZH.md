# Phase 原生 owner：固定 fa4 资格

固定源码 `fa4b030e0c4b46272140bdfe12559604f1ac183c` 的五项原始 `phase_native_*`／`phase_hia_*` 测试全部通过。实际执行的是带 `hia-native` feature 的原 `just test`，原 nextest 超时、重试及失败策略保持不变。源码清单覆盖 15,796 个实际文件，运行前后身份相同；原生输入和静态 archive 也保持原字节。

## 原测试与采集器的独立终态

| 执行层 | 实际结果 |
| --- | --- |
| 原 `just test` 子进程 | exit 0，51.735859703 秒；5 passed、0 failed、0 skipped、0 flaky |
| 原包装作业 `1a2d1d0df7c-5600-1140` | exit 1：采集器把 nextest 新生成的 `codex-rs/target/nextest/local/junit.xml` 错当成意外源码 |
| 独立只读采集 `1a2d1d5e574-5600-116a` | exit 0；读原日志、JUnit、source 快照与保留的 owner 文件，没有重跑 Rust |
| root 独立检查 | 868 个归档载荷文件全部核验；重算原 179 个案例的 1,611 个标量输出，检查退出码 0 |

原采集失败被保留，不能改写成原作业成功。五项测试的结论来自原测试子进程及其完整 JUnit；采集器错误不改变已经发生的测试结果。详情见 [RESULT.json](RESULT.json)、[ROOT_REVIEW.json](ROOT_REVIEW.json) 和 [verify_phase_owner_evidence.py](verify_phase_owner_evidence.py)。

## 已验证的行为

三个数值／接口测试验证失败及畸形 native 结果拒绝、后端身份和完整整数时钟，以及 179 个已有 ABI 输入的实际 HIA FFI 调用。共 1,611 个实际输出与同次 Rust 数值核逐位一致，与历史 HIA 固定值逐位一致；独立有理数 oracle 的最大绝对误差为 `61 / 2^53`，约 `6.77236e-15`，低于原 `2e-11` 容差。它是固定面板的数值证据，不是一般逐位等价证明；这 179 个重放输入不增加科学任务样本数。

两个真实 owner 测试验证普通提交、历史 frame 恢复、同 operation 去重、跨后端拒绝，以及完整 F64 后验的 clone／forecast。普通提交实际调用 native 两次，历史 frame 重放一次，去重和后端拒绝均不调用 native。起始时间为 `2^63+17`，未经 F64 时间转换。零 horizon 与 1,600,000 horizon 的实际子代分别选择 a 与 b，完整状态和后端身份在原日志恢复中保留。

保留的 owner 原件是 **8 个 journal、8 个 witness、2 个 debug 文本**，共 18 个文件。恢复范围为同进程关闭再打开，不延伸为新进程、设备重启、ARM／NPU 部署或新的任务收益。默认后端仍是 Rust，显式 HIA 后端失败直接拒绝。

## 身份与复核

源清单 SHA256 为 `861dd5eebbffc22ce9ac71844d00f48794fc70db0fc6da82eefb6b52a9d5042a`。实际测试 ELF 为 56,834,400 字节，SHA256 为 `d4405f8b1f98032ffd09c0e6d182ae096cb4c87e8ec1d0629638136dd137e579`，含原 `codex_hia_neuron_phase_belief` 符号。完整 ELF 留在原 desktop；紧凑原件包记录其身份及构建、链接原件。

完整 `PHASE_NATIVE_OWNER_FA4_COMPLETE.tar.xz` 为 2,207,360 字节，SHA256 为 `8c2c367072e6bdaf9e91332ee3a1e2e015fb2ef5a7e097309ef05fbfc2a20550`。包内索引覆盖 868 个载荷文件、39,665,090 字节。公开核对值见 [NUMERIC_READBACK_AUDIT.json](NUMERIC_READBACK_AUDIT.json) 与 [OBSERVED_179_CASES_DECIMAL.json](OBSERVED_179_CASES_DECIMAL.json)；JSON 中大整数仍须按整数读取。

与已发布 `888694faf9757320134dd456e501762b01d1dd91` 的 33 个固定输入比较中，32 个 blob 相同，唯一不同是 Cargo.lock。具体清单见 [FIXED_INPUTS_VS_PUBLISHED_888.json](FIXED_INPUTS_VS_PUBLISHED_888.json)。本资格仍绑定 fa4 及当时锁，不自动改称整个新主线通过。
