# Tool 状态跨会话授权：已证明的限制与下一契约设计

状态：**只读源码审计与设计；未改实现、权限、期限或旧原件，未执行实验。**

审计基点为 `14405a336`；另精确读取已存在的低层 Replay successor
`1ce8b2aa30eaba9ef41e1a1289f803d3091a4ce6`。本设计不能当作已实现能力。
Memory、Replay、ModelUpdate、子进程和 Artifact 的原门继续生效。

## 一、当前实现为什么不能证明长期持续学习

目前普通 Tool 接收入口把两个不同含义的期限设置为同一时刻：

1. `MemoryRevisionRecord.valid_to_unix_seconds = received_at + 90`；
2. 该 Memory revision 的 Replay grant `expires_at = received_at + 90`。

前者被 `valid_memory` 当作来源有效性条件，后者是当前用途许可。
`read_shared_experience` 只读同一 policy 的最新 revision，并要求它未撤回、
未到期且与当前 Memory revision 全等。历史字节留在 SQLite 不提供当前使用权。

`ToolGrantObligationsV1` 又要求每代完整原证明里的所有旧来源行，逐字段包含在
当前真实 Replay scope 中。policy revision、Memory revision、expiry、citation
与所有者都参与相等，不只比较公开 body SHA。这是必要的现有保守门，不能删除。

**不可行性命题。** 设已派生祖先记录旧行 `r = (policy p, revision k, expiry e, …)`。
对当前 V1–V3 契约，未来合法使用要求当前 scope 包含完整 `r`。

- 当 `t >= e`，实际 owner 拒绝该行，因此当前 scope 不含 `r`。
- 即使 `t < e` 时提前合法产生 `k+1`，普通读取也只返回最新 `k+1`；它不等于 `r`。
- 修改 Memory 的有效期会产生新 Memory revision；原 policy 身份绑定原 revision，
  新记录也不等于 `r`。

所以只续发 Replay、只增加 Memory revision，或复制旧模型文件，都不能关闭此门。
过期或替换后的旧精确行在现契约下仍然 HOLD；不能用同 body 的新 grant 填空。

还有独立上界：普通 Tool Memory owner 创建时是 120 秒 registry lease；其独立
identity floor 和 `open_profile_memory` 固定 `lease_revision == 1`。即使原始来源
有效，超过该 lease 后当前 profile 没有正常续授权入口。Artifact issuer、完整
祖先 manifest 与 namespace 的期限另有约束；它们由并行审计单独处理，不能由
Replay successor 延长。当前研究 namespace 本身也是有界 enrollment。

因此现有“跨进程读回完整状态”和“在尚未到期的同一授权窗口继续计算”是工程事实；
不能据此写成长期跨会话保持已经闭合。

## 二、必须分开的四种对象

| 对象 | 精确含义 | 到期或撤回后的行为 |
| --- | --- | --- |
| 原始观察 `O` | 原事件、公开 body、原执行/接收证明与全部 citation 原字节 | 作为历史审计材料保留；不会成为当前 world read |
| 来源可用性 `A` | 当前真实 owner 对特定历史观察允许保留及哪些用途的决定 | 撤回或终止后不能发新使用许可；数据存在不等于可用 |
| 使用许可 `U` | 特定 consumer/workspace/参数域、有限操作窗口的 Replay session | 到期只使该 `U` 不可用；新 session 需要新的真实授权 |
| 参数与 Artifact `M` | 完整父状态、更新原件、来源依赖和已发布字节 | 保存不授推断/训练/动作权；使用还需当前来源与 Artifact 门 |

`A` 的“持久”表示身份、变更记录和撤回义务跨会话可恢复，不表示无限 TTL。
它可以一直没有活动 `U`。新会话不应把“仍保留的历史观察”改写成新的环境事实。
尤其 read/stage/commit 的历史值不能变成当前 world version。

