# SharedExperienceReadbackV1 独立源码复核

## 审阅结论

对 `/tmp/hepta-owner-7b43-3a1d` 基于 `7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4` 的四文件候选完成只读审阅。审阅快照的 diff SHA-256 为 `578dafa444b5567051abd67b9fb5798dc8cd33c97dfcc6d0b7cfc0299b8cd8c4`；完整 diff 和逐文件身份见相邻文件。

**未发现需要阻断该候选的授权绕过或原已成立 source-revalidation 门被削弱。** 本结论仅是独立源码审阅，没有执行 Rust 编译、测试、训练或 ModelUpdate。新增运行时行为的实际测试结果需由负责实现的 agent/原工程入口给出。

## 授权与错误顺序

1. `SharedExperienceReadbackV1` 是私有 wire 的公开 newtype，外部只能通过受限 decoder 得到观察 pin，无法据此构造 `SharedExperienceUseV1`。pin 不序列化 Memory 文本，也不序列化 `FederationConsumerAccess` 或 ModelUpdate token。
2. `read_shared_experience_pinned` 先拒绝错误 owner；随后原样调用 `read_shared_experience(consumer, policy_id, purpose)`。其 SQLite 事务仍取 policy 最新 revision，检查 revoked、consumer agent、consumer workspace、purpose kind、parameter scope、artifact consumer 与 expiry，然后读取 Memory 当前 head，检查 Active、Verified、时间窗口、revision 与 content digest。
3. 原 owner read 的错误在 pin 比较之前传播。故撤销/缺少政策/错误 consumer 或 purpose 的 `AccessDenied`、Memory successor/撤回的 `Conflict("shared source changed or withdrawn")` 不会被泛化 pin mismatch 覆盖。
4. owner read 成功后才比较完整 observation pin；历史 renewal 或完整观察字段发生变化返回 `Conflict("shared use binding changed")`。比较之后重新检查时间窗口，避免 hash 完成期间跨 expiry 后返回仍可用的值。
5. 原 `revalidate_shared_experience` 仍先检查 owner，仍在最后执行整个 `SharedExperienceUseV1` 的结构相等比较。新增 pin 层没有替换掉这道原本更直接的比较。

唯一新增的前置错误路径是 `receipt.readback()?` 在 SQLite read 之前计算，而其 purpose.parts() 可返回 Invalid。通过当前公开 owner API 产生的 receipt 已在 grant/read 时通过同一个 purpose 校验，receipt 字段私有且没有 Deserialize；正常外部调用者不能构造该不合法状态。没有发现这会改变合法 owner-produced receipt 的原错误优先级。序列化包含的现有类型均是有限整数、字符串、枚举、Option 和数组/结构体，hash writer 不产生 I/O 错误。

## 完整承诺与 parser

hash 输入以专属 domain 字符串开头，按 tuple 绑定 policy ID/revision、owner、consumer agent/workspace、purpose 三部分、policy expiry 和完整 `MemoryRevisionRecord`。原 receipt 用穷尽字段解构；当前 Memory record 的 Serialize 没有字段忽略，包含 identity/revision、scope、content、content digest、verification、lifecycle、validity、predecessor、citations。没有将仅覆盖 owner/Memory identity/content digest 的 source-support digest 错当成整个历史观察的承诺。

新的 decoder 在 serde 之前检查 512 字节上限；wire 只允许五个字段，拒绝未知字段、错误版本、零或大于 1024 的 policy revision；两个 digest 重新过规范 64 位小写十六进制校验。AgentId 使用原自定义 Deserialize，强制规范 36 字节 UUID。serde 对派生结构体的重复字段和 trailing 非空数据拒绝；测试候选覆盖了重复、未知、版本、零 revision、无效观察 digest、trailing object 和超长输入。没有发现可绕过 bound 的嵌套未限制 payload。

本次只是读测试，并未执行它们。候选三组原 owner 测试涵盖了关闭/reopen SQLite 后重读、owner/consumer/workspace/purpose/scope/artifact consumer 差异、Recall 不能充当 Replay、伪 digest、renewal、撤回后 reopen、原 source-support digest 不包含但完整 pin 包含的字段，以及 Memory successor 的原错误文本。对 invalid owner/policy digest、高 revision、缺字段、恶意 UTF-8 的直接 decoder 用例可以复用同一短表补充，但当前代码路径已明确拒绝，未将其列为新增生产 blocker。

## 必须保持的范围说明

`FederationConsumerAccess::new` 是公开构造器，本来就是由可信 host 负责供给身份的进程内 API；readback 没有新增远程身份认证。因此“经认证的 consumer”是现有 host 调用合同，不能宣称这个 newtype 自己完成了远程身份验证。

本候选的 source successor 控制调用 `correct_memory`，准确对象是 **Memory revision 的 successor**。当前 citation ledger 在插入时要求 source revision 1，source immutable ledger 不存在本补丁新增的 source-head 更新或撤销协议。pin 绑定 citation 列表；原 owner read/本补丁均不代表对已经训练出的参数做来源撤除或机器遗忘。

SQLite coherent read 只覆盖当前读取边界。返回之后仍可能撤销；它不是贯穿训练的锁、durable training admission、ModelUpdate lease 或 Adopt/FinalUse 许可。候选公开方法注释已经明确这些限制。原 receipt 的 `revalidate_shared_experience` 将新增完整 Memory hash 工作，其代价与最长 64 KiB Memory/最多 32 citations 相关，未做性能测量；不能据此宣称训练或 readback 性能提升。

该 wire 的 domain 使用 v1，但承诺依赖当前 MemoryRevisionRecord 的 Serialize 形状。未来变更该结构或序列化形状时，历史 pin 会 fail closed；需保留明确的版本/迁移策略，不能悄悄放宽匹配。本次四文件未改变任何数据库 migration、授权上下文、source schema、模型授权或调用方入口。

## 读过的上下文

除了四个 diff 文件，复核了原 `shared_experience.rs` 完整 grant/read/revalidate/revoke 路径、`cognitive_memory_store.rs` 的 latest/decode/verify-citations/容量限制、`cognitive_model.rs` 的完整 Memory record、`AgentId` 自定义反序列化、`Sha256Digest` parse、`FederationConsumerAccess` 构造器、原 shared-experience tests 以及 crate 现有 serde_json/sha2 依赖与 BUILD.bazel。未修改候选或共享工作树。
