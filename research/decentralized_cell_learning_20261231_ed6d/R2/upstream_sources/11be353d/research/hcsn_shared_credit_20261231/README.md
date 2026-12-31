# 同一原生 owner 的 Credit 与历史恢复

本次增量为 SharedTerminalRuntimeV1 增加 Credit / HistoricalCredit，复用真实 IntuitionPolicyLearningSink 的同一个 LedgerWriter。
普通写入在获得 owner 锁后读取原生 Unix 毫秒时钟，继续验证原 CreditAllocator 签名、原 Outcome 关联、守恒与独立 witness。
去重身份仍为原 batch_id、predecessor 和完整签名意图；队列入场前限制 1–256 个 allocations。
历史查询调用原 historical_credit_receipt，不续期签名，不新增账本或 witness 记录，也不授予当前执行权限。
同时修正 Cell source 关于 process descriptor 仍仅支持 legacy 的旧注释。

## 实际资格

固定基础提交：f25c2162f232cf465fdef2f5d3611442e92595ec；Rust 1.96.0；原始含 190 个成员的 Cargo 工作区与原 manifests/lock。
执行 scoped Agentd lib nextest：**38 passed / 249 skipped / 1 binary**，其中新增 3 项 Credit 测试；不等于全部工作区测试通过。
测试覆盖同 writer、真实账本与 witness 文件、原始签名角色、守恒拒绝、重复提交、取消等待后恢复、过期写入拒绝，以及历史查询不改动持久字节。
随后 just fix -p codex-hepta-agentd 成功；六个候选文件哈希未变。不相关的 compaction_checkpoint_host.rs 自动修复已单独留证并排除。
首轮因该 crate 未声明 pretty_assertions 而编译失败；改用既有 assert_eq 后重新验证，未改变任何依赖。具体命令、源 SHA 与完整日志 SHA 见 QUALIFICATION.json。

## 范围与剩余连接

测试使用区分角色的合成资格凭据，未执行外部电脑或手机任务，不能充当新的独立任务结果。
普通 worker 的 durable learning 触发、独立 CreditAllocator endpoint、同 live ledger 的 parameter proposal、changed-model adoption 和新 HCSN 候选的模型/状态/成本身份绑定仍须分别闭合。
本增量不修改模型权重，不宣称 Temporal eligibility、新 foundation model、全模态能力或自我升级已经实现。
