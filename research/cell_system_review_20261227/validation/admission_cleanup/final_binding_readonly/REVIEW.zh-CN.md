# 成功 attach 后的 final binding：当前入口可达性审查

**当前源码没有给出一个普通合法入口可触发的结构性绑定不一致案例。大部分拒绝条件已经由真实前置调用和数据不变量排除；但三个 digest 的非零条件未作为已检查的构造器不变量建立，不能把整段检查无条件宣布为不可达。** 本次只读审查没有修改 v5，也没有构造失败请求或执行 Rust。

引用 `[F1]` 至 `[F13]` 对应 `SOURCE_EVIDENCE.json` 中精确文件身份和符号位置。审查基于 v5 本地冻结提交 `2299b6cbecfb5a3b78511c01e60124926b85c6db`，相关依赖读取自精确 9f + 3bb 的完整源码副本。

## 1. 审查的是哪一种错误

`finish_canonical_admission` 能返回错误，有两种不同来源。第一种是它收到 `Err(admission_error)`，将原错误连同已提交 policy receipt 返回；这正是 v5 处理 start 后失败时仍保留的正常错误路径。第二种是它收到成功的 `Ready { prepared, run_receipt }`，随后 `bind_admitted_outcome` 拒绝该组合。本报告只判断第二种。[F5]

仓库可见唯一生产调用来自 `state_canonical_admission`；其他调用位于测试。其 Prepared 来自实际 runner，policy receipt 来自实际认证、签名 Decision 提交和提交后检查，run receipt 来自同一 coordinator 的实际 attach。生产流程在认证后至 binding 之间没有修改 Prepared 或 policy receipt，它们是该调用拥有的值。[F1][F2][F3][F4][F6][F7]

## 2. 拒绝条件逐项对应

| final binding 条件 | 当前入口建立它的实际路径 | 判断 |
| --- | --- | --- |
| canonical 为 Selected，policy 也为 Selected，candidate 相同 | `authenticate_canonical_intuition` 在 prepare 后、commit 后都调用 `require_outcome_parity` | 认证成功且值未修改时，后续候选不一致分支不可达。[F3] |
| propensity 大于零，仅有一行 matching candidate，概率完全相同 | 前置 `require_decision_parity` 使用“第一行概率相等且不存在第二行”的条件；final 使用 count=1 加同一行的概率相等 | 两个判断在相同不可变 rows 上等价。[F3][F5] |
| Selected receipt 含 learning append | 认证提交后显式拒绝 selected_without_durable_decision | 认证成功时已成立。[F3] |
| Selected receipt 含 production_record_id | 私有 Prepared 的 production 由 Selected 分支创建为 Some；commit 的成功分支同时返回 `Some(record_id), Some(receipt)` | 没有只返回 learning 而遗漏 record ID 的当前成功分支。[F4] |
| authority 不授予权限 | 当前 `AuthorityPosture` 是 sealed deny-all 表示，`grants_any()` 恒返回 false；实际 policy 构造也设置 DENY_ALL | 当前类型和构造路径已经排除该拒绝分支。[F9][F10] |
| run ID、authority epoch、generation、fence、deadline 等于 Prepared snapshot | state 从该 snapshot 逐字段调用 start；start 的幂等分支也要求完整 snapshot 相等；attach 再核对完整身份 | 成功 attach 的回执保持相同字段。[F2][F7][F8] |
| phase 为 ContextAttached，context / compilation digest 相同 | 新 attach 在全部校验后写入相同 context；幂等 attach 仅在已为 ContextAttached 且两个 context 标识相等时成功 | 两种成功分支均建立此条件。[F8] |
| terminal_observed=false，cancel_reason=None，cancel_ack_deadline=None | 私有 RunRecord 初始 Admitted 时三项为空／未终止；唯一进入 ContextAttached 的转换来自 Admitted；cancel / recovery / terminal 转换不回到 ContextAttached；receipt 的 terminal 位由 phase 计算 | 当前状态机的合法 ContextAttached 记录满足这些字段。[F8] |
| 三个 policy receipt digest 非零 | authentication、host binding、service receipt 的构造函数计算并返回普通 Digest32；这些字段没有非零类型或显式返回前检查 | 仅从当前代码不能排除所有值级拒绝；本审查没有提供实际触发案例。[F4][F11][F13] |
| 最终 JSON 编码成功 | 被编码数据是固定 tuple、字符串、u64、bool，以及派生 Serialize 的 snapshot / attachment | 未见该调用的数据中有浮点或自定义失败 serializer；但本审查没有执行依赖实现或 Rust 验证，保留编码成功这一边界。[F5][F12] |

