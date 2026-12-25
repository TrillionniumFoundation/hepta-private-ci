# F8 R3：显式绑定 F7 R3 的固定来源
状态：SOURCE ONLY；尚未收到 F7 R3 成功原件。本包没有执行 parser、SMT、Native、模型或 H。
## 原历史完整保留
F7 V1 H 1a2a95254d7-d253-1f31f 实际 exit1：query byte cap。
F7 R2 H 1a2a973f058-d253-1f6b0 实际 exit1：unsupported operator:if；parser/check 均0。
F8 V1 已发布 source-only，F8 R2已在独立目录保存23件167760B且全部全文回读；两者均未运行。
F8 R2 的 SOURCE_MANIFEST.json 为3120B/cef6b0ab0048b08ec1026171e15e20689b4fb1c3f812e5113dc753c124ea7ec0。
不覆盖这些源码/结果，不把失败的 metadata 或改变 transport 当作完整 callee 证明。
## 本次与已发布 V1 的三个 Python 差异
evidence：固定 F7 R3 freeze c73b91fc284f6759079fc7006476d6e0eb128d33c1036c2ef838407ef4a325f9；
纳入 dag 并固定八源 SHA，要求实际 RESULT.source_revision=3。
proof：F7_ROOT 指向独立 revision_03/source，来源集合从同一八源表派生。
run：F7_ROOT、dag先于proof加载、17件继承输入、自身source_revision=3同步。
其余七Python与已发布V1逐字相同；原三个调用点、frame、UF摘要、五义务和18案例均不变。
REVISION_03.patch 直接对已发布V1同名文件生成，便于Root无需先发表未运行的F8 R2。
## 真实证据与未决输入
F7 R3八源与其DAG profile v3、固定enum-kind映射、原sort/params门完整绑定。
consumer用固定R3 check_f7_receipt检查保存查询的原AST identity、parse roundtrip和实际solver断言相同；不重放parser/check。
只有Root收齐R3 H0、三终态/双EOF、三metadata和完整25原件，才能在新transport写真实绑定。
模板的H身份、metadata pins和files均为空；source-only不预填未来通过。
旧33leaf与新25F7只读，实际callees不重跑。F7自身源/机器仍附带原loader条件。
## 原预算、范围和封存
H180s/512MiB/CPU100，main60s、五反例合20s、IO/stdout后160s均不变。
F8自己的query_once沿用V1，未因callee失败改变表示、提高帽或删减义务。
每query1MiB，最终32MiB/64文件；完整仍18case、10新check（6SAT/4UNSAT）、23文件。
17继承件共150461B，小于原1MiB包络；原694176371B显式API读总上包不变。
immutable text及与writable result/完整stack分离仍为未实测loader前提。
whole-affine、hardware ISA、原public lowering_refinement、三buffer及production门未提升。
Root唯一负责发布、实际绑定和派发。新root/key不重放任何旧请求。
