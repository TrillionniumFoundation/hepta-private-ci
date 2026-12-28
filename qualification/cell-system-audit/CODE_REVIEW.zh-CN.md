# Hepta Cell 代码审计增量笔记

本文件是本轮审计的只读代码证据与实施建议，不是已完成研发、重新运行全部历史实验或全仓逐行覆盖的声明。

## 1. 版本与覆盖

| 对象 | 固定提交 | 本轮检查 |
| --- | --- | --- |
| GitHub 当前 main | `7f467abbd6d64bf4c939010d2f0863499f3fd09c` | 完整 Git tree 枚举，重点接口的全 tree 调用搜索，以及 Cell、Neuron、推理、学习、评价、持久化和 Agentd 接线源码审阅 |
| 最新仿生研究分支 | `f63b4febf734fef99fd8b29e337b3e0ca1fe74a0` | 当前结果、研究实现边界及相对 main 的源文件差异 |
| 七类实验 owner 的数值修正版 | `b98332e42a15986c576b7adbdaf6bd53a10c4d65` | 本地 51 份 Python 源码逐一匹配 f63 的 `EXECUTION_MANIFEST.json`；GitHub `fetch_file` 独立确认 population.py blob 为 `6da0724e78f917fcd8992653351ed554620008a2`，本地 `git hash-object` 相同 |

main 完整 tree 有 **12,578 个 tracked paths、49 个 `codex-rs/hepta-*` crate、1,481 个这些 crate 内的 `.rs` 路径**。这三个计数不代表全部路径逐行深审。原 main 工作区启用了 sparse checkout，故最终存在性和调用搜索使用固定 Git tree，而不是只统计磁盘可见文件。

main 不包含 `scripts/hepta_cells/` 和 `scripts/hepta_pred1/`。七类 Python owner 的正式研究源码仍由 b983 指定；不能把研究分支源码存在当作主线默认启用，也不能因 main 未包含而说源码已丢失。

本子任务没有重跑历史 25 项数值测试或研究效能实验。51 文件校验是本轮执行；历史测试和实验数字均是保留结果的复核。重点深入的链路包括：`cell.rs`、`cell_types.rs`、`cell_update.rs`、`sparse.rs`、`population_v2.rs`、`cell_circuit_route.rs`、`stem_feature_binding.rs`、`cell_bundle.rs`、`learning_iteration*`、`iteration*`、`durable_holdout.rs`、`holdout_journal.rs`、`closure.rs`、`ope_confidence.rs`、`wsp_pricing.rs`、Agentd runtime 和 plasticity producer。

## 2. 三套分类需要明确映射

### 2.1 用户所指的七类执行职责

b983 的 `scripts/hepta_cells/population.py:13` 明确给出：

**PERC / MEM / PRED / CTRL / VERIFY / ACT / LEARN。**

同文件 70–85 行允许以下实现 family：

| Family | 可承担职责 | 内核 | 允许训练部分 |
| --- | --- | --- | --- |
| `shared_semantic` | PERC、MEM、VERIFY | shared_head | frozen / heads |
| `stateful_temporal` | PRED、CTRL、ACT | GRU、diag_ssm | frozen / kernel_and_heads |
| `deterministic` | 七类均可 | retrieval、rule_verifier、numerical、tool_wrapper | frozen |

`PopulationPlan` 的 140–178 行要求 7–128 个逻辑实例、覆盖七职责，默认最多两个可塑实例，可配置 0–3。它是有限研究配置，不是自动发现类型数的算法，也没有由此得到生物学最优性。

### 2.2 main 的 11 个 CellRoleV1

`codex-rs/hepta-types/src/cell_role.rs:26–38` 为 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。

它们是细粒度语义/协议角色。可以由 PERC 对应 Representation，MEM 对应 MemoryRead，PRED 对应 Predictor，CTRL 组合 Value/Decision/Planner/Router，VERIFY 对应任务校验，ACT 对应 ActionProposal 与宿主工具边界，LEARN 对应 Plasticity；Communication 横跨所有职责。这是建议的工程映射，现有源码尚无把这些关系自动接成生产 dispatcher 的注册表。

VERIFY 任务校验与 EVAL 候选采用评价要保持不同：一个模块检验当前动作/事实，另一个独立判断下一代候选的效能和采用。11-role 里的 Evaluator 名称不能替代独立评价器的真实控制权。

### 2.3 HNMF 的七个记忆 population

