# F7 R5：coverage / Store8 约简与最终入口独立静审

## 结论与范围

在 helper、proof、receipt、最终入口和绑定范围，未发现确定的执行或数学阻断。D1 是确定的描述性错误：SOURCE_BINDINGS.json 顶层 source_revision 仍为 4，本包 schema/root、请求和入口结果为 5；该字段不参与 run_f7 门。已同步 Root/作者，作者将另做 create-only 元数据修订；本报告保留旧值，不冒称修订已完成。

固定根 /home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/revision_05；SOURCE_MANIFEST.json 4,385 B / d14ccb3c27ab3a9e83bb024c52d4429137fc32a3c99763c856062d806036bff2。A/B 与最终新增入口/元数据合计 20 件、174,884 B 完整首末读回相同；12 件未变内容用以前全文读取的相同 SHA 原件核新清单，没有声称本轮重读其 R5 路径。

没有 import、AST、simplify、parser、SMT、模型、Native、编译、H/process 或 Git 执行。仅做字节/元数据比较和文本 patch 重建。未读新 R5 实际结果；R4 部分结果只作历史身份参照，不能代替当前查询。

## 精确差异

| 对象 | 字节 | SHA256 |
|---|---:|---|
| hia_affine_f7_observable.py | 12256 | 96375c18cc5f06b694b2d755178c329a599f71fe1d6481297eef620cc8458922 |
| hia_affine_f7_proof.py | 16542 | 3fd68d9936a6b509798df16881f3b768619003a9659be1b0f0b605f4011a7145 |
| hia_affine_f7_receipt.py | 11924 | d88b646e90a08d6abfe21e5e45e54e5b9f5767055bf6cb556f6db90a2ff5d614 |
| source/run_f7.py | 15545 | 23f29cab4ef2375db2cbf6782079b235fa7e205bb442b7d5865e7323fe155fb3 |
| SOURCE_FREEZE.json | 4078 | 13cf2a358cf34a50c9ac6ed84dc24f149d3841cc357c8309ffafb1f39443919e |

OBSERVABLE_HELPER.patch 重构完整 205 行 helper；CORE_DELTA 的三个父文件、10 hunks、81 增/104 删逐字重构相等。入口恰为 ORDER 中 pairing→observable 与结果版本 4→5。proof 的 query_once、f6 义务、模型/两 merge/七目标、末端身份/异常段与 R4 全字节相同。原 Core、模型、DAG、identity 和案例沿用已审源；旧 identity profile 的 pairing 名字不表示运行配对。

## 等价定理

固定 _Theory.merge 从 V=0、W=M 开始，每行以相同 guard 和相同原顺序更新 V=If(g,v,V)、W=If(g,A,W)。若每个完整 A 都等于同一 M 上小端 Store8(v)，归纳即得 coverage⇒W=Store8(M,V)。多 guard 同时为真仍选同一个最后活动行，不要求互斥或跨侧双射。

本次索引4 coverage 查询实际 UNSAT 给 H⇒rc∧mc∧¬cutoff。全行 return 给 ra=ma=false；完整 Store8 关系给 rm=S(M,rv)、mm=S(M,mv)。故原 D=(ra≠ma)∨(¬ra∧rv≠mv)∨(rm≠mm) 在原 H 下严格等价 rv≠mv。仅需同一函数的同余，不需 Store8 单射。

coverage 是实质条件：一侧无活动行默认为 0/M，另一侧活动返回 0/S(M,0)，M 的结果字节非零时 value 相同但 Array 不同。R5 没有无条件删 Array，也没有把 coverage 添作新的 SMT 假设。

## 当前调用和全行检查

helper 核实际 LoopCallerTheory/LoopCallerExecutor 类型、machine.t、observed 对象身份、原 _Theory.merge bound method，以及固定 Core/reference/machine source_identity。proof 直接传刚完成模型的原完整列表与两个原四元组，不重建 merge、删行、筛 guard 或重排。

本次 query_prefix 长度6，前五姓名/次序/started/returned 与答案严格为 UNSAT、SAT、UNSAT、UNSAT、UNSAT；coverage 文件固定，QueryFiles 恰完成10件、无 failure，第六尚未执行。这是当前 validate_f7 局部对象，不读旧 coverage 文件。

