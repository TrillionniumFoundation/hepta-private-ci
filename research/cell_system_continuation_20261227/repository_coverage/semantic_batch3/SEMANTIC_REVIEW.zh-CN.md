# 第三批语义审阅：组合反例、保护图通过与原生执行边界

## 1. 结论与覆盖口径

**两个参数块分别有效、且合并仍在同一个参数范数球内，并不能保证组合后的策略保持质量；仓库已有完整 Actor 动态遍历得到的具体反例。同时，加入公开输入范围和初始终端保护的三个新计算图已有条件模型质量门通过记录。**两项事实应分别解释，不能用其中一个覆盖另一个。[S08][S16][S07][S24]

本批全部源对象固定在 bf0c17bac93e3cabe991dc5b399316f579554117。未包含后续主线、当前任务尚未冻结的修改或其他模型的机器码证明；第一批三个快照的全字节覆盖与单列的 0de78184 增量仍由原交付负责。

|本批实际完成项|数量与边界|
|---|---|
|冻结源记录|32 个，171,611 字节；commit:path、Git blob、SHA256 和字节数全部核对|
|语义阅读|31 个全文；组合 RESULT 的 1 个记录只读选定字段，并机械核对指定数组长度|
|对原 7,867 条清单的新增触及|31 条；native_shared_root.py 在第一批已触及，本次不重复扣减|
|此前第二批新增触及|9 条；第二批冻结的 7,858 条未触及范围不改写|
|本批后未触及路径|7,827 条；若要求原清单逐路径全文语义完成，仍至少 7,828 条未达该级别|
|本批执行|18 项摘要/源码绑定及算术一致性检查全部通过；两次重跑输出比对见 OFFLINE_REPRODUCTION.json|
|本批新实验|0 模型前向、0 PMF 求解、0 新世界、0 HIA 调用、0 SMT 查询；未复放原 32k 观测流|

数量见 SCOPE.json、SOURCE_REVIEW_LEDGER.json 和 SOURCE_BINDING_VERIFICATION.json。路径分类和机器结构读取不算语义阅读；数组计数不算逐状态审阅，已有记录中的“新”也不表示本轮审计新取得了样本。

## 2. 组合反例的实际执行

Q46 修改三个 continuation Q 输出行及偏置；B17 修改 belief 行及偏置。组合器从原 checkpoint 深拷贝，替换两个互不重叠的参数块，核对非网络字段与 encoder 不变、候选 canonical JSON、46/17/63 个变化的 F64 字和精确有理范数。协议在新前向前固定了候选和来源。[S10][S16]

源码对父策略、组合策略分别调用原完整 Actor，每个正概率流实际到达的状态都取得对应预测，并断言缓存键集合恰等于实际到达集，再对两侧支持并集诊断。Q46、B17 单独两臂来自已绑定的旧完整 PMF；新执行的两臂只有原父 E6 与 composed。它不是把两张旧动作表拼起来。[S16]

既有记录为 128 个已曝光 TRAIN 世界、256 个新联合 PMF、2,790 次完整 Actor 调用。父策略 1,386 次流内调用加 9 次诊断，组合策略 1,359 加 36；各 1,395 次不能解释为在线轨迹成本相同。本批核对记录间算术，未重执行模型或重建私有逐状态输出。[S09][S17]

|相对父策略的改善|Q46 单独|B17 单独|组合|
|---|---:|---:|---:|
|平均收益增加|+0.000026562500|+0.000170668011|**−0.000593021138**|
|风险减少|0|+0.000014245407|+0.002638146364|
|任务调用数减少|+0.000625000000|0|+0.012854200536|
|J 增加|+0.000032812500|+0.000174229363|+0.000195057458|

J=mean−risk/4−calls/100。组合 J 增加，但均值退化，原四指标联合 TRAIN 条件失败；不能用 J 一列替代其他预设条件。这是既有有限 TRAIN 分布结果，不是新样本确认，也不是总体显著退化结论。[S09][S12]

组合出现 34 个并集动作变化：预期 8 个都在，另有 26 个；33 个处于候选正流支持。新增可达状态 9 个、消失的父可达状态 36 个，5 次终端→继续。23 个世界存在非零联合 PMF 交互，8 个世界至少一项指标退化。源码把意外动作和退化保存为证据，未用预期变化名单掩盖真实结果。[S09][S12][S16]

保存的完整评估子进程 CPU 为 4.522794 秒、墙钟 1.9677476999 秒、峰值 RSS 136,112 KiB、退出码 0。范围含启动、imports、冻结、组合、256 个 PMF、旧臂比较和输出，排除历史候选搜索、旧 PMF 与更早预检；不是自研究起点累计全部成本。[S11][S17]

## 3. 对七细胞组合和自适应图的含义

两个修改的参数支撑互斥，确实给出：

