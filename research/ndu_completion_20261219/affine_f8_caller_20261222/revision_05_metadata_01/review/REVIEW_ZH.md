# F8 R5 与 metadata01 独立静态审阅

## 结论

本次限定静审未发现确定执行逻辑阻断。原 R5 的 D1 是确定的描述性版本矛盾，已经 create-only metadata01 更正；旧目录保留。没有发生被本审执行的 F8 失败，也没有 F8 实际通过结论。
目标目录为 /home/qian-qi/.cache/ndu-affine-f8-caller-checker-source-282018167c22-v1/revision_05_metadata_01。
SOURCE_MANIFEST.json：3534 B / 2d86fa848a5a691b2d3eae6c7655e54b2a14bb7acd7f07191829e4e3597c5a73。
SOURCE_FREEZE.json：3625 B / ef5efdda7cd1c386a342a3cc9afe1d256b0b297ffe01f7c9d7c0968b67c93da8。
本审的 import/AST/parser/SMT/H/Native/模型/Git 均为0；仅固定文本读取、JSON/hash/差分比较及符号推导。

## 实际读取范围

本轮全文读取原 R5 全23件158785 B、原 R4metadata01 的 manifest/三差分 Python/source bindings 共5件、F7 metadata01 的 manifest/freeze 两件、新 metadata01 全15件非Python元数据。
合计45个不同文件328746 B，首末全文、长度、SHA256一致；不是原目录原子快照。未打开 .hepta 控制载荷或凭据。
新 metadata01 十Python的完整 pins 与原 R5 已全文审读正文相同；未重复读取新目录的十份副本。旧依赖正文沿用前轮已读证据，范围在 READ_IDENTITIES.json 单列。
未读取本次 F7 实际25原件或未来 F8 transport。Root报告 F7 已实际成功，不冒充本审独立核收其H和全结果。

## 精确改动及 D1

原 R5 相对 R4metadata01 仅 evidence/proof/run 三Python改变。统一补丁逐字核旧上下文并重构新全文：8 hunks、12增/12删；另外7Python完整pins相同。
原 R5 的 SOURCE_BINDINGS 顶层 source_revision=5，但 authority.revision=4；内嵌 subject 与 SUBJECT.json 仍指 F7 V1 freeze；两范围正文仍以当前口吻写 R3/八核。实际运行模块已指 R5 metadata01/de72…/十核，因此只认定来源描述矛盾。
metadata01 五描述文件的8 hunks、13增/13删逐字重构：两正文、PROTOCOL、SOURCE_BINDINGS、SUBJECT。authority改5、两subject改de72…、正文改十核及coverage/Store8准确前提；JSON另仅改变自身root与transport路径。
新MF共25件180612 B；freeze含21 payload169285 B，10Python不变。新__file__派生root、request入口/cwd、freeze SHA及新key-v5-metadata1一致。旧REVISION_05.patch/REBIND明确作历史差分保留。
发布组A/B/C/D全文行数401/431/226/305。实际F7模板仍空，不能当成真实准入。

## F7来源与完整证据消费

19继承文件是leaf六核及byte IO、call两核、F7十核。旧九项81405 B与R4metadata01绑定相同；F7十项95232 B逐项接上metadata01实际全文MF，合计176637 B。
F7_ROOT固定revision_05_metadata_01，freeze为de72ddbe13c930f014b93f069d17e96e8044cf291250be3181cea25d97507a15。
新依赖observable为96375c18cc5f06b694b2d755178c329a599f71fe1d6481297eef620cc8458922；proof为3fd68d9936a6b509798df16881f3b768619003a9659be1b0f0b605f4011a7145；receipt为d88b646e90a08d6abfe21e5e45e54e5b9f5767055bf6cb556f6db90a2ff5d614。旧pairing不在新继承列表。
entry先按pin全字节读取，再按显式顺序装载；observable位于proof/receipt之前。请求绑定的transport只能列固定F7输出根25原件，不能借旧失败目录。
f7_inventory/verify_f7要求三metadata pin、24成员加MF、完整每件字节/SHA、安全唯一相对名及32MiB总帽；还核同source/image/Core/solver、十源SHA、RESULT revision5、精确16cases、11查询5SAT/6UNSAT/0unknown、首末身份及无错误。
原leaf33件独立再读形成的合同必须与F7的传递leaf合同逐字段相同。完整58件前件不是只引用一个通过布尔值。
消费者调用固定R5 check_f7_receipt，逐查询核保存字节、DAG roundtrip与solver assertions身份，再执行check_reduction。后者连接同次第五查询coverage UNSAT、原H/AST、原merge四元组、全部return行完整Array Store8、原scalar第六目标及纯操作账本。
该约简依赖同次coverage和固定priority-merge/Store8/纯simplifier语义，不是无条件AST相同；也不要求guard双射或互斥。F8保留callee原assumptions和observable profile/equivalence scope。
F8仅消费保存证据，不重跑F7模型、simplify、parser、solver；F8自己的五目标仍保留完整scalar/abort/Array比较，没有借F7约简删除其Array目标。

