# 有限资源及实际运行边界

每臂一个独立 saved-only 进程；同一输入不自动重试。固定 normal 为一个 CPU、4 GiB memory limit、nice 15、1800 秒外限；入口把 CPU affinity 固定到当前允许集合中的一个 CPU，RLIMIT_AS=3 GiB，RLIMIT_CPU soft/hard=1200/1440 秒。内部 work=1500 秒，close≤180 秒；唯一绝对终止点为 `min(entry+1680, close_start+180)`。work 到期先武装该不可捕获 `_exit(124)` 截止再抛异常，最后 stdout 与 receipt 没有额外宽限，成功也在 flush 后 `_exit`。

| 对象 | 明确上限 / 实现 |
|---|---|
| 原 ZIP | 256 MiB、20000 成员；本 profile 只允许三份原 86–87 MB whole pins |
| 单 ZIP 成员 | 32 MiB；逐成员 SHA/CRC/EOF |
| 当前原逻辑 entries | 4096，严格连续序号 |
| CAS | 8192 个、每个原 raw≤16 MiB、原 raw unique≤24 GiB，全部逐项流式核；不是将 24 GiB 常驻内存 |
| CAS LRU | 96 MiB 原 raw 字节，逐 pin 使用 |
| external stencil | ≤6；完整 typed 验证，无完整 live-object materialize |
| 每个 ordinary skeleton | ≤8 fragment、node JSON总≤2 MiB、independent array+bytes≤32 MiB |
| dense | 每图≤128实例、展开词数总≤1048576；保持原类型/词/引用关系 |
| 已 materialize ordinary graph cache | 最多6；旧图弹出，完整片段验证使用原固定 GraphView 分页 cache |
| 新 reader 输出 | ≤8192已确认文件、原文件总≤128 MiB、ZIP≤129 MiB；失败 partial 文件仍留在独立输出根 |
| source installer | source ZIP≤128成员、解压≤2 MiB、Base64 stdin≤2 MiB；120秒、CPU40/50、AS256 MiB；仅 AST |

输入固定且范围与原 producer 存储上限一致；上述 cache/pool/node 上限是可以静态核对的门。Python 容器对象的总 heap 受 RLIMIT_AS 强制约束，不声称从 raw-byte 总数得到了精确 Python heap 等式，也没有基准运行证明这些新 archives 在本预算内一定完成。超限是 reader 的真实失败，不改科学结果、不放宽门。新 member reports 逐图写出，不为每个标量输出一条重复 JSON 检查；已有三份完整大原档不重包。

Reader 使用 stdlib、原 inert typed 解码和原 dense 解码，禁止 subprocess/network/NumPy/torch/producer import。允许的有限数值操作仅是已有值的整数/Fraction关系、F32→F64精确编码提升、原 F64 wrapper 减法/格式转换和比较；无任何 exp/log/cubic/模型/codec/目标计算。

本包作者完成源阅读、原字 SHA、AST、源 ZIP 的完整 CRC/SHA/EOF 与三份 metadata 序列化。未来实际 reader 的时长、RSS、完整通过、报告与 receipt 均待 root 正式执行，不填预估为实测。
