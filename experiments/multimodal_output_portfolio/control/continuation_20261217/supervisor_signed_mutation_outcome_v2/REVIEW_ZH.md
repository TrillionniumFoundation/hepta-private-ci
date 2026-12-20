# F18-02 v2：Prepared 返回错误后的恢复状态

## 结论与交付边界

v1 只修复了 upgrade_slot / Queued 的错误分类，仍把 Prepared writer 返回错误解释为普通 Invalid。该假设不成立：现有 Unix publisher 在 rename 成功之后还要同步父目录，这一步失败时目标文件可能已是新 Prepared。本版本保留 v1 原件，另交一个独立候选；在 v1 上生产代码仅增加 12 行、删除 2 行。

v2 在首次 writer 调用前推进已验证的一个 control revision。Prepared writer 返回任何错误后，立即安装内存 RecoveryRequired，再尝试写同一 grant 的 RecoveryRequired，并返回既有 SignedMutationIndeterminate。该分支尚未调用 upgrade_slot，因此不发 drain/start/stop/kill，也不改 release transaction。Queued 的 v1 修复保持原字节。权威校验、release 资格、generation、原 preflight、旧 unresolved / Aborted gate 和记录构造仍在 writer 之前。

这是一份待 ROOT 格式化、Rust 编译与原 CI 验证的源代码候选。本子代理没有运行项目、Rust、SQLite、H 或科学程序，也没有更新 Git ref。准备期间 executor 的只读 pwd 曾在启动前返回 websocket 502，随后 ROOT 报告恢复。本批完整 Git immutable create/full-fetch 与本地落盘状态分别以 DELIVERY 的正常实际结果为准。

## 精确组合顺序

- 固定研究基线：9b849ab60cb26677831b3fcac409317093e9585e。
- F18-01 已发布 commit：1f8ea27f6ffeb9be602c4a089c677d98746add14，PR #8698。已正常按该 commit 全文取得 supervisor.rs、supervisor_tests.rs、supervisor_signed_grant_tests.rs、daemon.rs，四件逐字等于本包前像。
- F18-01 supervisor 前像：a6abd840d58e0988e0fa0d9c9e5dedcda4a8728c。
- 被替代的 F18-02 v1 DELIVERY：223bd290994b333cc3d7722015dc82cc980f0fad；v1 尚未应用。其 Prepared pre-publication-only 测试保留为历史，本版不继续声称该测试能证明错误一定发生在发布之前。
- 正常整合使用 PATCH_AFTER_F18_01.diff。若审阅者已明确应用了完整、精确 v1 前像，则使用 PATCH_AFTER_V1.diff。两份不能顺次都应用。
- v2 supervisor 后像：cbef2decba6d3600756484246934d63c6477a82e；新测试后像：97cbc97f4b6cedbb21e71d59ac204bd0482eeb3f。其他两件后像与 v1 相同。

## 返回错误为何不能证明没有发布

signed_intent.rs 的 write_intent 先验证记录并检查已有未决 grant，再执行 write_atomic_json。后者依次写临时文件、同步临时文件、调用 publisher；错误只尝试删除临时路径，不会撤回已发生的 rename。durable_publish.rs 的 Unix 路径先 rename，再打开并同步父目录；SignedIntentError::Io 没有提交阶段字段。

v1 的 Prepared Err 在设置 slot.signed_intent 和 control_revision 之前直接返回 Invalid。因此：

1. 新磁盘 Prepared 可以与旧内存 terminal / None 并存。
2. 不同 grant 的下一次 signed writer 会受到原磁盘 unresolved guard 的保护；这并不等于当前 daemon 的全部普通 mutation 都已被隔离。
3. daemon::handle_mutation 的 recovery 检查读取 production_recovery_required，即内存 status == RecoveryRequired。Prepared Err 没有安装此状态。
4. control_state_digest 包含 control_revision，却不直接包含 signed intent；若其他字段未变，旧实现也没有通过修订推进使客户端刷新。
5. 冷恢复会读磁盘 intent，并把无法证明终态的 Prepared / Queued 转成 RecoveryRequired。磁盘记录仍是恢复证据，不能删除或伪装成回滚。

## v2 的精确状态转移

| 边界 | 返回/状态 | 子进程与 journal |
| --- | --- | --- |
| authority / release / preflight / unresolved gate / 记录构造失败，尚未调用 writer | 原错误类型、原 revision | 保持原逻辑 |
| revision 已验证但首次 writer 尚未调用 | setter 只推进一次 | 尚无生命周期动作 |
| Prepared writer 返回 Err | SignedMutationIndeterminate；内存 RecoveryRequired；revision 已推进一次 | 不调用 upgrade_slot；旧 journal 原样保留 |
| Prepared 成功，upgrade_slot 或 Queued writer 返回 Err | 继承 v1：SignedMutationIndeterminate、内存恢复门、best-effort durable recovery | 保留可能已开始的生命周期与 journal 证据 |
| 全部成功 | 原 queued receipt，revision 为原值 + 1 | 原 drain/start 状态机 |

