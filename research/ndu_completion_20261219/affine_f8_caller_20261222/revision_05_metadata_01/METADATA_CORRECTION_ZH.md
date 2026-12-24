# F8 R5 metadata01：来源描述更正
本目录create-only，原revision_05字节与独审发现保留。原问题是描述冲突，不是已执行的F8失败。
10个Python与R5逐字相同，Core/image、五义务、18案例、10查询及全部资源限制不改。
## 更正内容
1. SOURCE_BINDINGS.authority.revision：4→5。
2. SOURCE_BINDINGS.subject与SUBJECT.json中的F7预期freeze：历史V1→de72ddbe…R5 metadata01。
3. CALL_COMPOSITION_ZH与PROOF_SCOPE_ZH：R3/八核心→R5 metadata01/十核心，补coverage/Store8回执的准确范围。
4. SOURCE_BINDINGS自身root与transport路径、新freeze/request只指向此新目录。
5. PROTOCOL的实际证据状态改为Root独立核收绑定，不把源码状态当作实际结果。
其余来源、算法、状态与限制不改；旧REVISION_05.patch和REBIND_ZH是R5对R4的历史差分，保留原文。
METADATA_01.patch是本次逐文件描述差分；它不修改任何Python。
## 正常入口
run_f8的ROOT来自__file__，因此新根不需要修改代码。
F7_ROOT始终固定revision_05_metadata_01；完整十核心及RESULT.source_revision=5门不改。
Root核完F7原25件和实际H0后，在新根transport_v1/F7_ACTUAL_BINDING.json create-only写真实投影，再填新request唯一SHA槽。
模板actual_H、三metadata pin和files仍空；不预填H/PASS/未来发布。
旧transport_preparation_v1只是准备文件，不属于本freeze，不是正常入口的实际输入。
新key为显式未执行v5-metadata1；旧v5请求保留且未派发。
H180s/512MiB/CPU100、proof60s/反例20s/最后160s、1MiB query与32MiB最终库存均不变。
本修订0 import/AST/parser/SMT/Native/编译/模型/H/Git执行；不增加owner或资格层。