本设计选择保守的用途语义：来源撤回同时阻止后续读取、继续训练和使用依赖它的
Tool 状态。已有参数不承诺已遗忘；原曝光、失败、成本和历史输出不删除。
若未来要允许“不可再读原文但可使用已训练参数”，必须另行明确授权并验证该权限，
不能从一次训练完成自动推断。

## 三、拟议状态与迁移：不存在过期旧许可复活

以下是尚未实现的封闭 Tool 契约，不改变现有普通 grant/读取的意义。

### 3.1 来源可用性

一个 `A` 必须绑定：真实 owner 身份/epoch、完整 `O` 与 citation 身份/顺序、
原 Memory revision、原 policy 历史、参数域与用途集合、父可用性证明、撤回根、
该决定自己的签发时间/有效窗口、实际独立 current-cut 前沿和原签名/ACK。
它不能只含 body SHA，也不能由调用方提供 `available=true`。

状态只有 `Active`、`Expired`、`Revoked`、`Unknown`。`Revoked` 是此依赖线的终态；
同 policy 历史内任一 tombstone 会阻断以后所有 continuation。`Expired` 的原
决定保持过期。若存在更高层仍当前的、事先明确的保留授权，owner 可以签发新的
可用性决定；这仍是新决定，不是旧记录重新变成 Active。没有这种上层授权时拒绝。

`Unknown` 包括 write 已派发但 ACK 未确认、恢复 cut 不明、前沿不一致。此时只允许
读取原 operation 的真实状态来对账；不得重发原写或基于猜测产生后继。

### 3.2 短时使用 session

迁移 `A + history(U0..Uk) -> U(k+1)` 必须同时满足：

1. 在真实 owner/同 current-cut 的 SQLite 写事务内核对完整最新 policy 行，
   包括原 expiry；检查预期 revision、无 tombstone、原观察/citations 未变化。
2. 核对当前 `A`、当前 consumer/workspace/用途/参数域以及真实 Registry 授权。
3. 由当前被授权角色对完整新 session intent 签名；保留原旧签名作历史证据，
   不延长它的 signing TTL。
4. 新许可是新的 revision、独立 operation 和新有限窗口；本提案仍以现有
   strict successor 的最多 120 秒为上界，不增大任何生产期限。
5. 写前保存完整 intent；写后保存原 ACK 或错误/未知；通过 current-cut 的原
   pending→ACK→current 流程。读取新实际 policy 后才可能得到不透明 live entry。

`U(k)` 已过期可以作为被核对的历史输入，前提是来源可用性和所有当前上级授权仍
有效；它始终不能进入 live scope。若来源 `A` 也已过期而无当前上级授权，拒绝。
撤回 `U` 不只是“等待其 TTL 到期”：当前最保守语义把 policy tombstone 作为该
来源用途线的终止，后续普通 regrant 也不得洗掉这个事实。

### 3.3 原始祖先依赖与当前许可的联系

现有 V1–V3 保持逐行相等，不就地放宽。新契约必须显式保存两套不同材料：

- **历史依赖集 `H`**：每代完整原 proof、原 grant/Memory/citation 行、原 body
  与窗口、完整父 payload 和 manifest。这个集合只增加，旧行永不改写或消失。
- **当前授权 cut `C`**：真实 owner 本次读到的新许可，以及将每个历史依赖接到
  它的完整已授权 successor/可用性迁移链。

覆盖关系要求每个 `h in H` 都有完整路径到当前实际 `c in C`；每条边绑定前后
完整身份与实际 ACK，并继承原撤回根。相同 body、不同 wrapper、相同 scope 字符串
都不是边。没有证明的缺边拒绝，不能用新的根替代祖先。

一个 batch 的旧来源对应一条整体授权依赖；其所有 member 和全部 citation 身份
必须保留。撤回该 batch 会关闭所有 member。拆 batch、合 batch 或用新 grant
“替代”旧 batch 都需要另外的明确迁移协议；本最小方案继续拒绝这些操作。

这个 `H + C` 关系允许新 session 使用同一真实来源，同时仍能回答“这个参数曾经
依赖哪一个旧授权；撤回那条线是否会使当前使用失败”。原完整证明可验历史事实，
只有当前实际 `C` 授权数值使用。

