# 七类细胞独立代码审计与本轮实测

审计时间：2026-12-14。子任务：`/root/seven_cells`。本文件是给主审计整合的中间证据，不是全仓库完成声明。

## 1. 固定版本、实际覆盖与新增工作

| 对象 | 固定版本 | 此子任务实际工作 |
|---|---|---|
| 主干 | `7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6` | 读 AGENTS.md、DEVELOPMENT、Cell/Neuron/role/circuit/stem/memory/population 类型和实现；全 `codex-rs` 搜具体 encoder、learner、role、circuit 调用方；抽核 HNMF 与 MEM v6 原件 |
| 原研究 owner | `962e8614fc5e94861a31db8925b08f995adb5cf6` | 和新数值分支比较，核对七类命名、owner、provider、训练与恢复实现 |
| 新数值分支 | `b98332e42a15986c576b7adbdaf6bd53a10c4d65` | 从 Git 精确提取 `scripts/hepta_cells`、`scripts/hepta_pred1` 到隔离 scratch，共 51 个 Python 文件；重跑完整 25 项入口；保留一次闭环实跑；新增固定候选的 readout 消融 |
| 上一轮总审计 | `f46cd6015255cde27bed9e180dd14b46dc6f1b09` | 读 `qualification/cell-rsi-evaluation/AUDIT_ZH.md`、README 与来源；避免重复声称首次发现已有负结果或首次提出 solver × improver |

这是关键链路的实质复核，未逐行审完全部 12,550 路径或全部远端分支。研究分支与主干显著分叉；研究包存在不代表主干默认安装、生产采用或七种能力成立。

**本轮新增证据有两项：** 新数值版本完整 25 项测试全部通过；原七类闭环对 MEM/PRED 单支输出消融的 accuracy 不敏感。后者直接限制了原 benchmark 能支持的能力结论。

## 2. 三套分类，不能互换

### 2.1 用户所指正式七类

`b98332e:scripts/hepta_cells/population.py:13` 明确定义：

**PERC / MEM / PRED / CTRL / VERIFY / ACT / LEARN。**

同文件 71–85 行的准入表允许：

| family | 可承担 lineage | 获准 kernel | 获准训练范围 |
|---|---|---|---|
| `shared_semantic` | PERC、MEM、VERIFY | `shared_head` | frozen、heads |
| `stateful_temporal` | PRED、CTRL、ACT | GRU、`diag_ssm` | frozen、kernel_and_heads |
| `deterministic` | 全部七类 | retrieval、rule_verifier、numerical、tool_wrapper | frozen |

`PopulationPlan`（140–177 行）要求 7–128 个逻辑实例，保留全部七职责，默认最多两个可塑 cell，可配置 0–3；同一 cell 的 run 分区不增加可塑槽位。它是一套受限计划和 admission 规则，没有自动分裂、合并或开放式结构搜索。

### 2.2 主干 11 项 execution role

`codex-rs/hepta-types/src/cell_role.rs:26`：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。

它们是语义能力描述。全主干搜索时，`CellRoleV1`、`CellDefinitionV2`、`CellCapabilityProfileV1` 的使用限于该 crate 定义与测试；未找到将其绑定成上述七类可执行模型的生产 dispatcher。`CellRoleMetricReceiptV1` 的结构检查不代替外部评分执行、独立凭据或真实效能。

### 2.3 HNMF 七类记忆 population

`codex-rs/hepta-cognitive-types/src/hnmf_learning.rs:35`：SensoryTrace、EpisodicBinding、SemanticConcept、ProceduralSkill、PredictiveWorld、UtilitySalience、MetaMemory。其非测试类型消费可追到 `hepta-memory-retrieval/src/engram.rs` 的统一 engine。`docs/hnmf/TECHNICAL.md` 的七群是记忆内部功能分类，不等于七个 agent lineage，也不证明已经学成七种专门神经组织。

**VERIFY 与 EVAL 也应分开。** 前者检查任务事实、约束和动作；后者判断候选能否获得下一代服务资格。更换 PID、写 evaluator ID/hash 或验证 JSON 不自动产生独立评价权。

## 3. 七类实际能力矩阵

下表的当前闭环均绑定 `b98332e`。通用实现提供的能力与本次真实运行的实例分开描述。

