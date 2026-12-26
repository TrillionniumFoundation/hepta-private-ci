# 固定后验资格的资源修订 v2

v1 的总 context 墙钟预算是 180000 ms。它已实际完成 Core 准入、direct ELF、编码和独立 lowering；唯一 evaluate 返回 `E_HIA_BUDGET`。从服务 sampled 时间到评价提交已达 207.961184 秒，其中 lowering 被观察完成到 evaluate 提交为 71.115 秒。这包含证明回读和编排间隔，不能当作整数后验算子的运行时间。

v1 原结果保持拒绝，完整原件母档 SHA256 是 `f9b2cfae8df19f9f4c388bad8eae7ae5458a77aa78dbcc8a1ec830c6f7d57f58`，公开派生收据逐字附在本目录。两次只读源码路由身份检查的拒绝也保留；精确数据库时刻和完整费用没有读到，未填造。没有通过改原 key、刷新旧 context 或修改服务限制来消除这次失败。

本次只改变总 context 请求预算为 600000 ms，并将全部 stage 的 request key 改为 v2 身份。native 预算仍是 30000 ms、内存仍为 256 MiB、candidate 仍为 1；两个 `u8` 到一个 `u32` 的 HIA、数学契约、独立 oracle、固定 345 案例、14 个 host 拒绝 fixture、全部 native/VM 数量、warmup 0、repetitions 1 均保持原字节或原数值。

600 秒是为正常多阶段交互预留的固定请求窗口，覆盖已观察的约 208 秒前缀以及保持不变的 30 秒 native 上限。它不是准确的运行预测，也不代表已有资源保留。当前公开工具参数允许 `max_total_wall_ms` 不超过 86400000；该结构上限不是执行授权，v2 仍须经过当前正常 context 和执行准入，拒绝时保留原件并停止。

v2 使用新的 prepare、calls、references、retained 目录；references 从空对象开始。每步只接收本轮真实返回，旧 Core/ELF/proof receipts 不作为新 context 的证据。新 source commit 未发布并经 root 授权前，prepare、import、emit、prove、evaluate 都保持 0 次。执行器仍是原逐阶段实际工具调用模块，没有自动重试或参数回退。

调度上仍先读并核对每个实际 claim 和原 lowering evidence，再进入评价；完整批量归档、额外来源诊断延至评价终态后。这样不删减证明要求，也不把交互空隙混入算子性能结果。若正常观察出现 unknown，沿原 key 取回；若 rejected，不换 key 重投。

这仍只是二元对称似然的精确整数/有理 Bayes 原语。host 的 Fraction 解码不是 HIA 浮点支持，不能外推为一般似然、全400维 HIA 数值后端、learned policy、速度收益或生产采用。