## 四、旧 90 秒 Memory 的处理边界

原 `valid_to` 不能解释成“只是没关系的旧 signing TTL”。现有 raw API 把它当作
Memory 有效性；因此本设计**不支持把已到期的旧 90 秒 Memory 自动转成永久来源**。
旧实际 run 保留完整历史与 HOLD。新 root、重打包、改时间戳、复制 SQLite 或把同
bytes 再 append 一遍都不是该原 Artifact 的持续授权证明。

若业务确实需要在原有效期内把已有 Tool 观察纳入长期保留，最小合法迁移必须是
显式的、尚未实现的 `RetainHistoricalToolSource`：

- 原 Memory、原 grant、完整 Artifact 祖先和所有现行角色在迁移入点都当前有效。
- 当前真实 owner 明确授权“保留原历史观察供未来 session 使用”；它不证明过去
  的外部执行由 native 托管，也不宣称原世界状态仍成立。
- 事务绑定旧当前 revision、完整原 body/citations、原所有 grant 依赖、旧与新
  可用性窗口和不可删除的撤回路径；保留新旧 Memory 记录及真实迁移 ACK。
- 必要时产生新的 Memory revision 和新的可用性记录，但旧 proof 中的 revision
  不改写。未来 consumer 只有通过完整新迁移边才能使用该历史依赖。
- 原窗口结束前迁移未实际提交，不能事后补签成已提交。ACK 丢失须精确对账。

该迁移使用同一个 owner、同一 Artifact 父链和现有授权根；不是换新 root 开始。
它需要新的窄接口及明确 owner 权限，当前 `correct_memory` 或一般 grant API
单独都不足。对于已到期且当时没有这样的保留授权的旧 run，本方案不作可续用承诺。
未来原始接收可在预冻结协议中明确声明历史来源的保留语义与独立短 session；
也不能用它倒推旧 run 已具备相同语义。

## 五、为何这些迁移足够，以及还不能证明什么

**不复活旧授权。** 状态判断只在真实当前 `C` 中接受最新授权，旧 `U` 与旧 `A`
仍按各自原窗口判断历史状态；任何旧 expired token 直接用时仍失败。

**撤回传播。** 每一合法边保留全部祖先撤回根；归纳可得任意后代的依赖集包含
全部原根。当前原 owner 对任一根返回 revoked，则覆盖关系失败。新 body 包装、
后发一般 grant 或重建描述 JSON 不会删除根。此性质需要实际 owner 的受保护
撤回前沿；仅在文件里保存旧 tombstone 列表不能排除缺失的最新撤回。

**防 ABA 与回滚。** 同 policy 的 revision、同 Memory 的 revision、可用性
迁移序号和 current-cut 前沿均以实际 CAS 单调推进；旧值相同也不是旧 revision。
冷恢复要求实际独立 floor/原 ACK 匹配，不能从备份再造“当前”见证。

**权限不扩大。** 新 session 的用途/consumer/参数域不得超出当前保留授权。
历史 facts、当前 permit、ModelUpdate、Artifact 发布和最终动作分别由原 owner
入口执行；收到来源不授 GoalError，参数已更新不授采用。

**仍有边界。** 多个独立管理员之间不是全局原子事务。应保持实际 owner 锁/SQL
scope、最后 fresh 保护时钟、纯时间门和 postcheck；已派发操作即使后查失败也
保存原返回，不能宣称已回滚。Memory 撤回不自动证明数值 unlearning。
本设计未解决无限增长：完整 provenance 有明确字节/代数上限，到达上限应 HOLD；
将来压缩需独立可验证证明，不能丢弃旧授权与失败。

## 六、现有 API 的证据与缺口

下表中路径均为仓库内文件；“存在”只说明精确源码语义，不替代独立运行证据。

