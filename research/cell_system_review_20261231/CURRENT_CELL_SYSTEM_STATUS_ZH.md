# Hepta Cell 系统：当前实现、研究判断与下一闭合点

**更新：2027-01-02，America/New_York。** GitHub 和原执行记录中的 UTC 时间保留。本文维护一套当前状态，历史保留在 Git。本次固定审读至 `ca2d9a74336a5fe52d34b811270f23019fab2c14`，并纳入原 ACT R3 成功及保存件读回、R5 原有限执行、copy15 结构资格、F2 研究采用链和本轮 Q15 原生结果。Gaussian 43 件源码已在 `256a0330` 合入生产路径；49 件失败终态扩展与新增 Gaussian 历史接口分别核验。每项结果绑定自己的源码、范围和原回执，不按最新提交重复计实验。

## 1. 三个核心判断

**Hepta 的 Cell 路线已有可工作的工程基础，继续建设成立；自主 RSI 和对现存 Agent 的全面优越尚缺端到端证据。** 现有类型化状态、共享编码、原 owner、持久 journal、受限编辑、独立选择及采用接口可以支持这条路线。当前关键距离是把同一个真实任务的结果变成有效修改，再让不同的新任务实际消费修改后的内容，并在完整成本下持续胜过强基线。[2027-01-01 历史审计原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a180e11f7aae1f5790260139a742a8349aced123/research/cell_system_review_20261231/CELL_RSI_AUDIT_AND_ROADMAP_20270101_ZH.md)、[源码审计](CELL_FRAMEWORK_SOURCE_AUDIT_20270101_ZH.md)和[近期主线增量](MAIN_INCREMENT_REVIEW_R3_ZH.md)给出各项依据。

**基本干细胞应是共同计算协议加可替换内核。** 一个 stem 至少包含：

`kernel + parameter bundle + typed state + ports + editable mask + eligibility definition + cost model + owner/lineage`

不同 Cell 可以共享不可变 encoder、向量批次、线程和参数底座；逻辑 Cell 无须各占一个进程或数据库。状态与参数必须同时绑定模型版本、时间含义、迁移规则和可编辑面。HCSN、Gaussian 后验、有限相位与 Program 状态机有不同充分状态和数值合同，应在共同协议下组合。

**框架需要增量重构，现有 owner/journal/recovery 核心继续保留。** 优先扩展异构 checkpoint、参数型信用、全状态迁移、父子谱系和原 owner 路由交接。把稳定性与恢复边界整体替换会增加当前最难验证的部分；纯数值 HIA 内核与外部效果控制应保持明确接面。

## 2. 分化：7 个功能族，11 个角色，17 个合法绑定

目前维持 **PERC、MEM、PRED、CTRL、ACT、VERIFY、LEARN 七族**。CTRL 的主角色为 Value、Decision、Planner、Router，其余六族各一主角色；Communication 可附于七族，合计 11 种角色、17 个合法 family-role 绑定。这是现有协议分类，不能解读成七个已训练完成的基础模型。[角色逐源审计](CELL_RUNTIME_AUDIT.md)

当前 Mixed 的版本标签为 **Sparse、Temporal、TemporalV2、Program、PhaseBelief、PhasePairProgram 六个**。版本标签不等于生物细胞类型；Temporal/V2 不能重复计为两种功能族。Gaussian 已以独立的 `CellGaussianKernelV1`、完整 checkpoint 和原 worker-owner 接线完成固定资格并进入生产源码；它有自己的异步执行路径，没有改成 Mixed 的第七个枚举标签。

| 功能族 | 当前实现与原证据 | 下一项实际能力／HIA 工作 |
| --- | --- | --- |
| PERC／感知 | 单次 shared encoder、不可变特征共享、有界投影 | 冻结真实多模态 encoder，比较共享底座加专用 head 与独立 encoder；测缺失模态、容量、跨域与完整成本 |
| MEM／记忆 | HMCELL3 整数 readout、冷加载与引用绑定 | 测真实查询容量、干扰、撤销及长期保持；现有零预测字段不能充作预测能力 |
| PRED／预测 | 六类 mixed 状态语义；Gaussian 完整 owner/checkpoint、因果 forecast、概率转换及 hazard-prior 有限数值资格 | 原失败终态；prior 编辑后的同历史迁移与采用；T64 后有界迁移及新轨迹校准 |
| CTRL／控制 | native router、弃权、选中 child 执行、有限决策 oracle、NDU 接口 | 同预算选择性计算与多步查询；将预测、风险、费用和全部搜索成本统一到真实决策 |
| ACT／行动 | prepare/infer/decide/commit、原截止时间和 durable receipt；收益保持整数算子 | 原行动 owner 的 FinalUse 与真实终态；宽域含费 ACT 原生资格后接同模型、同预测、同费用 |
| VERIFY／验证 | 角色／metric profile、结构检查、独立评价和实际原件读回 | 冻结候选与测试口径，完整保持集和新任务集；评价规则与候选编辑面分离 |
| LEARN／学习 | 三因子统计、受保护参数面、有限候选、原长期 owner；F1 持久化修复、F2 真实研究采用／冷读／撤回 | 原 outcome→credit→typed signal→实际参数字节→独立评价→采用→下一不同任务冷使用 |

