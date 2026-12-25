# MP1 注册成本与恢复：原包测试实际结果

固定源码为 [`71c95bc89fb6d69015108a45bd06ef07e6d09f7d`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/71c95bc89fb6d69015108a45bd06ef07e6d09f7d/codex-rs/hepta-ndu)。根代理执行原 `just test --locked --offline -p codex-hepta-ndu`，实际 H job `1a2a3455e4e-d253-138fa` 成功退出 0。完整 stdout 为 0 B，stderr 为 30,350 B，均读到 EOF；原 supervisor 确认 complete、durable、terminal publication，未超时或取消。

## 实际测试覆盖

原 nextest run ID 为 `4b0fd690-d846-4d7d-a668-803a0b1d65e5`，报告 **208 tests run、208 passed、0 skipped，9 binaries**。保存的 JUnit 恰有 208 个 testcase，errors/failures 均为 0；没有 failure、error、skipped、flaky 或 rerun 子事件，完整文本日志也没有 retry/failure 事件。没有手工重跑。

| JUnit 非空 suite | 实际通过 |
| --- | ---: |
| `codex-hepta-ndu` 库 | 179 |
| `generation_completion_feedback` | 3 |
| `generation_control_feedback` | 2 |
| `generation_execution` | 7 |
| `ndu-modality-portfolio` | 17 |

MP1 的 17 项包含新注册成本/恢复测试 8 项、新 wire 测试 3 项及原 MP1 测试 6 项。完整观察到的测试名见 `MP1_TESTS.json`；本轮没有只选这 17 项运行，而是保留原包的全部默认测试目标。

新增覆盖包括：已注册费用的 reserved/settled/uncertain 关系、未确认动作的幂等 unknown、匹配 acknowledgement 后结算、paid STOP 的恢复与无退款、恢复不能替换 live owner 或重复退费、配置/版本/phase/pending 绑定、不一致 checkpoint 即使 checksum 匹配也拒绝、未选/未确认 latent 不可任意变化，以及 wire stale/malformed/重复调用/unknown EOF 的拒绝行为。

## 执行和原始警告

采用固定 just 1.51.0、cargo-nextest 0.9.103、Rust 1.96.0 和未改的仓库 recipe；环境是已按固定 Git tree 恢复的完整 Cargo 测试依赖闭包，不是完整仓库工作树。Cargo.lock、目标选择、原 source 与 nextest 配置均未修改，没有 `--lib` 或测试名过滤，也没有以替身类型裁剪依赖。

原输出报告编译 test profile 窗口 16.18 s、nextest 测试窗口 0.195 s。这两个数不包括全部环境准备，不能解释成模型或生产路径延迟。

`WARNINGS.txt` 原样保留 14 条 warning：0.9.103 忽略 `profile.local.inherits` 键；一个 `imbl` patch 未进入本次 crate graph；原 scoped metadata 接线产生若干 package-ID 警告。没有为消除警告改配置或再次运行。原配置中的 retry 设置保留，本次实际未观察到 retry。

## 保存后身份与证据

保存结果封存作业 `1a2a3489c24-d253-13949` 实际退出 0，仅解析已有输出和核字节，没有编译/测试。全部 **10,455 项原测试源码、Cargo.lock、14 项工具/启动器/库身份** 测试后匹配。完整归档前另核了源目录中其余 1,094 个已恢复路径，全部等于固定提交的 Git blob；唯一不在固定 Git 树的文件是原 nextest 生成的 `codex-rs/target/nextest/local/junit.xml`。

原 JUnit 为 44,665 B，SHA256 `44f8437f52b16dccd249051df9b237e1c39be2e72201c06d63ff366ef4e7954f`。原 stderr SHA256 为 `13160e6039f400617235df86195921bd7ef87fa0572eb10df8b283633dc5248a`。完整原工具回包和逐段字节、源码清单、原 recipe/lock/六份 MP1 源、JUnit 与封存结果保持可追溯。

私有包 `Hepta_MP1_Registered_Cost_71c95_Actual_Test.private.tar.xz` 为 **898,176 B**，SHA256 `a5cdb0e58ff94e3d39a9233b3d4cd38f81a4db1de855fcde7ea05c178c6696b5`，包含 **33 个成员、展开 3,477,720 B**。归档作业 `1a2a34c64c8-d253-1399a` 实际退出 0，逐成员回读 size/SHA 全等，原件前后未变。详情见 `ARCHIVE_RECEIPT.json`；包留在 owned ROG 目录，未因此删除任何原件。

## 结论适用范围

这次实际通过支持固定 MP1 注册成本与恢复源码在原包中的编译和功能测试。费用是该接口注册的单位；结构恢复、非零 latent digest 和测试 fixture 不能证明真实外部生成器完成、实际墙钟/能耗已结算、持久化防回退已部署或四模态生产适配完成。没有运行新模型、启用 adopt/权限，或调用尚为 UNKNOWN 的 HIA operation；也不外推为全仓 CI、全平台或 merge 完成。
