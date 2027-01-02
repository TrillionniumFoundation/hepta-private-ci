# PRED 生产适配器结构合同修复：R1 原 crate 与实际资格执行器对照

日期：2027-01-02。固定受测主干：`79e7114083ea185227c98df70ecda2505b87f0f9`。

## 结论与资格

本次关闭一个真实的 PRED 适配器边界缺陷：公开可修改的 `WorldModelPredictionV1` 即使违反原生产者保证的结构合同，原 `PredictorAdapterV1`、`LearnedRoleRuntimeInputV1` 和现有 `AdapterRoleQualificationExecutorV1` 仍会接受它并生成 Accepted 回执。

修复后，原 `codex-hepta-cell-roles` 整个 crate 的 28 个测试全部通过；同一实际资格执行器保留真实生产者正例，并拒绝全部 7 个字段篡改反例。该结论来自原 Rust 工作区和依赖构建，不是 Python 替代模型。

资格仅为 **HeptaRuntime ai395 / Rust default feature / 原生产角色适配及资格执行器边界**。本次没有运行 HIA feature，没有执行 durable state owner 持久化提交，没有业务收益测量。B4 总门仍然开放。

## 已查明的真实调用链

| 接点 | 实际实现及审计身份 | 本次结论 |
| --- | --- | --- |
| 样本拟合和预测 | `codex-rs/hepta-bellman-operator/src/world_model.rs`，blob `d7408de83d8405345cf87bbae72691c55d4fcf98`；`fit_transition_model` → `predict_transition` | 用 3 个真实类型样本调用原生产函数；产生分支 count 为 1、2，Q32 概率为 1431655765、2863311531 |
| PRED 角色接收 | `codex-rs/hepta-cell-roles/src/predictor.rs`，原 blob `df257201f145f07986856dd19755943c61a12c60` | 原边界检查 digest、authority、ID，但遗漏下述生产者结构不变量 |
| 状态回执桥 | `codex-rs/hepta-cell-roles/src/learned_runtime.rs`，blob `fdb5566306e295d8de136cf8ec95b367dadc565e` | 实际调用适配器，并把明确标示为 fixture 的调用者状态字节绑定到回执 |
| 资格执行器 | `codex-rs/hepta-learning-artifacts/src/qualification_executor.rs`，blob `3aa2779cf25ec90c3554eade377b46081098a935` | 原生产 rlib 的公开 `AdapterRoleQualificationExecutorV1::execute_step` 被真实调用；没有复制该实现 |
| 持久化 owner | `codex-rs/hepta-learning-artifacts/src/qualification_owner.rs`，blob `10f66b5b00a5716ac4763c8fd6ac9ac0cb398dfd` | 原 owner 在执行器之后校验回执并提交状态；本次未执行该 durable commit，因此 owner writes = 0 |

原 `predict_transition` 保证 synthetic 标记为真，mean outcome 在 Q32 的 [-1,1] 域，分支 count 为正，next-state ID 唯一，以及 Q32 概率质量精确等于 2^32。现有私有 `validate_prediction_model` 验证完整训练模型，不能直接用于公开、可被修改的预测对象。因此修复在原适配器边界复核这些结构不变量，并沿既有错误返回路径传播。

## 修改范围与冻结源码

准确分类为 **2 个生产文件、1 个原 crate 测试文件、1 个独立 Rust 资格程序**；另附复现驱动。没有新增 Cargo 依赖或修改锁文件、工具链 pin、HIA 分支。

| 路径 | 类型 | 前像 blob | 最终 R1 blob |
| --- | --- | --- | --- |
| `codex-rs/hepta-cell-roles/src/adapter_context.rs` | 生产错误类型 | `77cee975043dac8da191b7a5c781b5a336b2c7c8` | `7b582fca3d6940a3e21ac6d0b341828e76c16118` |
| `codex-rs/hepta-cell-roles/src/predictor.rs` | 生产适配器 | `df257201f145f07986856dd19755943c61a12c60` | `8e00745473b21e1a9a581631aa16c0aeee63407d` |
| `codex-rs/hepta-cell-roles/src/predictor_tests.rs` | 原 crate 回归测试 | ABSENT | `d7ffe261492a0c397e62a8b3f3898a90fc2b5f48` |
| `tools/hcsn/predictor_contract_20270102/qualify_executor.rs` | 原生产执行器资格程序 | ABSENT | `02aea126c7bab16a50f6e7fbafdb75ef46225df2` |
| `tools/hcsn/predictor_contract_20270102/run_regression.py` | 有限资源复现驱动 | ABSENT | `5e30e2ebc575cac451ea52acbd68dd32a836de5e` |

