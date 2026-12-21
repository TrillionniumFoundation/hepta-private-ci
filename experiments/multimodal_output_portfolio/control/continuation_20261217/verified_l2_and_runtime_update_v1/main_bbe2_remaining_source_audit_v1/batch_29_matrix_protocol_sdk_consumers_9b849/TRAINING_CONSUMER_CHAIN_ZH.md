# B29 实际消费者与数值训练接线边界

基准：main `9b849ab60cb26677831b3fcac409317093e9585e`。以下来自完整读取的 50 个文件；精确 blob、范围、原笔记见 SOURCE_IDENTITIES.json、SOURCE_READ_NOTES.json。这里没有模型/SDK/SQL/测试执行，表中的“实际消费者”指 production 源码接线而非本批运行回执。

| 层 | 本批看到的真实生产调用 | 产物/状态含义 | 尚不能据此主张的能力 |
|---|---|---|---|
| Matrix 输入 | sdk_implementation.rs 的 sync_durable_once 先读取 Hepta checkpoint，再调用 SDK sync | 账户同步 cursor 与处理响应 | 多模态 encoder 或训练数据清洗已完成 |
| 同步归一化 | sync.rs composer 消费文本消息、房间/撤销信息并提交 V2 typed mutation | owner-local inbox、原 source event、原始文本 | NDU reward、quality 或全局 utility 的数值评价 |
| 存储与恢复 | store/sync_v2、dispatch、claim 持久化决策与精确租约/entered-use 证据 | SQLite 责任、cursor、attempt、UNKNOWN 与重开恢复 | 模型参数 checkpoint、optimizer 状态或梯度恢复 |
| 产品 admission | matrixd/runtime.rs 调用 supported_text_input、AppServer bridge 并匹配原 project/thread/message | Queued/Admitted/Completed 与 admission 证据 | 编码器充分状态或共享神经头执行 |
| 文本输出投影 | runtime.rs 消费 AgentMessageDelta/Final/TurnTerminal | durable logical output、revision 与 final outbox | 多模态输出组合最优或已执行端到端训练 |
| 发送 | outbound_v2 worker 一次领取一条；final gate 核当前资格后进入 SDK | 精确 transport enter/settle 与远端观察 | 当前模型分数、学习改进或候选采用 |

## 当前接线中必须保留的区别

canonical Matrix content 的 encoder/serialization 只生成消息字节；store/model.rs 的 model 是数据记录定义；MatrixSyncCheckpoint 是服务同步游标。这些词不能替代神经 encoder、数值权重或模型 checkpoint 的实际 producer/consumer 证据。

gap_fill 模块在本批 SDK lib.rs 中受 cfg(test) 控制；production composer 仍拒绝 limited timeline。测试中存在分页实现不构成生产 backfill 接通。测试夹具中的断言也没有被记录为实际运行通过。

runtime.rs 在恢复分支保留原 admission 责任：Scheduled+Begun 可以沿既有允许缺省 admission 的路径，其余恢复尤其 Projection 使用 ReconcileOnly。输出通知不能反过来为原本缺失的 admission 创造资格。AppServer subscription 的 Lagged/Disconnected 被当成需要重同步的错误，不应静默当作输出已完整。

## 对 NDU 研究产品化的检查点

在这条文本消费者外接入研究实现，需要明确数值 forward 的原输入、当前权重 identity、输出 law/quality、NDU 计算、训练更新和 checkpoint 写入/加载各自的真实执行与验收。完整的消息派发/持久状态不能单独证明这些数值步骤发生。

若将 encoder 输出当作动态控制初态，还必须证明它对所采用未来转移和奖励是充分状态；否则应扩充 history 或 belief。这里没有对本项目 Markov 性、连续时间 PDE 比较、全模态 quality 或全局最优性作新证明。已有独立研究结果保持其原输入、预算、接受/失败和数值范围。

产品层的 owner/fence/lease/UNKNOWN 合同与模型训练合同须同时成立。一个候选输出可能数值上被接受但产品资格尚不满足；一个队列消息可能发送成功但数值候选从未获得采用资格。B29 的两项修复只是恢复正常调度和 opaque cursor 往返，不改变这条边界。

## 下一阅读范围

已固定的 B30 队列为 50 个未读文件/830,385 字节，包括 Matrixd 余 31、agentd 余 13、Codex-adapter 余 6。runner、控制发送端、runtime/input/recovery 等源码须完整读取后才能扩大上述链的范围。该队列目前语义信用为零；ROOT 已优先安排 B29 两项普通修复草稿。
