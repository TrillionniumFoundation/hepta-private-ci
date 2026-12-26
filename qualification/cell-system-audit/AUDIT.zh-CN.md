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

进一步核对状态定义和生成器后，三个 canonical registry 投影彼此一致；implementation map 的 production 字段属于另一条独立审阅的执行声明。registry 的 true 指已具名的产品调用接线和可执行产品测试，不代表 exact candidate 独立验收、发布或未来收益。`objective.compiler` 和 `cognitive.store` 的两链布尔值不同，应结合各自范围和证据解释，不能直接当成同一事实的矛盾。已确认并修正 `SOURCE_BINDINGS` 中 cognitive.store 一处仍写 production=false 的过期解释，所有 production 布尔值保持原样。见 [状态与 CI 复核](STATUS_AND_CI_REVIEW.md)。

固定 main 的 GitHub 记录有 95 个 checks：46 success、24 failure、19 cancelled、6 skipped，包含聚合项和平台重复，不能当作 95 个独立实验。四个 scoped native shards 共 19,526 pass、60 skip，其中 cognitive-store 产品 writer 的真实集成测试通过；全局 Blocking CI 与 Postmerge CI 仍失败，不能称 main 全绿，也不能把未诊断失败泛称基础设施。它们是该固定 main 的历史运行，本轮新增研究提交没有冒用这批结果。

进一步读取六份完整日志并核对 76 个固定源码 blobs 后，已将指定五个失败 job 的原因细分：Windows 参数注释 lint 为 163 个唯一源码位置，但其 job 明确 continue-on-error；Linux x86 一个 shard 确有 9 个重试后仍失败的测试，其中两个 Stop hook 用例把宿主 loopback URL 交给远程执行环境；Windows Bazel 的指定 job 是 aggregate，两个实际取消 shard 有大量缓存 UNAVAILABLE，且在既定约 60 分钟预算处尚未完成。ARM archive 是 shutdown/exit143，发起者未知；cargo-deny 步骤失败但完整日志三次传输失败，具体依赖/规则仍未知。其余 19 条 failure checks 未逐项诊断，也不等于 19 个独立根因。本次诊断没有将任何执行失败标为修复，详见 [完整日志与源码分析](CI_FAILURE_ANALYSIS.md)。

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

### 分化数量如何由证据决定

“干细胞”应固定的是可分化契约。共享底座参数、organ adapter、cell adapter、任务 head、快状态分别具有明确 owner 和版本；它们不必以同一频率更新。共享模型权重能够省内存，同一输入和同一 encoder 版本的 feature 才能直接复用；不同输入不能仅因共享模型而复用结果。PERC 的实时状态、MEM 的事实与来源、PRED 的递归隐状态、LEARN 的资格迹与 optimizer state 也应分别表达。

两个初始 family 是当前工程起点，不是关于所有任务的最优数量定理。七类是职责分类，family 是可训练机制，instance 是运行中的状态实体。一个语义 family 可以承载多个 PERC/MEM/VERIFY 实例；一个时序 family 可以承载多个 PRED/CTRL 实例；确定性 VERIFY/ACT 不需要为了对称而增加可训练权重。

将一个共享模型拆成两个私有模型后，若新假设类包含原共享解，最小训练损失不会增加。这是可行集合包含关系，既不保证未见任务收益，也没有支付新增参数、消息、评价和恢复费用。因此梯度冲突、任务标签或生物名称只能触发分化候选。最终接受应比较预先定义的未来净效用，例如

`ΔJ = Δ任务质量 − λ·Δ端到端时延 − μ·Δ常驻内存 − ν·Δ通信量 − ρ·Δ全部改进成本`，

并同时满足硬约束、保持指标和原 owner 的版本迁移规则。权重、单位、场景分布与确认次数必须先固定。更宽的单模型、相同私有参数但不拆对象、共享/不共享表示都应成为对应对照。split/merge 的参数和状态迁移费用需要计入，而不能只比较切分后的稳态吞吐。这样得到的是特定工作负载和预算下可复查的分化选择。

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

### 6.4 原生递归状态与完整敏感度

源码冻结 `b72645f0eefb5da67fbb4cedd7aa65ae7f0c0453` 后，HIA 实际实现两状态和完整 2×2 敏感度的一步递归。每个坐标完整 Q48 累加后仅做一次 RNE；本地误差至多 `1/(2Q)`，由 `||A||∞=7/8` 推得零初始误差下 `E_t<=4(1-(7/8)^t)/Q`。

384 条轨迹、6,336 递归步和 156 额外数值/拒绝案例，各执行两次，共 **12,984 次正式 native 调用**。38,016 个状态/敏感度坐标全部满足各自时间步误差界，最大累计误差约 `6.41475e-8`，最高占理论界 27.34%。47 个 core 拒绝均返回精确 status 1，1 个 ABI 拒绝返回 4294967296，所有拒绝缓冲区保持不变。

两次正式启动先后因固定编译器目录消失、恢复的 sparse checkout 缺少 ABI 文档而失败，均为零数值案例、零 native 调用；原始记录保留。恢复同一 compiler commit 的全部 3,335 个 Git blobs 并核对后，以不变源码和协议完成正式运行。此结果闭合了跨细胞敏感度的有限原生算术缺口；敏感度近似的是光滑参考，不是对舍入程序求导，loss/optimizer 和生产 owner 仍另有工作。见 [完整结果](../cell-hia-coupled-credit/RESULTS.md)。

