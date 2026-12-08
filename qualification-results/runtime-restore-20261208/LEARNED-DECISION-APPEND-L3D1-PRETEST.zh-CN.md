# L3d1：真实来源入点与原生 Decision 返回捕获（PRETEST）

本阶段只提交源码，未运行 Rust 门、Qwen、程序、训练或行为随机数；原失败、UNKNOWN、各冻结源快照均不改。完整 learned-research semantic 与 Generator 原签名仍来自 L3c；该签名只有经过本阶段的实际来源入点才可提交账本。

实际锁序为 Memory/Replay 活跃范围 → 原 learning writer → 原 ModelUse Registry 的 consumer。Registry 在进入 consumer 前已经释放自身 mutex；此时再验证真正 Memory/Registry 当前性不递归持锁。全部 Artifact CURRENT/祖先/撤回 I/O 在 writer 前；账本 intent 也在末端时钟前。writer 内先核真实 backend/witness/active source cut，在最终受保护时钟后核原 source session、ModelUse、全部祖先窗口与原 Generator 普通签名。只释放不可变 cut 的 Rust borrow，仍持原 writer 锁进入原 append_decision，不用 caller timestamp 构造可用权限。

新 SourceEntry 不可从外部构造、Clone 或反序列化；Prepared 类型由完整实际 features/scores/原 OS 选择/同一 ModelUse/source session 构造，并重新逐字比较完整 semantic。没有修改旧 fixed-left、旧 0.5/0.5 行为或 qualified SelectedPolicy。原 append 的 Result 在 ACK 回读、active binding 和任何归档之前放入外部捕获；Err 仍可能代表未知提交状态，不能变成零写入。历史回执的 disposition 为 IdempotentReplay，所以比较原 sequence/event/chain，而不是把原 Appended disposition 与历史回读混同。

新增一条待执行的真实 namespace/Generator/账本机制测试：错误 payload 不通过原签名验证；正确原件只追加一次；后续 create-only 归档冲突保留原 ACK，第二次 capture 拒绝且账本仍只有一条。该测试专用入口只编入 test，用人工语义原件检验账本返回捕获，不声称取得 Memory Replay、真实模型或任务证据。

本小阶段仅准备与底层消费门；下一阶段把外层 live Dataset/Memory/Artifact 后检查和完整原件归档合成唯一 attempt。这里返回的 ACK 是历史事实，不授予 FinalUse，不证明独立科学收益或正式采用。
