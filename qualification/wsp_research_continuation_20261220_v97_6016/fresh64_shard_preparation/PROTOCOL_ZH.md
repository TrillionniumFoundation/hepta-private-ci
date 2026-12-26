# V103：完整世界分片的三臂 E 后继

## 原因和继承范围

原 V102 E 已真实运行，85207 次 Actor、56700 次额外 representation、33 个完整世界之后，在 40.054292848 CPU 秒触发原 40 CPU / 55 child-wall 合作门。其正常 collect / release 已结束；after image 为 null，child 内原来源和输入的 after 检查为 false。正式外层 input receipt 的 after 字段为 true，仅证明外层输入字节复核；不代替缺失的 child 映像闭合。原失败前缀、实际费用、源码和请求身份全部保留。本后继不采用该前缀作为成功确认，不重发原 key。

本后继只改完整世界的执行分组。G、64 个世界、两个 law、E6 / RN32 / Adam 三端点、20 个原 producer 来源、历史5520集合、全部50 F64返回、合法 mask / first-legal tie、133-word 额外表示审计、47-word 受保护返回审计均保持。9 份正大小输入合计1904185字节，另3份 G 空分包仍是有原 pin 的唯一空字节串。新阶段只读 ROG 原 E inputs；没有新熵、新模型系数、优化器、训练或质量驱动筛选。

## 固定分组与精确覆盖

只从 G 已保存的64个完整 frame 读取长度和身份。固定六片：按 `2*len(states)` 降序，平局按原 world index；逐世界交给累计 law-state 最小的片，平局按片编号；片内恢复原 world index 顺序。算法在任何新 E 结果之前固定，CPU / 结果失败后不改变片数或分配。

实际 metadata-only 准备得到 world 数 `11,10,10,11,11,11`，law-state 为 `9362,8970,8970,9382,9340,9374`，精确合计55398。每片均小于预固定12288上限。`shard_contract.fixed_shard` 在实际 child 重放64个整数分配步骤并校验 disjoint union；E 实际遍历并验证全部64原 frame SHA，只对本片世界运行模型，全部保留原全局 world/law/model 名称。

集合论覆盖只需每个世界恰属一片和各世界完整原状态轴；不假设各片统计独立，不重新采样。新 E 总预算为166194次实际 Actor、110796次额外表示调用，两 law 分别物理调用。没有采用跨 law 缓存。旧失败费用另外保留；若六片全成功，累计两次尝试分别为251401和167496次。成功率和质量不参与分组。

## 每片资源与完成条件

每片走原正式 `private-cpu-process-60-v1`：CPU soft/hard45/46秒、wall60秒、AS1GiB、FSIZE4MiB、NOFILE64、单 affinity、nice15。保留整个 child 的40CPU/55wall成功门、44CPU/58wall收尾门与原完整 kernel-FD 内容/映像检查。不是把一次CPU上限扩大到六倍；这是六个新独立科学请求，分别收费，累计总成本明确列出。

每片最多原23自有工件加2正式回执；8 FULL_RETURN parts 每件3MiB，3 PROJECTION parts 每件1MiB。沿用30MiB自有 aggregate、2MiB正式回执预留和32MiB collect cap。两日志另保留，不冒充包含在工件 aggregate 中。资源门不能保证一定完成；任何失败都正常保留原前缀，不自动重跑、增加预算、缩小剩余状态或按成功片重新定义总体。

新 key 为 `wsp601614-fresh64-v103-three-e-00` 至 `-05`。每片独立正常 plan / owned allocation / execute / collect / release；源码运输一次 stage、各 source 一次 native chunk/commit、完整 size/SHA/file-version 验收。所有 plan 均需真实权威终态与源码、9输入、25工件、private profile 对照后进入执行。unknown 只能恢复同一 controller/business/upload 身份，不能重放未知 mutation、接管他人 runtime 或自动轮换账号。源码包不自动派发任何工具。

## 输出和汇总接口

E 物理 frame 仍为 `NN/law/model`。`F50W` 每行400字节和 `VP17` 每行17字节保持，global world index 不重编号。每世界 / law 的表示审计保留原133word流、47word保护、state轴、graph轴、动作SHA和实际耗时。

每片 RESULT 明示 `shard_id/world_indices/global_world_count/global_law_states`，`complete_cohort_confirmation=false`。新 `fresh64-complete-E-shard-union-v1` 只在六片全部完整 COLLECTED/released、正式 PID / receipt / FINAL 绑定、数值合同一致、before/after实际原件完整、384逻辑frame精确覆盖后成立。该 union 保留六个独立 child/source/result/final/control，而不伪造一个单进程终态。逐帧 after-only 检查完整50字长度、原图身份、projection中的selected-Q/belief原字与FULL对应；不重新运行Actor。汇总还要求单独 COMPLETION 和权威exit0，避免将收尾超时的清单当正常完成。

V 后继同样按完整世界运行，保留 `world/NN -> law_results.models` 中原 exact `values/call_values/occupancy/pmf` 格式。原28事件 `summarize` 仅在64世界完全汇总后调用一次；不能在片内推断再挑结果或重新分配delta。V具体科学源码需另冻结审阅，当前不执行V。B/QB补充是独立两臂有限队列协议，不能塞入本原三臂 / 28事件族。

每域世界样本量仍为32；路径PMF原子数不增加样本量。原W1到pooled-CVaR总体界在alpha=.95时退化为全范围的预先说明保持。完整新队列可作冻结比较和机制坏例分析，不能仅凭描述性通过宣称总体风险泛化已闭合。

## 可审查入口与零执行边界

`derive_e_shards.py` 只对原9768字节 E 作精确一次源码替换；另外9原模块逐字保留，新增 `shard_contract.py`。`partition_saved_G.py` 独立核原GVF1字节并只读取长度/轴；`freeze_E_shards.py` 不导入研究worker、NumPy、Actor、DP或随机采样器。已运行的准备只做源码/metadata，不是新科学 dry-run。

`transport/STAGE_REQUEST_FROZEN.private.json` 与12个正常upload请求完成部署后，逐片使用 `E00..E05/PLAN_REQUEST_AWAIT_ROOT_REVIEW.json`。`control_receipt_gate.py` 只检查实际 plan 并输出审阅绑定，不执行provider动作。`collected_shard_binding.py` 从原实际G/E binder保留完整回执/工件验证，只替换明确片来源位置。`collect_union_after_only.py` 是待六片完成后的一次有界纯字节汇总；其10/11 CPU、25秒硬墙和9CPU/20wall成功门单独记账，0新推理。