新增子类型应由不同充分状态、时标、稳定的负迁移或净计算收益来决定。先在匹配预算消融中证明拆分收益超过通信、迁移、维护成本，再扩充类型。当前没有证据支持先命名几十或上百种细胞。

## 3. 本轮已实际闭合的工程与数值项

### 3.1 Current120 固定源码集成门：通过

[Current120 R1 完整资格](current120_qualified_r1/QUALIFICATION_R1_ZH.md)完成原 run `53257250874` 的完整保管与两套独立读回。触发提交 `55b05c53f17cdedb61f1c78bfde5c7cd0e12eb15`，120 件覆盖基于 `da321d218b4bb5444322873aa05080b9a8cb50c5`。75 新增、45 修改；其余 56,373 条基线身份记录不变，完整预期清单 56,493 件。

20 个 GitHub 步骤成功、13 条原命令退出 0。正式 native-selfhost 完成 B1/B2/B3，三代 compiler SHA 相同，构建 **192 模块＋2 平台组件**。精确 **4 项 Cell 回归＋1 项真实 Codex 进程续接集成测试**通过，覆盖六核错配、wire 双向兼容、冷恢复身份／witness、配置／时钟／advice 和原检索 ACK 后只发一次。旧 2,395 项没有在这次重跑。

原 ZIP 117 成员完整 CRC／摘要通过。独立源码读取器重新哈希全部 120 份内容，并比较全部基线身份；根读取器核原 13 条命令、leader/reap/cgroup、构建记录和 JUnit／PASS 日志。两套 reader 均退出 0，没有新编译或 native。大型编译产物只保管身份，不声称全部二进制已上传。MemoryPeak／CPUUsageNSec 原值未提供，保留 null。

R0 的 just ENOENT 失败仍保留，R1 只修隔离 PATH 与工具绑定。这个结果属于固定源码工程门，不替代新 Gaussian 集合、全 workspace 或自然任务收益。

**生产路径更新：** 本次已将原 120 件冻结内容逐字晋升到实际 `codex-rs/` 路径（75 新增、45 修改），旧胶囊发布与这次生产路径合入分别留证。[晋升范围与三层验证](current120_production_integration_r0/README_ZH.md)记录原 Current134、Current140 R3 和此次 Current120 R1 的关系；相关服务没有因此被自动部署或替换。

### 3.2 Gaussian 因果 forecast 与概率转换：分别通过

**完整状态接入 owner 已有实际工程资格。** 原 run `53261957837` / attempt 1 / job `164942795927` 成功，19 条原命令全部退出 0，4 项注册检查和 28 项精确选择测试通过。正式 B1/B2/B3 的编译器字节一致，原构建为 **193 模块＋2 平台组件**。792 是完整测试清单数，实际选择并通过的是 28 项，不把被过滤或 ignored 的用例计为通过。

独立保存件 reader 完成 6,128 项检查，读取原 176 成员归档、2,370 件产品的完整 SHA／CRC、12 份源码守卫、5 份编译器守卫、全部原命令和 JUnit。最终 43 源的所有字节及 26 个旧文件前身另经 root 核对；此次合入 **17 新增、26 修改**。完整模型 1,712 B 与联合状态 17,584 B 一起进入 19,512 B Cell checkpoint，保持原 scope／objective／generation、请求身份、原 wait 及冷恢复。成功、迟到、取消和 lost-ACK 路径由这些固定用例覆盖；非零进程终态的 durable tag9 扩展单独推进。细节见[生产合入与资格](gaussian_owner_production_integration_r1/README_ZH.md)。

