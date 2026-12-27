# 剩余研究路径分类与 MEM／PRED／自适应图／多代改进器的增量审阅

## 1. 本次交付的范围

**本次将原剩余 7,867 个 research 路径全部做了可复算的文件类型分类，并新增 39 条有冻结源码身份的语义审阅记录：37 条全文、2 条明确行段。其中只有 9 条属于原 7,867 路径，因此该清单仍有 7,858 条没有这两轮 continuation 的新增语义审阅。** 其余新增审阅主要位于 `codex-rs/` 和 `docs/`，直接用于查明七职责的实际实现。

分类依据是文件名、后缀和少量明确的规划文件名。它不把源码后缀等同于原创机制，不把归档后缀等同于已冻结证据，也不把日志文件等同于真实运行。第一轮已完成的三个快照全字节核验保持原范围；本次没有重做或扩大那项声明。[第一轮范围](../AUDIT.zh-CN.md)

| 对象 | 本次固定身份或范围 |
| --- | --- |
| 主要源码 | `bf0c17bac93e3cabe991dc5b399316f579554117` |
| 原剩余清单 | `../evidence/REMAINING_RESEARCH.jsonl.gz`；7,867 路径、7,113 个不同 Git blob |
| 清单 SHA256 | `2e47d9f106d51e4197e8b4893f21d80578e7d9213871cf5d2d91bdb08641800b` |
| 研究计划及编号映射 | 仅这三份文档读取 `0fc628449318ca36b2a1622ef48d4d0d65b08423` |
| 新增源码读取量 | 39 个源对象的完整字节共 459,550 B；语义范围仍按逐项 ledger 区分 |
| 部分语义读取 | `model_worker_gated.rs` 第 1–526 行；历史回顾报告第 18–34、69–81、171–191 行 |
| 新训练、新任务评价 | 0；本次是内容审计、源码身份核验和小型算术核对 |
| Git ref | 未修改 |

`SOURCE_REVIEW_LEDGER.json` 列出每项 commit、路径、Git blob、SHA256、字节数、行数、URL 和阅读范围。`SOURCE_BINDING_VERIFICATION.json` 是实际从 Git 对象复读得到的字节核验。机器核验不能证明语义已读完；阅读层级是本报告明确承担的人工审阅记录。

## 2. 原 7,867 路径的分类

| 候选类别 | 路径数 | 能说明什么 | 尚不能说明什么 |
| --- | ---: | --- | --- |
| 机制源码／配置／证明候选 | 2,048 | 源码、配置或 SMT 文件后缀 | 原创、复制、自动生成及实际执行情况 |
| 理论与规划候选 | 1,144 | 文档或明确的 protocol／blocker 文件名 | 论证正确、计划已实现、结论被实验支持 |
| 数据、日志、模型和图表候选 | 4,439 | 结果数据、日志、数组、二进制或图表后缀 | 数据真实性、独立性、运行成功或模型有收益 |
| 历史冻结归档候选 | 12 | 压缩包、bundle 等容器后缀 | 归档内容及其冻结、来源、时序资格 |
| 类型仍未决 | 224 | 四类规则尚不覆盖的文件名 | 不能以默认成功或默认无关消除 |
| 合计 | 7,867 | 覆盖原清单所有路径 | 不构成全量语义审计完成 |

分类表保留每条原 Git blob 和原状态，并标出本批是否补读。`FAMILY_CLASSIFICATION.tsv` 按 162 个研究目录给出交叉计数；重复 Git blob 不重复计成不同源码发明。主要尚未补读目录包括 `wsp_continuation_20261225_3b67` 1,594 路径、`wsp_continuation_20261226_29b5` 584、`wsp_continuation_20261225_e044` 337、`wsp_fixed_c_terminal_305_controller_20261221_0b80` 336 和 `wsp_continuation_20261226_e044` 322。这里是待审范围计数，不是审阅结论。

初次检索曾将 `RSI` 匹配到 version/persistence 等词内，随后改成单词边界；文件名含 stem 也可能只是 filesystem。此类命中用于定位，未计入语义完成量。正式分类脚本不使用这些内容命中来判断“机制已实现”。

## 3. MEM：已有真实参数学习，原巩固消融仍需完成

### 3.1 数值模型、学习实验和记忆检索是三个不同层面