生产补丁新增 `InvalidPrediction(&'static str)`；复用既有 `FixedQ32::ONE` 和 `ProbabilityQ32::ONE`，对概率质量做 checked integer sum，对 next-state 用标准库集合去重，并将 branch 数量转换溢出改为显式拒绝。后者属于代码合同防护，没有声称对无法构造的巨大集合做过动态覆盖。

## 原环境和受测身份

从原环境只读取得源码和依赖材料，复制到本任务独立工作区与独立 Cargo 缓存；没有复用原编译 target。固定的 codex-rs、HIA、scripts 与根合同文件合计 **16,473 个工程输入**。按固定 Git tree 身份对齐后，R1 每次运行保存 source before/after，并验证受测输入未在运行期间改变。基线仅在原 predictor 末尾接入同一个 sibling 测试模块，未加入生产修复。

完整工程清单 JSON 的 SHA256 为 `9105a0e15a5a671cf7d37ae9847c8f1d97eeeddae36b639ad08a07c461b889c2`；对应保留的 zlib 文件为 595,799 字节，SHA256 `513ea8e8afd22501fff464913ef8dad33a115908873aa0764b9226151941c076`。

工具版本原始 stdout 已保留：

- rustc 1.96.0，commit `ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`，x86_64-unknown-linux-gnu，LLVM 22.1.2。
- cargo 1.96.0，`30a34c682`。
- cargo-nextest 0.9.151，commit `6b3f994577a98874a2e0ea5bef77fbbab3434044`。
- just 1.58.0。

按仓库 AGENTS 使用 `just fmt`、`just test`；全离线、locked、自动重试 0。各子进程实际设置 CPU 600 秒、地址空间 6 GiB、单文件输出 512 MiB；外层任务 wall 900 秒、CPU quota 200%、MemoryMax 8 GiB。这里的资源上限和验证耗时不构成性能收益结论。

## 三个独立运行及失败保留

| 身份 | 原始科学结果 | 实际资格执行器结果 |
| --- | --- | --- |
| Baseline R0 | 编译失败；`just test` exit 101；0 测试执行 | 未运行 |
| Baseline R1 | 原生产前像；8 个新回归：1 pass、7 fail、0 skip；测试命令 exit 100 | 原生产输出正例 Accepted；7 种非法预测全部 Accepted；二次消费被拒绝 |
| Patched R1 | 修复后原 crate 整体：28 pass、0 fail、0 skip；测试命令 exit 0 | 同一原生产输出正例 Accepted；7 种非法预测全部拒绝；二次消费被拒绝 |

Baseline R0 的 sibling 测试通过 `super::*` 间接使用只在修复后 predictor 中出现的两个类型 import，导致在原前像编译时出现 9 个 E0433。R1 仅对测试添加显式 `FixedQ32`、`ProbabilityQ32` imports，两份生产源、资格程序及 8 项测试的语义未变。旧测试 blob `3710271c26a85b458f3f28bf7341761725efd0d4`、原 stderr、失败 RESULT 均保留。R0 不计入测试通过数。

Baseline R1 的驱动终态 succeeded/exit 0 表示“按预期成功复现缺陷”，不表示被测测试通过。7 个原始失败在 JUnit 和原 stderr 中保留，没有被后继成功覆盖。

