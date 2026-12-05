# E1 实际 Native label → 同 writer 保存：独立生产源码审查

## 审查对象和结论

固定对象为 `local-cell-e1-persistence-source-v1/production-cut-01` 的三条生产路径，manifest SHA256 `1776c1f69b1adbf2fdf737bb738d2ab4c26771b4b16071f29f14b97866b6b2f7`，完整 patch 17,454 B / `fc34b1d4f1d3e0e05db69961cd2cec4cdf5b09966479472679dc1b8bba3b1011`。本审未发现新的确定静态阻断，接受作为独立 SOURCE_ONLY 候选继续原作者测试与资格流程。

本次全文读 PLAN、全部 patch、新 `native_local_source_persistence.rs`、完整新旧 `native_local_memory.rs`、完整原 `native_local_label.rs`、完整 source document 和 Replay helper。`native_app_server.rs` 本次读了实际模块/导出连接，并以全字节逆变换证明只增加六行，其余整个原文件不变；没有将这次窄审称为重新逐字阅读全部 73 KB 的旧 driver 实现。实际 sealed Memory trait、prepare/save/readback 和 current Replay 实现读了相应完整函数范围，未重复审阅整个 Memory crate。

没有运行项目、Rust、formatter、测试、模型、SQL 或 provider。三源 cut 不含新 fixture，PLAN 中的测试情景是计划；后续 `full-cut-01` 六源测试增量不在本审范围。实际默认 CLI 与跨进程 bootstrap 仍 OPEN。

## 1. 前像、差异和真实模块接点

两份 before 逐 size/SHA256/Git blob 与 D-c `prefmt-cut-02` 的真实 after 相等，D-c manifest 为 `4e2c09e46954afe2b11115e5354aa4e1a4f1502e817ef6ec679dd3c21a548523`。独立从全部 before 重新生成的 unified diff 与冻结 patch 全字节一致；在独立目录使用 `patch --fuzz=0` 重构三件 after，exit 0、零 fuzz、零 offset，三件完整 body 与 manifest 相等。这是文本重构检查，不是项目执行。

`native_app_server.rs` 仅新增私有 `local_source_persistence` 模块与四个公开类型 reexport。删除这六行就逐字恢复整个 before，因此旧字段、构造器、run/run_intelligence/run_bound、FinalUse 顺序与 timeout 没有在本片被替换。新 driver 方法位于该实际私有子模块内，直接调用现有 `self.run_local_state_label(...)`，不是另建一个不消费真实结果的 JSON 接口。

`native_turn_capture.rs` 实际声明 `mod local_memory` 并导出 SourceOwner/Source/Stored/Phase；父 `native_app_server` 再公开导出。新增 reservation 和 readback 的 `pub(in crate::native_app_server)` 限定是这条真实祖先路径，不要求向 crate 外暴露 reservation 或 Entry 字段。新私有模块可通过父导出使用这些类型和方法。本次仅静态核可见性，没有将它计作 Rust 编译成功。

## 2. Resident 额度的完整不变量

令 E 为 entries 数，R 为 reserved 数，K 为构造时验证的 `1..=32`。从空 owner 开始，同一个 `Residents` mutex 保护所有以下转换：

| 操作 | 先决条件与转换 |
|---|---|
| reserve | 先核 writer 的 AgentId 等于实际 driver AgentId；锁内要求 E+R<K，再 R←R+1 |
| 原 direct stage 新 row | 锁内要求 E+R<K，再 E←E+1 |
| reserved stage 新 row | 验证该 token active 且 R>0；同锁 E←E+1、R←R−1，并置 token inactive |
| reserved stage 已有相同 row | 校验完整 material/私有 join/已有 outcome，E 不变、R←R−1，token inactive |
| 未消费 reservation Drop | 只在自身 active 时将 R 减一；不会删除 Entry |

所以所有正常返回状态保持 `E+R≤K`。新 row 插入与 R 减一在同锁区间，外部不能观察到双占用；中间暂态也不会越过 usize，因为 K≤32。原 public stage 也使用同一个计数，不存在一条绕过 reserved 的旧入口。

同 row 的 direct stage 可以在容量已满时返回原 Entry；它不增加内存身份数。reserve 在开始 teacher 前保守拒绝满容量，即使后续本可能是已存在 row，也不会为预测复用而先发送 teacher。这个选择收紧新 opt-in 方法的接受域，不改变原 stage 的相同 row 幂等读取语义。

所有锁内动作均为同步计数、构造、序列化或 Arc 操作，没有跨 await 持锁。已有 Entry 分支的嵌套次序是 Residents→Entry.state；所读 source 方法没有反向获取 Residents 的路径。poison 会拒绝后续 owner 访问；Drop 不会借错误清除其他 Entry，也不会把未知身份当可回收容量。这里是每个显式 SourceOwner 的 resident 上限，不是全进程/全用户配额或精确 RSS 上限；独立创建多个 owner 的资源管理仍属于 embedding。

## 3. 教师已经发生与保存是否发生分开保留

实际路径是：同 owner reserve → 原 `run_local_state_label` await → 原 outcome 进入 Arc → 如有 fresh private join，reservation.stage → 首个 persistence await。

原 local label 方法完整字节与 L2c successor 的固定原件相等。其 private join 仍只在真实观察、完整 request/session/teacher profile 匹配及原 current cut 后构造；冷 Native journal readback 不产生新 join。E1 不构造 source capsule、teacher answer、batch、writer、FinalUse、Replay 或 ModelUpdate 权限。

