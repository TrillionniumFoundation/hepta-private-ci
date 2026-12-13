# Hepta 细胞架构与执行证据

2026 年 12 月 13 日，纽约时间。源代码审计基准为 [main 98a3f57](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/98a3f57d140d50f3c5d6f75b666c196f5c54443a) 和 [R10 15bcef4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15bcef428334d8af90779463bf1aab84e7480193)。本文将仓库内既有实验、本轮原生复算及待验收设计分别标明。

## 一、设计决策

**保留 DecisionCell，把分化做成有条件的参数和状态分工。** 主线明确把 Cell 定义成有状态、可学习的逻辑决策单元。外层器官维护稳定接口，Circuit 决定传播和控制顺序，Run 是一次实际执行记录。一个模型可支撑多个 Cell，一次请求也能只激活其中几个。已有的状态所有权、撤回、迁移和效果对账适合这个方向。最需要改的地方是让上一节点的输出实际改变下一节点的合法选择，并能从独立结果追踪到下一次学习。

| 数字 | 仓库中的具体含义 | 工程用途 |
|---|---|---|
| 40 个模块、24 个器官 | [全局计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/docs/STATUS.md#L1-L45) 与 [CNS 约定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/docs/cns/TECHNICAL.md#L8-L47) | 模块承担协议和实现责任，器官划定功能及寿命边界 |
| 52 个 Rust 包 | 49 个 `codex-rs/hepta-*` 和 3 个 `codex-rs/ext/hepta-*` 的直接子包 | 编译和依赖边界 |
| 七类功能 | [CellFunctionalRoleV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e4a593c4b13b1c6a2b5e4f39d310e6a688129ca/codex-rs/hepta-neuron/src/cell_roles.rs#L11-L48) | 对学习任务分类，同一类可有多个能力契约 |
| 七个标准服务端口 | [CanonicalOwnerPortsV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-intelligence/src/canonical.rs#L360-L396) | 目标、效用、神经信号、提示、直觉、上下文和评估的调用顺序 |
| 七步分裂 | [CellSplitStepV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/cell_split_owner.rs#L165-L186) | 新版本启用前的顺序检查和交接 |
| 七个 HIA 函数 | [kernel.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/research/cell-r10/hia/kernel.py#L46-L101) | 一条检索任务中的整数运算。本轮能用一个函数等价合并其中三个 |

七类是当前的研究分类。决定第八类是否有必要时，先检查是否出现独立的观测、状态寿命、行为目标或反馈时钟。再把同预算下增加现有单元容量、增加适配器、添新角色和维持原状放入同一次盲测。只有在新任务净效用、旧任务保护、时延和恢复都达标且不可被更简单方案取代时，才引入新的长期维护对象。

## 二、仓库范围与主线依赖

主线与 R9 的 `03d4c780` 根树同为 `dfe7380266d0f13952089dae1e4d29013a06a095`。按完整路径清单统计，12,531 个主线路径中，`codex-rs` 占 10,312 个，`qualification` 689 个，`tools` 489 个，`docs` 244 个。49 个一级 Hepta 包下共有 1,713 条路径，其中 1,434 个 Rust 文件，包括测试和例子。主线无以 `.hia` 或 `.hepta` 结尾的路径，HIA 的本轮对照来自 R10 的独立研究目录。

分支快照的 SHA-256 为 `cbab3c154ff83ba24d8361b9f1239dcd6fc71f90cb2a12ee33e63adda0a5eaa7`，按 Git 远端“对象号、制表符、完整分支引用、换行”的原序列计。共 6,882 个分支头，名称含 hia 的 302 个只计引用。其余 6,580 个对应 6,405 份提交和 6,368 棵根树。以 R10 的 29 个关键路径为检查表，6,569 个同名同提交分支沿用原路径绑定，另 11 个头按 Git 树逐层重新查找，未将旧分支的路径直接算到变化后的头。以下为该时点统计，后续新推送会改变总数。

| 文件 | 含该路径的头 | 不同 Git 文件对象 | 与 Rust 路由同头 |
|---|---:|---:|---:|
| `hepta-neuron/src/cell_roles.rs` | 30 | 1 | 2 |
| `hepta-neuron/src/cell.rs` | 2,562 | 7 | 154 |
| `hepta-intelligence/src/cell_circuit_route.rs` | 166 | 1 | 166 |
| `hepta-memory-retrieval/src/memory_cell.rs` | 630 | 8 | 157 |
| `hepta-agentd/src/cell_split_owner.rs` | 971 | 3 | 166 |
| `scripts/hepta_cells/population.py` | 980 | 3 | 0 |
| `scripts/hepta_cells/improvement_program.py` | 107 | 2 | 0 |
| `scripts/hepta_cells/hia_component.py` | 536 | 3 | 0 |

Rust 路径相对 `codex-rs/`。七类枚举的 30 个头共享 Git 文件对象 `249c3a069d5a5d7ce259fd020a4f85e23c269e26`。主线及 R10 都没有该文件。[操作边管理器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20b7b262be07cee065db8b0a4c89e9c865073757/scripts/hepta_cells/operation_edge_owner.py#L82-L155) 和 [改进程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/94d6ea6f82241a0104d54d6ab2bb3d3e7eaa3ad6/scripts/hepta_cells/improvement_program.py#L66-L170) 分属不同研究提交。后者所在的这条具体路径与 `hia_component.py` 同头计数为零。路径共存只定位可检查的版本，其他路径的等价实现需要单独追踪。特别地，R10 自己的 HIA 入口在 `research/cell-r10/hia/`。

本轮重新读取并按 Git 对象核对全部 52 个 Cargo 清单。用 TOML 的包名和依赖项的 `package` 字段或键名连接，只保留这 52 个包之间的边，另查目标平台表。常规依赖 163 条，开发依赖 30 条。常规子图无环。Agentd 直接引用 29 个包、沿依赖总共可到达 36 个，Intelligence 为 14 和 19，Neuron 为 2 和 2。只统计这 52 个包，未把其他框架的传递边或动态装配当作静态依赖。

**一个直接影响 hia 开发的约束**是 [infer-worker-host 已依赖 Agentd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-infer-worker-host/Cargo.toml#L25-L42)，[Agentd 对前者只作开发依赖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/Cargo.toml#L113-L120)。若将这条开发依赖改成常规依赖会产生一条两节点环。[Neuron 的依赖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/Cargo.toml#L16-L21) 则很窄。适合由宿主实现并注入 [NeuronInferenceControlPort](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/inference_control.rs#L19-L77)，保持 HIA 编译、缓存和平台绑定在工作进程。Rust 继续掌管数据来源、状态、资源、准入和实际效果。先固定 ABI、数值范围、并列规则和编译产物摘要，再为可融合的纯函数生成专用版本。

## 三、哪几条链已经可执行

### 单个 Cell 的状态

[CellDefinitionV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_types.rs#L50-L73) 固定参数包、状态模式、候选、输入、队龄、内存上限。每一步附作用域、操作号、来源前沿、目标、NDU 快照、观测和截止时间。

1. [enter_cell_step](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell.rs#L153-L171) 先查历史。相同已提交操作返回原回执，新操作才准备编码。
2. [infer_cell_with_clock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_inference.rs#L81-L162) 先记录待执行请求，计入宿主等待，检查时钟和截止时间，再联系推理端。输出丢失后按原请求只读查回，失败保持待决。
3. [decide_cell 和 commit_cell_step](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell.rs#L171-L306) 产生动作与状态提案，由唯一所有者比较前驱并提交。[冲突与时间检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_owner.rs#L164-L221) 防止过期提案覆盖新状态。测试覆盖[并发、掩码、未确认提交、更新候选](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_tests.rs#L12-L495)及[迟到读回和弃权计费](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_inference_tests.rs#L11-L242)。
4. [propose_cell_update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_update.rs#L1-L80) 的产物进入候选流程。当前运行中的参数保持冻结。

### 条件路由与器官交接

[路由器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-intelligence/src/cell_circuit_route.rs#L186-L260) 读取共享 Q24 特征，按裕量决定选择或弃权。执行子头前重新检查请求、输入、特征、顺序、编码器及代际。可追踪的主线实例是[资格驱动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/qualification/cell_circuit_route_20261208/native_driver.rs#L60-L166)。[Circuit V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-automation/src/circuit_v2.rs#L1-L7) 在已有 Automation 所有者上依次推进激活，先持久化选择，再允许领取下游效果。[既有开发结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/qualification/cell_circuit_route_20261208/SEMANTIC_ROUTER_RESULTS.zh-CN.md)中，8 个路由选模任务成功 4 个，池化和反向传播学生也各成功 4 个。96 次原生部署核对复用了 16 个入口，不能增加独立任务数。

跨代分裂由 [Agentd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/cell_split_owner.rs#L1-L10) 编排。顺序为制品条件写入、状态迁移、影子子代、独立选择、最终使用准备、隔离旧写者、切换路由。[迁移所有者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-runtime/src/cell_split.rs#L1-L9) 移动已经提交的状态，任一子代失败则整批失败。可见状态为初始、已准备、迁移中、已提交、已回滚、已隔离。代码已有 [旧写者、崩溃、竞争、代号耗尽和目录同步失败测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-runtime/src/cell_split_tests.rs#L149-L823)，也有 [切换失败保持旧写者隔离](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs#L180-L414) 的测试。启动过程没有自动安装分裂所需的全部实际服务端口。现有记录支持迁移机制研究，仍待证明学习器能自主选择一种有净收益的分裂。

### 目标、实际动作、结果和再训练

[标准执行顺序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-intelligence/src/canonical_continuation.rs#L118-L259) 先编译目标与 NDU，再收集神经信号、构造提示、作出直觉决策。弃权或转慢路径在第五步结算。选中合法且正概率的业务动作才继续编译上下文并接纳独立评估。七个端口不对应七种学习能力。

[生产配置默认要求已装配的策略宿主](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/intuition_policy_serving.rs#L36-L63)。[CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/main.rs#L114-L144) 可显式构建 runner。[AgentdState](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/state.rs#L637-L713) 还要求 provider，执行前复核持久 RunStart。只给 runner 不能启动完整路径。R10 增加 [显式 V4 装配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/terminal_host.rs#L92-L143)。授权的嵌入宿主调用 stage 放入签名材料，provider 在进程内领取一次。领取表与待领取表在内存中，进程重启仍需要持久业务意图和效果查回。

R10 的 [签名集成测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/terminal_host_tests.rs#L310-L487) 用临时文件与隔离身份，两个神经状态均选 `action.read`。观察者记录文件内容是否符合预期，信用分配另行签名。[拟合时六条来源、两条决策](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/terminal_host_observation_tests.rs#L316-L381)，两格各一个样本，制品没有生效权限。[训练准备](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/shared_terminal_replay.rs#L72-L160) 按见证前缀冻结数据，在同一所有者上构造待签关系，前后检查 Memory 许可，并把签名交回原队列。训练后是否放行仍取决于独立选择。另一条 [192 事件 HIA 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/shared_terminal_runtime_training_tests.rs#L64-L101) 需要显式工作进程，默认跳过。这两个测试覆盖的路径不同。

**发现一处需要加强的状态绑定。** [R10 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/terminal_host_tests.rs#L188-L204) 预先计算稀疏更新，再把 `checkpoint_after` 手填到直觉请求。原 [神经端口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/intelligence_product.rs#L414-L501) 校验 NDU 前驱并返回检查点摘要，直觉端口消费预先给定的请求。[原 stage](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/codex-rs/hepta-agentd/src/terminal_host.rs#L193-L242) 对齐目标、主体、提示注册和候选顺序，但没有验证这两个状态的相等关系。合法动作域的 `state_digest` 是目标语义摘要，策略的 `state_digest` 才表示本次神经状态。两个字段不能一起改成同一个值。

本轮 Rust 候选局限于 V4 宿主。用同一纯 `sparse_tick`、同一前驱、配置及输入重新计算后继，要求策略状态与它相等，检查完成后再读时钟。对调两个本来分别合法的神经输入、错误长度、已入账后对调，均应拒绝。原请求与历史查回应保留。需把额外一次计算加入实际费用。今后若要使用特征投影型状态，应明确定义并绑定投影的版本和输出。该改动只检验一致性，证明动作会改变仍要准备至少两个可执行业务动作，比较完整输入、切边与匹配打乱三组的选择、独立结果及成本。

## 四、干细胞与七类分化的开发顺序

[最初规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/docs/learning/NEURAL_BIOMIMICRY_SPEC.md#L15-L32) 将 Laya 列作初始可训练后端候选，同时保留蒸馏模型和数值后端。[参数契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/docs/learning/NEURAL_BIOMIMICRY_SPEC.md#L95-L120) 已有共享基座、器官适配器、细胞适配器与输出头的分层。建议保留这个起点，先在一套状态接口下验证两个实现族。

- **固定特征和轻量读出。** 共享一次编码，保留局部状态，读出可用线性头、排序树或解析修正。冷启动时采用共享头，证据充分后才给新适配器。单独计量读出引起的变化与重新编码引起的变化。
- **有时钟的递归状态。** 在有长期依赖、延迟、重置或缺失反馈时采用稀疏状态和竞争。先比较简单泄漏、状态空间或注意力，再让 HCSN 竞争。已有 [统一核资格结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/tools/hcsn/unified_cell_r12_20261031/REPORT_ZH.md) 中 D 减 B 在同分布为 +0.002965，分布外为 −0.005578。[新时序研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/21e8a6baa4bebc0d6beb07f00a2c78afb9fec4a6/experiments/hcsn_rollover_flow/sequence/MIXTURE.md) 也显示模型排序受任务权重影响。复杂核是否值得保留，要看新增任务的边际价值。

| 分化角色 | 已有工程基础与实验证据 | HIA 的下一项计算及外部验收 |
|---|---|---|
| 感知编码 | [多模态投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/multimodal_stem.rs#L1-L7) 为每种已抽取特征做 Q24 仿射投影和缺失掩码，[共享编码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/shared_encoder.rs#L190-L226) 输出有代际的批。R10 把分差 100,000 及以下编码成 1 | 加入新证据到达时间、来源和残差特征。由宿主固定输入单位。冻结读出，比较单特征、共享头、独立编码与打乱消息的动作损失和缓存成本 |
| 记忆联想 | [当前性验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-memory-retrieval/src/memory_cell.rs#L13-L53) 逐条检查来源。[Memory V6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/qualification/memory-cell-v6/RESULTS.md) 报告语言寻址 128/192，近域误接 13/96。R10 的 `mem` 只取状态计数。R10 与[索引研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c20f0cc124e0e05b09d551abcb18709b6dac096d/codex-rs/hepta-memory-retrieval/src/engram.rs) 的 Engram 实现和测试对象逐一相同 | 计算有来源的候选关联分和时间衰减，撤销由所有者执行。与精确读取、无记忆和域内重排比较。测撤销后残留、当前动作变化及请求总费用 |
| 预测模拟 | [时钟](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/continuous_time.rs#L1-L7) 定义区间与目标时距，[多群体稀疏更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/population_v2.rs#L1-L7) 提供竞争机制。R10 的 `pred` 只计算两臂均值差 | 每个合法动作输出多时距预测、到期点与不确定性。冻结动作集合，分别测缺失、延迟、区间覆盖及预测对真实行动的贡献。动作改变后续观测时另做干预 |
| 决策协调 | 原生两阶段路由可恢复。R10 简化控制条件在验证器中被严格包含，见下文 | 将价格、排队、剩余预算和机会成本加入决策，让预测与控制拥有不同信息。比较同额固定门槛、学习策略与时间顺序打乱。保留弃权和慢路径 |
| 动作生成 | R10 的 `act` 对每个候选打分，Python 选首个最大者。实际外部效果归 TaskFlow 和目标工具所有 | 在 HIA 内生成结构化候选与局部最大值。宿主只允许完整候选集和同一版本的结果汇合。对可查询业务键的真实工具检验重复、丢应答、晚到及收费。未知效果不发成功信用 |
| 验证与元认知 | R10 的 `verify` 提供确定性余量。[独立评估和回滚](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-intelligence-eval/src/self_evolution_selection.rs#L225-L264) 校验目标、基线、账本和未来窗口 | 在有延迟真值的样本上训练选择性复核，按类报告漏放、误拒、校准、费用及尾延迟。独立评估者保管答案并决定验收。候选不能改写本身的评估 |
| 学习发育 | [局部权重编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/weight_edit.rs#L1-L13) 在固定仿射特征上求最小范数解。[时间对齐信用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs#L1-L10) 是研究比较器。R10 的 `learn` 计算收益，外部 Rust 拟合 | 用 HIA 执行有界充分统计量、候选排序及代价计算。用同父替换作者，冻结相同菜单、训练预算与外部评分，考察子代作者是否在新任务继续提升改进能力。分开统计生成、训练、评估、继承和撤回成本 |

另外三条研究旁支指向同一研发风险。

- [多模态 NDU](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80c0f69b69fb29ab4e9b7c3fe7fad1521235a9cd/experiments/multimodal_output_portfolio/v9/README.md) 在输入一次到齐时，低预算动态控制损失 0.436455，事后配平费用的静态混合为 0.435883。输入逐步增加时，等到更多证据才分配有收益，尚需计入等待成本。优先找发生信息变化的边界。
- [去中心化学习](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b4898029736554078e1d7772c2b93562ef5ffbb/qualification/decentralized-cell-learning-r14-20261213/README.md) 的历史模拟中三源连边胜过随机改线，三个槽都询问同一强源却更好。比较分化要包含“重复强源”这一基准。选教师的成绩不能直接归于本地学生。
- [权重编辑误差分解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48ae491fbd72ae09909427e41e15c8f55b80ebfc/qualification/wsp_gauge_replay_20261212/r16/attribution/README.zh-CN.md) 中，可观察和缺失两部分的误差变化几乎抵消。学习发育应对反向变化的子组分别计分。该旁支涉及的七档输出和七类功能完全独立。

## 五、本轮复算与优化

### 三次调用可以合并为一次

令 $U=2^{32}$。输入 $x,y$ 是分别加上 $U$ 的廉价和付费动作均值，二者都在 $[0,2U]$。状态计数 $n$ 在 0 到 4,096 之间，可用位为 $a$。逐行代入 [原生函数定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/research/cell-r10/hia/kernel.py#L46-L66)，有

$$
m=2U+y-x,\qquad c=\mathbf 1\{nm>2Un\},\qquad
b=a\,c\,\mathbf 1\{nm>2U(n+1)\}.
$$

后一个不等式严格蕴含前一个。消去 $c$ 后得到 $b=a\,\mathbf 1\{n(y-x)>2U\}$。乘法绝对值最大为 $2^{45}$，旧式 $nm$ 最大为 $2^{46}$，适合有符号 64 位运算。边界相等时不购买。将原 `ctrl` 输出固定成 1，经过同一个 `verify` 后必得相同结果。证明只覆盖这三个函数的有效输入和最终购买位。如果中间值还用于其他学习记录，则要继续输出相同的记录。原调度在计数为零时拒绝进入这条计算，融合后仍应保留上游拒绝。纯函数的零计数边界可独立测试。

本轮在 Linux x86-64、Python 3.12.16 和 GNU ld 2.44 上核对 R10 输入对象，重新编译七个 HIA v8 核，逐项核对生成源、机器码摘要和未回退标志。原七核共 28,672 条参考输入，新核另测 4,096 条。对每个 $n$ 检查正负端点、零附近、购买阈值相邻整数和两种可用位。65,544 个去重组合上，融合核全部等于原策略。移除验证阈值、仍保留可用位时，有 12,288 个组合改变动作。这些构造样本用于逻辑检验，不估计现场变化率。

重算 [192 条训练事件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/research/cell-r10/rust/events.expected) 后，按每格 48 条和最近偶数舍入，困难组的付费减廉价为 182,536,108，容易组为 −85,899,345。[旧 24 条评估记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15bcef428334d8af90779463bf1aab84e7480193/research/cell-r10/rust/native.tsv) 的购买数为 12，原记录命中 16。结果如下。

| 干预 | 购买位改变 | 含义 |
|---|---:|---|
| 直接用感知位当购买位 | 0/24 | 本批的两组均值恰好产生相同策略 |
| 固定计数为 48 且始终提议购买，再由原验证器处理 | 0/24 | 本批计数完全相同，记忆取数可暂时被常数替代 |
| 保留控制，移除验证器 | 0/24 | 原样本没有覆盖两条阈值之间的情形 |
| 固定两组均值，只把计数从 48 改到 47 | 12/24 | 困难组从通过改为拒绝，不能把记忆普遍删去 |
| 原生融合核 | 0/24 | 最终购买位与证明一致 |

计数干预为固定均值的敏感性分析。没有借同一条记录虚构另一个动作的成败。等价核在直接复算和第二次独立运行中产生相同 JSON。

### 运行成本和复验

从构造组合固定抽取 8,192 项，每轮随机调整三种实现的执行顺序，做 30 次配对。逐输出检查后，原始三次调用的每次决策中位耗时 2,608 纳秒，跳过控制核为 1,947 纳秒，单次融合为 1,236 纳秒。融合在 30 轮均更快，中位配对速度比 2.099。此结果包括 Python 的 ctypes 边界以及列表生成，没有计入编码、记忆读取、模型加载、Rust 往返、签名、工具执行或训练。编译器和硬件变化可能影响耗时及机器码摘要。

复验脚本 `edge_ablation/replay.py` 可放在研究目录的任意位置。下面从包含 `edge_ablation` 的目录运行，`R10` 指向包含 `hia` 和 `rust` 的 R10 研究目录。原始记录在 `result.json` 和 `timing.csv`，候选源码为 `fused.hepta`。不要使用 Python 优化模式。

```sh
python3 -B edge_ablation/replay.py --base "$R10" --timing /tmp/hepta-edge-timing.csv > /tmp/hepta-edge-result.json
cmp edge_ablation/result.json /tmp/hepta-edge-result.json
```

## 六、何时能说系统具备功能仿生和递归能力

[原设计的数值要求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/docs/learning/NEURAL_BIOMIMICRY_SPEC.md#L523-L543) 包含分布外误接率低于 0.5%、ECE 不超过 0.03、每个切片的旧任务退化不超过 2%、删除行回放为零、强制故障测试全部恢复。各子项目可有不同代理指标，不能用宽松的局部结果替换这些全局要求。

例如，若要在独立同分布的二项模型下，用单侧 95% 置信上界验证误接率低于 0.5%，零次误接时上界为 $1-0.05^{1/N}$。单个总体至少需要 598 个独立样本。若对 7 组同时要求这一上界，Bonferroni 分配下每组至少需 986 个全对样本。这里是零误接场景的设计例，不能把同一轨迹的不同状态、不同排列或同一账户的相关记录当成独立样本。切片旧任务退化是配对质量差，需要另行建模。

[仓库性能矩阵](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/docs/learning/CELL_EXECUTION_BENCHMARK_MATRIX.json) 指定不变、固定路由、学习路由、单头、共享编码、重复编码六种对照，规模取 1、8、64、256、1,024、4,096，并列出 14 项测试情形。除队列、缓存、回滚和资源成本外，还需视任务观察真实未来期、负迁移与切边。进程副本、突触数、独立 Cell 数是不同的规模轴。

[自迭代规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/docs/learning/SELF_ITERATION_SPEC.md#L126-L155) 要求区分局部更新、器官协调和共享基座整合。对强 RSI，建议每代记录两项相互独立的量。第一项是冻结该代后在新任务上的净回报。第二项是从同一父状态出发，把当前改进程序替换为祖先、固定搜索或同预算外部改进程序后，下一代净回报的配对差。先检验作者能否改变下游候选，再检验这些改变对未见任务是否有净收益，最后验证后代确实继承并继续提高改进能力。独立评价、不可更改的任务集、失败回退和成本核算需要贯穿全部世代。

当出现一般智能体范式比较时，应要求相同任务信息、可用工具、模型起点和总资源，包含单代理、工具调用、检索增强、带记忆流程、多代理和外部搜索优化。各自独立调优，计入失败的搜索与恢复，并对真实任务簇报告不确定性。现有证据支持继续研究这种可验证、可恢复的多尺度系统。尚无跨范式普遍优势或强 RSI 的实证结论。
