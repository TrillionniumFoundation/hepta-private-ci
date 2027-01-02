# Hepta Neuron / HeptaTrader Weight-Space Programming — R45

日期：2027-01-01（America/New_York）。执行机的原始时间戳单独保存；Pocket4 某些状态文件自报2027-01-02，不将其静默改写为用户日期。

**本次得到两个可以实际使用的新结果：一是当前 signed12 权重编辑族在原预算与正确动作保护下不能同时修好30条目标样本；二是 NDU 端点精确比较器完成 HIA 编译、VM 和原生执行，全部固定检查通过。**

固定基的新精确对偶计算给出共同理想 margin 上界 −0.00594378580152843256…；原总成本预算为4，若只改变预算而保留其他行，至少要达到7.077220011081099462…才可能消除这条排除结论。这个必要值不保证可行，也不等于最优预算。原生算子完成2次编译、32次VM、32次native，64份完整原生buffer均保存在执行机，状态/输入/独立输出/VM-native一致性检查各64项通过。

新增理论还把全轨迹 NDU 写成两个外层标量下的终局二次效用优化，并证明：Reset若丢失累计收益信息，单改后层权重和BP都可能受同一信息能力限制。该反例是机制证明，尚未证明当前checkpoint存在同一种状态坍缩。

生产采用与真实下单仍为0，全部研究目标尚未闭合。没有设置每小时续研任务，也没有把持续研究等同于挂一个长实验。下面分别记录实际计算、原生执行、源码结果与剩余任务。主状态：[CURRENT_EVIDENCE_STATUS.json](CURRENT_EVIDENCE_STATUS.json)；完整文件身份：[ARTIFACT_MANIFEST.json](ARTIFACT_MANIFEST.json)。原R44报告、状态与清单逐字留在history。

## 1. 已完成的直接编辑与传统训练比较

比较仍使用同一冻结的Hepta Neuron诊断问题：384条TRAIN、12个可编辑系数、固定旧48个物理字、原379条约束、相对zero-q parent的预算4，以及λ=1/256的监督平方残差与物理正则。DIRECT求一次精确凸QP；BP128使用实际标量binary64反向图，每步再做精确欧氏投影。两者采用相同F32序列化和预先固定的选择规则。

| 指标 | DIRECT | BP128 |
|---|---:|---:|
| 本次该臂CPU秒 | 6.041674 | 53.047249 |
| 本次该臂墙钟秒 | 6.128205 | 113.680923 |
| 最终F32代理目标J | 0.37267369680333695 | 0.374142595721873 |
| 原始消费者TRAIN正确数 | 348/384 | 348/384 |
| 全部704项上的两者动作差异 | 0 | 0 |
| 原joint主分析改善 | 0 | 0 |

该比较完成129次QP与129次独立KKT检查，BP完成全部128步。DIRECT在这次固定问题中用更少CPU得到更低代理目标；两种方法最终产生相同动作。相同资源上限不等于实际计算成本匹配，这个标量AD基线也不代表优化后的GPU/PyTorch训练。

原始消费者新增1,408次评分和2,816次通道点积，复用2,112个原基线评分。预测先封存，再读取448个唯一标签；两字段合计708次保护检查，违反为0。TRAIN从current的346/384到两者的348/384；未保护30条从14条正确到16条正确。两种IID次级设计的改善来自同一对样本，不能当作两次独立成功。每个分布族只有16对独立种子、32条相关flow，320个EXPOSED项已经暴露，不能继续作为新盲测。

SELECTED的既有汇总正确数与两者相同，其384字节字段已原字节恢复，SHA256为7bf6f2e60462b968fec60f287e8fa0006353f5cf2fa8647264ea6d676afc588b。三字段逐行一致性尚未因此成立。

这是受控模型诊断，不是交易账户收益回测。Pocket4真实checkpoint、实际ACT与服务状态有独立证据链。代理平方误差下降不能替代账户收益、执行质量或全局NDU改善。