## 整函数、参数与frame

固定f8为[16276,19473)、3197 B；Core12块40操作、92 SSA、frame2064 B；完整机器495指令。整source/image SHA、完整CFG/RET/UD2、全部三E8目标及窗口均须核，未只检查选中路径。
原窗口限制保持：f6为61 B/9指令，两个f7各75 B/11指令；旧decoder未扩至f13的89 B。槽映射按原first-encounter次序并逐MOV/LEA/E8/回读相接。
reference与machine对同名callee及全部u64参数共享同一pure abort/return函数；machine独立读真实参数槽并写continuation。normal保留返回字、SP与callee-saved门；volatile寄存器及CF/ZF任意新鲜；abort无caller后继且不伪写外部结果。
child-private bytes明确投影。普通RSP/RBP写仅prologue[1,4]，LEAVE紧邻RET；原memory拒读当前RSP以下，外部存储与combined stack分离。callee4096/8192 B上包由12288 B覆盖，不声称实测写量或逐字保持。
immutable text、有效初始化/不相交存储、无异步写及callee终止/frame合同均为前提。UF模型等价不自动证明IEEE全部数值、硬件ISA、public wrapper、f0三缓冲循环或公共lowering_refinement。

## 案例、资源与失败出口

原18案例次序不变。A01–A03核整函数、五义务和query custody；A04–A13对指定来源/前提破坏精确拒绝，未执行、unknown或错误异常不能作为通过。
A14–A18分别改资格模型的参数槽、返回字、abort外部写、保留寄存器及复制Core的bool.and。五者只要求错误模型SAT；A18虽固定两个1.0字值，仍是UF模型反例，不称真实IEEE执行。原Core/image不变。
新Solver.check计划为main5（1SAT/4UNSAT）及五负例SAT，共10；旧leaf15与F7的11查询只读。每对reference/machine共享summary帽1024，六对最多6144；原machine512states/65536steps、Core1024blocks/8192ops、decoder768不改。
三次成功binding共9窗口/93窗口指令；另有changed-image失败尝试。费用不把摘要记为已经执行child机器指令。
H180s/512MiB/CPU100，主proof60s，五负例合计20s，IO及stdout后统一160s截止。每query/result≤1MiB，两个QueryFiles各40文件/18MiB；完整23件结构上界26MiB，最终32MiB/64件。
原F8 query_once序列化和cap未改；F7实际成功不保证F8查询一定满足大小/时间帽。任何超限/unknown仍为incomplete，不重试。
Book256MiB不改；保守上界230246798 B以2MiB source envelope计，新169285 B仍在范围。source_identity/solver_identity/bootstrap另账，显式合并API上界694176371 B，不能等同唯一磁盘流量或性能实测。
主错、partial proof和cleanup_errors保留；finally再读source/inherited/compiler/input/transport/58前件。cleanup失败将passed改false；最末metadata/库存/stdout后deadline错误可以发生在RESULT已写之后，必须据实际H非0保留失败，不能仅采纳RESULT内passed。
成功仍须精确23输出集合、最终全文件盘点、stdout flush后deadline及外层H0/完整持久终态/双EOF。Root独占实际派发和该外层核收。

## 最终限定

D1的描述修复已静态闭合，其余所读范围未见确定阻断。实际F7 transport仍由Root填入真实完整身份；本报告未修改模板、请求槽或未来结果，也不授权或替代实际F8资格。
READ_IDENTITIES记录45件首末全文身份、两组精确差分、十Python复用、19继承pin和范围。本报告与身份文件独立create-only，原所有源未修改。
