# Hepta Cell 系统审计、研究判断与 HIA 路线

日期：2027-01-02。固定审计提交：`19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0`；根树：`6fa365ad529bb96df4069c032a6810180d16c5b2`。

## 1. 三个核心判断

**Hepta 已有建设 Cell 系统的工程基础，真正的自主 RSI 和对现存 Agent 的全面优越仍需要端到端证据。** 已有类型化状态、可替换内核、共享编码、持久 owner/journal、受限编辑、独立选择和下一代采用机制。关键距离是让真实结果产生正确信用，改变实际参数或结构，经完整费用核算后，由下一不同任务使用，并让改进器自身跨代提高效率。

**干细胞采用共同协议加可替换内核。** HCSN 的可学习事件/连续状态、Phase/Pair/Gaussian 各自已声明模型下的belief/checkpoint、Program 与事实的离散状态按任务组合，共享版本、端口、时钟、编辑范围、成本和谱系语义。一个小维度动力学核不会自动承载语言、视觉、联合不确定性和程序进度的全部信息。

**先保留七个功能族，再按收益分化；框架采用增量重构。** 现有7 family、11 role、17个合法绑定足以组织当前研发。新增子类型由充分状态、时标、负迁移或同预算净收益驱动。保留 typed checkpoint、owner、journal、冷恢复和版本交接，补异构信用、共同预算、真实 outcome、状态迁移及 NextUse。

这延续唯一的[全局开发规划](../../../docs/DEVELOPMENT.md)：40模块职责、DecisionCell/Circuit/Organ、快运行与慢学习、共享底座及独立状态均已有设计。Laya 是早期可替换候选，不是永久依赖。本报告是研究审查与实现结果，不另立全局计划。HIA 数值实现、宿主生命周期和认知学习能力分别验收。

### 1.1 项目远景与“递归改进”的具体对象

Cell体系可以把感知、记忆、预测、决策、行动及学习变成可组合、可持久化、可替换的计算单元。其研究价值是降低重复编码和上下文搬运、让状态与信用有明确归属、允许按任务选择更新粒度，并通过HIA在真实机器上执行这些约定。共享特征、并行图和谱系本身不保证认知能力或资源优势；比较对象应包括具备同等信息、记忆、工具与自修改能力的现有Agent。

对已冻结的起始系统M和改进程序A，应分别判断后继M′是否更会完成任务，以及新改进程序A′在同一起点和预算下是否更能产生有用后继。前者是能力改进，后者才直接涉及改进能力的提升。自主来源、原owner采用、新任务实际消费与多代全费用表现还要连起来，才能把相应结果归于Hepta自身的递归改进。外部助手写出了更好的核或验证程序，属于开发贡献，不能算作Hepta已经自主产生一个改进代次。

现有NDU的System/Domain/Agent/Episode层次适合继续承担目标与费用语义。Cell提供可组合计算与可归因变化，不各自另立相互冲突的最终效用。直接权重编辑、解析更新、局部可塑性和梯度方法可以作为不同候选更新机制；采用哪种由可达参数范围、保持能力与完整成本实测决定。当前结果没有证明某一种编辑方法普遍取代训练。

因此下一项最有信息量的进展是完成一个已有资格内核的纵向学习路径，并用可替换基线验证其实际优势。动态分化、器官扩张和元改进应复用该路径的状态、费用、效果与采用语义；更多细胞名称或更长运行时间不能替代这条闭环。

## 2. 完整目录覆盖与深入审查范围

| 项目 | 结果 |
| --- | ---: |
| 固定主树条目 | 68,073 |
| 文件/blob | 58,436 |
| 按路径核验的目录树身份，含根 | 9,638 |
| 不同目录树SHA，含根 | 7,898 |
| 缺失/截断子树及身份错误 | 0 |
| 分页观察的不同分支名 | 6,112 |
| 名称含HIA的分支 | 349 |

[TREE_AUDIT.json](TREE_AUDIT.json)、[TREE_INDEX.jsonl.gz](TREE_INDEX.jsonl.gz)、[BRANCH_INDEX.jsonl.gz](BRANCH_INDEX.jsonl.gz)保存全部元数据。`python3 verify_inventory.py`重建全部目录树身份。分支分页非原子，没有展开6112个分支的全部历史。目录覆盖不等于逐文件语义证明或重跑所有实验。