证据：[完整对照源码](same12_batch_commit_source_v1/)、[对照原件](same12_batch_commit_actual_v1/)、[704项消费者](schur_two_field_consumer_actual_v1/)、[Selected704](selected704_actual_v1/)。

## 2. 原参数域中的不可修复样本：上界从362收紧到360

原354条动作保护中包含22条错误动作，单纯计数给出最多362/384正确，但没有证明可达。R42的13变量、409约束精确LP得到：

| 固定数学问题 | 最优共同间隔，十进制显示 |
|---|---:|
| IDEAL | −0.03168863483346947 |
| SUFFICIENT_FP64_CONDITIONAL | −0.03168863483347131 |
| NECESSARY_FP64_CONDITIONAL | −0.031688634833467615 |

三者分别完成48次迭代，独立核对全部约束、互补、驻点与原对偶目标精确相等。后两者的实际浮点解释仍依赖所给误差模型与后端绑定。

本轮从原IDEAL对偶中提取了针对第109个目标的恒等式。设保护或边界写为g_j(a)≥0，保存的非负乘子给出：

m_109(a) + Σ_j ν_j g_j(a) = U，ν_j≥0，U<0。

故满足固定约束的任意参数都满足m_109(a)≤U<0。进一步对第108与109条的仿射得分差计算精确支持函数。预算余量为B、正成本权重为w_i时，非负加权单纯形上的仿射支持为：

S(d_c,d_v)=d_c+B·max(0,max_i d_vi/w_i)。

| 范围 | 第109条上界 | 第108条上界 |
|---|---:|---:|
| 原IDEAL域 | −0.031688634833469466 | −0.031688634833461991 |
| 仅删除24220046、24220104，保留其近镜像伙伴 | −0.031688634833460525 | −0.031688634833453051 |

完整分数保存在原结果中，小数仅显示。第二行删除两条保护，与下一节删除两对共四条保护的LP不同。

原域已有22个受保护错误，第108、109条又必错，因此固定IDEAL TRAIN正确数上界为**360/384**。该上界只对原表示、非负域及原保护成立；删除全部22条错误保护后，不能继续沿用22个固定错误的计数。实际binary64全域误差资格仍未闭合，actual_correctness_exclusion保持null，也不能把360当作架构的普遍能力上限。

任务1a2d66888ab-2493-1c32 exit0，输入前后身份一致，子进程回收。计算没有新LP、模型、候选字段或标签。原对偶恒等式作为已存精确检查的前提使用，没有重跑原求解器。

证据：[单目标推导](single_truth_dual_proof_v1/)、[实际近镜像转移与完整分数](near_mirror_transfer_v1/)。

## 3. 两组新的严格消融：只放开错误保护仍不足

保持原12维表示、旧48字、parent预算4、非负域、有限字范围和同一30个目标，仅更改指定动作保护：

| 实验 | 删除的保护 | 总约束数 | 最优共同间隔 |
|---|---|---:|---:|
| PAIR_RELEASE375 | 24220046、24220047、24220104、24220105 | 405 | −0.02317554797483379990… |
| WRONG22_RELAX357 | 全部22条错误动作保护 | 387 | −0.02317554797483379990… |

两组完整有理数最优值完全相等。每组20次迭代、16个step，其中9个零步；所有slack、互补和13项驻点均独立核验，原对偶目标精确相等。另对原IDEAL解做一次保存解KKT复核，原LP未重跑。

两组正对偶支持相同：

- 7个非负系数边界：1、2、3、6、7、8、11。
- 5条保留正确保护：24020014、24220062、24220066、24220079、24220122。
- 唯一正权重目标：24020109，即TRAIN index109，乘子精确为1。
- parent预算与有限字范围的对偶乘子均为0。