Gaussian 连续历史保管了原 seed→64 次实际状态传递，每一步使用上一真实输出，T64 后明确拒绝继续。独立科学面板涵盖 12 条固定结构轨迹、每条 64 步，两实现共 1,524 个 Fraction 比较、48 项拒绝和 1,560 个完整状态帧；它们是有限结构面板。

[因果 forecast 原生资格](gaussian_causal_forecast_r2/actual_native_r0/ACTUAL_NATIVE_QUALIFICATION_R0_ZH.md)的 **46 次 native 调用**包括 12 成功、33 输入拒绝、1 数值拒绝。输入完整模型＋原状态，19,328 B→8 B，cursor 不推进；seed、t1、t64 三份真实状态的下一观察概率进入后续固定面板。它与旧字段 `forecast_before_observation_bits` 的时间语义不同，不能混用。

[概率转 Q16 分阶段资格](gaussian_q16_converter_staged_r0/STAGED_RESULT_R0_ZH.md)覆盖 395,584 个实际调用索引：393,528 成功、2,019 UNIT、31 Core 域／长度拒绝、6 ABI 拒绝。原标准阶段错误汇总导致 outer1 的历史保留；后继只执行未进入的 11 个特殊调用，独立读回原件。未用新期望重造旧机器输出。

### 3.3 点态保护与含费收益保持：原生及独立读回通过

[概率保持原生](retention_native_r0/ACTUAL_NATIVE_RESULT_ZH.md)有 10,009 次完整调用，包含 9,970 成功、27 Core 拒绝、12 ABI 拒绝，全部 4,984 个选择值幂等核对。独立原件读回完成 139,873 项检查。

[含费净收益保持原生](net_return_closed_native_r0/README_ZH.md)现已完成原执行与独立 reader 两层资格。固定 HIA 8,636 B、5 函数／9 块／186 操作，闭式端点只需 4 次整数除法；原官方 dc7 hosted-direct x86-64 路线产生 22,216 B ELF。**4,095 次调用＝4,052 成功＋31 Core 拒绝＋12 ABI 拒绝**，其中包含 2,025 个幂等检查及 2 个相邻区间。

独立 reader 用 Fraction 和最多 17 步／侧的另一套二分，而非复制闭式实现，检查原输入／输出／缓冲区、225 区间、2,025 参考行和邻格紧性，共 172,500 项检查，实际退出 0。完整公开数值捕获和原 ELF 已发布；控制环境原件另行保管。这是固定数值面板，不产生新统计样本、模型训练或业务采用。

[有限网格证明](net_return_finite_grid_r0/PROOF_ZH.md)说明当前 Q16 动作网格、五种费用及 β=(d−1)/d 下，**d≥130378 时所有父动作均冻结**。这一结论限制该动作保护合同的可采用变化。学习系统应显式分配允许变化的预算，不能把逐渐收紧的全历史硬约束无限叠加后仍假定持续可塑性。

### 3.4 原研究存储与完整产物绑定：真实研究链路通过

[F1 原锁内重试同步](composite_retry_profile_r0/PROFILE_ENTRY_REVIEW_ZH.md)修复 replace 成功、目录 fsync 失败后的过早 ACK。两个真实 EIO 回归保留基线失败与候选通过；实际 CLI create/snapshot 通过。精确重试在原 flock 内再次同步目录，不重写状态或重复模型调用。

[F2 真实 V2 资格](composite_real_v2_binding_r0/F2_REAL_V2_QUALIFICATION_ZH.md)已完成一次真实生产者三阶段和原研究消费者链路，原任务退出 0、stdout 266 B 完整、stderr 为空。11 条直接命令全部按预期结束并关闭原进程组；V1 FINAL 与改动原日志两项负例返回 2，均在前向与状态改写之前拒绝，其余返回 0。FINAL V2 绑定 18 件完整原始产物；消费者以同一批字节核清单和语义，完整集合摘要进入原采用 receipt。

实际原 store 从 revision 0 的 parent，采用为 revision 1 的 safe composite，再撤回为 revision 2 的 parent。两次采用重试均返回原历史 receipt；撤回后的迟到重试没有增加 revision 或重新激活。三个不同进程各冷读 12 条历史：采用后 12 个概率全部改变，撤回后父输出的全部字段精确恢复。实际冷读模型调用 initial 48、observe 1,136、forecast 48、safety 12。runtime_id 是源码内容身份，不能拿它代替 PID 来判断是否是新进程。

