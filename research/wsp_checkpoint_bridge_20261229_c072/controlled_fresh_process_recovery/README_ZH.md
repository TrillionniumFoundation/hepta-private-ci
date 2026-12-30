# 受控中断后，由全新进程完成真实原生恢复

唯一一次资格执行已通过：阶段 1 真实产生并完整鉴定一个新候选，确认原 Rust 正常 EOF 后按预声明返回 76；阶段 2 的全新 Python/Rust 从磁盘重新核实意图、实际 ID、原 owner 终态及完整工件，再调用真实 native restore。恢复工件的全部 **9,988 字节**与原 child 相同。

这个结论限于“候选已确认、原 native 已正常退出、同一外层 coordinator 仍存活”的受控交接。策略是 `PREDECLARED_INTERRUPTION_IS_REJECT`，**quality_status=null，HIA=0，模型前向=0**。本次没有新质量评估、参数拟合或交易行为，也不构成未知 RPC、断电、全局 owner 竞争或生产崩溃恢复资格。

## 原始执行事实

| 项目 | 实际记录 |
| --- | --- |
| 唯一资格 H job | `1a2c5ad175f-49c7-1e21e`，durable succeeded，exit 0 |
| 另一个仅暂存 H job | `1a2c5ac8198-49c7-1e204`，create-only 复制，native/HIA/model 均 0 |
| 阶段 1 Python | PID 4011318，实际 wait/reap exit **76** |
| 阶段 1 Rust | PID 4011324，正常 EOF、exit 0、无 TERM/KILL |
| 阶段 2 Python | PID 4011337，实际 wait/reap exit **0** |
| 阶段 2 Rust | PID 4011338，正常 EOF、exit 0、无 TERM/KILL |
| Native mutation | patch **1** 次、restore **1** 次，二者 `reused=false` |
| 原身份 | 13 项 binary/config/protocol/执行源/输入，运行前后完整身份相同 |
| 资源 | 512 MiB、单 CPU、nice 10；峰值 **69,246,976 字节**，零 OOM |
| 实际资格 wall | **2.249450752977282 秒**；仅工件检查，不是模型推理耗时 |
| 最终观察 | 无同 config 残留进程；未创建 active pointer 或生产激活 |

新 patch ID 为 `wa1_080cc08cf62595749a67707612c7b26b3b1ae9c4c89b722f617a38d2b4ec79e1`，新 restore ID 为 `wa1_65ad8b90bf96967bc3d977b234dbc07c612b56385ef66589d84abf06fa72e522`。它们是本次新 source path 下的实际返回 ID，没有复用已完成恢复的旧 v2 窗口。

候选 SHA 是原冻结 direct 候选 `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68`；恢复 SHA 是原 child `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。只涉及 A3 的 768 项原支持、3,022 个 changed bytes。原 native receipt 的 `source_modified=false`、`behavior_evaluated=false`、`production_eligible=false` 未改变。

## 可核验的交接链

冻结入口先核协议及五份执行源 SHA，再从核过的字节加载。两个阶段均使用 `-I -S`，逐项检查旧 parser 所需的 inherited hard limit、实际 cgroup 和同 config owner。沿用既有 binary `ac9ff767…350664`、config `8aacd687…5e4134` 与原 source `2d6af0fc…805f`；不继承后来 Runtime 全组件资格。

阶段 1 保存并 fsync 候选意图和目录项，意图绑定真实 patch RPC、实际 ID、完整候选和 manifest 身份、原请求及原 Python/Rust 身份。原 native 正常 EOF 后再保存其终态，Python 才以 76 结束。外层实际 wait/reap，并将真实退出码与阶段结果散列持久化。

阶段 2 从磁盘重新读取这条链，核实原 owner 已终止、原 source/config/binary 不变和候选完整字节/manifest。它使用从原 RPC 读取的实际 ID，在另一 Rust 进程内执行 restore。最终反向 manifest、源路径、parent ID、候选身份和全部恢复字节逐项通过。

任何 mutation 派发后但完整工件验证前的状态仍保留为 unknown/unverified；错误 envelope 不能证明零效果。没有未知 RPC 自动重试，也没有 `finally` 无条件恢复。实际执行没有触发这些失败分支，不能把未触发分支称作故障注入覆盖。

## 独立读取与证据文件

原 `RESULT.public.json` 是 **30,405 字节**，SHA `2a229e6422587deaa8c3847a4b0f7e983f0486623d08f8f0e49710f2f4f852e0`。`EXECUTION.public.json` 是 **7,360 字节**，SHA `6f0d8d8f1f78033ad27a89f4350cac4bc604082502cffdb046e3a3239834ba5d`，保存原耐久终态及实际两阶段退出码。

`POST_FILE_INFO.public.json` 记录结束后的独立 H 文件读取：13 项原身份，加候选、恢复工件及其两个 manifest，共 **17 项**大小、SHA、mode、device/inode/mtime/ctime 逐整数匹配。四个工件路径与真实 native RPC 返回路径相同。

`PROCESS_HANDOFF.public.json` 保存去敏的真实 wait 及原 native EOF；`EXTRA_CHAIN_READBACK.public.json` 另确认两个原 phase 私有结果文件与 wait 引用散列、聚合结果一致，原 coordinator 与 intent 一致，并以 H 元数据核对原 effective patch request 的大小/SHA。未为这些只读核查再次执行任何 native 调用。

原始私人 RPC、完整生命周期、boot ID、intent 和私有结果保存在 Git 外。公开 projection 对 boot ID 作哈希，去除 launch nonce 和 SSH 目标。权重、原 patch 值和完整 native manifest 内容不进入此公开包。同行结果审查在相邻独立 review 中记录，不能用源审替代实际终态。

## 发布过程中的两个问题

首次将所有原输出合在一条本地导出命令时，exec server 在创建进程前拒绝，原因是 argument list too long。随后将已有不可变输出分四个有界批次复制；没有重新派发原任务。

初版 `STAGING.public.json` 由 JavaScript 解析派生，纳秒整数超出精确范围而发生舍入。原 `STAGE_STDOUT.public.json` 字节、实际暂存文件、冻结源和资格结果均未改变。初版保留，**暂存身份以 `STAGING_EXACT.public.json` 和原 stdout 为准**；`PUBLICATION_HISTORY.public.json` 列出每个发生变化的时间字段及原/新散列。SHA、字节数和权限字段不受影响。

源冻结清单 `SOURCE_MANIFEST.public.json` 保持原样，覆盖执行前七项。最终目录清单另纳入两份源审、实际结果、只读回执、发布历史和结果审查。旧 conditional v1 失败、旧 v2 成功及所有模型科学结果均未覆写。