第109条受到保留正确行为与非负表示的结构冲突约束。只放开错误保护不足；只增大预算也不能消除这条不含预算项的负上界。R44已经完成稀疏恒等式的12个系数与常数独立核验，并得到第108条严格负转移界，详见下节。

正对偶支持不是不可约冲突集，未证明五条保护各自必不可少。删除正确保护可能以回归换修复；允许负系数改变表示与物理成本含义，必须重建正确预算。不能扩大参数域后仍声称解决原问题。

实际任务1a2d6850b64-2493-1e81 exit0，输出完整持久、终态确认、worker回收。2次新LP、2次新独立KKT、1次原解KKT全部完成；最终CPU2.617649秒，外部收尾前墙钟3.217418秒。53条journal均已持久化，源、运行时、输入前后身份一致。RESULT为24,970字节，SHA256为1d6fc80f1351ea7306fb45d02ae5b2f63c40e2725f6bcf7099cf2228cdc76a55。

### 保留并修正的失败

V1在独立输入检查阶段因ORIGINAL354_ROLE_SIGN_INDEX_MAP失败，原KKT和新LP调用均为0。源码误把静态行归为单一角色；实际分区是selected_static_truth 8条、correct_static_old_sign 90条、dynamic_old_sign 256条。

V2只修正该角色核验与新执行身份，原数学行、目标、预算、起点及另七个执行模块不变。V1失败与V2成功均保留，未覆写或把失败计入有效实验。

证据：[V1源码](guard_release_lp_v1/)、[V1失败](guard_release_lp_v1_actual/)、[V2源码](guard_release_lp_v2/)、[独立复核与准入](guard_release_lp_v2_review/)、[V2实际结果](guard_release_lp_v2_actual/)。

## 4. 新的严格结论：signed 权重仍受可达性限制

先前的signed25实验在25个变量、399条约束上返回一个可行点。原384 TRAIN、旧48个物理F32字、12个真实可编辑系数和332条正确动作保护保持固定；12个辅助变量仅表示绝对值，不增加物理表示维度。相对于旧非负域的精确最优 −0.02317554797483379990…，已核可行下界 −0.02191928995937178112…严格更好。这证明允许负系数有作用，仍未达到全部修复。

随后一次HiGHS数值提基给出的精确交点有3条负slack，原状态保持 INCOMPLETE_SINGLE_BASIS_ATTEMPT。原完整CHECK、EXACT_INTERSECTION及一份lower-check在执行环境重置前未完成外部保管，其字节现不可取得；没有用推测重建原运行记录。

本次使用原PROBLEM/PROPOSAL完整字节及明确标为新派生的25基索引，独立重建一次转置系统。它解出25个正乘子，再从原399行重新解码、检查全部乘子非负及25个精确stationarity等式；没有调用新的LP、选基、评分或模型。原不合格primal不参与新上界的有效性。

| 新实际检查 | 结果 |
|---|---:|
| 精确线性系统 / elimination pivots | 1 / 25 |
| 原行完整解码 / 非负乘子检查 | 399 / 399 |
| 精确stationarity分量 | 25，全为0 |
| 正支持 | 25 |
| 支持组成 | 13个绝对值epigraph、1个预算、7个正确保护、4个truth |
| truth乘子和 | 精确1 |
| 新LP / 新模型 / 新primal点 | 0 / 0 / 0 |
| 外层任务 | exit0，输出完整持久，终态确认 |

若原行写为c_i+A_i x≥0、目标为δ，精确乘子满足Σν_i A_i=−e_δ，则δ≤Σν_i c_i。实际新结果是

\[
-0.02191928995937178112\ldots
\le \delta^*
\le -0.00594378580152843256\ldots<0.
\]

因此，在该固定域里，任意直接编辑、梯度优化或其他搜索都无法让30个理想signed margin同时非负。无需为这个排除结论继续求到精确最优。它不证明每个支持样本分别不可修，不把支持集称为最小冲突集，也不从该理想界直接宣称实际binary64分类排除。