本次复用了原 12,000 条已暴露种子历史；新独立统计样本、训练和 HIA/native 调用均为 0。输入、标签、预测压缩字节与原 V1 全等，72,000 标量差为 0；这验证新绑定与消费者链路，没有增加独立预测收益证据。所关闭范围是本地 qualified_research，不是生产模型或原生 CellJournal 的采用资格。

完整原 ZIP 4,734,962 B、192 成员／191 CLOSED 内容项和另存原控制均已持久保存。root 独立保存字节检查 758 项通过，完整 source／runtime、采用与撤回、原命令及原输出逐项核对；另核原服务最终 not-found/inactive/dead、原 cgroup 不存在、内外层失败标记缺失，以及原科学和只读收件任务的真实退出 0。完整科学源、种子、profile 和主机控制留在私密原件；公开三件通用 consumer 源为实际原字节增量，不能覆盖旧 F1 或当作缺 profile 仍可单独运行的包。

优先检查的 Kaggle 路由当次返回 401，Colab 已有封套不能兑现固定 720 秒／aggregate 2 GiB／Tasks64 合同。最终已授权 Linux 原服务实际核验了这些限制和单 CPU quota，运行中完整 NumPy 2.3.5／SciPy 1.17.0 依赖身份前后相同。producer 墙钟 36.516 秒，归档后约 39.673 秒；这是本次执行成本，非跨主机性能优势或峰值资源测量。

### 3.5 新并发 HCSN 结果：因果 belief、局部记忆与连续反馈

本轮全文审读了最新提交 `1431adb67bea9686da75c99925ab13796f2026e3` 下的[因果 belief 实际审计](../ndu_portfolio_continuation_20261229/hcsn_progress_readback_20270101/CAUSAL_BELIEF_ACTUAL_AUDIT_ZH.md)、[独立数组审阅](../../tools/hcsn/causal_belief_readout_20270101/runs/github_v1/review/INDEPENDENT_REVIEW_ZH.md)及[连续反馈 V4 报告](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/v4_b691c3bc/runs/github_v4/RESULT_REVIEW_ZH.md)。以下为这些已发布原运行报告的结论；本轮没有重新计算其全部数组或重新运行科学。

因果 belief＋两份监督原型记忆在旧 768 条上从 637 到 643 正确，新预冻结 192 条从 153 到 156，两个面板均未观察到回退。新面板含 96 镜像种子对，不能按 192 个独立随机样本推断。在线消费者使用实际历史和时钟，未接收族标签、真值或 seed；生成律及混合先验则已知。纯 Bayes 同信息事后基线在新面板达到 172，但 markov 族从 50 降至 48，而且不满足候选原有的逐点保持与位移预算。下一轮必须保留这项强基线并匹配保持合同，分别测推断、决策约束和费用。当前仍无 live adoption、全模型 FP32、HIA 或端侧资格。

连续有界反馈 V4 在固定单 Cell、全观测、单事件窗口内完成 2,584 格精确包络；报告的首达风险区间约 [0.27662,0.32432]，上界低于原 0.35 门。它给出该固定反馈的连续可行性与费用区间；多 reset、多 Cell 共享预算、部分观测和端侧执行仍需新资格。该报告还保留了优先 Colab 路由不可提交、Kaggle 401 与后继同源 CI 成功的不同事实，不能把其他原 allocation 的状态归给本轮操作。

### 3.6 可学习 prior 已有原生信号和精确选择器，剩余是组合采用

[Hazard-prior R1](hazard_prior_native_r1/RESULT_ZH.md)已经完成 402 次原生调用：390 完整状态帧、6 个 T64 耗尽拒绝及 6 个换模型拒绝，384 次使用上一实际输出。三种固定权重与两条事前固定历史覆盖 849,420 个联合质量槽和 4,290 个连续精确标量；原保存件另有 5,454 项核对。单参数密度为 `gλ(h)=2(1−λ)(1−2h)+4λh`，p 仍均匀。完整 joint 下的前后 component responsibility 之差给出 prior-logit NLL score；目前 score 与 Q24 编码在 host 读取，并非新增 HIA 学习指令。

[完整 episode 精确拟合](hazard_prior_exact_fit_r0/RESULT_ZH.md)证明并检验 λ 坐标下的凸目标和有限网格全局选择。[D5 原生选择器](hazard_d5_native_qualification/ACTUAL_RESULTS_AND_SCOPE_ZH.md)已实际完成 **138 次 native：110 正例＋28 拒绝**，全部 752-limb 目标乘积保留，独立保存件核对 14,976 项。它支持 `D5=7,372,800` 的短历史数值域，不能当一般 T64 精确选择器。原数值进程及外层均退出 0；provider 因把仅失败时生成的两个文件误声明为必需产物而仍是 `artifact_contract_failed`，该失败记录保留，未靠重跑改写。