`memory_model.rs` 是实际整数推理实现：HMCELL3 二进制加载、Q12 隐层 hard-tanh、位输出、严格形状与 manifest 绑定，接已有 NeuronModelPort。它不是空类型声明。但这个后端明确没有未来预测头，`prediction_q24` 为零；不能把它的记忆输出当作 PRED 已完成。[数值 MemoryCell][memory-model]

`memory_cell_lab` 另有真实 SGD。输入是 32 维冻结词哈希特征，tanh 隐层连接两个四分类头，分别预测语义和过程标签。模型、控制臂、数据解析、报告和迁移代码均已阅读。它既不是固定答案查表，也不是通用语言记忆已成立的证据。[实验说明][memory-lab] [训练模型][memory-lab-model] [控制臂][memory-controls]

现有动态臂的具体边界：

- 初始一个 rank-8 cell；至多分成两个 rank-4 cell，按已知 domain 路由；随后至多再合并成一个 rank-8 cell。
- split/merge 是实际候选训练与 B 段比较，但一轮至多各尝试一次，代数至多到 3；不是持续扩展的结构发现或多代改进器。
- rank-8 与两个 rank-4 均为 320 个参数；rank-16 与两个 rank-8 均为 640 个参数。
- 各学习臂共享 8,000,000 的声明训练操作估计上限；这不等于实际 FLOPs、墙钟、能耗或完整系统成本相同。被拒候选的训练消耗仍被计入。
- 选择只用 Select；FutureA、FutureB、Retention 用于报告。合并重新初始化再训练，不能默认它是无损知识合并。
- `transfer` 导出参数、编码器身份、来源根等，不把训练实例标签作为推理输入。撤回时阻止依赖该根的 bundle；这证明的是阻止继续使用，不是选择性遗忘算法。[迁移代码][memory-transfer]

`generation_bound.rs` 是另一条实际的八通道召回路径：lexical、vector、entity、temporal、causal、procedural、contradiction/support、graph。它检查完整观察切片中的冲突身份、来源 generation、tombstone、支持／反对冲突和拒答条件。Graph 或 Causal 标签不自动建立因果推断能力；返回引用也不自动证明命题被引用内容蕴含。该适配结果仍为 DENY_ALL。[召回源码][memory-retrieval]

### 3.2 统计与数据的真实边界

解析器检查跨 split 的根与相同查询重复，并强制 Train < Select < FutureA < FutureB 的时间范围；“字符串不同的 root”不证明来源独立。内置 smoke 数据用四种症状词直接生成类别与程序标签，明确为 synthetic-not-a-build；其时间戳是生成字段，不能用作真实日历未来窗口。[数据代码][memory-data]

报告主准确率是**源根均值的等权平均**；语义／过程准确率、NLL、Brier、ECE 则按行汇总。这些估计目标不同，应保留区别。21 组两侧 Hoeffding 区间对应 7 臂 × 3 个预定窗口，要求源根独立、结果有界、评价臂及窗口冻结。动态臂可用独立 B 段选择，但不能把后续反复查看 FutureA/B 后的调整当作同一份未触碰确认。[报告源码][memory-report]

在每窗 200 个独立根时，该实现的单区间半径约 0.129744；等样本、未触及区间裁剪时，两区间分离要求观察差超过约 0.259488。因此“至少 200 根”是输入门槛，不能当作小效应检验功效保证。旧任务 2% 回退筛查使用点估计；不是统计保证的保留上界。引用蕴含精度仍为 null，production_qualified 和 superiority_claim 明确为 false。这些限制写在源码里，不能在汇总时删去。

**原 T3-MEMORY 尚缺的是完整任务流上的快／慢状态与巩固机制比较。** 现有 lab 没有实现快慢时间尺度的巩固门控，也没有证明顺序经验导致的遗忘、再次可学性和净收益。静态学习、split、迁移、拒绝撤回来源和恢复各自有价值，但验收对象不同。

## 4. PRED：不能概括为“全是零”，也不能把非零输出叫作已学世界模型

在已阅读的 MemoryCell 与 RR-SNN 固定 projection 后端中，prediction 确实是零。另一方面，`model_worker_gated.rs` 的实际数值路径是：输入逐坐标 gate → drive affine head 与 prediction affine head。prediction 权重与偏置是真实候选参数，CPU 代码执行 Q24、nearest-even 和越界拒绝；它可以产生非零预测。[gated 参考实现][gated]

