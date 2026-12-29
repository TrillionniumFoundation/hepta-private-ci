# 新 context 的独立恢复入口：仅准备

本目录保留实际 candidate、56 B packet、32 B parent/candidate、R=1、Core、object、ELF、311/204/121 环境和资源上限。只修复旧 closed-service 快照中 context 超过原 60 秒总时限的问题。冻结与 source-stage 均不授权新的 HIA 或 native；实际入口仍须 root 单独批准。

## 首败原件

原 key `wsp25-3b67-native-bias3-owned-roundtrip-v1-q1`，job `1a2b19e3383-d253-2e13a`，nonce `9dfcbf3f1b5130e63c4d36a228a36b3d` 已可信 failed/exit1、完整持久。失败在 `isolated_kernel_adoption`，官方 `hia_adopt` 返回 E_HIA_BUDGET / context / context total wall budget has expired。

原 component 保存 0 slot adoption、0 owned attempts、0 native entrypoints、0 complete owned records、inverse=false、cleanup=false。outer 保存 active_leases=0、数据库正常关闭、所有 source/environment/input after 相同。独立 immutable SQLite 检查也未见 owned 表或租约；journal 只有 adopt 请求和拒绝。候选来源门已通过。这不是参数或 radius 失败。

`entry/FIRST_FAILED_*.json` 是原字副本；完整首败包已另存。新入口只从已资格 closed-service archive 新建副本，不续跑失败 service，也不修改旧 context、created_ns、DB 或系统时钟。

## 最小官方链

实际 `_verification`、`_native`、`_build_inputs`、`_hia_adopt` 都要求 context 与相应 candidate/image/install/receipt 一致，因此不能给旧 receipt 手工改 context。新链使用正式 `ToolClient(validate=True)`：

1. `hia_artifact` 捕获固定单例 workload；`hia_context` 沿用原 compiler/target、baseline、objective、cost-policy 与完整 budget。
2. 对同一个原 canonical Core 做一次 core_admission。
3. 正式 hia_emit，并要求 Core/object/ELF 全字等于旧资格。
4. 正式 encoding_check，做新 context 的重新生成校验。
5. 正式 hia_evaluate，baseline=candidate 为同一新 image，仅运行下述已资格拒绝例。
6. 全部通过后，才用这些真实新 receipts 做 isolated adopt，再进行原实际 forward/inverse 两次 owned。

这不重跑完整30例资格，不产生或选择新程序。旧完整资格与 closed-directory gate 仍是前门，新 evaluation 只是 context-bound admission。

## 已固定的 admission 与实际调用计数

取原 WORKLOAD/ORACLE index13，id `apply_bias3_with_exact_radius:short_packet`。五个 buffer 长度55/32/32/3168/8，返回3且五个原字不变。新文件只摘取保存字段；入口重新从 pinned archive 逐字核对，没有调用 oracle。

WORKLOAD schema 要求至少1例。该 workload warmup=0、repetitions=1；服务 baseline/candidate 各执行一次 Core 和一次 borrowed native。成功路径计数：新 context1、core_admission请求1、emit请求1、encoding_check请求1、底层确定性 emission/link build2、evaluation请求1、admission Core2、admission borrowed native2、实际 owned最多2。新 oracle/model/PMF/TEST/世界/训练/checkpoint 写入均0。

四份 observation 核 status 与全部 buffer hash；两个 Core ledger 必须是原 Core、原10M policy、原24ticks extent路径。两个 native report 各 measured_calls=1、warmup=0、repetitions=1，无额外 trap 子进程。不能把 admission 与 actual owned 合称只有两次 native。

调用前相关实际数量设 null，只有完整原回执后才填2；API attempts 独立计数、每项至多1。失败时不把未确认内部执行数写成0，也不自动重发。

## 同 ELF 与新 metadata 合法并存

原 `hepta/hia_agent_store.py` 为21825B，SHA256 `d51503beefbf043075deb7e626f1810b42d8842a51da21f4f71abddf1a3f0f9e`。`put` 去重键是 `digest({sha256, kind, metadata})`。同 ELF 加新 context 形成新的 artifact row；底层 content-addressed payload 可共用，但旧 row metadata 不会覆盖。已有 payload 会先逐字比较，不能用新数据替换。

运行门进一步要求：fresh image 等于原38520B ELF；object artifact/ref/hash相同；fresh metadata 严格等于 old metadata 只换官方新 context。原 context DB row 仅 SELECT 读取，包含 created_ns/attempts 的完整 row 必须 before/after 相同。原 context artifact、原 native metadata、原 Core、新 context/receipt/image 均加入 capture，在 owned adopt前、forward后、inverse后复核 raw 与 metadata。

新的 context record 仅准许 sampled_at/workload 两字段变化；其余 target observation、cost-policy、预算、installation、core policy 一律相同。context 本身不授予执行或模型采纳权限。

## 保持的真实候选与 owned 生命周期

原8项实际来源输入及可信链不变。candidate_provenance.py、environment.py、restore_closed_service.py 全字不变。真实 event/frontier、R=1、parent/candidate 与 belief 第四 word 门均保留。

fresh admission成功之后才可能创建 slot/lease。原 owned durable intent/completion、generation 原字符串、SQL canonical request/result、5个 retained buffers、实际 forward 返回32B送入inverse、最终完整32B恢复都保持；没有改 invoke_once 或成功cleanup的语义。

任何异常不自动inverse、close、release、重试或增加预算；未知保持原owner/原job证据。只有两次实际确认返回且所有 byte/source门通过，才执行原 success cleanup。此结果仍只是研究 returned-byte lineage roundtrip，不是同一个live allocation、checkpoint写入、质量判定或生产采纳。

## 资源与完整封存

父CPU45/65秒、AS1GiB、alarm60秒；H外限75秒、1CPU、512MiB、nice19。新context总wall60000ms、每native10000ms、memory268435456、每Core10M不变。native子CPU10/10与原编译最多60秒子预算均不超父hard65；不扩大预算容忍失败。

每文件8MiB，输出全目录含manifest和RESULT总32MiB，独立FINAL_GATE重新全目录核验。原 inputs、新 source、approval、protocol、closed archive、311/204/121环境均有before/after。旧archive不改，新service产生的官方record完整归档。

source stage只有原字复制、AST及环境hash，不restore/open service。科学请求需新批准后一次执行，失败/未知只对账原key。所有receipt均保留decision=null、无生产权限。

## 本次准备计数与来源

当前只写源码/差分/固定字段摘录/协议/请求模板并核AST及文件身份；0新context、0compiler、0Core、0borrowed native、0owned、0oracle、0实际候选执行。新结果必须等待正式单次入口和可信终态。

完整源码身份见SOURCE_API_EVIDENCE.json，逐函数源码门见SOURCE_DIFF.patch。原qualification/first failure/context/workload/oracle的精确来源pin均在entry/PROTOCOL.json与CONTRACT.json。source-only准备中的两次文本替换/AST错误发生在写RUN新版本前，修正后统一AST检查；无任何科学调用，也不是运行失败的重试。
