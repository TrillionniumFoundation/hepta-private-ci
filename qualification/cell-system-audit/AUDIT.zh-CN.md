# Hepta Cell 仿生系统与 RSI：当前源码、证据和开发结论

研究截点：2026-12-14，America/New_York。固定主线 `7f467abbd6d64bf4c939010d2f0863499f3fd09c`，研究延续 `f63b4febf734fef99fd8b29e337b3e0ca1fe74a0`。新增代码从该 main 派生，正式运行另记源码冻结提交。

## 1. 结论

Hepta 有发展为 Cell 系统的工程基础：版本化参数与状态、单 writer、候选采用、预算、动作回执、评价和学习接口已经存在。最值得继续推进的是共享表示、私有可塑参数、多时间尺度状态、稀疏通信及可恢复学习。Cell 应是有状态、有版本、有费用的计算单元，可以与其他 Cell 共享进程和批量张量计算。

目前证据尚未证明通用 RSI，也没有证明其在同信息、同预算下优于所有 agent 范式。会更新参数、会修改代码、任务得分提高，与“改进器本身越来越会改进”是不同结论。

当前建议是**一个共同生命周期契约、两个初始可训练 family、七类执行职责，加上确定性原语**。保留现有执行主干和 owner，重构它们与真实模型、递归状态、学习器之间的连接。类型数由任务和资源证据决定，不能由生物名称决定。

## 2. 审计范围与完成度

[INVENTORY.json](INVENTORY.json) 检查固定 main 的完整 Git tree 和全部模块映射：12,578 个 tracked paths；49 个直接 hepta crate；其中 1,481 个 Rust 路径；40 个模块及其 40 份 implementation map；51 个 Cargo 绑定；376 个 operation 映射到 205 个不同源码路径。声明的源码、根目录、技术文档和 Cargo 路径缺失数均为零。

重点实现审阅覆盖 Cell、Neuron、shared feature、bundle、learning coordinator、候选账本、holdout 消费、推理费用、NDU 和 Agentd。完整 tree 枚举不等于逐行审阅所有文件，也不等于执行全部历史分支。因此不提供没有明确定义分母的“全仓完成百分比”。

开发文档检查实际返回 `PASS_HEPTA_DEVELOPMENT_DOCS_V8`。205 个 contracts、58 个 protocols、67 个 data domains 和 91 个 work packages 是结构计数；该检查不重验历史实验、不激活 lease。文档 gap 标为 closed 不等于产品能力完成。

`objective.compiler` 和 `cognitive.store` 的 production 字段跨文件不一致：MODULES/SOURCE_BINDINGS/MODULE_DOCS 为 true，implementationMap/claimBoundary 为 false。清单保留原值，没有用文档字段代替实际运行证据。

main 不包含七类研究的 `scripts/hepta_cells/`、`scripts/hepta_pred1/`。其 51 份原始 Python 源固定在 `b98332e42a15986c576b7adbdaf6bd53a10c4d65` 并已核对。main 同时包含 f63 缺少的共享 feature、bundle、learning iteration 和运行时修复，不能用研究分支覆盖 main。

| 层次 | 已有实质进展 | 仍需闭合 |
| --- | --- | --- |
| 执行与治理 | 有界类型、owner、日志、CAS、预算、恢复、评价 | 实际产品调用与部署回执；文档声明一致性 |
| Cell 学习研究 | MEM/PRED 真训练、联合采用、规则版本迁移、后继消费、部分 HIA 内核 | 主线接线、真实负载、完整原生训练及总费用 |
| 自主进化 | 候选、评价、选择、NextUse 接口和有限研究 | 独立跨代改进器效能、保持、未见任务、总搜索成本 |

详细源码事实、路径和接线搜索见 [CODE_REVIEW.zh-CN.md](CODE_REVIEW.zh-CN.md)。

## 3. 七类分化细胞的最新进度

七类研究职责为 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN。main 有 11 个 `CellRoleV1`；HNMF 的七群则是记忆内部功能分类，三者不同。以下是建议的工程映射，现有 main 尚未自动将它们装成生产 dispatcher。

| 职责 | 建议映射 | 当前能力 | 关键下一步 |
| --- | --- | --- | --- |
| PERC | Representation | 冻结 feature backend、adapter/head、输入来源和消费回执 | 真实多模态 encoder；时间、缺模态和费用语义；生成另需 decoder |
| MEM | MemoryRead | 真 SGD 私有 head；另有检索与 HNMF 实现 | 综合任务的 learned goal classifier 要扩展为可追溯记忆、巩固、矛盾和删除处理 |
| PRED | Predictor | 最新为 **410 参数、动作条件 GRU、BPTT/Adam、±1 动作**，有 hidden/optimizer checkpoint | 长延迟、环境切换、干预、缺观测；同历史递归控制 |
| CTRL | Value/Decision/Planner/Router | 预测动作结果与目标的乘积匹配；主线 Q24 路由和 NDU | 学信息价值、计算成本、风险和保持的权衡；当前组合规则仍确定性 |
| VERIFY | 任务 Evaluator | 规则、来源绑定、拒绝；主线另有候选 EVAL/holdout | 语义误接受/漏接受、校准、费用；任务校验与独立候选评价分权 |
| ACT | ActionProposal + 宿主 | invoke/readback、intent/receipt、幂等、恢复 | 在受控真实任务中验证技能和结果反馈 |
| LEARN | Plasticity | 真 producer、不可变候选、联合采用、规则迁移、后继使用 | 总搜索预算、独立评价、跨代改进能力、真实主线消费 |

