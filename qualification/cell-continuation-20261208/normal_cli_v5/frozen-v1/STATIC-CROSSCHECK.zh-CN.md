# V5 五命令配置的源码交叉核对

状态：**配置已经冻结，尚未执行。** `FIFTH-FROZEN-CONFIG.json` 为 4,682 B，SHA-256 `a00e69b6a81bc07991f092f18239dfbbcdd7f06f4c8031fe5cb67038b7bccdd7`。相邻 `BASELINE-V4-CONFIG.json` 保留原 4,121 B 完整字节，SHA-256 `1d13b8e0d0ae4fbd8a9bbac6edf98b15fd1994b4c4d86a0769f6a1819dcc7bd3`。

新 namespace 为 `research:ca1a-normal-learned-readout-20261208-v5-cli`。新执行根为 `/home/qian-qi/hepta-cell-normal-learned-readout-ca1a-20261208-v5-cli-execution`；本次准备没有创建它，也没有探测或借用旧执行目录。实际启动前，driver 仍须确认新目录不存在并 create-only 建立。七个 run/fit/Dataset/ModelUpdate/source-session/ModelUse 身份在完整配置中逐一给出，互不相同，不按运行结果重新选择。

## 已核的配置与实际源码对应

| 请求 | 实际入口与静态约束 | 动态原件来源 |
|---|---|---|
| CREATE | `hepta.research-learning-command.v1`；`research:` namespace；900000 ms；data/custody 两个新目录；实际 ClockPolicy | 原返回给出独立 namespace pin，后面命令复用该原 pin |
| PROGRAM | 与 V4 完全相同的 `FeatureProcess` 与首 task，除了新 run/目录；Memory initialize 600000 ms | 实际独立 Observer Outcome 与 `native-reception/ORIGINAL.bundle` |
| TRAIN | 原始 JSON decimal 0.25/0.01；4 步；5,000,000 µs 数值预算；30,000,000 µs source；60,000 ms ModelUpdate | authored root 与 reception SHA 从刚发生的本次原件取，不能预填假 SHA |
| COLD | 只读本次 `gradient` 与实际 OriginalReturn SHA；原完整参数与原测量连接 | 必须 0 训练，不能用新拟合代替恢复 |
| LEARNED-PROGRAM | `Request::LearnedResearchProgram` / `hepta.learned-research-program-command.v1`，Linux 路径；task Memory Existing；source session 120s；新 decision ModelUse 60000ms | 四个 candidate SHA 全来自本次 TRAIN publication，再与 COLD 连接；`predecessor:null` 对应本次 rev1→rev2 |

静态源码参照是 `702ab4c48c3891a45ad4c3fbbe121ca5ee322b8f` 的 CLI、普通 learned 入口、冻结 Decision plan、Q32 行为规则及普通 fresh 训练入口。完整文件 SHA/长度与四份 driver 的 SHA 保存在 `STATIC-PREFLIGHT.json`。这只是一份源码比对，不能替代真实 Rust decoder 测试、native gate 或运行中 owner 验证。

process 的完整资产 manifest、Qwen basis、11 份原 Python source pins、CPU device、Python 路径和 60000 ms encoder 上限均与 V4 逐字段相同；两个 task 的完整 workload 路径、SHA、原 episode、objective、actor 30000 ms 与 source project 同样保持。两个 task 是已曝光的工程任务，独立科学 N 仍是 0。

`ResearchLearnedDecisionPlanV1` 不接受 caller 传入 winner、概率或风险阈值。新 request 的 candidate 全部来自本次实际 readout；输入只是外部精确 pins，不授 qualification。行为规则仍由原生固定代码给出，完整 action 包含 left/right/abstain，质量是 winner 3×2^30、loser 2^30、abstain 0。它只为两个程序提供正支持，不能推广成对 abstain 的正支持 OPE。一次 OS u32 及同 word 的 authored 比较无额外抽样；TV 或 sampled action 未变也不触发拒绝和重抽。

## 仍须等实际门禁的字段

当前没有创建可执行的 `execution-pin`。实际 `RESULT.json`、`POSTFIX-RESULT.json`、最终编译 source commit、完整二进制 SHA、四 crate/CLI/held 的实际 count、原失败与 UNKNOWN/V4 成本回执位置及 SHA 都须由真实返回填写。SOURCE→BAZEL 发生任何锁变化后，父线先提交真实锁，再冻结测试；不能把 702 的审阅 commit 冒充尚未返回的最终 compiled source。

具体执行 pin 应列出 core、cli、held 三个原阶段，并保留 catalog unique cases 与实际分阶段执行次数。core 内可能已包含 CLI，因此重复执行不能变成新增独立科学证据。driver 保留同一个完整校验的 native executable FD，直到五条命令均结束；每条命令真实退出与原件已观察后才决定是否进入下一条。

本次只做了原 V4 配置逐字节核验、纯 JSON identity 替换、完整字段/预算相等检查、Python AST 解析和实际 Git 源码阅读。没有启动 native build/test、命令、Qwen、程序、梯度、行为 draw 或原始任务的重放。
