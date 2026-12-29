# Hepta 去中心化轨迹学习、Cell Circuit 与权重编辑

> 最新续审、真实执行和未闭合项见 [2026-12-28 持续推进审计](continuation_20261228/README.zh-CN.md)。下文保留 2026-12-27 各固定来源的历史观察；其“最新”表述对应当时的固定版本。

审计日期：2026-12-27。本文绑定源码版本；研究分支的Git发布与生产准入分别记录。覆盖记录见 `SOURCE_SNAPSHOT.json`，本轮执行记录见 `VALIDATION.json`。

## 1. 结论

可以建立这样的系统：用户继续使用自己的 Agent，Hepta 在获准的可见交互边界收集任务、动作和实际结果，由本地 Cell 学习，再通过验证后的稀疏组合向其他参与者提供能力。现有仓库已经有可复用的运行、版本、局部学习及回读组件。

目前尚未建立完整因果链：普通用户请求进入学习、产生下一代参数、由真实 owner 采用、改善后续独立任务、获得一次且仅一次有用工作记账，并在增长的异构节点上持续成立。用户增加能够增加数据和计算供给，但不自动保证独立信息、任务覆盖、净收益或通用能力增加。

建议以**两状态事件/latent HCSNStem 作为共享骨干**，连接可独立编辑的 Cell、稀疏 Circuit 与经评估的跨 Cell 整合；三状态phase和compact承担专用数值或控制算子。骨干选择依据固定RSI分支的结构与执行证据，具体质量结果见第3节。局部闭式学习可以成为快速更新路径；是否在通用表征学习和长程信用分配上全面替代 BP，仍须实际证明。

首批交付基线 `c185339` 相对起点推进了七个提交，包含 **1,438 参数的持久化紧凑数值 stem**，并保留 0.1B、0.5B、1B 四维格点参数场。两种表示承载同一组已知结构化规则；增加格点数量提高离散精度和可寻址存储容量，不等于增加语义知识。紧凑实现已有真实参数读取、局部编辑、冷加载和状态回放，尚未建立通用语言、图像、音频能力或生产 Cell owner 接入。

## 2. 版本与覆盖

完整枚举两个仓库远端分支、所选主线/候选树的全部路径；语义审阅集中于直接相关的 Cell、表示、轨迹、学习、Circuit、HCSN 和 PoN 组件。未声称逐行审查全部历史分支，也未把路径数量作为完成度。

| 来源 | 固定身份 | 实际含义 |
|---|---|---|
| Hepta 初始 main | `52232ed6968dfb1ab94af122ea11f635ae7b2725` | 21,817 路径；初次审计与22项原始测试的基线 |
| Hepta 首批交付基线 main | `c185339f0bdc1cfcd72ea3b63c2d217d32781984` | 21,858 路径；新增七提交、42个变更文件；本轮分支已快进到此版本 |
| Hepta 后续只读补审 main | `f28e1197b52d6351b4fd90cd3e5409912c761b93` | 较 c185339 新增10提交、104个变更路径；本轮对此增量读取源码与归档，未新增运行其模型测试 |
| Hepta direct-stem 发布回读 | `5e69c9d713231f8183bcbe9a71bac6103880fcf4` | 较 f28e1197 再新增12提交、46个变更路径；direct-stem程序和三档功能资格已入树，本轮只读并核对归档 |
| Hepta 最新固定 main 回读 | `0ee2e903989acacb471fdb183b163f6d6208fd88` | 较 5e69c9d7 再新增10提交、63个路径；0.1B会话续算和HIA两状态更新已入树，本轮核对30个源对象身份 |
| Hepta 远端 native 研究分支 | `5bea41b8d28afd51d25f4b23acca6108fb9d12d5` | PR #8817；闭式读出、轨迹和原生 Circuit 研究 |
| Hepta 本地 native 候选 | `8dc6df7b96685a56e9d7d95039458ccce7897680` | 另有 typed exact patch；读取时不能当作已推送 |
| Chain main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 41,872 路径；主线停在12月24日 |
| Chain 远端 paired readback | `7036395693dc3d8512d6fe15b41281c0254c8afe` | PR #1119，基于整合候选 |
| Chain 初次读取的 native evaluation | `6e783177b8915b060792d0016b2c1d700b6d6bdc` | 42,531 路径；V13 与真实 head 求值 |
| Chain 本轮已发布修复 | `1abac952215f75b797f7310232481ec464a22efd` | PR #1120；原生同源聚合、公开脱敏回读与V15发布约束修复；远端CI单独记录 |

初始远端盘点为 Hepta 5,922、Chain 435 个 branch heads。这是盘点时的快照。有关候选另有 HCSN stem PR #8819、Cell system PR #8815、共享 Encoder PR #8822，以及 HIA 分支；不能将它们累加成已经组合验证的能力。

首批七个新增提交都位于 HCSN foundation 研究目录。后续至 `f28e1197` 的十提交也只修改 HCSN 研究与工具路径，没有修改 production provider、owner、journal、生产 CAS 或启动组装代码。完整增量审阅和104项路径保存在 [main 增量报告](main_increment_f28e1197/hepta_main_c185339_to_f28e1197_review.md)。本轮新增的 Chain 来源聚合模块已经发布到 `feature/chain-native-cluster-review-20261227-f83`，原V14发布为 `3a0fdcfcd6db255b7673aa4eede3fbf05effde34`，历史回执保留在 `chain_publication_receipt.json`。当前已普通快进发布到 `1abac952215f75b797f7310232481ec464a22efd`，Mac与GitHub回读一致，见 [V15发布记录](chain_v15/README.md)。两个main的最后固定点检查于2026-12-27 14:51:18 America/New_York确认仍为上表的主线身份。

## 3. 仓库实际进度