| 类别 | 通用实现与源位置 | 本次实际实例与状态/通信 | 学习及证据边界 |
|---|---|---|---|
| **PERC** | `semantic.py:73` CallableFeatureBackend、`:116` 冻结 domain adapter、`:191` LocalHead；`semantic_component.py:54` 绑定 artifact/state 的组件 | `population_closure.py:92,426` 二维 identity provider、2×2 单位矩阵与 2 bias；接收有限数字行，输出两个 logits。source/partition/steps/observations 可追溯 | 6 个固定参数；本轮无原始文本、图像、音频 encoder 训练。真实 MLX provider 代码存在，但本轮没有启动或计费。主干 multimodal stem 也是冻结数值投影，不能叫已训练多模态基础模型 |
| **MEM** | 同一 semantic family；`semantic.py:503` 私有 head SGD 候选；`semantic_component.py:171` 不可变 bundle/谱系封装；`deterministic.py:46` 另有精确检索服务 | 闭环 6 个可塑参数，输入 `[cue,0]`，输出 sign-class logits。owner 持久化观察与代际，候选从原始 committed rows 生成，采用后清空实例统计状态 | 8 个 cue、64 步、lr .2，NLL .6931471806 → .1640689840；是符号关联分类。不能由此推导事实记忆、检索压缩或长程记忆优越性 |
| **PRED** | `temporal.py:55,92` config/kernel；`:183` observe 只接受下一个 episode cursor；`:199` predict(action) 不推进状态；`:224` candidate BPTT/Adam；`:333` checkpoint 包含优化器；`temporal_component.py:17,54` 状态/bundle 封装 | GRU input2/action1/output2/hidden4/seed41，共118参数；每 episode 两个观察 `[cue,0]`、`[0,1]`；独立 fast hidden、episode/cursor/config/weight identity。向 CTRL 输出两个 logits | 8 个 episode、64 次更新、lr .03、clip5；NLL .7633060857 → .0002753657。全部 train/eval action 恒零，因此当前 fixture 未测有用的动作条件预测。CfC 实现存在而 population 准入表未允许，不能混称已准入 |
| **CTRL** | `deterministic.py:164,189` NumericAlgorithm；准入设计也允许 temporal policy | `population_closure.py:431` 冻结 dot：MEM/PRED logit margin × `[1,1]` 后求和；符号决定 binary action | 无 controller 训练、价值函数、风险/信息价值/预算权衡。本轮输出消融说明它的 accuracy 无法辨识这两个输入支路的必要性 |
| **VERIFY** | `deterministic.py:94,133` 有限规则校验；semantic family 可承载另一个 learned head | 闭环检查 action ∈{0,1} 及 action partition/request 绑定字段；将校验 receipt 与操作连起来 | 是实际规则执行，不是 stub；但不是通用语义 critic、校准风险模型，也不是独立 adoption 评价器 |
| **ACT** | `deterministic.py:241,305,312` ToolCell 调用 HostToolPort 的 invoke/readback；工具权在 host | `population_closure.py:324` WorkflowPort 的 SQLite ledger；本轮一次 ACT，记录已验证 binary action，`external_effects=0`；receipt replay 不新增 invocation | 已测有限幂等/readback；无真实环境行动、技能学习或 arbitrary process-kill 恢复证据。工具 adapter 是完整执行边界，不应因无神经核就称空壳 |
| **LEARN** | 同 ToolCell/WorkflowPort；`population_closure.py:218` 读取 committed source rows，调用 MEM/PRED 真实 producer；由 owner 采用 | 两次 LEARN，MEM 原调用完成后注入丢 ACK，通过 readback 获取原结果，未重新训练；不可变候选和 dataset/update/parent lineage | 是受限训练工作流。没有已证实的跨代改进器能力增长。训练成功、候选采用、同任务重启服务三个事实不推出真正 RSI |

**共同 owner 实现不是只有声明。** `lifecycle.py:39,243,713,743,751` 有状态记录、预算计费、intent journal、pending/readback、adopt/reset/rollback；`population_owner.py:16,178` 检查逻辑 epoch、当前 cohort、未消费原始观察及不同 run 版本。此次闭环实跑消费 24 条原始观察，2 次 LEARN + 1 次 ACT，3 次 receipt replay 无新增调用，并拒绝未绑定 qualification、stale run 和 A→B→A 后重复使用已消费观察。