预算行的正乘子约为0.00193154398454605181，给出
\[
U(T)=U(4)+\nu_{24}(T-4).
\]
必要总预算为7.077220011081099462…，必要额外预算为3.077220011081099462…；剩余可编辑预算需至少6.624312367534309639…。其他约束必须保持不变。这些均是必要条件，没有执行预算变更或采用新权重。

下一步浮点桥已完成源码推导：分别保留旧精确点积与保存常数的差、pair系数差和统一点积舍入界，再用四条正truth乘子加权。真实BLAS归约图、FTZ/DAZ及build前提尚未绑定，actual_backend_qualified仍为false。

证据：[固定基源码](signed25_fixed_dual_source_v2/)、[实际摘要](signed25_fixed_dual_actual_v2/ACTUAL_SUMMARY.json)、[实际外层终态](signed25_fixed_dual_actual_v2/H_TERMINAL.json)。完整37,523字节精确结果已私有保存，SHA256 e5b31aba795c4677961d7325275ecd91dbd65d7276722e59a8a50d459cb9e866。

## 5. HIA 原生：约束、回滚和 NDU 端点比较

原R44三字段DIRECT/BP/SELECTED检查仍有效：每字段354个原始保护行、379条完整约束均通过，6次VM、24次native和3次隔离参数事务完成。三次事务都恢复到原活动SHA 3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff；每次epoch增加2、generation不变。它检验工程拒绝后的恢复，不能作为模型质量下降的实验。正向质量采用和生产采用均为0。

R45增加一个原生入口 ndu_terminal_gap_q64_v1。它以给定的两个均值/方差端点及共同beta、Delta为输入，通过精确整数分支和平方前符号条件判断改善、相等或退化。输入120字节、输出4096字节；所有合法Q64项的多项式幅值小于2^1028，使用已有2432位整数helper。前9个完整函数对象与原Core一致，新入口27块、2012静态操作，独立最长路径计数903906，低于原运行时10000000 fuel。

| R45新实际结果 | 数量或状态 |
|---|---:|
| 固定独立病例 | 13合法比较 + 3格式拒绝 |
| 标准SDK编译 | 2 |
| VM / native调用 | 32 / 32 |
| 状态、输入哈希、独立输出哈希、VM/native buffer比较 | 各64 |
| 完整原生backing / 字节 | 64 / 134910 |
| 完整子进程stdout/stderr | 8 |
| 外层收尾前墙钟 | 49.370788169秒 |
| 已回收worker CPU前缀 | 46.566353秒 |
| 生产采用、模型、梯度、金融kernel行 | 全部0 |

标准Session.evaluate把同一个artifact作为baseline/candidate，两种角色各执行16例；这不是两次独立科学复现。全部原始输入、输出、runner返回和运行源后验身份通过，外层exit0、所有目标子进程终态已知。完整RESULT和退出原件已进私有Library；完整raw目录的额外归档在继续。旧三字段21,489,904字节ZIP目前已保管280/328块，未把前缀传输称为全ZIP完成。

当前原生资格是有限端点算术。Python联合矩不能由此自动称为HIA实现；任意输入全域refinement、真实payoff控制、全局策略优化及完整HIA自主编排仍各有独立要求。

证据：[联合矩/终值编辑与原生源包](ndu_terminal_programming_v1/)、[新原生实际摘要](ndu_native16_actual_v1/ACTUAL_SUMMARY.json)、[原生外层终态](ndu_native16_actual_v1/H_TERMINAL.json)。

## 6. Pocket4 的当前训练与实际消费链

本次读取将systemd主进程、实际/proc命令行、wrapper配置及其指向的训练配置绑定到同一条链：trainer MainPID3370、NRestarts0，前后starttime一致。当前保存状态是HOLD_NEW_TRAINING_FORWARD_WINDOW，RUNNING0、COMPLETED114、FAILED2、ADMITTED0。可用内存2,923,073,536字节，低于8GiB门槛，并且训练/forward窗口不满足。不能把“服务active”写成“模型正在训练”。