| 能力 | 来源 | 审计判断 |
|---|---|---|
| Cell 生命周期与候选受理 | `codex-rs/hepta-neuron/src/cell_types.rs`、`cell_update.rs` | 有来源、generation、预算和可训练掩码；候选本身不采用 live 参数 |
| 固定表征统计合并 | `head_learning_contract.rs` | Q48 整数 Gram/RHS、去重、契约与动作置换；主线原本没有跨表示 transport |
| 原生条件执行 | `codex-rs/hepta-intelligence/src/cell_circuit_route.rs` | 真实 router 求值和未选 child 省略，要求兼容 encoder/generation/width |
| 持久 Circuit | `codex-rs/hepta-automation/src/circuit_v2.rs` | 有界节点、边、轮次、激活和持久决策；不等于拓扑已学会 |
| 普通请求学习 | `hepta-agentd/src/state.rs`、`intelligence_invocation.rs` | 定义与测试存在；当前主线扫描未发现完整生产调用链 |
| 用户侧轨迹 | `hepta-memory/src/h7_trajectory_store.rs` | 明确 qualification-only；不能当作已部署 exporter |
| HCSN 参数场和编辑 | `tools/hcsn/foundation_20261227/` | 紧凑持久化数值模型、格点场、真实受保护编辑及冷加载；未建立通用表示学习 |
| HIA 数值执行 | `hia_field_operator.py`、后续 `hia_phase_operator.py` 与保留的 HIA/Core/ELF | 本轮重跑插值；f28e1197归档进一步包含有界完整phase step；全模型、事件骨干和学习集成分别核验 |
| 原生候选评估 | Chain `scripts/dev_native_head_evaluation.py` | 三个真实冷进程、Q24复算、未来/保持/后续使用及CPU成本 |
| PoUW与共识 | Chain 开发计划及 consensus-mainline 配置 | 可复用候选与回读组件；runtime、工作原语、公测与release未全部成立 |

主线 `submit_parameter_plasticity_v1` 的扫描范围内只有定义和生命周期测试；`AgentdIntelligenceInvocationProviderV1` 有 trait、Option 和配置入口，未见生产实现。七类家族、十一种角色、底层内核和已训练能力应分别核查。`CellDefinitionV1` 仍绑定 `SparseConfig`，角色清单不能证明对应内核已经训练和执行。

发布前的增量复核实际运行了 compact、admission、benchmark 13项测试，以及HIA子算子4项测试，均通过。13项测试覆盖小型checkpoint重建、真实drive编辑、冷加载、撤回、非法patch拒绝和坏候选检测；HIA测试运行189个合法整数输入及1,000个场坐标，最大Call/Risk误差分别为 `1.11456e-4`、`2.45516e-5`。这些是有限样本观察，完整大网格重建和远端7个trap未在本轮重跑。

增量审阅还发现 `COMPACT_CANDIDATE.md` 指向的历史 `compact_checkpoint/` 和 `results/compact_smoke_comparison.json` 不在固定Git树。这是 `c185339` 的历史缺口；后续 `f28e1197` 已补齐五个NPY chunk、manifest与比较JSON，最新状态已更新。本轮新的比较仍使用独立目录和新回执，不改标成历史数据恢复。两份记录的compact正确性一致，完整step速度排序相反，尚不支持稳定的跨运行加速结论。

本轮已按现有源码实际重建两个小型checkpoint，并运行冻结比较，完整原始数据保存在 [compact_recheck/README.md](compact_recheck/README.md)。15份实际输入源码/协议与 `c185339` 一致，容差未改变。结果如下：

| 实现 | 参数数 | 场输入通过 | 轨迹通过 | 场最大误差 | 状态最大误差 | 场中位微秒 | 完整step中位微秒 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 直接analytic | 源码规则 | 1694/1694 | 56/56 | 4.44e-16 | 1.11e-16 | 54.024 | **686.530** |
| 持久化compact | 1,438 | 1694/1694 | 56/56 | 5.3644e-8 | 9.5677e-8 | **39.548** | 759.948 |
| 5×5×5×5 smoke格点 | 62,633 | **300/1694** | **8/56** | 0.0343671 | 0.0219516 | 2275.602 | 2876.137 |

compact 的场计算较快，但完整step中位时间为analytic的 **1.10694倍**；本轮不支持其完整step加速。小网格的1,394个场失败、48条轨迹失败原样保留，不能据此推断未重建的三档大网格结果。每种实现进行5,082次场计时和2,688次状态更新；比较函数计时34.604秒，CLI墙钟35.970秒。实现按固定顺序执行，进行了预热，没有清空缓存或独占CPU，因此这是该环境的一次可复现观察，尚不构成跨设备性能排序。

### 保存的实验与负结果

远端 native 报告记录了合作 Agent 的8个 smoke、64个训练工具请求，以及七组比较中的208次实际后续调用。这是受控方法开发，不是独立用户群。原 Codex CLI 两次捕获启动失败保留在记录中，最终 producer 是合作 Agent 选动作加独立 subprocess collector。教师推理总成本未知。

V1/V2 的若干候选提高新任务却损害保持任务，因此返回 NoUpdate。V4直接补丁在受控工具语法中后续执行32/32，但简单词法对照也满分。这证明有限语法和精确补丁运行，不能外推开放语言优势。

Circuit 在 MASSIVE 派生面板上真正省略80%的 child 调用；learned router 正确数512/2318，低于 pooled 的530/2318，因此未采用。2,318个翻译实例对应232个原始来源，不应计为2,318个独立任务。276次 driver 调用与慢结果保留；内部 router 复用的改善也没有自动转化为稳健端到端加速。

### 后续 main 的数值进展与架构修订

固定增量 `c185339 -> f28e1197` 新增了紧凑制品、稀疏规则残差、独立 plant 任务、预算策略和有界完整原生 phase step。此处为源码与归档审阅，新增运行测试数为0；原始执行记录的来源与本轮重跑记录分别保留。

- 三状态数值 phase 的原生路径已有表访问、32次隐式二分、边界松弛、恢复更新和typed输出，轨迹归档报告7条×256步，共1,792次native调用。原始回执为相同baseline/candidate ELF的 `unchanged`，`adopted=false`；完整foundation native、独立native refinement和runtime slot变更均未成立。
- 新预算策略为1,762参数。16个冻结plant场景上，平均成本从零动作的0.1689762863降至0.1680906696，约改善0.52%；配对结果4胜12负，中位差+0.0306118456，原始报告没有质量批准门。执行合格与实际收益需分别判断。
- 三个稀疏残差规则增加60参数、9个buffer，形成1,498参数组件，并保留局部保持、冷加载及撤回。生产owner采用仍需独立接线。
- 主线现将完整干细胞候选转向既有RSI分支的两状态事件/latent HCSNStem；其input projection、逐层drive/time/gate/out、共享hidden和typed heads更接近完整基座需求。三状态数值phase适合作为专用算子。固定 `f28e1197` 下新 `direct_stem_20261227` 仅有三个上游源码，文档提到的纯解析赋权变体及其程序和制品尚未完整入树。此判断仅对应这个固定head；最终固定回读 `5e69c9d7` 已关闭程序与资格制品缺失问题，详见下节。

归档与精确路径见[增量报告](main_increment_f28e1197/hepta_main_c185339_to_f28e1197_review.md)。不同状态方程的执行结果、训练工件和性能不交叉归属。

### 较早 main 回读：直接赋权事件骨干已发布