这些资格不能再写成只有设想，也不能写成已学习成功。下一真实缺口是：从已绑定完整 episode 得到候选权重；产生完整新模型字节；按同一历史迁移全部联合质量；由原 owner 采用、撤回和冷使用；最后在不同未来任务验证收益。两基只有 **1 个可编辑参数维度**，并不需要把 1,089 个求积节点硬塞进 256 维 Sparse eligibility。将全部重叠前缀分别当独立 episode 拟合会改变目标，已有反例使最优端点从 3/4 变成 1/4；条件 NLL 和 logit 坐标也不能继承完整 episode 的凸性。

### 3.7 全局 NDU 需要保留根目标与完整策略可行性

最新[有限策略前沿原结果](../ndu_portfolio_continuation_20261229/content_conditional_control_20270101/finite_policy_frontier_20270101/ACTUAL_READOUT_ZH.md)及[独审](../ndu_portfolio_continuation_20261229/content_conditional_control_20270101/finite_policy_frontier_20270101/INDEPENDENT_ACTUAL_READOUT_ZH.md)给出 5 个固定夹具、20 组合，其中 2 个共享 decision-key 冲突先拒绝；18 个有效提议及完整区间包围通过。根目标可能选择局部价值更低的 child，精确同分的方向导数取活动分支最大值，binary64 相同也可能掩盖真实严格次序。只保留局部最佳 child 或以浮点相等当数学同分，会丢失正确的全策略选择。

这项结果支持固定根目标的有限预承诺策略比较。要接入多 Cell 执行，必须保留原根目标上下文、共享决策键、同一概率律、费用和承诺范围；不能自动改述为局部 Bellman 时间一致性。此处读取已发布原件报告，没有重跑其 251 项独立检查，也没有新增 HIA、模型或采用。

### 3.8 语音 rank‑8 的实际负结果改变下一阶段的重点

最新[真实语音读出](../ndu_portfolio_continuation_20261229/speech_speakerfold_rank8_20270101/actual/ACTUAL_READOUT_ZH.md)和[独审](../ndu_portfolio_continuation_20261229/speech_speakerfold_rank8_20270101/actual/RANK8_INDEPENDENT_READOUT_ZH.md)确认：固定四折只用训练信息选择 λ=1000，重拟合后训练 MSE 比静音低约 1.949e−6，验证 MSE 却高约 3.602e−9，约为原容差的 1,747 倍。候选被原验证门拒绝，最终输出仍是静音；未采用 rank‑8 的 test 分数不存在。

原执行实际完成 72 个 B8 前向、5 个 PCA、589 次分组求解、17 次参数折回，反向传播为 0。这个结果说明“直接编辑无需 BP”本身不保证新任务收益。当前 head 使用末状态后的 64 维隐藏量，再压为 8 维；尚未区分表示压缩、时间／相位信息、样本量、分布尺度与代理拟合目标的因果贡献。已暴露开发集不能重新称未见确认集。

后续[真实 NDU 末层合同](../ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/FROZEN_HEAD_CONVEX_NDU_CONTRACT_ZH.md)把兼容头限定在同一冻结表示上，用原 tanh 输出和 MSE 直接定义低维凸域，最后折回一个真实末层。该理论存在可核的最优差界。新审计已从旧 Torch 原件恢复 192 个图像 atom，并对齐 44 个初始参数、输入及来源身份；但后续 NumPy 执行的归约次序不同，语音 train／val／test 分别有 22／26／28 个 binary64 字不同，不能用旧执行的精确 atom 替代新执行未保存的 atom。图像的紧算术桥、新优化、真实参数折回误差与验证收益仍待闭合。系数按实际 `F64(1.02)` 绑定，不把它与精确实数 `1+F64(.02)` 混同。

### 3.9 先对齐任务，再衡量新能力

最新[复制任务审计](../ndu_portfolio_continuation_20261229/content_conditional_control_20270101/image_atoms_recovery_and_task_audit_20270101/COPY_TASK_ALIGNMENT_ZH.md)确认，旧 image／speech 的 target 是已给输入的 clone；合法直接复制在这些目标上可达到零 MSE，不能据此证明压缩或未来生成能力。已保管的 known-image-copy 加 video 原执行有四个请求：图像 MSE 为 0，视频输出与 full route 完全相同；该原批次成本为 37,936,960 ticks，对照 full route 为 43,445,280 ticks。四个 NDU 选择器的净差都落后于最佳合法 copy，原十项目录却没有纳入该合法动作。因此须先修正可行动作集合与同根费用合同。

