# 官方 SCAN 单次复现：保存证据独立审查

本次保存证据审查通过。结论限定为已发布程序、模型和 session 的忠实单次重放；没有重跑 forward、参数数组读出、grammar 生成器或编辑程序。

## 已闭合的实际链

原 H job `1a2d096d056-5600-5b` 为 succeeded、exit 0、输出完整且耐久，未超时、未自动重试。owner 与 worker 都完成，唯一直接 worker 已回收，最终进程组清理有明确记录。外部 stdout 所引用的 owner 终态与原字 SHA 相同，因而成功证据包含终态 fsync 后的真实退出；仅有 JSON 中的 completed 字段并不足以得到这一结论。

父参数 canonical SHA 在编辑前、编辑后和读出后相同。子参数 canonical SHA `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0` 与作者记录相同。原执行只改变 803975 个参数中的 257 个，涉及 jump embedding 行、I_JUMP head 行和 bias。新任务由 0/2568 达到 2563/2568；旧任务保持 996/1000，保存报告中的 fixed 和 broken 均为 0。

## 计数与输入暴露

逐次事件直接支持主持侧 10 次 forward、7201 行、一次 replay 和一次 checkpoint 保存。固定程序内部 10 次 forward、15195 行、31 个 CHUNK=512 块来自完整源码和成功控制流；它们没有被外层 hook 逐次记录。主持侧另有 18 块，总计 20 次 API 调用、22396 行、49 块。两个来源必须在报告中继续分列。

程序枚举 20910 条公开语法命令。13203 条不含 jump 的命令用于模型输出的 bias 标定；含 jump 的组合去掉裸 jump 后有 7706 条，固定每 8 条取一条得到 964 条探针。64 条旧 experience 的标签用于诊断统计。update 不读取新任务 gold test 标签，但测试输入空间已经由完整 grammar 暴露，所以不能称“未见输入”的新泛化实验证据。new_by_construction 各类有交叠，不能相加成新的样本总数。

## 原字范围与成本

独立核对本地 18 份文本，共 63102 字节，并从 immutable Git 逐份读回相同字节；19 份执行包装、冻结和配置也与准备回执的 SHA/长度一致。owner 的 manifest 含 20 个成员，其中 13 份文本在本次原字范围内，另 7 个 NPZ/NPY 二进制只核了原 manifest 身份，未取回、未解码。不能把执行端报告的 canonical 参数身份说成审查者已在本地重算过。

实际 cgroup CPU 上限为 4 核，物理内存上限为 2 GiB。程序虚拟地址空间上限为 8 GiB，NumPy 线程数为 4；这些数值与物理内存实测峰值不同。driver update 22.0669 秒、worker 结果前缀 33.9605 秒、owner 终态前缀 34.5762 秒彼此嵌套；cgroup CPU 前缀 125.034699 秒也不是墙时。此前下载的 70.484715544 秒只到最终 fsync 之前。成本覆盖仍为 reported_measurements_only，完整端到端总计为 null，不能把这些区间相加。

## 尚未由本 session 证明

三组修改的因果必要性、与同坐标 Adam 的成本和质量比较、HeptaTrader/NDU 收益、实时同缓冲回滚以及原作者 GPT 搜索过程都不属于本次结论。后续消融应独立冻结和记账，不能回写这次已完成结果。