这次较早固定回读的 main 为 `5e69c9d713231f8183bcbe9a71bac6103880fcf4`。相对f28e1197新增12提交、46个路径，全部位于HCSN研究与direct-stem工具目录；Chain main仍为 `660e56d`。本轮解析21个固定来源对象及三份完整资格JSON，核对7项实际UTF-8 SHA256和三档shape/参数总数；未重新运行三个大模型，也未下载或重新哈希保存在Pocket4的GB级NPY与GPU原始NPZ。完整身份与读取范围见 [FINAL_MAIN_READBACK.md](main_increment_5e69c9d7/FINAL_MAIN_READBACK.md)。

| 直接赋权事件档位 | 实际参数 | 归档功能门 | 单列CPU/GPU诊断 |
|---|---:|---:|---|
| 0.1B | 100,824,092 | 18/18 | 通过 |
| 0.5B | 503,687,196 | 18/18 | 通过 |
| 1B | 996,692,508 | 18/18 | 通过 |

构造器和消费者已实际发布，采用DCT基、固定排列/缩放、解析偏置与坐标探针生成和消费完整F32权重。冻结输入为4×6×32的数值序列，七个四维head是坐标探针。三份报告均为 `semantic_quality_claim=false`、`NDU_quality_claim=false`、`calibration_claim=false`、`production_admission=false`。因此功能程序和有限数值资格的缺口已关闭；语义、全费用收益、长期记忆及生产采用仍按对应任务验证。这组直接赋权事件制品、下节原RSI训练制品、四维数值格点分别保留身份。

三档历史GPU记录绑定v1资格器。当前v2新增失败收尾和原始数组保留，归档记录12项测试通过、真实CPU smoke成功，以及完成前向后注入异常的失败结果；失败保持 `failed/false` 并保留traceback和已有raw数组记录。它没有把历史GPU运行重新标成v2，本轮也没有重新执行这些测试。

### 最新 main 增量：会话续算与两状态原生转移

最终回读 main 为 `0ee2e903989acacb471fdb183b163f6d6208fd88`，较 `5e69c9d7` 又增加 10 个提交、63 个路径，全部位于 HCSN 研究或 direct-stem 工具目录。新增情况及本轮 30 个 Git blob、16 项 session 源码绑定核对保存在 [main_increment_0ee2e903/README.md](main_increment_0ee2e903/README.md)。

0.1B 直接赋权事件骨干现在有版本 1.2 的本地续算归档：同一 Pocket4 CPU profile、3+4 个数值事件、三个独立消费者进程，恢复后的 hidden、七类 head、b 与 ready 共 10 类输出记录为 dtype/shape/C-order 字节完全一致。16 项原始测试通过，10 类身份或游标变更被拒绝；198,326 字节状态快照绑定模型、consumer、head、generation、编码与数值配置。当前 v1.2 明确绑定 reporting-v2 的完整 11 项源码；此前 v1/v1.1 原件和缺陷修正记录仍保留。它支持同一数值 profile 的研究本地状态续算，未验证编辑后 head、0.5B/1B 重启、GPU 恢复、分布式 owner/fencing 或长期语义记忆。

新增 HIA 模块执行原两状态 event-stem 的有界 Q24 仿射更新 \(b'=d_b b+g a+r_b,\ a'=d_a a+r_a\)。已保存资格记录覆盖 12×512=6,144 个状态步、12,852 次原生标量调用，整数参考逐步相等；两状态对 Float64 递推的最大误差约为 \(1.33835\times10^{-6}\) 和 \(1.27452\times10^{-6}\)，低于源特定统一界 \(8.69234\times10^{-6}\)。本轮重新解码并核对了 13,800 字节 ELF 的身份，核对当前 Python qualifier 已使用显式检查且没有 assert AST 节点，并读回优化模式与旧输出覆盖的两项拒绝记录。

这一模块与本轮跨表示运输使用的固定 signed Q24 仿射行是不同制品；也不同于三状态 phase 的 MovingImplicit profile。主分支仍在外部完成 dense matrix、normalization、通道、gate 与 head，service 的 baseline/candidate 相同且 outcome=unchanged。上述数字来自固定 main 的已保存执行，本轮只做源码、身份、记录一致性和误差常数核对，没有重新执行这些模型或原生轨迹。production provider/owner 接线及三档语义/NDU 资格状态未由这 10 个提交改变。

### 共享骨干的固定分支补审

进一步读取原RSI分支 `143a05e75e0c2bc3bb2b7d23196316dff5968eb0`，对32个固定源码/报告对象核对身份与阅读范围；本轮重新计算参数数目和若干指标变化，未重新下载GB权重或运行其历史训练。完整对比见 [RSI_STEM_COMPARISON.md](main_increment_f28e1197/RSI_STEM_COMPARISON.md)。

| 事件/latent骨干档位 | 层数×宽度 | 实际参数 | 首轮TEST预测标准化MSE |
|---|---:|---:|---:|
| 0.1B | 24×1024 | 100,780,041 | 0.812991218 |
| 0.5B | 30×2048 | 503,599,113 | 0.668074726 |
| 1B | 38×2560 | 996,582,409 | 0.721504038 |

这三档是具有实际输入投影、逐层drive/time/gate/out矩阵、完整hidden及typed heads的事件模型，与四维格点参数场是两组不同制品。它们更贴合共享Cell骨干的接口需求。首轮三档预测仍都劣于persistence的0.134104873，Value MSE也都劣于训练均值基线；100M的head-only预测又优于同尺寸all。

后续预测residual为冻结主体上的FP64 ridge，取得了局部平方误差改善，但100M已编辑主体相对初始化主体的标准化MSE仅改善约0.0666%，500M方向相反。72系数current8+lag1探索对照在原单位MSE和MAE上优于100M residual；该对照是在查看早期DEV后进行，保留其探索身份。1B完整all/init对照、六臂真实worker TEST评分和在线决策净收益仍未完成。

训练阶段应区分：主体路径未调用训练autograd、跨层BP或BPTT，却使用显式CE/MSE局部导数、固定入射状态的有限差分、列块ridge和完整前向接受；worker退出概率头采用Newton IRLS、预条件CG与line search，存在logistic梯度和曲率。另有独立信用方向诊断调用全目标autograd，未写入历史权重。现有证据支持局部学习路径真实存在，尚未给出相同能力、相同全部成本下优于BP的比较。

因此，共享骨干优先复用事件/latent HCSNStem；数值phase和compact承担可验证的专用算子。这个选择依据结构完整性、接口复用和现有执行证据，质量与规模的最优性继续由对照任务决定。其仿射扫描要求同层rate不读取旧boundary，固定输入下的局部收缩也不覆盖整个多层反馈系统；长期知识需另设记忆机制。