这里的 digest 检查只涉及软件表示与检查位置：普通 `Digest32` 没有非零保证，构造器没有在返回前建立这一业务不变量。该事实既不是实际触发证据，也不是密码算法缺陷结论。[F13]

## 3. 为什么普通并发取消不会制造这里的 mismatch

binding 比较的是 attach 返回的值回执，而不是重新查询 live coordinator。其他线程在原 runs guard 释放后取消实际 run，不会改变已经返回的 `RunReceipt` 值，因此不会把这次冻结回执的 ContextAttached phase 改成 Cancelled 来触发 mismatch。[F2][F8]

这同时说明该 binding 证明的是已发生的准入绑定，不是绑定完成时仍然具有运行活性的保证。真实 dispatch 的 currentness、generation、deadline 和后续生命周期检查仍有各自职责。不能将这项“不产生 mismatch”的结论扩大为并发撤销原子性或外部动作回滚。[F2][F8]

## 4. start 前共享 predicate 的条件等价性

可把现有 Ready 分支判断写为三个部分：

- `S(P, Q)`：固定 Prepared P 与已提交 policy receipt Q 的共同条件，包括三个非零标识、权限姿态、Selected 类型、candidate、唯一 propensity、learning 和 production ID。
- `R(P, r)`：真实 attach 回执 r 与 P 的 snapshot / context 及合法 ContextAttached 生命周期字段相等。
- `E(P, Q, r)`：编码真实 revision、idempotent 和固定输入并形成最终 binding 标识。

现有成功判断为 `S ∧ R` 后执行 E。[F5] 当前成功 attach 的构造与状态机不变量给出 `attach_success ⇒ R`；生产调用在前后保持 P、Q 不变，因此 `S_before = S_after`。[F2][F3][F4][F6][F7][F8]

所以后续若要收紧这个边界，可以把**同一个 S 实现**放在真实 policy commit 成功后、start 之前执行，再保留真实 attach 回执上的 R 与 E。对于成功 attach 且编码成功的执行，前后接受的字段组合相同。这样可把尚未由构造器建立的固定值检查前移，避免这类检查在创建 ContextAttached 记录后才失败；不需要新的 WAL、第二个 run owner 或伪造回执。

这个等价性仅针对判断所接受的字段组合，不意味着所有错误优先级与失败时机不变：若同时有 freshness、deadline 和静态绑定错误，前移检查可能改变先报告哪个错误。任何后续实现还必须保证前移失败仍经过已提交 policy receipt 的结果包装，不能用外层直接 `?` 丢失已提交事实。[F2][F5]

真实 `revision` 和 `idempotent` 在 start / attach 之后才确定，不能提前构造替代回执或预先宣称最终 binding digest。共享 S 也不能替代真实 coordinator 的 R；它应通过明确的只读参数复用，而不是复制一份后来可能漂移的校验代码。[F5][F8]

## 5. 建议结论与后续验证边界

这不是当前已经证明可达的生产漏洞，不能用直接改坏 fixture 的反例替代真实入口可达性证明。现有防御性 binding 应保留。若后续决定前移固定 predicate，应作为单独候选，在原 v5 之外保持精确身份，并验证共享 predicate 的同一输入一致性、真实 Selected commit + attach 成功、实际非 Selected 分支、早期失败保留原提交回执和成功结果中的真实 revision / idempotent。

本次没有自动开展 v6，没有修改 v5 源码或其冻结包，也没有 Rust、nextest、Clippy、fmt 或 mutation 结果。v5 的 start 至 attach 失败清理仍按其独立交付范围等待标准门。
