# 后继时序 Cost 合同与已启动的前瞻观察器

日期：2026-12-27。后继 HCSN 时序接口已形成机读提案；独立前瞻观察器已实际启动。**现阶段采集 first-seen 元数据和未来评价候选，没有运行模型预测，没有修改生产 worker、冻结 T=1 数据或历史交易数据。**

## 1. 历史来源能证明什么

旧 census 有 request、start/end、nonce/witness 绑定、删失与来源哈希，可以建立 producer timestamp 排序的回顾事件流。但实际 [runner_65564ce7.py](sandbox:/tmp/hcsn_stem49878/rsi_data_audit/worker_sources/runner_65564ce7.py) 中 start 的时间先生成，随后才写入/fsync started.json；terminal 时间先生成，之后还可能 cleanup，再发布 exit.json 和 witness。witness 没有 first-seen 或发布完成时间。旧 scanner 仅用文件时间确认稳定读取，未保留 observer 到达序列。

因此 end_i < start_j 不足以证明 i 的结果在 j 开始前可见；mtime 和猜测发布延迟也不能补成证据。历史数据的这个资格缺口仍保留。新采集只为新事件取得观察时间，不能追溯修复旧历史。

## 2. 后继事件接口

机读提案：[WORKER_CAUSAL_EVENT_CONTRACT_V2.json](WORKER_CAUSAL_EVENT_CONTRACT_V2.json)。每条事件包含 opaque execution/request-group ID、host、producer 时间、observer segment/sequence/monotonic time、availability 证据等级、source hashes，以及数值和 mask。

类型为 START、正常终态、TIMEOUT、CANCEL、SIGNAL、LAUNCH_FAILURE、UNKNOWN、COVERAGE_RESET 和临时 QUERY。timeout/cancel 同时存在时保留各自 flag。UNKNOWN 只表示收到未知结果的终态 receipt，不能推出子进程或外部任务成功。

候选 frontend 为 24 数值 + 24 validity masks + 9 类型 flags，共 57 维；与旧 16 维 T=1 和报价 8 维接口分别版本化，尚未创建这条新模型路径。

| 位置 | 数值 |
|---|---|
| 0–15 | 原 worker 事前请求配置及字段可用性 |
| 16 | 距上一已释放事件的 log1p 秒数 |
| 17–18 | 已观察正常完成的 log1p 耗时、nonzero exit |
| 19 | 已观察删失终态的 endpoint elapsed，单独通道 |
| 20–21 | 已观察未收到终态的总数／同类别数的 log1p |
| 22 | 距最近正常 completion observation 的 log1p 秒数 |
| 23 | coverage epoch 年龄的 log1p 秒数 |

QUERY 的 17–19 为无效零占位。历史仅使用 availability sequence 严格早于 query 的事件；query 读取状态副本，预测后才提交自己的 START，不能把自身完成或未来 padding 编码进去。这是模型内部事件提交顺序；它不自动等于物理子进程尚未开始。

## 3. 时钟、覆盖和划分规则

严格排序优先使用同 observer clock segment 的 sequence；只有独立支持的 availability 上界，才能采用时间比较。模糊同毫秒 bucket 的查询均先读取 bucket 前状态，再应用 bucket 事件；不得通过 ID 排序把同时完成提前给某个查询。跨时钟 segment、负 dt 或未界定时钟跳变需 reset/排除，不能静默 clamp。

所谓“在途数”只定义为已观察 START、尚未观察匹配 terminal receipt 的数量，排除当前目标自身。它不是完整 host 并发、队列长度、CPU/GPU 利用率。未见 terminal 时继续视为 receipt-awaiting，不从配置 timeout 猜测结束；UNKNOWN terminal 只关闭等待 receipt 的状态。未观察到 start 的 orphan terminal 不能将计数减成负数，也不能补造 start。

历史事件纳入必须依赖 START 当时可用条件。不能因为作业后来超时、失败、终态缺失或目标被 purge，而删掉其过去的 START，否则并发摘要本身会含未来信息。**监督目标 purge 与上下文纳入是两条规则。** 仅保证监督目标请求组分区隔离；合法历史上下文可能重复请求组，须如实报告。

监督划分继续固定为 UTC Dec 4–16 / 16–21 / 21–27，左闭右开。新时序版本还要求用于 fit 的标签在该 fit 结束前已实际可观察；若发布晚于原 end，需要更严格 purge。每个训练内部 fold 的目标聚合、normalizer、校准和 head 只使用该 fold 的早段 fit。后继新采集窗口不塞回这三个旧分区，须另行预声明评价划分。

默认 evaluation 在 split 边界重置动态状态并声明 burn-in。若 development/test 中先前已观察 completion 可以进入后续输入，必须明确为 **prequential predict-then-observe**：参数、拟合标准化和校准冻结，仅事件状态变化。跨分区继承旧状态另设协议，不能混在 reset 结果中。完整 episode 预编码后再截取早期预测属于未来泄漏。

时序实验应同时比较当前 16 输入 T=1、相同合法历史摘要的简单统计/回归基线，以及 HCSN 事件状态。仅扩大参数量或添加新的历史特征不能证明 recurrence 本身有收益。先前 TRAIN 的 1,869 唯一输入经验损失诊断只约束原 16 输入确定性 T=1，不约束增添合法历史后的任务。

## 4. 已实际开启的 bounded observer

冻结协议：[WORKER_OBSERVER_PROTOCOL_V1.json](WORKER_OBSERVER_PROTOCOL_V1.json)。Pocket4 durable job **1a2b761e2ad-d253-3d7c2**，stable idempotency key `hcsn-stem49878-worker-observer-v1-prospective-60m-20261227`。

