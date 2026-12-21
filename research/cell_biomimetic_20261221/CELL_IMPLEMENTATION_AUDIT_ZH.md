# 七类分化细胞实现与训练证据审计

审计日期：2026-12-21。固定对象：main `7e6060e2290d126527565933ba74a50836990ed0`；最新 seven-cell-numerics 研究分支 `feee57e21565ac71db95f61cb86b10a2c55580fc`；独立 memory qualification 分支 `6d0f4e4852580f7a810ceea49a64a1a5ef25b6ec`。下文区分已集成实现、研究代码、已有运行记录与本轮新执行测试。

## 1. 核心判断

七个族名已经能组成可运行的 population，当前核心持续学习实验真正训练的是 MEM 与 PRED 两个模块。PERC、CTRL、VERIFY、ACT、LEARN 的现有实现足以验证接口、路由、恢复及受限训练流程，不能据此宣称七类细胞已经具备对应的完整认知能力。[七族定义][population]；[实际学习组件][joint]

项目已有真实底座：共享特征、独立参数、版本绑定、候选更新、持久日志、冷恢复和受控 source/model owner。研究分支还实现了真正的 Rust 参数拟合，不能因 main 中缺少 learner caller 就误判整个项目只有接口。高度异构 kernel 的生产接线、独立持续评估、跨模块净收益及采用后的复验仍须分别闭合。[主线执行][cell]；[研究 learner][head-update]；[Agentd training][agentd-training]

## 2. 三种分类不能混同

|分类|真实内容|代码依据|
|---|---|---|
|研究七族|PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN|`scripts/hepta_cells/population.py:12`|
|CellRoleV1|十一种：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication|`codex-rs/hepta-types/src/cell_role.rs:26–38`|
|HNMF 七种 population|Sensory Trace、Episodic Binding、Semantic Concept、Procedural Skill、Predictive World、Utility/Salience、Meta-Memory|`docs/hnmf/TECHNICAL.md:174` 起|

本轮 main 搜索 `CellRoleV1 / CellDefinitionV2 / CellStepReceiptV1`，97 个匹配落在 hepta-types 的 14 个文件，未发现运行时消费者。因此 role 类型主要是契约描述；HNMF 七类是记忆组织方案，也不等于七族 agent 组件。[role 类型][roles]；[HNMF 定义][hnmf]

建议保持七族作为职责分组，允许同族采用不同 kernel、一个实例拥有多种已验证 role。配置显式绑定 lineage、capability、kernel、feature/state schema、训练规则及预算，避免从名称自动推导能力。

另一个容易混淆的“五项”是通用 Cell 协议：`prepare_cell_step / infer_cell / decide_cell / commit_cell_step / propose_cell_update`。这是一次执行及候选更新的五个 API，不是五类细胞，也不证明七族都已经有对应 learner。`docs/learning/NEURAL_BIOMIMICRY_SPEC.md:440–447` 仍把这些名称写成“尚未导出的实现目标”，该句已经落后于实际源码。审计以导出符号和真实调用链为准，文档陈旧不能抹掉已有实现，API 存在也不能替代七族能力证据。[通用协议文档][neural-spec]；[真实执行][cell]

## 3. 七族成熟度矩阵

|族|当前真实计算|已见学习及执行证据|主要缺口|
|---|---|---|---|
|PERC|shared semantic head；closure 中为二维 identity affine；公共 stem 提供有界特征投影和 missing mask。|共享特征、维度和身份验证、数值与恢复测试；当前实验未学习通用感知表示。|接真实多模态 encoder；固定可用时间、缺失语义与 feature ABI。|
|MEM|semantic head、精确 key retriever；另有 Rust HMCELL3 Q12 两层 hard-tanh 模型。|联合实验真实训练 head；独立 native 分支有整数推理与 owner next-use 历史记录。|从关联分类扩展到 episodic/semantic 检索、干扰和巩固；float64 affine 与 HMCELL3 不同，不能称为直接无损迁移。|
|PRED|GRU、diagonal SSM、HIA rot2 backward-Euler 与参数化变体；事件时间、隐藏状态及 checkpoint。|联合实验真实 BPTT/Adam；参数化 native profile 有独立限制。|多尺度延迟与非平稳任务；校准、成本、量化误差和真实 kernel adoption。|
|CTRL|closure 为 MEM/PRED logit margin 的固定 dot 合成；联合实验是 frozen NumericAlgorithm。|决策与约束链可执行；当前七族实验没有学得控制策略。|显式目标和代价；训练有界策略或模型预测控制，测约束满足和净收益。|
|VERIFY|RuleVerifier：required/equal/member/range 有界规则。|验证参数、范围、失败和恢复；不是通用学得反思系统。|另建置信/分布外检测，独立测校准、漏报与覆盖范围；保留可审计硬规则。|
|ACT|ToolCell 调用 host 注入 invoke/readback；closure 写本地 ledger。|readback 不重复 invoke；结果显式 `external_effects: 0`。|真实有权限的执行 owner、目标完成率和可恢复性；工具包装不等于程序技能。|
|LEARN|closure 仅触发 MEM/PRED 训练；研究 Rust 有 dense/diagonal learner、source-set training、durable scalar-credit。|真实参数变更与持久恢复；A4 保留实际 credit 调用和候选 bytes。|独立评价与实际采用；学习规则自身成为可比较候选；更多调度和日志不等于递归改进。|

