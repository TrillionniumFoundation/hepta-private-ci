# HIA encoder0 affine v2：完整保存证据
本 ZIP 收录全部 245 件原始文件、11,586,455 字节：含原 RESULT 和 OUTPUT_MANIFEST、28 项正负案例、完整流、输入/输出缓冲、编译和 bootstrap 产物及回执。成员名相对原 run_v1。ZIP 时间固定为 1980-01-01，仅用于确定打包；原 stat 身份保留在 FILE_INDEX.json。

原 RESULT 记录 28/28 返回案例通过各自指定检查。Root 已观察原 H 1a2a87c6867-d253-1d547 为 exit 0、完整持久终态和双 EOF。本打包器不查询或制造 H 回执；实际控制证据由 Root 单独发布。

lowering_refinement 仍是 unsupported_not_executed。完整 encoder/model forward、Torch GEMM 逐字等价、production adoption 均为 false。原 165810 项资格不继承。有限案例不能证明一般 lowering refinement 或已部署多模态/NDU 后端。

本次只做字节打包与核验；不执行编译、HIA/native 案例、模型、数值资格、exp/log、AD 或 LP，不修改任何旧文件或失败。成功须同时有本次实际 H exit 0；PACK_RESULT.json 写成后，最后的 deadline、close 或输出门仍可能失败，不能仅依据该中途快照判通过。

源码级有限输入 RN-even 加乘证明已另行发布于 ../finite_binary64_source_proof_v1/；该证明保留编译语义与缓冲所有权前提。完整 ZIP 已由 Root 逐字读回并核 SHA256，245 条索引与原清单及原 RESULT 全部一致；Root 未另行解压，ZIP 每成员完整解压及原始字节比较由实际归档进程执行。