Communication 横跨职责。早期“PRED 118 参数且 action 全零”“CTRL 只是 margin 相加”“没有 joint adoption”的概述已落后于 f63 新结果。研究 PopulationPlan 的 7–128 实例、默认两个可塑实例是实验约束，不是最优类型数或规模上界的证明。

## 4. 干细胞选择与分化原则

**共同契约：**角色/family、参数束、快状态、输入输出、参数/状态版次、资源预算、owner 和谱系。执行消费固定版本，输出有来源的状态增量；学习产生候选；采用由既有 owner 决定。分离逐事件状态、窗口级 head/adapter、慢速共享底座/拓扑/规则。改变 tokenizer、normalizer、投影或状态定义时，显式 Preserve/Reset/Migrate。

**语义 family：冻结 encoder + 有界私有 head/adapter。** PERC、部分 MEM/VERIFY 共享表示；事实检索保留确定性基线。EmbeddingGemma 2 是候选，官方文档给出 270M 文本/代码核心、740M 完整多模态、768 维输出以及 128/256/512/768 受支持截断。本轮未下载或测试该模型，不能先宣布选型胜出。[S7]

主线既有 E0–E4 方案应继续：测真实 deployed baseline，再比较共享/重复模型、head-only、同参数和同信息控制。主线多处 feature 上限 512，本轮小型 HIA 点积上限 256；768 维候选需受支持的维度或显式版本化投影，不能静默截断。

**时序 family：小 GRU 作可微参考，简单递归作费用基线。** 先接动作条件预测、observe 与 counterfactual query、episode reset、optimizer checkpoint。随后同历史比较对角递归、稀疏门控、e-prop/GLE/COLA；方法名不保证信用正确。[S2–S4]

检索、规则、数值和工具 wrapper 保留为确定性原语。新增亚型必须解释信息来源、时标、参数冲突、输出语义或故障隔离的具体需求。与“增参数但不拆分”“共享底座+私有 head”“拆分但同参数/同信息/同费用”比较后，未来任务上的净效用才决定是否增加。七职责可以对应更多实例，不必先建七个完整基础模型。

## 5. 框架重构边界

保留 App Server、薄 Agentd、单 writer、TaskFlow/outbox、artifact owner、推理预算和 EVAL。main 的 `CellCompatibilityBundleV1` 已共同绑定 base、organ/cell adapters、heads、encoder、tokenizer、normalizer、calibration、numeric 和 state semantics。应消费它，不重建平行参数库。

`LearningIterationCoordinatorV1` 已表达 Experience→Dataset→Training→Evaluation→Proposal→Selection→NextUse，以及 NoUpdate 后继续用旧模型。全 tree 调用搜索主要见自身 crate 和测试，未见 Agentd 安装该 coordinator。新 Cell encoder/update ports 的具体实现也只见测试，circuit route 未见默认产品消费者。与此同时 Agentd 确有 plasticity-owner/shared-terminal-owner 启动路径和 producer façade。缺口是新契约与真实已有 owner/模型的连接，不能泛称“全仓没有学习系统”。

顺序为：真实 encoder provider → bundle/state owner → 显式 recurrent circuit → 原 coordinator 的 producer/EVAL/selection/cutover/NextUse → 有证据的 split/merge。拓扑变更必须同时处理状态和敏感度。没有必要另造一个万能 scheduler，也不必每个 cell 一个 LLM 进程。

## 6. 本轮已执行的新工作

### 6.1 完整跨细胞信用的精确参考

固定 `A=[[1/2,3/8],[-3/8,1/2]]`、`h_next=A h+diag(theta)x`、输出第二状态、平方损失。精确敏感度 `S_next=A S+diag(x)`。A 的无穷范数 7/8，谱范数 5/8，状态收缩。

先推源码冻结 `616e2c1794badfeca74f1a612eef00a3b04f12ad`，再执行 32 长度×4 输入族×3 参数×3 目标，共 1,152 行。2,304 个梯度坐标与独立 Fraction 差分全部精确相等；浮点差分最大绝对误差约 `4.221e-10`。

| 更新法，步长 1/4 | 降损 | 不变 | 增损 |
| --- | ---: | ---: | ---: |
| 完整敏感度 | 1,067 | 85 零梯度 | 0 |
| 对角迹 + 同一误差广播 | 819 | 85 | 248 |
| 对角迹 + 正确直接 readout | 699 | 333 | 120 |