### 6.5 原 owner 的原生执行迁移

已新增并独立审阅 scope 受限的 execution migration：同一 SQLite 事务改变 MEM 执行身份、epoch、checkpoint 和 cohort，保留训练参数、目标、规则、PRED 状态以及历史回执，显式 reset MEM 状态和资格迹。原有单 Cell/group/policy 护栏继续生效。迁移前后的整体 CTRL 动作 margin 由 raw Q48 logit、sigmoid 和实际 PRED 概率共同校验；不用 head 分类相同代替动作相同。

八文件先推 `9cd9d7fb025ac89fd32208e0b8a2c021badc40ae`，首次正式 phase1801 已通过：16 个旧兼容案例、3 个极小 raw-margin fixture、16 个新后继案例共 **35 次实际原生前向调用**；oracle、replay、feedback 均零原生调用。四进程退出码为 `[76,0,0,0]`，调用数 `[1,7,8,0]`，完成真实提交后中断、恢复与完整回放。七项拒绝均保持数据库逻辑摘要不变。

新 16 行均正确且满足完整 CTRL margin 界；最大概率差 `9.953e-10`，最大动作 margin 差 `1.9865e-9`，最小原动作 margin `0.9651`。这是固定已学候选的执行迁移和描述性接线结果，参数未更新，不能称第三代学习。原 16 组宿主结果保留旧身份；PRED 和 2,304 条既有训练观察未被改写。此增量闭合了此前“原生前向核与接受后继消费分离”的研究接口，主线 Rust 产品集成仍开放。见 [结果和全部尝试](../cell-native-execution-migration/RESULTS.md)。理论边界、近零梯度和有限 RSI 外层估计见 [数学契约](MATHEMATICAL_CONTRACTS.md)。

## 7. 必须保留的历史正负结果

本轮核对 92 个已有归档、1,718 个成员及其摘要，属于证据读回。旧 joint owner 19/19、policy owner 10/10、系统集成 2,304 训练观察和 16/16 消费，是原保留结果，不重新计作本轮实验。

互补性实验 constant-mode 长度8为100%、长度16约93.96%；observed-switch 长度8约82.12%、长度16约59.39%，长切换仅2/12条件通过；hidden-mode 接近50%并有过度自信。393,216 个 flat 同核控制选择完全相同；另一个信用研究的294,912个 matched-monolithic选择也相同。因此尚无模块化架构本身的收益证据。

旧 native-trained head 的4,096行全对，parent为2,040/4,096，匹配浮点方法也全对；旧确认时推理调用是宿主计算。新前向包补上这一个数值执行缺口，不把相同旧数据再次包装成新泛化成功。所有有效负结果继续保留。

## 8. RSI 验收与运行边界

有限 RSI 试验应固定旧改进器 I0 与候选 I1，让二者用相同信息/工具/预算分别改进未见目标系统；比较其后代的净效用。真实采用 I1 后，在另一批目标族重复跨代比较。记录全部训练、搜索、编译、评价、失败与拒绝成本，并测保持和校准。两代正结果支持该设置下的递归改进，仍不等于无限能力增长。

已有 IterationEnvelope/Ledger、CrossFoldPlan、fenced holdout owner、physical-work/pricing 可以复用。LearningIterationBudget 不是全搜索预算；`sequential.rs` 是多步 DR/IS 估计，不是 alpha-spending。trial预留、未知费用、评价计划和NextUse应绑定进原owner，不另建事实库。

优先尝试 hepta-runtime host discovery 与 `hepta-compute evaluate`，起初返回 MCP `-32603 Internal error`。恢复后已按原稳定 key 取得只读路径发现回执，并以正确绝对路径完成 evaluate，远程 job `1a2780dbd3b-10ced-1c712` 成功退出、日志完整。三个 Colab 候选均为 `AUTH_KEYRING_LOCKED`；三个 Kaggle 候选为一个 `HTTP_ERROR`、两个 `AUTH_INVALID`，六者均未认证且未就绪，不能把 HTTP_ERROR 擅称额度耗尽。实际结果与初始失败均见 `RUNTIME_ATTEMPTS.json`。没有提交新的 provider 训练任务；已完成的数值/事务资格按实际本地 CPU 记录。

本轮无 Rust 源修改；已有 `just` 二进制执行 fmt 返回无待格式化变更，不代表 Rust 编译测试通过。当前容器最初未发现 cargo/rustc；后续只读探测已在 ROG 找到二者。生产 owner 接线仍未执行，也没有借历史 CI 或工具链存在宣称新接线已完成。

研究机制和文献细节见 [NEUROSCIENCE.zh-CN.md](NEUROSCIENCE.zh-CN.md)；分角色下一步、成本/评价和原生迁移依赖见 [DEVELOPMENT_PLAN.zh-CN.md](DEVELOPMENT_PLAN.zh-CN.md)；一手来源见 [SOURCES.md](SOURCES.md)。