## 4. 在线训练与新的基座

```mermaid
flowchart TD
    A["用户可见Agent交互"] --> B["本地来源、动作与实际结果受理"]
    B --> C["版本化表征和局部Cell学习"]
    C --> D["冻结候选与独立任务评估"]
    D --> E["owner采用与真实后续执行"]
    D --> F["NoUpdate保留原状态"]
    E --> G["增量收益与完整成本记账"]
    E --> B
    G --> H["Circuit调整及共享基座整合"]
    H --> C
```

记录应包含 episode、原始任务簇、教师/工具/环境版本、可见输入、动作及参数、工具结果、outcome、时间、授权用途、撤回谱系和成本。不要假定能读取教师内部推理。不同 tokenizer 的 logits、不同架构的权重不能直接混合。教师自述成功也不足以构成正确标签。

更新分三种速度：快速更新固定表征上的 action/value 读出、关联和局部参数；中速修复状态缺失、表示别名、adapter与路由；慢速将多 Cell 已验证的互补行为整合进公共 stem。慢路径需要跨任务表示学习、长时信用分配、遗忘控制和独立泛化评测，不能用局部 head 通过代替。

异构教师的长处通过任务条件下的选择与行为蒸馏汇集。相同输入表示对应冲突动作时，确定性读出不可能同时精确满足两个目标，应补充缺失上下文、保留不确定性或拆分专长。无条件平均教师会稀释强教师。

