# Lease ledger：F28-01/02 容量重准入与错误原子性

## 交付状态

本包是仅供 ROOT 应用和执行正常 gate 的静态候选。固定源码为 9b849ab60cb26677831b3fcac409317093e9585e / tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。两目标均来自 B28 已完整审读原件；不改冻结 B28、F27 或共享生产工作树。本次没有执行 Rust、SQLite、项目测试、H、科学任务，也没有写 Git tree、commit 或 ref。

ROOT 已独立接收 B28：fixed 正式 1393、DD25 正式 1395；ROOT_REVIEW blob 13c58f0f4594a659b7a0544dd8358f2174bbe936，DD25 receipt 254c9456803a59d580b979949ecfe900618e7db1。全仓尚未完成。本修复包新增语义覆盖信用为 0。

完整原件、候选原文和 PATCH.diff 一并交付；PREIMAGES.json 与 CHANGES.json 保存 size / SHA256 / Git blob。旧 ledger 为 2b70c835242e817fd51ba6eba9d3f1b812483254，356 行；原单测为 27fa9bbbfde2fa936f35da0e4d90a9b9bb272e82，81 行。

## 1. 已过期 Renew 重新准入当前容量

原 committed_resources（273–282）只计算同 host、未 revoked、expires_at_ms > now_ms 的 grants；因此已过期 grant 的资源可由另一个合法 issue 重新分配。原 Renew（241–264）检查 host generation、valid_until、新 expiry 和既有 fence，却没有在旧 grant 重新变有效之前检查这次重新增加的承诺。

ROOT 选择保留过期 Renew 的可用语义，在该路径做重新准入。本候选在 original expires_at_ms <= now_ms 时，调用既有 committed_resources，checked_add 当前 grant.resources，再用原 Resources::fits 同时比较 CPU、memory、accelerator 三轴；不满足则返回原 CapacityExceeded，算术溢出则保留 ArithmeticOverflow，二者均发生在任何修改之前。

这个分支不会重复计算旧 grant：原承诺筛选恰好把 expires_at_ms <= now_ms 排除，且当前 grant 已通过 revoked 拒绝门。仍有效的 grant 本来就在 committed 中，资源数量也没有改变，因此 active Renew 不额外相加，不会在满容量下误拒绝普通续期。

精确到期 now_ms == expires_at_ms 与到期之后使用同一重新准入路径。当前 host、host generation、authority epoch、expected lease generation、semantic identity、revocation、新 expiry 和精确重复请求的原检查保持原文。没有增加新的可接受 owner、绕开未知容量、清理旧 grant 或重置 generation。

容量不变式可直接由源码检查：设 C 是同一 now_ms 下其他有效 grants 的资源和，r 是当前过期 grant 的资源。旧 grant 已不在 C 中，成功候选在 commit 前保证 C+r 三轴不超过现有 host capacity，且加法可表示。commit 只延长其 expiry 并把 lease generation 加一。当前 grant 未过期时，commit 既不改变 r，也不改变这一时刻承诺集合。这里的命题只涉及这份内存 ledger 的有效 grant 计数，不代表现实 host 的物理用量或云资源已可用。

额外成本仅发生在已过期续期：复用 issue 已使用的有界 grant 扫描；原 MAX_HOSTS、MAX_ACTIVE_GRANTS 与全部容量阈值不变。MAX_ACTIVE_GRANTS 仍约束所有保留 allocation IDs，未借修复改成垃圾回收或扩大存储配额。

## 2. Err 返回不留下部分修改

原 Revoke 先写 revoked=true 再 checked_add lease_generation；原 Renew 先写 expires_at_ms 再 checked_add。因此合法 typed grant 到达最后可表示 generation 时，ArithmeticOverflow 可能在修改之后返回。

候选在两个发生修改的分支都先从已克隆的 current 计算 next_generation。Renew 的 current-capacity scan、资源 checked_add、fits 检查和 get_mut 的可失败查找也都在首次写入之前完成。最后 commit 只做不可失败的字段赋值并生成原 receipt。

按本方法全部 Result 返回路径检查：

| 路径 | 返回前状态 |
|---|---|
| 身份、digest、allocation 查找、旧 generation、epoch 或 semantic 不符 | 没有取得 mutable entry |
| 已 revoked 的 Revoke | 原 Unchanged；不计算下一 generation |
| 已 revoked 的 Renew | 原 Revoked；不改 expiry |
| host、host generation、新 expiry 不合格 | 没有修改 |
| active 且 expiry 完全相同 | 原 Unchanged；最后 generation 也可精确重放 |
| 下一 generation 溢出 | 没有修改 |
| 已过期重新准入的资源和溢出或容量不足 | 没有修改 |
| 正常 Renew / Revoke | 全部可失败操作已结束，再提交既有字段 |

