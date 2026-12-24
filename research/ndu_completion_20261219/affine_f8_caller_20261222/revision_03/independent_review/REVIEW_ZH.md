# F8 R3：显式 F7 R3 来源与实际证据接线独立审阅

结论：在本轮三个 Python 改动、固定合同与入口消费范围内，未发现确定阻断。源码明确绑定 F7 R3 八源及完整实际证明；空模板不能通过。当前结论是源码审阅，未运行 import、AST、parser、SMT、H、Native、编译器、模型、provider 或 Git，也没有查询、填写或伪造 F7 实际 transport。

## 1. 阅读身份与差分

完整读取 R3 的23件167853 B，以及原已发布 V1 的9个差分目标和清单10件84139 B；合计33个文件251992 B。审阅末全部再次全文读取，文本、长度、SHA256首末相同。READ_IDENTITIES.json记录完整路径。
新源根：`/home/qian-qi/.cache/ndu-affine-f8-caller-checker-source-282018167c22-v1/revision_03`。
独立按原V1逐hunk重建全部9个patch目标，16 hunks、43增/58删，得到的新全文与本次读回字节一致。三个Python为6 hunks、10增/8删；没有执行这些Python。BYTE_CHECKS.json保留逐文件证明。
另7个Python的新完整字节长度/SHA与原已审V1完整SOURCE_MANIFEST一致。其模型语义审阅沿用本独审根的 batches_abc 与 final_entry_v1；本轮不重复声称运行过它们。

| 文件 | 字节 | SHA256 |
| --- | ---: | --- |
| SOURCE_MANIFEST.json | 3120 | 308684e333ba36f1e7c9773c376b5c9071684296798247f47fd7c003da954a44 |
| source/hia_affine_f8_evidence.py | 8815 | f6622ed47e6e9f88b70280b48547eccff273a90577c074033292a3fe86889d93 |
| source/hia_affine_f8_proof.py | 13138 | 7eba2a3036af6f924e5cceedb57ba5e85f41489aef000d2f15a960a7d36f413d |
| source/run_f8.py | 17896 | 00b72c6c966bc59479f3229948ee527e541e0717ec4b386822f956d393d6d044 |
| SOURCE_FREEZE.json | 2969 | 78f604b6a6d780fe6b71eca653d386f538546ddea22210e2d8d2ab29db3557d7 |
| REVISION_03.patch | 24342 | 113dd6051b308b8b5270ee5630e8139d875c607ae0c4e2f59ad2b3bb899cc0ce |

## 2. R3 固定来源没有遗漏 dag

evidence的F7_SOURCE_FREEZE改为c73b91fc284f6759079fc7006476d6e0eb128d33c1036c2ef838407ef4a325f9，F7_SOURCES固定binding/decode/reference/summary/machine/dag/proof/receipt八源。
八个路径/长度/SHA与本审计线刚完整读取并封存的F7 R3实际源逐一相同；dag为55789a360da361fc6fc016eca4ecaded906a54388552e5cee4bf009a0d6913e3。此依赖核对使用已有完整源读记录，不重新运行F7。
proof.F7_ROOT和run.F7_ROOT均指向独立revision_03；F7_ORDER在proof/receipt前加载dag，避免遗漏相对导入。source_identity的F7_HASHES也由完整八源表生成，实际loaded module路径与固定来源一起检查。
run要求17件继承源，实际表是原9件加F7八件，共150461 B；每件固定路径/字节/哈希，前后复核。新源码freeze实际19 payload/159522 B，整个发布包23件；单件与源码数量门未放宽。
新result.source_revision=3，且消费的F7 RESULT必须source_revision=3；旧V1/V2失败的result不符合这条完整证据路径。

## 3. 未填 transport 的失败出口与职责

