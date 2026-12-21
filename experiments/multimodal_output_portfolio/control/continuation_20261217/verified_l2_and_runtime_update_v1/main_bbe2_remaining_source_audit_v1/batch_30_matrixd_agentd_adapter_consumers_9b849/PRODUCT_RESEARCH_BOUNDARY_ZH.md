# Batch 30 产品 / 研究消费者界限

这是一份固定源码审阅结论。下表里的“已连接”指同一 9b849 原文中的调用可达性，不指本轮执行成功。

| 对象 | 本批真实消费 | 未由本批证明的事 |
| --- | --- | --- |
| Matrix body | input.rs 解析 m.text 为 UserInput::Text | 图片/声音/视频被 encoder 转成初值 |
| 稳定请求 | lib.rs ThreadQueueReconcile + exact client id / input | 任意外部效果 exactly once |
| 首次创建 thread | ThreadStart 返回后可持久绑定 | 首次应答未知窗口已被独立测试完整闭合 |
| 已知 thread | runner durable sync 后 resume exact saved id | 任意 lost create 自动恢复 |
| 内存 | 本批测试直接写 source 和 text memory，cold retrieve | 数值 weights 被训练或载入 |
| checkpoint | AuthBus replay frontier；H4 writer/event witness；evidence recovery snapshot | 数值模型 checkpoint、optimizer state、完整参数恢复 |
| real Agentd / Synapse | 实际 product binary / SDK 的资格代码 | 真实模型 provider、真实多模态质量 |
| real socket HMI | loopback WebSocket 脚本 peer | 已部署 AppServer/模型后端 |
| provider terminal receipt | 人工 from_test_event/response；typed binding assertions | 本轮运行终态或训练指标 |
| queue capacity | Manifest turn_queue_capacity 被真实 AppServer 测试意图消费 | 训练 GPU、显存、optimizer budget |
| NDU / HIA | 本批消费者中没有相应数值算子调用链 | NDU 已成为默认训练损失或 HIA 已运行全模型 |

## 核心原件

- Matrix input：03378e7016018af2a21d9b246e671649cd1e1100。
- Matrix bridge：5f1141699b15e6eceaded0e8bf0d408d69fc61d1。
- runner：88cd3d50487494028e755343b79f336bb3c147e2。
- recovery：a1e9da3f2d97aaf5167f14f2c6d820072f1e9c49。
- generic chat：f17f6778230181146cf600cb1642753966a89149。
- real_synapse qualification：6368e2df9f45441fbd4336e6a32152bd8e588a42。
- HMI example：920aca0230ac7215610bb4d9cc7fc91d8b9e1cf3。
- adapter lib tests：1ef6d51a091906783b103cb972544b465d69b58f。
- wire tests：eb197f712637f86863b93759f72f2f3893f1d4b4。

## 对完整研究目标的后续验收要求

下一条真正训练链的验收需要独立明确：哪个数值 encoder 用了哪些实际参数，哪些初值送入 forward process；递归 NDU / 伴随/optimizer 在何处产生并使用梯度；哪些参数被实际更新；保存的 checkpoint 字节由哪个 loader 在冷启动加载；重新 forward 是否消费了同一新权重，并如何保持数据、机会核、质量目标与资源预算的身份。仅有 thread、receipt、文本 memory、schema 或模型名称不能填补这些环节。

这些要求不是本批新造科学结果，也不否认 ROOT 在其他研究包内已完成的精确理论/小规模实验。各研究包的实际结果必须按其各自来源、输入和 scope 评价，不能由本批产品代码的名字扩大其范围。