第一遍 identity 绑定 H15、旧 D、coverage、scalar、M、两 merge 与每行原三元组。固定 H/D 常量与此前全读的 R4 原 metadata 相同，仅证明常量出处。本次 coverage 的原断言序列必须为当前 H15+coverage，完整 parser 往返、solver.assertions、16断言、一次 parser、零新变量/额外 check/重写全部受门约束。unknown/保存失败/错身份不能开始约简。

两侧各1..512行均要求严格四字段、kind=return；逐行完整 Array 经默认纯 simplify 后必须结构等于同一 M 上固定索引0..7小端 Store8(该行u64)。同时核原 abort flags 恒 false。纯化只验证行内存，原 guard、rv/mv ITE、默认值、H 和 merge 顺序不变，结构不支持直接失败。可信前提仍是固定模型/merge 与默认 simplify 的语义保持，不是通用不可信 JSON 证明器。

## Proof / receipt 接线

仅 i==5 调 helper，传原 D、violations[3] coverage、cutoff、当前 rows/files.state/source_identity。返回 scalar 后仍以原 H 调原 query_once，实际完整保存、同上下文 parse、逐根.eq、solver.assertions.eq、check 和独立 result 文件保持。

goal_transform 绑定旧D、实际scalar、H、coverage及本次query SHA。receipt先核所有query/result完整字节，再核全行序号、整Array、两遍DAG根和确切pure工作；最后将当前obligations[4]、保存前缀、第六实际序列化H+scalar逐项相接。没有从旧R4部分UNSAT得到新通过。

七个主查询全保留，含最后invariants/no-cutoff/no-abort；f6 Core→jam义务和原四个SAT负例不改。完整资格仍16案例、11查询=5SAT+6UNSAT、0unknown。full_f7条件化Python模型不升级为hardware、whole-affine、公共lowering_refinement或production。

## 工作、原上限和失败

N为两侧总行数，N≤1024。成功pure工作精确为simplify=3N+2、Store=Extract=8N、structural_eq=N+2、neq3/Not3/And1/Or2、BV64常量8；与helper和receipt同一计数。原770行只作计划，不冒称未来行数。

两遍identity根数27+3N与1+3N，均≤4096；每遍65536节点、262144边、深度4096、identity字节32MiB保持。新增parser/check均0。API前后及每行沿同proof deadline，非抢占API迟到返回仍失败；费用上界不保证实际在60秒内解出。

主60秒、四负例共40秒、IO/flush后160秒、H180秒/512MiB/CPU100、每query1MiB、每metadata2MiB、最终32MiB/64文件/完整25件保持。原first_error/cleanup/部分费用/保存输出与末端deadline/H/双EOF的职责不改，不凭较早RESULT代替最终完成。

## 最终冻结和请求

SOURCE_FREEZE 28件240235B，最大单件36062B，符合原32件/65536B上限；条目与最终MF一致。请求R5源路径、同selection SHA、新v5 key，--freeze-sha256与实际freeze相同；本审未提交请求。

入口只变两个字面，原boot执行已核字节；新源、依赖、完整编译器、实际输入及33callee原件仍按原流程首末核。公开分组完整文本为362/464/451/357/396行，全小于500，实际Git统计仍由Root承担。

D1精确位置：SOURCE_BINDINGS.json 36062B/dccd38209d6bfe25cd9f1a34eec35255e795cda11ad87f330b388a2ec97ee755 的顶层source_revision=4。其schema v5、root revision_05、freeze/request/entry=5已明确，entry不读取这个版本字段作门。原件须保留；作者后继metadata01尚未纳入本报告，不把计划修正记成已修。

## 范围保留

SOURCE_ONLY_REVIEW_COMPLETE，限定代码/数学未见确定阻断；描述性D1已记录。20件首末完整身份、12件原字节复用路径、patch/请求核对见READ_IDENTITIES.json。未读取R5新结果，不执行旧资格；R1–R4失败保留。真正通过仍待Root唯一运行，F8还需单独新来源和实际证据。
