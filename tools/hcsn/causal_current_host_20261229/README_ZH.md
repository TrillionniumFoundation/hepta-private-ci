# 当前主线的实际调用面

**已经确认三个普通宿主交接缺口，仍不能把离线 Rust 采用试验称作普通请求在自我改进。** 所列范围是公开 hepta-private-ci 的 codex-rs。冻结 [f8348ee4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8348ee430fcb6ec201c673b10bda82125c4d060/codex-rs) 的路径和字节，并核对 [9198f5af](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs) 的 Rust 子树标识相同。

## 逐个入口核对

| 环节 | 观察到的事实 | 仍需的证据 |
|---|---|---|
| 目标和推理 | [provider 契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs/hepta-agentd/src/intelligence_ingress.rs) 的精确名称只出现于四个文件，包括 trait、配置、重导出和状态。[安装函数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs/hepta-agentd/src/config.rs) 只匹配到自身定义。| 同一普通请求提供来源完整的目标、选后输入和独立评价材料，并实际调用。 |
| 执行和观测 | [worker 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) 确实处理 native binding。[持久学习驱动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs) 的完整方法名只出现在定义及两个测试文件。| 将决策内容与执行请求逐项绑定，从独立观测侧取得同一请求的实际结果和相应 Credit。 |
| 编辑和继承 | [参数可塑性提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs/hepta-agentd/src/state.rs) 名称仅匹配定义与两份测试。[更新提议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs/hepta-neuron/src/cell_update.rs) 已支持泛型 kernel，名称见定义、导出和两份测试。| 真实 owner 结合外部结果评价编辑，后继实际读取，冷恢复验证，必要时退回父代。 |

[完整定位表](CALLS.json) 记录每个标识的精确子串匹配，含注释、测试和导出。没找到对应字面调用不能排除别名、宏、生成代码、其他语言或仓外宿主。其他分支的 AgentdCanonicalObjectiveMaterialV1、AgentdCommittedRunV1、AgentdSelectedEvaluationPortV1 和 with_published_committed_intelligence_v1 在这一版 Rust 源中均无完全同名匹配。不能仅从角色数、模块数或持久 owner 的存在推定完整接线。

## 身份与可移植性

- 读取 codex-rs 下全部 10,453 条 Git blob 路径，包括 6,663 份 Rust 文件。由文件字节、执行位和符号链接目标重算 1,208 个目录的 Git 标识，所得根为 `988eb1a313a13eaaa1aa07795ce6cccf3aa414ae`，与 API 固定子树一致。原归档传输中断时已取得包含这个完整目录的前段，扫描在读完该目录后结束，未以不完整的全仓传输证明全仓覆盖。无需解包，不跟随链接，不执行目录内源码。
- 较 [原测试提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs)，两版目录各有 166 个直接条目，只有 hepta-bellman-operator 改变。重建两端 [Git 目录](ROOTS.json) 后定位到一个修改的 lib.rs 和新增的 moment_ndu.rs、moment_ndu_tests.rs、moment_ndu_probe.rs。旧测试所用 neuron、intelligence、agentd、worker host、learning-artifacts、types 和 Cargo.lock 身份都保持不变。若一项测试使用到了改变的 Bellman 依赖，必须明确采纳哪一版，不能沿用旧成绩作为新编译证明。
- 这份审查评估的是源代码可达性线索。没有安装 provider、生成用户授权或发起外部执行。

复核先运行 `sha256sum -c SHA256SUMS` 与 `python -I -B verify.py`。再取 [固定公开源码归档](https://codeload.github.com/TrillionniumFoundation/hepta-private-ci/tar.gz/f8348ee430fcb6ec201c673b10bda82125c4d060)，执行 `python -I -B scan.py "$SNAPSHOT" | cmp - CALLS.json`。扫描只取固定 Rust 子树，任一文件标识或文件模式变化均使根不一致。Git 身份核对不能代替生产执行证明。