已知解析反例：T=2，首次输入(1,0)，theta=(1,0)，target=0，真梯度 `(9/64,0)`，广播估计 `(-3/16,0)`；任何正步长都使该广播更新增损。它说明状态稳定不保证信用方向正确，不否定所有标量奖励算法。完整原始行见 [结果](../cell-coupled-credit/RESULTS.md)。

### 6.2 Fresh-compiled HIA 前向核

同一源码冻结提交，fresh 编译 signed Q24 输入/参数、Q48 完整累加、一次 ties-to-even 舍入和原生分类。固定域 `n<=256, |w|<=8Q, |x|<=4Q`，累加界 `2^61`；分类直接用完整累加符号，避免正微小 margin 被 rounded logit 吞掉。

397 个数值 case（368 接受、29 拒绝）和旧 4,096 行回归，各从新缓冲区执行两次，总计 **8,986 次实际 native ABI 调用**。逐字节 oracle、拒绝不写、相同输入重放、1–256 全宽度均通过；旧决策差异零，所有旧行满足严格量化 margin 条件。旧数据不计新的 holdout 或学习收益。[结果](../cell-hia-native-inference/RESULTS.md)

### 6.3 原生已学候选通过原 owner 的规则与模型采用

源码先推 `74f5aa007682097b2bcda14ae2f93acb5ff07105`。由已提交观察重建数据，原 2,048 步 native learner 的全部训练轨迹和五参数逐字节/逐值重现：score/plasticity 各 2,048 次，参数 add 10,240 次，共 **14,336 次 native 训练调用**。

原 owner 先拒绝旧规则下候选，再独立采用学习规则版本，另以完整 cohort 决策采用 MEM/PRED；两次 transition 显式 reset 原生 trace。四类拒绝保持数据库逻辑摘要不变。phase1701 的 16 个后继消费案例首次正式执行，四个新进程包括真实 exit74 后恢复；完整 replay 无新 intent、无重复 native 调用。16/16 正确仅为描述性工程结果，原 SemanticComponent/GRU/事务与 evaluator 仍在可信 Python 宿主。

开发第一次发现来源清单超出原 owner JSON 大小限制；失败保留，修复为独立来源文件 SHA 绑定，没有放宽 owner 限制。当前 policy 只允许 update_rule 迁移，不能将新前向实现静默塞进已接受 bundle；这需要显式执行实现/数值身份迁移。

## 7. 必须保留的历史正负结果

本轮核对 92 个已有归档、1,718 个成员及其摘要，属于证据读回。旧 joint owner 19/19、policy owner 10/10、系统集成 2,304 训练观察和 16/16 消费，是原保留结果，不重新计作本轮实验。

互补性实验 constant-mode 长度8为100%、长度16约93.96%；observed-switch 长度8约82.12%、长度16约59.39%，长切换仅2/12条件通过；hidden-mode 接近50%并有过度自信。393,216 个 flat 同核控制选择完全相同；另一个信用研究的294,912个 matched-monolithic选择也相同。因此尚无模块化架构本身的收益证据。

旧 native-trained head 的4,096行全对，parent为2,040/4,096，匹配浮点方法也全对；旧确认时推理调用是宿主计算。新前向包补上这一个数值执行缺口，不把相同旧数据再次包装成新泛化成功。所有有效负结果继续保留。

## 8. RSI 验收与运行边界

有限 RSI 试验应固定旧改进器 I0 与候选 I1，让二者用相同信息/工具/预算分别改进未见目标系统；比较其后代的净效用。真实采用 I1 后，在另一批目标族重复跨代比较。记录全部训练、搜索、编译、评价、失败与拒绝成本，并测保持和校准。两代正结果支持该设置下的递归改进，仍不等于无限能力增长。

已有 IterationEnvelope/Ledger、CrossFoldPlan、fenced holdout owner、physical-work/pricing 可以复用。LearningIterationBudget 不是全搜索预算；`sequential.rs` 是多步 DR/IS 估计，不是 alpha-spending。trial预留、未知费用、评价计划和NextUse应绑定进原owner，不另建事实库。

优先尝试 hepta-runtime host discovery 与 `hepta-compute evaluate`，起初返回 MCP `-32603 Internal error`。执行环境恢复后，host discovery 已成功；用原 operation key 对账时，路由命令因要求绝对路径而明确拒绝。随后以独立稳定 key 做只读路径发现，尚未取得该进程回执。详细尝试在 `RUNTIME_ATTEMPTS.json`，没有新的 provider job ID。本轮已完成数值/事务资格实际在本地CPU；没有宣称新的Colab/Kaggle训练完成。未知旧云任务保持原身份，不换ID重复提交。

本轮无Rust源修改；已有 `just` 二进制执行fmt返回无待格式化变更，不代表Rust编译测试通过。本环境未发现cargo/rustc，因此未把未编译的生产owner接线标成完成。

研究机制和文献细节见 [NEUROSCIENCE.zh-CN.md](NEUROSCIENCE.zh-CN.md)；分角色下一步、成本/评价和原生迁移依赖见 [DEVELOPMENT_PLAN.zh-CN.md](DEVELOPMENT_PLAN.zh-CN.md)；一手来源见 [SOURCES.md](SOURCES.md)。
