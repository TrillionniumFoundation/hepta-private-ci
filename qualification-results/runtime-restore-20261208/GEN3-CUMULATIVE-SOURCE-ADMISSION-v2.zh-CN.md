# Gen3 的累计来源准入

状态：源码 PRETEST，未执行授权写入、数值、模型或程序。下一阶段仍须真实 live scope、ModelUse/ModelUpdate、续训及发布。

`PreparedContinuedReadoutSourcesV2` 只接受同一实际 `RegisteredSoftwareOutcomeOwnerV1` 产生的新 native Dataset，以及真实已发出并仍当前的父 source-session。新 Dataset 必须包含全部旧完整原件并严格新增至少一份实际来源；父模型/root、原 Memory revision/content、完整引用与 complete-source bytes 均核对。新 snapshot ID 本身不被当成新增信息。

继承来源直接使用新 source-session 的实际策略回执：跨进程新会话路径中它们是 revision 3。任何旧来源都不会再调用 first-grant 或重发 revision 1。新加入的真实来源单独准备 first-grant 请求，purpose/consumer/parameter scope 与原训练族完全一致；其截止取真实父会话与本次新 Dataset 的交集，不扩大窗口。

完整源 intent 与原 source-session 全部原始字节先 create-only 落盘，成功后才构造 host 接受的封闭 `RecordedContinuedReadoutSourcesV2`。新 host 入口仍按 actual owner 的 Pending→SQLite→Current 协议执行，等待真实锁后重新核验来源/Dataset/权限，使用真实 store 的原 first-grant API。每次已返回的 typed policy 先保存，CurrentCut、当前 authority 或归档随后失败不会吞掉它；未知/失败保留 Pending，无自动重试。

原 first-grant API 可以返回同一条件下已经存在的精确 revision 1，所以新回执明确将 `new_insert_count` 留空，只报告实际返回和完整覆盖，不虚报新插入次数。旧来源的任一修订变化、撤回、内容修正或时间结束仍在标准 current/live 路径拒绝。

所有旧来源与新来源真正合并到一个 SQLite live Replay scope 是下一步骤；这些准备或成功 grant 本身没有 ModelUse/ModelUpdate、采用、独立科学样本或神经训练成果。软件实际 suite failure 标签保持原任务域，不接入 Tool 的 ACK/read 当成 GoalError。
