# 固定 selected F32 原消费者：单次源码提案

本包只评价已冻结的384B字段 `7bf6f2e6…c588b`，尚未执行。它复用原384 TRAIN及64已暴露流的五种设计，恰好调用原C.score704次。原score310B和五个度量函数保持原字；没有sigmoid、Brier或NDU替代。

与旧NumPy1408任务分离：旧job `1a2d54ad89f-2493-749` 超时124，90个TRAIN记录只证明180个保存分数，EXPOSED为0。新任务从固定原始设计开始，不续跑或拼接该前缀，也不重放旧身份。三种baseline的2112个既存分数在新预测封存后读取；旧1920次bitparity仅作历史来源，不算本轮工作。

评价必须完整列出354受保护TRAIN、30未保护TRAIN、原role以及两类流的所有五设计。保护动作锚是current nonnegative residual，预算锚是zero-posterior parent；old48物理字固定是另一条件。保留错误动作不构成修复；这次没有匹配BP。64流仍为32个依赖镜像对，16对/族，无新确认集。

原始输入解析会先读取混合JSON字节，但标签数值和旧baseline分数只在完整预测seal后语义解码。新704分数、448标签、704新payoff和2112复用payoff全部保存，可独立重算描述性差值。

本版本明确采用新的有界预算：worker工作240秒、总250秒；owner成功门290秒、alarm295秒；外部300秒，1CPU。Python alarm不是单独的OS硬墙钟保证。每32条记录fsync和保存不可变前缀checkpoint；写出条数、已fsync条数和score返回数各自记录。减小fsync次数是实施改动，不预报实际提速。全部新预算须Root实际准入，不改变旧50秒任务。

源/数据/运行时均需重新绑定。优先正常云路径，但已观察的Python3.13/NumPy2.4环境不等同原3.12.3/2.3.5；本包准备原ROG环境的正常CPU回退，不改profile、不触碰未知云任务。source-only、Root唯一派发。

另附独立byte-only collector：每压缩分片≤2MiB，总输出≤24MiB，不会因完整ZIP超过4MiB而遗漏原件。收集成功不改变科学任务失败/未完成状态。公开Git只有源、协议和安全来源；私有输入和完整原件进入Library。
