# Joint bounded leaf 与 P256/Q32 原普通测试实际记录

两个原始 unittest 套件各执行一次：leaf 9/9，Q32 10/10。权威外层退出均为 0，原 supervisor 均确认 ECHILD；测试源码、全部原依赖、RUN 与源前后身份保留。ROOT 实际独立接受见 reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json。

本包保留 33 与 35 个 ZIP 成员的原始文本、原 stdout 载体、完整具体绑定、原源码审阅与 Library 保存回执。完整 ZIP 分别为 76,270 与 79,818 B；Git 载体含完整 base64 原字节。两次 Library create 均返回 succeeded、version 0 和相符大小。ROOT 独立读取了 Library 元数据，不冒称再次读取 ZIP 内容或重算 CRC。

本地环境随后离线，后置 xattr 应用/读取的唯一元数据调用没有返回权威退出或 job ID。该观察单独保存；本地身份属性仍未验证，已完成测试与持久 ZIP 状态保持。

原静态计划分别是 leaf 26 个公开 API 位置、137 个 P256 原语，以及 Q32 32 个公开 API 位置。本轮未添加动态计量，计划数不是新增运行追踪。接受范围限原 9 与 10 个命名测试及留存证据；自然校准、Rust 传输接线、真实物理成本与 aggregate cgroup memory 未由本包证明。

原冻结稿、源审及 Runtime 的 ROOT_PENDING 历史字节保持不变，后继 ROOT 实际接受另存。
