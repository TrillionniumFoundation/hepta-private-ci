# A1：原始构建与中止证据

本包保存 A1 V2 的 23 份冻结源码、原始输入、静态审查/GO、云端失败、两次真实 B3 编译产物，以及两次 Reader 构建取消记录。**本轮只完成两个 HIA 核的构建；106 次 f0 / 52 次 Reader 数值资格尚未开始。**

## 实际阶段

| 阶段 | 实际结果 | 后续状态 |
|---|---|---|
| V1 Colab | CLI 退出 0，但 provider failed；Core 入场拒绝 store 的非法结果个数，B3 未进入 | V1 原件保留，release 仍为 unknown |
| V2 第一次资源 plan | NO_READY_ACCOUNT，0 execute | 原 plan 失败保留 |
| V2 第二次资源 plan / 单次 execute | plan 通过；provider failed。原编译子进程尝试一次，RLIMIT_FSIZE 16 MiB 与云端 4 MiB 上限冲突；在读取 B3 image 之前失败 | V2 release confirmed，与 V1 分开 |
| ROG 原协议构建 | eligibility、update 两个 B3 编译入口实际返回并链接为库；原源/ABI/child 不变 | 2 个 .so 原字节在包内，尚未调用其 f0 |
| Reader attempt 1 | cancelled / −15，timed_out=false，647678 ms | 无最终 Reader 可执行文件，无内层完成回执 |
| Reader attempt 2 | 经单独 GO 续建后仍 cancelled / −15，timed_out=false，740712 ms | 无最终 Reader 可执行文件，第三次构建未授权 |
| 数值资格、UCI 数据、训练 | 均未执行 | 不得据构建成功声称可塑性、任务收益或 RSI |

取消请求原件没有标注 actor。不能从这两个 −15 推断 OOM、超时或发起者。两次时间之和 1388390 ms 是两个构建作业的壁钟时间，不是 CPU 计费。中途资源样本不是整个构建的全程峰值；原 target 留在 ROG，未清理，也未放入此包。

另有一个仅用于收档的 launch-unknown 作业，经官方 retire-unobserved fence 阻止旧请求未来启动。该作业历史执行状态仍是 unknown；原 821 B fence 和完整 MCP 回执在包内，不能把 fence 写成历史执行为 0。

## 如何检查

- `MANIFEST.json` 列出每个归档成员的原路径、字节数和 SHA256；自身哈希由外置 `ARCHIVE_CHECK.json` 绑定。
- `PHASE_LEDGER_FINAL_V1.json` 是新增的事实索引，不覆盖先前中间快照。
- `rog-v2/candidate/source/` 为实际 V2 源；原 V1 完整包在 `rog-v1/inputs/`。
- `cloud-v1/outputs/A1_HIA_RAW.tar.gz` 与 `cloud-v2/outputs/A1_HIA_RAW.tar.gz` 是原封不动的 338 / 324 成员包；收档器逐项解压流核对原 CLOUD_RAW_INDEX。
- `rog-v2/rog-fallback-v1/evidence/build/` 保存两个原编译输入、完整 output buffer、B3 receipt、链接日志及 .so。
- `rog-v2/reader-failure-v2/`、`rog-v2/reader-attempt2-failure-v1/` 保存两次中止的原运行时与内层日志。
- `reader-797-pins/` 保存该实验实际使用的 12 份旧 Reader 依赖原件；不偷偷改为后来发布的 R1。
- `runtime-original/` 是明确列出的本任务原 job 目录；未读取账户凭证或其它任务目录。

归档后另建新目录逐成员展开回验，不调用编译器、oracle、Reader、native 库或机器学习依赖。外置检查结果仅证明本包与所保留原件的字节一致及上述阶段合同，不能代替未完成的数值资格。