与此同时，逐 cell 顺序采用没有证明联合原子采用或联合终局效用；Python qualifier callback 的一致性验证不等于独立权限托管；本次遗失 ACK 故障不是任意时点杀进程恢复。

## 4. 主干真实机制和接线缺口

在固定主干上，以下是已读的实现，而不是文档许愿：

* `hepta-neuron/src/cell.rs:20,155,171,301` 有 prepare → infer → decide → commit，包括 snapshot/cohort、deadline、候选 mask、预算、generation/frontier 和 CAS。
* `cell_types.rs:50,93,291` 定义 CellDefinition、encoder port 与 durable state owner；活动状态和 receipt 受到有界合同约束。
* `cell_head.rs:31,143` 为 Q24 affine action/value/uncertainty；中间和使用 i128，完整含 bias 的和后一次向零除 Q24，不能换成逐项除法或负数右移。
* `multimodal_stem.rs:39,258,344` 为有限 modality projector/缺模态 mask。它能把已给数值映射进共同向量，却没有证明原始模态编码语义有效。
* `population_v2.rs:44,78,409` 将 temporal 与 activation 维度分开，支持群内 top-k 后全局 top-k，以及 activity/threshold/eligibility；属于纯版本化机制，不能自动计作已激活的 durable V2 population owner。
* `cell_update.rs:61,68` 只产不可变候选并验证来源/预算等，没有偷偷承担采用权。

固定主干全树 `rg` 结果：

| 检索对象 | 找到的具体实现/消费 | 结论范围 |
|---|---|---|
| `impl CellInputEncoderV1` | `cell_test_support.rs:161`、`cell_preflight_tests.rs:25`、`cell_tests.rs:498` | 该 port 的具体实现仅测试/测试支持；不是说全仓库不存在任何 encoder |
| `impl CellUpdatePortV1` | `cell_tests.rs:427` Learner | 该 port 的 learner 尚无生产具体实现证据；不是说全项目没有任何 learning owner |
| `CellCircuitRoutePolicyV1` | `hepta-intelligence/src/cell_circuit_route.rs:28,70`、lib export、tests | 有 typed/dimension checked route 机制，未找到外部默认生产调用 |
| `CellRoleV1/CellDefinitionV2/CellCapabilityProfileV1` | `hepta-types` 内定义及测试 | 11 role 尚未变成默认生产 dispatch |

`agentd/runtime.rs` 可按配置启动 plasticity/shared-terminal owners，必须保留这一事实，不能把上述局部缺口夸大成“所有学习未接线”。`cell_split_owner.rs` 的七阶段是部署/迁移协议阶段，不是七种生物细胞；不应混为分类依据。

架构判断：保留 owner、artifact/state/permission 隔离与 TaskFlow 外层生命周期；继续抽离共享冻结表示、私有状态、可塑参数、通信图、执行权与评价权。补齐真实 encoder/learner/artifact/adoption/consumer adapters，比推倒所有 crate 更直接。内层可有有界 recurrent circuit；外层任务 DAG 并不阻止此设计。

## 5. 本轮真实运行与可重现证据

### 5.1 新数值版本完整 25 项测试

提取源目录：`/workspace/scratch/dbbcea0714cb/cells_numerics_replay`。

实际命令（在该目录）：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=scripts python -B -m unittest \
  hepta_pred1.test_models hepta_cells.test_dependency_integration \
  hepta_cells.test_semantic_numerics hepta_cells.test_temporal_numerics -v
```

**25/25 PASS，6.299 秒，exit 0。** 6 项 PRED 模型、4 项依赖/真实闭环、7 项 semantic 数值、8 项 temporal 数值。包含全部参数 BPTT、optimizer 精确恢复、loss 实降、源模型不变、尾概率/梯度、common shift、有限权重缩放、极端不可表示范围拒绝与跨进程采用后服务。

日志：`/workspace/scratch/dbbcea0714cb/cells_numerics_tests.log`。这是此次真正执行，不能和历史 23/23 或 14/14 拼接成新统计。它填补旧报告“CI 入口列 25，但后续没有重复完整 closure”的特定证据缺口，不关闭云端/native/能力/RSI 门槛。

### 5.2 保留一次完整闭环，供新的消融使用

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=scripts python -B -m hepta_cells.population_closure \
  --output /workspace/scratch/dbbcea0714cb/cell_role_lesion/closure
```

