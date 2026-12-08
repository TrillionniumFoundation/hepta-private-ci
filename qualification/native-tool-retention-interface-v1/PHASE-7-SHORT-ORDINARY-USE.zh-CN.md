# 原普通 owner 的显式短 U：PRETEST

本阶段给出一条可由普通 owner 实际调用的读取路径：原 Available A 的私有借用 → 实际 Host/CURRENT → 同一 BEGIN IMMEDIATE 内完整 H/撤回闭包 → 原 Memory、原 retention、新短 Use 三许可的同一 Registry 派发门 → 有界原正文读取。新的 U plan 绑定完整 H/A pin、独立 A identity/floor、原 retention plan/lease、请求名和完整预算，最大 30 秒且不得超过原 A/owner 期限。原 namespace/root 期限不变。

`RetainedToolAvailabilityEntryV1` 没有公开构造、Clone 或 decoder，来自实际独立 floor owner，并绑定同址真实 Host。检查顺序把大报告读取/全 H hash/真实 namespace 与权限 I/O 放在 Registry 最后入点前；锁内仅使用同 owner protected clock、不可变时间/协作 deadline 和已选定的小型本地读取。Host/SQL/Registry 都不在 callback 内重入，不放训练、工具执行或远端等待。

三个许可及 SQL 撤回在各自真实锁内排他；另一个 namespace/root 管理域仍是前后真实核验，不能把它们描述成跨管理员原子事务。此阶段不将这一有界读取接入不可逆外部动作。

普通 `read_original_bodies_v1` 先写完整 REQUEST，再实际 admin 发与该 plan 相等的新 U lease，保留原返回并持久化，才尝试读取。新的 operation 目录 create-only；未知不能以同 key 重试。原 T、三见证、时间后查、SQL 后查/释放、Host/A/namespace 后查与归档错误全部分别保存；已执行的原读取不会因后查错误消失。

原正文不是自动的 policy-eligible ToolObservation。返回显式说明尚未做 policy body admission；H 私有审计全文不发送给策略或 learner。此 U 只授权当前短读取，不是 ModelUpdate、ACT、独立 GoalError、模型采用或未来 U。后续真正训练/行动还要接相应实际 owner，并保持完整祖先撤回闭包；不能把本次 callback receipt 当为未来 CURRENT。

新增一项完整 ordinary 机制测试源码：显式保留仍有效的 12 秒原 source；关闭 namespace/Memory/A 后从原 pin/原 custody 冷开；实际等旧 Replay 过期，旧正常 Replay 仍拒绝；新短 U 在真实来源范围读取同一正文；第三 Use 许可撤回后零 callback；旧 source 撤回后连新 U 都不签发。全过程原 H/issued/expires 保持原字节，不新建 root。只是 PRETEST，0 编译/测试/工具/训练执行。跨原 namespace/root 到期继续 HOLD。
