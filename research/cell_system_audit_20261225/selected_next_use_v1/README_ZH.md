# 原选中参数的一次真实消费已通过

日期：2026-12-25（America/New_York）。本切片完成旧科学 selection 后缺失的一个具体环节：在一个全新且单独计费的调用中，从原 ArtifactOwner 读取已选参数，再由普通 Reader 实际消费，核对输出和持久化终态。原 V2 评价、模型、标签和所有此前失败记录均保留。

## 实际结果

实际 job 为 `1a2ac97fdde-d253-25526`；其 `exit.json` 为 exit 0、complete、durable，stdout/stderr 均完整同步，无重试、超时、取消或截断。root 已按原 UTF-8 字节验证 24 份发布原件，核对 request、start、结果、exit 和 witness 的同一 job/nonce 与哈希。

| 检查 | 实际观察 |
| --- | --- |
| 普通 Reader | 1 次，完整结算 |
| native / solver / 标签及 E payload | 0 / 0 / 0 |
| 原输入的 fresh-state 得分 | 8,235,710（Q24 整数） |
| 新调用得分 | 8,235,710（相同） |
| 原 CURRENT 的读取前后值 | 完全相同 |
| 旧 ArtifactOwner 全部 regular 文件前后记录 | 两份原件均为 11,134 字节，SHA-256 相同 |
| 完整阶段 | 2 个；无 UNKNOWN 或未结算阶段 |
| 从首次采样到科学及阶段尾部的墙钟观察 | 2.627902474 秒 |
| 同区间进程树 CPU 观察 | 2.041029 秒 |
| 含最后结果写入后的墙钟观察 | 2.634421668 秒 |
| 阶段 cgroup 内存峰值 | 178,044,928 字节 |
| 最后结果写入后的保留输出 | 218,410 字节 |

这些时间是该一次调用的观察，不能推出加速比。源码准备、以前训练/求解/验证和最后外层退出各有自己的证据，不计作零成本；physical I/O bytes 尚未完整测量，原 ledger 的 `recorded_costs_complete=false` 保留。结果原件仍写 `CONSISTENCY_RETAINED_AWAITING_OUTER_DURABLE_EXIT`；随后核验成功的外层事实在独立 `root/SELECTED_NEXT_USE_VERIFICATION.json` 中记录，不倒改原结果。

## 真实消费路径

新的输入使用 `HeadInput::Owner` 和原 selection，SHA-256 为 `52d21652c8b94cd79ba41034c3d9126fd76784fa5e752af5ec3f0e4bc90401da`。原 A2 通过 `ArtifactOwnerCurrentReaderV1::open_existing` 打开旧 CURRENT、manifest 和 payload，保留 `ORIGINAL_OWNER_READBACK.json`。随后它在本次新目录建立 canonical Reader 所需的新消费者 owner，并完成真实 checkpoint 与输出。

这明确验证原 ArtifactOwner 的下一次消费一致性；新建的消费者参数 owner 不代表旧 CellParameterOwner 已恢复。前后文件观察也不是跨进程 atomic snapshot，更不是历史持续不可写证明。写入隔离资格另行推进。

## 固定输入与预算

选择原 V2 最后 candidate chunk 的第一条 window，是因为原 CALL 的 checkpoint_before 确为零，可以进行一次 fresh-state 一致性比较。原得分和输入在本次运行前已固定；没有重新执行其余 22 条 window、302 次 V2 Reader、科学 selection、训练或标签评估。这次调用提供消费一致性证据，不增加独立泛化样本。

新 source 由原 95 个成员逐字节复制，加五个新模块构成。root 审阅五模块与原 UnitSession/phase 接线，核对全部新源和 manifest，实际运行前固定 INPUT/GO。首次 capture 立即固定 120 秒截止；原 1200 秒 ledger initializer 仅验证兼容等式，执行 property 始终返回真实 120 秒值，没有添加虚构的 1080 秒消耗。h 外层上限为 180 秒、1 CPU、2 GiB。

## 交付及剩余接口

`source/` 保存五个新模块；`FULL_SOURCE_MANIFEST.json` 指向完整 100 成员及精确哈希；原 95 成员来自已发布 moment-v2 研究 source，其原 manifest 另存。`evidence/` 保存本次读取并逐字节核验的原始结果、phase 成本、原 CURRENT readback、旧 owner 前后记录，以及两次实际 job 的外层终态。`ORIGINAL_EVIDENCE_INDEX.json` 明确原路径与发布路径；它不声称已复制整个远端输出树。

本次闭合的是“已选参数→下一次真实普通消费→输出一致→durable outer exit”。仍需独立完成 native11 实际候选/独立评价/同一 E owner 发布/目标 journal 恢复，完整 A2 的原生写入隔离，以及 HIA 保持严格正则下界的定点算术。多代学习增益、七类细胞协同收益和 RSI 仍须在预注册的未来任务与全成本预算中验证。