该实现的限制同样具体：输入是预计算特征，不能执行 Transformer encoder；是 qualification-only、crate-private 的 CPU driver；内存字段主要计拥有的张量；batch 是标量 CPU 逐头执行。这段代码没有训练预测目标、确定未来标签的可见时间、校准多时域预测，或证明预测改善下游控制。本次读的是生产定义部分第 1–526 行，没有把其余测试全文计为语义已读。

`hcsn_qvi_trained_predictions.rs` 固定了 1,495 个开发样本、既有导出模型与 Torch logits 的 native 精度／argmax 对比。源码包含固定正确数与容差的回归断言。本次没有重跑该测试；这也是既有分类预测的导出一致性检查，不是新的未来状态学习或 RSI 验收。[HCSN 测试源码][hcsn-predictions]

下一步应复用这些真实数值端口，给 PRED 增加**明确可被未来结果证伪的目标**：到达时间、事件概率、状态转移或购买信息的条件价值。协议先固定预测条件、时域、允许记忆、标签到达时刻与 reset；分别测校准、预测误差和决策净效用。均方误差变小不推出购买决策更优，需保留 no-read／固定策略／已知模型参照并计入训练与推理成本。新协议不能复用已看过的 T1/T2/T5 评价批次来挑选预测方法。

这张表的源码状态固定在 bf0c17；后续任务分支的 worker→Neuron 竖切及 native generator 接入应按各自提交单独更新，不能由历史源码说明否定已经交付的新实现。

## 5. T3-GRAPH：已有可执行状态投影与候选契约，尚未等于学会拓扑

`CellStateSplitPlanV1` 允许 2–64 个子状态，检查严格后继 generation、唯一子身份／scope、完整不重叠索引分区。实际复制 temporal、activation、activity、threshold、eligibility，并绑定父 checkpoint、配置、目标和 body。来自语义 contract 时要求 recurrent/eligibility 为 Partition，optimizer 为外部 owner 的 Reset。它不训练参数、不选择拓扑、不发布 checkpoint 或路由。[Neuron split][neuron-split]

`cell_split_candidate.rs` 生成一个确定性二子候选，保留有限状态 mapping、资源与保留字段、外部评价摘要，状态为 RequiresIndependentAcceptance、权限为 DENY_ALL。`cell_split_topology.rs` 把语义 split 投射到现有 topology proposal，保留映射与依赖证据。这些是真实实现，适合作为实验的结构与迁移出口。[split 候选][split-candidate] [topology 绑定][split-topology]

两个小型数学核对说明验收仍须分层，结果在 `BOUNDED_SCOPE_CHECKS.json`：

1. 候选的**数值预筛**只在两子效用都低于 baseline 时拒绝，并检查 retention 绝对下限等。设 baseline=0、child-A=0、child-B=-8、retained=-1、resource-delta=8（按 Q24 编码），这些数值条件通过；若任务等混合且资源按一比一成本折算，净值为 -12。等混合和成本单位是此例明示的假设，不是推定的生产目标；摘要、角色和独立采用检查仍另外存在。此例只证明预筛不能替代联合净效用评价，没有执行 Rust 或制造正式采用。
2. 设两维状态 x=(1,0)，递归矩阵 W=[[0,1],[1,0]]，则下一状态为 (0,1)。若仅把状态分为两个子块并删去跨块连接，结果为 (0,0)。这不声称 Hepta 实际删除了这些边，而是说明**状态坐标复制本身不证明动力学保真**；参数、跨子消息和 optimizer 的变换必须另外说明和核验。

实际 owner 文档也很清楚：`CellSplitExecutionOwner` 未安装到 canonical Agentd startup，需真实 artifact CAS、Neuron state、Supervisor fence、独立 selection／FinalUse、CNS route CAS 和独立 observer。`ProductionTargetHostRuntime` 是接入槽位的组合器，当前 checkout 未连接所有真实 owners；blocked packet 不是生产证据。[Agentd owner][split-owner] [目标宿主适配器][split-host]

迁移 journal 已实现状态、eligibility、optimizer、cache、在途消息的绑定与恢复要求，包括拒绝不确定 publication 成功、目录 fsync 失败的处理等；文档明确这是确定性状态转移 reference，不能单独证明模型执行或目标宿主耐久性。[迁移说明][split-migration]

