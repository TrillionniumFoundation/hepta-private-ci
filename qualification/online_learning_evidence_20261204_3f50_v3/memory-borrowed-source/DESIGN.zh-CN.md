# Memory 冷恢复事实摘要：借用字段视图

状态：SOURCE_ONLY。尚未运行 formatter、Rust 编译或任何原生测试。此片从已冻结的 canonical-ID memo 格式后源码派生，不能继承其测试结果，也不宣称已经改善原 128 次历史恢复的耗时。

## 变化范围

三个路径：

- `cognitive_intelligence_writer.rs`：冷验证保留拥有所有 `SqliteRow` 的原批次，对 TEXT 字段使用有类型检查的 `try_get::<&str, _>`，用 `Vec<[&str; 4]>` 与 `Vec<[&str; 7]>` 保存两个有序字段视图。行对象保持存活直到原摘要比较完成；本片没有跨事务或跨批次的文本缓存。
- `cognitive_fact_set_digest.rs`：抽出原来唯一的 `fact_set_digest_from_parts`。私有字段视图 trait 同时服务原写入的 owned fact 与冷验证的借用数组。域、整数编码、集合计数、字段顺序与每一次 `frame_part` 保持原协议。
- `cognitive_intelligence_writer_tests.rs`：既有硬编码摘要 oracle 的两种输入顺序写入后，关闭原 pool，并经真实 `CognitiveStore::open` 冷验证再打开。原硬编码 SHA 和全部原断言不改。

## 必须保留的语义

原 `FactDigestReader`、所有 SQL、同一读事务、header keyset、行数声明与截断拒绝均不改。legacy 分支、scope 解析、memory/source revision 的非负校验、每行实际 canonical ID 比对、每行 source citation 比对、最终已存 fact-set digest 比对以及 active-shape 冲突检查全部保留。期望 ID memo 仍只缓存原纯函数期望值，仍逐行比较已存 ID。

实体字段顺序：key、canonical entity ID、entity type、label。关系字段顺序：key、canonical relation ID、from key、from canonical ID、to key、to canonical ID、relation。两个 Vec 保留原 SQL 输出顺序与原计数；不排序、去重、截断或只验部分字段。

scope parse 需要的 owned 值和后续 active-shape owned map 仍按原实现。这里只减少事实文本的额外 String 分配，并未消除 SQLx 行 materialization、所有分配或 SHA 计算。两个引用 Vec 仍有分配；没有 RSS 或速度承诺。

## 实际 SQLx 依据与生命周期

已读取当前依赖闭包中的 workspace patched `codex-rs/third_party/sqlx-sqlite-0.9.0` 的 `types/str.rs`、`row.rs`、`value.rs`，而非把 registry 同名包冒充实际实现。SQLx core 0.9.0 的 `Row::try_get` 仍核字段存在、类型兼容和 Decode 错误；本片不使用 unchecked API。

`SqliteRow::try_get_raw` 借用该行的 owned SQLite value。`Decode<&str>` 使用原 `text_borrowed`，并保留 UTF-8 错误。`String` 与 `&str` 使用相同 TEXT 类型契约。实际 value 实现会记住借用，并禁止把同一列重新解为其他类型。本片每列保持其原类型；整数 revision/count 属于不同列。所有借用在这一批 row 的同步验证内结束，之后才进入下一次 `reader.next().await`。

原始 registry 的同名 `str.rs` 也曾读取，保留为对照，但正式依据是 patched 三文件与实际 core `row.rs`。每份原文和 h receipt 均在 `evidence/`，包括版本 token 与完整 SHA；没有执行库代码。

## 验证计划

原有 `canonical_fact_order_and_identity_are_bound_to_a_hard_coded_oracle` 的硬编码摘要 `8139a76f7892fe487fd9f05818ba28180e706bb1715d27b3b98b1e372305e91f` 保持。新增冷 reopen 让该固定 wire 同时覆盖写入 owned 路径和借用验证路径，不在测试里复制第二份摘要算法。

复用原完整 Memory suite 的真实损坏控制，尤其 `reopen_rejects_fact_count_and_canonical_digest_tampering`、旧 revision/citation 变更拒绝及 canonical-ID memo 的真实数据库篡改控制。它们不删、不改、不降门。此片不新增测试函数，只增强已有有意义的 golden case。

由唯一原生执行者依原 selected formatter、完整包、原两个父 harness、原 history 默认128/三次重开/60秒与重试、fix/finalfmt 继续；本作者不启动这些命令。所有父失败和本片未编译状态继续保留。原 history 通过前不得把理论减少分配称为已测性能收益。

## 源码审阅附件

`SOURCE_IDENTITIES.json` 绑定两份完整 before、三份 after、Git blob 和大小。`SOURCE_DIFF.patch` 是完整自然差异。`STATIC_FRAMING_READBACK.json` 记录原 digest body 的机械对应：仅将两段字段展开替换为保持相同顺序的私有字段视图，其余 header/count/frame/finish 原字节相同。这个源码检查不是编译、原生测试或新安全证明。