[R5 原冻结执行](../ndu_portfolio_continuation_20261229/R5_EXECUTION_CROSS_REPOSITORY_UPDATE_20270102_E789_ZH.md)此后已完成 17/17 输入恢复、两条正常路径与一次预定输出后崩溃恢复：实际 27 个逆根、30 次神经调用、54 条拒绝，零训练、零 native、零 terminal scoring。正常请求均为 cell0，三个路径均选择 image1_video4；原“缺 11 件输入”现为历史状态。

计划 A 的 [copy15 结构资格](../ndu_portfolio_continuation_20261229/content_conditional_control_20270101/copy_catalog_20270101/ACTUAL_READOUT_ZH.md)已有 325/325 合成检查通过。实际结构为 image、image_copy、video、decision 四个非 controller 成员，加 controller 共五个 durable process；image_copy 保留自身 owner/frontier/receipt/outbox。actual_owner_calls、model_calls、inverse_solves、loss_evaluations 和 private_input_reads 均为 0，full_real_owner_qualification=false。下一缺口是新四成员 paid decision adapter/critic response、完整费用以及五进程执行与恢复，旧 R4/R5 payload 不能代替新 decision-state 合同。原十项统一支配仅在原可行性、冻结费用和误差条件下成立，不推广到新目录。

计划 B 将合法输入限制为过去 0–3 帧，预测 image 第 4 帧及 video 第 4–7 帧，纳入 persistence 基线与 27 项候选；该新预测合同尚未执行。共享输入上下文不自动等于共享编码器、共享输出或免除费用。已知 frame3 的零 MSE 复制不计为新的未来生成能力。

### 3.10 浮点桥与 PCM 输入身份

[Binary64 缩放桥](../ndu_portfolio_continuation_20261229/content_conditional_control_20270101/float64_head_execution_bridge_20270101/ACTUAL_READBACK_ZH.md)实际通过 25 项合成控制、24 次 scale_word；真实 W/b/hidden 读取、模型回放和权重写入均为 0。它尚未覆盖实际 Torch/BLAS、FTZ/DAZ、仿射、tanh 和评分误差；alpha=1 仍是原未通过 validation 门的 fullfit 候选。

ca2d9 的 stdlib binder 将 pcm_prefix_sha256 绑定到完整 8192 B 补零块，同时保留 valid_samples、零 padding 检查及只在有效长度上的训练算术。新版 33 项合成检查目前是源码，所审提交未附执行回执；旧 32 项通过不转移为新版资格。旧 27f80996 真实尝试 exit1 的详细原件已丢失，不能把两行绑定修订解释为已核明该失败的全部原因。原 rank8 validation 拒绝与 silence 结果保持。

## 4. 当前尚在执行或待实测的具体项