[源码读集](SOURCE_READ_MANIFEST.json)列出固定源身份；[细胞读集](CELL_SOURCE_MANIFEST.json)单列31项、410,862字节，分为21项初始读集、6项当前核/族补读和4项既有统计研究。深入判断集中在Cell、HCSN、NDU、运行时和学习链。

主树逻辑文件约1.519GB：research34,118文件/906.8MB，codex-rs12,287/128.9MB，hia3,905/108.5MB，tools5,554/325.8MB。非空同blob重复组3511个，逻辑额外字节158,614,159；冻结参考和独立研究可能依赖这些身份，不能直接当作可回收空间或删除依据。

[发布前增量](PUBLICATION_DELTA_ZH.md)保留02947112的历史状态，并接续完整读取56d7be57的11份记录：19源组合已完成13命令/25测试，实际末态随dcf5832合入生产源码；prior reference R2与独立保存件reader已通过。随后完整取得的两份原归档确认，78-call native在导出接口断言处失败、实际native 0；48源/52测试迁移门在scoped_fix删除测试重导出后编译失败、selected tests 0。[原失败与后继修复核对](GAUSSIAN_FAILURE_RECONCILIATION_ZH.md)保留准确首错、原件身份、清理状态和最小候选。clock4仍待实际构建与七测试。增量不改变固定审计基线。

[主线迁移R1成功原件复核](migration48_success_review_r0/README_ZH.md)随后确认：固定48源、13条原命令、52个选中结构测试全部通过，原重导出修复保持；完整清单611项中只有这52项被选中。自有重复run在排队时取消。有限native78继续沿已有R4原运行接回，本次[排队时点观察](NATIVE78_R4_RUN_OBSERVATION_R0_ZH.md)不算编译或原生成功。更窄的单借用入口[静态备选](native78_export_candidate_r0/INDEPENDENT_REVIEW_ZH.md)已复核，当前不为相同面板另起运行。


[实测迁移源码晋升](migration48_promotion_review_r0/REVIEW_ZH.md)进一步核对了固定feature ec94583e的完整Neuron及实际依赖树。37个mutable文件（15替换、22新增）按原实测末态安装到生产源码路径，11个immutable保持；预期src/crate树分别为00931c3956d86f2ab497c52deda1699297828eb7和26c35805bb68ed547970e2636bf1a29bd541899e。完整37项一次机械晋升保留原13命令/52例的实际源码身份，未制造未经测试的中间组合。新增的是lineage、source-owned plan/payload、unissued genesis只读恢复和origin/fence接线；UnissuedGenesis仍拒绝可写owner，不扩大原Linux featureless结构资格。当前CALLERS和CI修订继续由实际集成门禁验证。

## 3. 七类细胞的真实开发进展

完整逐源证据见[CELL_SOURCE_AUDIT_ZH.md](CELL_SOURCE_AUDIT_ZH.md)。下表既有成绩来自固定仓库记录，本轮未重跑这些历史任务。

| 功能族 | 已有实现 | 下一项实际验收 |
| --- | --- | --- |
| PERC 感知 | 同一输入请求内一次shared encoder调用、不可变共享特征、类型化投影 | 缺失模态、跨域、漂移；共享底座加专用head对匹配预算独立编码 |
| MEM 记忆 | HMCELL3整数readout、冷加载、事实引用与恢复 | 情节干扰、冲突修正、撤销、replay和长期保持；零预测字段不能充当预测能力 |
| PRED 预测 | TemporalV2、Phase/Pair joint、Gaussian完整模型及joint、因果forecast | 编辑后同历史迁移、超过历史上限的有界表示、新轨迹校准和控制收益 |
| CTRL 控制 | Value/Decision/Planner/Router；native route、弃权和选中child执行 | 同根目标、同信息、完整费用下的选择性计算和多步规划 |
| ACT 行动 | prepare/infer/decide/commit、原截止、持久回执、异步worker、含费数值核 | 原预测→保持→动作→FinalUse→独立效果；丢确认与精确重试 |
| VERIFY 验证 | 角色/metric合同、结构检查、独立选择和结果读取 | 冻结评价、新任务与保持集、连续监测和真实效果观察 |
| LEARN 学习 | 三因子、分组调制、真实时钟credit、mask、候选、长期owner、七阶段iteration | kernel-specific credit改变参数字节、下一任务消费及改进器跨代效率 |

