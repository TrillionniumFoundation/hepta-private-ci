# F52 原 test gate 的静态配置补正

原 DELIVERY `6fca2c15d053870a8f801ea3500b78a315f3c51e`、源码、测试、PATCH 和 GATE 都保持原字。此附录只替换 GATE.json 的 `full_reference_tests` 配置文件参数。

B54 阅读原 `qualification/memory-cell-v6/native/qualify.py`（Git `ba8be226140bdd57b955cae4088d869e168efb23`）95–113 行时，确认项目现有 leaf 路径明确处理 nextest 对不存在 package override 的准入拒绝。F52 是 standalone workspace，原 GATE 使用完整 codex-rs 配置可能在准入阶段就停止；本代理没有执行该命令，也不把此静态发现写成真实失败回执。

本附录的 `nextest-reference.toml` 直接来自原 `b4d157a15341bce7a32d6a1eb7003787d3ede138`。只删除 10 个 package 名称不在固定 reference Cargo.lock 的 override block；每个删除的 filter 都是该 absent package 与其余条件的合取，因此不可能匹配本参考测试目标。4 个通用 test-name overrides、所有 group 定义、profile.default/local、30s×2 默认 deadline、一次默认 retry、Junit 等文本逐字保留。没有改或筛掉任何 Rust 测试，没有放宽阈值，也不改 repo 中原 .config/nextest.toml。

ROOT 在新 F52 隔离 checkout 的临时门禁目录创建以下明确文件，内容必须等于本附录 blob `114e7fc2df83e6c48ce98f3759cd25c2b649cc88`：

`.audit_tmp/f52-gate-v2/nextest.toml`

它是审阅过的门禁输入，不能混入两个生产候选文件或提交为测试策略修改。随后从 repo root 调用：

```text
just test --manifest-path ../qualification/hnmf-reference/Cargo.toml --config-file ../.audit_tmp/f52-gate-v2/nextest.toml --locked --test-threads=4
```

justfile 将工作目录切到 codex-rs，所以两个 ../ 路径均按上述定义解析。原 just test → run-nextest.py → cargo nextest --no-fail-fast 入口不变，显式 config 使 helper 走正常完整 metadata 路径。需要实际收取 14 原测试加 5 新测试的完整原生结果；任何余下配置/依赖错误保留为实际阻断，不静默删除配置或跳过测试。

fmt/check/fix/clippy/registry 命令与原 GATE 相同。源码后像 `bb5d0b7b54ff3c3940ac4f99075ca3fd5926dd52`、测试 `0c4c91396fe7b5c8fd5ef2f64772f1f39b1e73e0` 及完整 patch `f0c490c5389b0b8a2a6de1358b788c653bcfa55d` 未改。仍为 0 项目/H/测试/ref 执行；正常 Git 和文本投影不构成原门通过。
