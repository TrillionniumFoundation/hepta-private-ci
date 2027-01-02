# Record-flush R1：保存件性能审阅

## 终态与范围

原作业 `1a2d5cb15dd-2493-1106` 的保存外部状态为 succeeded/exit0，
output_complete、output_durable、terminal_publication_confirmed 均true，timed_out false。
这是执行与保管层的成功；BP只完成56/128，科学比较仍为
**INCOMPLETE_NOT_COMPARABLE**。本审仅读原JSON，没有重跑任何优化器或科学目标。

| 项目 | DIRECT | BP |
|---|---:|---:|
| 状态 | COMPLETED | INCOMPLETE_IDENTITY |
| 原因 | 无 | ARM_ACCEPTANCE_DEADLINE |
| QP调用返回 | 1 | 56 |
| 求解内部累计迭代 | 28 | 128 |
| BP反向传播返回 | 0 | 56 |
| projected updates | 不适用 | 56 |
| 独立KKT返回 | 1 | 56 |
| arm wall前缀秒 | 48.76631726699998 | 240.17291414500505 |
| arm CPU前缀秒 | 6.239628817 | 25.553855333 |

BP的128 iterations是56次投影内部累计迭代，不是128次BP更新。
Schur因子构建15次/复用113次；warm capture尝试56次/完成55次。
早期点只作诊断，原选择是全臂身份回退，不将前缀升级为最终候选。
原354保护、379域和原父预算保持，无C.score或heldout评价。

owner回收的worker CPU为32.860405秒，owner自身CPU前缀0.754976753秒；
owner wall前缀291.6698621609976秒。不同层窗口不能相减后直接命名为IO等待。

## 实际观察支持什么

PERFORMANCE_008覆盖两个臂及共享工作，creation-to-snapshot wall290.514679263秒、
process CPU32.721021989秒，active stack为空。下表是原纳秒计数十进制展示：

| 叶级IO种类 | 返回次数 | wall秒 | process CPU秒 |
|---|---:|---:|---:|
| journal_fsync | 918 | 111.094149141 | 0.040654574 |
| token_fsync | 380 | 84.164709462 | 0.050112711 |
| named_fsync | 107 | 28.340329313 | 0.007307179 |
| named_dir_fsync | 107 | 13.790914968 | 0.008422825 |
| token_dir_fsync | 40 | 1.635370362 | 0.005138465 |
| journal_write | 918 | 9.140750553 | 0.015513860 |
| token_reference_read | 19641 | 5.298855231 | 0.273561953 |

这些是整个observer窗口，不能全归到BP。token_encode_restore为95.428840368秒，
包含内部token IO，不能再与token_fsync相加。bp_run及projection/KKT/warm/save同样嵌套。
最大单次token_fsync wall20.920255220秒、journal_fsync11.558054015秒；
记录没有设备请求跟踪、网络或宿主诊断，不能据此指认底层根因。

短区间有CPU大于nominal wall：token_serialize累计CPU0.562538474秒、
wall0.160748772秒；named_write CPU0.017517602秒、wall0.002234629秒。
原采样wall→CPU→rusage不同时；观察开销、时间来源及窗口差异必须保留。
新代码增加CPU采样的wall-before/after bracket，旧值不改、不删，
不宣称已经证明历史异常的完整原因。

## 保管已完成与未完成

已全字取得7核心原件，共103482字节：RESULT、WORKER/OWNER terminal、
EVIDENCE_MANIFEST、PERFORMANCE001/008、Root外部工具观察。
原manifest报告153项/8006781字节；本7件不是全集，Root完整archive是另一任务。

私有 `Schur_RecordFlush_R1_Core_Originals.private.zip`：
31221字节，SHA256
`e40a8a8cfecd99a5593fa3bbedb299287c72ae0367a900f9792d1011e4a45bc2`。
8 members含7原件及CUSTODY_INDEX；两遍原字、CRC、成员SHA通过。
Library v0：
`libfile_fde3_f-fdd268eff2688191b6ba71e9775d40e6_8da960a3c0b48191a74898256d846263`。
公开仅聚合/原件身份，不含原nonce等私有启动字段。

## 新补丁的判别力与风险

较长同步wall区间支持测试批次提交，不能证明设备故障、因果瓶颈、
提速或128步可完成。新源码保留每次完整编码、token真实文件读回和全部审计记录；
具名文件仍原样同步、目录同步、全文核验。只聚合journal/token同步时机，
数据先于commit marker，complete与committed分别计数。
任何失败使证据对象poisoned，禁止再次提交，完整尾部保留。
最终成功仍需全部完整记录commit及原source/runtime/input/外部后核。

新合同允许硬退出时存在未提交尾部，不能冒充旧逐记录durability的同义改名。
科学臂完成屏障仍在原240秒门内，全部20MiB/480文件与外层预算保持，
marker、额外读回及观察全部计费。这是新未派发实验，必须独立审查与准入。

18项合成IO故障测试及AST检查已通过，0真实输入/优化器/模型/H调用；
不是ROG性能试验。当前scientific_execution_admitted=false。