原 T3-GRAPH 应比较固定图与真实可学习／可选择结构，匹配参数量、训练、消息、搜索和迁移成本。运行时在预先存在的两条路径之间选择，是路由策略适应；新增边、节点、split/merge 并迁移状态，才是这里的结构候选。现有实验中的固定 domain 路由不能替代此比较。

## 6. 原 T4-RSI：有迭代协调核心，尚缺改进器本身的外推收益

`LearningIterationCoordinatorV1` 已实现 Experience → Dataset → Training → Evaluation → Proposal → Selection → NextUse 的有界顺序、前驱绑定、不可变已部署 bundle、预算、候选 lineage 与下一次真实使用的收据字段。NoUpdate 也要求独立 selection 和 retained-model next-use；不是任意失败后改标签成成功。恢复从 snapshot 重放校验，但防截短仍要求外部独立持久域。[协调核心][iteration-core]

`IterationLedgerV1` 有候选状态机、外部证据类型、候选上限和独立 actor 要求；不能把 generator 自己的描述当成 selection／promotion。它检查名字与记录关系，不会自行认证外部事实，也不产生“更好的改进算法”。[候选 ledger][iteration-ledger]

固定快照的字面调用点筛查发现：`LearningIteration*`／`learning_iteration`／`IterationLedgerV1` 在 artifacts crate 之外只命中 3 条 shadow-qualification API 测试引用。详细查询与结果已保存。这个筛查不能证明所有同义或动态生成的机制绝对不存在；结合已读 owner 边界，它不足以支持“真实产品已运行完整多代改进闭环”的主张。

规范明确区分元学习与固定优化器重复拟合：只有更新机制本身在任务分布上学习，并在未参与选择的新任务上评价适应效率，才支持 meta-learning。代码／参数／结构候选遵守同一外部目标、预算和采用边界；文档 state=closed 不隐含 implementation=closed。[SELF_ITERATION_SPEC][iteration-spec] [执行规格][iteration-execution]

原 T4-RSI 仍需固定、重置、继承改进器三臂，在相同任务执行体、反馈和从第一代累计的总预算下比较。改进器参数 ψ 应与被改模型 θ、暂态 x 和保存的经验 M 分开记录；继承臂必须说明到底继承了哪个对象。至少三代和一个后续任务族是拟议有限证据目标，不是无界 RSI 定理。[原计划][original-plan] [编号映射][crosswalk]

持续目录的 T4 是 NDU 信用实验，T5 是方向／幅度诊断；它们的实际结果不自动闭合 T3-MEMORY、T3-GRAPH 或 T4-RSI。本批也未重复对 T5 同批数据挑方法或重算能力评价。

### 两个容易混淆的术语

WSP 的 weight-cell 是固定表示和 argmax 规则下的**参数空间策略区域**：同一动作区域内，固定任务路径分布和预定逐动作成本可保持不变。它不是七个功能谱系中的一种生物细胞，也不说明表征训练、迁移、选择和验证成本为零。已有生成边界说明同样区分“没有调用 Actor.forward”与“没有矩阵运算”；解析表构图的计算仍需计成本。[weight-cell 论证][weight-cell] [生成边界][generation-boundary]

## 7. RR-SNN 研究目录补读：执行桥和恢复实验的准确含义

本批完整阅读该独立 crate 的 README、Cargo.toml、config、model、owner、repair 和 bridge 七份文件；Cargo.lock 仍不计全文语义审阅。[目录说明][rr-readme]

- owner 的模型是固定 8×22 Q24 矩阵，常数规则初始化，prediction=0；不存在训练好的 RR-SNN 参数更新。配置中的校准和 NDU 值明确标为 fixture。
- benchmark 源码确实调用现有 NeuronRuntime、journal 与独立 witness，预设 64／256／1024／4096 个实例，记录排队、运行、进程 RSS、journal/witness 字节、恢复与续跑。这里只证明可读代码的测量路径；本批未执行 benchmark，未获得新测量。
- repair 的 initialization intent 在故障 owner 之前执行固定输入推导；恢复入口要求明确的初始模式及外部固定摘要，文件缺失不会自动触发无锚点恢复。它是恢复机制实验，不是学习收益。
- bridge 的 `predict` 命令用已给 drive/prediction 重放 SparseCheckpoint，返回 anchors；名字不表示预测未来任务。真实 `tick` 才启动控制器给出的 Python backend，保留实际 backend_executed 字段，等待明确的 go 屏障。
- 该 bridge 把最低活跃比例设成 top-k=1、width=8 不可能达到的 100%，并检查输出 abstain=true、authority=false。它有意维持研究隔离，不能被引用为实际 agent 动作已被允许或已产生净收益。
- Python 程序、训练权重、真实任务数据和外部实验控制器并不在这七个文件中得到资格核验；本批没有补造它们。