`codex-rs/hepta-cognitive-types/src/hnmf_learning.rs` 的 SensoryTrace、EpisodicBinding、SemanticConcept、ProceduralSkill、PredictiveWorld、UtilitySalience、MetaMemory 是记忆内部功能分类。它们不是另一份七个 agent 执行职责的实现清单。

## 3. 必须修正旧审计的进度表

研究分支中 `qualification/cell-biomimetic-system/AUDIT.zh-CN.md` 的一部分概述仍停留在早期六 cue 生命周期实验。它本身不是该分支最新开发状态的完整摘要。

| 旧描述或易误读项 | 固定 main / f63 最新事实 | 仍然开放的边界 |
| --- | --- | --- |
| PRED 118 参数且 action 全 0 | 早期 `population_closure.py` 确实如此；后续 complementarity/integration 使用 410 参数动作条件 GRU、±1 动作、256 个 8-event episodes | 合成任务上的作用不等于一般世界模型；长延迟失败仍保留 |
| CTRL 只是 MEM/PRED margin 相加 | 早期 closure 的 `population_closure.py:431` 确为固定相加；后续互补实验已改为按预测动作结果匹配目标的乘积规则 | 该控制规则仍不是已学习的全局 NDU/VOI/风险/算力最优控制器 |
| 只有逐 Cell 顺序采用 | f63 的 `cell-joint-adoption` 已在原 Python owner 内加入 cohort 原子采用，并保留 19/19 事务、CAS竞争、进程中断、恢复检查 | Trusted Python owner 边界之外的 main 原生接线、跨宿主同步、独立评价仍待实现 |
| 没有后继消费 | `cell-system-integration/RESULTS.md` 保留新进程实际加载接受的 MEM/PRED，16/16 固定 phase-3 cases 正确、2,818 intents、0 pending；精确 replay 不重复调用 | 这是固定合成工程资格；不是新科学确认或 production activation |
| HIA 只是隔离状态内核 | integration 已把实际 accepted inference 的局部导数接入原生资格迹，联合 cutover 同步 reset；`cell-hia-head-learning` 进一步包含原生 head update | 主线完整服务、训练、owner 不是全 HIA；编译器、宿主数据准备和持久化仍有非 HIA 依赖 |
| 学习规则绝对不能变 | `cell-policy-evolution` 已将更新规则迁移与模型采用分开，10/10 检查通过；示例是学习率 0.2→0.3、不可变策略历史、原生 trace reset | 不是新学习算法发现或 RSI 效能；试验搜索/评价总成本、独立评价、原生 policy enforcement 尚未闭合 |
| main 没有统一参数/状态版次 | main 新增 `cell_bundle.rs`，把 base/organ adapter/cell adapter/heads/encoder/tokenizer/normalizer/calibration/numeric/state semantics 绑定为共同版本，并区分 Preserve/Reset/Migrate | 类型与校验存在仍需实际状态 owner 和消费者接线 |
| main 没有端到端学习流程 | main 新增 `LearningIterationCoordinatorV1`，覆盖 Experience→Dataset→Training→Evaluation→Proposal→Selection→NextUse，另有 NoUpdate 后使用旧模型的路径 | 全 tree 调用搜索仅见 artifacts crate 自身和测试；没有找到 Agentd 实际安装该 coordinator 的调用 |
| main 没有共享表示身份接口 | main 新增 `stem_feature_binding.rs`，绑定 scope、principal、generation、tokenizer、preprocessor、projection、feature 宽度及 Q24 向量 | 这是纯兼容性边界；不能替代真实 encoder provider 和认证/资源 owner |

这些行引用的是既有保留结果；本轮没有把其历史执行重新计为新实验。f63 与 main 有显著分叉，直接用 f63 覆盖 main 会丢失新 stem binding、bundle/iteration、journal readback 和运行时修复。应从 main 移植已核验的研究语义和适配器。

## 4. 七类当前能力的准确表达