仅观看教师轨迹还存在分布问题：Hepta开始独立行动后会访问教师日志没有覆盖的状态。需要受控执行、后续纠错与结果反馈，把这些状态加入学习；[DAgger（AISTATS 2011）](https://proceedings.mlr.press/v15/ross11a.html)处理的正是动作改变后续观察分布这一模仿学习困难。不同架构的教师则适合在共同任务上的输出与结果层面整合；[FedDF（NeurIPS 2020）](https://proceedings.neurips.cc/paper/2020/hash/18df51b97ccd68128e994804f3eccc87-Abstract.html)给出了异构模型经集成蒸馏融合的既有路线，但其分类实验并不证明本项目的长程Agent或新foundation能力。

一个有很多节点的工具网络，与一个能够迁移到新任务的新 foundation model，之间还差共同表示、可组合状态、跨模态接口和能力整合。新架构可以采用事件驱动的连续状态与专用输出模块，是否必须自回归应由输出任务决定；换掉输出形式不自动解决表示学习。


## 5. 无 BP 局部学习与跨表示运输

固定表征矩阵为 $X$，动作或价值目标为 $Y$，读出为 $W$。二次目标的解满足

$$
(G+\Lambda)W=H+\eta,\qquad
G=X^\top X,\quad H=X^\top Y,\quad\eta=\Lambda M,
$$

其中 $M$ 是先验中心、$\Lambda\succ0$。这一步能够通过线性求解完成，无须向固定表征反向传播。保证范围是该二次目标；新表征、非线性状态和长程行为的学习仍需另行解决。

本轮 `tools/cell_learning/transport.py` 增加声明式仿射映射，使用附加常数坐标表示 $Z=XT$。数据矩运输为

$$
G_c=T^\top GT,\qquad H_c=T^\top H.
$$

接口要求源契约匹配，且 objective、action 轴、target units、generation 相同；这些检查绑定声明，不能鉴定两个编码器的语义等价。运输后的数据矩先去重合并，再加一次 global prior。局部先验改写到 canonical 坐标时必须使用 $\Lambda_c=T^\top\Lambda T,\ \eta_c=T^\top\eta$。非正交映射下，两边直接保留同一 $\lambda I$ 会改变问题。完整可逆坐标等价要求方阵可逆；降维映射只代表受限模型族。

实际ridge求解与量化界接口只接受 `squared-error`；其他目标标签可以参加纯数据矩运输，但不能被误解释为该二次目标的解。独立复核发现的迭代器预消费与混合bool类型提升问题已修复，回归测试在原V1产生预期失败；V1与修复后的V2证据分别保留。V2的17项测试和16个固定seed均通过；48行、两个已知坐标客户端的集中式系数最大差为 `4.02456e-16`。这是数值正确性结果，不是基础模型质量或全流程训练速度比较。

**数值语义明确分开。**Q24 源特征与 Q24 映射相乘后，保留未舍入 Q48 特征，对应 Q96 Gram、Q72 RHS，使用独立 rational moments 命名空间。整数运输可与同语义逐行 replay 精确比较；之后的 Cholesky 求解仍使用浮点数。它不能冒充原 Rust V1 Q48 统计或已落地原生跨表示训练。

回到原生 Q24 行的对照路径采用**向零截断**，并检查范围。量化与运输不交换：局部整数行 `[0,3,3]`、`[1,1,4]` 有相同计数、一阶和二阶矩，经乘以 $1/2$ 再向零截断后，平方和分别为2和4。因此不能从原矩恢复任意逐行截断后的矩。

对于 $d$ 个非偏置特征，逐行截断误差上界 $\epsilon=\sqrt d/2^{24}$。若行范数上界为 $M_z,M_y$，样本数为 $n$，则

$$
\|\Delta G\|_F\le n(2M_z\epsilon+\epsilon^2),\qquad
\|\Delta H\|_F\le n\epsilon M_y.
$$

给定真实 prior 下界 $\Lambda\succeq\alpha I$，精确解满足 $\|\Delta W\|_F\le(\|\Delta H\|_F+\|\Delta G\|_F\|W\|_F)/\alpha$。实现返回条件数、求解残差及量化界；该界**不包含浮点求解舍入，也未实现区间算术的机器严格保证**。

### 可以严格说明的训练优势与容量条件

固定 $d$ 维特征（包含偏置坐标）、$q$ 个输出，接收一行样本更新 $G,H$ 需要 $O(d^2+dq)$ 次算术，统计内存为 $O(d^2+dq)$；一次稠密求解约为 $O(d^3+d^2q)$。这些量不直接随整个系统名义参数总数增长。端侧因此可以只维护被激活的少数head，并批量发送统计。这里的通信压缩只针对矩阵数值负载；本实现还保留去重sample ID，身份谱系的存储与传输会随样本数增加，编码器和教师成本也另计。

可行性来自三个可核查条件。第一，$\Lambda\succ0$ 使二次目标严格凸，正规方程有唯一解。第二，样本集互不重叠且目标与坐标一致时，各客户端的未正则化 $G,H$ 相加，恰好等于集中数据的矩；把同一先验计入每个客户端会把先验强度乘以客户端数。第三，$W_l=TW_c$ 代入局部数据项和先验二次型，直接给出上述数据矩、先验精度和自然参数的运输式。无需凭经验平均不同坐标下的权重。

局部编辑的容量也有明确边界。将输出×输入布局写作 $U=W^\top\in\mathbb R^{q\times d}$。若保护键组成 $A\in\mathbb R^{d\times k}$，要求 $\Delta U A=0$，当 $\operatorname{rank}(A)=d$ 时只有 $\Delta U=0$；固定有限表示不能同时承诺任意新增知识与所有旧方向严格不变。对于新键 $K$、目标残差 $R$ 和 $A^\top$ 零空间的正交基 $N$，写入存在的条件是 $R=R(N^\top K)^\dagger(N^\top K)$，此时一个解为 $\Delta U=R(N^\top K)^\dagger N^\top$。因此冲突或缺失状态必须显式拒绝、增容或补充表征。该条件说明直接编辑为何适合局部可解问题，也指出基座升级不能无限停留在同一个head。

## 6. 高效 Circuit、放置与并发更新

Circuit 应由明确类型的状态接口连接：编码器、坐标及单位、动作轴、generation、数值格式、effects 和资源预算一致后，才允许传递数据。增加一条边须在独立任务中证明增量收益；共激活、相似名称或共同教师只能产生候选边。

路由先采用有界 top-k、deadline、激活次数与消息字节预算，并保留可用回退。频繁交换状态的 Cell 应尽量放在同机或同一低时延域，跨网络发送有界状态或事件，避免逐 token 远程扇出。拓扑优化比较独立专家、固定路由、学习路由和 oracle，并记录省略调用是否改善真实端到端时延与成功率；现有 router 低于 pooled 的负结果继续作为基线。

参数采用应绑定 parent generation，以 CAS 防止两个候选覆盖同一代。parent 已变化的候选需要重算或重评；只有相同坐标、目标和数据去重规则下的充分统计才可按明确规则重合并，不能直接相加任意旧版 delta。

拓扑的优化目标可以写成期望任务收益减去被激活Cell的计算、边上传输、排队、失败恢复与训练验证成本。每条候选边的边际收益应在同一冻结任务面板上与删去该边的Circuit比较；共同激活不足以识别因果贡献。删除负净收益边、合并高度重复的功能、拆分冲突上下文，可以构成组织生长规则，但尚需真实长期负载验证。若各用户任务高度重复，新增用户主要增加成本与重复样本，节点数本身不提供单调收益保证。

组织形成的可测目标是稳定分工、互补调用、故障恢复和正的净收益。节点增长本身不算组织形成。[DDOME（NeurIPS 2025）](https://proceedings.neurips.cc/paper_files/paper/2025/hash/03bb44eceb94537ee2e2f00a8dca60b1-Abstract-Conference.html)支持联合学习 router 与专家的专门化方向，但其分类任务结果不能代替 Hepta 的长程 Agent 验证。

广域网训练方面，[Decoupled DiLoCo（Google DeepMind，2026-04-23）](https://deepmind.google/blog/decoupled-diloco/)已有跨地域、低通信和故障恢复的实际训练证据。它支持将同步成本高的训练过程按计算域解耦；这些数据中心实验并未解决开放用户的身份、轨迹质量、PoUW激励或本项目的无BP表征学习。

### 条件路由何时优于单一教师

本轮给出完整有限条件推导和合成实验，见 [circuit_selection_theory/README.md](circuit_selection_theory/README.md)。设决策前可观察的 \(K\) 个域、\(M\) 个固定专家和未来域权重 \(p_k\) 已冻结；每域有 \(n_k\) 个独立component，每个component具有全部专家可比较的有界损失。域内未来分布保持不变时，经验最优路由满足

\[
R(\widehat\pi)-R_{\rm cond}^{*}
\leq B=\sum_kp_k\min\!\left(1,\sqrt{\frac{2\log(2KM/\delta)}{n_k}}\right)
\]

的概率至少为 \(1-\delta\)。同一component内的专家结果可以相关；复制记录和新增别名不会增加有效 \(n_k\)。仅观察用户选中的一个教师，通常还不具备这里要求的全信息反馈。

令互补优势 \(\Delta=R_{\rm global}^{*}-R_{\rm cond}^{*}\)。有限专家下，\(\Delta>0\) 的充要条件是：所有正概率域的最优专家集合没有共同成员。加入实际域识别错误上界 \(\eta\) 和以同一损失单位计量的完整增量成本 \(C\)，\(\Delta>B+\eta+C\) 是获得净优势的充分条件。采集成本按事先声明的实际部署量摊销。对未截断的平方根上界，在各域采用正样本量、忽略整数和最低覆盖约束的连续内部优化中，每域完整评价成本为 \(c_k\) 时有 \(n_k\propto(p_k/c_k)^{2/3}\)。带截断、最低覆盖或整数约束的实际分配须另行求解。

新Mac合成实验固定4域、3专家、16种子、5个前缀，保留131,072个component和393,216个损失值。条件oracle风险0.1575，最佳全局专家0.32；n=8时有一次实际路由风险0.3275，另有三次增加样本后风险反转。n=2048时16个种子均选到条件oracle。全部80次结果和六类明确反例保留；根线程已从原始CSV独立重算全部选择、风险、界和充分条件。实验没有训练模型权重，也不提供真实用户独立性证据。

### 仅观察被选教师时的学习条件

真实用户通常只产生当前选中 Agent 的结果。新增 [partial_feedback_selection/README.md](partial_feedback_selection/README.md) 将这一情形单独建模：固定任务域与教师版本，每域独立 component 数 \(n_k\) 事先固定，损失在 \([0,1]\)；真实随机分配满足 \(\Pr(A=m\mid X,L)=\pi_{km}(X)\)，且已知 \(\pi_{km}(X)\ge\rho_{km}>0\)。这里 \(L\) 是全部潜在教师损失，条件明确要求分配不依赖未观测的结果；自然用户选择并不自动满足它。

只观察 \(X,A,\pi_{kA}(X),L(A)\) 时，逆倾向加权量 \(Z_m=\mathbf1\{A=m\}L(A)/\pi_{km}(X)\) 对教师平均风险无偏。将每个样本均值投影到 \([0,1]\)，在所有域和教师上同时成立的误差半径可取

\[
r_{km}=\sqrt{\frac{2t}{n_k\rho_{km}}}+\frac{t}{3n_k\rho_{km}},
\qquad t=\log\frac{2KM}{\delta}.
\]

按各域投影均值选择教师，概率至少 \(1-\delta\) 时，其相对条件 oracle 的超额风险至多

\[
B_{\rm IPW}=\sum_k p_k\min\!\left(1,2\max_m r_{km}\right).
\]

证明完整展开中心化矩母函数、\(1/3\) 常数、联合界、均值投影及经验最优比较。真正正的条件覆盖率决定可学习性和方差；仅有各 Agent 在全体日志里都出现过，不足以保证覆盖。文档给出两个可见日志分布完全相同、最佳教师相反的世界：无论日志量多大，任何只看这些日志的教师选择器，至少在一个世界的期望超额损失不低于 \(1/4\)。

最后均值投影与提前截断逆概率权重是不同操作。若固定截断上限 \(C\)，必须计入至多 \((1-C\rho)_+\) 的偏差；保留的二教师反例显示，忽略此项会在无限样本下选错教师。观察到的经验互补差距也有可用的同一数据界：若 \(U=\sum_kp_k\max_m\min(1,r_{km})\)，则真实最佳全局教师风险减去所选路由风险至少为 \(\widehat\Delta-2U\)。转成净收益仍须扣除实际额外教师调用、验证、探索质量与延迟损失，以及事先约定的成本摊销。

这份交付是标准 IPW 方法在当前有限类合同下的完整推导和独立文字复核，没有新增模型实验、付费教师调用或已部署随机采集器。可使用获准的影子评价或预先设计的随机分配来满足合同；被动收集用户自主选择的日志只能直接支持其覆盖范围内的行为学习。基础方法来源为 [Dudík 等，ICML 2011](https://icml.cc/2011/papers/554_icmlpaper.pdf) 和 [Swaminathan、Joachims，ICML 2015](https://proceedings.mlr.press/v37/swaminathan15.html)。

### 有延迟的反馈 Circuit 稳定性

新增 [circuit_gain.py](../../tools/cell_learning/circuit_gain.py) 对声明的非负分块Lipschitz矩阵 \(A\) 和正权重 \(w\) 做精确有理数检查：

\[
\alpha=\max_i\frac{\sum_jA_{ij}w_j}{w_i}<1.
\]

在外部输入、参数、拓扑和更新规则冻结、形成单一映射 \(F\) 的前提下，若 \(F\) 作用于非空、闭合、不变的乘积域，该条件给出唯一固定点。若每个坐标在任意 \(H\) 次更新内至少执行一次、读延迟不超过 \(D\)，滚动最大状态误差满足 \(M_{t+H+D}\leq\alpha M_t\)。若扰动后的实际迭代及所读取历史也始终留在该域，且每次更新的加权误差至多为 \(\varepsilon\)，则长期误差上界为 \(\varepsilon/(1-\alpha)\)。

完整推导、7项针对性测试及独立审阅见 [circuit_stability/THEORY.md](circuit_stability/THEORY.md)。检查器验证声明的组合代数，真实Cell的增益、不变域和调度条件须另行建立。HCSN跨阈值reset以及模式切换需要单独的hybrid论证；共享收缩度量本身不足以保证共同固定点。文档保留两个1/2收缩映射交替产生二周期的精确反例。

任务互补优势、反馈稳定性、通信与计算成本共同决定一条边是否值得接入。

### 持续编辑下的移动工作点与误差预算

固定参数的收敛结果不足以描述在线学习。本轮新增 [circuit_tracking/README.md](circuit_tracking/README.md) 的完整推导：固定有限槽位、共同闭合不变乘积域及同一增益界 \(\alpha<1\) 下，允许映射序列 \(F_t\) 随已采用的权重、输入或拓扑变化。令 \(p_t\) 为当前映射的唯一固定点，若 \(\|p_{t+1}-p_t\|_w\le\delta\)，任意 \(H\) 次 transition 覆盖全部坐标，旧状态读取至多落后 \(D\) 步，更新误差至多 \(\varepsilon\)，则对 \(L=H+D,\ t\ge L\)，

\[
e_t=\|x_t-p_t\|_w
\le\alpha\max_{t-L\le s<t}e_s+(H+\alpha D)\delta+\varepsilon.
\]

每个坐标最近更新时刻落在 \([t-H,t-1]\)，所有 mixed reads 落在 \([t-L,t-1]\)。因此启动历史不需要负时间固定点；乘积域保证各时刻读取的坐标能合法组合。系数是 \(H\)，同步执行 \(F_k\) 后也要与 \(p_{k+1}\) 比较。

令 \(c=((H+\alpha D)\delta+\varepsilon)/(1-\alpha)\)。滚动正超额包络 \(M_t=\max_{t-L+1\le s\le t}(e_s-c)_+\) 满足 \(M_{t+L}\le\alpha M_t\)，从而 \(\limsup e_t\le c\)。这不是单点 \(e_{t+L}\le\alpha e_t\)；交付保留一个满足全部假设、却违反该单点表述的精确延迟反例。若对共同域还证明 \(\sup_x\|F_{t+1}(x)-F_t(x)\|_w\le\nu\)，可取 \(\delta=\nu/(1-\alpha)\)。读取旧参数 \(F_{k-r}\)、\(r\le P\) 时，沿同一已定义映射序列的逐步 sup 界另产生 \(P\nu\) 的有效误差；版本延迟推论已证明，本轮轨迹没有执行这一情形。

本轮新运行保留 5 个符合假设的构造和 3 个违反公平性、有限延迟或有界漂移条件的反例，共 232 次 transition、240 行完整状态。同一作者的另一实现从保存的矩阵、索引和状态回放，1,989 项精确算术与一致性断言全部通过；[独立审阅](circuit_tracking/INDEPENDENT_REVIEW.json)另核对 12 项证明要点和制品来源，未重跑轨迹或模型。这些构造不是独立用户样本。

\(p_t\) 是所声明动力系统的工作点，不自动等同任务最优策略或 NDU 最优解。实际接入仍须核验真实 Cell 增益、域不变性、调度、坐标语义及全路径漂移界。HCSN 阈值 reset、任务突变与无限扩容需要另外的模型；当前结论给出了持续编辑的充分约束，没有证明真实任务净收益或 BP 速度优势。

### 可执行的仿射编辑预算

[有界仿射编辑准入器](circuit_admission/README.md)已将上述条件转成精确有理数实现。对固定盒域 \(C=\prod_i[-Rw_i,Rw_i]\)、同一共同增益上界、源与候选仿射映射 \(F(x)=Bx+b\)，全域变化量可精确计算为

\[
\nu_{\rm pair}
=\max_i\frac{|\Delta b_i|+\sum_j|\Delta B_{ij}|Rw_j}{w_i}.
\]

若目标长期状态误差为 \(E\)，状态读取延迟为 \(D\)、映射版本延迟为 \(P\)，相应的充分预算为

\[
\nu_{\max}
=\frac{(1-\alpha)^2E-(1-\alpha)\varepsilon}
{H+\alpha D+P(1-\alpha)}.
\]

分子为负时拒绝；非负时要求 \(\nu_{\rm pair}\le\nu_{\max}\)。实现同时核验源和候选的共同增益、普通盒域不变性，以及真实 \(\varepsilon\) 扰动下的盒域不变性；精确等号可通过。版本比较项 \(P\nu\) 不被误算成额外物理扰动。输入限定 1–64 个明确坐标、256 位以内的规范化有理数，拒绝隐式浮点、bool、未知/重排坐标、维度与合同不符。

作者新执行的 22 个有限检查组通过并完整保留；根线程另从保存输入枚举盒角点，独立重算 23 份实际准入结果、48 个角点及数据身份、余量与拒绝条件。最终回放显式拒绝 Python 优化模式；原先未记录运行优化标志的回放也保留，不把两次算术检查算成两个训练实验。

一个关键反例是：两次各为 \(1/4\) 的微编辑分别过关，但若都发生在同一次状态转移之间，实际暴露的 \(1/2\) 聚合变化必须拒绝。真实 parent/CAS、调度和历史版本管理仍需运行系统执行；检查器返回建议及不可变输入快照，始终保持 production_adoption=false。它已解决已知有界仿射模块的可计算准入条件，尚未连接真实 Cell/HCSN 或 HIA 路径。

## 7. PoUW：同源闭包与重复收益复核

Chain 新增 `scripts/dev_native_head_cluster_review.py`，在既有真实 native archive 回读之上生成独立的同源汇总。它按声明的 cluster、source event、outcome receipt 建立**传递连通分量**：A与B共享事件、B与C共享结果时，三者进入同一分量。分量跨 future/retention 即拒绝，避免通过改 cluster 名字掩盖重叠。

同一分量内，以事件、结果和 feature digest 的组合识别唯一 observation；别名不得带来额外权重，相同 observation 的目标或配对结果冲突则拒绝。先平均各分量内的唯一 observation 增益，再等权平均分量，用有理数保存增益。相同 features 但不同来源的记录不会仅因数值相同被合并。

保留的反例是给获胜行复制31个别名：V1 的计数规则能够从 `NoUpdate` 变成 `Selection`，新汇总的 future 等簇增益仍为 **0/1**，并报告31条重复记录。新脚本保留原 `V1 Selection`，不修改采用或奖励规则，也不把汇总升级为生产授权。

计划由输入身份和分组规则确定，不按观察到的分数分组；回读仍要求原 admission、冻结 plan 和原 native 记录一致。来源真实性、真实独立用户、计划确实事前冻结、风险预算及净有用性仍未建立。前后文件盘点一致也不是原子快照保证。成本目前沿用原冷进程总 CPU，未分配到每个簇，更未覆盖教师、通信和验证服务。

下一步应把**更新正确性、独立任务净增益、去重后的记账和网络采用**连成一条可回读链。任务来源相互独立、评测未被反复调参污染和收益覆盖成本，需要各自证据。

### 远端 CI 失败的实际修复与 V15 发布

已发布 V14 head `3a0fdcfcd6db255b7673aa4eede3fbf05effde34` 的远端读回有三个真实失败：一个 detailed-contract 作业拒绝非空根 README，两个 completion 作业在 setUpClass 因“original native stdout changed”停止，实际运行测试数为0。这些问题存在于其继承的基线，仍然属于本分支必须面对的失败；原始远端状态和本地重现分开保留。

仓库唯一开发计划和历史提交说明根 README 按 owner 指令保持为空；后续非空文本没有对应的撤销记录。本轮恢复精确零字节 blob，原 detailed-contract checker 保持原样。对已公开脱敏的 completion 日志，增加明确独立的 redacted-view-v1 reader：冻结整份公开日志及 manifest 身份，核对10个原始 export 片段的字节与偏移，保留私有原件 validator 和资格空间。原13项控制与新增10项一起运行，收集器精确要求23，原禁止跳过和错误计数的解析器不变。

源码检查点 S=`5d012b7f031e842dae9b8aab8b69414db271b92c` 精确改变12个路径，元数据直接子提交 C=`1abac952215f75b797f7310232481ec464a22efd` 只增加 V15 manifest/review。来源覆盖662→669，native/config inventory1691→1692；52个旧V2–V14文件和57个唯一冻结输入的身份保持一致。独立复核重新构建全部1692项 inventory，并完成14项固定源码与发布约束检查。

实际 S 上18项 V15和23项 completion控制通过；59项 boundary和43项 source-integrity控制在后来原样提交的候选字节上通过，其 receipt 仍保留 tested_source_commit=null。原 detailed-contract checker通过，报告18个module、39个typed operation和12个wire tag；26包/26成员的Cargo离线无依赖元数据读取通过，但没有完成依赖构建或全部target验证。只有源码没有元数据的发布被正确拒绝。最终 staged、push和 structure-only 检查通过，结构结果明确为 PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO。

缺失的固定 Git blob 和祖先历史经正常来源恢复，原失败记录保留。根代理再执行发布预检，以 ProfHepta 正常快进推送C，并从Git及PR #1120分别核对远端身份。完整说明、独立复核及新旧状态见 [chain_v15/README.md](chain_v15/README.md)。所有生产、私有原件、历史语义和整体资格仍保持 false；新提交的远端CI结果单独记录，不由上述本地通过结果代替。

## 8. 最新权重编辑研究的适用范围

检索截止2026-12-27。下表使用正式论文或作者主源；局部更新公式、训练阶段和评测范围分别判断。

| 方法与主源 | 对本项目的结论 |
|---|---|
| [ROME/MEMIT/EMMET统一框架，EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/) | 可复用关联写入与保持约束；依赖已建立的表示及目标，不能证明从零生成通用基座。 |
| [MEND，ICLR 2022](https://openreview.net/forum?id=0DcZxeWfOPt)；[MALMEN，ICLR 2024](https://proceedings.iclr.cc/paper_files/paper/2024/hash/f074097f6f186947726ef28819d589e7-Abstract-Conference.html) | 学习编辑器或聚合梯度产生的变化，不能归类为全流程无梯度。 |
| [WISE，NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/60960ad78868fce5c165295fbd895060-Abstract-Conference.html)；[AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | 分离公共/可编辑记忆、保护指定表示；保护有限锚点不等于所有行为保持不变。 |
| [M-ORE，ICML 2026全文](https://arxiv.org/html/2605.20273v1) | Eq.12为 $\Delta B=-\eta GP$，其中G是编辑梯度。附录E的额外开销明确排除 forward/backward；恒定历史开销不能解释为无BP。 |
| [StableEdit，ICML 2026](https://proceedings.mlr.press/v306/ma26f.html)；[Labyrinth and Thread，ICML 2026](https://proceedings.mlr.press/v306/wang26ki.html) | 支持研究归一化、累积约束和顺序编辑稳定性，不能消除表征漂移或有限子空间容量。 |
| [ChronoExpert，EMNLP 2026](https://aclanthology.org/2026.findings-emnlp.1823/) | 用上下文/时间路由保留不同有效期知识，提示相互冲突的目标需要可区分状态。 |
| [ALTER，2026年12月作者项目](https://lzrbit.github.io/ALTER/) | 先由gradient LoRA学习新任务，再无梯度修复遗忘。36秒针对130模块的CPU编辑，不含前置训练、统计采集和rollout；作者也保留机械选择规则表现相近的结果。 |

本项目最有依据的加速方向是让**局部可解问题**使用闭式或递推求解，并对真实能力学习保留必要的其他优化路径。声称替代 BP 前，需要统计完整更新链中的反向步骤，包括目标构造、编辑器预训练和表征训练。

## 9. HIA 的具体作用与成本口径

本轮在已有Q24插值复核之外，新增并实际编译、执行了一个有符号Q24仿射行：`z=1.5x-0.25y+0.125`。源码为HIA Core v8，20个操作，ABI为两个u64输入和一个u64输出；用偏移编码承载有界有符号数，明确输入范围、精确乘加、向零截断、输出范围和trap效果。源码、推导与复现入口见 [hia/README.md](../../tools/cell_learning/hia/README.md)。

| 执行记录 | 每个VM/native baseline/candidate臂 | 结果 |
|---|---|---|
| 原始冻结62个输入 | 46返回、16trap | 与固定Python行参考一致 |
| 独立追加3个输入 | 1返回、2trap | 与各自预期一致；不替换或重跑原62项 |

两次执行绑定相同ELF `61d21120d92fc43df6ad678ee4b3b1e2b960e6b67a7c24da1955472d7f60376b`，13,720字节，实际host为x230/Linux x86_64 SysV；Mac用于整理和数值回读。完整u64输入原始UTF-8、Core、workload、context、构建与求值回执、测量、ELF/object和成本账本均保留。原62项另有独立回读审阅；追加3项保留独立job及作者复核。打包只复核字节与归档，没有重新执行native。

追加案例的解释也经过修正：正越界输入虽有合法最终数值，仍须输入guards拒绝；负编码案例即使删去输入guards也会发生checked multiply溢出，不能据它单独证明输入guard的作用。原oracle旧字段保留字节，解释勘误见 [CANCELLATION_INTERPRETATION_V2.json](hia_transport/CANCELLATION_INTERPRETATION_V2.json)。未运行任何删除guard的native版本。

`core_admission` 与 `encoding_check` 回执为proved；额外申请的 `lowering_refinement` 为unsupported，原因是 `int.mul.checked` 位于该Safe Core之外。有限VM/native对应通过与全输入语义精化是不同证据。目标为artifact_bytes、baseline/candidate相同，结果 `unchanged`、`adopted=false`，没有slot变更或速度提升结论。

这关闭了**一条固定有界仿射行的HIA实现与有限原生对照**，尚未实现任意adapter、Q96/Q72矩运输、prior和ridge求解的完整native链。三状态phase已有完整有界step的后续主干归档，见第3节；它、这里的仿射行、两状态事件骨干分别绑定源码和记录，不能互相代替。

HIA适合承载typed Cell接口、事件调度、明确数值语义、状态更新、generation检查、候选应用和可回读执行。共同坐标下的值域和effects契约可减少异构设备差异；语义表示、跨任务信息和独立收益需要学习与评测提供。

两份完整成本账本以无损gzip保留，分别保存压缩与未压缩摘要，符合原有512,000字节blob门而不改allowlist。[INTEGRATION_MANIFEST.json](hia_transport/INTEGRATION_MANIFEST.json) 记录实际发布子集：上游DELIVERY_MANIFEST保留原包装身份，仅三个零字节文件传输锁标记未入Git，源码和实验数据没有省略。服务账本仍将部分外部模型/发现成本标为未知。

训练时间比较必须包含教师调用、采集与脱敏、编码、统计、求解、候选序列化、传输、独立评测、采用和后续执行，并分别报告CPU/GPU时间、墙钟、内存、字节与质量。一次矩阵求解或单次机器调用时间不能替代完整训练链的成本；摊销也需要事先定义部署量及共享成本分配。

## 10. 剩余 blocker 与完成条件

| Blocker | 可核对的完成条件 |
|---|---|
| 生产 trajectory exporter | 普通用户交互真实触发受控采集；来源、授权用途、任务簇、结果、撤回和成本可回读；失败轨迹保留。 |
| Provider与owner接线 | 请求→provider→学习候选→parent CAS→采用→真实后续动作完整运行；重试、并发过代和NoUpdate均保持状态正确。 |
| 原生跨表示更新 | 本轮显式映射在native端按同一尺度执行；prior、截断和溢出对照通过；未知或学习得到的映射另有配对锚点与泛化证据。 |
| Circuit组织与净收益 | 学习拓扑在独立任务中优于固定及pooled对照，计入放置、通信、失败和评测成本；节点增长时仍成立。 |
| 可识别的部分反馈 | 日志完整记录真实分配概率与实际结果，在目标上下文中具有条件覆盖；非随机自主选择与反馈缺失的偏差单独处理。 |
| 独立用户与PoUW | 去重且可验证的不同参与者贡献，经独立任务评估、采用和后续使用产生净增益；同源闭包不能替代来源真实性。 |
| Foundation的新表示 | 0.1B/0.5B/1B规模分别通过未参与设计的语言、多模态、长程任务及保留评测；证明新增可迁移表示，而非只扩大数值格点。 |
| BP总体替代 | 在相同数据、任务覆盖、能力、遗忘与完整成本口径下，包含表征获得和信用分配的非BP路径表现更好，并跨任务与规模复现。 |

本轮已推进受限跨表示矩运输、同源收益复核、全信息与部分反馈下的多教师选择条件、固定与持续更新Circuit的稳定性、精确仿射编辑准入和Chain真实CI失败修复，以及固定Q24仿射行的HIA原生实现，并保留真实数值对照、原始损失数据及负结果。生产学习闭环、开放参与及通用能力仍按上述完成条件判断；受控结果与失败记录均保留，后续工作以这些版本和完成条件为基础。