\[
\|\delta_Q+\delta_B\|_2^2=\|\delta_Q\|_2^2+\|\delta_B\|_2^2<1.
\]

本批用冻结的三个 Fraction 精确核对等式和上界。但多个输出共同决定 argmax，动作又改变后续分布；参数正交不推出策略或收益独立。对任意标量指标 M，四臂恒等式为：

\[
D_Q=M_Q-M_0,\quad D_B=M_B-M_0,\quad
D_{QB}=D_Q+D_B+I_M,\quad I_M=M_{QB}-M_Q-M_B+M_0.
\]

原平均收益交互约 −0.000790251650，抵消了两个局部正收益。CVaR 是分布的非线性函数，不能把 PMF 的有符号交互直接当成风险交互；原实现分别求各 PMF 指标后再求交互。本批精确核对 I_J=I_mean−I_risk/4−I_calls/100，显示用浮点表只作标明容差的算术一致性核对。[S09][S16]

因此，PERC、MEM、PRED、CTRL 等局部修改合并时，应把**合并产物本身**作为新候选，绑定实际状态转移、动作合法性、影响范围、资源与完整输出。各局部 receipt 不能相加成为整图质量许可；状态迁移正确和参数半径是前提，不能代替整图评估。这不是证明所有组合必退化，而是已有反例否定了普遍的“局部通过即可组合通过”。

原 T3-GRAPH 的具体验收缺口由此更清楚：修改后需要重新建立真实可达支持，只比较旧父图的活动节点会漏掉本例的 9 个新状态。七职责接口之外，必须保留独立于候选内部 VERIFY 的外部采用评估。本批没有新增图学习器，也未闭合原 T3-GRAPH。

## 4. 保护计算图已有正向结果

原九臂 216 项严格质量条件全部未通过的历史记录没有更改。后来的 32,768 OOD 固定末点试验评估了加入公开范围与初始终端保护的计算图：BallDirect、BallAdam、FullMLP Adam 三个建议器通过条件模型质量门，B17 失败。不能继续笼统写“最新 WSP 全部失败”，也不能写成未加保护的纯权重模型通过或 Direct 已统计优于 Adam。[S01][S07][S24]

范围函数读取公开 price[0] 是否处于声明 IID 价格支持外侧；只有原初始状态且父动作已终端 4/5，才可替换终端侧别。停止时刻、费用和任务调用数保持；声明 IID 支持内与父策略恒等。函数不读 world ID、law 标签或 endpoint；后者只在评估端计算精确差分。[S13][S14]

其机制是限制候选的可改控制面，在可证明停止结构的范围保留真实建议数值自由度，再作统计评估。它不是任意价格支持、世界转移或市场质量的保证，也不是开放架构自改写。

固定候选的 X∈[a,b]、目标 u>a 和冻结 0<c<1 给出：

\[
f_i=1-c+c\frac{X_i-a}{u-a}>0.
\]

在条件零假设 E[X_i|历史]≤u 下，E[f_i|历史]≤1，精确乘积及固定等权混合是非负超鞅。正因子、乘法与求和向下舍入，分量截断仍低于未截断精确乘积；数值越过门槛的事件因此包含于精确混合越过门槛的事件，无需把有舍入的程序本身称为精确超鞅。[S13][S07]

冻结 8 个 mean、2 个共享 tail 坐标，各 α=1/10,000，联合新增上界 0.001。坐标相关不破坏并集界；mean 七分量和 tail 六分量是固定混合，不能事后挑优。原逐分量更新数与 (8×7+2×6)×32768=2,228,224 一致；本批没有重放这些更新。[S07]

原独立复核记载，继承账本加本批后的上界约 0.049139506864<0.05。这不是本审计重证所有历史研究。中间检查点不允许成功锁存，原研究要求末点及完整进程均成功。本批没有新随机数；anytime 有效形式不允许事后改候选、复用样本后沿用原保证。[S07][S14]

三个成功图的各 law OOD mean/J 下界为 1/10,000，等权 IID/OOD 混合为 1/20,000；风险结论是注册的总体不增。经验 child-tail 身份支持的经验 CVaR 相等不能升级为总体相等。外部样本独立性、模型律与实施范围仍是前提。[S07][S25]

## 5. 全成本与成本条件

32k 原完整子进程 CPU 221.042718 秒、墙钟 295.300557156 秒，单次尝试成功；内部计时不能替代该回执。Actor、endpoint、统计、序列化是不同成本：不能把全研究开销都归给一个在线候选，也不能以 predict 内计时冒充完整评估成本。[S23][S24]

|建议器|候选 predict CPU / OOD 世界|
|---|---:|
|B17|191.604685 微秒|
|BallDirect|161.693901 微秒|
|BallAdam|161.141029 微秒|
|FullMLP Adam|151.515033 微秒|