| 职责 | 有实质代码/实验的能力 | 下一项应完成的机制 |
| --- | --- | --- |
| PERC | 原 owner 支持冻结 feature backend、domain adapter、私有 head；当前综合实验使用有限数值输入与来源回执 | 真实多模态 encoder/processor 的版本、缺模态/时间信息、费用和输入→决策追踪；生成输出还需 decoder |
| MEM | 私有 semantic head 有实际 SGD；独立 exact retrieval 与 HNMF/Memory Cell 代码存在；最新集成用 learned goal head | 源可追溯长程记忆、检索与巩固；证明它提供 PRED/当前输入没有的信息；保留删除和矛盾处理 |
| PRED | 实际 GRU/BPTT/Adam、动作条件预测、episode/cursor/隐藏态/优化器 checkpoint；observe 与 counterfactual predict 分离 | 延迟、转移、干预、缺观测、长程状态保持；比较同参/同信息的递归对照 |
| CTRL | 可执行数值组合/路由；main 有 Q24 路由 head 与 NDU 代码；后续合成互补任务有动作结果匹配规则 | 学习信息价值、计算费用、风险与保持权衡；用真实效用而非模块标签验证收益 |
| VERIFY | 有限规则、来源/操作绑定与确定性拒绝；main 有独立评价、holdout 和签名证据机制 | 语义错例覆盖、误接受/漏接受、校准与成本；把 task verifier 和候选 evaluator 权限分开 |
| ACT | HostToolPort invoke/readback、原 intent/receipt、幂等与恢复；当前动作仍是合成环境/有限 ledger 效果 | 受控真实环境中的技能与结果反馈；保持执行权由宿主授予，而非 cell 参数自行创建 |
| LEARN | 实际 MEM/PRED producer、不可变候选、joint adoption、policy-version migration、后继服务 | 全搜索成本、训练/评价域隔离、跨代改进器能力比较、原生 owner 和真实负载集成 |

保留的互补性实验可以证明某些子机制在所测任务中有必要，但其 flat 同核控制有完全等价动作结果。不能据“七个函数参与执行”推导七种独立已学习能力，更不能据工程恢复成功推导 RSI。

## 5. 主线的接线缺口及保留价值

### 已有实现值得保留

- `hepta-neuron/src/cell.rs:20–146,155–170,173起`：prepare/enter、共享推理前校验、快状态推进、合法候选与预算约束；后续 commit 由 owner CAS。
- `cell_types.rs:50–108,153起`：参数束、runtime/native 配置、独立 state snapshot、运行成本与完整 decision receipt。
- `cell_update.rs:68–148`：来源 frontier、参数 mask、后继 generation、预算和候选内容绑定；只产生不可变候选。
- `sparse.rs:29–44,60–79` 与 `population_v2.rs:44–92`：快时序状态、activation、activity、homeostatic threshold、eligibility，V2 分离 temporal/activation 维度和群内竞争。
- `hepta-intelligence/src/cell_circuit_route.rs:70–165,188–230`：真正执行 Q24 router/head，并绑定同一 frozen feature batch。
- `hepta-agentd/src/runtime.rs:98–99,296–305`：可配置 plasticity-owner、shared-terminal-owner 确有启动路径。
- `hepta-agentd/src/plasticity_learning_producer.rs:23–46`：实际内部 producer façade 可把参数与拓扑候选送到已有 runtime owner。

### 当前全 tree 调用搜索结果

| 接口 | 搜索结果 | 准确结论 |
| --- | --- | --- |
| `CellInputEncoderV1` | 实现仅在 cell_test_support、cell_preflight_tests、cell_tests | 该 port 未见生产具体 encoder；不是全仓没有任何 encoder |
| `CellUpdatePortV1` | Learner 实现仅在 cell_tests | 该 typed Cell 更新入口未见生产 learner；不是其他 plasticity owner 不存在 |
| `CellCircuitRoutePolicyV1` | 本模块、export、测试 | 有机制，未见默认产品 consumer |
| `CellRoleV1/CellDefinitionV2` | hepta-types 内协议、门控与测试 | 11-role 描述未转化为七类可执行生产 dispatch |
| `LearningIterationCoordinatorV1` | artifacts 内类型、scope helper 与测试 | 新协调流程尚未接到 Agentd 产品运行 |
| `CellCompatibilityBundleV1` | artifacts 内实现和测试，未见其他 crate 非测试消费 | 参数/状态兼容性已编码，实际 cutover consumer 仍待接线 |

`hepta-agentd/src/cell_split_owner.rs:1–10` 明确说明生产端口要调用真实独立 owner，当前没有在 Agentd startup 安装。这一七阶段 split protocol 不是七种细胞。

因此建议保留现有 App Server 执行主干、Agentd 组合宿主、单 writer、TaskFlow/outbox、artifact owner、推理预算和独立 EVAL；重构的是模型适配、状态/参数/拓扑时标、受控 recurrent circuit 与 owner 间接线。新建第二个万能 scheduler、第二个事实库或每 cell 一个 LLM 进程会增加同步和费用，并不直接补上这些缺口。

## 6. Trial、成本和 alpha 预算：已有组件与新增边界

### 6.1 已有可复用组件

