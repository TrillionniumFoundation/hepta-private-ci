# B36 原门与普通回归计划（未执行）

## 已知原约束

根 AGENTS.md 固定 blob faa57cc0db48123e1011f1eb47692cd3bbbcfc3a，22,519 B，SHA256 c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480，完整正文随 CONTEXT/AGENTS.md 保留。固定全树 metadata 未显示两目标 tools 路径的更深 AGENTS。

- 原第 64 行要求完成代码改动后在 codex-rs 使用 just fmt。
- 原第 66–68 行要求 Rust tests 用 just test、先受影响项目的原测试门，不直接 cargo test；不要为常规本地运行擅自扩成 --all-features。
- 原第 37 行起要求若更改 Cargo.toml/Cargo.lock 则在 repo root 执行 just bazel-lock-update 并保留相应锁文件。当前 postimages 没有依赖改动，此步骤的触发条件尚未发生。
- 原第 312 行说明 Python 不引入 __future__；本次没有新增 Python 项目代码。

本 agent 不负责启动上述门，也未请求跳过、放宽 deadline 或修改旧失败。ROOT 原有授权和统一调度继续适用。

## 实际构建绑定仍需完成

targets 是 tools/hcsn 下的独立研究 Rust 源。该两子目录固定清单没有 Cargo.toml；当前完整阅读范围没有包含其外部 research build driver。故不能在文档填一个不存在的 just test -p 包名，或把 standalone 源的 metadata 校验当编译。ROOT 应先核实际 driver/BUILD/just 路径，保留原菜单和源 identity，再运行原门。

本包仅提供：
1. 两个 exact preimage（50 原源清单已有）和 postimage。
2. 可逐 hunk 应用的 MINIMAL_FIX.patch。
3. PATCH_IDENTITIES 的完整 bytes/SHA/Git。
4. 完整消费者范围和普通回归要求。

## 必须观察的正常功能

F36-01：原有效概率与传播/观测回归不变，返回错误分类不变；新增“返回成功时聚合质量必须有限”的检查。原 MASS_TOLERANCE、tail/work 预算、checkpoint 及 ABI 不动。

F36-02：原合法 WORLD/QUERY 小 tape 的输出保持；普通空白记录走既有 Result 错误；空文件与 create_new 语义保持。原输出已经写出的前缀不回滚、不抹除。无需网络、恶意输入、外部目标或故障攻击流程。

## 验收状态

静态 delta/byte reconstruction 是元数据验证，编译/测试/模型执行全部为未执行。只有 ROOT 的正常原门终态与完整产物才可关闭实际运行 blocker。若原 driver 尚未核实，状态保留“静态提案已完成，构建绑定与原回归待执行”。
