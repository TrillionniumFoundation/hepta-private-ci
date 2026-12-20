# Batch 28 两项普通账本修复设计

状态：静态设计；不含已应用生产补丁，不含已执行回归。固定 preimage 为 `codex-rs/hepta-fleet/src/lease_ledger.rs`，Git `2b70c835242e817fd51ba6eba9d3f1b812483254`。既有独立测试为同目录 `lease_ledger_tests.rs`，完整 81 行，身份见 `SOURCE_IDENTITIES.json`。

## F28-01：Renew 与原有效期、当前容量一致

第 273–282 行把已过期 grant 排除于 committed resources，第 241–264 行却允许它通过一个更晚的合法 expires_at_ms 再度活跃。修复必须明确“续期”是否可复活旧 grant。

推荐的最小契约是：Renew 只扩展仍有效且未撤销、身份和 generation/epoch 相等的 grant；在 `now_ms >= current.expires_at_ms` 时，走现有 stale/invalid-time 类型或明确的 typed 过期错误，不写入任何字段，调用者需发起新的普通授权 allocation。不要调用旧 receipt 直接获得新的物理执行资格。

若现有产品明确要求允许复活，则需要一个不同的准入承诺：使用当前有效 host 观察，重新验证其代数、failure domain、时间区间和 capacity；计算其他仍活跃 grant 的承诺，再加入候选资源，确认不超过容量后才写入。不能把“原 issue 曾经通过”当作今日容量的证明。此方案应被说明为重新准入，不能悄悄扩大 Renew 原接口的授权含义。

普通功能回归应覆盖以下独立条件：

1. 正常活跃租约在有效 host cut 内续期，资源数量保持不变，generation 恰好增加一。
2. 正常过期、资源被另一项合法 allocation 重新使用之后，旧 grant 的 Renew 不得使承诺超过容量；拒绝时完整 grant 与调用前一致。
3. 边界 `now_ms == expires_at_ms` 与既有 committed_resources 的严格大于语义一致。
4. 已撤销、stale generation、epoch/semantic identity 不一致、host observation 失效仍被拒绝。
5. 精确相同的有效 Renew 重放保持现有 Unchanged 语义，不能引入多增加一代的回归。

以上是正常类型化生命周期要求，不是攻击重现步骤。生产 authority、物理容量观察者和持久化 store 的实际调用资格还需由后续消费者证据确认。本批只确定可复用 `LeaseLedger` 的内部不变量。

## F28-02：错误返回时不出现部分写入

两处分支目前先写 revoked 或 expires_at_ms，再求 `checked_add(1)`。最小改动是从已经克隆且已通过 expected generation 校验的 current 先求 `next_generation`，验证所有剩余条件之后，才获得可变 grant 并提交完整候选状态。

实现宜保持单个明确提交点：所有 `Result` 失败路径在修改前返回；只在已确定成功时赋值。无需引入新的持久化格式、修改容量、改变时间/owner/epoch 资格或将加法改为 wrapping/saturating。已经 revoked 的精确 Revoke 仍应命中原有 Unchanged 分支，不需要额外代数。

普通回归包括：在最后可表示代数发生被拒绝的 Renew/Revoke 时，`get` 返回的完整 grant 与调用前相同；在允许的边界之前成功转换恰好增加一代；重复已完成终态保持不变。专门保留撤销代数额度若被产品要求，应独立写成生命周期策略，不能与失败原子性补丁混为一项。

## 改动与验证边界

预计最小生产 diff 限于同一 ledger 两处分支与相邻普通测试。是否新增 typed 错误需先核公共错误枚举的消费者；不得绕过现有资格、UNKNOWN 或撤销边界。本批没有执行项目、测试、回归复现或 H 调用。ROOT 为唯一实际 apply、gate 和 push 执行者。

已知根 `AGENTS.md` Git `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a` 要求 Rust 使用 `just fmt`、`just test`。若后续真的改变 Cargo 依赖，需根目录 `just bazel-lock-update` 并一并更新 `MODULE.bazel.lock`；当前设计不需要增加依赖。不得把直接 `cargo test` 的草稿命令当成完成正式 gate。