代码定位：`population.py:68–107,163–187`；`population_closure.py:335–390,427–453`；`joint_continual_support.py:227–293`；`deterministic.py`。[族与内核][population]；[closure][closure]；[联合实验][joint]；[确定性组件][deterministic]

## 4. 公共干细胞与架构适配

公共细胞机制具有 identity、scope、immutable definition、共享 encoding、私有 checkpoint、候选与 policy、owner CAS、journal 和恢复。`prepare_cell_step` 检查 scope、时间、source frontier、候选及预算；`decide_cell` 复用真实 sparse kernel 和 calibration。`CellPopulationRunV1` 使用完整 host-selected 定义表和版本向量，旧 run 冷恢复必须保留原表；它不自行选择或推广参数，不执行外部 effects，也不自动激活 ordinary Agentd。[Cell 调用链][cell]；[Population owner][cell-population]

适合称为干细胞的是有界、可恢复、可替换计算核的执行契约：共同 feature ABI、私有状态、合法动作、可观测输出、可训练参数掩码及来源。无需让每类细胞复制大模型，也无需强制所有细胞使用同一更新方程。

主线仍有具体绑定：`CellDefinitionV1.native: SparseConfig`，encoding request 与 owner snapshot 使用 `SparseCheckpoint`，journal codec、proposal 和恢复也依赖它（`cell_types.rs:50–55,80,107,228`）。增加 enum 尚不能得到异构运行时；应先用一个第二 kernel 完成 state codec、feature、step、预算、commit、readback、冷恢复的完整竖切，再抽象通用接口。[具体类型][cell-types]

多模态 stem 是 Q24 affine 投影加 missing mask，输入已经是数值特征，不是原始语言/视觉/音频 encoder。HMCELL3 能真实执行整数预测，但 temporal prediction 通道明确为零，不能同时算作预测世界模型。[stem][stem]；[memory_model][memory]

## 5. 研究分支真实进度及局限

### 5.1 有界 profile 与两个真实可塑模块

`PopulationPlan` 要求 immutable tuple、7–128 个实例、覆盖七族；`max_plastic_cells` 默认 2、上限 3。shared_semantic 面向 PERC/MEM/VERIFY；stateful_temporal 面向 PRED/CTRL/ACT；deterministic 包装可用于全部族。native 固定 rot2 profile 只允许 frozen，参数化 HIA profile 有 PRED 专属限制。这是研究 profile，不是动态生成新细胞、任意拓扑及无限可塑性的通用运行时。[population][population]

`StudyOwner` 为七族先安装 frozen `NumericAlgorithm("dot")`，然后仅替换 MEM/PRED。它证明双模块持续学习能遵守 population 契约；其余五个占位组件不构成五种已学能力。[联合组件初始化][joint]

### 5.2 Rust 已经有真实更新和持久学习事实

`CellHeadUpdateLearnerV1` 调用 dense-head ridge fitting；`CellReadoutLearnerV1` 实现 parent-regularized diagonal readout 更新；两者实际实现 `CellUpdatePortV1`。`train_agentd_cell_observations_v1` 连接当前观测、冻结 learner、source-set、权限与训练日志。这比 main 中只见 trait 或测试实现更进一步。[dense learner][head-update]；[diagonal learner][readout]；[Agentd 入口][agentd-training]

temporal research crate 已有 `FrozenScalarCreditMaterialV1`、真实 source admission、单坐标 scalar-credit、原始 `ScalarCreditCompletionV1` 和 durable journal。冷 open/readback 不返回 permit。Completed 验证 request、代际、唯一参数差值、payload、预算及 DENY_ALL；无更新和错误保持原结果。[durable journal][durable]；[Completed 验证][completion]

