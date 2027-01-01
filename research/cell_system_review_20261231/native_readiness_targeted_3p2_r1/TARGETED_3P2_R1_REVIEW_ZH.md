# 原三项 CLI 失败与两项 capture：独立 R1 验证完成

本次独立执行通过了原三项 CLI 用例和两项完整 capture 目标。外层退出码为 0，原始终态确认输出完整、持久保存，没有自动重试、取消或超时。完整证据目录的前后只读清单均不含 `FAILURE.json`。

这是一项范围明确的后继验证。原 R3 的 797 项执行仍记为 **794 通过、3 失败**，另有两个原始 ignored 测量未运行；其后缓存保管检查失败也保留。本次结果不能被合并为一次“797 项全部通过”。

## 改动与实际运行范围

生产源码保持原 R3 的 59 个候选文件逐字不变。唯一新增改动位于 `codex-rs/hepta-agentd/src/shared_terminal_runtime_test_support.rs`：Unix fixture 在独立短临时目录中创建自身根，仍执行 canonicalize，并对实际 socket 路径调用 `SocketAddr::from_pathname`。生产 canonical 路径规则、Unix socket 限制、业务超时以及进程继承的全局 `TMPDIR` 均未放宽。

| 实际目标 | 执行结果 | 未执行范围 |
|---|---:|---|
| 原 lattice、authored、stopping 三项 CLI 失败用例 | 3 通过，0 重试 | 同库其他 340 项按预先冻结的精确筛选跳过 |
| `native_terminal_capture_durable_driver` 完整目标 | 1 通过 | 未过滤该目标内用例 |
| `native_terminal_capture_durable_history` 完整目标 | 1 通过 | 未过滤该目标内用例 |

两份实际 JUnit 合计包含 5 个 testcase，无 failure、error 或 skipped 元素。库测试输出同时明确记录 340 个未选用例；不能因 JUnit 不列这些未选项而宣称全库没有过滤。

原三项 CLI 用例的 nextest 段为 2.108 秒；两项 capture 的 nextest 段为 1.916 秒。包含源码和缓存核对、复制、实际编译、格式检查、执行及结果保管的外层输出耗时为 294.111848 秒。这些时间口径不同，本报告不据此主张性能改进。

## 原件与执行身份核对

已完整取回并核对 128 个原始证据文件，共 12,089,604 字节。私密原件包的 129 个成员（128 原件及一份清单）通过 CRC、逐文件大小和 SHA-256 检查。全部 22 个执行阶段的完整 stdout、stderr、回执及子进程收尾事实均与原始终态相符。

冻结输入、实际测试输入、最终源码三份完整包中的 60 个文件逐一比对相同；其中原 59 个文件也与原 R3 完整源码包一致。唯一 fixture 的原像 Git blob 为 `dc82b933962d928295bc4d6f5578c19bed131aae`，候选 Git blob 为 `9ab7a04af702f7bc916ac0b9d4eab8d73d079058`。

执行复用原 R3 的 source-built Codex 和 worker，分别对完整文件校验 SHA-256；新改动只在 `cfg(test)` fixture 中。两项 capture 使用实际 Codex app-server 和原 Agentd 路径，不能用 worker 身份代替 Codex 身份。没有通过额外模型或云科学实验取得本结果。

新 target 独立复制原 R3 的三棵缓存子树，对 91,846 个普通文件核对独立 inode，保留源缓存的完整元数据及所选文件字节检查。最终检查确认这些受检原件未变；**未选缓存文件的完整字节哈希没有核验**。此前拒绝的原 R1 缓存没有再用作输入，也没有被修写为成功。

## 资格边界

本次闭合的是短 socket fixture 修补在原三项失败上的实际回归，以及此前未运行的两项完整 capture 目标。它不提供 current-main64 合并候选、新物理 consumer、默认 Cell registry、学习 Outcome 关系或持续 RSI 的执行资格。

`TARGETED_3P2_R1_RESULT.json` 是去掉主机账户路径、运行任务标识和原请求的公开派生结果；完整原始请求、终态、源码、日志、JUnit 和缓存清单保存于私密证据包。`review_saved_targeted_3p2.py` 只读取这些既存文件进行数据复核，不导入或执行项目 runner，不启动 Rust、模型或 provider。