当前live resident_owner_predict.py为4192字节、SHA0f93b8ba93a97acff330cda3b6dee31a1eae7fcee5fdc326340d589e3bf4c162；它没有仓库新候选的三个selected-helper函数。因此，历史A14已完成的72对、146次完整forward及72/72原始F32一致性，不能替代当前服务版本识别，也不能被改写为“旧测试缺权重未跑”。

输入采集器记录54条FAILURE、0条QUOTE，失败标签为SOCKET_CONNECT_FAILED。源码审阅表明该旧标签还可合并fcntl或flag恢复失败，不能据此断言恰好发生54次connect或直接认定ENOENT。真实producer、XDG/socket路径与同刻服务状态仍需绑定。最近candidate没有成熟forward观测，NO_FORWARD_TRIAL不是模型性能拒绝；execution reward也不能直接归因给某次权重变化。

固定34个离线组件检查的v4源码已完成落地，metadata在ELF_STRING_TABLE停止，compiler/fixture调用仍为0；正在定位具体ELF动态字符串表。v1-v3的路径别名失败和两次source-only传输UNKNOWN均保留。没有修改运行中的训练器、producer、生产权重或下单权限。

证据：[当前源与控制状态投影](pocket_current_r45/ACTUAL_SOURCE_AND_STATUS.json)、[固定34的v4 metadata失败](pocket_current_r45/FIXED34_V4_METADATA_FAILURE.json)。

## 7. 六个模块如何决定下一次编辑

| 模块 | 已有可核结论 | 下一步要回答的问题 |
|---|---|---|
| 状态表示 | 固定旧48字与signed12编辑族在预算4下存在严格负margin上界 | 需要修改哪些实际encoder/记忆信息，才能扩大有用能力而保持保护 |
| First-Passage / Reset | 联合成本与终止事件的二阶矩必须保留；已给出丢失历史后无法靠后层权重补救的机制反例 | 真实Reset是否清除了价值控制仍需要的收益、费用或时钟信息 |
| Call/Put 双通道 | 四物理字的signed系数与真绝对成本已建模；非负域限制确实排除了更好的连续解 | 在真实F32族内处理通道符号与joint质量，不把pair质量强设为1 |
| Belief | 隐藏收益时一般需要state与累计收益的joint belief；仅物理belief不足有严格反例 | 当前filter输入、状态与历史是否支持所需条件控制 |
| Continuation Q | 全局均值/方差NDU可改写为固定两外层标量的终局二次效用问题 | 增强信息状态及共享权重策略族是否允许合法Bellman拼接 |
| NDU 价值控制 | 固定law终值编辑的凹性与端点原生比较已通过；新增28项原型检查全部通过 | 联合矩原生验证、真实费用/payoff绑定和外层全局求解 |

这些是对编辑可达范围与信息需求的定位。尚未把人工反例或理想头部诊断认定为当前真实checkpoint六个模块各自的已证缺陷。

## 8. 全轨迹 NDU：精确矩、全局目标与信息状态

原12项联合矩检查包含6个成功例、6个预期拒绝和12条独立终止路径。相同吸收概率与相同平均成本仍可能给出9/4与1/4两种方差；循环Reset例的均值3/4、二阶矩27/16、方差9/8说明仅缓存平均等待时间不够。

R45新增28项通过：13个精确根式比较、3个固定law终值编辑、12个预期拒绝。固定P/B及收益/终止联合核时，终值g的均值是线性式，方差是由联合协方差决定的二次式。sqrt(Delta+Var)可写成增广向量的范数，因而该明确控制域的NDU目标是凹函数；不能仅以“方差凸”推出这个结论。改变policy、belief、Reset法则、收益单位或真实费用后，旧矩缓存需重新绑定。

