# Q64 v2：标准库惰性依赖修订
v1 原协议、源码、唯一 H 请求和全部失败原字保留；不重放 v1 key。
v1 在第一个 ZIP 的中心目录解析时请求 encodings.cp437，被固定 open 白名单拒绝；原 durable failed/exit1 与完整 stderr、STOPPED current_index=null/sealed=null、固定源码的语句顺序共同界定：尚未读取任一 BATCH_RESULT、解码候选或进入 quantize。工件缺席仅为旁证，不独立声称历史无执行。
v2 数值源码只在既有 import zipfile 后增加一行 import encodings.cp437，提前完成同一 Python 标准库依赖加载。没有扩大 hook 的允许路径，没有删除或放宽任何信息域门；所有分数公式、Q64 规则、305 轴和失败处理原字不变。
共同 helper 原字相同。INPUT_MANIFEST 6254B/c9027b9a… 原字相同，因此仍读取同一20构造包、原 global seal、v1 admission 中两个成功前置状态与后释放的同一独立标量结果。只改变新事件源目录、launcher 绝对路径与一次请求 ID；所有预算原样。
此准备只读源码、协议和原失败元数据，做 AST/compile，不导入目标，不读真实候选、world、checkpoint、PMF，不运行模型、LP、DP、RNG。新事件尚未执行，等待父线程完整静审与明确准入。
