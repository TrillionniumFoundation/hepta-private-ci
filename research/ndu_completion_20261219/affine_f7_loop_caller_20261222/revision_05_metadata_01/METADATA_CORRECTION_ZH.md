# R5 metadata_01：仅更正 source_revision 描述字段

独审发现原 revision_05/SOURCE_BINDINGS.json 顶层 source_revision 沿用4；原schema/root/entry均为5。
run_f7不消费该字段作执行门；这是一处真实描述不一致，不称为已运行失败，也不把旧4默称5。
原R5全部32件保持不变，本目录create-only保存更正版本；source_revision明确为5，metadata_revision为1。
十二Python全部逐字相同，helper/proof/receipt/run的实际语义、预算、16case及7+4查询不改。
SOURCE_BINDINGS的新root、协议中的目录/key、精确freeze件数及请求路径/SHA按本目录同步。
BATCH_A/B原manifest逐字保留，source_root仍指原R5停写批次；它们描述原批次来源，不是本次执行根选择。
本次实际执行根只由新SOURCE_FREEZE.root、固定新请求cwd/entry决定；入口仍以__file__所在新root读取。
新增本说明和META差分使runtime payload由28为30，仍≤原32源文件帽；各文件及总字节未扩大原资源帽。
METADATA_01.patch只列bindings/plan/protocol三件的完整字面差分，SOURCE_FREEZE/REQUEST/MF随新输入重新计算。
新唯一请求key为ndu-affine-f7-loop-caller-qualification-282018167c22-v5-metadata1；没有新H/SMT/Native派发。
原SOURCE_BINDINGS错误描述的历史保留；F8后继只能绑定本次新freeze及此后真实完整H证据。