可小步闭合的 A5a 是从真实 journal.readback 的 Completed 读取 HEPTACH1，严格解码后转成 `CellHeadArtifactV1` canonical native JSON，保留两种 payload digest 与共同 semantic digest，并绑定材料里的真实 source baseline、评价输入和指标。转换不重新训练、不伪造 ridge fit、不修改原 Completed，也不自动 publication/adoption。

### 5.3 已有实验尚未超过普通基线

formal-v2 保存 24 cases / 8 seeds。new-task NLL：zero-Jacobi 约 0.695029，regularized-Jacobi 约 0.646860，regularized-sequential 约 0.646864，ordinary26 约 0.599521，uniform 约 0.693147。正则化相对零锚改善，但八个 seed 均落后 ordinary26。记录的 training dense MAC 为 5,790,411,072；native calls/adoptions 均为 0；backend 为 local CPU / NumPy 2.3.5。[历史原始摘要][formal]

这些是已有记录，不是本轮新确认窗口。可声称改善了特定弱基线，尚不能声称超越普通训练、获得系统净收益或证明 RSI。下一轮应解释 ordinary26 优势，做同预算、同可用时序的消融和 fresh confirmation，并计入验证、通信、恢复和采用成本。

## 6. 本轮重新执行的验证

从 `feee57e` 精确提取 scripts/hepta_cells、scripts/hepta_pred1，在独立临时副本运行：

```bash
PYTHONPATH=/workspace/scratch/82501886f443/cell-audit-inspection/scripts \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
python3 -B -m unittest \
  hepta_cells.test_semantic_numerics \
  hepta_cells.test_temporal_numerics \
  hepta_cells.test_population_session \
  hepta_cells.test_population_request \
  hepta_cells.test_population_timed
```

**31 tests PASS**；unittest 5.371 秒，进程 wall time 5.689 秒；Python 3.12.16、NumPy 2.3.5。核实范围为既有 semantic/temporal 数值与 population 请求、会话、时间语义，未构建 native HIA 或运行生产 Agentd。原始证据：本轮 workspace `cell-audit-inspection/audit-targeted-tests.log`、`audit-targeted-tests.json`。

memory qualification 分支的 native/cold 数字是历史证据，本轮未重跑；其 `memory-cell-qualification` 默认关闭，原生整数模型和 ordinary Agentd 接线需要分别验收。[native qualification][native-memory]

## 7. 下一步验收顺序

|顺序|闭合对象|验收要求|
|---|---|---|
|P0|Completed→native head 的只读 handoff|双 payload digest、同 semantic digest、来源/attempt、baseline/输入/metric、冷读字节不变、实际整数 evaluate parity。|
|P0|落后 ordinary26 的效果问题|同预算 fresh confirmation，保留全部 seed/失败；消除 regression 或放弃较弱方法。|
|P1|第二内核完整 owner 接入|定义、state schema、feature ABI、step、commit、冷恢复、迁移或拒绝策略。|
|P1|七族与真实 capability 映射|每个运行实例绑定具体 kernel 与被测能力；不以字符串代替能力。|
|P1|独立评价到实际采用|真实 data owner、选择规则、候选来源、adoption 后 next-use 与回滚；描述性测量不能自动变许可。|
|P2|增加可塑族|先完成 MEM/PRED/CTRL 消融，再扩展 PERC/VERIFY/ACT/LEARN；复用共同证据格式。|

重构应围绕上述实际缺口逐段进行，保留 owner、来源、预算和恢复底座。新增能力需要在同一证据链中被训练、评估、采用及复验。只有系统持续产生更好的改进方法，并在独立任务和全部成本口径下重复获得净提升，才开始接近可检验的递归自改进主张。

[roles]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-types/src/cell_role.rs
[hnmf]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/docs/hnmf/TECHNICAL.md
[cell]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell.rs
[cell-types]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_types.rs
[cell-population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_population.rs
[population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/scripts/hepta_cells/population.py
[joint]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/scripts/hepta_cells/joint_continual_support.py
[closure]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/scripts/hepta_cells/population_closure.py
[deterministic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/scripts/hepta_cells/deterministic.py
[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/multimodal_stem.rs
[memory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/memory_model.rs
[head-update]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_head_update.rs
[readout]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_readout_learner.rs
[agentd-training]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-agentd/src/cell_learning_training.rs
[durable]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/training.rs
[completion]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/completion.rs
[formal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/audit_20261220/FORMAL_V2_EXECUTION_SUMMARY.json
[native-memory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d0f4e4852580f7a810ceea49a64a1a5ef25b6ec/research/seven_cell_audit_20261219/NATIVE_CORE_QUALIFICATION.md
[neural-spec]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/docs/learning/NEURAL_BIOMIMICRY_SPEC.md