推进 revision 放在 writer 之前，是为了让任何可能发布后的返回分支都不再经过一个尚未分类的 fallible revision 更新。next_control_revision_for_slot 已 checked_add，期间没有其它 slot revision 写入；setter 仍执行原严格一次递增检查。构造 intent 仍使用旧 expected_control_revision，成功 receipt 仍返回 next revision。overflow / setter 拒绝发生在 writer 之前。

本版有意保守处理“调用 writer 后返回的所有错误”，不按错误文本推测发布阶段。其中可能包括 writer 自身在发布前拒绝的情况；这些调用同样消耗 revision 并保留恢复门。严格不变的是调用 writer 之前的完整授权与 preflight 拒绝。原 write_intent 的已有不同未决 grant 拒绝条件未改，best-effort recovery 也不能覆盖该旧记录。

## 持久化结果与可声称的保证

| Prepared 实际发表 | recovery writer | 磁盘最后可见 | live gate |
| --- | --- | --- | --- |
| 未发表 | 成功 | 本次 RecoveryRequired | 有 |
| 已发表后返回错误 | 成功 | 本次 RecoveryRequired | 有 |
| 已发表后返回错误 | 再次错误且未发表 | 本次 Prepared | 有 |
| 两次都未发表 | 再次错误 | 原 intent / None | 有 |

这些返回错误都不能由异常类型推出精确磁盘状态；表中是普通 writer-return 测试为验证各分支明确安排的结果。真实调用只承诺保留内存门与实际磁盘证据。

当本次 Prepared 或 RecoveryRequired 确实留在磁盘，既有 cold recovery 会恢复隔离门。两次写入均没有留下本次记录时，没有本次 durable witness，不能承诺该内存门跨进程重启保留；这个分支没有调用生命周期切换。控制修订本身也是内存状态，本补丁没有发明持久化 revision 恢复。

production_mutation_state 读取磁盘，故 recovery 写失败时可能仍看到 Prepared / Queued，甚至上轮终态；它不替代 live gate。返回给本次请求的错误仍是 operation_indeterminate，而不是 accepted 或 inferred terminal。daemon 的既有 wire 映射无需改生产代码。

## 冷恢复的独立限制，未伪称闭合

release::recover_release_transaction 会把已存在的 terminal transaction 留在 slot。若本次 Prepared 失败发生在上一轮已完成操作之后，新 intent 会与旧、不同 grant 的 terminal journal 并存。recover_signed_intent 不会把旧 journal 当成本次的完成证明，这是正确的保守行为。

但现有显式 Abort 路径只接受无 transaction，或与当前 intent 精确匹配且 phase 为 RecoveryRequired / Aborted 的 transaction。因此，即使之后达到原有 clean process-free cut，这个无关旧 terminal journal 仍会挡住本次 digest-bound Abort。外部 signed recovery RPC 也要求匹配的 RecoveryRequired transaction。此项作为单独恢复可用性问题保留在 OPEN_RECOVERY_FINDINGS.md，v2 不放宽它、不删除旧 journal、不把旧 UNKNOWN 变终态。

普通 daemon mutation 的 gate 已有，v2 正确给它提供内存状态；本补丁不把所有直接 Supervisor library API 都改成统一 gate，也不扩大已审的调用范围。

## 回归源码

新 outcome 测试共 4 个测试函数，19 个有界主场景：

- 8 个原 Queued 场景：Upgrade / Rollback × 已发表或未发表 × recovery 可用或不可用，逐字保留 v1 原测试体。
- 8 个 Prepared 场景：同样两种转换和四种 writer 结果，验证返回 indeterminate、恰好一个 revision、原完整 snapshot 的其余字段、原 lifecycle / journal、无新增进程动作、peer 不变、内存 recovery。
- 每个 Prepared 场景另构造正确新 revision 的真实 signed grant，证明未决 gate 在下一次 writer 前拒绝，不能用旧 grant revision 不符替代这个断言。
- 有本次磁盘 witness 的 6 个 Prepared 场景正常重建 FakeDriver supervisor，验证 cold recovery 保留新 recovery intent 和旧 journal。
- 2 个 authority epoch 拒绝场景，writer 若被调用就直接令测试失败；验证全部前态不变。
- 1 个原 post-admission registry revalidation 场景，逐字保留 v1。

测试调用原 write_intent 来产生正常文件，再由私有 writer 依赖返回普通 Result::Err；没有网络、真实子进程、全局故障环境变量、操作系统故障注入或利用复现。Rollback fixture 先完成一次正常 signed Upgrade，因而自然覆盖“旧 terminal journal 仍在”的背景。

supervisor.rs 原本超过 800 行；此补丁修正既有 apply_production_grant 的局部返回边界，保留 v1 私有 writer 接缝，不新增公共 API。新测试保持独立文件，480 行；为这个窄修复抽取整个授权与状态机模块反而会扩大未经验证的移动范围。ROOT 应执行仓库要求的 just fmt 和 just test -p codex-hepta-supervisor，并使用既有平台/production-authority CI 范围，不能用本包元数据检查替代 Rust 结果。