Control有四个主角色，其他六族各一个；Communication可附于七族，合计11角色、17个family–role准入组合。这不代表17个已训练模型，也不表示所有内核都能经同一角色包装执行。Mixed有Sparse、Temporal、TemporalV2、Program、PhaseBelief、PhasePairProgram六标签；Gaussian已有独立异步CellGaussianKernelV1 owner，同步step拒绝不代表缺少实现，但其bind_role当前明确拒绝，仍需沿异步owner补齐metric/decision adapter。Gaussian checkpoint19,512B包含2178 posterior words及1712B模型；PhasePairProgram保留16项joint和程序状态。

应复用的成果包括Current120固定B1/B2/B3及192+2模块、Gaussian owner193+2、46次forecast native、10,009次概率保持、4,095次含费保持、ACT R3的8,633次调用、F2真实研究采用/冷读/撤回、hazard-prior402次与D5选择器138次native。这些有限资格尚未组成自然任务多代净改进证据。

发布前主线增量已经推进Gaussian的source-pair、typed codec与source fence组合结构门，以及51条prior reference记录的数值与保存件资格；不能继续把这两项写成尚未启动。HCSN当前入口另有多Cell有界风险1,514项、完整原J的1,213项和联合后验295,265项检查。它们保留各自模型与执行身份，后验仍属研究消费者；四组保持投影的完整J对比并非全部改善。当前开发重点继续是原生参数变化、有效迁移、真实时钟、可写owner和下一任务净收益，详见上述增量。

失败也决定研发选择：固定语音rank-8验证失败，四个OOF方向上界均负；增加同域候选不能解除表示/可达编辑面限制。因果belief新面板153/192→156/192，但包含96镜像对；同信息事后Bayes172/192有不同保持约束，必须匹配合同后保留为强基线。全历史点态保护在d≥130378可冻结全部动作，持续学习需要明确的变化预算。

另按固定5a7c2c67完整补读了[NDU与HCSN最新进展](NDU_HCSN_PROGRESS_INCREMENT_ZH.md)的三份来源。已有视频V2实际完成两种模型、两个种子共四次训练；两个HCSN种子均优于复制末帧，并通过输入时序干预和同OS新对象state-only replay，MLP整体误差更低且梯度更新更快。六个测试capture是有限范围，不能把重叠窗口当独立样本。原Copy5也已有四进程、五路native和owner恢复；新可选前缀门的22例仅推进目录归约，单计划成本与新采用仍需实际验证。完整来源与计数见该补充；这些既有成绩不是本轮重新训练或新增native调用。


最新固定主线47fdfaeb的[增量复核](LATEST_RESEARCH_INCREMENT_47FD_ZH.md)确认：Selection20实际20项结构测试及五源接线、共享漂移Colab的918项有限资格、三份FUTURE原输入恢复，以及当前Colab image导入通路均已推进。signed OOF的有限步实数改善同时保留明确PCM16合同下全量归零的反例。Gaussian两条后继使用不同初始源状态，须比较原结果和末态后复用，避免重复实验；这些结果不替代真实NextUse和全费用净收益。

[当前LEARN/HIA接面补读](LEARN_HIA_CURRENT_INTERFACE_ZH.md)确认现有时间对齐信用、四时标及原生累计/投影/衰减/加权/响应/到期接口；下一步复用这些算术，补具体内核的真实信用来源和参数产物，连接原Agentd owner及下一不同任务。不能把声明向量或candidate digest直接算作有效学习。

## 4. 干细胞、充分状态与分化收益

共同Cell协议至少为：`kernel + parameter bundle + typed state + ports + editable mask + eligibility definition + cost model + owner/lineage`。逻辑Cell无需独占进程、数据库、encoder或完整大模型；共享底座和worker，隔离运行状态、读出、可编辑增量、缓存与信用。

按既有设计保留可承载任务所需信息的学习表征后端，与解析概率回路及事实/程序回路组合；具体共享底座、维度和适配方式通过匹配预算的任务评价选择。HCSNStem是有价值的学习基元，但几个状态不自动替代语义表示；Foundation能力仍要由相应输入信息、容量和学习机制建立。现有shared encoder约束同一输入请求内的重复编码，并未证明高维多模态基础能力，也不意味着不同输入或模型版本共用一次forward。HCSN精确scan要求同层速率由输入决定；若重新依赖同层前一状态，原结合律不能直接使用。模型duration不等于物理秒，不得改写截止与等待。

大量低维Cell的组合也可作为表征后端候选；其有效容量、可训练性和端侧成本需要与共享主干等候选在相同任务、信息和预算下实测。单核维度不能直接决定整个组合网络的能力上限。

