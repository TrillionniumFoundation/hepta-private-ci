# 受控全新进程恢复：实际结果独立只读审查

结论：这次预声明的窄窗口资格实际通过。原 native patch 已产生并完整鉴定冻结候选，原 Rust 正常 EOF/exit 0，原 Python 实际 exit 76 并被 reap；随后另一组 Python/Rust 从磁盘交接记录确认同一候选，真实调用一次 native restore，取得与原 child 全部 9988 字节一致的新工件。没有把未知 RPC、断电、生产崩溃或 HIA 质量决策混入这个结论。

本审查只读取已经完成的原始回执、私有磁盘链和公开结果；没有新 H 调用、native RPC、HIA、模型或恢复实验，没有修改原科学结果。数据核验采用 Python 精确整数，未把纳秒时间交给 JavaScript Number。

## 固定证据

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| RESULT.public.json | 30405 | 2a229e6422587deaa8c3847a4b0f7e983f0486623d08f8f0e49710f2f4f852e0 |
| EXECUTION.public.json | 7360 | 6f0d8d8f1f78033ad27a89f4350cac4bc604082502cffdb046e3a3239834ba5d |
| POST_FILE_INFO.public.json | 6738 | 32fd478b0ffbe0faf98f0f27e15a96d15a9b90baad7da7437852a9ce9fb412d6 |
| 原私有 lifecycle | 5059 | a10385f73bcd66229eb9274dc85a917238f0a2c0644965b352acb40eff08ce1d |
| 原私有 H file_info 回执组 | 12766 | f2175d77f7f7c2fd3a577b3b815affc454552213ae1f05010fb13739b151c5ca |
| INDEPENDENT_CHAIN_AUDIT.json | 706 | 7b1506c5734fe0d12c0510c2c00626c042e2f4f4fbf3870088f8e1613faf3068 |
| INDEPENDENT_RUNTIME_AUDIT.json | 785 | 4d885ccc2dffe1e0cc831f0ecb23953655cd88b84737aa7be18f2bc26a3d21ae |

协议保持 `acfd57183349dfa23a0ac24eb86a9bcf3071ff7fe75dd3ad1787b1136ef8e316`。原 source manifest 七项再次全部核对；此前独立源码审查绑定的五源没有改变。

## 实际执行与计数

唯一资格 job 为 `1a2c5ad175f-49c7-1e21e`，原 start 为 `reused=false`。原终态为 `succeeded / exit 0`、durable/complete、未超时、未取消、无自动重试，stderr 0 字节。原 stdout 字节解码与 text 一致，其最终 result 引用精确匹配本地 30405 字节的公开结果。公开 terminal 除去明确隐藏的 nonce 后，与原私有 terminal 逐字段一致。

共有 25 条顺序事件：coordinator 5、phase1 10、phase2 10。实际 RPC 回复 6 条，分别是两次 initialize、两次 tools/list、一次 patch、一次 restore；只有 2 条 mutation dispatch。不能将 25 个事件写成 25 次原生编辑。

5 个不同的 owned PID 分别属于协调者、两个 Python 和两个 Rust。原始 PID/start tick/boot/executable 身份在 wait、intent、EOF 和 aggregate 中一致。两个 Python 实际退出为 76、0；两个 Rust 都是正常 EOF/exit 0、`cleanup_signals=[]`。事件时间顺序明确满足：候选 intent → 原 native EOF → phase1 terminal → 实际 reap 76 → 新 Python 启动 → phase2 preflight → interrupted-reject restore。

## 磁盘链与真实工件

审查读取了原 private wait、candidate intent、native EOF、原 patch/restore RPC、coordinator 及两个原 private phase result，不只是检查公开布尔字段。两个阶段文件的原长度/SHA 分别为 9735 字节 `dbde0bd9…b2043d`、12103 字节 `0072aa54…597a8`，与实际 wait 引用及 aggregate 中嵌入对象一致。公开 aggregate 恰为原 private aggregate 的规定 boot-ID 哈希投影。

phase2 的原始 `reloaded_chain` 对 phase1 wait/result/intent/EOF 的引用全部对回磁盘原件；候选及原进程身份一致。补充回读的 effective patch request 元数据为 53189 字节，SHA `af7181198179307feb4adfd2213b993c131e9717bab8f5518577380ab7544a18`，与 intent 引用完全一致；该文件中的权重值没有为此审查导出。

实际 patch ID 是 `wa1_080cc08cf62595749a67707612c7b26b3b1ae9c4c89b722f617a38d2b4ec79e1`，完整工件 SHA 是预选的 `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68`。实际 restore ID 为 `wa1_65ad8b90bf96967bc3d977b234dbc07c612b56385ef66589d84abf06fa72e522`，完整 SHA 为原 child 的 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。两者都 `reused=false`、9988 字节、0600、3022 changed bytes。

原 driver 实际逐字节比较了恢复文件与原 child。独立 H file_info 再核了 17 项身份：13 项原 binary/config/协议/五源/五输入，以及 candidate、candidate manifest、restored、restored manifest。审查从原 H wire payload 中逐项比较 size、SHA、mode、uid、单链接及 device/inode/mtime/ctime 的精确整数；17 项均与原执行记录相等，4 个工件路径也等于真实 RPC 返回路径。候选 manifest 为 68175 字节，恢复 manifest 为 68269 字节，其内容身份均未改变。

恢复的含义是 native API 产生一个原字节工件。它没有覆盖原 source，也没有切换 active pointer 或部署生产模型。原 candidate 仍保持固定 candidate 字节。artifact ID 随这次新 source path 改变，符合原合同；不是借用先前 v2 已恢复窗口。

## 资源与既有边界

本次内层 wall 2.249450752977282 秒，cgroup peak 69246976 字节，限额 536870912 字节；1 CPU、nice 10、OOM/oom_kill/oom_group_kill 均为 0。这是本次真实资源记录，不沿用旧 v2 的约 52 MiB 估计。5 项旧 parser hard-limit 兼容检查与原保护数值未改，harness FSIZE 仍为 soft 16 MiB/hard 64 MiB。

`quality_status` 在全部结果和事件中保持 null，HIA/model/参数提案均为 0。恢复依据始终是预声明的 `PREDECLARED_INTERRUPTION_IS_REJECT`，不是把已知 PRICE 0/3 或任一 HIA status 0 当作本次新评价。

原 Rust 全体 binary 仍绑定旧 `2d6af0fc…805f`，实际 binary SHA `ac9ff767…350664`；不会继承尚待整合的 0d1 PR 树资格。该实验没有新增正式 MCP recovery 路由、可信外部模型回执、全局 owner 事务锁、未知 RPC 效果恢复、掉电恢复或生产 active-pointer 事务。原失败 v1、成功 v2 及最初平台拒绝仍各自保留。

## 发布层历史

`PUBLICATION_HISTORY.public.json` 保留两项导出问题。首次过长本地复制命令在进程创建前被拒绝，之后分块读取已完成文件，没有重复远端实验。初版派生 `STAGING.public.json` 的纳秒整数被 JS Number 舍入，原 stdout、实际文件、源/协议/科学结果未变；原版没有覆盖，精确版本另存 `STAGING_EXACT.public.json`，SHA `e28a67402b564de4aecf6a7c66583df3f8ec02c9407e7431c2b08706f6f51094`。本审查使用原始字节和精确 Python 整数核身份，不使用旧舍入投影证明纳秒一致。

审查最终计数：新 native/HIA/model/H 远程调用均为 0；原科学源及结果改动 0。新增文件仅本审查和两份只读交叉核验摘要。
