# 执行前修订：同次 BP4 隐藏表示与终态控制

本修订发生在科学 key 消耗前。原 c4f6 方法、11 源码、控制检查和协议已完整保存在 revisions/pre_hidden_capture_v1；原版未运行 Actor 或价值 DP。

静态原字比较确认 BP4 与 R3 的全部非网络字段一致，但 w1、b1、w2、b2 均不同。因此旧 R3 的 H48 不能当作 BP4 的实测表示。新版在已经计划的 baseline 前向中，用原样复用且已验证的 ObservingNumpy 截取原 tanh 返回对象，保存 76,984 行 H48，即 29,561,856 个原始字节；不追加偏置 1，不另做 tanh、GEMV、head 或 Actor 调用。transient Z48 只用于观察器内部完整性检查，不持久保存。

只有 baseline 类绑定观察器，direct/bp 两类调用原 NumPy。两个类来自同一段原始 AST 定义，模型第一层、非 B49 权重及非网络字段仍逐字一致。观察器把原参数直接交给 NumPy，并将同一结果对象返给原 readout。额外记录只针对 baseline：argmin 153,968 次，linspace、clip、exp、hidden tanh 各 76,984 次；started/completed 分别计数，不能混称三臂总调用数。原完整 Actor 230,952 次及 DP 1,062 次预算保持不变。

为完整保留隐藏表示，子进程总证据上限由 96 MiB 增至 160 MiB；单文件仍为 16 MiB。CPU、内存、墙钟、固定世界、已有末点、所有保护门槛和拒绝结论保持不变。实际压缩输出按字节计量。

独立前审另外发现父终态接收和文件持久性的具体缺口。新版以纯 terminal validator 检查 mapping、schema、key、完整协议 pin、177 个完成世界、严格非 bool 整数计数、空错误/拒绝/部分输出和 entry/worker 一致性。未知或畸形终态保留失败记录，不当作零调用或成功。新版同步新目录项及文件内容，覆盖唯一 execution 目录、CLAIM、PARENT_INTENT 和逐文件证据；原 value_io.py 保持原字，新 DurableEvidence 子类只补目录持久性。

本修订不产生新参数、样本或标签，不重跑原 c4f6 科学工作。所有新增控制测试使用独立的合成数据或假子进程，计数与正式科学执行分列。
