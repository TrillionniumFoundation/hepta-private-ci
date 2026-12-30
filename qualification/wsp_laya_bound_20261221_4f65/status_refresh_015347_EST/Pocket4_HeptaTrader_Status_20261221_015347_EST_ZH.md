# pocket4 HeptaTrader 收尾只读状态刷新

**观察时刻：2026-12-21 01:53:47 EST（纽约），对应 06:53:47 UTC。** 本附录追加到此前 00:18–00:28 EST 的观察之后，保留原始记录，不把早先状态当作当前状态。

## 重要变化：资源准入已经恢复

| 项目 | 早先窗口 | 01:53:47 EST 观察 |
|---|---|---|
| trainer `admit_new_worker` | false | **true** |
| trainer 资源拒绝理由 | `HOST_FULL_MEMORY_PSI_PRESSURE` | 空列表 |
| trainer full memory PSI avg60 | 1.19 | 0.0 |
| trainer admission 时间 | 00:24:24 EST | 01:53:37 EST |
| readiness | `STALE_HOLD_HEARTBEAT`，24/24 `INPUT_UNAVAILABLE` | 相同，心跳时间 01:53:31 EST |
| 已有候选目录数 | 116 | 116 |

因此，内存 PSI 只能描述早先窗口的资源阻塞，不能继续作为这一最新快照的即时阻塞。最新 trainer admission 记录的 `MemAvailable` 为 9727799296 B，约 9.06 GiB，高于原门限 8 GiB；`historical_dataset_validation` 仍为 `PENDING_IN_RESIDENT_STEP`。随后同一快照读取的 `/proc/meminfo` 为 9744068 KiB 可用内存，full PSI avg10/avg60 均为 0。这两份内存读数来自不同的具体采样时刻。

## 守护进程仍在，未观察到匹配的实际训练 worker

三个已知 user systemd unit 均为 active/running。trainer 主 PID 3298、evaluator 主 PID 3209 仍执行 `historical_training.resident_resource_guard`；readiness PID 3214 执行 `laya_cell.source_readiness`，与初始观察相同。

在同 UID 的单次 `/proc` 快照中，按已有 `historical_training.*` 模块、source_readiness 和已知 resident Python entry 文件匹配，只找到上述三个进程，没有匹配到非 guard 的实际训练 worker。这是一个带明确匹配范围的瞬时观察，不能排除此前或此后的短时 worker。

## 数据与候选状态没有相应推进

最新 readiness 仍有 24 个 `INPUT_UNAVAILABLE`，理由未变化：

- `INSUFFICIENT_COMPLETE_HISTORY_SPAN`
- `LATEST_AUTHORITATIVE_QUOTE_NOT_FRESH`
- `INSUFFICIENT_ENDPOINT_AND_PATH_COVERAGE`

最后权威 source quote 的时间仍是纽约 **2026-11-03 23:59:12.990 EST**。`STALE_HOLD_HEARTBEAT` 的新心跳不表示出现了新鲜原始报价。本次未主动调用 broker、刷新源数据或改变 readiness 规则。

候选目录仍为 116 个。最新三个目录依次为 `c216bbf8…`、`edd94c44…`、`f059ba9f…`，名字及目录 mtime 在原观察保存的浮点精度下完全一致。最新 adapter 元数据显示 9988 B。本次只读取目录及文件元数据，没有读取权重字节或重算基座 SHA，因此没有把元数据一致扩展为一次新的权重字节审核。

`evaluator-admission.json` 仍是纽约 **2026-11-03 23:25:18.497 EST** 的历史文件，其中的 false 和 source-quality hold 理由不能作为最新资源实测。当前资源变化以新 trainer receipt 和 `/proc` 读数为准；当前数据状态以最新 readiness 心跳及其原始 source 时间为准。

## 证据与边界

只读任务 `1a29760b233-d253-2ae9` 正常 exit 0，stdout 8978 B 完整，stderr 为空，无取消、超时、重试。原始快照保存为 `POCKET4_STATUS_20261221_015347_EST.json`，比较结果为 `COMPARISON.json`，实际脚本和完整 h 回执同包保存。

整个刷新没有导入模型、训练、重新评价任何候选、重算全基座 hash、修改服务、覆盖 checkpoint 或发送订单。旧时段的科学诊断与资格结果保持原有时间和范围；本附录只更新运行状态事实。
