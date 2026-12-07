# Root 独立复核：HIA 固定条件门

审查对象：5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b；只导入本目录，生产源码未改。

已读取固定 Core、PROOF.zh-CN.md、README、独立 runner、完整 DIRECT_PROOF_RESULT_V2、最终 refinement SMT query/result、ARCHIVE_CHECK 与 PUBLICATION_MANIFEST。用独立 BigInt 除法重新计算三个 floor(1000000*2097152*2^24/p) 阈值，分别与冻结源码十进制字面量完全一致；没有将大整数经 JSON Number 反序列化后再回写。

数学审查确认：由私有受控 Gram 的正定下界推出 pM/(lambdaQ) 的保守条件数界；双字分解中的32位乘加/进位上界与75位最终数值相容。固定 profile 将比较化为三个 u64 阈值，Mhi=0 是必要条件。这些结论都依赖原始 builder 前提，伪造奇异 Gram 的反例有效。

实际独立结果绑定同一个 Core/object/ELF，记录5个义务、Z3绑定与实际共享库SHA，producer_reemission_used=false。最终 query 确实对四个64位ABI输入以及caller状态建立 return/abort/caller-bytes 差异的反例公式，回执为 UNSAT；非空前提另有SAT义务。此处没有再次运行SMT，也没有证明Python模型自身正确或实际硬件全ISA精化。

runner 在实际 validator 前核对输入、209个原始源码文件、依赖及库身份，以独占开始标记避免重复执行。保留原MCP环境失败和新独立进程的不同身份，未把tool_receipt=false升级成原MCP收据。

结论：固定profile的实现、观测和独立模型证明证据相互一致，可用于该范围的复查。一般47-op版本、任意f64训练算子、来源/授权、任务净收益和PoUW仍不在结论内。180个native调用为同artifact自比较，不提供优化收益。
