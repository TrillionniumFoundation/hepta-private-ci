# 同一真实 SQL 范围内的保留来源：PRETEST

本阶段把原 H 检查函数抽成同一个事务内 helper，历史读取和新的 `with_retained_replay_history_v1` 共同使用；H/A 既有完整序列化字节不改。新增 source 元数据由真实旧 policy/Memory/citation 行导出，与原 Host plan 使用的完整 identity 公式相同。该数据类型不是新的 SharedExperienceUse，不改原 Replay/Memory expiry。

新入点在实际 BEGIN IMMEDIATE 内核验 A 原完整 pin、唯一最新 revision、活动窗口、H 原完整内容，以及所有原 policy 历史/撤回、最新 Memory 与全文 citation。锁一直保持到同步 consumer 返回；任何旧 source 修订或撤回都会拒绝下一次入点。原 outcome、源后查与实际 transaction release 分开返回，后查错误不是零工作或重试许可。

内容预算使用原 bounded consumer budget：计完整 H citation、A 正文与投影得到的原 Memory 正文，最大 16 MiB；现 H 自身上限仍 1 MiB。最多 30 秒是协作 deadline，不能抢占同步 consumer，也不证明取消后所有执行已经结束。完整 H 含 owner 私有审计材料，不得整包传给策略或训练 child；未来只投影明确合格的 public bodies。

这一层只有 SQL/data 排他，尚未发原生 U。真实 Host 必须另外核验独立 Available floor、原 namespace 与 Memory owner、原 retention permission、新短 Use permission，并用实际 protected clock 检查 A。可序列化 pin、caller 时间或该低层 entry 都不能代替这些 owner 门。

新增两个机制测试源码覆盖实际并发 writer 在 callback 期间被排除，以及错误 H pin/内容预算在 callback 前拒绝；原短 Replay 到期与冷恢复测试现在也准备调用这一层，核原 source identity/Memory 字节不变与撤回后零 callback。所有均 PRETEST，0 Rust/Tool/学习执行，0 新科学样本。