本批用原纳秒计数除以 32,768，精确核对有理值。该计时排除范围/控制判定、部分 FENV 验证与调度等，不是未来成本上界；固定执行顺序不支持普遍速度排序。原 J 没有给额外 Actor、Oracle 或统计 CPU 定价。[S15][S22][S24]

若目标是 Jρ=J−ρC，质量下界 β 只有在另有有效额外成本上界 Cmax 时，才推出 β−ρCmax。本次平均时间给出的 β/c 仅为条件敏感性分析，不能作未来净收益保证。B17 未通过 β 下界，原修正记录也未给它伪造 break-even 保证。若 IID 上有正控制开销，动作恒等也不保证净成本差为零。[S15][S22]

S22 的共享安排属于当时 count-only 分析；S01 后续已有完整共享前向复放，S30、S32 也有真实原生/共享接线。旧文件的“本阶段未实现”不能否定后续实现。共享表示只减少实际共享的计算，不会把完整 head 输出、审计或拒绝候选的成本归零。[S01][S22][S30][S32]

## 6. HIA 原生控制与宿主接线

本批读了六 u64→u64 合同、7 块/60 操作的短路 Core 生成器、符号解释器、Core/IEEE 参考证明脚本、加载器、共享图和固定输入集成驱动。输入为 phase、父动作、root 标志、price F64 字和两个 score F64 字；错误优先级与旁路明确，IR 无模型调用或显式 memory effect。[S26][S27][S28][S31]

整数位操作检查有限性与 F64 顺序，先归一化两种零，平分时保留父动作。证明脚本设置全 384 位输入的 Core/IEEE 查询及有限值、旁路、错误优先级子查询；本批静审公式，未运行 Z3，也未将 Core 等价当作最终 ELF 证明。脚本明确需要另一个 supplied-ELF 结果；本任务已完成的 Q32 证明不能替代这个不同产物。[S27][S28][S31]

加载器核对 ELF 摘要，写入封闭 memfd 并核验 seals，以明确 ctypes ABI 调用。共享图先通过原 public 验证与 initial 取得初始状态，执行父模型；**实际 native phase0 返回**决定是否调用候选，phase1 选择终端侧别。Python scope 只作输出元数据，候选前后核对共享缓存全部字节不变。[S29][S30]

这是可调用接缝；root 标志与原状态来源仍由调用方证明，kernel 不能独自建立 lineage、owner 授权或样本来源。集成驱动绑定前置资格、模型和实际导入源码，保存每次六参数与真实返回字，不是把重算预期值标作原生执行。[S26][S29][S32]

|既有执行|记录范围|支持的范围|
|---|---|---|
|32k 保存值的原生规则资格|127,458 调用，含 1,194 边界；0 新模型调用|旧数值输入的控制回放|
|原生＋共享集成|64 旧 OOD＋16 旧 IID；248 完整预测及 248 native 调用|固定 80 输入的实际接线|
|原 32k 质量试验|保护图的模型/统计执行及完整进程回执|原注册条件下的质量；不是本轮新样本|

本批核对 32768+4×23374+1194=127458、80+4×42=248、248×50=12400 个 F64 字、返回记录字节数与外层 RESULT 摘要绑定，没有复放原调用二进制。[S19][S20][S21][S23][S24]

16 个 scope-false IID 样本中没有父 SUBMIT，不能称这 80 样本覆盖了该交叉分支；一般规则的证明/边界资格是另一证据层。80 样本不扩写为整个 32k 原生集成，也不授予生产晋级。[S05][S20][S32]

六个已知子进程合计约 29.690065 CPU 秒，含 v1 失败构建的 19.808605 秒。独立复核成本和缺测尝试另列；本批只核对账本求和，不将已知总数称为所有历史成本。[S18]

## 7. 共同 NDU 目标的有限上界

两已曝光开发上下文、两个既定 law 的研究，使用各自父 J 值 B_l 与继承的四约束全阈值上界 U_l。共同可观察可行策略类包含于各单 law 可行类，因此：

\[
\min_l\{J_l(\pi)-B_l\}\leq\min_l\{U_l-B_l\}.
\]

固定根查表在两个上下文分别选 4、5，同时满足四约束，达到最坏相对父增益 729583139634020387/7205759403792793600，约 0.10125。此“相对各自父策略”目标的 gap=0，不推出绝对 max-min J 也最优；后者仍有约 0.000110437554904 的间隙。[S02][S03]

本批读了论证与独立复核说明，没有重跑旧 DAG 定价或检查每条 Bellman 不等式。该查表不能证明 147/196 权重族可实现，不能证明新上下文泛化或辅助计算免费。两个 context 各 1/2 是评估频率，不是 law 混合权重或策略抽签概率。对七职责的共同 NDU 接口，基线、风险的混合次序、任务调用与额外计算成本都必须保持同一定义；不同基线下的局部“改善值”不能直接相加。[S03]

