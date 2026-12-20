# 原始愿景与本轮细胞方案的对照审读

固定来源：main `9b849ab60cb26677831b3fcac409317093e9585e`；日期 2026-12-20。只读七份原始文档，并对照已完成的 main caller 审计；未改 scripts，未读取尚未确认完成的 coupled_results_v1。

## 结论

**“1 个公共契约 + 2 种数值模板 + 7 类责任谱系”与原始方向总体一致，是已有 DecisionCell 计划的收敛实现，不是另造一个系统。** 原文已经要求稳定合同独立于模型厂商，数值 backend 可替换，共享权重配私有状态，通过既有 runtime/learning/artifact owner 完成闭环；也已经把表达能力、可训练性、未见任务适应、实测规模和仿生机制证据分开。现在最优先缺的是实际产品 caller 和经过约束的学习/评价通路，而非再增加类型名字。[N §1、3、12–13；E P0–P5]

这里把两种数值模板定义为：共享输入表征上的无状态 head，以及带私有状态的 temporal kernel。两者是首批实现模板，不是声称只用这两种固定有限模型就能表达所有任务。

## 一致之处与需要写清的边界

| 本轮建议 | 原文依据 | 应保留的限制 |
|---|---|---|
| 一个共同 Cell 契约 | N §1 明确 DecisionCell 的稳定单位是 decision contract；Laya 只是初始候选，允许 compact/distilled/numerical backend | 合同至少分开 observation/representation、prediction、实际 policy、状态更新、候选学习与资源信息。不能把所有输出简化成一枚动作标签。 |
| 两种可执行模板 | N §3 支持 base/organ/cell/head 分解；§5 支持 frozen encoder + bounded heads/adapters；§8 有 temporal→stateless→deterministic→slow-path fallback | GRU/diagonal 或 affine/LMS 是基线模板；它们本身未完成 inhibition、homeostasis、eligibility、neuromodulation、replay 的全套仿生假设。 |
| 七责任谱系 | 原文已覆盖表征、记忆、预测、策略、校准/验证、动作提议和可塑性职责 | 本次七份规范没有固定 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 枚举。七类是研究实施分类，不是既有 wire enum、生物细胞分类或应永久锁死的数量。 |
| 同一种类型可有很多实例 | S §3 要求 logical node 共享 serving/training/base，增长以持续错误分区、数据支持和总成本收益为依据 | 一 cell 不对应一进程、数据库、crate、trainer 或新全局 CI lane。小数据 cell 可以一直共享 head + 隔离 state。 |
| 模型 identity 与运行 binding 分离 | N §3、5 的共享权重/独立状态；S §7 的每 run coherent snapshot；E P1–P2 的 scoped state | 新模型不能改写旧 request 的已记录选择；clock、episode、cursor 是运行状态/约束，不应造成无关模型版本分裂。 |
| 分化、合并、再分配 | S §3、5 把 specialization 与 no-change、reuse、merge、distill、retirement 一起比较 | 参数、routing/termination policy、graph structure 是不同变更类。根据预算在已允许路径间选择，不等于重写图。 |
| 独立 EVAL | S §3、5 规定评价配置先冻结，同候选不得改写自己的判断依据 | EVAL 应保留独立职能；不能因为 VERIFY 在七类中，就让 VERIFY 自动拥有给整套改进自我认证的权限。 |

### 两处概念冲突应主动避免

1. **并非每个确定性节点都是可学习 DecisionCell。** N §1、3 明确精确运算、schema、truth、transaction、reflex 等继续确定性执行；guard/transform/wait/join 不是自动变成细胞。研究 registry 可用统一组件外壳容纳检索/规则/工具 wrapper，但报告应区分“公共执行组件”与“可学习决策细胞”，不能用统一命名制造分化证据。
2. **原愿景的 self-iteration 不是无界 RSI 保证。** S §1 定义的是有界、可评价的候选迭代；§5 明确固定 optimizer 对各 cell 微调只算 modular/continual learning。只有 adaptation mechanism 本身跨任务学到、在未见 task families 上匹配总训练/搜索/适应成本后仍有收益，才支持 learned adaptation。算法自己运行更多轮，或 NDU 数值升高，都不能跳过该区分。

## 原计划所支持的下一步优先顺序