源未修改，exit 0。`closure/report.json` 记录 3.105409901 秒 wall、parent CPU .485600459 秒、child CPU .57 秒。它们是本地主机报告，不是 Kaggle、GPU 能耗或全项目 costs。

完整 retained artifacts 包含 parent/candidate NPZ、模型身份、protocol、source evidence、evaluation、adoption、resume 与 SQLite owner/tool ledger。最初一次命令因不存在父目录在 mkdir 阶段失败，创建父目录后执行上面命令成功；未据失败产生研究结果。

### 5.3 新的回顾性输出消融：原 benchmark 不识别 MEM/PRED 必要性

新脚本：`/workspace/scratch/dbbcea0714cb/cell_role_lesion/diagnose_readout.py`。
结果：`/workspace/scratch/dbbcea0714cb/cell_role_lesion/readout_lesion.json`。

该脚本加载原候选和原有 6 个 eval cues，不训练、不重新选择模型、不改变 owner/protocol。复现 CTRL 的 sum-of-margins 决策，再分别把 MEM 或 PRED 输出置零。结果含所有 51 个源文件 SHA256、NPZ SHA256、model identity、逐 cue logits/margins/actions/NLL；结束检查 checkpoint bytes 未改变。

| 输出干预 | 正确/总数 | 相对完整回路决策改变 | mean NLL |
|---|---:|---:|---:|
| 原完整两支 | 6/6 | 0 | 0.00007566185991748831 |
| MEM 输出置零（仅 PRED） | 6/6 | 0 | 0.0002753657476533225 |
| PRED 输出置零（仅 MEM） | 6/6 | 0 | 0.1640689840064376 |
| 两支输出全零 | 3/6 | 3 | 0.6931471805599453 |

结论限定为：**该 fixture 的 accuracy 不能区分 MEM/PRED 各自必要性；两支都已学到同一 sign teacher。** 完整 logits 叠加得到更低 NLL，但这不证明专门化、独立信息获取、实际校准或单位资源收益。在这 6 点上，两 margin 同号正确，所以任意非负且不同时为零的加权和都保留同一 sign 决策；原终局 accuracy 对大量 controller 权重也不具识别力。

这是同一 seed/config 的后验诊断，6 个 cue 不是 6 个独立训练；未消融全部七类；未测避免计算的真实节省；不证明 MEM/PRED 对其他任务无用；不允许把这些已见 cues 重新当独立确认集。

重现命令：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B /workspace/scratch/dbbcea0714cb/cell_role_lesion/diagnose_readout.py \
  --source-root /workspace/scratch/dbbcea0714cb/cells_numerics_replay \
  --closure /workspace/scratch/dbbcea0714cb/cell_role_lesion/closure \
  --output /workspace/scratch/dbbcea0714cb/cell_role_lesion/readout_lesion_new.json