相关预测需joint belief，历史耦合成本需计数/资源状态，程序目标需事件状态。仅在条件独立或充分性成立时可精确拆分；低秩、矩闭合或截断误差须传到价值与动作。

在本节预声明的加性效用与固定期限摊销模型下，两情境概率p、1−p，互补优势a、b，误路由ε0、ε1，额外路由成本d，一次性成本增量F1−F0，事前声明使用期限H，则对最佳固定算子的精确收益是

\[
\Delta=\min\{pa,(1-p)b\}-p\varepsilon_0a-(1-p)\varepsilon_1b-d-\frac{F_1-F_0}{H}.
\]

[文献与机制报告](NEUROSCIENCE_AND_SPECIALIZATION_ZH.md)给出证明和范围。本次864个预设收益表设置的精确有理计算：58优于最佳固定、2持平、804较差；303优于弱基线却劣于最佳固定。同信息、映射、成本的条件路由单体864项全持平。这是解析机制实验，不是训练过的Agent成绩，也不是一般NDU的分化收益定理。[结果](specialization_exact/results.json)

![分化净收益](specialization_exact/specialization_phase.svg)

因此可在七族内部发展快适应head、慢巩固记忆、多时标预测、费用敏感router和向量credit。继续增加类型前，要匹配容量、活跃计算、通信、迁移及生命周期预算；专家数量本身不是效能指标。

### 4.1 共享状态与参数迁移的实际条件

[充分状态与迁移补充](STATE_SUFFICIENCY_AND_MIGRATION_ZH.md)把既有仿生规范中的信息瓶颈要求具体化：合并的状态要保持合法动作、奖励/费用、按类聚合的受控转移及时间/终止语义。若只近似保持，有限折扣模型的价值误差至多B=εr/(1−γ)+2γRεp/(1−γ)²，提升策略损失至多2B；这不是一般NDU的自动保证。

两个边缘概率都为1/2的joint，可以分别要求“相等”和“不相等”两个相反最优动作。参数迁移也有严格反例：两个长度相同的历史在旧模型下都给posterior 2/3，在新模型下却分别应为5/7、3/7。旧数值读出不足以决定新状态，须保留有效历史/充分统计或推导特定编辑的迁移式。

新增200个预设有限模型的Fraction检查全部满足明示误差界；其中57个压缩策略有正损失，负结果完整保留。8个精确抽象模型的32项策略价值等式成立。本地与HeptaRuntime远端CPU实际输出均为49,403字节且摘要相同；[原结果](STATE_SUFFICIENCY_RESULT.json)、[执行记录](STATE_SUFFICIENCY_EXECUTION.json)、[异作者数学复核](STATE_SUFFICIENCY_REVIEW_ZH.md)给出范围。没有Agent任务、模型更新或生产采用。

### 4.2 非线性 NDU 下的压缩与器官时间组合

[NDU状态压缩与时间组合](NDU_STATE_COMPOSITION_ZH.md)继续固定读取`142afe5d3e953cdae01d5d0717ed2838a6ac5a1e`的8份实际规范和实现，区分一般FBSDE、零噪声Q32基线以及有限count-law的moment-NDU核，不替换第2节的主树清点基线。对后者的实际延续值域[-M,0]，在βM≤1、ρ>λ和共同不变域条件下，风险泛函对原子值单调且为1-Lipschitz，隐式备份的保守收缩率为κ=1/[1+δ(ρ−λ)]。精确压缩的一组可核验充分条件是保留全动作集合、reward速率、profile、终止边界，以及按下一压缩状态分组的完整条件law。

若统一TV误差≤τ、reward速率误差≤εr，则单步误差ε=κ[δεr+(M+βM²/2)τ]，平稳值误差≤ε/(1−κ)，提升抽象最优策略的损失≤2ε/(1−κ)。浮点求根与动作选择误差单独列账，观测残差不能代替实数问题的误差界。该推导绑定这个明确profile，不能把它的收缩率移用到一般NDU生成器。

三个精确反例改变接口设计：相同均值可能要求相反最优动作；当前critic的两个矩相同，更新critic后仍会分离；终点law、总时间和总费用完全相同，信息早揭示与晚揭示也可分别得到(3−√17)/8和(1−√5)/8。因此器官须暴露足够的条件信息结构，或等价的continuation算子，不能仅交回终点histogram。一般含Z的FBSDE还可能需要continuation与驱动增量的联合law、交叉矩和支持信息。现有七族继续承担这些职责，无需另造一个自主NDU主体。

