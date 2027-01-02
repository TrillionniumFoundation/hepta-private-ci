# native379 R2 生成控制独立源码审查

结论：在源准备和 generation-only 控制范围内通过。实际生成、编译、VM、native、真实 379 行资格和生产采用全部仍未准入。

本审逐字核对源树 737f0360e7e8015210ec6e7d5e54a9c22af0de2b 的 43 件、579163 字节及 41 项 freeze 绑定。两个新控制文件全文、完整协议、模板和差异已读。23 个同路径原件 Git blob 完全相同；author、原数学/ABI/病例/参考及 packet 未改。

修订只把大 Node 整缓冲身份读取改为 64 KiB 流式全哈希，并增加有限阶段观测和同 PID 的 Python→exec→Node 接线。三次全 Node 哈希合计 374483760 字节属于真实成本。CPU 15/16、外层 20 秒、1 CPU/256 MiB cgroup、nice 15 不增；10 秒是工作检查点而非可异步中断同步 IO 的硬截止。必须保留 Root 的外部完整终态。

新 Core 必须在写前等于旧失败 run 已保存的 449248 字节和固定 SHA。相等只证明来源一致性，不将旧 exit124 变成成功。原旧空日志不能证明 author 未调用；大 Buffer 不能被当成已经确诊的超时原因。

INDEPENDENT_SOURCE_REVIEW.json 给出完整 findings、实际门和计数；SOURCE_BYTE_READBACK.json 给出全 43 件身份；INHERITANCE_AND_LITERAL_CHECKS.json 给出机械字节比较。所有结论来自 Git 字节/文本，不曾运行作者、Node、参考、SDK、VM、native 或 H。
