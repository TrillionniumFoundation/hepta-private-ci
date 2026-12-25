# 发布尾段的同链证明与保存结果检查

此批只交新 proof、receipt 和三个模板反例；原 QueryFiles、bounded_read、solver_identity、query_once 逐字复用。
本批源码未执行，不将构造的未来查询计为实际 Solver.check。

## 同一接线

尾段 binder 先核完整六个原输入和固定 compiler 对应，再核原 copy 续点与尾段163 B/24指令。
证据消费者在任何新 SMT 之前完整核39个旧buffer文件；原旧18查询不重放。
新模型以自由字节Array、自由28条调用合同建四条完整线性尾段，其中三条仅用于人工反例。
每个新目标有独立保存脚本和独立JSON结果；沿原 query_once 严格比较 solver.assertions 与将保存的断言列表。
每个目标的断言数为29：原28条H加该目标；没有把前一个结果加入后一个目标的H。
固定顺序为九次真实 check，4 SAT/5 UNSAT；UNKNOWN、未返回、不符、超1 MiB或60s皆保留未决。
query_once 的既有内部错误标签含copy，是复用原函数的字面来源，不代表执行旧copy检查。
返回阶段重新读取全部旧39件、现有source和Z3身份；所有首末相同才产生条件完成状态。

## 条件摘要不循环

同一批的序号2目标只涉及调用参数、原20条H和正常index范围，不依赖摘要的可观察返回结论。
序号3仅核callee-private与实际后续读取区域，不依赖所省略内容。
这两项闭合后，原f3条件定理足以支持序号4/5使用的摘要；同批全部目标取合取才能给完成状态。
序号4/5失败不会被序号2/3成功掩盖；没有将任意目标从九项中删掉。
原f3保护caller-saved之外状态，当前模型把callee caller-saved全置为新自由字；其余未证明机器状态不在观察集合。

## 费用与首错

总计4模型run、96指令、4摘要、57/50 word读写、456/400 byte读写是当前源码手算成功值。
每个模型操作先记attempt再checkpoint/检查有限帽；模型对象在__init__前留存，初始化途中失败仍尽可能保存已记账计数。
若Z3 context等创建失败导致计数字段尚未建立，相应计量为None而非0；首错保留在原phase。
QueryFiles继续保存attempted/completed、reserved/returned字节和失败列表，部分写与关闭附错保留。
证据读取的内部未返回费用明确unknown；外层沿原IO另计实际os_read字节，二者范围不混作同一总数。
源码独立identity读取沿原5 MiB每遍、solver binding4 MiB/library128 MiB每遍上限；其actual字节未另计量的范围明确为false。
不把这些读取从整体H资源中排除；H仍由Root按原180s/512 MiB/CPU100唯一派发。

## 保存消费与范围

新receipt逐项核28条H的断言数、9脚本和9独立结果、完整18个写文件、4/5实际答案、原完整证据前后及10继承+6新模块源码。
subject里的callee_summary_consumed/new_smt_executed由实际当前proof进度产生，不沿用binder阶段的false作当前完成结论。
SAT模型文本只作诊断，手动16 KiB截断标志不表示Z3自身printer输出完整valuation。
三个模板负例是162 B短窗、相对CALL目标改1 bit、completion立即数改0；只针对复制字节调用binder，不改真实image，不调用SMT。
成功case总数计划13：9查询、1全保存消费、3模板拒绝；整个执行入口与最终闭包另在下一批交付。
任何本地proof/receipt都不独立授权运行模型、提升whole-f0、机器硬件ISA、原子发布或生产准入。