从原 await 返回成功 fresh outcome 到 stage 完成之间没有新 await。新 Entry 立即强持该原 Arc；首次 prepare/save 挂起后即使整个 E1 future 或返回 wrapper 被丢弃，只要 embedding 仍持同 SourceOwner，就可用 bounded `retained_sources()` 找回原 Entry，`native_outcome()` 返回其原 Arc。不能把此项扩为“任何已经发生的 teacher 都一定由 E1 找回”：若原 teacher/current/close 方法内部尚未交付 fresh join 就被丢弃，仍只由原 Native durable journal 保留执行状态；stage 验证失败则返回原 Native outcome 和独立 StagingRejected，不声称 Entry 已存在。

同一 row 已存在时，先要求完整 document bytes 和 join digest 一致。若要附加 Native outcome，则要求 status=Joined、完整序列化 Native output 等于私有 observation 的 output payload。若原 Entry 已保有 outcome，再比其 join digest、status、close 和完整 Native output bytes。没有用只比 hash/标识符代替完整 output 的一致性检查，也不会用新 wrapper 覆盖原未知保存状态。

原 `NativeLocalLabelRunOutputV1` 的 join 字段私有，无 Deserialize/public raw constructor；外层公开输出字段不等于可伪造 join。E1 的真实生产 caller 从原 driver 获取 outcome。`persist_staged` 是内部方法，约束来自已经成功的 reservation.stage，而不是将外部任意 Arc 当作证据。

## 4. 保存时序、取消和 ACK

机械读回确认：从 `phase()` 开始到文件末尾的全部旧 prepare/save/query/access/observe_commit/stored 方法逐字不变；原 recording time、SourceDraft、MemoryDraft 和事实集构造片段也不变。新 `persistence_readback()` 只在原 Entry.state mutex 下同时读取 phase 与已观察 ACK。

原 save 先固定 query，在同 state 锁下拒绝已有 Submitted、再置 submitted=true，之后才进入一次真实 `remember_prepared` await。错误、取消或 future drop 不清 submitted；query(None) 只是一次观察，不会恢复 Prepared 或允许重新发送。已有 ACK 可以直接返回历史 Stored，但不因此授予当前 Replay。

E1 的 `write_timeout` 单独验证为 `(0,60s]`，只覆盖 prepare/save 阶段；原 Native timeout 不被扩大。它是 cooperative future 截止，同步代码不被硬中断，整体时间可以包含原 teacher 阶段与随后独立 write 阶段。`tokio::select!` cancellation 优先，但退出后必须同锁读 phase/ACK：如果另一个真实 query 已观察 commit，则返回 CommitObserved；否则精确保留 Prepared 或 SubmittedUnknown。锁不可读则 phase=None，不凭 cancellation 推断没有提交。

尚未观察到 ACK 的实际 SQL late commit 仍可能发生，所以 Interrupted(SubmittedUnknown) 不是回滚证明。E1 不自行 query 重试，不自动 save 第二次，不重新 teacher；后续只读 query 仍须显式调用原接口。新错误消息限制为 512 个 Unicode 字符，非 512 字节硬限；原 PLAN 写的是字符，吻合源码。

## 5. Same writer 与权限边界

`ProductionCognitiveMutation` 的实际 trait 继承私有 sealed trait；真实 capability 内部保留 `Arc<ProductionDurableWriter>`。E1 的 Owner 原样保留调用方显式提供的这份 trait object；reservation 复制的是同一 Owner Arc。新模块没有打开 raw store、替换 verifier 或产生 capability 的路径。

所读 `prepare_remember_readback` 会读取 live authority、检查 access 与完整输入，然后形成固定 owner/lease/generation/epoch/query；`remember_prepared` 重新形成 current query 并要求全等，之后调用原 remember_with_kg，再作原 live authority 及 transaction 写入。E1 没有删掉这些门。事前 `reserve` 的 AgentId 相等只是一个可提前检查的 owner 条件，不能替代实际 writer/current authority。

保存文档仍绑定 LocalRead observed state、原 parent artifact、64 维 feature、真实 session/request、ordered actions、完整 finite teacher document 和 framed physical row。MemoryVerification::Verified 的意义依旧是观察关系匹配，文档明示 teacher correctness 与 utility 未证。Stored 和 Replay wrapper 的 authority 继续为 DENY_ALL；Replay 仍走同 writer 的当前 purpose/consumer/policy/revision/clock/readback，ModelUpdate 仍独立。

这些检查是不同 owner 的顺序 cut；本片没有建立 teacher terminal、Memory current、SQL commit、ModelUpdate 与 fit 之间的全局原子快照。本审也没有把同 AgentId 当作跨进程认证，更没有从历史 ACK 恢复 live writer。

## 6. 后续必须保留的验证与限制

本三源 cut 不含 PLAN 所述真实两请求 fixture 增量。需要作者后继 source 和 sole 原门实际验证：满额度前拒绝 teacher、混用旧 stage 的计数、同 Entry outcome 一致、保存 await drop 后同 owner 找回、SubmittedUnknown 不重发、实际 ACK 优先及原完整 training/cancellation 断言。不能将本审的 patch 重构结果算成这些测试 PASS。

新 opt-in 方法没有自动安装到默认 Worker CLI；真实 process-local writer 的生产 bootstrap、跨进程交付和 production ModelUpdate issuer 仍是明确接口缺口。原四 episode 场景与新两请求场景的预算只在其各自真实 fixture 中核定，不能仅凭方法数量或 helper 数声称已完成闭环。原 unknown 身份不驱逐，所以本片也不是无限运行的 resident 回收方案。

**最终结论：固定三生产源在所读范围未见新确定阻断；接受 SOURCE_ONLY 接线，保持 CLI/bootstrap、原运行门、取消实测、性能与质量资格 OPEN。**