## 5. 最新研究的具体工程含义

1. **向量化树突教学信号。** Nature2026的小鼠BCI实验支持细胞特异、带符号教学信号与输入处理分离。将真实延迟outcome送到正确参数组，以组间置乱、符号翻转、等范数标量作对照。[原文](https://www.nature.com/articles/s41586-026-10190-7)
2. **事件触发快速可塑性。** 2026-12-23 Nature研究小鼠视觉皮层L5平台电位相关学习；测试eligibility窗口与触发门，验收未来任务和旧能力。[原文](https://www.nature.com/articles/s41586-026-11327-4)
3. **快写入、慢巩固。** 星形胶质细胞研究提示跨日状态及重复经历的作用；与同字节、写入和计算量EMA/普通replay比较。[原文](https://www.nature.com/articles/s41586-025-09619-2)
4. **保持长期可塑性。** 可塑性丧失不等于遗忘；选择性再生同时测新任务学习速度、旧能力、替换和重新学习成本。[原文](https://www.nature.com/articles/s41586-024-07711-7)
5. **分层更新。** NeurIPS2025 Nested Learning提示分别处理状态、记忆、参数和学习规则的更新频率，沿已有owner独立版本化。[原文](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4309616aaed8e848009bc4a7ef73b493-Abstract-Conference.html)
6. **强比较对象。** DreamerV3提供世界模型控制基线；DGM已有ICLR2026正式版本，冻结foundation model并搜索代码修改。需比较任务能力、代码/结构搜索及学习规则自身改进，不能只比较固定提示角色。[Dreamer](https://www.nature.com/articles/s41586-025-08744-2)、[DGM](https://openreview.net/forum?id=pUpzQZTvGY)

这些是可检验机制假说，生物发现不能直接授予Hepta相应能力。完整来源和设计见文献报告。

## 6. 框架改造与集成边界

| 层 | 保留 | 增加/验收 |
| --- | --- | --- |
| 数值 | HIA Core、范围/舍入、已有native核 | 独立参考、真实机器码、每核可用证明范围 |
| Cell运行 | typed checkpoint、原时钟、owner/journal、未知结果恢复 | 参数型信用、有界历史/迁移；区分generation、cursor、revision |
| 器官 | Circuit/Organ图、typed ports、冻结定义 | 并行frontier、join/反馈、迟到消息、在途状态、共同预算；固定NDU profile、原信息边界、条件continuation接口及组合误差 |
| 学习采用 | 候选、独立选择、七阶段iteration、NextUse | 真实结果→参数内容变化→采用→下一任务→多代净收益 |

CellPopulation的1024分区是有界合同；OrganHost现有产品接线仍以有限只读handler为主。图字段不是实际调度或任意效果器官热替换的证明。已有migration设计覆盖recurrent、eligibility、optimizer、cache、inflight，应落实到具体kernel和owner。

预算关系：已花费+已保留+尚可分配=原总预算。分裂不复制预算；超时不释放仍运行或效果未知的占用；恢复不能漏计/重计。NDU主体沿System/Domain/Agent/Episode层次，Cell不是新的自主效用主体，局部奖励相加一般不等于全局NDU。

器官不能仅用终点均值或histogram与总费用替代内部条件递归；第4.2节已给出同终点law、同时间和费用、但不同信息揭示时序产生不同NDU值的解析反例。实现应逐profile定义足够的状态或continuation接口，再评价压缩节省与组合误差。

```mermaid
flowchart TD
    A[真实任务与预算] --> B[感知与记忆]
    B --> C[联合预测与控制]
    C --> D[动作 owner]
    D --> E[独立效果观察]
    E --> F[信用与参数候选]
    F --> G[新任务及保持评价]
    G --> H[独立选择与迁移]
    H --> I[下一任务使用]
    I --> B
    G --> J[保留旧版本与失败记录]
```

## 7. 本轮实际开发：连续监测R1

[RSI R1](../rsi_acceptance_anytime_r1/README_ZH.md)直接检验成对效用。冻结比较、X_i∈[−1,1]、d∈[−1,1]及E[X_i|F_{i−1}]≤d下，k=0,1,2,3的乘积资本平均M满足Pr{任意时刻M≥D}≤1/D。保守量化、截顶、跨轮预算与原位置恢复保留错误率界。

冻结参考由HeptaRuntime远端Linux CPU实际运行：16,382二值前缀、3,600坐标、54边界、60恢复前缀、6区间示例、15拒绝。公平二值原假设、最多256次查看的精确越界概率约2.66748%；错误反复用单次5%exact-binomial约25.99561%，这是误用示例，不是旧fixed-n接口合法运行。[原结果](../rsi_acceptance_anytime_r1/REFERENCE_RESULT.json)

两段HIA共1024个不同夹具、2048次实际原生调用、零不匹配。两侧是同ELF重复执行，不能当两独立实现。两核encoding check通过，仅crossing取得指定Safe Core模型下的独立Core→最终ELF精化；capital step尚无该证明。[原生范围](../rsi_acceptance_anytime_r1/native/README_ZH.md)

[独立复核](../rsi_acceptance_anytime_r1/REVIEW_ZH.md)发现Q16功效固定点：d=0、每块X=1/65536时，四资本从初值永不增长。错误率界仍成立，未越界不证明没有正效应。后继余数版本必须独立状态单位、证明和执行，不能覆盖R1。crossing只用返回值==1判定越界，非法哨兵不按非零放行。

计算优先检查Kaggle但readiness401；Colab在派发科学前因COLAB_RUNTIME_NOT_TASK_OWNED拒绝，科学提交0，未占用/释放他人runtime。参考实际来自远端CPU。[执行摘要](../rsi_acceptance_anytime_r1/REFERENCE_EXECUTION_SUMMARY.json)

上述算术验证的Agent episode、模型修改、生产采用均为0；评价数值部件不替代整个学习链。

## 7A. 根据独立审查继续改进：余数R2

[余数版本](../rsi_acceptance_anytime_carry_r2/README_ZH.md)保留R1原假设与投注，只改变四个u64状态的缩放。令a_k=2^(17+k)，S_k=a_k c_k+r_k，用商/余数分解计算floor(S_k·n_k/a_k)，避免形成溢出的长乘积；错误概率上界与资本下界保留，同序列R2不丢失R1已有越界。

在d=0、每块score_q16=1、D=2的固定见证中，R1永久停滞，R2于第166,631步首次越界；之前/之后对齐和549754745113/549757366316，阈值549755813888。D=2仅作机制见证，不是部署预算建议。参考在HeptaRuntime远端CPU一次实际完成，原输出3561B，与本机结果一致；原生没有执行整个166,631步轨迹。

R2两段HIA完成896不同夹具、1792实际原生调用，零不匹配；crossing有指定模型下独立精化，step仍无该证明。独立审查核对896个预期值和全部实际返回。[原生结果](../rsi_acceptance_anytime_carry_r2/native/README_ZH.md)、[独立复核](../rsi_acceptance_anytime_carry_r2/REVIEW_ZH.md)

修复有严格边界：256次负收益后的状态(0,0,0,4582)仍会在小正收益下停滞；低于输入网格的效应仍可能被抹掉。R1/R2状态单位不同，不能重解释旧整数或重置确认历史。真实模型收益、采用和RSI不由该数值改进推出。

## 7B. 接到原 owner 的研究桥接与真实阻断

[原 owner 接口审计](../rsi_owner_bridge_r0/OWNER_INTERFACE_AUDIT_ZH.md)进一步固定读取 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44` 的36个源码对象、684,681字节。已有 `BudgetedFinalHoldoutCasStoreV1` 直接从原消费journal累计风险，已有有序候选/基线artifact身份、原outcome修正链和七阶段NextUse；应在这些原职责上接线。当前尚未找到风险封装的非测试生产构造点启用证据，不能把已实现封装等同于已部署。

现行OPE计划按 `ceil(6,000,000×K/alpha_ppm)` 控制其分子、分母和DR双侧区间。新R2单侧比较只有在揭示前获得自己明确的原family分配和类型化合同后，才能用 `ceil(1,000,000×K/alpha_ppm)`；不能重解释原OPE计划、重用已花额度或伪造旧MetricGate区间。R2没有取代原评价、保持约束或Selection权限。

[只读桥接R0](../rsi_owner_bridge_r0/README_ZH.md)已经实现原anchor、完整消费历史、冻结配对身份与原位置修正的研究重放。32类故障拒绝通过；24个原位置补回两个延迟端点后，新增2条修正记录、观察数仍24，结果与完整原前缀相同，精确重试不改输入或原预算。独立审查发现并修复了允许修正延长原观测截止的问题，原失败和定向复核保留。

两次HeptaRuntime远端CPU实际运行均成功：首次验证原冻结版，第二次验证发布前Codespell发现的四个局部变量命名修复；独立复核确认名称归一化后的AST相同。各次原结果3,659字节且与对应本地结果完全相同，四份冻结源码和结果独立读回，首次原结果和执行身份逐字保留。桥接没有原生产认证或写权限；即使数值越界，`selection_eligible`、`next_use_verified`、`authorizes_adoption`仍为false。真实任务、参数更新和生产采用为0。[原结果](../rsi_owner_bridge_r0/REPLAY_RESULT.json)、[执行读回](../rsi_owner_bridge_r0/EXECUTION_VERIFICATION.json)、[独立复核](../rsi_owner_bridge_r0/REVIEW_ZH.md)

## 7C. 新单侧协议的原生 HIA 预算核

[HIA预算核](../rsi_owner_bridge_r0/hia_budget_profile/README_ZH.md)已把第7B节的新协议换算落实为27行HIA源码：A为预算百万分量，K为冻结比较数，返回D=ceil(1,000,000K/A)，或明确拒绝。合法形状为1≤A≤100000、1≤K≤1024，且D必须位于[10,2²⁰]。非法原输入在危险算术之前替换为安全操作数；全部中间量小于2³⁰，分母非零。向下取整或把超界D截到上限均会破坏风险预算，因此均不可用。

参考实际检查5,366对输入及全部1,024个K的准入边界。冻结361个夹具在两侧同ELF上实际调用722次，逐例原始返回与独立商余公式一致，零不匹配、零trap；结果为unchanged，adopted=false。[原生逐例结果](../rsi_owner_bridge_r0/hia_budget_profile/NATIVE_CASE_RESULTS.json)、[独立复核](../rsi_owner_bridge_r0/hia_budget_profile/REVIEW_ZH.md)分别保存执行与审查范围。首context准备期限超时、进入native前拒绝，以及Python辅助接口误收布尔值后的修复均保留。成功原生执行只有一次，未把两个准备请求计作两次成功实验。

本核取得实际Core准入和encoding_check，checked除法及乘法尚未取得独立Core→ELF全输入精化证明。全u64源级算术推导和有限原生调用分别成立，不能合并成完整机器正确性定理。它不建立或消费另一份预算，不改原OPE合同；还需由原owner绑定新单侧协议、全部比较方向及原消费历史，才可进入生产采纳路径。

## 8. 下一阶段具体实施与通过条件

| 优先级 | 工作 | 通过条件 |
| --- | --- | --- |
| P0 | 接续Gaussian prior78 native、迁移后的采用接口与ACT主线 | 非平凡prior质量变化、完整joint、原typed caller/owner冷恢复和拒绝；不重复已通过的19源结构门 |
| P0 | outcome→kernel-specific credit→参数 | 原行动状态、正确参数维度、内容改变；错位/置乱反馈对照 |
| P0 | 监测接入原比较/预算owner | 冻结候选/参考/任务块/费用/轮次/K；同一结果占原位置；临时状态全部合法才原子写入 |
| P0 | NextUse | 新run冷读新字节、产生行为和独立效果；回退不重复外部作用 |
| P1 | 七族机制实验 | 感知漂移、记忆干扰、非均匀时钟、费用路由、延迟反馈、评价故障、向量信用，匹配强基线与保持集 |
| P1 | 共同预算与组织调度 | 并发/等待/失败/恢复/通信/编辑/迁移/评价统一计费，模型时间与截止分开 |
| P1 | 分化/合并/再生 | 同容量同成本净收益，保留事实与在途状态；低使用率不足以删除 |
| P2 | 改进器跨代效率 | 旧/新起始模型×旧/新改进器四格比较，独立未来任务，所有失败候选成本计入 |

只比较新旧模型不能区分“更会完成任务”与“更会产生后续改进”。在改进器产生来源、原owner采用和下一任务消费均可核验的前提下，有限任务族的全费用净收益和元改进结果可支持相应范围的递归自改进证据；无限加速或全面胜过全部Agent不能由模块数量、论文类比或长时运行推出。

[四格评价协议](FACTORIAL_METAIMPROVEMENT_PROTOCOL_ZH.md)继续细化已有规范：一次统计样本是一整次改进搜索及其H个未来任务，包含所有失败候选、迁移和内层评价费用；同一个后继的H条评估不是H次独立改进器重复。除四格外，落实既有no-op、reset、fixed-rule和同预算强基线要求。固定改进程序在条件于冻结开发历史后独立同分布的新鲜重置整块上，按预声明尺度与比较预算构造有界对比分数，可使用R1/R2并解释为对应固定均值比较。更一般的自适应任务流须满足相应逐块条件原假设；其拒绝不等于历史平均或未来收益保证。协议另证明历史条件均值平均的保守时间一致界，尚未实现其log/sqrt HIA运算。

四格协议示例采用冻结的外部质量减费用终点，这种均值比较不自动等于一般NDU目标比较。若将NDU值作为确认终点，还须绑定同一profile、条件信息、时间语义及可认证的数值区间。

## 9. 恢复记录和完成边界

执行器重建清空临时目录。索引、图表、参考代码、原远端结果和原生文件按原摘要恢复，原生数值来自保留的实际观测；固定源码重新取回核Git身份。部分说明和清单重新整理并标记恢复，不把新文稿字节称为旧原件；恢复不计新增独立科学重复。

本轮完成目录清点、细胞源码审计、分化收益机制研究及连续监测证明/参考/原生资格。通用能力、生产纵向闭环、跨任务全成本优势、多代改进器收益仍待验收。没有声称连续运行40小时或所有原目标blocker已闭合。

后续补充已完成受控充分状态/迁移定理和200个精确实例，具体化了四格元改进的统计单位、完整费用和检验条件，并完成原owner只读研究桥接的32类故障检查及两个明确版本各一次远端执行。新增固定moment-NDU profile的压缩交换与误差传播证明，核验实际源码并保留信息时序反例。具体范围由各自原输出与复核记录约束；新增理论没有增加模型训练、Agent任务或生产采用。新增推导继续使用既有模块和owner职责，没有另外定义一套全局开发计划。

### 9.1 发布中实际发现并修复的检查漂移

实际CI的学习产物caller检查指出：生产service已改用 `open_with_withdrawal_registry`，根CALLERS登记仍要求旧 `open` 与 `open_with_required_current_head`。本次保留两个旧入口的零生产caller约束，为真实撤销恢复入口登记唯一原service caller，并更新其保护标记；生产Rust、原扫描算法、扫描根、忽略规则和权限姿态均未改动。

在固定提交 `ee21de82f81cd58fd6caee592f186164706434c1` 的完整8,562个Rust源码文件上，原检查器实际通过51个调用边界和18个保护文件；18项调用者回归检查通过。第一次完整尝试仍发现旧protected marker，修正后再验证的过程保留。[完整原输出](CALLER_REPAIR_COMPLETE_RESULT.json)、[执行记录](CALLER_REPAIR_EXECUTION.json)、[独立增量复核](CALLER_REPAIR_REVIEW.json)。这是调用集合与标记的词法检查，不是全仓编译或语义证明。

另一个继承的Codespell证据源只增加了四行标题说明，导致旧审阅身份失配。本次沿既有changed-source复核程序检查新旧完整源，更新两处证据登记文件；原478行内容及引用行字节未变，63项证据回归检查通过，未改扫描规则或忽略配置。

后续真实完整CI扫描还报告28份保留原件中的473条未登记诊断及一条编码警告。已完成27份原件的逐项类别复核；另将一条冻结自然语言注释与两份既有冻结来源单独严格绑定。四份代码和登记文件已推送，73项回归测试、原28份源的定向实际扫描及两次完整CI输出回读均通过，原件、既有扫描算法及忽略配置不变。[具体说明](CODESPELL_RETAINED_REVIEW_ZH.md)、[原验证摘要](CODESPELL_RETAINED_VALIDATION.json)。隔离checkout展开完整源树的准备超时没有计作通过；新提交的整个PR状态以GitHub实际门禁结果为准。

### 9.2 固定47f同步与后继证据

[后继CI来源复核](CODESPELL_FIXED47F_REVIEW_ZH.md)保留十份已发布review与原配置，对五条编码载体诊断和continuity新身份作精确登记。作者最终候选89项测试通过，根另修正一个成功说明中的计数；新全仓CI仍以真实终态为准。正常合并固定47f前已核全部124个本任务文件保持；[取消记录](DUPLICATE_MIGRATION_CANCELLATION.json)保存未进入步骤的重复任务终态。