[owner/config/model][rr-model] [owner 流程][rr-owner] [repair][rr-repair] [bridge][rr-bridge]

## 8. 直接对应原目标的下一步

| 稳定工作项 | 可复用的实现 | 下一项具体实验／接缝 | 完成时必须看到的证据 |
| --- | --- | --- | --- |
| T3-MEMORY | 实际 SGD head、来源绑定、transfer、撤回、持久状态 | 在新完整任务流中比较快状态、慢参数及明确巩固门；加入匹配容量和总训练预算的固定／重训对照 | 旧任务保留、新任务学习斜率、再次可学性、撤回正确、全生命周期成本；不能只报静态分类正确率 |
| PRED／CTRL | 双 Q24 affine head、现有 Neuron 特征与状态端口 | 冻结条件、时域和标签可见性，训练真实未来预测；将其接入固定价 VOI 或控制任务 | 校准、控制净效用、no-read／强固定基线、真实反馈与行为 propensity；参数训练和采用分开 |
| T3-GRAPH | typed split／topology proposal、状态分区、迁移 journal | 固定图／可学习路由／真实结构候选分开；按相同任务和累计预算比较，先定义参数和状态转换 | 每次选择前后图、模型、状态、消息和账本身份；失败／拒绝／恢复成本；后续任务收益 |
| T4-RSI | iteration ledger、协调 core、候选 generator 与独立评价边界 | 固定／重置／继承 ψ 三臂；每代先冻结候选和停止规则，再评价未用于选择的完整任务流 | 改进器的后续改进效率、负迁移、累计搜索／训练／验证成本、全部失败；跨代有效的统计约定 |

时序学习也已有可复用参考：`temporal_credit.rs` 实现时间、action、model、checkpoint、generation 和 Train split 的反馈配对，以及 routed／shuffled／scalar／no-eligibility 比较；`real_time_credit.rs` 分开奖励发生、状态响应、更新节奏与 eligibility 的时钟语义。前者区分包含未来数据的取证 transcript 与只允许冻结前缀的候选身份，不能把前者作为选择特征。后者的真实时钟和反馈可信性仍由外部 owner 提供。本次没有新证明其数值误差或重跑其科学对照。[时序信用][temporal-credit] [真实时间信用][real-time-credit]

这些是原计划的精化与实现复用点，不是新的“完成”标签。预注册应声明数据控制方和公开时序，开发者可见的后续数据不能自动叫独立确认。神经科学机制启发仍需通过这里的程序和任务实验；新增一个细胞名称不能替代可检验计算。

## 9. 新任务头的原 blob-size checker

本次以 `0de78184cdf6892155b0ca6e9b15789409c3c99c` 为 base、`9fcd7873c8584f1700a73e324d9572330e98a2fc` 为 head，从完整端点 tree diff 枚举 **546 个新增／修改路径**，实际运行原 `scripts/check_blob_size.py`：**exit=0、violations=0**，执行约 1.012 秒。checker 和 workflow 与此前冻结版本字节一致。该成功只覆盖 blob-size policy，不代表全部 CI 通过。

| 超限新增归档 | 字节 | Git blob | allowlist |
| --- | ---: | --- | --- |
| `t3/cloud/hepta_t3_artifacts.tar.gz` | 1,625,434 | `7b560e333a3137a2188ae9c57156545ff2667fd9` | 精确路径存在 |
| `t4/v2_local/hepta_t4_artifacts.tar.gz` | 1,056,481 | `e6ad291923316f8fbdb0460241d6258323b77c41` | 精确路径存在 |
| `t5/cloud/hepta_t5_artifacts.tar.gz` | 2,289,259 | `af19e2a909f885a462179c3c3b37d1133d257b67` | 精确路径存在 |

表内路径均相对于 `research/cell_system_continuation_20261227/`。T5 全包 SHA256 实算为 `f8b085a707c4c9d790f168fd095fdda8ae9a37ba0ec7986a8cc8866a4039b8c3`；完整三包身份、原 stdout／stderr、summary、checker／workflow／allowlist 在 `ci_9fcd7873/` 中。

