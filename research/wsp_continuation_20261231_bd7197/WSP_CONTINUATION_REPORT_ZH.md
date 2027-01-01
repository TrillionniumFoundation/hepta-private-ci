# 本轮连续研究结果与当前阻塞项（2027-01-01）

本轮已经完成三类实际工作：同一完整权重图像的 582 项 HIA 原生精确范数核验；SCAN 数据暴露×样本顺序消融；正常 HeptaRuntime Colab 上 Dec9 当前源码比较及其全部保存结果的独立复核。研究、实现、原始失败和负结果一起保留。生产采用与真实交易仍为 0；当前不能宣布所有阻塞项闭合或已完成 20 小时连续研究。

## 1. 直接编辑与训练的实际质量

下表是三训练种子各自验证选择后，在同一 10,000 测试样本上得到的准确率的均值。总计数分母是 30,000，表示三个配对训练种子的重复评估，不是 30,000 个独立测试样本；BASE、BIAS、US1 也不是九个独立训练种子。每个候选的预测、各例负结果、全部 324 头和 54 项选择均保留。

| 固定缺陷 | 原始 | 解析全头 | 解析单行 | Adam 全头 | Adam 单行 | 单偏置规则 |
|---|---:|---:|---:|---:|---:|---:|
| BASE | 94.7067% | 94.7667% | 94.6967% | 94.7400% | 94.7167% | 94.7067% |
| BIAS | 93.3533% | 93.7800% | 94.0167% | 93.9133% | 94.6133% | 94.7400% |
| US1 | 87.3600% | 91.4900% | 91.7567% | 88.7133% | 92.5500% | 87.3600% |

单偏置故障适合直接定位并只修改该参数；US1 下单行解析编辑平均提升 4.3967 个百分点，但单行 Adam 提升 5.19 个百分点，并在三种子均更好。BASE 的解析单行有两个负例，Adam 单行也有负例。方法菜单和计算量不同，结果不能包装为直接编辑普遍优于梯度训练。

独立审计重算了 972 个预测向量、5,241,996 个标签比较，核对 648 个 NPY 头数组和 106,920 个 F32 词。全部选择封存早于测试标签语义解码。18 条 Adam 轨迹的固定 1–1,000 步快照均保存；没有删掉早期或不利结果。完整依据见 [Dec9 独审](dec9_current_source_v1/independent_actual_review/REPORT_ZH.md) 与 [固定计数图](figures/WSP_FIXED_COMPARISONS_20270101.svg)。

这是当前源码的机制比较，尚未恢复作者全部 REA/GPT 原始会话和隐藏材料，不能称为原会话逐项重现。

## 2. SCAN：数据暴露是主要解释，顺序仍有可测影响

固定 300 步时，四组新任务 exact-match 计数为 gold 原序 0/2,568、gold 倒序 0/2,568、teacher 原序已保存 2,317/2,568、teacher 倒序新增 2,359/2,568。四组旧任务均为 996/1,000。teacher 顺序差为 42/2,568，即 7/428，约 1.6355 个百分点。保存的直接编辑结果为 2,563/2,568；本轮未重复执行它。

新增三条轨迹共 900 次训练前向、反向与更新。独立保存数据审计核对 30 组整数结果、53,520 行、2,568,960 个位置、13 个固定快照及全部训练事件。暴露因素同时改变支持集、标签来源和权重；只有同一暴露因素下完整 300 步的样本多重集相同，较早前缀不同。测试输入此前已暴露，不能据此声称严格未见泛化或同信息、同算力优势。

完整来源、实际运行、整数结果、失败保留与独审都在 [scan_exposure_order_v1](scan_exposure_order_v1/independent_review/README_ZH.md)。

## 3. HIA 原生编辑链：完整图像范数已经实际通过

此前 r4 固定 90 病例核验完成；随后针对实际保存候选，按原始完整父权重锚，处理 591,104 对 F32 权重值。完整路线实际执行 578 个页核及 4 个合并核，共 582 项 native；全部完整输出等于独立整数参考。原 CPU 预算门、额外精确预算门和二者合取均通过。只有一次原始范数调用，三组有效权重在同次调用捕获；原私有 A 及全部状态在 native 开始前恢复，两个新租约均释放。

582 运行没有新增训练、模型前向、模型构造、编译或 VM 病例。外层实测前缀约 113.35 秒，内层约 112.89 秒，两区间重叠，不能相加。独立审计已报告从原字节重算所有权重对及 582 输出通过，完整包回读仍单列跟踪。

该结果只闭合本次同图像范数与执行链的有限义务。它不证明任意 A 的 nested-F32 前向等价，不补齐实际 FENV/FTZ/DAZ/BLAS/pow 域，也不证明模型质量或交易收益。相应正式源码和实际报告继续写入 [hepta-runtime PR 764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)。

## 4. 从权重可编辑到价值可改进

[protected_value_planner_v2](protected_value_planner_v2) 已完成独立理论复核。固定受保护特征 P、目标特征 X、目标变化 D，令 Π=I−PP⁺、E=ΠX，则满足 AP=0 与 AX=D 的条件是 D=DE⁺E，最小 Frobenius 范数解为 A*=DE⁺。固定 B 时还需目标落入 B 的像空间。母锚预算在因子坐标中应是带中心及不可消除残差的二次约束；分别可行不等于这些约束的交集可行。

固定路径法则和仿射收益下，NDU 的均值—方差形式可写为凹目标与二阶锥约束，能够先算全局可行目标再反推权重。该结论依赖固定路径法则；状态、策略及后续转移一起改变时，不能把同一结论直接称为原系统全局最优。完整因果控制相同才推出同路径收益相同；缓存类别相同本身不足。

实际 Pocket 48 维状态已有 24 个联合 Belief 分量，不能误诊为“没有联合信念”。其当前两输出为 ACT/ESCALATE，Call/Put/首达值已融合为特征，不能把输出名称解释成金融双通道价值。下一步必须落到实际消费者函数和完整行动成本，再决定改读出、状态交互、reset 或 continuation Q。旧 r5 的 ACT 选择次数为 0，语义是 40 行全部 ESCALATE；原指标不变，说明文字已在 Trader 提交修正。

## 5. 最新论文与原生目标字语义

已继续读取 2611.28781v3（12 月 24 日修订）。论文报告的最终有限 DSL 重建结果是 159/160 个修复程序，含作者重写；原始 45 次会话使用较早 DSL。这是作者报告的结果，现有材料不足以宣称原作者全部 builder/会话已复现。详细来源与版本差异见 [v3 主文复核](vision_repair_v3_primary_review)。

本任务独立组件实际完成 34 个冻结病例：21 次 builder 尝试、7 次成功、14 次预期拒绝、7 次原字恢复（含一次声明的中途失败）。F32 的 2^25→1 例说明“先存差值再相加”可能得到 0，而直接目标字是 1；安装合同必须核对实际目标字。三组空间反转负对照保持诊断核求和但映射不同，均保留未识别状态；相同前层均值与二阶矩也不能唯一确定 ReLU 后统计。见 [组件记录](vision_repair_component_v1/README_ZH.md)。这是有限标准库组件验证，不是作者深网 benchmark 或已经接入 HIA 的原生事务。

## 6. 已识别的阻塞项及正在做的修复

| 阻塞项 | 当前证据 | 继续推进的具体工作 |
|---|---|---|
| Pocket 最新数据链 | v8：tools.sock 缺失、execution 自动重启；未取得新成熟样本 | 按实际消费者与服务来源定位；不把陈旧行情或旧评估当新样本 |
| 实际金融价值语义 | 现有 ACT/ESCALATE 与融合特征尚未构成 Call/Put、Continuation Q、NDU 完整价值链 | 钉住函数与参数映射，构造可验证最小接入 |
| 全 A 浮点前向域 | 条件几何曾排除 31/32 原始目标；实际域排除仍为 0 | 将后端与舍入误差域绑定到真实 forward；范数通过不代替前向证明 |
| 新联合状态实验 | 上游声称新的 32 种子与此前实际 cohort 完全重合 | 保留旧实验暴露身份；冻结不重合的 32 种子、64 镜像轨迹、5 方法 |
| Colab 收尾 | Dec9 科学子进程成功，外层 finalization 失败；完整保存结果独审通过 | 在原预算内先筛选再 hash，去掉重复全树 hash；仅对保存资料做一次打包回归 |
| 精确作者 REA 复现 | 当前源码和机制已比较，原作者完整会话/隐藏材料不全 | 继续区分作者结果、独立复现、改编与新实验 |

Dec9 收尾的具体机制是 owner 函数在同一外层进程降低累计 CPU 限额，外层随后先 hash 全树再筛选，并再次 hash 全树求大小。两个信号共用同一 handler，保存记录不能区分实际触发信号。正在修复重复工作，保留原限额和失败原件；不会把 owner 函数返回 0 误写成独立 owner 进程成功。

14:41 UTC 的正常资源检查显示 Colab 账号已认证、CPU 可申请、活动 runtime 为 0，但容量观察不保证分配。Kaggle 返回 401 UNAUTHENTICATED。下一轮完整 trace 的原 profile 不在正常 CLI 列表中，使用符合原始 CPU/内存/时间上限的 ROG 路线作为后备，不缩减 trace、不修改 profile 或账户。既有 Dec9 科学比较已实际使用正常 Colab。


---

# 前序完整研究记录

以下按其原始日期、源码和实验域保留；如当前状态改变，以上述当前报告和机器状态为准。

# Hepta Weight-Space Programming：实际权重、实验与原生实现进展

## 当前实际进展（2027-01-01 07:37 America/New_York）

[SCAN 独立 gold 与整数评分](scan_saved_gold_audit_v2/README_ZH.md)已实际完成。重新构造固定官方 gold、mask、两次排列和行顺序后，独立核对20组保存预测、35,680行、1,712,640个标记位置及90项汇总，全部一致。直接编辑2563/2568，预定主Adam2317/2568，另一个固定Adam终点2489/2568；全部8个Adam快照、旧任务995/1000的负结果和v1启动guard失败原件均保留。完整51成员ZIP、逐行整数数组、原预测和所有gold已保存。本轮闭合缺少独立gold的证据缺口；信息与总计算量公平、全新测试泛化和金融收益仍须另外证明。

[状态混叠与单步NDU分析](state_aliasing_first_passage_v2/README_ZH.md)给出同一随机过程下两类历史在相同表示中需要相反动作的构造。下游编辑面对正价值间隙时具有不可消除的条件期望遗憾；NDU版直接处理随机策略引入的额外方差，并把真实单步目标与期望Q值区别开。解析证明及两轮独立审查保留原字。它要求检测实际checkpoint是否真的丢失信息，不能由构造直接判定Pocket模型存在该碰撞。

[预测状态闭包](predictive_state_closure_v1/README_ZH.md)从生成元、首次到达杀死算子、reset和观测似然构造共同不变线性空间。四状态例的精确有理数实际运行得到维数3、3、4、4，去掉恒等坐标后为2、2、3、3；核对160项算子等式与两例精确Bayes更新。原证明的基选择措辞已单独修正并复审，原冻结、原结果与修订文本均保留。该结果适用于列明的有限已知算子，不代替全局多期NDU策略取得或实际模型地址映射。

[Colab 正常运行环境](dec9_colab_metadata_v1/ACTUAL_README_ZH.md)通过标准plan/execute/collect完成一次metadata任务，并释放本次owned runtime。实际是Python3.13.18、Torch2.14.1+cpu、NumPy2.4.6、SciPy1.16.3；这些版本由包元数据读取，数值包尚未在该任务中导入。原ROG的92个键文件均不匹配，12月9日论文的数值复现正按实际≤600秒正常合同重新绑定。原900秒ROG草案未冒充云运行，未改profile或凭证来取得资格。

Pocket4于07:06:20复查为114 completed、2 failed、0 running、0 admitted，最近adapter哈希保持一致。当前HOLD_NEW_TRAINING_FORWARD_WINDOW，mature_rows没有在该状态接口中计算，保持未知；引用此前的0会误导。权威quote时间仍为2026-11-04，source health也处于窗口等待，正继续追查链路。原native norm r3完成page的66 VM与66 native，merge因97914字节inline workload超限而失败；修订r4使用原正式path API，已独立源审，尚未发生其新metadata/资格执行。本轮仅报告已观察到的状态。

生产采用0、真实下单0；全部blocker与持续20小时完成状态仍为false。以下历史段落保留当时记录，其“待执行/缺少gold”应以本节的新结果为准。


## 当前实际进展（2027-01-01 06:33 America/New_York）

[教师暴露对齐的SCAN对照](weightcode_scan_exposure_adam_v1/README_ZH.md)已完成并通过完整63文件/15 NPZ独审。原直接编辑2563/2568；固定主Adam（0.001，300步）2317/2568，另一固定末快照（0.01，300步）2489/2568。全部8快照保留，包括一项旧任务降为995/1000的负结果。旧65-gold Adam全零不能解释成BP不能修复。信息和算力尚未完全对齐，测试输入已暴露；当前独审未从缺失的test gold重算EM。