| 运行 | HeptaRuntime job ID | 请求 digest |
| --- | --- | --- |
| Baseline R0 | `1a2d698ac66-2493-1ffc` | `1101dd0cd590d2d6ddab61b21fa203bd9518f7c9bae296f49443f918f51184d3` |
| Baseline R1 | `1a2d69bd2f0-2493-2034` | `d1494c2988872139f5cdbbc5f94854d3f884ab85aa45622562af92fae1c60f23` |
| Patched R1 | `1a2d69dfd91-2493-205b` | `b57b6488bd79937774362752546bc78eb7dc5f595b92d6542ebf6d5cf7e92cbd` |

7 个反例为 synthetic_marker、outcome_above_domain、outcome_below_domain、zero_count、duplicate_next_state、missing_probability_mass、excess_probability_mass。每个都从同一个原生产者合法结果克隆并改变指定字段；测试与实际执行器程序使用相同反例集合。

基线与修复后独立执行器均来自本次原依赖构建。二进制分别为 SHA256 `4250f4dff9ffb8f8ce96a625314f0946dea50a177143309008c86211a67d46bb`、`0e08fdaf94114471c368baff7d5eed62637e098cd34c4340b8805fce480c9803`。每个链接 rlib 的身份在 PUBLIC_RESULT 和原 RESULT 中逐一记录，不能把两套不同构建的身份合并成一个。

## 原件、公开派生结果和复现输入

[EVIDENCE_MANIFEST.json](EVIDENCE_MANIFEST.json) 是原件逐文件清单，记录 86 个源码、驱动、环境及原始 stdout/stderr/JUnit/RESULT/source-before/source-after 文件的字节数与哈希。[PUBLIC_RESULT.json](PUBLIC_RESULT.json) 是显式标注的公开派生结果，省略主机本地 argv 路径；保留每一测试名、命令退出码、日志哈希、执行器及 rlib 身份。原始 argv 和完整日志仍保存在私有原件包，未用派生结果替换原件。

原件包 `HCSN_PREDICTOR_CONTRACT_R1_ORIGINALS.remote.zip`：979,181 字节，SHA256 `0474a33e7f822cb5f371f8c17f0f466c48f041dbe9b0b8a15e54494cac7e7739`。内置清单 SHA256 `dd800a2b34104e3341e671bb2be73cf10af57ed8c3626634095193c4fe17ec97`。它包含 R0、R1 全部原日志与冻结输入，但明确不包含编译器缓存、完整 target、约 51 MB 的执行器二进制或旧 Current134 私有 JUnit；二进制和 rlib 的原始哈希保留，不能宣称完整二进制托管。

复现驱动要求调用者准备独立、按固定清单验证过的原工作区和原依赖缓存，及归档中的 PAYLOAD、FORMATTED_PATCH、FIXED_ENGINEERING_TREE。按独立运行标签执行 prepare、baseline、patched，各阶段写入自己的 evidence 目录；驱动拒绝覆盖未知旧 JUnit。R1 的 imports 修正以最终测试 blob 为准。不得将旧 R0 格式化输入当成 R1。

## 尚未闭合的边界

1. 本次只验证结构合同；没有核验公开 count 与每个 branch probability 是否匹配原生产者的定点归一化公式，也不认证训练集、evidence 来源或重新计算 estimate digest。总概率为 1 并不足以证明分支概率正确。
2. 执行器测试的 successor state 是明确命名的 fixture；不代表 PCT1 观测已进入真正业务 owner，也没有触发持久化、journal 或下游 Agentd 决策收益。
3. 当前 PCT1/Beta 数值 readout 与 Agentd 的离散 belief-state/head 接口属于不同状态合同；本次没有新造 owner 或接入权限框架，B4 的实际观测到持续业务状态消费仍需独立集成证据。
4. 当前固定 HIA lock/helper 要求 193 模块；找到的旧 native192 包只有 192 模块且锁/构建帮助源码身份不匹配。本次没有使用它声称 HIA-native 验证。后继 HIA 资格必须按当前固定工具链独立构建和运行。
5. 本次不能证明全仓全绿、原 B6 所有历史门合并通过、FBSDE 重构必要性、生产能力提升或业务收益。已关闭的是一个有前像失败、后像通过和实际执行器对照的窄工程缺陷。