## 8. 尚未闭合的机制及下一批审阅点

|原目标|本批新增的实质依据|仍需核对或实现|
|---|---|---|
|七职责组合 / 原 T3-GRAPH|局部参数正交但控制与可达支持交互的真实负结果|合并产物外部评价、真实影响闭包、图修改后整状态转移与成本|
|共享干细胞 / PRED 接口|共享表征的真实接线；建议器可数值改变终端决策|独立未来目标训练、校准与对完整控制净收益的贡献|
|原 T3-MEMORY|本批没有新增巩固实验；前批真实 SGD 的边界保留|快/慢记忆因果消融、旧任务保持与持续代价，不能以本批控制资格代替|
|原 T4-RSI|固定候选保护图和统计门已有可用机制|多代学习到的改进器与固定/重置/继承对照，完整代际预算与未来任务|
|生产 owner / HIA|有限 root 控制核与实际宿主门控已接上|另审实际 daemon、owner、plasticity、CNS、observer 调用链及恢复；本批接缝不等于这些生命周期全部闭合|

下一批优先核对分化、图与共同 NDU 的生产调用点，而不是继续堆接口名称或按新增文件数评价能力。统计器、状态迁移、参数球与机器码执行各解决不同问题；只有各自证据在同一候选、同一调用链和同一预算上连接，才能支持更强结论。本批既不否定已有局部成果，也不把有限输入质量或工程正确性称为开放式 RSI。

## 9. 离线核对方法和可复算范围

~~~bash
python3 review_batch3.py --repo /path/to/local/hepta-private-ci --output /path/to/new-output
~~~

脚本默认相对本目录定位第一批的 evidence/REMAINING_RESEARCH.jsonl.gz 与第二批的 SOURCE_REVIEW_LEDGER.json，也可用 --remaining、--prior-ledger、--ledger 指定。可传普通工作树或 bare 对象库；禁用 Git lazy fetch，所需对象缺失即失败，不改 refs、不安装依赖、不调用原研究模块。

重算输出为 SOURCE_BINDING_VERIFICATION.json、SCOPE.json、OBSERVATION_CHECKS.json、REMAINING_RESEARCH_AFTER_BATCH3.jsonl.gz。18 项检查涵盖固定来源、精确参数范数、因子交互 J 恒等式、既有成本/计数与 RESULT 摘要。浮点显示一致性标明相对容差 1e−12、绝对容差 2e−15；精确分数核对没有用该容差。

这些检查证明所列摘要自洽、与固定源字节绑定；不证明原模型真正执行了所有步骤，不复核完整私有 PMF/激活/entropy，不建立外部抽样独立性，不代替模型质量或机器码全域 refinement。未取得的私有原始输入仍是完整模型复现的访问条件，不能拿公开摘要补造。

本批源对象完整身份与阅读级别见 SOURCE_REVIEW_LEDGER.json；交付文件身份见 MANIFEST.json。源码链接均指固定快照。后续主线有增量时应另建审阅记录，而非追溯改写本批范围。

## 来源

以下 S 编号的完整 blob、SHA256、字节数与审阅范围均在源清单中；正文链接直接指向冻结源文件。

[S01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/README.zh.md
[S02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/common_policy_attainment/README.zh.md
[S03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/common_policy_attainment/independent_review/REVIEW_ZH.md
[S04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/independent_review/ACTUAL_REVIEW_ZH.md
[S05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/integration_independent_review/REVIEW_ZH.md
[S06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/README.zh.md
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/independent_statistics_review/REVIEW_ZH.md
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/composition_counterexample/README.md
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/composition_counterexample/RESULT.public.json
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/composition_counterexample/PROTOCOL.public.json
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/composition_counterexample/run_composition_with_cost.py
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/composition_counterexample/POSTHOC_SUMMARY.public.json
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/root_scope_core.py
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/ROOT_SCOPE_FIXED_DESIGN.zh.md
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/AUXILIARY_COST.zh.md
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/composition_counterexample/evaluate_composed_candidate.py
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/composition_counterexample/PROCESS_COST.public.json
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/COSTS.public.json
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/INTEGRATION_PROCESS_COST.public.json
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/INTEGRATION_RESULT.public.json
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/NATIVE_QUALIFICATION_RESULT.public.json
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/AUXILIARY_COST.public.json
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/PROCESS_COST.public.json
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/RESULT.public.json
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/root_terminal_32768/independent_raw_review/RESULT.public.json
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/CONTRACT_V2.public.json
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/cfg_core_interpreter.py
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/generate_branched_control.py
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/native_root_control.py
[S30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/native_shared_root.py
[S31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/prove_control_ieee.py
[S32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/run_integration.py
