# Numeric head integration — 固定 donor 的最小数值闭包

会话日期：2026-12-30。此目录记录一次已完成本地写入、尚待独占 build owner 编译验收的机械移植。数值闭包来自 `CELL_UPDATE_ADAPTER_AUDIT.md` §3；没有新建 CellUpdate owner，也没有宣称 E3 或生产学习闭环已闭合。

## 1. 固定身份与实际写入

- 基线：`76c27c9f4eaaef35b37c26a02ce45646fe375446`。
- donor：`0cc431a7592f3a6c322dce02d26cbe3b7a8ff785`。
- 5 个新增生产文件和 5 个新增原配测试文件，均直接取固定 donor 的原始 bytes；创建前确认不存在。
- 4 个既有生产文件只应用已经逐段审阅的 donor diff；另有 1 个既有测试文件应用原配 digest 回归及 pretty_assertions 导入。没有以 donor 整文件覆盖既有文件。
- 这 5 个既有文件在写入前逐字节等于上述基线。应用小增量后，全部 15 个目标文件恰好也与 donor 逐字节相同；这是核对结果，不是整仓同步策略。
- 175 个范围外的现有文件前后 SHA-256 相同，覆盖两个 crate 其余已跟踪 src 文件、两个 Cargo.toml、两个 BUILD.bazel 与原 Cargo.lock。完整清单在 manifest 与 BEFORE.json。

`NUMERIC_HEAD_INTEGRATION.json` 对每个目标记录实际 before 是否存在、before bytes/SHA、base blob、donor blob、after bytes/SHA、donor 是否完全相同及 diff hunk 范围。新文件的 base_blob 为 null。`HOOKS.patch` 只包含五个既有文件的小增量；`SOURCE.patch` 则包含完整十五路径改动。

## 2. 闭包与接入边界

| 所属模块 | 移植内容 | 具体作用 |
|---|---|---|
| hepta-neuron | cell_head_codec.rs | 从调用方给定 digest pin 严格读回现有 head 编码；在分配 ID/参数向量前检查结构、长度、形状及完整 extent。pin 是内容身份，不是授权。 |
| hepta-neuron | cell_head_analysis.rs | 在现有合法 Q24 feature box 内求各语义行值域、成对差界和不确定度/abstention gap 边界；不把 box 中每个点都称为 encoder 实际可达。 |
| hepta-intelligence | cell_head_candidate.rs | 对明确 typed address 应用原 ParameterDeltaV2；拒绝重复 ID、地址别名、非精确 Q32→Q24 增量及错误 generation；生成真实 head 参数 bytes。 |
| hepta-intelligence | cell_head_coordinate.rs | 用原训练行重建 Gram/RHS，求一个 Action weight/bias 坐标的有界整数步；再 materialize、decode、analyze。 |
| hepta-intelligence | cell_head_coordinate_evaluation.rs | 使用原有实际 head.evaluate 和两份分别绑定 base/candidate generation 的 encoder batch，验证原冻结数值行上的 trunc0 loss。此接口不会生成或重标 batch。 |

四处生产接入为：`cell_head.rs` 提取与原 digest 完全相同的 encode_head、增加 canonical_bytes、扩大内部 Q24 scale 常量可见性；`shared_encoder.rs` 仅将 feature cap 改为 pub(crate)；两个 `lib.rs` 增加私有 module 和明确的 public re-export。所有原接口仍在。

