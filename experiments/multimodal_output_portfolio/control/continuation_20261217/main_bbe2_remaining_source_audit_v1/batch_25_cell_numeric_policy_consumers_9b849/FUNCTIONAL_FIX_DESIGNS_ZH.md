# F25-01 最小功能修复设计

## 已确认的静态差异

`CellBundleModeV1` 的同一 `SharedImmutable` 变体可以出现在 base、organ adapter、cell adapter 和 head 四个字段。四者均有每个 child 的 digest。完整计划校验会进入 `CellBundleInheritanceV1::validate`，但该方法只对前两个字段调用 `validate_shared_mode`。后两个字段只有非零 digest 和 child 集合完整性检查。现有 shared-mode 单测只改变 base：[codex-rs/hepta-types/src/cell_split.rs:174–192](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_split.rs#L174-L192)；[codex-rs/hepta-types/src/cell_split.rs:637–700](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_split.rs#L637-L700)；[codex-rs/hepta-types/src/cell_split_tests.rs:238–251](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_split_tests.rs#L238-L251)。

这是一处类型契约内部的一致性缺口：同一个 mode 在四个字段上的校验强度不同。这里不声称已观察到真实权重安装错误，更不把该数据校验入口当作绕过 owner、lease、generation、FinalUse 或 artifact 选择的路径。

## 最小修复

先确认这两个字段允许 `SharedImmutable`。如果允许，在现有 organ 检查后复用同一 helper，各增加一项：

```rust
validate_shared_mode(
    self.cell_adapter_mode,
    self.children.iter().map(|binding| binding.cell_adapter_digest),
    "cell adapter",
)?;
validate_shared_mode(
    self.head_mode,
    self.children.iter().map(|binding| binding.head_digest),
    "head",
)?;
```

这是静态建议片段，尚未应用。它只建立同模式下 sibling digest 一致性，不擅自补充当前结构未携带的 parent bundle identity，不宣称完成 tensor 安装验证。若产品设计明确禁止这两个字段采用共享模式，则应显式拒绝；须先确定兼容性规则再选此分支。

保留 `CloneMutable`、`Reset`、`Distill` 的现行语义；不改变模式标签、编码、生成数、资源预算、资格证据、当前视图或发布 authority。无需新增依赖。已有持久化计划若采用后两个共享模式且 sibling digest 不同，将从“可校验”变为拒绝，需先盘点历史兼容性，不能自动重写或重新选择权重。

## 窄回归方案

按四个部件形成同一契约矩阵：共享模式且 sibling digest 相同可通过；共享模式且不同时应返回对应 `InheritanceModeMismatch`；非共享模式保持现有结果。通过公开 `CellSplitV1::validate_plan` 与最终 `validate` 检查，而不只测试 helper。保留原 base/organ 用例及原 child 集合、非零 digest、评估引用和 generation 限制。

ROOT 若决定实施，应在隔离工作副本按仓库 `AGENTS.md` 使用 `just fmt` 和 `just test` 的现有合法选择入口，不能把直接 `cargo test` 或本次静态阅读称为 gate 完成。本设计未改变 Cargo 依赖；若实施时另改依赖，须遵守 `just bazel-lock-update` 与 `MODULE.bazel.lock` 同步要求。没有执行这些测试。

## 两项不作为缺陷的边界

旧 `CellStateTransformV1::Copy` 不要求 source/target schema 相同，而 role 通用契约更严格；已重读的 neuron 消费者实际只接受 recurrent/eligibility 的 Partition 与 optimizer 的 Reset。不能据此断言产品已经执行错误 Copy，也不应在未确定 schema 兼容性前修改旧协议。

可执行 metric policy 的内容身份与 profile 的 acceptance-policy 标记需要实际 owner 绑定。纯函数 evaluator 能重算结果，不意味着已观察到当前生产 owner 选择或采用了该策略。本批不把未检查的 adoption 链条当作已确认漏洞。
