# H / A / U：阶段 1，同 owner 原件存储原语

状态：**PRETEST；0 Rust 测试、0工具调用、0学习 child、0科学样本**。基线 `ea53b42d2`。原 V1 Replay、旧 14 个过期 grant、原 Memory `valid_to`、原 policy `expires_at`、生产 TTL 均不改。

## 本阶段代码实际完成的范围

`CognitiveStore::retain_current_replay_history_v1` 在一个真实 `BEGIN IMMEDIATE` 事务内，按请求顺序重新读取 1–16 个独立 policy 的当前 Replay 与 Memory，要求与原 typed receipt 完全相等，再读取全部原 policy 行、完整 Memory、所有完整 citation 字节及其原 `recorded_at`。任何历史 tombstone 均拒绝。每份完整历史 H 至多 1 MiB，授权记录至多 16 KiB；完整内容超界即失败，没有摘要替代或截断。

H 写入既有不可变 `source_ledger`。A 写入独立的新 `memory_revisions` 行，引用完整 H，同时绑定所有原 policy 身份、H SHA、授权记录 SHA、捕获时刻、显式保留终点。A 的参数上限为 1 小时，这是存储协议上限，不是获得 1 小时权限；Host 仍必须收窄至实际当前 owner / namespace 的权限范围。原 Memory 与原授权行不更新。既有 schema、recovery anchor 和原零事实 projection 共同覆盖这些字节，不新增数据库、owner、表或绕过 CURRENT 的 sidecar。

返回值分开保留 `prepared`、实际 `commit` 返回、原来源时窗 `postcheck`。只有 `commit=Ok` 才是 SQL ACK；来源在提交期间过期时仍保留原 ACK 与全量返回，Host 必须拒绝发布新的可用 CURRENT。提交不明不是回滚证明，不允许自动重投同 operation。

`inspect_retained_replay_history_v1` 只做同 store 的历史检查。它重读 A 当前 revision 1 与完整 H，并从真实原表重建全部历史，要求逐字相等。原来源期限在此仅作为历史字段；原行被修订、撤回、任何旧 policy 出现 tombstone、附加新 policy revision、A 撤回/过期均拒绝。严格拒绝 positive policy successor 是首阶段的刻意限制，不承诺透明续 grant。

## 明确未完成的当前授权边界

上述接口是底层存储原语，**没有返回 SharedExperienceUse、live entry、ModelUpdate、Dataset、CURRENT token 或采用权限**。`authorization_record` 是完整待绑定的数据；此层不将调用者传入 JSON、哈希或 bool 当成实际 admin 授权。测试中的 `UNAUTHORIZED_STORAGE_FIXTURE_ONLY` 明确是该低层边界，不声称已通过 native 权限验收。

下一阶段必须由 Host 使用新显式 retention operation lease，在原来源 CURRENT 时通过实际 Registry 管理员及原 Replay 检查，进入既有 Pending → SQL ACK → 当前 postcheck → 外部 Current floor。旧 V1 七项 OPERATIONS 不增加隐式 retention 权限。新 A 的正常使用必须另外满足真实当前保留权限及全撤回依赖；U 是独立短期使用窗口，旧 Replay 的过期 receipt 从不复活。

同 owner 冷重开复用原 root、Registry、Memory、外部 floor。跨 owner/root 或 namespace 根到期继承尚无真实上级连续权限，必须 HOLD。A 的存在本身不能洗掉旧派生 Artifact 的祖先撤回链；后续 typed Tool profile 必须将所有旧祖先依赖与这份 H 的集合完整 join。旧 V1–V3 consumer 不接这份新 profile。

## 已写但未执行的 3 项真实 store 测试

| 测试 | 关键边界 |
|---|---|
| 同 owner 冷读跨原短窗 | 原 Replay 和原 Memory 实际到期后原普通读取拒绝，H/A 原字节仍可历史检查；晚创建拒绝且 source 行数不增；原 policy 撤回后历史可用性拒绝，但 H 原件不删除 |
| 原来源与身份变化 | 错误 H SHA、重复 policy、外 owner、真实 Memory correction 均拒绝；完整 H 原件仍保留 |
| A 撤回 | 独立 A 真实 CAS tombstone 后拒绝，不能用 correction 复活；原 H 完整保留 |

这些测试验证存储状态转换，不能作为 native retention 入点或 U 验收。真实 Host 测试仍需覆盖：新明确 admin lease、旧七操作 lease 拒绝、外部 cut 回滚、实际撤回、失败 ACK 保存、同 owner 冷重开，以及后续消费的末端时窗。

## 后续接线的不可混淆顺序

1. 当前真实原来源 → 生成并冻结完整 retention request / 新操作 binding。
2. 实际当前 admin 单独授权；完整原授权记录进入 H；同 Registry 多个必要 token 要在同一次真实锁内联合验证，禁止嵌套同 mutex 或拿两个缓存 Ok 充当联合边界。
3. 新显式 retention Pending → 本原语唯一 SQL 提交 → 保存原返回 → 原来源/权限最后检查 → 同 owner 外部 Current。
4. 新 U 每次从当前 A、完整 H、全部旧 withdrawal roots 和当前权限实际读出；持实际 source 锁消费，返回值与 postcheck 分别保存。
5. 新 typed Tool Dataset / Artifact 只通过明确新 profile 消费该 live entry，先证明最小同 owner 跨 Replay 窗机制，不宣称跨 namespace 永续或系统级收益。