| 入口/证据 | 已具备 | 不能据此声称 |
| --- | --- | --- |
| `research_tool_state_entry.rs::receive`、`research_tool_state_batch_reception.rs::receive_batches`，`14405a336` | 原内容/citation 进入真实 Memory；90 秒 Memory 与 Replay；batch 全成员保留 | 持久来源可用性、跨期继承 |
| `shared_experience.rs::valid_memory/read_shared_experience/revalidate_shared_experience` | 当前最新 Memory/policy、用途、原版本与期限严格核对 | 把历史 receipt 当当前 use |
| `policy_tool_grant_obligations.rs`，`556decff8` | 完整原行逐代包含；旧撤回不被换包装洗白 | successor 替换、授权续期 |
| `observed_goal_error_memory.rs::read_observed_goal_error_grants` | 尽管旧命名含 GoalError，主体是通用实际 owner 只读：真实当前 cut 前后核对、最多 16 个 policy/revision、实际 store 读取 | Dataset/标签权限；它不续发许可 |
| `shared_experience_successor.rs::append_shared_replay_successor_v1`，`1ce8b2a` | 同 Memory revision、同 policy/consumer/用途、全历史无 tombstone、实际事务 CAS，新的最多 120 秒 Replay | Tool 90 秒 Memory 过期后可用、跨 Memory revision 迁移、一般原 proof 自动适配 |
| 一般 `grant_shared_experience(expected_revision)` | 真实 owner 的普通 revision 写入 | continuation 无撤回历史；此入口没有 strict successor 的全历史 tombstone 禁止，不能充当新连续链证明 |
| `cognitive_memory_store.rs::revise_memory` | 原 owner、scope 不变、revision CAS；tombstone 不可 correction 成 Active | 原 grant/Artifact 随 Memory revision 自动迁移；一般 correction 不含 retention 授权证明 |
| `cognitive_current_cut_host.rs::open_current` | 已真实签发的 Registry authority、独立 exact current cut、原恢复 fence | 自行签发新 lease、从 expired root 生根 |
| `research_readout_memory.rs::open_profile_memory` 与 `research_memory_profile.rs` | 原 identity floor、profile、根、scope 与 `lease_revision == 1` | ordinary Tool owner 跨 lease 的正常恢复入口 |

需补的最小接口按依赖顺序是：

1. 真实 owner 的来源可用性/历史保留迁移和独立撤回前沿，使用现有 SQLite/current-cut
   事务及 custody，不增加第二套 owner。
2. 新闭合 Tool session proof：核原 full history、当前可用性与真实 successor ACK；
   live token 只能由实际 read/transaction 产生。一般 JSON pin 仍只是描述。
3. `H + C` 的完整冷恢复 codec/末端授权门，旧 V1–V3 exact-row 路径保持严格不变。
4. Memory owner lease 的显式 successor 与独立 identity floor CAS；需要实际上级
   当前授权。Artifact 与 Ledger/role 根的连续授权由对应 owner 同步完成。

不能先做第 2 项就把第 1、3、4 项写成已完成。也不能只修改某个 max lifetime。

## 七、下一阶段可审查门，不在本阶段执行

第一组只用既有原件做冷读/撤回工程验证：读取原 policy pins→实际 owner 重读→
完整 metadata/citations 对齐→在 unchanged TTL 内进入原 scope；撤回一 batch 后
全部成员和全祖先使用失败，仍保留另一 batch 的原结果。它不证明跨期持续性。

新持续契约批准后才冻结实际边界协议：短许可真正到期；旧 token 拒绝；来源仍在
独立有效保留期时由当前真实 owner 产生新 session；跨进程 actual latest 读回；
撤回早期祖先后所有后继拒绝；Memory 有效性也到期、tombstone、变内容/引用、
变 consumer/scope、ACK 丢失、并发 CAS、旧 cut 回滚均拒绝或 UNKNOWN。
不改变生产 TTL 来让测试通过，不用等待时间充当科研进展。

成本必须包含每次原 source/read/sign/SQL transaction、原件归档、冷恢复、
撤回检查与失败；source body 数、grant 数、session 数分开。读取同一历史观察
和续授权都不增加科学样本数，不产生新工具标签或新的映射辨识度。