| 现有对象 | 位置与真实语义 | 不能误当成的能力 |
| --- | --- | --- |
| `IterationEnvelopeV1` | `learning-artifacts/src/iteration.rs:17–56`，冻结 base/tree/objective/grammar、最多32候选/8 sandbox和 expiry | 全搜索实际成本账本 |
| `IterationLedgerV1` | `iteration_ledger.rs:58–62,91–108,130–154,157–201`，有界候选、384事件上限、证据identity和状态转换、snapshot replay | 会自行执行试验或证明评价独立的 owner |
| `LearningIterationCoordinatorV1` | `learning_iteration.rs:32–40,79–122,285–333,376–445`，固定单次请求、stage顺序、frozen evaluation profile、candidate lineage、NextUse | 多候选全生命周期总预算；一个请求只记录一个训练候选 |
| `FrozenLearningScopeV2` | `learning_iteration_scope.rs:35–66,84–130`，绑定原request/owners/update rule和允许变化的组件；恢复重查全部记录 | 全局 trial reservation 或实验 alpha 分配 |
| `CrossFoldPlanV1` / receipt | `intelligence-eval/src/closure.rs:283–315,319–448`，冻结 candidate/baseline/objective/dataset/estimand/metrics/alpha/holdout | 声明本身证明数据独立或允许结果后改协议 |
| Final holdout journal / fenced owner | `holdout_journal.rs:94–160`、`durable_holdout.rs:258–315`，按原plan消费、exact replay、在读取前CAS预留，未知提交不释放 | 跨多次研究的全局 alpha-spending 统计程序 |
| Cluster confidence | `ope_confidence.rs:1–16,46–51,166–174`，预冻结单 holdout 的 bounded cluster Hoeffding + union bound | optional stopping有效性或任意K-fold独立性 |
| `Reservation` / terminal usage | `infer-core/src/durable_control.rs:75–125` 以及 native_control，实现推理额度/实际usage | 训练、搜索、评价、失败尝试的综合成本 |
| Physical work 与价格登记 | `control-plane/src/wsp_pricing.rs:23–45,56–82`，区分物理数量、单位、独立观察和注册价格，含 OneTimeAmortized | CPU秒自动等于货币效用；允许仅计获胜候选 |

注意 `intelligence-eval/src/sequential.rs` 是**多步轨迹 DR/IS 点估计**，不是 sequential hypothesis testing；名称相似不能当作已有 alpha-spending 实现。

### 6.2 可执行的最小开发计划

1. **在现有 owner 内冻结研究配置。** 重用 envelope/request/operation identity。为一个研究 scope 固定候选总数、允许变动范围、训练/评价协议、成本单位和计价方式；不要每次失败后新建 scope 重置预算。
2. **在第一次计算/holdout暴露前预留 trial。** 绑定 trial ID、candidate artifact、输入/数据、update rule、evaluation plan 与最大成本。预留记录由既有 durable owner 保持；超时/未知状态保留，不按“未成功”自动退款。
3. **计全部尝试。** 训练、查错、超参数搜索、评价、失败/拒绝候选、编译/加载、通信与重新读取分别有物理观察，和已有 inference reservation 对齐。结算以 owner 的实际 receipt 为准；exact replay 不再收费。
4. **冻结候选再消费确认集。** 复用 `CrossFoldPlan` 与现有 fenced holdout owner。评价 profile 已在 `LearningIterationRequestV1` 中前置冻结；不得在得到结果后替换成更容易通过的 profile。
5. **alpha 由 evaluation owner 管。** 新增有界、版本化的试验间 alpha 分配语义，引用已冻结计划；不在 trainer 或 Cell 参数中授权重置。固定有限 trials 可以预分配整数ppm且总和不超过 family budget；如果改用自适应停止，需要正确统计程序和独立验证，而不只是一个数值计数器。
6. **将原 coordinator 的 Evaluation/Selection/NextUse 消费同一 accounting binding。** 只接受当前研究scope下、已结算或明确保留未知费用的候选；最终仍由原artifact/state owners做版本采用。
7. **最低工程验收。** 重启前后相同预算；exact replay不双扣；未知试验不重跑；失败候选也保留成本；同ID改candidate/plan被拒；超额试验不调用producer；旧候选不能借新profile；NoUpdate仍能得到真实后续使用。

这一计划应作为现有 owner 的纯语义/版本化扩展和适配，不另造平行 SQLite真值库、全权 evaluator 或另一个后台自治循环。当前 Rust 工具链若不可用，不应把未编译的新协议写成已实现能力。


源码链接及本轮新增结果见本目录 AUDIT.zh-CN.md 和相邻 qualification 包。