这是一个数值能力依赖闭包。codec/analysis 归原 neuron owner；候选与坐标求解归原 intelligence owner；依赖继续使用既有 neuron/plasticity/types。两个 Cargo.toml 与 Cargo.lock 相对 donor、本地基线均无须改变。Bazel 的既有 src/**/*.rs 和 tests/*.rs glob 已覆盖新文件；没有增加 include_bytes/include_str 或 compile-time data。

## 3. 受保护的现有能力

本次不移植 donor 的 population 文件；当前 `CellPopulationRunV1::propose_update` 入口仍保留在 `codex-rs/hepta-neuron/src/cell_population.rs`。cell_split、cell_split_typed、genesis、parent/owner/journal fence、cell_update、typed journal、population staged 与它们的原测试均列入前后身份核对。其余 main 新 Q61 相关实现也没有被 donor checkout 或整树替换覆盖。

实际 byte identity 对应此次写入前后这一时点；后续其他 agent 的独立阶段应按自己的 manifest 记录。没有修改 Agentd、infer-worker-host、模型 pin、学习协调器、示例、Cargo 依赖或 CI 门限，也没有提交或推送。

## 4. 验证状态与构建交接

本 agent 只进行了静态来源/范围验证：全部 15 文件等于固定 donor；所有 175 个保护文件不变；现有五文件 git diff --check 通过；完整 SOURCE.patch 对当前源码 reverse apply --check 通过。没有运行 Cargo、Rustfmt、Rust 单元测试或模型实验。静态检查不构成编译通过声明。

根 AGENTS.md 要求 just fmt、受影响 crate 的 just test，以及较大 Rust 变更的 scoped just fix。本轮根代理已明确指定 `/root/cell_implementation` 为唯一 build owner，因此这些命令统一由它在既定 ROG 工作区完成，不在本地并发开启第二条 Cargo/Rustfmt 路径。无目标子目录额外 AGENTS.md；没有重复创建指导文件。机械 port 超过普通新逻辑的行数建议，但新算法内容没有改写，五个生产文件各自小于 500 行；精确 donor 及完整补丁使这一最小依赖闭包可以逐文件审阅。

交接包 `numeric_head_sources.tar.gz` 仅含 15 个 repo-relative 源码/测试文件，不含其他阶段的文件。先比对目标工作区的实际 before SHA/不存在，再安装这些路径。沿用 phase2 → phase3 → phase4 的同一原 workspace、原 Cargo.lock 和既定 target/cache；不要新建缩小 workspace 或改 manifest 以制造通过。具体 30 个新增原测试函数及验收对象见 TEST_ACCEPTANCE.md / ORIGINAL_TESTS.json。

如 build owner 的 fmt/fix 产生任何源码变化，必须保留实测差异并重新记录最终 SHA、与 donor 的关系、最终打包身份；不能继续将本 manifest 的冻结 bytes 冒充变更后的源码。

## 5. 这个移植能够与不能说明什么

闭合的是“提供的数值训练行 → 有界单坐标 proposal → 真实下一代 head bytes → 现有 head 执行下的原行 loss”所需的库层数值接口。其运行结果仍以实际测试日志为准。

这里没有 CellUpdatePortV1 的生产实现。冻结训练行尚须由原 ledger/宿主材料建立真实目标语义；ParameterDelta 的 evidence pin 和 typed address 并不认证参数映射、credit 或 mutation policy。HeadTrainingRow 的全 action targets 不能由只观察到一个 action 的 terminal 回报随意补零。训练 profile 的 feature_width 上限 64，与合法 head 的 4096 上限不同；coordinate 只求 Action weight/bias，未把 Value/Uncertainty 训练能力伪装为已完成。prior digest 也不表示已经加入数值正则项。

Surrogate 改善只触发 proposal；实际 trunc0 loss 要求对原 rows 使用真实、分别 generation-bound 的两份 batches。原行 loss 改善不等于 held-out 任务改进。NoSignal、NoChange、SurrogateNotImproved 不制造 successor。head digest 绑定 head bytes，不能代替整 runtime bundle digest。实际宿主 artifact 发布、currentness、adoption、bundle composition/lineage、独立评估与实测时间/内存成本仍需原 owner 接好。本次没有为这些缺失项填写虚构 target、credit、cost 或成功记录。

## 6. 可追溯材料

全部源码依据均为上述两个固定 Git 对象及本地 before/after bytes；未使用浮动远端分支作 donor。`SOURCE.patch`、`HOOKS.patch`、`BEFORE.json`、`ORIGINAL_TESTS.json` 与源包的精确长度/SHA 均在 NUMERIC_HEAD_INTEGRATION.json。manifest 不是测试结果，也不应与 phase2/3 的测试通过记录互相替代。
