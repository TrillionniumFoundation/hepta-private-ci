# 最新 main 回读：会话续算与 HIA 两状态更新

本报告固定 `0ee2e903989acacb471fdb183b163f6d6208fd88`，比较起点为 `5e69c9d713231f8183bcbe9a71bac6103880fcf4`。新增 10 个提交、63 个路径，都在 HCSN 研究或 direct-stem 工具目录。

- [READBACK.json](READBACK.json) 保存比较清单、30 个实际 Git blob/UTF-8 SHA256 核对、16 项 session 源码绑定、数值记录一致性和范围。
- [SOURCE_RECORDS.json](SOURCE_RECORDS.json) 保留本轮从固定 GitHub 提交读取的 30 个完整源码/文档/结果文本及其 Git 身份；未把 JavaScript 解析后的大整数重新写入原件。
- 本轮没有运行模型、重放远端数组、读取多 GB 权重或再执行 6,144 步原生轨迹。

## 0.1B 会话续算

当前 v1.2 明确匹配 5 项数值 consumer 源与 6 项 reporting-v2 源。已保存的 Pocket4 执行使用同一 CPU profile，在 7 个数值事件的第 3 个事件后保存状态，在第三个独立消费者进程恢复。hidden、七类 head、终端 b/ready 共 10 类输出逐字节匹配不中断基线；10 类身份或游标变更被拒绝，原始日志为 16 项测试通过。快照 198,326 字节，未编辑 head，编排墙钟记录为 11.948370514997805 秒，子进程聚合 CPU 为 36.665761 秒。

这补上了有限同配置本地 continuation。真实 owner/fencing、并发代次采用、跨设备迁移、编辑后 head 续算及长期语义记忆不在该运行范围。

## HIA 两状态仿射转移

当前原生制品 13,800 字节，本轮重新解码其发布的 base64 并核对 SHA256。原更新为 `b'=db*b+g*a+rb; a'=da*a+ra`，两个结果都读取旧状态；整数 guards 约束盒域、行和与收缩。当前 qualifier 已把旧 assert 验收改成显式异常，拒绝优化模式和已有输出；保留旧源码、旧成功记录、Float32 过盒拒绝及其明确的准备误差处理。

固定归档报告 6,144 状态步、12,852 次原生标量调用。两状态最大误差分别为 1.3383468335792514e-6 和 1.274517831273414e-6；源特定界为 8.692344029744458e-6。根线程重算调用计数及该有理数界，没有将历史执行记为新运行。Core、ELF、Python 运行时、profile 的身份分别记录。

这是有界两状态转移组件；矩阵、归一化、通道系数、gate 和 head 的计算仍在外部。服务 baseline 与 candidate 相同，不能由 outcome=unchanged 推出性能提升。其固定点或数值续算正确性也不等于任务最优策略或 NDU 改善。

## 对当前审计结论的影响

最新 main 的直接赋权事件骨干已经有实际本地续算和原生状态子组件，不应继续描述成只有数值格点或只有默认初态冷加载。三档模型的七类 head 仍然是数值坐标 probe；最终交付记录仍将 semantic quality、NDU、calibration、production adoption 与 general foundation qualification 留作独立要求。

上述 63 个变更没有修改普通用户交互的 exporter、生产 provider/owner、CAS/journal 或 route cutover。当前分支继续以明确的生产闭环和独立未来任务收益作为后续完成条件。
