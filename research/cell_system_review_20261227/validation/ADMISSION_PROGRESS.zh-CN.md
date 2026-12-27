# v5 准入清理与 ordinary-learning 宿主增量

本快照继续交付源码和审查，没有激活候选生产文件，新增 Rust 执行为零。前一工程快照为 main da77a48081114befb518ce4b39d357934a46c98e。

## 本次实际完成

v5 补丁 f2361dc43d55860468092afbfe2bd09052292850a72630fb8832382182c17681：7 文件、+443/-35、8 项新增回归源码。仅清理本次非幂等新建、revision 1、仍为 Admitted 且完整回执未变的 run；沿用原 cancel_run，保留 Cancelled tombstone、原错误、清理错误和已提交 policy receipt。已有幂等 run 不受清理。它与 readiness 两种应用顺序得到同一 tree，并可反向还原。root 和独立 reviewer 完成源审；标准 Rust 门仍待运行。成功 attach 后的一般事务回滚不在该补丁范围。

最终绑定只读审查没有发现普通合法入口触发结构性 mismatch 的实际案例。多数条件由真实认证和私有状态机保证；普通 Digest32 未表达业务非零不变量，保留检查位置边界。没有构造攻击、评估密码学弱点或自动创建 v6。

ordinary-learning 全源调用审计和最小宿主设计已冻结。组合点选择依赖 Agentd 的上层 worker host；必须复用同一个学习 writer，并把 plasticity 读视图绑定该 owner 的当前 frontier。现有 Parameters/Model 与 Policy 的 payload kind、support_digest 和 lineage 不兼容，不能改标签或放宽检查接通。当前 native Observer wire 无真实 CreditAllocator 输入，任务完成也不能自填为正 reward。

第一项必要恢复原语计划是 exact historical-credit 查询：只对账原完整意图与已提交 ledger/witness，不用当前期限抹去已过期的真实历史，不补写 ACK，不生成新 authority。具体源码边界和 E0–E15 验收见 ../review/ordinary_learning_slice/。该计划尚未计为普通学习闭环。

## 执行状态

第一门 GitHub run 52124931418 最近读回仍 queued。完整准入候选链已静态冻结为32文件，预期347 selected、27 mandatory、6原默认ignored，实际计数仍须native门验证。新串行driver的独立Python审查发现首份损坏JUnit会中断后两份原始报告保全；这会拒绝通过，但证据不完整。原14项验证器回归未覆盖此项，独立v2修复正在进行。该driver将在修复后另行交付，不以验证器测试代替Rust。

H曾短暂恢复，读回旧c8 job 1a2b7afeaf5-d253-3df2e authoritative failed/exit1和完整3739字节stdout，原just test exit100。旧raw/JUnit未重新取得，清单未到终页。后续H返回内部错误；一次create-only wrapper写入结果未知，读回也失败。没有启动新Rust或重放三个旧未知请求，下次恢复先核对目标字节。原响应见recovery/h-1506。

完整HIA学习、7族/11角色实际kernel绑定、独立任务净收益、有用电路、最优干细胞及真正RSI仍开放。T8有限构造实验和此前负面结果均保留，源码准备不替代这些验收。