[Runtime实际SDK事务](https://github.com/TrillionniumFoundation/hepta-runtime/tree/a8b6aaf329637ecc91f47f9dc501d1eaa9b4f93a/experiments/weight/pocket_scorer3_factor_owner_v2/sdk_route_recovery_v4)已推送：4编译入口、4 VM、4 native代码资格后，两个实际768字候选完成10 native事务与2原父模型CPU范数检查，新lease释放，9988 B adapter及私有receiver恢复一致。原v3失败与历史未知计数保留。当前通过的是borrowed artifact buffers；线上模型指针、原生范数和质量采用仍分别推进。

[Trader全A条件几何实际包](https://github.com/TrillionniumFoundation/HeptaTrader/tree/226d17d7f108108274a2046961da5a3420edf9e4/docs/research/wsp_checkpoint_20261231_bd719/scorer3_wholeA_actual_v1)及整数独审已推：在列明假设下，32行中的31行不能翻转；这不是实际完整浮点后端的全域结论。Pocket已完成的直接编辑/BP对照仍是小幅Brier改善、命中9/32和ACT 选择次数为 0（全部 ESCALATE），尚未取得真实收益改善。

[最新主干集成](LATEST_MAIN_INTEGRATION_20270101_ZH.md)已读取完整phase状态、HIA owner ABI与Trader PFT边界的新进展。12月9日论文所需4个官方MNIST原件哈希一致，当前源码数值适配正在实现；历史panel/config缺失与版本漂移保留。12月30日论文公开代码仍未发布。

生产采用0、真实下单0、全部blocker尚未闭合。下面保留历史阶段原记录，其中当时的“未执行/待完成”不覆盖上述当前结果。


## 2027-01-01 04:49（America/New_York）：官方重放和解析组件取得实际结果

[官方SCAN实际包](official_weightcode_scan_actual_v1/actual_once_v1/README_ZH.md)与[独立审查](official_weightcode_scan_actual_v1/independent_review/ACTUAL_INDEPENDENT_REVIEW.json)已完成。固定作者程序在803975个参数中改变257个，生成子模型canonical SHA与作者记录完全一致。新任务2568条的整句正确率从0提高到2563/2568（99.80529595%）；旧任务1000条保持996/1000，没有新增损坏。外部job正常exit0、完整日志持久化、worker与全部直接子进程回收。

该结果定位出一个可复现的结构修复：将jump embedding移到已有primitive的中心，并联动I_JUMP输出行与bias。它有20次forward/22396行的成本，其中宿主10次是逐次事件记录，程序内部10次来自固定源码和成功控制流推定；梯度更新0。程序枚举完整20910条语法输入，对13203条旧命令做模型输出校准，并探测964条jump组合，因此不声称测试输入未见或完全不使用标签。64条旧经验标签只参与诊断；新任务测试标签未传给编辑程序。本次忠实重放没有重新运行作者GPT搜索，也没有证明Hepta收益。

[WeightLoop官方组件](weightloop_reference_component_v1/README_ZH.md)的两条合成测试各执行一次，独审通过。解析分支用一次线性求解得到舍入后目标0.0018456309313993483，80步Adam得到0.0018456421547249904，起点均为0.1912186093145886。实际共2次fit、87次目标计算和87个梯度向量；解析分支没有梯度更新，但不能称零梯度计算。返回容器F64，只有授权坐标量化成F32。这两条测试重建相同seed的同一问题，不能扩大为四个完整checkpoint、整网原生编辑或端到端泛化。

计时分别保留：SCAN作者update为22.066909522秒，owner终态fsync前为34.576240493秒，cgroup CPU前缀125.034699秒；WeightLoop外部工具wall为1.897638221秒。它们覆盖范围不同，不相加为端到端成本，也不据此跨模型宣布加速倍数。SCAN实际CPUQuota4核、MemoryMax2GiB，优先Colab/Kaggle的已有常规路线失败保留，使用ROG后备资源。

Pocket原生SDK已进入真实metadata执行。旧源路径物化完成后，metadata暴露具体dir_fd审计兼容缺陷，目标compile/native/lease均在入口前停止，失败与退出证据保留。修复采用实际父fd的固定祖先身份及原loader代码对象校验，新v2源码独审中；不能把静审或封包记作原生资格成功。

下一组已写成独立冻结草稿：E/H/B三组参数的完整8格消融，加同257坐标的两条原Adam轨迹及8个预设快照，全部报告、不用test择优。此组尚未运行。它将比较相同parent/参数位置/65条监督数据；输入探测与计算预算仍不相同，结论必须明确这个差别。

生产采用0，真实下单0。Pocket小幅Brier改善仍没有变为收益改善；实际whole-A浮点后端、原生编辑事务、fresh金融监督和NDU完整收益耦合仍须闭合。没有将连续20小时研究或全部blocker完成标记为真。

## 此前阶段记录（保留当时状态）

## 2027-01-01 后续增量：完整收益误差、当前主干与官方程序复现

[定域对接全文](read_only_main_increment_v4/LATEST_SOURCE_AND_NDU_UPDATE_ZH.md)核对最新parameter-field metric transport、FBSDE物理时钟/事件奖励以及count原生结果。原count实验已完成48 VM、72 native；本轮是116项源码/结果元数据复核，非重新执行或全读私有归档。旧b187下native=0只作历史状态。

[完整收益L2证明](new_math_supplements/complete_return_l2_transfer_v1/COMPLETE_RETURN_L2_TRANSFER_ZH.md)给出sqrt(1+beta²Delta)锐系数、完整收益区间的收紧及H^-1边界，独立数学审查通过。当前Pocket仍无所需完整收益耦合，配套合同保持NOT_COVERED。

[官方WeightCode SCAN](official_weightcode_scan_reproduction_v1/README_ZH.md)完成242源/19数据原字物化及路径静审，程序重放和模型评估未执行。作者结果不计作本轮复现。正常Colab账户身份请求失败、Kaggle三账户401；ROG准备成功后，H读取/源stager出现MCP超时，按原身份保留UNKNOWN。Runtime已推最终Pocket SDK和精确HMM threshold planner的源与独审；新原生调用仍0。


创建：2026-12-31；更新：2027-01-01；时区 America/New_York。本文给出当前接受状态。原始失败、成功观察、原文件可用性和新执行资格分别记账。**生产采用为0，全部blocker尚未闭合。**


## 2027-01-01 增量：整条权重方向、六组 Belief 实际结果与真实新采集

### 整条合法权重方向已经证明无法改变既有分类

[整条区间证明及实际原件](high_hazard_whole_ray_v1/README_ZH.md)已完成。ROG唯一job `1a2cffc7d3c-17916-683` exit0、complete/durable、无超时，含最终fsync为0.313266秒。它只读冻结的保存分数、误差包络与后验尾项，用精确有理数推导；新增模型、head、点积、参考后验、原guard、HIA、优化器、标签与随机样本调用均为0。

原1,536条历史由两个表示共享，形成3,072项逐行证明，不能算作3,072条独立数据。全部6,144个端点余量严格为正，两字段各1,536行均通过。HCSN合法F32 halfword数量为 **358,781**，EWMA为 **58,302**；这是两个独立字段区间，不能合成同一坐标上的417,083点网格。

在原固定特征、四字方向及原IEEE条件下，精确读出S(a)、舍入上界B(a)、后验误差包络T(a)均随系数a仿射变化。原符号sigma的余量C(a)=sigma*S(a)-B(a)-T(a)在两端均正，故整个闭区间均正。最小余量约为HCSN **0.0001575335935682125**、EWMA **0.0005368926009555826**。这也仅覆盖原12假设后验的声明包络，不等于真实过程Bayes保证。

因此继续沿这条方向枚举合法F32值，不会改变该已暴露面板的二元决策。原质量仍 **10/12**，high-hazard两字段180/256，parent分别186/188，last为202。可以结束这条方向的同一分类目标搜索。分数幅度、Brier、校准、其他权重方向、状态表示、新历史及真实NDU仍须分别研究。

[实际独审](high_hazard_whole_ray_v1/independent_review/ACTUAL_INDEPENDENT_REVIEW.json)核对逐行身份、唯一行号、正有理余量和汇总，没有重算原S/B/T。6,035,327 B逐行记录、源、原输入和执行观察已进入公开投影ZIP：3,479,455 B，SHA256 `78818b9c7539085996ebb4b19a993c86b29dcd8786ed2c65f21d4f6796d97154`。28份原件不变、6份运行文档明确投影；35成员私有原包保持原字。[完整归档独审](high_hazard_whole_ray_v1/archive_completion_review/ARCHIVE_COMPLETION_INDEPENDENT_REVIEW.json)核对成员、CRC与完整输入；它没有把固定解释器身份称作整个OS镜像。[两个最大端点的实际独审](high_hazard_endpoints_v1/independent_actual_review/README_ZH.md)也已补齐。

### 连续 Belief 复用与六组预先固定的消融

[主干b187复用审查](continuous_belief_reuse_v1/CONTINUOUS_PRIOR_REUSE_AUDIT_ZH.md)绑定18份原源。仓内已有当前符号/翻转数/匹配数的截断Beta推断，涵盖形状1..8；[uniform稿](continuous_belief_reuse_v1/source/UNIFORM_PRIOR_COUNT_DERIVATION_ZH.md)是其特例。原稿末尾建议小T验证属于写成时的状态；后来查明765短流资格已完成，本轮不重复执行。

原资格为765案例、73,686比较、196,602精确隐路径，最大误差2.983724378680108e-16，仅覆盖前缀0..7、future oracle至8。HIA count源的parse/VM/native/owner资格仍为0。T64单count可用u64，总count需要65位，Beta加权质量需要更宽整数。

[TV/NDU范围审查](continuous_belief_reuse_v1/UNIFORM_PRIOR_TV_NDU_SCOPE_REVIEW_ZH.md)要求量化先验为pushforward；实际先验不同还须计入其TV。rho重抽参数不属于同一固定参数混合律。收益迁移要求同一历史策略与参数无关的共同收益/成本核；相同权重经不同Belief encoder通常已是不同历史策略。

六组实验已经完成：[源、原件、完整汇总和图](continuous_prior_quality_v1/README_ZH.md)已归档。两家族×16独立seed-pair×2镜像流×64步，共4096观察；不是4096个独立样本。六组为continuous uniform、原rho0、原rho1/128、预先固定的prior-only rho0、hard last及特权known-law oracle。只改prior的24个F32词，支持点及五个其余数值张量不变；新派生身份保存在metadata，未训练、未用真实参数或标签选参。

| prior-only相对rho0 | h=1/4 | h=1/8 |
| --- | ---: | ---: |
| latent NLL差值 | −0.03274295851610215 | −0.015178079206778747 |
| latent Brier差值 | −0.012688415246585028 | −0.005326729091521283 |
| all-time准确率差值 | +0.0419921875 | **−0.0078125** |
| terminal准确率差值 | 0 | **−0.0625** |

连续方案的预设主指标continuous减rho1/128的NLL分别为−0.025880810833672396和−0.004693827455099043。prior-only的latent NLL/Brier在两族均比continuous低；continuous并非全面占优。h=1/8的分类与终点退化保留，不能改用有利指标作为事后采用门。hard-last错误的NLL为正无穷，不加epsilon。原协议只作描述性比较，未追加显著性检验。

唯一ROG作业 `1a2d02ac75f-17916-a3b` exit0、complete/durable；worker经fsync墙钟13.531005秒/CPU12.661783秒，owner完整14.444115秒。实际14,374,952个连续分支；这包含全部组、参考、记录和归档，不能拿总耗时做等算力方法排名。[独立实际复核](continuous_prior_quality_v1/independent_actual_review/INDEPENDENT_ACTUAL_REVIEW.json)核对125个原ZIP成员、4160状态字节切片、全部64记录/进度、31固定加2变动计数。两个审计器格式断言失败原样保留，修正只读取保存字节，未重跑科学。

原2019项源/环境绑定前后相同。研究文件stage/reload及恢复原NPZ成功；[实际编辑后权重](continuous_prior_quality_v1/edited_weight/PRIOR_EDIT.npz)已提供。完整99,459,657 B科学ZIP保存在ROG原路径，当前Git提供源、原输入/编辑后NPZ、全部原文本、freeze、运行/独审和图，不包含完整joint数组。原checker没有给出整个64步连续递推的理想误差界。正常云profile先查后采用ROG回退，未改selector或资源合同。

### 从结果推进到全历史解析边界

[新定理与完整证明](continuous_prior_quality_v1/threshold_proof/SYMMETRIC_HMM_LAST_MAP_THRESHOLD_ZH.md)给出：uniform初态、已知对称二态HMM、p∈(1/2,1)、h∈[0,1/2]下，MAP对所有有限观察历史恒选当前观察，当且仅当 **h≥p(1−p)**。证明利用全正/全负前缀的可达先验极值，而不是任意先验的粗界；临界等号也没有有限历史tie。p=4/5的临界为4/25，本实验h=1/8与1/4位于两侧。前者的++−符号例给出posterior823/1595>1/2，说明历史可以使最优类别反对最后观察。

[单终点NDU推论](continuous_prior_quality_v1/post_result_proof/POST_RESULT_HIGH_HAZARD_ORACLE_AND_NDU_ZH.md)进一步证明：固定T、唯一收益−C×误判、C>0、同law/同信息且动作不改变law时，Bayes误率e满足任意分类器误率u∈[e,1−e]，因此Bayes同时最大均值和最小方差。对声明的单调NDU，它是该受限域全局最优；高hazard e=1/5的值也已给出。该论证不适用于累计错误、费用、停止/Reset或实际交易支付。

这些数学稿明确为结果后分析，原预数据说明原字保留。样本中continuous准确率略高于oracle不能推翻总体Bayes上限。新边界可以约束planner的无效分类搜索，仍允许概率校准、停止控制及新收益目标继续研究。

### Pocket对照已独审，真正的新采集失败并保留原件

[Trader固定提交d43d214](https://github.com/TrillionniumFoundation/heptatrader/tree/d43d21403bd2c3bf8b459a73725c801fa1380ba6/docs/research/wsp_checkpoint_20261231_bd719)含349文件，补齐r5执行源/冻结清单/实际独审。原32训练、40保护上的Brier微小增益与9/32命中不变。1098报价/54失败的历史WATCH已经确认就是既有85行，[来源对账](pocket4/WATCH_85_LINEAGE_RECONCILIATION.json)保留其已暴露身份。

新周期在数据前固定IDENTITY_CHILD、DIRECT、BP和evaluation-only用途，独审后唯一派发 `1a2d00da6d1-17916-7b3`。实际 **exit2 / CLOSED_FAILED**、complete/durable、无timeout；execution子进程exit6，原生API记录16次内部连接失败和一次502。WATCH未获准，common collector未启动；16次内部连接属于同一原始进程。

新报价/标签/模型/训练/采用/下单均为0。本任务全部子进程已回收、无强制kill，收尾活动socket为0。22原件+清单形成23成员私有ZIP，67,415 B，SHA256 `70a8c57f8edd2ae86b1f2d8f552d625c13bce70f5bd050cc308f46fad9d12c0b`。[实际失败独审](pocket4/scorer3_fresh_watch_v1/failed_capture/ACTUAL_FAILURE_INDEPENDENT_REVIEW.json)完整保留失败。采集后没有重新哈希checkpoint，不声称新增原字核验。

[后置服务/监听审查](pocket4/scorer3_fresh_watch_v1/post_failure_service/POST_FAILURE_LISTENER_SERVICE_INDEPENDENT_REVIEW.json)显示本机返回表没有TCP LISTEN4002；用户ibgateway loaded/inactive/dead、MainPID0、static，描述PAPER/manual only。该后置快照与API不可用一致，不证明全采集时段或停服原因。没有启动服务、改账户会话或用空日志生成评价集，新holdout仍被数据入口阻塞。

### 原生接线

[Runtime ce1f99d](https://github.com/TrillionniumFoundation/hepta-runtime/tree/ce1f99d879c6e2f5ed0d5979c7a847ae8bc6d986/experiments/weight/pocket_scorer3_factor_owner_v2)已发布38文件：25源独审、原parent预算锚反例、完整actual binding和首次metadata失败。既有v9页核容纳1024个F32字，无需重写即可容纳真实768字A。758个原portable成员加manifest、92个原环境文件已核对；实际A跨度[6912,9984)，两份保存候选的其余五组factor（包括B）保持原字。

原parent effective F32权重及分母用于预算，当前child A仅用于CAS与恢复。新SDK研究实例的实际service/lease仍在准备；先单独完成2 emit、2 encoding重编译、4 VM与4 native资格、2私有代码slot采用，再对两候选做10次原生事务和2次原范数检查。当前没有完成这些新调用。该路线不更改installed/global profile，不复用released或UNKNOWN lease。预算仍使用原PyTorch有效权重/范数函数，首次组件只允许拒绝并回滚，不带生产采用能力。

并发/崩溃恢复、完整Agent planner、真实consumer和新样本收益继续推进；源码或输入绑定通过不等于这些能力已完成。

## 此前实际增量：scorer3 对照与最大合法端点

scorer3 的 Python 3.12 求和兼容修复已经实际合成验证并通过最终源审。ROG 唯一模型作业 `1a2cfe5c021-17916-583` 已成功退出，完整 durable 输出与进程清理均确认。它保留原 759 份输入、原父权重范数锚、固定的其余五组 factor（包含 B），只比较同一 768 维 A（形状 1×768），使用 32 条原训练行及 40 条 ACT 保护行。原内建 PRICE apply 与镜像在 2,376 行上逐位一致；旧 r4 因求和语义不符被阻断，未科学执行。

| 原固定 consumer、原预算 | Identity | DIRECT ridge | BP 64步 |
| --- | ---: | ---: | ---: |
| PRICE32 Brier | 0.7949825836913207 | 0.7949743680855335 | 0.7949813768438904 |
| PRICE32 命中 | 9/32 | 9/32 | 9/32 |
| ACT40 的 ACT 选择次数（其余为 ESCALATE） | 0 | 0 | 0 |
| ACT40 平均原费用 | 0.5 | 0.5 | 0.5 |
| 独立臂耗时（秒） | 共享基线 | 0.125196513 | 2.247646560 |

两臂各评价 4 个非 identity 候选；DIRECT 4 次解析 ridge/1 次SVD/0次backward，BP 64 次step/backward。共享设置 0.116101 秒，含导入的 worker 4.115065 秒，owner 含最终fsync 5.269589 秒。共同选择查询上限不等于相同总计算量；时间为单次 CPU 实验，不是通用加速比。六组参数逐字恢复、BP优化器恢复为空初态、866项绑定执行前后全相同。训练Brier有微小改善，离散命中和ACT成本都未改善；fresh holdout 为0，生产采用为0。[完整聚合、原结果SHA与逐项计数](pocket4/scorer3_actual_r5/ROOT_ACTUAL_SUMMARY.json)。

HIA 最大合法权重端点作业 `1a2cfd89831-17916-4ec` 也已实际exit0，含最终fsync 0.599118秒。两组原保护检查708行、4次原生字段调用、3072次候选head及4次restore probe均完成；保存对照的3072逐行决策均不变，非仅12个汇总净变化为0。质量仍10/12，高hazard两组180/256；原parent为186/188，末次观察为202。该结果关闭“把同一方向推到最大预算即可修好”的端点猜测；当时尚缺整段证明；本报告顶部的后续保存分数/误差界分析现已完成。

Trader六文件CI修复已推 `b4ab76b9be85b879dee79ea042c1e5ad0bd81fec`，12项原选中回归测试全部通过；不冒称完整GitHub workflow绿色。行情链当前只读诊断为socket连接失败→execution catchup无效→gateway事件就绪超时，尚未更改服务或订单账本。下一步聚焦状态/Belief支持与消费者可表达性，而非继续无区分重训。

## 核心结论

直接编辑能够修复可定位、可表达的局部读出问题。本轮已完成真实 checkpoint 对照、Pocket4 完整父子前向、原生字段编辑/恢复，以及有限 HMM 的无梯度全局规划复现；目前仍未得到足以采纳到真实交易模型的端到端收益。

- 真实 HCSN 重建 checkpoint 完成 10 臂对照。10% 预算 direct 的测试 MSE 相对 parent 下降 66.888%，仍为静音基线的 1.5313 倍；bias-only 解释 99.9026% 的改善。
- Pocket4 固定 85 行上完成 170 次完整前向，父子都为 5/85 命中，PRICE 答案与 ACT 选择均未改变。raw-softmax Brier/NLL 略有改善，但原训练固定 consumer 与同预算 parent 比较器均为 16/85，child Brier 略差；校准后仍无权重质量增益。
- 联合编辑两个 2×48 F32 字段通过 354 条原训练约束，固定面板通过 10/12 质量门。原生 shadow 已实际运行且独立复核通过，两个 high-hazard 门仍失败；全部候选均已恢复，没有采纳。
- 完整 (d,f) 策略矩库已经在 V8 和正常 Colab CPU 上分别完成固定 H=3 的无梯度编译与评价。Python 实际消费 69,408 字节 F32 文件，完成 5,784 次双输出 head；这是有限已知 HMM 的方法验证，尚不等于真实 checkpoint 的能力提升。
- 新推导给出全局 NDU 的 W2 迁移界、First-Passage 截断与 Reset 的有效条件，并区分固定法则下的随机策略、稳健 max-min 和组合收益。HIA 原生矩读出与 NDU 比较已在四个固定 law 上完成真实执行和独审。

已有历史失败及 UNKNOWN 任务保持原状态；新执行另行冻结、审查并记录。生产模型采纳为 0、真实交易为 0。本任务尚未达到用户要求的“连续 20 小时且全部 blocker 闭合”；没有创建周期续研任务或以长实验时长替代研究。

本轮最新实际原件：[Pocket4 consumer聚合与独审](pocket4/fixed_consumer_v3/README_ZH.md)、[HIA Q29完整实际与独审](moment_bank_hia_native_v1/actual_complete_v1/README_ZH.md)、[C=1原生矩检查/投影/恢复](moment_guard_c1_native_v1/ACTUAL_REPORT_ZH.md)。六模块参数连接、下一次direct/BP协议与scorer3解析接口见[新增对接](pocket4/SIX_MODULE_MAP_AND_NEXT_COMPARISON_ZH.md)。

## 模型身份与 Pocket4

Pocket4 Laya、ROG HCSN 重建 checkpoint、HCSN/EWMA posterior 参数场是三个不同对象。ACT/ESCALATE 不是已确认的金融 Call/Put；重建 decoder 的改善也不等于交易收益。

Pocket4 base 为 643,835,514 字节、170 个 tensor，含 321,908,995 个 F16 权重和 3 个 F32 temperature buffer。全量扫描 NaN/Inf=0、零值 161、subnormal 339,106、无全零 tensor，temperature 均为 1；该扫描本身没有执行 forward。[身份与数值扫描](pocket4/base_numeric_scan_v1/README_ZH.md)

Parent/child 共有部分 2,214 个值改变，child 新增 66 个 ACT 参数。正式评价在加载 child 前保存 parent 的 zero-B ACT，并在完成后恢复全部 factor 原字。base 冻结、RNG 不变和 factor 恢复检查均通过。

### 当前训练与版本复查

最新只读观察为纽约12月31日23:52:27：status报mature_rows=0、new_mature_rows=0并等待标签；稍早PSI HOLD没有刷新数据，彼时行数仍UNKNOWN。source-health仍拒绝新窗口，最新权威报价停在2026-11-04 04:59:12.990 UTC，且历史跨度、新鲜度和端点/路径覆盖三项均不足。BTC导出目录缺失、EUR只见8项旧文件。服务active不能证明报价进入；canonical owner未连接是独立采用门，尚无证据证明其导致行情停止。[当前原字聚合与解释](pocket4/current_metadata_v5/README_ZH.md)

纽约 22:02–22:07 的新只读快照确认：训练/评估/feed 服务 active，但任务队列为 114 完成、2 失败、0 RUNNING、0 ADMITTED，等待新成熟标签。注册仍是 child8fe51f…、job c216bb…；114 个 artifact metadata 中按 mtime 最新的仍是该子版本。两份小 adapter、父子 metadata、当前训练配置和九份关键源码均匹配冻结身份，没有发现新 Checkpoint。base 只核 stat 版本，未重新读643MB。NO_FORWARD_TRIAL / NO_CONTINUOUS_OPEN_WINDOW_FITS 是窗口状态，不能当作性能否决。canonical owner 未连接，自动交易 false。[快照与来源](pocket4/current_metadata_v4/REPORT_ZH.md)

### 实际完整前向

纽约 2026-12-31 20:13 左右的资源观察显示约 14.696 GiB 可用内存、PSI full avg10/60=0，满足原 8 GiB 门槛。队列为 114 完成、2 失败、0 运行，控制器等待新的成熟标签；不能把这一状态描述为仍有训练 worker 正在运行。

冻结 continuation-v3 随后一次完成全部 170 次完整前向，worker 用时 103.583143189 秒，真实外层进程 exit 0。评价没有新拟合、梯度、候选或下单。原 v1 资源拒绝与 v2 源审阻塞均保留，未作为成功覆盖。

| 固定 raw-softmax 指标 | parent | child |
| --- | ---: | ---: |
| 总体命中 | 5/85 | 5/85 |
| 300 秒命中 | 3/65 | 3/65 |
| 900 秒命中 | 2/20 | 2/20 |
| Brier | 0.979736342835063 | 0.9788936757652523 |
| NLL | 2.2309604417231155 | 2.22906777438977 |
| PRICE 第 0 类预测数 | 66/85 | 66/85 |
| ACT 选择第 0 类 | 85/85 | 85/85 |

PRICE 答案变化、ACT 选择变化、正确增益与正确损失均为 0。保存输出的只读诊断显示 ACT 概率全部为 [1,0]，而其 logits 各有 85 种字节模式，说明是当前 raw 概率路径的饱和，不能直接归因于恒定 logits。PRICE confidence、margin 略降、entropy 略升，符合概率变平但决策未变。

这 85 行只有 67 个 sample/anchor，18 次跨 horizon 复用；300 秒窗口有大量重叠，900 秒窗口两两均重叠，因此不能给出 85 个独立市场试验的置信区间。完整 state digest 均不同，也不能把共同 anchor 当作完全相同的 encoder 输入。

[本轮完整前向与固定 consumer 原件](https://github.com/TrillionniumFoundation/heptatrader/tree/6c4a3186f053bb186606af329a81e1186393a861/docs/research/wsp_checkpoint_20261231_bd719)

### PRICE480 与完整 consumer 的边界

源码独审确认 PRICE480 是 512 条历史 PRICE 诊断行扣去 32 条训练行，不是输出维度。实际为七个 bp 分箱，边界 −10/−3/−1/1/3/10；百分比标签乘 100 的转换正确。固定 child 仅训练 300 秒，900 秒须单列。默认 encode 与声明的 RAW 路径一致，目前没有 RAW/compact 混用的证据。

### 训练阶段固定 consumer：实际后处理结果

唯一保存输出后处理已在 Pocket4 成功完成，真实外层 exit 0，用时 1.464227924 秒；独立复核通过。实际为 170 次 PRICE apply、1 次原 ACT 函数（85 个 F64 softmax 向量）、170 个保存 ACT logit 解码，没有新 forward、checkpoint tensor 读取、拟合、阈值选择或候选。原 170 次前向及 raw 结果不变。

| PRICE 口径 | 命中/85 | Brier | NLL |
| --- | ---: | ---: | ---: |
| parent 原始 consumer | 5 | 0.979736342835063 | 2.2309604417231155 |
| child raw 诊断 | 5 | 0.9788936757652523 | 2.22906777438977 |
| child 原训练固定 consumer | 16 | 0.7990015836492066 | 1.6811636793946296 |
| parent 训练阶段独立固定比较器 | 16 | 0.7989988058030377 | 1.6811566168935856 |

两个匹配后的 PRICE 口径均选择第 3 类 85 次。child 减 parent 比较器的 Brier 为 +0.0000027778461688339066，child 略差；300 秒组为 +0.0000023678851897143907，900 秒组为 +0.000004110219350972333。raw 概率上的微小优势没有成为同口径 consumer 优势。相对 raw parent 的明显改善主要来自训练阶段已经固定的后处理，不能归功于 child 权重。

PRICE 固定映射是 q=prior+w·(normalized_raw−training_mean)，再处理浮点求和。child 的 w=0.0397510467570488，parent 比较器为 0.03952107136251513；二者原训练信息预算匹配。这个比较器并非 parent artifact 自有的新配置，报告明确分开四种口径。

ACT 的原温度 2688.9150390625 把 child 的 p(ACT) 映射到 0.7164117593535124–0.7390923990406263，全部低于原 5/6 建议阈值，所以 85 次均为 ESCALATE_RESEARCH_ONLY，OOD 拒绝为 0。概率 argmax 仍是 ACT，但研究建议不是 argmax。其 80 个标签匹配等于 always-ESCALATE 基线，不能作为新增模型能力；自然分布正确率校准仍为 false。parent 自有 ACT profile 未确认，保持 UNKNOWN，未套用 child 温度。

这些仍是原 85 行保存输出，无新独立样本；重叠、67 个 anchor 及 18 次跨 horizon 复用的限制保持。质量采用与模型采用均为 false。后续工作须评价“权重→raw→原固定 consumer→真实价值”，并在新冻结数据上检验，不在这 85 行重新拟合。

真实费用、成交滑点、容量和仓位尚未识别，PnL 与全局 NDU 收益仍未知；没有把费用假定为零。公开证据见 [heptatrader PR #548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)，私有逐行输出保存在 Library。

正常 Colab 公共 ML CPU 路线现已实际完成本轮合成 HMM；它没有上传 Pocket4 base 或私有市场材料。私有 checkpoint 的正式云合同仍须适配 643 MB 输入，Kaggle 私有 owner/版本绑定仍待闭合。


### 固定消费层的可达集合与已有回滚资格

[容量与已有资格整合](pocket4/CAPACITY_AND_EXISTING_QUALIFICATION_ZH.md)对应 HeptaTrader 新提交 b939d5139a3b5c8c34b765a19d71f6abc019b6ba，完整目录 195 文件。固定 child 与独立 parent 比较器均排除类别 0、1、4、5、6 成为 PRICE argmax；保持原先验/中心化统计，即使将混合权重放宽至原 cap 仍被排除。child cap=0.09029649466914888，五类的必要权重下界均超过它。类别 2/3 只是未被排除；Brier、校准和 NDU 不在此 argmax 结论范围内。

Agent inspect 原型已经完成一次参数/接口执行，21 次合法调用、8 次非法输入拒绝，源审与实际独审通过，新增模型、consumer、拟合和85行读取均为0。这个结果可以提前停止特定无效权重搜索，但不自动授权改先验、cap或消费层，也不把强收缩本身判为质量缺陷。

实际模型使用跨选项共享 scorer，原32行 A7/A10 的 merged 预算界有固定缓存与算术前提。补充核对相同身份 A14/A15 原件后，完整 encoder 数值一致性和真实因子/Adam 故障恢复已有有限资格：146 次历史完整前向、72 对 logits 字一致；20 次合成更新加8次参考更新。它们没有在本轮重放，也不证明新目标训练、未暴露数据质量或生产准入。后续不再把这两项已有资格列成“从未执行”的 blocker。

## 真实 HCSN 实验

### 冻结对象、目标和预算

原始 checkpoint 为 2,842,143 字节。执行前后检查原始输入、checkpoint 和 33 个原始源码文件；本轮实验源码另外在 `SOURCE_FREEZE.json` 固定，事后机制诊断在 `POSTHOC_SOURCE_FREEZE.json` 固定。结果保留原始 JSON，未用表格摘要替代。

只允许修改 `speech.decoder.2.weight` 与 `speech.decoder.2.bias`，共 266,240 个可编辑标量；encoder、图像分支和所有其他参数固定。前缀输出是 64 维特征，末层含 tanh。每个 split 含 64 个图像样本与 64 个语音样本，语音误差按各样本有效长度归一。

共同有限律为 128 个等权原子：图像 `Y=-0.25-MSE`，语音 `Y=-0.25-0.5*MSE`。本轮标量目标为

\[
F(Y)=\mathbb E[Y]-0.1\bigl(\sqrt{1+\mathrm{Var}(Y)}-1\bigr),
\qquad 1.02U+0.005\log\cosh U=F.
\]

这固定的是声明的重建有限律及其单调价值变换，不是完整动态递归 NDU 的端到端实现。改变状态或策略会改变 law，不能继续沿用这个固定有限律。

预算始终相对同一个 parent 的联合 W+b 范数 37.028942148。两档半径为约 0.37028942148、3.7028942148；不把每次更新后的 parent 重新当成免费基点。

### 实际对照

直接编辑对 inverse-tanh target 解带 ridge 的球约束二次代理。45 个有效长度 mask 组共享一个 Lagrange multiplier，由 72 次标量二分求解；bias 纳入相同 ridge。匹配范数随机编辑使用冻结 seed。Adam 分别优化同一代理与真实共同 F，每臂 64 个投影步骤；两预算共 256 次 backward，encoder backward 为零。

| 方法 | 预算 | Validation MSE | Test MSE |
| --- | ---: | ---: | ---: |
| 原 checkpoint | 0 | 0.000897347193 | 0.000752214748 |
| 静音输出 | 控制 | **0.000306504550** | **0.000162656508** |
| 直接 ridge | 1% | 0.000634063161 | 0.000485252787 |
| 仅 bias ridge | 1% | 0.000653811813 | 0.000505161785 |
| 匹配范数随机 | 1% | 0.000898188016 | 0.000753019930 |
| Adam，代理 | 1% | 0.000789842664 | 0.000644265414 |
| Adam，共同 F | 1% | 0.000779321590 | 0.000633604752 |
| 直接 ridge | 10% | 0.000393075986 | 0.000249070494 |
| 仅 bias ridge | 10% | 0.000393643285 | 0.000249560557 |
| 匹配范数随机 | 10% | 0.000965895618 | 0.000819411210 |
| Adam，代理 | 10% | 0.000391727927 | 0.000246844680 |
| Adam，共同 F | 10% | 0.000386073529 | 0.000241358580 |

![实际 checkpoint 消融](actual/HCSN_Decoder_Ablation_20261231.png)

8/10 候选通过相对 parent 的开发集非退化门，0/10 通过静音基线门。直接编辑在 1% 预算下优于本轮两个 64 步 Adam；10% 预算下 Adam(F) 略好。它不是直接编辑普遍优于训练的证据。本轮没有把有限步、单设置 Adam 称为最强传统训练，也没有做到多 seed 或严格同 wall-time 搜索。

执行为 Python 3.12.3、Torch 2.9.1+cpu、单 CPU 线程、FP64。实验主体 3.4013 秒不含安装、导入、研究或工具等待。直接编辑计算含 Gram/eigh 分解约 0.074 秒；Adam 时间依臂约 0.31–1.10 秒，其中首个 optimizer 的初始化会影响比较。没有用这组时间声称整体 Agent 成本更低。

每个候选检查 8 个 TRAIN 样本的真实完整模型重放，缓存末层与完整前向最大误差为 `1.1796119636642288e-16`。所有 tensor bytes 恢复，parent 输出精确恢复；原始 checkpoint 未覆盖。其余固定数据上的候选评分使用已声明不变前缀的缓存；没有把 8 个重放样本写成全量生产 crash-recovery。

### 为何必须暂停扩大同类末层训练

事后只读诊断没有新候选、没有拟合或训练，重放原指标最大误差为零。10% direct 的 test MSE 为 0.000249070494；把样本特征循环错配后为 0.000249057655；用 TRAIN 均值特征替代后为 0.000247439380。输入置换没有造成任务退化。bias-only 的测试误差为 0.000249560557，几乎解释 direct 的全部改善。

TRAIN 静音 MSE 约 0.00492971，test 约 0.000162657，平均能量相差约 30.3 倍。测试特征的中心化 RMS 约 0.0004733，远小于未中心化 RMS 约 0.05759。现有误差结构与近常量输出修正相容，但尚不能唯一判定是 representation、目标弱化、分布差异还是输出 bias。下一步必须使用任务有效指标和合法状态干预，而不是继续追求更低同一代理损失。

所有候选实测点落入局部曲率检查区间，但整预算球的统一 slab 界失败：test 的 1%/10% 包络约为 0.4874/4.1584，大于 `0.5*log(2)`。因此二次代理的唯一最优解不能升级成全预算球上真实 NDU 的全局最优解。

全部旧 split 已在历史研究中暴露，本轮按开发资料使用。未见确认、自然任务语义、统计独立性与交易成本均没有由这些数字补足。

## Posterior字段：可达性、数值和质量

旧24维读出固定、只增加12个非负posterior residual的预算4家族，沿用原354条与μ。精确Farkas审核给出必要成本下界至少788.980226/787.700004，严格排除该预算家族。它不排除全部权重编辑。[可达性证据](positive_belief_residual/)

联合修改旧读出与非负q后，两份2×48 F32字段通过354/354条，成本.566591020556/.564267493778；最低可行成本下界.551429860698/.549492962525，相对最优成本差至多2.750%/2.689%。这是原合同的成本界，不是NDU全局最优或新数据通过。[实际字段](positive_belief_residual/joint_positive_v1/recovery_v1/)，[成本界](joint_cost_optimality/)

### 六个场景的完整1536条结果

每族128个独立镜像seed对、256条。独立统计单位是镜像对。原门要求两个静态族至少+5个百分点、四个动态族最多退化2个百分点；保留全部原门。

| 场景 | H parent | H联合字段 | E parent | E联合字段 | 解析last控制 |
| --- | ---: | ---: | ---: | ---: | ---: |
| static | 200 | 236 | 200 | 236 | 154 |
| markov | 216 | 220 | 216 | 220 | 212 |
| forced | 244 | 242 | 244 | 244 | 208 |
| long static | 184 | 230 | 184 | 232 | 160 |
| high hazard | 186 | 180 | 188 | 180 | 202 |
| double switch | 246 | 250 | 246 | 252 | 212 |

表中均为正确数/256。联合字段12门通过10门，high-hazard两门失败。解析控制是另一项事后诊断，12门仅4门通过，没有原354行/L1预算准入，未采用。

原主阶段、v2、v3均失败并保留。另立120秒保存数据审核v4后，完整q误差上界为2.286035893523952e−15，ideal-q歧义0；全局保守读出界为2.1655847927797853e−12，不能把q界当成读出界。v4新增科学11.515秒、Core/model/fit/cold均0；含原失败的四阶段总科学耗时369.0337秒。旧360秒合同保持CLOSED_FAILED。

v4真实外层exit0仍在，完整原包在临时目录缺失后尚未恢复。现已恢复完整1536行、原结果、字段和源码，新的v5随后完成独立数值验证，其严格封装仍失败，真实结果和保全范围见本节后半。旧审核的观察结果不能替代新输入消费所需的完整证据。[保存面板与27方法审核](fresh_validation_resume_v2/)，[原字恢复](RECOVERY_AND_MATH_APPEND.v1.json)

### 六个F32字为何能修复局部问题

初始均匀的对称二元HMM，若p>1/2、h∈[0,1/2]且p+h>1，最后观测是唯一终端MAP动作。预测概率落在[h,1−h]，Bayes更新给出严格符号；p=4/5,h=1/4时，反向动作的条件正确率损失至少1/7。

已有q-bank中的(.9,.3)分量满足条件。设置W[0,46]=−.5、W[0,47]=+.5、W[1,46]=+.5、W[1,47]=−.5，其余为0，使score等于该分量的正负joint posterior之差。四个非零系数加上清除parent第0列两字，实际改变六个F32字；宿主stage/restore每次复制完整384字节。

实际3076次C.score全部返回，6152个row-dot等价工作；两个target的parent字节、地址和探针输出恢复。无新Core、完整forward、拟合、梯度或native调用。high-hazard从180到202的改善与其他族退化全部保留。独立算术补充将同一1536行的正margin迁移到声明的ideal q，保守下界仍大于5.3964e−7。

它说明当前表示可表达这一局部动作，没有证明q等于真实环境posterior，也没有修改内部First-Passage/Reset或验证Continuation Q。[原控制源码与协议](recovered_original_artifacts/high_hazard_readout/)

### high-hazard 修复方向的原预算解析筛选

下一步先固定现有合格的2×48字段，只允许最后一对联合后验列作中心对称改变。令其F32半字为x、有效系数a=2x≥a0，其他参数不动。每条原保守数值保护可写成g_i a≥b_i，原RMS加权L1预算是C_fixed+r a≤4。若从相同原输入验证a0全部合格，则连续可行集恰为

$
[a_0,a_0+\delta_{\max}],\quad
\delta_{\max}=\min\left\{
\frac{4-C_{\mathrm{fixed}}-ra_0}{r},
a_{\max}-a_0,
\min_{i:g_i<0}\frac{g_i a_0-b_i}{-g_i}
\right\}.
$

g_i=s_i(q_plus−q_minus)−Γ(q_plus+q_minus)，Γ=99/(2^53−99)；常数项保留原两点积误差包络与次正规容差，不能假设posterior和在浮点下恰好等于1。r>0时增加a严格消耗预算。存在正实数余量仍不保证下一个F32半字可行，必须用确切相邻字间隔比较。

新Fraction参考helper已通过独立源审，并实际完成唯一一次34个合成边界用例（IEEE解码、次正规/极值、向内端点及实数非空但F32空集），外部exit0；保存输出独审通过，未重跑。原七份训练输入已从Library v8既有完整包核SHA找回。[参考、原件与独审](high_hazard_ray_interval_v1/reference_and_unit_v1/DELIVERY_MANIFEST.json)、[余量等价证明](high_hazard_ray_interval_v1/START_SLACK_EQUIVALENCE_ZH.md)。

真实两组354条原约束的唯一分析现已完成：ROG原job 1a2cfada3ab-17916-365 exit0，含终态fsync为0.340385秒，子进程已回收。两个既有a0均通过；最大合法F32有效系数为HCSN 0.016018239781260、EWMA 0.021257657557725，分别可比原值增加3.4270%与0.51347%。上限由原保护行14和行1决定，而非总预算4。实际读取384训练行、构造708有理约束；新候选、模型/head、1536面板及native调用仍为0。该阶段之后已各取一个固定端点完成原guard、全部12质量门和逐字恢复，见顶部实际结果。该区间不等于high-hazard质量通过，已暴露面板仍不能充当新终验。独立保存结果审查已通过61成员、708行方程与末端/紧邻F32边界核对；该审查没有重跑原特征乘积或模型。[完整实际分析与61成员原包](high_hazard_ray_rog_v2/ACTUAL_ANALYSIS_ZH.md)

### 强基线与状态消融

完整已存结果的独立复核还保留了10个无特权基线。逐族事后取最好的基线，static为majority 253/256、long static为majority 254/256、high hazard为last 202/256；联合字段分别为236、230/232、180。逐族取最大值是描述性比较，不能作为知道真实族标签的可部署选择器；known-process Bayes单独列为有特权参考。

五种终端缓存消融进一步提示读出与状态的混合问题。例如HCSN在static上erase_both从236提高到246，但high hazard从180降至166；reset_belief在static为178、double switch为172；两者都擦除后每族128/256来自256个零分数的平局规则。这些操作只改终端缓存，不能当成从序列开头重跑First-Passage/Reset的因果实验。[全部基线、12门和5项消融](saved_numeric_audit_v5_review/REVIEW_ZH.md)

### v5：数值结果已保全，严格执行仍失败

恢复后执行了一次新的完整保存数据审核。真实外部和叶子均exit 1，叶子已回收，109.157745688秒科学阶段在120秒预算内。原验证函数在失败前已完成1536条参考历史、122880次事件、1474560次假设更新、1536次seed重建、6次bootstrap和24576次读出包围；768个逐对、6个逐族持久化计数齐全。

已保存原报告的精确有理数q最大误差经独立BigInt比较满足原阈值；两字段的ideal-q动作歧义及浮点/精确q动作变化均0。报告记录最大读出包围为7.805105014948466e−15；逐对原字现已恢复并接受独审；保全报告未单独给出精确读出最大值，不补造字段。这与原v4的全局保守包围2.1655847927797853e−12是不同记录。

严格封装失败于4次已拒绝的未绑定任务文件读取尝试；历史未存路径，四条路径均UNKNOWN。不可变输入写尝试0。不存在pyc的导入是可能机制，不是已观察到的历史原因。NUMERIC_COMPLETION与ACTUAL_EXECUTION保持failed、counts_finalized=false；先前独立审查接受窄范围已存数值结果；完整归档恢复后的补充独审已另行确认所有逐对/逐族原字和数值摘要。严格v5失败仍保留，补充独审本身不放行原生shadow或候选。

此次29份关键原文已完整读回并保全；6,018,759字节完整ZIP已恢复并并入Library第4版；1647成员CRC通过，逐成员与本地原字核对通过，768/6份记录恢复。完整ZIP仍未作为Git blob上传。新的[完整归档独立复核](saved_numeric_audit_v5_archive_review/FULL_ARCHIVE_INDEPENDENT_REVIEW.v1.json)已核对1552份运行清单成员、92份绑定输入、全部768对与6族、精确q/readout累计界及最终摘要；通过的是新来源前提，原strict协议仍失败。包含此前失败阶段的总观测科学成本为478.191489684秒；Core区间仍[252230,252426]，本次没有重跑模型/Core/cold或训练。[真实执行原文](saved_numeric_audit_v5_execution/)，[独立数值与失败分层复核](saved_numeric_audit_v5_review/)

## 从局部算子到全局目标：新推导

### 表示、表达能力和优化必须分别定位

对真实二元任务，令完整许可历史为H、当前表示为Z=φ(H)、D为两动作条件收益差。完整历史与表示Bayes oracle之间的不可避免差为

\[
g=\tfrac12\{\mathbb E|D|-\mathbb E|\mathbb E[D\mid Z]|\}
=\mathbb E\min\{\mathbb E[D_+\mid Z],\mathbb E[D_-\mid Z]\}.
\]

若同一Z内有正概率的相反最优动作，g>0；任何只读取Z的头，包括梯度训练后的头，都不能消除这一差。两个零概率连续样本、相近向量或单纯不可逆encoder不足以证明g>0。

在指定的单步二值收益、共同成本和固定profile下，\(g\le\Delta F\le1.05g\)，\((40/41)g\le\Delta U\le(210/203)g\)。这不是实际encoder已经存在该缺陷的测量。[完整证明](new_math_supplements/REPRESENTATION_ALIAS_NDU_GAP_ZH.md)，[独立审查](new_math_supplements/SHADOW_INDEPENDENT_ALIAS_REVIEW.v1.json)。

当前联合字段使总体正确数增加82/1536、86/1536。原shadow目标使用128个pair-index原子，每原子平均12行；不是把所有行当成独立收益原子。由原子范围和方差上界，可证明aggregate F改善下界分别超过.0415820、.0441861；这仍不解除high-hazard两项失败。总体目标与分族鲁棒性是两个同时保留的要求。[推导](new_math_supplements/AGGREGATE_NDU_VS_FAMILY_GATES_ZH.md)

### Continuation Q：需要真实算子的全域误差

在固定真实belief/transition、充分状态、不变闭域、\(\beta M\le1\)、\(\rho>\lambda\ge0\)且\(\Delta>0\)等正文条件下，一步NDU算子有共同收缩因子

\[
\kappa=[1+\Delta(\rho-\lambda)]^{-1}<1.
\]

若真实全域残差不超过ε，真实动作greedy误差不超过η，则

\[
\|V-V^*\|_\infty\le\epsilon/(1-\kappa),\qquad
\|V^*-V^\pi\|_\infty\le(2\kappa\epsilon+\eta)/(1-\kappa).
\]

后一个直接策略界避免了较松推导中的平方分母。head、posterior、矩与逆函数的误差须先转换为同一Q值单位；有限缓存残差不能自行代表全域。修改状态、Reset或成本时，原算子证明和缓存是否仍有效必须重新判定。

更关键的是：稿件给出一个满足局部单调与收缩的精确两层反例，其中递归NDU与一次性终值law目标对随机策略和确定策略的偏好反转。当前系统必须先声明采用哪个目标。该反例不是对仓内目标等同于例中G的断言。[完整证明及反例](new_math_supplements/CONTINUATION_Q_NDU_GLOBAL_ACCEPTANCE_ZH.md)

### 全局NDU的两个辅助标量

固定初始法则、信息和同一可行策略集合Π，真实策略终值\(Y_\pi\in[-M,0]\)。对

\[
F(\pi)=\mathbb EY_\pi-\beta\Delta\{\sqrt{1+\operatorname{Var}(Y_\pi)/\Delta}-1\},
\]

存在精确表示

\[
F(\pi)=\max_{a,b}
\left[
\mathbb E_\pi\{Y_\pi-\frac{\beta}{2a}(Y_\pi-b)^2\}
-\frac{\beta\Delta}{2}(a+a^{-1}-2)
\right],
\]

其中\(1\le a\le\sqrt{1+M^2/(4\Delta)}\)、\(-M\le b\le0\)。β>0时最优\(b=\mathbb EY_\pi\)、\(a=\sqrt{1+\operatorname{Var}(Y_\pi)/\Delta}\)。

两个sup可交换；固定(a,b)后内层变成普通期望终端效用规划。a,b整次规划保持固定，常数项只扣一次。真实转移、First-Passage、Reset、动作成本和累计收益信息必须保留。

外层覆盖半径为δa、δb，内层实际可行策略差为εDP，所有候选同时满足估值误差εeval时，

\[
F^*-F(\pi_{\rm selected})
\le(\beta M^2/2)\delta_a+\beta M\delta_b+\epsilon_{\rm DP}+2\epsilon_{\rm eval}.
\]

统一模型/状态近似差ηstate增加2ηstate，实际可行权重编译损失增加εcompile。这些界要由实际系统给出；无约束DP解不能冒充原F32/L1预算头族的最优权重。该路线已经完成解析审阅，真实checkpoint规划与编译尚未执行。[完整证明](global_ndu_planning_v1/GLOBAL_NDU_AUXILIARY_DP_INDEPENDENT_REVIEW_ZH.md)

本轮在上述已有表示上进一步得到精确恒等式
\[
F_\pi-\Psi_\pi(a,b)=\frac{\beta}{2a}\{(b-m_\pi)^2+\Delta(a-a_\pi)^2\}.
\]
因此同一可行集合、a≥1及共同网格覆盖下，网格项可改用\(\beta(\Delta\delta_a^2+\delta_b^2)/2\)，再加原内层误差及\(2\epsilon_{\rm eval}\)。固定参数下二维网格点数的误差依赖为\(O(\epsilon^{-1})\)。这只改进辅助网格，不消除共享神经权重的内层求解难度；\((\lambda,\eta)\)与\((a,b)\)是同一表示的换元。[精确证明](global_ndu_planning_v1/NDU_AUXILIARY_SECOND_ORDER_GRID_BOUND_ZH.md)、[独立数学审查](global_ndu_planning_v1/NDU_AUXILIARY_SECOND_ORDER_GRID_INDEPENDENT_REVIEW.json)。

未知regime的三步精确例已完成256个确定策略枚举，分类minimax regret为516/13375；两个冲突历史各以43/107概率选末次。新增推导进一步证明：在同一指定二值收益下，F、U与0–1 regret的最优混合不同，\(0<t_F<t_U<t_{01}=86/107\)。共同单调变换保留固定law内的排序，却不保留跨law、相对不同oracle的minimax regret权重。[原N=3材料](recovered_original_artifacts/unknown_regime_three_step/)，[新价值目标证明](global_ndu_planning_v1/N3_VALUE_MINIMAX_REGRET_MIXTURE_ORDER_ZH.md)

### 可直接检查的状态和接受条件

对有限隐藏状态X与加性累计收益R，如果真实转移/观测/收益增量核在给定X和动作后不依赖旧R，可以定义联合矩\(p_i=P(X=i\mid H)\)、\(s_i=\mathbb E[R1_{\{X=i\}}\mid H]\)、\(t_i=\mathbb E[R^21_{\{X=i\}}\mid H]\)。由核的0、1、2阶矩K0/K1/K2，未归一化更新恰为

\[
\widetilde p=pK_0,\quad
\widetilde s=sK_0+pK_1,\quad
\widetilde t=tK_0+2sK_1+pK_2,
\]

再除同一观测概率q。固定(a,b)后，终端二次效用在这组矩上精确闭合。若动作/停止许可也只依赖(p,s)、公开状态及时间，值函数还能分解为\(-\beta\sum_i t_i/(2a)+W(p,s)\)，固定(a,b)的最优动作只需(p,s)；外层选择(a,b)和完整值仍需初始二阶矩。这给出由真实核直接构造的块三角参数结构。

反例表明：两个历史即使隐藏状态边际、累计收益边际、均值和方差都相同，仍可能因收益与隐藏状态的相关性不同而需要相反动作。因而单补一个全局均值/方差槽并不充分。这个定理针对满足局部许可的反馈策略；固定神经网络预算等跨状态约束要另验，实际HCSN的状态身份尚未确认。[状态推导](global_ndu_planning_v1/GLOBAL_NDU_MOMENT_STATE_ZH.md)

对旧策略的真实均值m0、方差v0，令\(A_0=\sqrt{1+v_0/\Delta}\)。任意a>0、b的锚定缺口有精确公式

\[
\tau=F(\pi_0)-\Psi(\pi_0;a,b)
=\frac{\beta}{2a}\{\Delta(a-A_0)^2+(m_0-b)^2\}.
\]

因此真实候选满足

\[
F(\pi_1)-F(\pi_0)\ge
\Psi(\pi_1;a,b)-\Psi(\pi_0;a,b)-\tau.
\]

精确旧锚点使τ=0；矩区间可给出τ上界。必须读取实际新策略诱导的收益law，双方估值和编译误差另扣。这支持无梯度单调改进，但反复通过不等于全局最优，分族质量门仍有效。[完整接受条件与停滞反例](global_ndu_planning_v1/anchored_acceptance/ANCHORED_UTILITY_ACCEPTANCE_AND_ROLLBACK_ZH.md)

另一个编译界使用同一真实过程中的首次动作分歧概率d。参考分数margin为γ_t、全域编译分数误差为δ_t时，\(d\le\min\{1,\sum_tP_\pi(\gamma_t\le2\delta_t)\}\)。当双方真实收益均在[−M,0]，

\[
|\Delta F|\le(M+\beta M^2/2)d,\qquad
|\Delta\Psi|\le(M+\beta M^2/(2a))d.
\]

它把权重写入后的动作误差接到全局目标误差上；有限缓存的零分歧不足以证明真实过程d=0。[编译误差推导](global_ndu_planning_v1/GLOBAL_NDU_COMPILATION_TRANSFER_ZH.md)

在动作许可仅依赖时间和有限公开状态、且允许按观测分支拼接策略树的更强条件下，\(W(p,s)\)还可精确写成有限个\(p\alpha+s\gamma\)的最大值。终端系数和后向系数备份均已给出，形成无需梯度的参数银行构造；朴素策略树数可能随时域爆炸，现有固定头是否装得下仍要验证。单次量化选树的误差可由系数和矩误差控制，不能套成逐步重选策略的完整误差界。[系数推导与独审](global_ndu_planning_v1/max_affine/MOMENT_MAX_AFFINE_INDEPENDENT_REVIEW_ZH.md)

### 1. (d,f)策略矩库：取消辅助参数网格，保留完整策略成本

对固定真实有限模型、有限时域/动作/观测和完整合法策略树π，定义：

- dπ(z)=E[Gπ|Z=z]；
- fπ(z)=E[Gπ²|Z=z]。

Gπ为从现在起的未来收益，含终端奖励。矩核K0/K1/K2必须来自同一转移、观测和本步增量的联合测度。选择动作并在每个观测o后接合法树j_o时：

d'=Σo(K1ᵒ1+K0ᵒd_j)，
f'=Σo(K2ᵒ1+2K1ᵒd_j+K0ᵒf_j)。

交叉项K1*d保留增量与新状态的关联，不能用两个边际均值乘积替代。递推不含辅助参数θ、β或Δ，因此可以先构造共同系数来源，免除外层θ网格近似。零概率分支直接用非归一化零贡献，无须除零。

给定联合矩p=P(Z)、s=E[R1_Z]、t=E[R²1_Z]，τ=t1：

mπ=s1+p dπ，
qπ=τ+2s dπ+p fπ，
vπ=qπ-mπ²，
Fπ=mπ-βΔ(√(1+vπ/Δ)-1)。

完整有限库中比较Fπ得到此固定law/策略类的最优值，无梯度训练。若h严格递增，最大化绝对h⁻¹(F)与F同序；跨law的regret尺度不能因此混同。

随机反馈的内部随机数可预抽成合法纯树混合；总方差=组内平均方差+均值间方差，平方根凹性给F(mix)≤ΣwF_i≤maxF_i。因此单一固定law下有纯树最优；未知law下minimax-regret是不同量词问题，随机化仍可能有用。

这条路线消除网格误差，没有消除组合复杂度。完整树库可能随观察树指数增长；每树需2n个矩系数及结构指针。原2×48字段、F32/L1预算、共享网络和实际许可未必容纳理论最优树。固定θ下可删除的平面，也不能自动从全θ的F库删除。

来源：[矩库全文](global_ndu_planning_v1/moment_bank/THETA_INDEPENDENT_POLICY_MOMENT_BANK_ZH.md)、[root数学独审](global_ndu_planning_v1/POLICY_MOMENT_AND_RELU_ROOT_REVIEW.json)。

### 2. 状态充分性：根读出与在线过滤不能混同

矩库对固定初始根问题只用(p,s,τ)，不必每次输入完整t向量；但观测条件更新含tK0ᵒ1，通常不能仅由τ恢复。因此不能把“固定θ内层动作省去共同项t”推广为“任意时刻局部重优化都不需二阶信息”。

已审反例保持p=1、s=-2和相同未来核：A中R=-2确定，t=4；B中R=-1/-3等概率，t=5。β=1/10、Δ=1，动作0增量0；动作1独立增量1/100±1/2。所有终值在[-4,0]，动作1相对0的目标差分别为：

A：(11-5√5)/100<0；
B：(5√2-7)/50>0。

故统一动作函数若只能读相同(p,s)，不能对两个当前law都最优。这不证明交易累计收益不可见；若R精确可见，s=Rp、t=R²p，二阶信息可冗余。实际checkpoint必须先核真实输入语义。

### 3. ReLU直接编译与仿射头下界

已知有限库W(x)=max_j(a_jᵀx+b_j)，利用σ(z)=max(z,0)：

max(u,v)=σ(u-v)+σ(v)-σ(-v)。

把叶子补成2的幂，补已有平面副本，再作二叉比较树，可在实数算术下直接编译权重。N'为补齐数时，比较部分3(N'-1)个ReLU、最多ceil(log2N)层非线性，结构权重只需0、±1；没有训练。按首动作分组可生成分通道Q，但连续值网络不自动输出离散策略树指针，实际执行/平局规则须另验。

F32减法、加法仍会舍入。若初始平面误差e0，每层比较块误差e_l，max的1-Lipschitz性给最终误差≤e0+Σe_l。简单结构系数不等于零误差，更不保证能塞入原固定形状。

对实际固定head输入，若三个可行点满足x0=(x1+x2)/2，定义δ=(W(x1)+W(x2))/2-W(x0)>0，则任何仿射L都满足max_i|W(x_i)-L(x_i)|≥δ/2。区间证书可用(下界W1+下界W2)/2-上界W0建立δ下界。这个限制与梯度、解析求解或Agent改权重无关；只要函数类不变就无法突破。

它是值逼近下界，不能直接当动作错误或有限面板准确率下界。三点必须在真实可行输入域，中点关系必须针对实际head输入；上游非线性或编辑后表示变化会改变前提。状态alias更早：信息已经丢失时，加非线性读出也不能恢复。本文没有实测checkpoint碰撞、三点曲率或F32编译误差。

来源：[ReLU与仿射下界全文](global_ndu_planning_v1/relu_compilation/ANALYTIC_RELU_COMPILATION_AND_AFFINE_HEAD_GAP_ZH.md)。


## 从实际 48 维电路到无梯度全局规划

### 已定位的实际结构

旧 24 维由四个快/慢边界或 ready 差及 20 个三次单项式组成；新增 24 维是 12 个 regime 假设的后验质量乘条件正/负通道。现有系统已经含 regime×sign Belief。内层 call/put/hit 先融合成稳态读出，随后进入外层 2×48 head；这些命名尚未建立真实金融价值语义。

两行权重已中心化，公共模式本来为零；消去它不会免费提高能力。C.score 做两次 F64 行点积后取差，不能把先减权重再点积视为逐 bit 相同。主头对某些纯后验质量方向不可见；需要检查实际可达状态与动作价值。[实际电路](actual_48_feature_circuit_map_v1/)、[交叉审查](actual_48_feature_circuit_map_review_v1/)、[头几何](new_math_supplements/head_common_mode_geometry_v1/)。

### 两次实际矩库验证

固定 HMM：h=1/8、观测正确率4/5、继续费用1/100、期限3、四个初始联合收益/隐藏状态 law。控制器知道 law 与联合矩，不知道隐藏实现值。完整确定性树数依次2、6、38、1446。

| 项目 | V8 实际实验 | 正常 Colab Python 复现 |
| --- | --- | --- |
| F32 bank | 69,408 字节内存消费 | 69,408 字节文件消费 |
| 双矩 head / 行点积 | 5,784 / 11,568 | 5,784 / 11,568 |
| 参考节点 / 终端路径 | 174,956 / 131,940 | 174,956 / 131,940 |
| 精确一二阶矩相等检查 | 11,568 通过 | 11,568 通过 |
| 四个实际所选树 | 213、193、213、213 | 213、193、213、213 |
| 真实 law 目标 regret | 四项均0 | 四项均0 |
| 时间边界 | V8协作式时钟记录 | 实际外层exit0，3.907269922秒 |
| 原模型/梯度训练/native | 均0 | 均0 |

两次 bank 的 SHA 均为 c65a91c5422ce5a301a1168fba1c6d5b5468cbf874a24b5dbf59a884302c01b8。Colab RSS 37,814,272 字节，单核、CPU60秒/AS256MiB、外层64秒+1秒终止预算保持。独审核完213成员ZIP、199项manifest、所有排序/舍入；实际文件消费1次、完整性读2次，共208,224字节。

[Colab实际结果](moment_bank_hmm_colab_actual_v1/)、[V8实际结果](moment_bank_v8_actual_v1/)。H=3中相反收益相关结构恰好选择同树；p-only不充分的H=0反例单列，不能混成一次实验。该结果不等于实际 checkpoint 的 BP 胜负。

### 全局目标、误差迁移和规模成本

对仓内 F=m−βΔ(√(1+Var/Δ)−1)，平方可积收益的全局迁移界为 |F(P)−F(Q)|≤√(1+β²Δ) W₂(P,Q)。它允许无界但二阶可积的收益；TV 小并不足以控制稀有大损失。候选接受需同时扣除两端估值/模型 law 误差，不能只证明解析式本身正确。[W2证明与独审](new_math_supplements/w2_global_ndu_v1/)。

First-Passage 截断必须区分真实任务终止和内部 Reset，保持相同信息、费用与合法停止策略。部署截断策略损失界为 η+Ω；按截断评分选择完整策略再部署，需要 η+2Ω。逐策略几乎必然终止不提供统一有限期限；Reset 每步发生也不保证任务结束。折扣界和 resolvent 均有明确离散时间前提。[修订证明与独审](new_math_supplements/first_passage_reset_v2/)。

固定 law 下 F 对 law 混合为凸，完整确定性树已覆盖合法随机反馈最优值；未知环境 max-min 可以受益于随机化，同时投资组合又需要联合协方差，不能用这个结论删除组合控制。[随机策略与组合输出](new_math_supplements/randomization_portfolio_v2/)。

完整枚举的规模代价必须计入：N₀=2、Nₜ₊₁=2+Nₜ²；H=4便有2,090,918棵树，对应六输入双矩F32库100,364,064字节（规模公式，尚未执行）。无梯度不等于低计算成本。实际扩展需经证明的状态压缩、支配剪枝或受控近似，并重新验证原权重预算与质量门。

### 连续时间 First-Passage 与有成本 Reset

连续时间截断已给出推导和 r2 独审。令实际折扣率为 ρ>0，运行收益绝对界 R、终值/合法强制停止支付界 G，C=R/ρ。相同路径在 T 前一致时，最佳统一剩余常数为

\[
B_{\rm ct}=\max\{C+G,2G\},\quad
W_2(P_\tau,P_T)\le e^{-\rho T}B_{\rm ct}\sqrt{P(\tau>T)}.
\]

连续剩余时间可趋于零，不能移用离散一步常数。结合 NDU 的 L=sqrt(1+β²Δ) 得全局 F 的误差预算。正折扣及统一有界费用下，q≤1 已给统一指数界；真实吸收尾部进一步收紧，不能替真实任务选择方便折扣。

更紧的二阶界保存 q_T、ℓ_T(ρ)、ℓ_T(2ρ) 三项。固定 killed A 时，ℓ_T(s)=μe^{TA}(sI−A)^{-1}k；负交叉系数须用相应下界。共同 Lyapunov 条件要求全部可达历史/continuation，内部 reset 进入真实生成元。

Reset 的额外支付另计。若聚合跳跃 A=M+B 满足 d⟨M⟩≤Vdt、|dB|≤Ddt，遗漏支付 L2 范数增加至多 e^{-ρT}sqrt(q_T)[sqrt(V/(2ρ))+D/ρ]。独审指出原 r1 的有界平均强度不覆盖同刻多次 reset：率 1/8 的 Poisson 批次每次支付 8，在 ρ=1 时均值 1、方差 4；不能当成单位强度的 simple 过程。r2 明确 simple 条件或聚合二阶界，并保留原失败与反例。

这些界没有确认真实 HeptaTrader 的停止、支付或 reset 强度；ρ=0 另需累计收益的二阶尾部。详见 [完整 r2 证明](new_math_supplements/continuous_first_passage_v2/r2/CONTINUOUS_TIME_FIRST_PASSAGE_NDU_BRIDGE_ZH.md)与[独审](new_math_supplements/continuous_first_passage_v2/r2/INDEPENDENT_REVIEW_ZH.md)。

### 条件矩参数的无梯度可行性修复

新增证明和独审已给出可执行的参数规则。对同一策略的有界剩余收益 G∈[-C,0]，条件矩必须满足 d²≤f≤-Cd。即便 d 和 f 分别正确舍入到 F32，也可能产生负方差：确定收益−1/10 的独立舍入给 f−d²=−9395241/2^54。固定序列化 d，将 f 投影到 [ceilF32(d²),-Cd]，并从同一 d 精确生成第二行的 2d，可无梯度恢复矩可行性。该投影固定 d 时逐坐标改变量最小；实际两行 L1 编辑量为 3||δd||1+||δf||1。

对 C=2^k、0≤k≤63，已推导包括次正规数的统一量化界，以及全局 F、固定策略库 regret 和候选接受下界。条件独立、真实状态矩和误差来源仍是必要前提；修好辅助矩并不自动改变被执行策略的真实收益。C=1、两个状态的HIA原生实现随后已实际完成101次调用与独审；一般C/形状仍是声明域内数学结果。[负域证明及独审](new_math_supplements/f32_moment_projection_v1/)

有符号收益扩展把 F 对均值的误差系数改为 1+βM。若 Call/Put 可同时组成仓位，必须保存交叉矩 E[G_cG_p|Z]；两个边际矩头不足。PSD 也不足以证明有界联合 law 可行。v2 明确条件于同一已实现信息、组合权重确定，并使用覆盖全部组合收益的界；保留 v1 的量词缺口。[有符号与联合矩 v2](new_math_supplements/signed_joint_moments_v2/SIGNED_RETURN_JOINT_MOMENT_NDU_ZH.md)、[独审](new_math_supplements/signed_joint_moments_v2/INDEPENDENT_REVIEW.json)

### 同策略矩的动力学一致性：不能只修可行域

矩域d²≤f≤-Cd只检查一组数可能具有某个有界law，不能证明这些数属于当前策略。固定有限充分状态、0≤γ<1，令P为继续概率的次随机矩阵，a_i=E[R|i]、b_i=E[R²|i]、S_ij=E[R 1_{continue,J=j}|i]。同一策略必须满足

$
d=a+\gamma Pd,\qquad f=b+2\gamma Sd+\gamma^2Pf.
$

交叉项S通常不能写成diag(a)P；奖励与下一状态相关时，这种替代会给出错误二阶矩。若||P||∞≤κ≤1、|R|≤B，近似头两项残差不超过e_d、e_f，则

$
\|\widehat d-d\|_\infty\le\frac{e_d}{1-\gamma\kappa},\quad
\|\widehat f-f\|_\infty\le
\frac{e_f+2\gamma B\kappa\,e_d/(1-\gamma\kappa)}
{1-\gamma^2\kappa}.
$

这些界要求同一已绑定law、策略和足够状态。全局读出先聚合原始矩，再计算NDU，不能平均逐状态NDU；已有累计收益时还需联合(p,s,t)。若头对参数仿射，满足范围条件的线性残差可由伪逆得到最小Euclidean修复；一般LoRA双线性因子不自动继承此解。[耦合矩v2](new_math_supplements/coupled_moment_residual_v2/COUPLED_BELLMAN_MOMENT_REPAIR_ZH.md)、[独审](new_math_supplements/fixed_policy_moment_dynamics_review_v2/COUPLED_MOMENT_DYNAMICS_V2_INDEPENDENT_REVIEW.json)。

### 价值估计修复与真实策略改善

固定完整初始联合law（隐状态、累计收益/费用、初始观测和必要历史）、信息/随机化核、环境与奖励费用law后，保持完整动作、资源和reset决策分布不变，则真实G的分布不变。未进入决策路径的价值头改得更自洽，可以减少估计误差，却不能使该固定策略真实NDU升高；若改头改变选择器，须评价新策略law。

Agent须先区分估计精度、矩可行性、分类Brier和策略收益，再判断参数是否影响目标。把独立头改成全零并不能通过真实动力学残差；固定策略真实矩也因线性块系统可逆而唯一。[固定策略不变性](new_math_supplements/fixed_policy_value_invariance_v1/FIXED_POLICY_VALUE_HEAD_INVARIANCE_ZH.md)。

C=1且parent共享项本来就是2d的有限F32域，保持d、仅把f夹到向上包围的平方区间，还具有完整矩阵实数L1最小性；证明利用相邻F32平方取整间隙，不扩展到不一致parent。原生101个上下文不全满足该前提。[最小L1证明](new_math_supplements/c1_minimum_l1_v1/C1_COHERENT_F32_MINIMUM_MATRIX_L1_ZH.md)、[独审](new_math_supplements/c1_minimum_l1_review_v1/C1_L1_INDEPENDENT_MATH_REVIEW.json)。

### NDU全局规划：抽签与同时组合有不同解法

对原始矩m=E[G]、q=E[G²]，

$
F(m,q)=m-\beta\Delta\left(\sqrt{1+(q-m^2)/\Delta}-1\right)
$

在q≥m²上为凸，β>0时严格凸。事前独立抽签、同初始信息和费用law的可行策略，其混合F不超过成员最高F。因此，有限时域、有限完整观测/动作历史且固定私有随机种子后仍合法的完整策略库，可在确定性完整历史策略上取最大。这不证明固定Markov小库已覆盖所有POMDP，也不适用于神经权重插值。

随机数相关计算费用若计入G，固定种子或按行为合并须保留该费用；连续收益反馈也算观测，不能沿用未满足的有限观测假设。[证明](new_math_supplements/global_ndu_policy_mixing_v1/GLOBAL_NDU_POLICY_MIXING_ZH.md)、[独审](new_math_supplements/global_ndu_policy_mixing_review_v1/INDEPENDENT_POLICY_MIXING_REVIEW.json)。

若实际控制是同路径的线性组合G_w=wᵀX，固定联合law给出均值μ与协方差Σ，则

$
F(w)=\mu^\top w+\beta\Delta-
\beta\sqrt\Delta\left\|\begin{pmatrix}\sqrt\Delta\\\Sigma^{1/2}w\end{pmatrix}\right\|_2
$

对w凹。紧凸域上最大值存在，域与路径无关凸费用有相应锥表示时可归约为SOCP。两个边际Call/Put矩头不够，还需联合交叉矩。Σ正定、无约束无额外费用时，设A=μᵀΣ⁻¹μ，A<β²Δ的有限解为Σ⁻¹μ/√(β²−A/Δ)；临界时上确界不取得，超临界或存在无风险非零均值方向时可能无界。仓位、杠杆和费用不能省略。[组合推导](new_math_supplements/global_ndu_portfolio_v1/GLOBAL_NDU_FIXED_LAW_PORTFOLIO_ZH.md)、[独审](new_math_supplements/global_ndu_portfolio_review_v1/INDEPENDENT_PORTFOLIO_REVIEW.json)。

上述w是实际收益映射中的组合权重，不等于任意神经参数。[误差迁移稿](new_math_supplements/global_ndu_portfolio_v2/GLOBAL_NDU_PORTFOLIO_ERROR_TRANSFER_ZH.md)给出PSD矩误差、数值求解差与可行F32组合实现误差的合并公式；[v2独审](new_math_supplements/global_ndu_portfolio_error_review_v2/INDEPENDENT_ERROR_TRANSFER_REVIEW.v2.json)已通过；保留v1费用取得性缺口及修正，真实最优差使用上确界，参数距离界另要求最优取得。没有新估计、矩阵求解、组合候选或Pocket收益结果。

### 固定消费者下Brier仍有独立可优化空间

已补全PRICE到ACT的解析扰动界：即使ACT参数不变，scorer3修改仍会经概率、top-gap和entropy输入改变ACT输出；`detach`只阻断梯度，不固定数值。新证明保留原parent预算中心、softmax公共平移不变性、实际嵌套F32误差和原ACT温度门，可用于检验某次编辑是否有足够能力影响最终动作。当前没有读取新cache或测量该界中的实际算子范数，故不据此宣布额外不可达性。[完整传播界](pocket4/PRICE_BRIER_ACT_PROPAGATION_BOUND_ZH.md)、[独立审查](pocket4/PRICE_BRIER_ACT_PROPAGATION_INDEPENDENT_REVIEW.json)。

固定q=a+wp的强收缩消费者，argmax不可达不意味着Brier不变。给定条件标签分布η，其理想最优q是η在可达集合上的Euclidean投影；固定样本与共享神经参数还会收紧集合。校准w很小可能反映训练相关性弱，不能直接定为缺陷。[Brier几何与目标区分](new_math_supplements/fixed_consumer_brier_v1/BRIER_GEOMETRY_AND_WSP_GOALS_ZH.md)、[独审](new_math_supplements/fixed_consumer_brier_review_v1/BRIER_INDEPENDENT_MATH_REVIEW.json)。

Pocket新增五臂direct/BP静态协议及scorer3-only路线：原F32基线残差锚定的logit ridge、原parent预算球、固定其余层、原嵌套F32实现与完整ACT重算。这是无梯度监督代理拟合，与Brier-BP使用相同最终评价，不声称训练目标或计算工作相同。r5后续实际已完成4次ridge与64步BP及8个非identity候选，训练Brier改善但命中/ACT均不变；未暴露成熟selection/final仍须获得。[六模块与下一比较](pocket4/SIX_MODULE_MAP_AND_NEXT_COMPARISON_ZH.md)。

## 最新文献与实际复现范围

本轮另核12月11日机器人策略修复与12月25日跨物种时钟WSP原文：前者禁止在提供日志上做优化，不能把本任务岭回归记为其完整复现；后者提示必须同时报告保护资格、回退和分组质量。相关经典均值—方差辅助控制与本项目NDU表示的关系、各方法的实际边界见[追加原始文献核查](WSP_ADDITIONAL_PRIMARY_RESEARCH_ZH.md)。作者报告数字与本任务真实实验分开。

检索日期2026-12-31。以下12月成果按arXiv预印本和作者仓库记录；论文中的作者结果与本项目执行结果分别列出。[此前检索与源码审计](LITERATURE_REVIEW.md)、[12月更新](WSP_DECEMBER_UPDATE_ZH.md)。

| 工作 | 公开结果与对本项目的作用 | 本项目做到的范围 |
| --- | --- | --- |
| [CoreTab，2612.01168](https://arxiv.org/abs/2612.01168) | 作者在30个二分类表格任务报告稀疏手写网络、同架构梯度对照；可读取样本/统计、开发反馈不等于完全不使用数据。 | 用于设计同预算、bias-only、错误特征和静音对照，未复现30任务。 |
| [WSP Needs a Standard Library，2612.22773](https://arxiv.org/abs/2612.22773)；[官方工具](https://github.com/Exorust/wsp-toolkit) | 9个工具、34个函数，覆盖电路定位、参数法证、受保护更新、删减和编辑前检查；234次执行中222次完成并通过验证，另12次timeout计零。工具可执行与模型行为提升须分别验证。 | 选择模块化inspect/plan/stage/evaluate/restore接口；未把其全套工具移植为HIA。 |
| [Can WSP Replace GRPO，2612.25872](https://arxiv.org/abs/2612.25872) | 作者所测基础子集WSP成功1/20、GRPO12/20；不少改善来自终止/格式，迁移受限。 | EOS官方闭式更新核做过4个参考核对；不声称完成整个LM任务或胜过GRPO。 |
| [LoopedWSP，2612.41432](https://arxiv.org/abs/2612.41432)；[官方仓库](https://github.com/mbzuai-oryx/LoopedWSP) | 循环结构提供计算过程，直接写入权重能实现算法；公开Maze规模结果是作者报告。 | 固定官方commit，完成16个5×5可解maze、3臂加恢复探针，共49个真实forward；全循环16/16，单循环及一个权重清零均0/16。不是完整MazeHard复现，单循环也不是梯度基线。 |
| [WSP as Compilation，2612.46094](https://arxiv.org/abs/2612.46094) | 将已知算法/结构编译为权重，与从数据发现未知行为是不同任务。 | 对官方编译器的边界、dead-unit和大M条件做过定向源码/功能审核；不能直接推为checkpoint质量提升。 |
| [Systematic Study，2612.48142](https://arxiv.org/abs/2612.48142)；[官方仓库](https://github.com/Jiawen-Dai/Systematic-Study-WSP) | 直接观察权重、少量标签和工具反馈下，能力受任务与表示约束；数据拟合和教师信息的作用必须计账。 | 用来校准“无需梯度”的定义，未冒充作者全部任务复现。 |

追加核对了 12月30日 Systematic Study、12月9日 From Diagnosis to Repair、consumer/解码对照与官方 REA 接口。[最新原始来源及方法判断](literature_refresh_v2/LATEST_PRIMARY_AND_REA_ZH.md)。

这些结果支持将GPT用作结构化编辑规划器：阅读架构、追踪真实参数消费、调用闭式解/约束求解器、构造候选，再用目标任务与回滚证据验收。它们没有证明任意大模型的缺陷可以从权重数值中直接读出并保证修复。

本项目同时区分四类计算：解析写权重；闭式/LP数据拟合；基于反馈的搜索；梯度优化。前三类可以没有backprop，但仍消耗数据、参考求解和候选选择预算。不能把“零梯度”写成“零训练信息”或“零计算”。

LoopedWSP原49-call执行的外层终态仍保存；原完整输入、调用日志和独审报告尚未从临时目录损失中恢复。已归档的历史报告生成脚本没有重跑，也没有用它生成替代旧报告。[历史脚本的保存范围](new_math_supplements/historical_scripts/LOOPED_REVIEW_WRITER_PRESERVATION.json)

## HIA 原生子系统：实际事务与剩余缺口

两个原生组件已完成组件测试：原 Q16 比较核 52 次 VM、55 次 native；96 字 F32 条件编辑/恢复核 230 次 native、41 次 VM。固定 profile、独占有效 buffer 及旧收益范围等前提保持不变。

**本轮联合 shadow v3r2 已实际完成。** 外层 exit 0，用时 11.0496968009993 秒；科学用时 10.767276145999858 秒、RSS 82,563,072 字节。19 源码、18 输入冻结；9,216 次缓存 head、18,432 次 NumPy F64 行点积；4 次 HIA 原生字段调用、14 次原生 NDU 比较。两份实际 384 字节 buffer 全部恢复，3,072 个恢复输出逐字一致，canary 完整。

效果仍未通过：10/12 原质量门，两项 high-hazard 失败；14 个人工收益律比较为 10 改善、3 下降、1 不定，HCSN forced 也下降。聚合改善没有覆盖这些失败，shadow_pass=false，采纳为 0。独立只读审查核对原 ZIP 的 87 成员、9,216 个 head 与 28 个整数平方根见证，没有重复模型、head 或 native。完整原包已入 Library 第 5 版，公开证据见 [Runtime 2ba9141](https://github.com/TrillionniumFoundation/hepta-runtime/commit/2ba9141b7daf2049bf6184f4f5391327d24d6cd3)。

posterior 联合 shadow 的浮点 head 使用 NumPy，该实验的 HIA 原生部分是字段事务及整数价值核。当前 installed catalog 没有浮点 head 合同。新的固定 HMM Q29 路线已经完成真实原生执行及独立全输出复核。原 F32 字节经过整数精确解码，四次入口全部返回 0；5,784 个双矩 head、11,568 个均值/二阶矩位模式与原保存结果完全一致。5,784 个整数根区间及每律全部 1,445 个对手比较通过，选择依次为 213、193、213、213，并属于原完整真实 law 的精确最优集合。

外层真实 exit 0、用时 0.4796333539998159 秒，worker body 0.29437729400160606 秒；CPU user 0.195014 + system 0.150336 秒，maxRSS 30,408 KiB。单核、CPU25秒、AS256MiB、已绑定 GNU timeout35秒及2秒强杀保护均保留。这个时长不能与 Colab 含完整 reference 的不同工作负载直接比较为加速比。

只读独审核验 104 个不同文件和四份原始二进制输出，没有重跑 kernel、dot、DP、sqrt 或生成器；动态内存不变性依据原运行回执，不冒称事后再次观测。完整115成员原包已存 Library 第7版。原 Colab 暂存仅写 source.part0，其 launch/retirement 仍 UNKNOWN；本次本地首次科学执行未重放它。Q29 新域与旧 Q16 分别保持，当前 installed catalog 的一般浮点合同和原 owner 状态不因此改变。

宿主 receipt 原型有 289 个检查、175 个错误输入，旧接受 27、新接受 0，范围不等于正式 Worker 或全语言证明。installed x230 原请求终态仍 UNKNOWN；正式对象消费、内存所有权、并发原子采用及崩溃恢复仍需闭合。当前事务要求串行独占。

### 导入与历史失败

新 stdlib 夹具外部 exit 0，默认导入 4 次 pyc 拒读、source-only 为 0，双方读取 4 个绑定源并得同值 3。它不能解释旧 v5 未记录的拒读路径；旧 strict 失败保持不变。新 shadow 来源准入与真实成功不回填旧执行记录。

[子系统设计](WSP_SYSTEM_DESIGN_ZH.md)、[原生接线](WSP_NATIVE_COMPONENT_INTEGRATION_ZH.md)、[Runtime PR #764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)。


新的C=1、两状态F32矩guard已完成一次实际HIA原生执行与独立保存输出审查：101调用/返回、53候选/106坐标核验、20次恢复、0宿主应急恢复，外部exit0。完整377文件已存Runtime固定提交9869ecf；[实际报告与身份](moment_guard_c1_native_v1/ACTUAL_REPORT_ZH.md)给出构建、内存与计账范围。正常Colab的qiqian只读检查仍为现存runtime需显式绑定、ready=false；全账户检查终态UNKNOWN，未重放。小核本地执行不改变643MB私有checkpoint云输入限制，也不抹去此前正常Colab HMM完成与释放的记录。

## 仓内相关主线的最新核对

最新main已推进到e033eec5cf03dbd1328af8dc872928024f7f46a8，比997da698再前进119个commit。本轮定域读取12份相关原文，比较API仍只返回300文件，未声称全仓增量完整。新PRED确认reset微小改善与参数支持错配并存；H36完整图及bulk HIA均有新增有限资格，详见[最新对接](read_only_main_increment_v3/SCOPED_UPDATE_ZH.md)。下述历史结论继续绑定原版本。

此前完成深入核对的 main 为4a5867e73cb34d5ce532768e6c295c4739046b57，观察最晚时间2027-01-01 00:13:28 UTC，即纽约12月31日19:13:28。相对ce800679前进59个commit；比较API恰返300文件，另核相关目录身份，未声称全仓增量完整。PR的base SHA不是最新main。[固定版本、范围及25份上游原文](read_only_main_increment_v1/MAIN_INCREMENT_REVIEW_ZH.md)

新增有限观察头显式保存(k,h)，重基继承剩余额度h，不能因后验回到旧值而补回预算。指定b=1/2、p=3/4、c=1/64的小模型中，h=0的值为1/2、h=1为47/64；若实际encoder将两者压成相同输入，只读该输入的标量头至少一处误差15/128。该条件性下界没有证明现checkpoint存在alias。原资格限静态隐态、IID/hazard=0，不修复high-hazard。

新32-bit saved-Bellman头把求策略与加载后的Bellman核验分开；严格continue、平局stop的有限算法至多N+1次策略评价，O(N²)是有理API数，不能忽略整数位长。其他64-bit、有限终端效用profile有不同格式和资格，不能交换采用结论。有限原生桥的合成buffer检查也不等于实际native调用。

PRED主线区分下一观察forecast与当前隐态读出，已有联合权重及协方差项。新增旧512行诊断是launched-unobserved，且不是本任务1536行面板；其计数与终态未知，未自动重放。NDU V6更新了TV24和普通测试的实际发布：这些数字是读取上游原记录，本文未重验整包。新目标四模态接口仍source-reviewed；Gap22、Natural46未有成功科学资格。若目标只依赖进度/费用/未完成罚值而不依赖decoder内容，它无法辨别保持这些量不变的内容权重改进，需要先建立内容质量叶值与真实联合law。

这些进展支持完整状态、保存Bellman语义、同目标误差与原owner事务。真实Call/Put支付、费用和Continue动作映射，真实市场的状态/目标身份以及未暴露样本保持质量仍需建立。

### 更新到 997da698 的定域核查

进一步逐字读取并散列 56 份原文后，确认 Gap22 已由待执行推进到有限实际资格：22 个候选调用中 8 返回、14 按预设拒绝，另有 8 个参考返回；829/824 原语 attempts/completed、1683/1681 checkpoint、2340 参考步、62 事件，科学子进程及最终工具均 exit 0。8 对保存结果的六个字段逐项精确一致。本轮只是读取上游实际结果，没有重跑。

该资格仍是固定合成同点的有号界转换，execution_permission=DENY_ALL，真实物理可行性、费用与自然校准仍为 null。原例中线性支持为 0 而 gap 为 1/4、3/4 或 1/2，说明验收必须保留 U0−L；不能把零梯度支持当作全局最优。K≤4 epsilon-simplex 与本任务 2×48 F32、加权 L1 预算不是同一个可行域。

C1 的共享 writer/历史读取组合 23 个选中测试通过；CLI 两项通过，但原外层 exit 1 保留，后续只读恢复未重跑。有限 h/a 参考含 1800 posterior DP、1800 joint-history、54 个策略根、18972 棵树，其成功范围不含真实 query、decoder、物理费用或 HIA ABI。组合 overlay、macOS 与旧失败资格仍分别保留，不能继承为当前 Linux 系统通过。

新版 CONTROL 明确 frozen-family gap 与全动态 global_policy_gap 分开；后者仍未给出。矩形下界 9、组合 gap 11、内容质量 12、完整 P* 重估 8 项以及 Natural46 仍未运行。WSP 后继接口须绑定目标、law、同点评价、模型版本、费用、状态、合法策略族、数值区间、内层 gap、模型误差和实际回执。详见 [固定版本逐文件更新](read_only_main_increment_v2/LATEST_MAIN_SCOPED_REVIEW_ZH.md)。

## 六个目标模块的实际状态

| 模块 | 已有证据 | 仍需闭合 |
| --- | --- | --- |
| 状态表示 | decoder bias/错特征对照；实际48维电路；联合(p,s,t)有限HMM编译 | 真实可达冲突或充分性、原状态容量及编辑预算 |
| First-Passage/Reset | 截断/折扣/尾部/resolvent推导及独审；终端局部修复 | 真实停止与内部reset身份、系数/费用/尾部资格及因果干预 |
| Call/Put双通道 | 2×48布局和双矩读出；实际ACT/ESCALATE语义已核清 | 真实支付、费用、仓位、执行与Continue；不能用名称代替语义 |
| Belief | 354约束、1536固定面板、实际字段事务、regime×sign映射 | 两个high-hazard门、真实未知regime推断和长期联合收益状态 |
| Continuation Q | 全域残差界；(d,f)完整策略库及两次实际验证 | 实际充分状态与期限/收缩、真实全域误差、受预算权重编译 |
| NDU价值控制 | 原生Q16；W2迁移；Q29原生有限HMM全局选择；随机化与组合区分 | 真实终值目标、成本/联合law、真实checkpoint的正式HIA消费及所有原质量门 |

## 当前接受状态与剩余工作

执行宿主曾恢复并完成下述实验，现再次offline；HeptaRuntime配置和pocket4/rog认证健康读已重新成功，具体资源与路径须分别绑定。Pocket4 的 170 次完整前向、原生联合 shadow、V8 矩库及正常 Colab CPU Python 矩库均已有真实执行结果。Colab 子进程 exit 0，provider succeeded，产物已正常 collect，拥有的 runtime 已 released。旧 UNKNOWN 作业没有重跑。

继续闭合的工作：真实状态充分性及收益/动作/费用身份；Pocket4 固定 consumer 下的可表达能力与新数据验证；两个 high-hazard 门；真实 Call/Put/Continue；全局规划到受预算约束真实权重的映射；真实任务的 HIA 状态/法则消费；installed owner、并发及崩溃恢复。历史公共合成任务已在正常Colab成功；本次优先路线复查中，Colab资格查询观察超时、Kaggle返回未认证，不能借历史成功假定当前可用。当前短CPU实验使用HeptaRuntime调度ROG。私有大checkpoint的云输入合同、Kaggle owner/版本仍须独立验证。

真实 decoder 的 direct/BP 对照已完成，但双方未胜过静音。固定 HMM 验证解析矩库规划和编译，没有声称击败未执行的 BP 基线。后续修复不能在已暴露测试标签上重新选候选。

旧 v5 数值核验包含 1,536 次 seed 回放、6 次 bootstrap；冻结控制流对应 1,542 个 Generator/PCG64 构造、4,614 个显式 RNG 方法、4,055,040 个浮点值及 1,536,000 个 bootstrap 整数。raw PCG words 未 instrument，原 counts_finalized=false；这些状态未改写，新执行的零 RNG 不抵销旧成本。

各次科学预算、失败、真实终态和计数分别保留。生产采纳及下单为 0，全体 blocker 和连续 20 小时目标尚未完成。

## 交付和证据

- [hepta-private-ci PR #8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)：真实重建对照、posterior、电路映射、全局规划、数学推导及本报告。
- [hepta-runtime PR #764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)：原生事务实际结果，已推提交9869ecf1361c42d997e8cad50432c2345b08cdc7。
- [heptatrader PR #548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)：完整170次前向、当前指针与聚合机制诊断，已推提交b4ab76b9be85b879dee79ea042c1e5ad0bd81fec；22处研究文档链接与六文件CI修复均已提交，12项原选中回归实际通过，完整workflow状态另查。
- [完整目录清单](ARTIFACT_MANIFEST.json)保留每个文件的字节数、SHA-256及Git blob身份，排除自身哈希。
- Library已确认私有证据包第8版为25,474,060字节、596成员，SHA-256 4fc0a380dd5b412881a780cf57b7bf818c826a3c3cad46b4aa5e3f715c19baaa，保留此前561成员原字。新增C=1完整包、六模块/r3/scorer3与本次数学已保存在Git；下一Library增量尚待宿主恢复与归档完成，不把待保存写成已保存。旧A14/A15/portable归档重新包装的UNKNOWN记录仍原样保留，详见[历史状态](pocket4/old_archive_preservation_v1/PRESERVATION_STATUS_PROJECTION.json)。随后另一次原字恢复已在ROG完成759/759成员（8,166,709字节），原PORTABLE_MANIFEST的SHA80634300…保持不变；恢复的是完整原始输入，不把它改称旧压缩归档已恢复。[759成员恢复回执](pocket4/original72_recovery_v1/RECOVERY_MANIFEST.public.json)保留完整计数。scorer3对照已绑定只读Python3.12.3/Torch2.9.1+cpu/NumPy2.3.5环境、同一原parent预算、相同固定B的768个A参数（形状1×768）、32条训练与40条ACT保护输入。r4因Python内建浮点sum与Tensor逐项求和的语义差异被源审阻断。r5保留原逐行位一致门并使用已独审原生sum桥接，随后唯一实际比较完成；结果见本文最新增量。

仓库当前均为public，只提交研究源码、合成实验及经筛选的聚合证据。Pocket4原checkpoint、私有行情逐行材料及凭据未上传公共Git。生产参数未采用任何候选，共享main未合并或强推。


# 新增实际实验与最新公开研究

# SCAN：257 参数直接编辑的因子消融与固定 Adam 对照

## 实际结果

官方固定 SCAN checkpoint 上的一次完整实验已完成：8 组 E/H/B 全因子消融、两条固定 Adam 轨迹和全部八个训练快照。E 是 jump embedding 的128个参数，H 是 I_JUMP 输出行的128个参数，B 是对应单个输出偏置。总模型803975个参数，可变域257个；原 worker 对其余803718个参数作完整不变检查。

| EHB | 改动数 | 新任务正确数 / 2568 | 旧任务正确数 / 1000 |
|---|---:|---:|---:|
| 000 | 0 | 0 | 996 |
| 001 | 1 | 600 | 996 |
| 010 | 128 | 0 | 996 |
| 011 | 129 | 683 | 996 |
| 100 | 128 | 0 | 996 |
| 101 | 129 | 2044 | 996 |
| 110 | 256 | 0 | 996 |
| 111 | 257 | 2563 | 996 |

在这个固定八组菜单中，每个 B=0 的组新任务 exact match 为零。E+B 已达到2044/2568，加入 H 达到2563/2568。因此，H 单独没有收益并不意味着 H 没有作用。E 单独虽整句正确数为零，token accuracy 已从0.8759410696提高至0.9136406412。

原作者 masked Adam 路径使用固定学习率0.001和0.01，各300步，报告第10、30、100、300步全部快照。八个快照均旧任务996/1000、新任务0/2568；全部确实改变257个许可参数，七个快照新任务 token accuracy 低于基线。已记录训练损失约4×10^-9。没有测量第0步损失或逐步梯度范数，不能据此说梯度为零或参数未变化。

## 对照解释

两方法共享父模型与257个可变坐标，但直接编辑程序获得语法生成输入及校准输出，而 Adam 使用官方65条经验；信息暴露和计算预算未匹配。坐标位置也继承自已成功的编辑。这是事后固定结构的机制对照，不能推广成普遍优于BP、前瞻泛化或HeptaTrader收益结论。

本例支持的具体方向是：当原监督经验未约束所需组合泛化时，表示与读出的协同修改可以改善新行为，而继续降低同一经验损失未必有效。转移到Hepta仍需实际状态、终止/重置、Belief及完整回报语义定位。

## 实际成本与独立复核

原科学作业1a2d0b2fb2b-5600-1b1的外部终态为成功、exit0、输出完整持久化。实际66次NumPy forward返回、57218行、130个内部批；两条原训练轨迹完整返回，对应600次backward、600次Adam更新和608次训练损失forward，后三者由原源控制流及完成事件确定。另有一次65行Torch/NumPy基线parity，有限样本通过不代表全部候选全域一致。

owner终态fsync前墙钟125.612563806秒；同一前缀cgroup CPU460.863578秒。两次fit调用区间19.237706551与16.895877699秒，同一轨迹在四个快照重复记录的时长只计一次。未独立计时每次评估、哈希和fsync，不能用总时长减去fit作为纯评估时间。

完整50文件ZIP为358629字节，SHA256：
`647b3763c4506fbd070176e8b7a2961b96211392dae749fe2c0a8a0ca46f7a7b`。

独立复核逐一检查ZIP字节/CRC、17个NPZ、4112个F32参数词、3368192个预测整数位置；133项文本检查与889项二进制检查通过，无模型重跑。NPZ没有gold标签或有效位置mask，因此复核没有重建标签重算准确率，监督指标使用原源及保存文本交叉检查。全模型非编辑域不变性依赖冻结worker的完整检查与canonical hashes。

旧任务正确集合不变不代表预测完全相同：完整编辑相对基线的旧预测数组有453个位置变化，包含被忽略的位置；这个数字不是正确性变化数。完整原始输出、源与输入冻结、原科学作业终态、独立审计和审计自身失败修复均一并保存。


# 2027-01-01 最新公开 WSP 研究与可复现边界

## 12 月 30 日：系统研究

[A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142v1) 区分权重读取与写入，以及数据/反馈权限。它在所研究任务中观察到读取比构造有效权重更可靠；这个结果不能作为所有直接编辑无效的定理。官方仓库固定到5a2a19d80aecc463f5112f717e83f273e5e1f972时，完整树只有74字节README，说明代码待发布。因此本轮未声称复现该论文的数值实验。论文中的具体对照也需检查测试集参与选择等公平性细节，不能直接移植其排名作为Hepta结论。

## 12 月 9 日：诊断与修复

[From Diagnosis to Repair](https://arxiv.org/abs/2612.14947v1) 的[官方公开实现](https://github.com/FabSchmeiss/FromDiagnosisToRepair/tree/76a4b00513e4d1abb55794efd6617ce3dbd22168) 已实际取得：229个文件，22537403字节，每个文件均与固定Git对象身份核对。47个源检查点包含在公开来源内。本轮只运行作者原始scripts/reproduce.py，未重跑编辑者、训练、图像推理或新留出评估。

实际生成的作者统计：
629个唯一会话，147个验证接受，133个同时有测试增益与保留性；581个有改变的已评估候选中571个只改输出层，147个接受结果中146个只改输出层。53行分组表与10组总量亦已保存。该重建复核会话、提示、源检查点摘要及分组记录，不等于重现每一次历史参数修改或独立证明因果定位正确。

## 一次执行与真实失败记录

原作者程序正常返回后，我方外层在保存stdout时错误地拒绝了自身fdopen的整数文件描述符；外部作业1a2d0c0f455-5600-29d因此exit1。失败原样保留，不改成成功。作者两份输出表已经落盘，随后独立的只读核验/持久化作业1a2d0c4648b-5600-2e3成功exit0，复核229个源文件未改、两份输出哈希、全部分组总量，并fsync。该恢复没有重新运行作者程序、模型或训练，也没有复原未保存的精确作者调用耗时。

## 对 Hepta 的直接影响

从输入输出行为变好到“找对内部缺陷”还隔着可识别性问题。输出层补偿可以遮住上游表示缺陷；故Hepta的权重编辑必须额外检查解析状态、重置边界、双通道与Belief等内部语义，且用完整策略回报核对NDU。公共SCAN机制实验显示结构协同编辑可能有效，诊断研究提醒我们不要把通过输出指标等同于已经修复原内部因果机制。两点可以同时成立。

接下来的数值复现须明确作者原环境、数据拆分及候选选择权限，冻结比较目标后才评估；本轮公开记录重建尚不替代这些实验。