GitHub compare 独立返回 45 ahead、0 behind、merge-base=0de78184；文件列表只返回 300 项，未把它当作完整路径清单。本地对象库是 shallow，`rev-list` 得到的局部 0/10 不能当完整历史；原 checker 使用精确 base/head tree，不受这个祖先计数差异替代。两种观察和边界均保留。

## 10. 离线复算与未闭合范围

在已取得相应冻结 Git 对象的仓库中：

```sh
python3 review_batch2.py --repo /path/to/hepta-private-ci --output /path/to/new-audit-output
```

默认读取相邻第一轮的原剩余清单和本目录 ledger；也可用 `--remaining`、`--ledger` 指定。脚本设置禁止 lazy-fetch，在缺对象时明确失败，不发起网络获取、训练或修改 refs。它生成完整分类、目录交叉表、源字节绑定、字面调用点及三个有限范围算术核对。重复运行使用不同的输出目录，避免覆盖冻结结果。

上述离线程序在两个独立输出目录运行两次，6 个输出文件全部字节一致：39 条源码绑定、7,867 条分类、9 条原清单补读、剩余 7,858，以及原边界下的算术结果。复算记录在 `OFFLINE_REPRODUCTION.json`。这不是两次独立训练，也不是新增任务成功。

初次源码绑定曾因 partial Git 对象库尚缺新增文档 blob 而中止；随后用已授权 GitHub API 的精确文本先核对 commit tree 中的 blob，再物化并回读，39 项才全部通过。该失败保存在 `ATTEMPT_STATUS.json`。原 checker 的首次对象预热超时也单独保留；没有把它当作 checker 失败或通过。

仍未闭合：原清单剩余 7,858 路径的新增语义审阅、相应历史分支与非 Git 私有实验源、原 T3-MEMORY／T3-GRAPH／T4-RSI 对照、学习到的 PRED 对真实控制的净收益，以及各真实 owner 的组合资格。索引、源码一致性、小型算术、测试代码、真实运行和独立科学收益保持不同层级。

## 源码链接

[memory-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-neuron/src/memory_model.rs
[memory-lab]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/MEMORY_CELL_LAB.md
[memory-lab-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/model.rs
[memory-controls]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/controls.rs
[memory-transfer]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/transfer.rs
[memory-retrieval]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-memory-retrieval/src/generation_bound.rs
[memory-data]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/data.rs
[memory-report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/report.rs
[gated]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs
[hcsn-predictions]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-neuron/tests/hcsn_qvi_trained_predictions.rs
[neuron-split]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-neuron/src/cell_split.rs
[split-candidate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-plasticity/src/cell_split_candidate.rs
[split-topology]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-plasticity/src/cell_split_topology.rs
[split-owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md
[split-host]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-operator-acceptance/CELL_SPLIT_PRODUCTION_ADAPTER.md
[split-migration]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-runtime/CELL_SPLIT_MIGRATION.md
[iteration-core]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs
[iteration-ledger]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-learning-artifacts/src/iteration_ledger.rs
[iteration-spec]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/docs/learning/SELF_ITERATION_SPEC.md
[iteration-execution]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/docs/readiness/SELF_ITERATION_EXECUTION.md
[original-plan]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0fc628449318ca36b2a1622ef48d4d0d65b08423/research/cell_system_audit_20261226/RESEARCH_AND_PLAN.zh-CN.md
[crosswalk]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0fc628449318ca36b2a1622ef48d4d0d65b08423/research/cell_system_continuation_20261227/EXPERIMENT_CROSSWALK.zh-CN.md
[rr-readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/rrsnn_v4/hepta/README.md
[rr-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/rrsnn_v4/hepta/native_owner/src/model.rs
[rr-owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/rrsnn_v4/hepta/native_owner/src/main.rs
[rr-repair]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/rrsnn_v4/hepta/native_owner/src/repair.rs
[rr-bridge]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/rrsnn_v4/hepta/rr_bridge_native/src/main.rs
[weight-cell]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_weight_cell_realization_20261222_0b80/WEIGHT_CELL_AND_REALIZATION_ZH.md
[generation-boundary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_root_policy_edit_20261222_a467/GENERATION_BOUNDARY.zh.md
[temporal-credit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs
[real-time-credit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs
