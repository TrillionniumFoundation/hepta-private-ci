# LocalRead 有限 epoch 源码切片：Root 独立复核

## 结论与范围

接受 `prefmt-v1` 进入后续全层源码组合；这是一项源码审查结论，不是编译、原生测试、格式化或原资格门通过。21 个改动路径的完整前后字节、SHA-256、Git blob、17 个旧前像与此前 83 路径最终覆盖层、4 个新路径在实际基线中的缺席，以及完整 71,398 字节补丁均独立核对一致。10 个新增测试定义仍全部为 `NOT_RUN`。

该切片只解决同一受信任本机上、没有已经启动的教师 Session、原 LocalRead 任务正常完成后的有限状态退休。它不证明完整在线学习历史可以安全回收，不允许把取消、句柄丢弃、超时或某次查询为空当成执行未发生，也不提供跨机器一致性、拜占庭存储防护或全盘回滚检测。

源 manifest：`d529f17e6407abf7bf5a7f5af0d94c2208c7d29c31957c178cc3ccb87f4afc09`，11,664 字节。完整补丁：`fd7df8520e99406a16b4d041932e44b1219270c317df9e640fefdb03fd55b9c6`，71,398 字节。Root 机械读回：`ROOT_SOURCE_READBACK.json`，9,901 字节，`8abc20c59137b55ad3cfbe1738f2cea5ad891a35adcc6e7b2866d94ac6041447`。

## 已审过的生产路径

1. **Core 的任务完成标记。** `Observed` 与精确任务完成分开。正常完成位只有在对应任务结果成功、原完成原因正确、原 task/turn/context/epoch 身份检查通过，且原终态事件、恢复发布、idle 回调、待处理工作和相应 terminalization 注册项的原收尾路径完成后才设置。会话身份由真实 `Weak`/`Arc` 指针匹配检查；无关会话不能承认另一个会话的步骤。取消路径不产生这个正常完成位。原有持久化路径自身的警告/重试语义没有被增强为新的磁盘保证。

2. **旧 Host 引用共享关闭门。** 计数 guard 覆盖原异步操作的真实存活范围。封存预检持有同一门锁，要求活动计数为零；开始封存之前检查真实步骤和标签句柄，开始后任何错误或 guard 丢弃都进入 `Hold`。旧 `Arc` 继续指向同一关闭门，没有重新开放 API。真实 Agentd 拥有者完整枚举其有界 episode 集；外部可信嵌入者不得漏报其持有的步骤，因此不能把公共辅助方法解释为任意调用者自证完整性。

3. **已启动教师不能通过取消伪装成从未启动。** 标签预检检查原 startup options、Session/Thread、角色绑定和输入拥有者。真实启动会消费 options 并建立绑定；之后取消不会重建这些状态。新增对原真实标签测试的加强同时检查启动之后与稍后取消之后都拒绝封存。

4. **固定长度持久化前沿。** 私有 `EpochStore` 使用实际 Config 身份、真实 writer lock 与对应私有 home，验证文件类型、权限、inode、owner、单链接和锁。固定 145 字节记录绑定 agent/home/generation、前驱与封存摘要并带完整校验。新 profile 只允许真正首次 `Starting` generation；历史缺失、短写、损坏、硬链接、冷启动的 Open/Sealing 均拒绝当成新范围。写入开始前就取消当前可用资格，之后失败不会自动重试或恢复开放。

5. **下一代启动依赖完整封存前驱。** 相同代的 Sealed 保持关闭；真实注册的新 spawn generation 只有在完整读取、重新同步旧封存记录并持久化新 Open 前沿后才得到新拥有者。旧 Store 的文件锁仍在时，新拥有者不能偷换。这里保留的是一个有界本地前沿，不是对所有训练历史、快照或文件系统回滚的证明。

6. **真实 generation 语义。** Fleet 的 spawn/Starting generation 与随后 Running generation 相差一。此前 LocalCell 路径同时要求这两个数相等，会拒绝合法 Running 拥有者。切片把已验证的 spawn generation 保持到 LocalCell dispatcher，内部要求 `spawn.checked_add(1) == runtime.current_generation`，并保留原 Running、readiness、fence 和 refresh 检查。普通 Memory 控制分支不改变。独立因果证据及 Root review 位于同目录上级的 `generation-correction-v1`。

7. **真实 startup 与协议边界。** Runtime 在初始化拥有者前后复查 generation；测试 Host 的显式 opt-in 使用实际 Config 加载、相同身份和真实 writer lock，默认关闭。协议新增的 Epoch 查询/封存只返回历史状态；客户端检查 owner/stored generation 与封存摘要的一致性，不把它转成执行授权。

## 测试定义审查

已全文阅读两个新 Agentd 测试文件、Core 和 AppServer 的测试增量以及 Gate 内的两个测试。测试覆盖以下不同边界，不能相互替代：

| 层 | 定义中的实际对象 | 检查的区别 |
| --- | --- | --- |
| Core | TestCodex、原 LocalRead、真实 idle 生命周期暂停点 | 已有 observation 但完成回调未结束时，完成标记仍为假；放行后才为真；其他 Session 不接受该步骤 |
| AppServer | 真实本地文件、真实步骤与 Host 原引用 | 未启动步骤不能证明完成；正常完成后封存阻止旧 Host、新启动和未启动标签；此测试不发送教师请求 |
| 标签路径 | 原精确标签 Session 测试 | 真正启动和随后取消均不能重新变成 never-started |
| 持久化文件 | 真实文件、文件锁和完整 codec | 冷 Open、相同代 Sealed、缺失/部分/损坏/链接历史、未知封存回执及更高注册代的前驱承接 |
| Registry / Config | 真实注册表、Config 和状态 dispatcher | 0→1→2→3→4→5→6 生命周期与 wire spawn 的区别、真实 writer lock、冷未知历史及旧 Host 持续关闭 |

最后一行使用原内部 readiness 回调建立单元夹具，没有实际启动 AppServer/exec/provider。另几行有不同的真实调用路径，但目前仍只是源码中的测试定义；没有把这些定义算作已执行测试。

## 一个具体疑点的排除

审查发现新 Agentd 测试导入 `codex_hepta_memory::CognitiveStore`，而状态拥有者接受 `codex_hepta_cognitive_store::DurableCognitiveStore`。没有假设 `Arc` 自动完成类型转换：Root 实际读取了当前完整源码中的 `hepta-cognitive-store/src/lib.rs`（8,101 字节，`86facabac3e6aefd699e6571a151707536e48032b1da535f45a0b47eb2ae603c`）和 `durable.rs`（2,884 字节，`62e4783d6f35d149a7625f1a4ebd0ec294acd1669af08df37d41a77830dc4d2e`），逐字对上原 10,337 路径实际输入表。

后者明确 `pub use codex_hepta_memory::CognitiveStore as DurableCognitiveStore;`，两个名字指向同一物理类型，因此该疑点排除，无须为此修改源码。原始远端回执与完整正文保存在上级 `readbacks/ROOT_DURABLE_STORE_*`。

## 仍未闭合的验证

全层组合后的 Rust 格式、所有新增公开方法/枚举消费者的编译、原 AppServer/Core/Agentd/Worker 测试与崩溃父测试、同一当前源码上的原完整资格门仍待实际执行。完整在线教师 Session、真实学习来源持久化及 Candidate 采用的全生命周期退休超出本切片，不借此宣称完整在线训练、PoUW 效用或 foundation model 已实现。