对beta>0、Delta>0、R属于L2，令
\[
J(R)=E[R]+\beta\Delta-\beta\sqrt{\Delta}\sqrt{\Delta+\operatorname{Var}R}.
\]
精确恒等式为
\[
J(R)=\beta\Delta+\sup_{m\in\mathbb R,t>0}
\left\{E\!\left[R-\frac{\beta\sqrt{\Delta}}{2t}(R-m)^2\right]
-\frac{\beta\sqrt{\Delta}}2\left(t+\frac{\Delta}{t}\right)\right\}.
\]
固定策略时等号点为m=E[R]、t=sqrt(Delta+Var R)。策略与(m,t)的sup可以在同一个乘积集合上换序；这不证明外层坐标上升全局收敛，也不允许把共享权重族随意扩大成逐状态自由动作族。已给出两个确定收益策略的反例：每个坐标子问题都精确，仍会停在次优值。

固定(m,t)的内层Bellman需要累计收益z。收益完全观察时可使用(belief(state),z)；历史费用也有隐藏部分时一般需要joint belief(state,z)。全局m,t不能逐节点改成局部风险偏好再拼接。

最小Reset反例：先观察X=±1的公平历史收益，然后当前物理状态被压为相同值；后续收益Y只能取±1，R=X+Y，beta=4、Delta=1。保留X的控制Y=−X得到恒定R=0及J=0。任一不携带X的当前状态策略满足J≤5−4sqrt(2)<0。加入收益记忆后，线性权重−1即可实现该控制。它严格说明信息不足时，无梯度编辑与BP有共同能力边界；它不是当前金融checkpoint的实测提升。

[固定law终值编辑推导](ndu_terminal_programming_v1/FIXED_KERNEL_TERMINAL_EDIT_THEOREM_ZH.md)与[全局两标量及历史反例](ndu_global_variational_v1/THEOREM_ZH.md)给出完整条件。新的宽整数联合矩接线源码继续推进，尚未计为实际原生执行。

## 9. 论文与仓内已核版本的交叉判断

此前定向仓库读取固定到hepta-private-ci的db55fb912fe1f300531ed2af961c67f3a486325d，涉及四条主线；不将四份文档读取写成全仓最新实现审计。HeptaRuntime查询头为0625f5ce50d15d9442e49bd4a8ef78227c1c9793，本轮实际native资格仍绑定329f2fa161091262ae6f24bff91256a66047e4f5，不能把仓库新HEAD自动等同于已执行runtime。

- [clock/memory/capacity](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55fb912fe1f300531ed2af961c67f3a486325d/research/hcsn_clock_memory_capacity_20261231/README_ZH.md)：给出离散容量目标与稀疏时钟结构。相关界的复用需要相同身份、空cell或真实历史回放，容量变化本身不等于新任务增益。
- [多观测参数场](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55fb912fe1f300531ed2af961c67f3a486325d/research/hcsn_multi_observation_parameter_field_20261231/THEORY_ZH.md)：有限proper策略、转移缓存和策略改进给出可验证结构；belief／reset法则改变会使旧缓存失效。
- [整数mass Bellman](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55fb912fe1f300531ed2af961c67f3a486325d/research/ndu_mass_bellman_20261231/THEORY_ZH.md)：已有加性目标下的exact值、rank及动作对应。不能直接替代全局均值－方差NDU。
- [干细胞直接权重研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55fb912fe1f300531ed2af961c67f3a486325d/research/hcsn_stem_weight_programming_20261231/HCSN_Direct_Weights_Research_20261231_ZH.md)：既有1536记录、768独立mirror pairs。hazard从0.3改0.25的12个F32编辑修复8例并破坏8例，总正确数仍1362；高hazard分组退化、采用门未通过。其95次native属于该既有运行，与R44三字段24次及R45端点32次分别记账。

