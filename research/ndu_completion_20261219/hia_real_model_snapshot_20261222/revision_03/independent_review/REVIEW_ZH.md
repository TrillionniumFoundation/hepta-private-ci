# Fresh-context 真实模型副本事务：独立只读源码审阅

## 结论

本审阅覆盖 revision_02 的八个 Python 入口及其 SOURCE_BINDINGS、协议、两个配置和 API 原文证据，共 13 件；首末完整文本逐字相等。
绑定文件为 8519 B，SHA256 549dc3ff58730c865d3e20d721b9582dc977fe3b6bc52f00621040a1f82d214a。
另全文读取六个旧 owner 模块并逐个核对绑定 SHA；读取固定 repaired service 的完整 259640 B 和 store、runner、process-output 源码。
API_SOURCE_EVIDENCE 内列出的全部 service 函数原文均确实包含于该固定 service 字节中。
除下列最终文件数量门之外，本次限定语义审阅未发现第二个确定阻断。
这不是实际 HIA、Native、模型或资格执行通过。

## 确定缺陷 F1：写最终两文件后没有重新核文件数量

run_model_copy.inventory 在父 OUTPUT_MANIFEST.json 与 RESULT.json 写入前要求 count <= 2048。
随后父进程新增这两个文件，末尾只重新检查 final_bytes <= 64 MiB，没有最终 count 门。
因此预结果库存为 2047 或 2048 时，允许以实际 2049 或 2050 件结束，违反协议的最终最多 2048 件。
这是源码合同边界，不是对本固定运行实际会接近上限的预测。
应保持原 2048 和 64 MiB 上限，在成功末尾同一扫描对实际最终数量与字节一起检查；实际 H 必须在检查与 stdout 后 deadline 门通过才可认定成功。
Root 已要求保留 r2、以 create-only r3 修复；本报告不把尚未读回的 r3 视为已审通过。

## 实际 service API 与新 context 绑定

普通 _reference_call 对请求先进行规范 JSON 快照，未选择替换 journal、producer 或 execution profile。
新入口只复制原已封闭 store，保留旧 context 时间戳；随后通过八次普通工具调用产生新 workload、cost、context、candidate、Core proof、emit、machine proof 和 evaluate。
context 的预算为 1700000 ms，正常 adopt 使用同一新 context 的 candidate、build、verification 和 evaluation 引用。
实际 _verification 检查 context、candidate、installation 及 proof-binding/assumptions；_build_inputs 检查 context、native artifact、target/backend 与构建内容；_required_claims 在 evaluate/adopt 再消费这些门。
实际 _hia_adopt 还检查 evaluation 的 context/candidate/installation，并重新读 native 与 baseline，执行普通条件 slot 发布。
AgentStore 的内容键包含 kind 与 metadata；同一 ELF 字节在新 context 下不会因此误复用旧 context 的 native 元数据。
当前请求中被摘要的字段为 ASCII 字符串、整数和普通容器；新入口规范 wire 与实际 service digest 的字节定义一致。
实际 lease generation 是规范十进制字符串，新的 backend 没有沿用旧 adapter 的整数假设。
这里只核验普通 API 对固定程序的接线，没有把旧已过期 context 续期，没有替换 runner。

## 程序证明、实际输出与异常

新 admission 固定一个来自真实 7103/k4 bias 的 u64 case；没有再次声称运行旧 12+4 资格。
固定 Core/ELF 内容、两次构建、五个 SMT obligation 的 query/solver 身份及 sat/unsat 返回均有实际收据消费门。
evaluate 保留 baseline/candidate 的 reference/native 四次 child 输出，要求唯一 ordinal 0..3，同一请求摘要/context/artifact、完整双流字节 SHA、已排空 pipes、组不存在和真实返回码。
lease 调用继续使用固定 service.invoke_lease 与原 run_native_batch；每次要求完整输出收据、128 次调用中的相应输入绑定、一个实际返回字及同一 lease/generation。
实际 runner 在异常时将 process_output_receipt 附到原异常；新 backend 保存 first_error 与 evidence_error，并把观察写入旧 word ledger。
没有因缺少输出、超时或未决而把记录变成已完成，也没有自动重复同一 Native 调用。

## Owner、完整模型与恢复

六个旧 owner 模块字节保持原绑定；SQLite FULL/WAL、完整 head 条件比较及 flock 继续提供主机上的序列化。
在首个正向字调用之前，ledger 持久预留 64 正向和 64 逆向，共 128 个 lifetime slots，并逐调用先写 intent。
新 ModelSnapshotOwner 使用同一旧 _begin/_finish/_publish 与 ledger；64 字提交属于独立副本，不能称硬件 CAS 或 Native 多字原子写入。
模型构造协议读取原 STEP600、导出 generator/actor、保存候选 bias、PROPOSAL 和 MODEL_ROLES；完整 21 角色按固定顺序组成 119864 B。
仅 [75672,76184) 的 512 B bias 区间改变，原/候选每个角色 SHA、完整保存字值与恢复后全字节均须通过。
本审阅没有解码这些 NPZ，也没有加载或调用模型；这里只核实现及其固定输入绑定。
成功顺序为 stage 保留 parent、commit 指向完整 candidate 副本、64 次 inverse 恢复全部 parent，最后正常 release。
发生未知或最终时间门失败时，旧 _poison 保留 intent/UNKNOWN 并 fence head；代码不会自动 inverse、release、adopt 或换 key 重试。
completed replay 和 stale/conflicting request 是独立的预定检查，不增加 Native 调用。

## 预算与边界

| 层 | 固定界限 | 解释 |
|---|---:|---|
| 新 context | 1700 s | 实际 service 创建时间的总墙钟门 |
| admission 阶段 | 300 s | 同步调用前后检查的 cooperative 返回门，不是独立硬抢占 |
| 事务 | 1330 s | 128 × 每次至多 10 s 加原 cleanup reserve，开工前检查剩余预算 |
| worker | 1700 s | 单调时钟，收尾与 stdout 后再次检查 |
| owned child | 至多 1710 s | 原进程组/完整流 owner |
| outer | 1750 s | 包括最终写入与 stdout 后检查 |
| H 请求 | 1800 s | 待 Root 真实派发与独立读取终态 |
| 输出 | 64 MiB / 2048 件 | 字节末门存在；r2 数量末门有 F1 缺陷 |
| Native 内存 | 256 MiB | 原 disposable child 限制 |
| H 内存/CPU | 1 GiB / 200% | 请求界限，不是已观察到的费用 |

原两次 admission Native 与后续 128 次 word Native 分开记录；VM、build、SMT、IO、实际调用耗时都有相应证据来源。
模型 forward、注册模型 Linear MAC、浮点 continuation、全局 NDU、科学 quality adoption 和生产应用均没有在这套事务中发生。
部分结果内的 passed 快照不能替代实际外层 H 终态、最终库存及 deadline 门。

## 审阅范围

全文语义覆盖八个新 Python、六个旧 owner、owned_command 和 entry_common，以及固定 service 的相关普通 context/candidate/proof/emit/evaluate/adopt/lease 路径、store.put/get、process-output journal 和 runner。
service 完整字节被读取并核固定 SHA；未宣称逐行审计其所有其他 profiles 或整个 4453 文件父仓。
13 件主审对象首末完整回读身份与辅助源码 pins 见 READ_IDENTITIES.json。
本审阅 0 import、0 AST、0 HIA/Native、0 模型/梯度/LP、0 NPZ 解码、0 Git；没有修改原 source、旧运行或任何 UNKNOWN。
