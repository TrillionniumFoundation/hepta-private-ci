# Simplex 参数准入与 Rust 包门禁

本切片把已有原生验证的 `readout_simplex` 参数合同接入现有 `AffineParameterProfileV1`。只修改原参数模块和真实 ArtifactOwner fixture 的 affine 测试文件，提供参数解码、准入、身份绑定与原 CURRENT 持锁边界。它尚未实现 Rust 原生镜像加载或 FFI 调用。

## 精确准入

新增 `Simplex`（JSON `simplex`），export 为 `readout_simplex`。继续使用原 Q24、8Q 偏移的 u64 小端表示；先检查形状和所有 word 不超过 16Q，再对量化整数检查：

- 每个偏置不小于该行所有特征权重绝对值之和，L1 不包含偏置。
- 所有偏置之和恰为 Q。
- 每个特征列的权重之和恰为零。

实现用偏移后的 u64 总和作等价检查，接受等号、零质量头和单头常数 1，不用浮点容差、裁剪或重新归一化。原 SignedWire 的 L1 仍包括偏置，原 UnitInterval 行为不变。形状上界 64 个特征、16 个头及先验 word 上界保证上述整数求和不溢出。

头的顺序仍是参数中的 head 索引，允许合法的输出坐标乱序。最大余数法的同余数规则不能改为输出坐标排序。

## 运行合同身份

原 UnitInterval / SignedWire 的合同字节完整保留：

```text
corev9;x64;u64le;q24;ties-even;extent=1048576;rows=1;zero-prediction
```

Simplex 单独绑定：

```text
corev9;x64;u64le;q24;largest-remainder;head-index-tie=ascending;extent=1048576;rows=1;zero-prediction
```

原 domain、字段次序和旧 export 不变。回归测试用固定旧合同字节独立构造期望摘要，不复用新选择器来证明自己。unit digest 仍是绑定声明；这些检查不证明概率校准，也不证明宿主已经加载指定 ELF。

## 实际门禁

复用本任务已有 ROG 隔离源码、私有 target 与 nextest，Rust 1.96，构建并发 4，测试线程 4。先创建只用于格式比较的旧七文件 Git 对象，未移动分支；运行限定两文件的 `just fmt --base <snapshot>`、两包 `just fix`，恢复 fix 对两处无关旧文件的自动修改后，再次限定格式化。七文件最终 SHA 在所有测试前后完全一致，没有测试后格式化或改码。Clippy 仍有既有警告，exit 0 不代表无警告。

| 门禁 | 实际命令 | 结果 | 外层耗时 |
| --- | --- | --- | --- |
| 定向 target | `just test -p codex-hepta-agentd --test sequence_parameters --locked --test-threads 4` | 21 passed，0 skipped | 28.896 秒 |
| agentd 完整包 | `just test -p codex-hepta-agentd --locked --test-threads 4` | 405 passed，12 个原 profile skip | 90.899 秒 |
| worker-host 完整包 | `just test -p codex-hepta-infer-worker-host --locked --test-threads 4` | 197 passed，0 skipped | 58.953 秒 |

两包共实际执行 602 项，全部通过；21 项 target 是其中子集，不额外计入。agentd 的 12 个 skip 来自原 nextest profile，原始 JUnit 只记录实际执行的 405 项。测试前用 `cargo build -p codex-cli --bin codex --locked` 刷新既有真实 CLI 前置条件；测试全部通过仓库规定的 `just test` 调用 nextest。

新增四项测试覆盖原 owner/source/锁/CURRENT 边界和 head 顺序；独立的行非负、偏置质量、列平衡及非法 word 拒绝；单头、64 特征 / 16 头、等号与零质量头；三个 profile 的 export/runtime 区分及旧摘要字节兼容。

## 来源与范围

- [rust_simplex_source_manifest.json](results/rust_simplex_source_manifest.json)：最终七文件 SHA；清单 SHA256 为 `dc0b978bdd702d6b8c39fe58bebe54ca7eb257b98c99e8a292ae418eab6d66d4`。
- [rust_simplex_gates.json](results/rust_simplex_gates.json)：本轮索引。原始回执和 JUnit 单独保存；nextest 文本明确标记为去 ANSI 的派生摘录，完整 stderr 哈希在原回执中。
- [rust_final_gates.json](results/rust_final_gates.json)：旧 598 项门禁保持原字节，SHA256 为 `3f8e32ea5061c43be6aa18cac440f1d151706bd729fb70e676b95bd223897fd6`；此前首次失败及 collector 更正均未覆盖。
- HIA 的 11 项原生 kernel 测试是另一组证据。本轮 Rust 门禁没有执行新 native loader，没有新数据实验，也没有重跑 R3/R4 或重算其最终分数。