```

## 6. 已有研究不能重新包装成此次成果

旧总审计 f46 已明确记录：MEM v6 语言门 0/15；PRED-1 均值 gain .01913 未过 .02 且单 seed 主导；CTRL learned router 低成本但效用逊于 fixed hybrid；VERIFY 7 arms 都只接受 4/12；EVOLVE 已有 2×2 设计、0 qualified/12 unresolved；Kaggle 对照 shared-bank/routed-head 等价且改进成本本批净亏。

本子任务独立读了 MEM v6 `LANGUAGE_ANALYSIS.json`，确实为 128/192 已知正确、语言质量 false、15 case 没有改变结果、同一选择权重；生命周期通过不改变这一质量结果。其余历史大规模实验未在此次子任务全量重跑，主报告应注明历史原件复核，引用原 pin，不声称本轮新实验。

## 7. 由当前实现推导的下一步七类/HIA 计划

这里是研发设计建议，科学文献核对由 `/root/neuroscience` 整合；不能把建议计入已完成代码。

| 细胞 | 下一项真正区分机制的问题 | 最小实现与匹配对照 | HIA 迁移顺序 |
|---|---|---|---|
| PERC | 表示是否保留来源、时间与缺模态信息；跨模态/任务转移是否有净益 | 真实 provider receipt + 固定表示基线；主动采样和缺模态任务；计完整驻留/forward 成本 | typed modality schema → projection/normalization → numeric equivalence → task effect |
| MEM | 是否提供当前观察没有、PRED 不能仅凭短期状态推出的事实 | 设置 source-cited long-delay query；exact/RAG/共享 head/私有 head 在相同总参数、曝光和费用下对照；合法删除、失效与矛盾记录 | exact storage/provenance boundaries → ranking/compression → consolidation |
| PRED | 是否利用动作反事实与时序，而非重复 MEM 分类 | 至少两个不同动作产生不同未来；延迟、扰动、观测缺失；等宽同参 GRU/diag recurrence/frozen 对照；预测 NLL 与决策 utility 同时测 | bounded observe/predict → action-dependent head → gradient/checkpoint equivalence |
| CTRL | 是否根据误差、价值、信息收益和计算费用做有效选择 | 互补两支与有成本采样环境；fixed policy、oracle（诊断上界）、matched learned controller；按独立 seed/source 看 regret/utility | candidate scoring/reduction/budget routing → recurrent policy |
| VERIFY | 是否真的区分对错并校准风险 | 有来源的独立错例；固定规则、shared encoder readout 与无 verifier；报告覆盖/误接受/漏接受以及检查费；EVAL 权限单独持有 | deterministic invariants/source consistency → calibrated learned readout |
| ACT | 动作是否改变可核验世界状态、恢复时是否重复影响 | 可重放受限环境与结果反馈；固定 script vs learned skill，含中断/重启读回；不让神经核直接拥有宿主权限 | action schema + result receipt → bounded skill state |
| LEARN | 局部更新是否带来回路效用，editor 是否提升新来源上的改进能力 | 固定图 frozen/MEM-only/PRED-only/joint；统一保持/计算/风险效用与预算；随后固定 targets 比 old/new editor，保留已经存在的 2×2 思路 | stable loss/gradient/clipping/eligibility → costed candidate → independent eval/adoption |

优先干细胞：一套 lifecycle/typed-state/lineage contract，加两类可训练机制（共享冻结表示与私有 head；有状态时序核），保留 deterministic services。逻辑实例共用 worker/只读权重，不为每个细胞复制一个 LLM。生成自然语言需要真实 decoder；embedding/head 不能替代它。当前七职责可作为工程模块边界，类型数的增减应由等预算因果益处、独立时标或状态/权限隔离需求决定。

接下来最小科学 blocker 是 **角色可识别性**：新任务必须让不同信息来源/时间尺度产生可辨别的决策贡献，还要对照等参数、等数据、等计算的单体或 shared-bank。不能故意把任务做成“七个模块必胜”的人工分工，再宣布超越所有 agent。

HIA 优先关闭精确 kernel 的语义和数值等价，再验证任务收益。主干 Q24/i128 与 Python float64 训练不能无条件互换；混合精度、尾概率、overflow、rounding 和 checkpoint 语义需要对应测试。内核更快不会自动补足真实输入、信用分配、独立 evaluator 或 production caller。

## 8. 目前可关闭与仍开放的 blocker

| 项目 | 此次状态 | 依据 |
|---|---|---|
| 真正七类的命名/版本混淆 | 已定位并纠正 | b983 的 LINEAGES、主干 11 role 与 HNMF7 原定义 |
| b983 完整数值测试是否实际执行 | 已获得当前独立复跑证据 | 25/25 PASS log；非 CI 仅列名 |
| 原闭环是否确有训练、采用和新进程服务 | 已复核当前 Python 限定范围 | retained closure/report/evaluation/adoption/resume |
| 原闭环能否以 accuracy 证明 MEM/PRED 专门化 | 已诊断为不能 | 固定模型单支消融均 6/6 |
| 真实 encoder、生成 decoder、任务语义与全成本 | 未闭合 | 原闭环 identity features；无原始模态/外部效果 |
| 主干生产 encoder/learner/circuit adapters | 未闭合 | 具体 impl/caller 搜索及研究分支分叉 |
| 多 cell 联合采用、任意 crash recovery、独立 EVAL | 未闭合 | 当前逐个采用、ACK fault 与同 host callback 边界 |
| 七类等预算因果优势、跨任务泛化、结构进化 | 未闭合 | 原任务识别力不足；历史负结果 |
| 多代真正 RSI、全面超越现有 agent | 未建立 | 没有支持该广泛结论的确认性证据 |

子任务没有修改根 checkout、Rust、远端或生产系统，没有新开云任务；本地小数值复核适合 CPU，不需要把短诊断占用 GPU 变成长跑。本轮后续资源和发布由 root 统一办理。