实际 coverage_start 为 **2026-12-27 07:02:56 America/New_York**，预计正常收尾 **08:02:56**。启动首记录已经从目标文件读取确认，不只是 launcher 返回成功。产物目录：

`/home/alex/hcsn_stem49878/worker_observer_v1/capture_20261227_60m`

运行中写 events.partial.jsonl；正常或异常受控收尾后写 events.jsonl 和 summary.json。锁阻止并发复用同一目录，已有产物不覆盖。

预算为 CPUQuota 25%、MemoryMax 256 MiB、nice 19、采集 3600 秒、外层运行时超时 3700 秒；最多 256 个新观察目录 watch、4096 个 job、累计元数据读取 256 MiB、事件输出 128 MiB。无 GPU。inotify 响应目录事件及原子发布/close-write；没有启动时旧目录清点或反复全目录扫描。

仅允许 runner.py、request.json、started.json、child.json、exit.json、exit.witness.json。request 全字节用于哈希与结构扫描，但排除 argv/env/cwd/stdin 正文不解码、不保留、不导出；stdin.bin、stdout.log、stderr.log 不打开。executable 只导出类别。

## 5. 新观察证据的边界和已验证实况

每条记录含 observer wall nanoseconds、monotonic nanoseconds、顺序号和前一记录 SHA；start/terminal 含 job/nonce、源文件 hash 和对应先后关联。目录 fd 固定 dev/inode；文件 no-follow、owner/mode/link/size 检查及读前/读后/路径身份一致性检查；出现源版本变化会 quarantine。

预测候选需源 producer 版本已经审查、身份绑定、支持的 executable 类别、request group digest，并在覆盖开始后观察到 start，start 观察年龄介于 0–5000ms，且此前或同快照没有 terminal 文件。首次发现就已完成的短 job、startup/backfill、过迟 start 均不冒充候选。这个年龄只作质量过滤，不声称它是精确内核队列延迟。

**这里的候选时点是 first-seen START，不是证明在 child 真正启动前已预测。** 子进程此时可能已经运行。采集器没有模型、没有模型权重绑定或真实预测，所有记录都保持 model_prediction_made=false。若将来要求 request-time、pre-child-start 的 Router 评价，需要另外捕获 owner 请求/决策 receipt；当前数据最多用于声明好的 first-seen 观察点研究。它也不能追溯绑定采集前未记录的状态。

超时、取消、信号与 UNKNOWN 分别保留；只有可信、未删失、完整 durable 正常终态才有普通耗时和 nonzero 标签。若同一终态同时 timeout/cancel，两 flag 均保留。缺失结果始终未知，不当 0 或成功。

inotify overflow、clock offset 跳变超过 5 秒、source watch 丢失或预算触顶会停止合格采集并写不完整摘要。不是猜测补齐漏事件。正常截止时仍未观察终态的候选保持 pending/unknown。无启动前状态全知假设；来源只覆盖被观察的作业，不代表整个 host 工作量。

本地与 Pocket4 均通过相同 **17 项 synthetic qualification**，包括新 start、短 job、backfill、正常/删失/unknown、双删失 flag、symlink、源版本变化、hash-chain、私有 sentinel 未导出、overflow、clock jump、watch budget、root identity loss 和正常有界收尾。测试只使用任务独立临时目录的合成 metadata，不把它们加入真实捕获源。

截至首轮实况快照 UTC 12:04:27，真实 observer 文件前缀 40,379 bytes、44 条记录：10 个 start、10 个 terminal、10 个 first-seen 候选；其中正常零退出 9 个、正常非零退出 1 个。候选 start sequence 均严格早于其首次 terminal presence，再早于确认 terminal 的 sequence。前缀哈希链、monotonic 顺序、删失 mask 全部核验；没有读取冻结 worker test 标签，也没有输出逐行私有字段。

这批作业是 Hepta supervisor 实际运行的混合工作负载，其中可以包括本轮研究/工具作业；不能直接命名为自然用户语义任务，也不提供任务 utility。以上计数是观察证据资格，不是模型效果、长程 retention 或全 RSI 基座完成证明。

## 6. 交付与剩余验收

- [WORKER_OBSERVER_PROTOCOL_V1.json](WORKER_OBSERVER_PROTOCOL_V1.json)：冻结 schema、预算和来源策略。
- [worker_observer_v1.py](../../../tools/hcsn/rsi_stem_20261227/worker_causal_observer/worker_observer_v1.py)：实际已运行代码，SHA256 `c576d99b54b548e7ff96764bf1441c86c2d296a1fcbdc65c95a1c1f456b5f661`。
- [qualify_worker_observer_v1.py](../../../tools/hcsn/rsi_stem_20261227/worker_causal_observer/qualify_worker_observer_v1.py)：synthetic 资格脚本。
- [WORKER_OBSERVER_POCKET4_QUALIFICATION.json](WORKER_OBSERVER_POCKET4_QUALIFICATION.json)：目标 host 的同源资格结果。
- [WORKER_OBSERVER_START_EVIDENCE.json](WORKER_OBSERVER_START_EVIDENCE.json) 与 [WORKER_OBSERVER_LAUNCH_RECEIPT.json](WORKER_OBSERVER_LAUNCH_RECEIPT.json)：已启动的源文件证据和 durable job。
- [WORKER_OBSERVER_INITIAL_LIVE_VERIFICATION.json](WORKER_OBSERVER_INITIAL_LIVE_VERIFICATION.json)：第一段真实事件前缀的聚合验证。

采集结束还需读取 summary、核验最终 hash-chain、分开可预测候选/短 job/backfill/未知/删失，才能定稿最终可用计数。后继模型实验还需冻结新窗口划分、权重版本、prequential/state 协议、历史摘要基线和模型比较；当前没有以计划替代这些完成证据。新观察器只执行本次有界数据获取，不是小时续研调度任务。