最新一手论文及复现材料的共同启示，是把“给定语义的参数编译、既有功能修复、数据拟合、陌生任务能力”分别检验：

1. [When Agents Can Rewrite Model Weights, v2](https://arxiv.org/html/2612.44245v2)：2026-12-29版本。报告规则遵循与被破坏功能修复的改善；MATH500的50.0到51.1不足以单独建立普遍推理能力提升，重复搜索与发布分数也应区别。允许forward与局部线性代数并不等于模型无需数据、计算或验证。
2. [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)，2026-12-29：给定程序语义到权重的编译路线适合Hepta解析结构，但不能自动识别任意checkpoint内部机制。
3. [A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)，2026-12-30：读取、写入、拟合与跨模型迁移的成效不能混为一谈；本报告不把它转换为无需梯度普遍优于BP的结论。
4. [Alan Turing Institute复现](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights)：同设置复现、新任务泛化与模板信息的作用需要独立对照。
5. [ALTER作者材料](https://lzrbit.github.io/ALTER/)：流程包含LoRA训练后再闭式编辑。本项目已有相关闭式组件复现，未宣称完成全部agent基准或将完整流程写成零梯度。
6. [REA工程参考](https://github.com/morluto/rea)：工具、假设检验和反馈组织可借鉴；其工程存在不证明金融模型权重编辑收益。

本轮Hepta直接解算与signed诊断属于结构已知的受控复现／扩展。GPT负责提出可核验假设、组织源分析与编辑程序；可行性、数值语义与实际收益由独立计算和原消费者给出。

## 10. 资源、CI与交付

通过HeptaRuntime正常账号入口，sunfo的Colab inventory已返回authorized：FREE tier，当前0个runtime，STANDARD T4/CPU和V5E1可申请。该观察不等于已分配GPU或已完成训练。旧tomas提交的UNKNOWN没有重放；Kaggle的401未通过换凭据或绕过授权处理。新的资源匹配训练对照应走正常的私有输入通道，避免混入原固定CPU算术资格。

仓库提交82a4d7bbe71064062ba85d79bc3c0f8deb19890e修复两个已独立审阅Rust源的过期身份绑定：一个是明确crate import，另一个是等价的线程创建收集写法。原7个漂移/缺失/错profile等回归测试全部通过，并核对15项正向offline union；没有删除门或改成任意源均通过。实际NDU bridge和v8-canary CI已成功；native owners、architecture和blocking-ci仍按各自状态保留，CLA启动失败未冒签解决。

私有Library保存完整精确对偶结果、NDU原生RESULT/退出原件、原型/源码包及已收到的Native379块。含SDK capability或其他应用资源细节的原件不进入公开研究目录。主仓保存源码、数学推导、去敏实际摘要、原始终态身份和可复核清单。

## 11. 接下来的具体完成条件

1. 以新精确负界与统一舍入界对接原消费者，核验四条正truth支持行的原字与真实归约前提。
2. 在实际checkpoint上定位状态/历史信息，提出改变encoder或记忆cell的有限候选；保留原保护并冻结新的独立评价集。已经暴露的320项不再充当盲测。
3. 修好并核验Pocket采集链，取得成熟的forward观测，绑定实际被服务消费的checkpoint；组件测试成功不替代在线收益证据。
4. 将已验证联合矩方程接入HIA宽整数原生层，继续绑定First-Passage、Reset、费用和终值可控性。
5. 完成资源匹配的优化训练基线与直接编辑比较，报告原joint主分析、困难分组、耗时和算力，保留退化结果。
6. 完成全量原始字节保管、有效CI和正向质量采用路径。已有的隔离编辑/拒绝/回滚与有限算术执行是组件结果。

严格负界已经闭合“在原signed12预算域内继续训练能否全部修好30条”的问题，答案为不能；当前优先把算力用于改变信息/表示与目标接线。新的真实模型收益、完整自主HIA WSP以及所有blocker闭合仍待实际结果。