1. **BIO-0 / NEU-1：公共合同接到实际 backend 和产品 caller。** 原计划先精确模型 manifest，再 deterministic temporal/checkpoint。当前 main 已有很多机制，但 `AgentdNeuronOwner` 尚未接 daemon lifecycle；`adapt_codex_cell_intent` 本次检索只有定义/测试，`NativeExecutionAdapter` 是 trait/re-export，没有检出 concrete implementation。首先验收一个既有 owner 路径上的真实 request→模型/数值执行→state commit→cold recovery，带正确 backend/source/runtime 身份。不能再以新增导出类型代替这一项。[N §12–13；E P0–P3]
2. **NEU-2 / NDU-1 / C1：状态与有限任务的可测基线。** 在共同合同下固定 temporal 与 stateless control；保留 elapsed time、missingness、独立状态和可恢复 request。先用只读 retrieval organ/明确数值任务证明正确执行；NDU/critic/credit 的语义和预测正确性分别记录。一个共享 encoder 节省常驻权重不等于每次 forward 或全部细胞计算免费。[N §3、5、7]
3. **局部 adaptation / NDU-2 / ART-1/2：把实际学习器接到已有候选制品生命周期。** `CellUpdatePortV1` 目前主要是 proposal 检查 seam，本次未找到产品具体 learner。HIA LMS 数值更新是有用的可执行 primitive；接产品时仍需训练 mask、受限更新、数据可用时间、候选制品和未来评价，并遵守不原地改 selected weights。独立 source 的反馈/credit 不可用自身 confidence 或自身 utility 充当成功标签。[N §5–7；S §5]
4. **LRN-2 / LONG-1/2/3：从第一批实验就伴随消融与时间分隔。** 对 no-change、固定适应、共享/独立 head、时序状态、replay/调制逐项比较；总成本包含训练、评价、推理、迁移和失败尝试。原文 gate 包含 ECE≤0.03、OOD误接受<0.5%、旧任务每 slice退化≤2%、局部更新与 oracle方向置信下界>0；这些是待验证门槛，不是现成业绩。当前有限玩具验证只关闭自己的 functional scope。[N §10–11；S §5]
5. **PLS-2/3 与 BIO-2 后置但可并行开发。** durable V2迁移、split/merge真实 owner ports、兼容 bundle/state 迁移、route切换和较慢 consolidation，只有在前述状态/学习/评价闭环成熟后才进入相应运行边界。原文明确不增加第二套训练框架、全局 DAG 或每 cell 的独立运行脊柱。[N §12；S §3、7]

“后置”是依赖关系，不要求等待期间停止代码/数学研究；本轮可以并发完善源代码，但不能提前宣称依赖尚未满足的运行能力已完成。

## 文档与源码的差异：真矛盾与容易误读之处

| 观察 | 判断 | 建议 |
|---|---|---|
| N §7 写 `prepare_cell_step`、`infer_cell`、`decide_cell`、`commit_cell_step`、`propose_cell_update` “not existing exported Rust symbols”；main 已有对应实现/导出 | **明确的陈旧否定陈述**，文档落后于代码；但代码存在仍不等于 daemon activation | 更新到“已具备源码接口；具体生产 caller/backend/learner及运行证据单列”，并引用当前 implementation map。 |
| E P0 写 codex-adapter “now owns” 公共 types；实际定义在 `hepta-types/src/execution_contract.rs`，adapter re-export；适配函数在 adapter lib | **定义位置/职责措辞需同步**，不是发现执行错误 | 说明 shared types 的定义位置与 adapter 的 admission 职责，避免把 re-export 当第二份协议。 |
| E 描述适配函数和 trait，但本次检索未找到产品 caller / concrete native adapter | **剩余接线工作**。E 自称 staging/test plan，没有据此发现“产品已激活”的明确虚假断言 | 将 `source-defined`、`source-called`、`host-executed` 分列；尤其不要把 trait 的存在写成 native fast path 已启用。 |
| ALGORITHM_STATUS 的 `Global closure state: closed`；STATUS 保持 N0、SI0、O0等 baseline | **不是逻辑矛盾**：前者明确限定 documentation closure，后者是证据claim层级 | 面向读者的摘要直接写“文档闭合”；保留claim来源，避免只截取closed。 |
| HNMF README 说 closes implementation-design blockers，同段/末尾明确不证明 activation或efficacy | **范围明确的 reference closure**，与 GAPS.json 一致 | 不将其转述成“生产系统或全部研究 blocker全闭合”。 |
| 49 crate、40 module、14 critical adaptive module、7责任谱系、11 CellRole | **不同分类维度**，不是应相等的数量 | 在总图/总表中标明每一列的分类单位。 |

七份原文整体相当谨慎。本次没有找到它们明确声称七谱系生产学习/真正 RSI 已完成，却没有 caller 的直接正向矛盾；最明确的失配是旧接口存在性文字，以及公共 types 定义位置。更大的风险在于把文档 `closed`、source implemented、reference pass 和真实产品学习揉成一个总完成率。

## 来源

- **N**：[NEURAL_BIOMIMICRY_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)。
- **S**：[SELF_ITERATION_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/SELF_ITERATION_SPEC.md)。
- **E**：[CELL_EXECUTION_IMPLEMENTATION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/CELL_EXECUTION_IMPLEMENTATION.md)。
- [ALGORITHM_STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/ALGORITHM_STATUS.md)、[learning README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/README.md)、[STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/STATUS.md)、[HNMF README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/hnmf/README.md)。
- 代码对照：[Cell pipeline](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell.rs)、[Cell update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_update.rs)、[Agentd neuron owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/neuron_runtime.rs)、[shared execution types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/execution_contract.rs)、[Codex adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-codex-adapter/src/lib.rs)。新增符号检索保存在 `vision_symbol_evidence.json`；完整范围与限制见 `main_audit/Main_Architecture_Audit_20261220_ZH.md`。
