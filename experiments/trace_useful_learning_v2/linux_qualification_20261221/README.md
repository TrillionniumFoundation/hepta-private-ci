# Linux 实际验收、取消记录与 §9A/§9B 源码交付

日期：2026-12-21，America/New_York。

**当前完整 Linux 验收仍未通过。** 同源码真实 Codex CLI 已构建成功；ROG 的 worker gate 实际完成 49 个 PASS，另外 1 个被终止、7 个未启动。三个必须由 Linux 执行的真实成功路径已有原始记录。完整平台资格与后续 native route、Agentd 恢复/Circuit、§9A/§9B 门槛仍不能据此宣告通过。

## 1. 已发生的运行

| 阶段 | 原任务 | 实际结果 |
|---|---|---|
| desktop CLI 构建 | `1a29b89855f-d253-73d2` | exit 0；真实 ELF 1,456,902,288 B，SHA256 `eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a` |
| desktop worker gate | `1a29ba3e518-d253-75f6` | signal 15，exit −15，未进入 Nextest 执行；没有生成通过结果 |
| ROG worker gate | `1a29be4cebb-d253-7a46` | 57 项选中，49 PASS、1 TERM、7 未启动；未完成的原重试也没有补写为通过 |
| 后续 gates | 未启动 | native route、Agentd restore/Circuit、§9A/§9B Linux 均无结果 |

所有 Rust 验收均使用原仓库正常 `just test`、原 local profile 与锁定依赖。`--nocapture` 的实际日志明确忽略请求的 `--test-threads 2`；ROG 测试按串行执行。121 项 filtered/skipped 属于 selector 外用例，不能与 8 项未完成混为一类。[desktop 原记录](desktop/README.md)、[ROG 原记录](rog/README.md)

ROG 原 PASS 日志和 JUnit 的 49 个名称逐项相同。第 50 项 TERM 来自实际日志；7 个未启动名称从固定源码的 Linux cfg、完整 module path 和不变 selector 重建，明确标为 `SOURCE_RECONSTRUCTED`。没有对已退休的测试映像重新执行 `--list`，也没有把源码声明当成已执行用例。[完整 57 项](rog/SELECTION_57.tsv)

## 2. Linux 专属成功路径

以下三条在 ROG 的真实测试进程中通过：

- 实际进程映像选择稳定，并区分源指纹与可执行文件身份。
- 载入真实 artifact 和 executable，运行数值 reader，恢复两份 WAL。
- 实际 host 执行一次后冷读回，没有额外 issuer 或 WAL 写入。

原记录包括 Q24 输出 `10,485,760` 与 `5,592,405`，以及 `acquired=1、executed=1、recovered=1、cold_socket_contacts=0`。真实 Cell 输入变化影响数值输出的第四条所需成功路径未启动。fixture 的签发权、owner、lease 属于受控测试输入；同一测试进程中的 drop/reopen 不等于独立进程恢复。这些记录也不构成生产 Fleet 部署或训练速度证据。[ROG 状态及来源](rog/STATUS.json)

## 3. 源码与取消状态

两次平台门槛都对应已发布主线组合的冻结源码：whole tree `ee850c3f8d29da5bac7260d9399b173acfb3f6f8`，codex tree `0040786aab89b22d17cdd5331437fe5abdd838ad`，13,585 个源成员。安装、运行前和取消后核验的原始成员均一致。取消后源树还保留一份生成的 JUnit；报告明确区分“原 manifest 成员不变”和“完整文件系统逐项相同”。没有删除该文件来伪装源树完全相同。

ROG 取消记录为 `cancelled=true、exit_code=-15、timed_out=false`，7,200 秒预算没有耗尽。随后 `target/debug` 被外部生命周期流程退休；marker 声明 user-directed disk cleanup，相关 terminal ledger 与 retirement manifest 的摘录只含本任务及 target 条目。它们支持观察到的时间顺序，没有提供经认证的取消发起人或取消 API 调用。不能将因果写成已证实，也不能归因为 OOM。[ROG 原取消与清理说明](rog/README.md)

本交付不恢复已退休 target、不修改清理控制、不在另一目录重启同一个被取消门槛。新的 §9C 代码实施是另一个明确范围的开发任务；它不补写旧 Linux 资格。

## 4. §9A/§9B 的可复现源码交付

portable overlay 包保存两份原 patch、三份完整源清单和确定性组装脚本。main 已实际执行源组装，三个阶段分别精确得到：

| 阶段 | codex tree | 原始源成员数 |
|---|---|---:|
| 原组合 | `0040786aab89b22d17cdd5331437fe5abdd838ad` | 13,585 |
| 加 §9A | `c08390009d692f44e1f194abfd721649198aba5d` | 13,590 |
| 加 §9B | `0c6ac7368da92e1b0d6964357a185526cdf1ad88` | 13,594 |

组装 job `1a29beef65b-d253-7ae8` exit 0；源文件、模式、Git blob、完整 worktree 和 tree 都与原 pin 相同。组装阶段 wall `13.118273750` 秒，测量的是校验、解包与 Git 操作，不是训练或 Linux 功能。原包已经传到 ROG，17 个成员全部核对；ROG 组装和所列 15 个 owner + 2 个 codec 门槛都未运行。[组装说明与原记录](overlay/README.md)、[传输回执](root/TRANSFER_RESULT.json)

portable 包只排除了九个零字节工具锁 sidecar，16 个交付文件原字不变；排除列表在原 manifest 中保留。此前主机上 §9A/§9B 的成功资格仍各自绑定原源码和测试范围，不能转化成新的 Linux PASS。

## 5. 原始失败、独立核验与费用

desktop 完整 81 成员包经独立状态审阅与 root 归档字节核验。ROG 的 178 成员及 overlay 的 17 成员由 root 再核归档、manifest、展开文件，路径与内容全部一致。ROG 包保存了诊断 v2、v3 两份**字节相同**的 JUnit，root 第一版检查错误地要求仅一个文件而失败；修正版显式核对两份路径及相同 SHA，只对一个内容计算 49 个 PASS。原失败任务与修正版原始记录均保留，没有改动或重跑 Rust。

ROG 自身的辅助诊断 v1 因生成 JUnit 被当成额外源文件而失败；v2 的序号 regex 漏计空格补齐的前九项；v3 修正解析后完成 13 项自洽检查。三版源码、记录和失败全部保留，不采用 v2 的错误派生计数。[独立 desktop 状态审阅](review/INDEPENDENT_STATE_REVIEW_20261221_ZH.md)、[ROG root 核验](root/rog-ROOT_PACKAGE_CHECK.json)、[overlay root 核验](root/overlay-ROOT_PACKAGE_CHECK.json)

CLI 构建、desktop worker 和 ROG worker 的三个已观察 wall 窗口分别为 `1623.742238 / 908.335 / 642.556` 秒，合计 `3174.633238` 秒。ROG 内部编译和 Nextest 时间已经包含在其窗口中。不同 CPU 记录来自 child rusage 或 systemd unit，不能用作严格同口径性能比较。原报告另列传输、准备与诊断费用；这不是整个会话时长、模型训练时间或 20 小时持续运行声明。[费用分项](rog/COSTS.json)

完整归档包括 [desktop](linux-combination-desktop-cancelled-v1.tar.gz)、[ROG](linux-combination-rog-cancelled-v1.tar.gz)、[overlay](HEPTA_9AB_LINUX_OVERLAY_PORTABLE_20261221.tar.gz)。源码大包、CLI 与测试大 ELF 以原身份引用，未重复塞入此证据目录。