这个错误原子性声明针对函数返回 Err；没有声称分配失败 panic、进程终止或跨进程持久性。LeaseLedger 本身没有 durable event log，本候选也不把内存状态描述成数据库事务。保留所有 grants 和 host 记录；错误回归比较整个 hosts / grants typed map，包含目标之外的合法分配和已经过期的旧 grant。

没有 wrapping、饱和计数器、generation 重置或增加上限。到达 u64::MAX 的已 revoked grant 仍可 exact Revoke→Unchanged；active 的同 expiry Renew→Unchanged 也不被新的 checked_add 错误阻断。

## 3. 普通生命周期回归草稿

现有两个测试原逻辑保留；仅添加 pretty_assertions 的断言导入和六个新 Result-based test functions。新增函数不引入 expect、unwrap、网络、进程、随机驱动或修改内部 map 的 fixture。所有 grants 都通过现有 admit_host / issue 合法进入状态。

| 新测试 | 固定菜单 | 核验目标 |
|---|---:|---|
| active_renewal_keeps_capacity_and_exact_replay | 1 | 满 CPU 容量下普通续期成功，完整 grant/receipt 正确，精确重放不增长代数 |
| expired_renewal_readmits_at_and_after_expiry | 2 | now=800 与 801；先合法重新分配 400，再让过期的 600 重新准入，最终承诺恰好 1000 |
| expired_renewal_preserves_state_when_any_axis_is_full | 3 | CPU、memory、accelerator 分别单独受限；新 expiry 不写入，整个 typed ledger 不变 |
| expired_renewal_resource_addition_overflow_preserves_state | 1 | 允许的整数资源边界，重新相加不可表示时返回 ArithmeticOverflow，完整状态不变 |
| generation_exhaustion_preserves_renew_and_revoke_state | 2 | 最后可表示 generation 的 Renew / Revoke 拒绝且无部分修改；同 expiry 精确重放仍可 Unchanged |
| final_generation_revocation_keeps_replay_and_fences | 1 | 最后一次有效 Revoke、已撤销 exact replay、revoked Renew 拒绝、旧 generation 拒绝 |

共六个新增函数、十个固定生命周期菜单，尚未编译或运行。这些是普通资源分配与边界正确性断言，不包含网络故障利用或攻击复现。资源/代数最大值用于公开 typed contract 的有限边界验证，不声称现实系统运行到了该状态。

## 4. 实际消费者范围

本包确认的代码接线：

- hepta-fleet/src/lib.rs（fc9f625a9a4d3d6c0dd5aea9831a50ca10f86e75）公开 reusable lease_ledger 模块。
- authority_port.rs（1949ec6dda808441a64e36d1fb1bcf2f477f7709）把有效通用 authority lease 绑定到一次具体 AllocationGrant，并在 final verification time 调用 LeaseLedger::issue。该文件公开的 owner consumer 是 issue / issue_with_witness，没有为本次补丁增加 Renew adapter。
- bin/hepta-fleet-leased.rs（be34e1689500a9c7e61786c1caa9193cdc4048d6，7 行）明确没有独立生产 host，提示没有配置 physical capacity observer 或 lease authority，随后 exit 64。
- 原 lease_ledger_tests.rs 是内部单元覆盖；本包新增回归仍在原 #[cfg(test)] sibling module 内。

上述来自已完整读取的有限源码，不是以一次 rg 无结果证明全仓不存在别的消费者。本包不声称这个内存 ledger 已有真实 Colab/Kaggle/desktop 的 Renew 生产调用，不把库函数正确性等同于外部资源 admission 或模型运行成功。原 authority_port / verifier / binding / runtime profile / UNKNOWN 生命周期均不改。

## 5. 应用与验证

最小生产 delta 仅 renew_or_revoke 的两个分支；没有 API、schema、依赖、Cargo.lock、Bazel、module wiring、时间阈值或资源上限变化。现有 lease_ledger_tests.rs 仍由原显式 path 接入。

根 AGENTS blob faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 的正常原字节已保全；这些目标祖先无嵌套 AGENTS。使用 just fmt、just test -p codex-hepta-fleet；具体 gate、原文件核验和实际结果要求见 GATE_PLAN_ZH.md。ROOT 是唯一实际应用、执行和 ref writer。静态 metadata 与 Git 全文回读仅证明候选和原件的字节身份，不能标作测试通过。