已读 F7_ACTUAL_BINDING.template.json 的job/digest/exit及五个终态/EOF布尔均为null，三metadata的bytes/SHA为null，files=[]；实际请求参数仍为__ROOT_ACTUAL_F7_BINDING_SHA256__。这些是明确未决输入，没有默认success。
入口只从固定 `revision_03/transport_v1/F7_ACTUAL_BINDING.json` 按Root传入SHA读取，先要求source_freeze等于固定R3，再要求非空job、64字符digest、整数exit0及output_complete/durable/terminal_confirmed/stdout_eof/stderr_eof全部True。空模板会在构造本次CallerTheory前拒绝，不能作为资格通过。
本轮只读模板与源码，没有读取该未来实际路径，也不把其缺省值改成假结果。实际输入可在源码冻结之外create-only建立，这是显式请求输入；自身完整字节/SHA与末次相等门均保留。
实际H字段是Root已经观察事实的固定投影；entry不查询H，更不验证或产生provider控制。Root仍须独立绑定真正R3 H0、完整流与该请求的source freeze。不能把expected SHA或本报告写成已有运行证明。
F8 API只返回expected_source_freeze；不宣称该API额外读取了F7的H或出版收据。其固定源、Root transport身份及下述完整原件检查共同构成准入边界。

## 4. 全25件原件、条件证明与查询保存

f7_inventory要求manifest含24件且排除自身，三metadata pin形状严格，路径无空段/点段/反斜线/重复，所有长度/SHA有效，完整总量≤32 MiB。加manifest自身恰25件，bundle集合必须完全相同。
verify_f7逐件核完整字节后检查原schema/profile/complete/solver/同Core与image、八源身份、完整8192子frame和≤4096parent frame、原33 leaf独立合同一致。
必须有16个指定case全passed、无未运行/首错/cleanup，11次真实started/returned、5SAT/6UNSAT/0unknown；四项作用域计数仍0。仅source或部分N01通过不能放行。
固定R3 check_f7_receipt要求七主查询的DAG profile v3、完整roundtrip/solver断言相等/无额外自由常数或check及保存脚本身份；这里只读取保存证据，不重新parse或求解。
七主查询逐个与独立.result.json完整JSON相等；四负例必须按固定case顺序、sat、完整脚本长度/SHA及result相等。最后wanted集合覆盖全部25件，没有只保留有利义务。
外层再核33旧leaf+25新F7合计58件，全路径限制在各自固定输出根，全部首末字节相等。F7内部leaf合同须与当前独立读33件所得合同完全相同，防止跨image/solver拼接。

## 5. 原模型、预算与不成功时的保存

除了三处依赖版本接线，原三个CALL的参数/返回word、同一UF摘要、volatile clobber、abort不续行、child-private投影、immutable text/12288组合栈前提均未改。七个未改Python没有借R3增加新语义能力。
F8自身query_once仍沿用原完整solver.sexpr表示，未移植F7 DAG，也未增加或减掉义务；本次不能保证F8查询实际落在1 MiB以内。超限/unknown/时间失败须保留未完成，不能抄callee成功代替。
资源仍H180秒/512 MiB/CPU100，主proof60秒、五反例合20秒、总合作截止160秒；每query1 MiB、Book256 MiB、完整输出32 MiB/64文件；18 cases/10新check/6SAT4UNSAT/23输出是计划而非本轮实际结果。
source_identity两遍5 MiB、solver身份三遍132 MiB等独立范围仍登记；17继承件150461 B小于原1 MiB包络。原全API读上包694176371 B未变，不称为硬件或loader实际IO。
所有primary/cleanup、partial query、实际started/returned/unknown、not_run仍沿原路径。最终库存、stdout flush后截止及Root真实H0/全部EOF是独立收尾条件；RESULT.passed不能单独替代。
当前源码可以审阅/发表，实际运行必须等Root收齐F7 R3真实成功证据并填规定输入。原F7 V1/V2失败与F8旧source-only版本完整保留；不重新打开旧key、不自动放宽门。
whole-affine、hardware ISA、公共lowering_refinement、三buffer与production仍未由本片证明。本审阅没有将上述任何边界提升为已完成。