| 工作 | 可确认的当前状态 | 闭合条件 |
| --- | --- | --- |
| Gaussian 43 件 owner 接线 | 原 run `53261957837` attempt1 成功；28 选择测试、4 注册测试、19 原命令及 6,128 项独立保存件检查通过；`256a0330` 已合入 43 个生产文件，连同报告共 53 路径逐字回读一致 | 这一固定工程接线已闭合；部署、非零失败终态及学习迁移另列 |
| Gaussian 失败终态扩展 | 已重绑定到 `256a0330` 的 Current120＋Gaussian43 生产树：32 文件不变、11 修改、6 新增，形成 49 文件；`09c20fd3` 推送资格化包，原 run `53272484401` attempt1 当次已在运行，结果待收集 | 在同源 worker 中实际完成 34 项规定测试；原 Child 实际 wait 后，同 journal 记录 tag9、保留 checkpoint、未知成本不补零，持久化后才释放；当前未把 17 件扩展提升为生产通过 |
| 宽域含费 ACT | R3 源 `484f361e` 的 run `53272849816` attempt1 / job `164977350574` 成功；8,633 原 native 调用、完整保存件与原 cgroup 终态均已核对；旧 R2 failure 保留 | 该固定 hosted-direct 数值与保管资格已闭合；B3/native-source、原 owner 采用、同模型完整行动链和未来收益另行验证 |
| F2 真实科学消费者 | 研究消费者真实闭环通过：revision 0→1 采用→2 回滚，12 个冷启动概率实际改变、回滚后完整输出恢复；两次 exact retry 和回滚后迟到 retry 均保持原回执语义，原件及终态已核 | 这一固定研究消费者链已闭合；原生 CellJournal／HIA owner 的真实采用、不同未来任务与全成本独立净收益仍各自待闭合 |
| Gaussian typed history | R2 六文件候选静态审读通过，原 scan 同时保留真实 before/after、Gaussian receipt 与 witness，全部材料计入原 1 MiB；原 just test 首轮因缺八个自动测试入口在编译前 exit96，已补精确原源 | 完成原 crate 实测及最终格式化后接 typed credit；结构夹具不算新 Gaussian 数值执行 |
| Q15 独立采用门 | [55-op CFG](rsi_acceptance_r0/NATIVE_Q15_ZH.md)在不变 60 秒预算下五项机器义务满足，512 例每侧 472 正常、40 trap；完整测量和成本原件已读回 | 关闭有限数值门；同一 ELF 对照 unchanged、未采用，外部／全搜索成本仍不完备，不能据此宣称 RSI 净收益 |
| 非 Sparse 学习接面 | 一维 hazard prior 已有 402 native 状态／score 资格，D5 候选选择器已有 138 native；四基连续 prior 有独立精确参考 | 以可编辑参数为维度的 typed 信号；完整 joint／history 迁移；独立保持集、真实采用与新任务使用 |
| 长期预测与模型迁移 | T64→T128 精确重投影参考通过，容量随历史增长 | 预算明确的 bounded migration、F64 数值资格、HIA 实现及原 owner 冷恢复 |
| 端到端自主改进 | 局部算子、存储、原生和集成各有进展 | 不同任务实际消费新字节；扣除全部成本后的独立净收益；多代改进器效率证据 |

ACT R1 的原失败保管完整：artifact 3,021,424 B、75 成员；probe 实际 exit1、stderr 1,341 B。失败位于标准库 `libpython3.12.a` 的 32 MiB 单文件守卫，原件未保存该文件确切长度。已经发生官方 Python 模块导入及一次 probe，未进入 assemble／compile／native。新修订不能声称旧 run 成功，也不能预言总额检查一定通过。

ACT R2 已保管原 artifact 26,980,930 B、123 成员以及内部原 ZIP 22,477,234 B。其 native FINAL 记录 8,591 成功＋39 Core 拒绝＋2 extent 拒绝＋1 alias 拒绝，unexpected／uncertain 为 0；这是原执行记录，独立数值 reader 尚未运行。具体 controller 失败是原 unit 已处于同 InvocationID 的 `active/exited` 成功终态，MainPID 归零而 ExecMainPID 保留，systemd 清空了终态 ControlGroup 字段；旧身份判断仍要求运行时路径。R3 已实现运行前持有原 cgroup 目录 fd，并同时核原 invocation、原主进程身份及原捕获 cgroup 真正为空或已移除；运行中缺失、不可读、被替换或身份不一致继续拒绝。49 个快照／普通目录机械用例没有调用真实 systemd 或 kernel cgroup，故实际生命周期仍由新原 run 验证。发布前另修正一个历史文件名：将保留失败记录名中的 FAILURE 改为 REJECTION，内容不变，原 collector 的拒绝谓词不变；该未发布旧包没有执行。

ACT R3 原 artifact 为 27,185,033 B，SHA256 `55263669feb918e4f730870e853bfbb1b1bfe5ef12cf7d68cbe41e0584fe12ae`：外层 151 成员、内层 362 成员，41 Git 来源与 42 frozen/nested 副本绑定完整。原 saved reader JSON 526,028 项，最终 stdout 526,031 项；追加两次 save 检查和最后 wall 检查已由原源码核对。本轮独立 stdlib 保存字节 reader 的 166,576 项断言全部通过：8,633 行含 LF 的输入 hash、intent/return、完整前后 buffer/redzone/alias、同 InvocationID/PID 与四次 held-original cgroup 移除观测一致。原数值为 8,591 成功、39 Core 拒绝、2 extent 拒绝、1 alias 拒绝，uncertain/unexpected 为 0。没有新 native/VM/模型/数学调用；reader SHA `570fa470c1d8f0f89fe994ef2240203a6c174d8c51672ad02c587273c779ead1`，结果 SHA `ee9c0977bc8161c666eb4a4074945dd577e115f629c43110fc9c3da0778fe410`。原 ZIP 与完整 reader/source pins 保留在本轮 Library 原件和执行检查点中，旧失败未回写。

