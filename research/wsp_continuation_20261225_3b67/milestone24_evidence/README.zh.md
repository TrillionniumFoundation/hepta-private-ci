# M24：CPU600 兼容证据、真实 wire 修复与已保存 TRAIN 事件扫描

本交付包含三项不同层次的完成记录：CPU600 退役兼容校验器的离线资格、真实 `legal` 字段解析修复，以及修复后的 128 个既有 TRAIN 世界事件扫描。三者不相互替代。本目录的整理仅复制已保存源码、终态和结果，并去除公开件中的私有路径；没有新增科学执行。

## 原失败与恢复边界

| 阶段 | 已保存事实 | 未据此声称的内容 |
| --- | --- | --- |
| 原 CPU600 云事件任务 | 控制调用已结束；保存的完整 37 行 phase 链及固定来源证明该调用未到达 `science_wrapper_execute`；之后固定任务只读记录仍为 `UNKNOWN`、一次提交、无输出 receipt/manifest | 云 runtime 已停止、部分上传已删除、原任务成功、实际退役完成 |
| CPU600 兼容候选 | 7 个 unittest、91 项固定检查通过；38 项 runtime 来源 before/after 相同，control/router 证明一致 | 已安装候选、已调用退役接口、已更改 DB 或原任务状态 |
| local event v1 | 首 world0000 的 `FULL_SIX_ACTION_MASK` 拒绝；0 个完成 world；失败输出和原 exit1 均保留 | 旧失败已被覆盖或旧 14/64 合成菜单证明了真实输入兼容 |
| wire v2 资格 | 15 方法/72 次 API，17 返回/55 预期拒绝；固定首败 world 的两次 join 为 1 返回/1 精确拒绝 | 已完成 128 世界扫描、已验证模型质量 |
| local event v2 | 原修复来源和新独立入口执行一次，128 个世界完成，887 个完整事件区间保留，来源/输入 after 与 before 相等；独立 outer 和可信 exit0 均保存 | 全 Actor 机器行为等价、radius 约束候选已采用、泛化收益或生产采纳 |

CPU600 候选只为这个版本化失败 ABI 提供兼容校验。21 个 legacy60 差分案例不等于历史完整 60 秒协议测试套件。原云任务仍须经正式通道解决其状态；本交付不安装补丁、不编辑 ledger、不为旧 ID 重发 execute。`prepare_execute` 的云准备代码曾执行，所以未到达科学入口不等于零云代码、零临时文件或零上传。

## 为什么必须修复 wire

真实 producer 的 `row.legal` 是递增且唯一的动作整数索引列表，旧消费者及其 tiny fixture 却共同使用六元素 bool mask。旧 tiny 能自洽通过，但与真实序列化不相容。最小修复在 `wire_repair/ADAPTER_JOIN.diff`：严格验证原 graph 的六 bool mask，再要求输入是 0..5 内严格 int（拒绝 bool/float）、递增且唯一，并精确等于 mask 的真索引集合。后续所有计算继续使用已验证 graph mask。

原八个运行模块中七个逐字未变；只有 `adapter_join.py` 的这处解析门修改。`TINY_WIRE_AND_GUARDS.diff` 对齐真实字段并增加八项拒绝。固定 world0000 结构资格恢复 554 physical / 569 augmented 节点，只使用原九个正占用行；不调用 event、threshold/RN、模型或新 PMF 传播。四次独立 toy root-forward 属于原合成菜单，不能计成实际 TRAIN 质量验证。

## 实际事件扫描及成本

新入口重用已经通过的 15/72 资格原件，没有再执行 tiny；旧 local 失败和原云失败证明都作为输入身份绑定。扫描只使用既有 TRAIN 原件，完整读取 128 world、57,635 physical states、60,984 augmented states、65,265 fee/closure 边以及 1,386 个已保存阈值记录。所有 644 运行输入成员 before/after 身份均核对。

| 原结果计数 | 值 |
| --- | ---: |
| 完成 world / graph | 128 / 128 |
| 正占用 physical 行与 fee aliases | 1,386 / 1,386 |
| 验证的 continuation 阈值 assignments | 886 |
| 生成的事件端点 / net items | 1,142 / 2,700 |
| 完整保留与求值的 pooled 区间 | 887 |
| 新独立 root-forward / suffix DP | 0 / 0 |
| 新模型、拟合、TEST、RN、Core、native、参数写入 | 全部 0 |

这里的 887 是事件推导的 pooled policy intervals，并非 887 次模型 forward 或独立 root-forward。128 个原 baseline PMF 被读取并与原字节/指标相核；事件累积与 exact tail 查询是这次真实新增的数学工作，不应把整次扫描称为“零计算”。

原 RESULT 报主进程 CPU **6.874498644 秒**、wall **6.937237242 秒**，其计时止于最终 ENVIRONMENT/RESULT 序列化之前。独立 outer 包含末尾门与发布，CPU **7.46918288 秒**、wall **7.55800405699847 秒**。峰值 RSS **59,768 KiB**。合同是进程级 CPU120/125 秒、AS512MiB、单 CPU affinity/nice19、inner alarm150 秒和 outer180 秒；不据此声称 cgroup 或全进程树聚合限制。完整私有曲线 gzip 1,246,721B、事件 ZIP 324,321B；公开只交各自身份，不交其中真实模型行或原世界数据。

结果保留全部区间和原 `research_selection` 数字。其范围仍是 `SPECIFIED_TWO_RN_FAMILY` 下的 TRAIN 事件投影；`actual_NumPy_candidate_equivalence=false`、`quality_evaluated=false`、`production_eligible=false`、`candidate_authorized=false`、`decision=null`。同一目录里报告的无半径限制 TRAIN 最优区间不是后续 radius/frontier 或完整 Actor 验证的结果；后者须有独立入口、来源与终态。

## 原字节、公开投影与复现范围

`PUBLICATION_MANIFEST.json`（发布控制目录）逐项列出公开文件的 bytes、SHA256、Git blob 与来源类别。科学源代码按原字节交付；`*.public.json` 仅按 `PUBLIC_PROJECTION_RECEIPT.json` 指定的 UTF-8 字节串替换去除任务/解释器绝对路径，全部长 Fraction 字符串、其他数值和排版字节保持。投影没有执行过，不能以投影 hash 代替原执行 hash。

`prefreeze` 与原 `FREEZE/PROTOCOL_PREPARED` 中的 source-only 或未执行字样记录执行前状态，后来的原资格和终态分开提供，不回写历史。`first_failure` 保存旧源、失败结果及原终态；CPU600 原资格的私有身份投影说明沿用其原公开包。

本包不包含私有 checkpoint、U4/hidden buffers、实际 world/fee/action 输入、阈值行、完整 curve/events 或 ledger。可审阅源码和合成菜单；包含原 first-world 结构及128-world真实结果的完整重现仍需按原 pins 提供私有输入，不能用公开摘要补造它们。全部原文件留在任务私有归档/原运行目录。此次整理只做源文件与保存结果身份核对，没有重新运行科学门或统计引擎。