## 5. 最新计算神经科学怎样影响研发

[最新原文研究与具体接线](NEUROSCIENCE_AND_PLASTICITY_UPDATE_20261231_ZH.md)已纳入 2026-12-23 Nature 的树突平台电位快速可塑性、2026 Nature Communications 的 iTDS，以及持续可塑性、选择性学习和反馈信用相关工作。这里把生物现象变成待检验机制，不把物种／细胞层面的结果直接当成 Hepta 的能力证明。

实施重点为：快 eligibility 与慢参数的双时标；输入与反馈特异的三因子门控；有预算的结构重组；稳定记忆与可塑性分工；异步局部信号与全局 NDU 之间的信用分配。iTDS 的监督和缓慢跟踪反馈条件要在消融中保留，不能改述成任意无梯度权重编辑。

仓内已有可用于设计的反例与推导：错误门控可把 Brier 平均梯度从 +3/10 翻为 −3/10；正概率加权恢复均值但增大方差。Gaussian 完整 joint 的两种状态可以保留相同边缘量，却给出不同下一预测；只存少量矩会丢失决策所需信息。posterior 重新作为 prior 再沿用同历史会重复计证据。上述结果决定实际接口和消融，而非只给 Cell 增添仿生名称。

## 6. 架构与 HIA 下一顺序

1. **原始执行事实闭合。** 先完成 Gaussian 同源 owner 的成功、迟到、取消及失败终态；保留原 invocation、request、完整状态、真实 wait 与成本。所有 UNKNOWN 只按原 operation 对账，避免重复派发。
2. **纯数值接线。** 因果 forecast→概率域转换→同费用 ACT→收益保持，各步绑定同模型、同历史 cursor 和精确原字节。单独通过的算子接起来后仍要验证完整顺序与拒绝路径。
3. **参数型学习。** 先接已资格化的一维 hazard prior 与 D5 候选接口，绑定完整 episode、参数坐标和原 outcome；迁移保留完整历史含义，同时更新 frame 内最后一步条件归一化量、观测前预测和新模型 prior_sum；offset128 不是累计 Z，offset144 也不能照抄旧模型。相关四基 prior 再作为下一版本，具有 3 个自由参数及新的 34×33 joint 数值形状，不能继承当前 33×33 接口。参数编辑与状态变换同时验证。
4. **原 owner 的独立选择与采用。** 候选生成、保持集与新任务评价分开；采用后必须让另一不同任务冷读新内容。所有搜索、失败、评价、部署、恢复与通信成本纳入目标。
5. **可测的多代改进。** 固定基线、预算、任务分布和评价期；比较第 g 代改进器与第 g−1 代发现有效改进的收益和成本，再判断是否产生递归改进。多 Cell NDU 必须沿用同一根目标与策略可行性合同，局部自评改进不自动汇总成全局改进。

HIA 适合实现可独立审查的数值内核、状态 codec、原生 ABI 和受限迁移。当前固定构建门的 B1/B2/B3 成功属于其准确源码与模块集合；整套 Rust host／编排仍存在，不能据此宣布全量 HIA 替换完成。运行时发现合同本身也不等于执行或采用许可。

## 7. 如何判断接近 RSI

闭环必须逐项留证：

**真实 outcome → 可归因 credit → 改变后的模型／策略内容 → 独立选择 → 原 owner 采用 → 不同未来任务使用新内容 → 全成本下净收益 → 改进器跨代效率提升。**

一个可检验的净收益定义是独立任务上效用差的保守估计，减去搜索、训练／编辑、评价、部署、通信、恢复和失败成本。成本缺失保留未知；不能以局部 NLL、动作一致、单个 benchmark 或一次构建通过替代该目标。保持历史能力与获得新能力分别评价；IID、突变、多模态、延迟反馈及跨来源任务分层保留，负向结果用于改进设计。

本次的审计覆盖包含固定全树／分支清单、相关核心源全文审阅、实际构建和定向回归。早期树清单 55,836 路径／6,092 分支与本次不同基线的 56,493 件预期源码并非同一时间切片；清单覆盖也不等于逐文件形式证明。当前工作未擅自删除 HIA 分支，未以定时续研替代执行，所有已发布修改按原回执记录。持续推进以上具体闭合点，完成一项即更新实际状态。



