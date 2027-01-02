# Hepta Neuron / HeptaTrader Weight-Space Programming — R43

日期：2027-01-01（America/New_York）；执行机的原始 UTC 时间戳另行保留。

**本轮将“优化后收益不足”推进到了具体结构冲突：放开四条近镜像错误保护，以及放开全部22条错误保护，得到相同的严格负最优分类间隔。剩余障碍的正对偶支持只涉及7个非负系数、5条保留的正确动作保护和第109个目标。原生HIA的固定21案例也已完成实际验证。**

当前没有新的真实金融NDU改善结果，生产权重采用与真实下单均为0。DIRECT、BP和SELECTED三字段的完整原生事务验证正在处理独立复核发现的lease释放重放缺口。研究、源码、失败记录、数学结果与实际执行结果分别保留，可从[机器状态](CURRENT_EVIDENCE_STATUS.json)、[完整文件清单](ARTIFACT_MANIFEST.json)和[私有原件索引](R43_PRIVATE_CUSTODY_INDEX.json)追溯。R42原文与状态逐字保存到history；原始链接位置见[历史引用](history/R42_REFERENCE.json)。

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

第109条受到保留正确行为与非负表示的结构冲突约束。只放开错误保护不足；只增大预算也不能消除这条不含预算项的负上界。正在将稀疏恒等式展开为独立的12个系数与常数核验，并计算第108条转移界。

正对偶支持不是不可约冲突集，未证明五条保护各自必不可少。删除正确保护可能以回归换修复；允许负系数改变表示与物理成本含义，必须重建正确预算。不能扩大参数域后仍声称解决原问题。

实际任务1a2d6850b64-2493-1e81 exit0，输出完整持久、终态确认、worker回收。2次新LP、2次新独立KKT、1次原解KKT全部完成；最终CPU2.617649秒，外部收尾前墙钟3.217418秒。53条journal均已持久化，源、运行时、输入前后身份一致。RESULT为24,970字节，SHA256为1d6fc80f1351ea7306fb45d02ae5b2f63c40e2725f6bcf7099cf2228cdc76a55。

### 保留并修正的失败

V1在独立输入检查阶段因ORIGINAL354_ROLE_SIGN_INDEX_MAP失败，原KKT和新LP调用均为0。源码误把静态行归为单一角色；实际分区是selected_static_truth 8条、correct_static_old_sign 90条、dynamic_old_sign 256条。

V2只修正该角色核验与新执行身份，原数学行、目标、预算、起点及另七个执行模块不变。V1失败与V2成功均保留，未覆写或把失败计入有效实验。

证据：[V1源码](guard_release_lp_v1/)、[V1失败](guard_release_lp_v1_actual/)、[V2源码](guard_release_lp_v2/)、[独立复核与准入](guard_release_lp_v2_review/)、[V2实际结果](guard_release_lp_v2_actual/)。

## 4. 原生HIA：固定算术验证已完成，真实字段事务继续修复

原original379 Core的部分必经静态操作下界超过官方10M fuel。优化保留原gamma99、完整TINY、parent成本、输入输出ABI和2432位整数范围，使用2³²基数的76个u64 cell、系数缓存和精确进位。带余量静态上界9,218,350低于声明9,250,000与官方10,000,000；实际执行单独检验。

本轮固定21案例已实际完成：

| 项目 | 结果 |
|---|---:|
| 编译 | 2次 |
| VM / native调用 | 42 / 42 |
| 独立参考检查点 | 177,500 |
| VM/native buffer一致性比较 | 78 |
| 独立完整输出哈希比较 | 60 |
| 状态检查 | 84 |
| 完整native backing | 78份，13,695,760字节 |
| 完整stdout/stderr流 | 8份 |
| 只保留前缀的流 | 0 |

任务1a2d6438495-2493-18cf exit0。外部收尾前墙钟119.242378秒，固定SDK240秒、owner244秒、外部245秒与10M fuel未变。所有目标子进程已知终止并回收，源码与运行时后验身份一致。不支持输入的中途scratch输出被丢弃，没有冒充等价结果。

这关闭的是冻结算术案例的执行和证据保全缺口。该任务没有执行真实原354行，也没有进行真实参数的完整owner事务。完整归档含283份原件，ZIP共288成员，全部CRC、SHA、源文件前后身份已核。1,586,433字节的Native379_Fixed21_Complete_Custody.private.zip已入Library；公开仓保留安全汇总与索引，SDK能力原件留在私有包中。

### 三字段实际事务

已固定DIRECT、BP、SELECTED三份各384字节参数、原Stage A与原owner587存档。计划通过正式API创建新私有guard context，检查原379约束，对每字段执行acquire、原生编辑、独立验证、强制工程拒绝、原生逆编辑、活动字节及epoch读回、release。24次native、3份完整参考、53,250检查点、22个原始runner返回均预先固定。工程拒绝用于测试回滚，不能当作质量失败或正向采用。

独立peer在科学前发现实际缺口：两个finally都可能调用release_if_safe；第一次release_slot抛错或返回畸形时，第二次可能再次释放。旧49件源码仅完成字节staging，科学和metadata调用均为0。

修复要求调用前登记release_attempted；不确定结果保留UNKNOWN/RECOVERY_REQUIRED；后续finally不得重发release。新版本使用独立冻结与执行身份，保留旧源码和失败复核。数学、字段、预算和24次native计划不扩大。

当前HIA原生部分覆盖算术guard与参数owner目标执行，控制和证据编排仍包含Python工具。整个子系统全部迁移为HIA原生仍未闭合。

证据：[固定21源码与运输](native_original379_fixed21_v1/)、[实际安全汇总](native_original379_fixed21_actual_v1/)、[三字段V1复核发现](native_real3_v1_review/)。

## 5. Pocket4：当前没有训练job在跑，服务启动链存在明确阻断

最近完整只读观察为HOLD_NEW_TRAINING_FORWARD_WINDOW，RUNNING0、COMPLETED114、FAILED2、ADMITTED0。当次来源显示可用内存约2.81GB，低于8GiB门槛，同时受训练/forward窗口约束；本次没有再次报告PSI阻断，不能沿用历史状态。

有效训练配置与guard源身份已核。每个新job从配置parent目录加载并新建AdamW；同一job内四个epoch连续。注册adapter标记trained、generation3，并不证明当前服务已消费它。owner登记中的connected=false是源码常量，也不能当作一次连接失败返回。

新只读任务1a2d68f0ef9-2493-1f50限定六个unit、最近30分钟过滤journal和少量源身份，得到：

| 观察 | 实际结果 |
|---|---|
| execution.service | activating / auto-restart，退出码6 |
| 窗口内执行拒绝 | IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID，59条 |
| 窗口内网关拒绝 | TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT，7条 |
| gateway.service | active / running |
| tools.sock、supervisor.sock | 不存在，路径stat为ENOENT |
| execution.sock、events.sock | 存在 |
| launcher与两个生效binary | 完整SHA与已存身份一致 |
| connect、服务更改、凭据或账本读取 | 均为0 |

三个只读子进程全部回收，任务exit0，完整stdout27,401字节，SHA256为d0d1c73f866d08ef65bb69dc234b8f75ebb41efd3cb44b8c54aaa8207cbd1494。观察不是多文件原子快照，journal也不是完整历史。

记录把执行服务重启恢复拒绝、网关就绪超时与工具endpoint缺失联系起来。正在沿对应源码定位校验分支，保留原经济校验语义；当前具体经济记录原因仍UNKNOWN。当前没有真实connect的errno，不能把路径ENOENT当作此前每次SOCKET_CONNECT_FAILED的实际errno。原实现还会把setup、fcntl、connect、poll等阶段合为同一错误，诊断补丁需分阶段保留错误码。

Pocket scorer3的旧32TRAIN/40ACT结果中，原始、ridge、BP64的Brier约0.794982584、0.794974368、0.794981377，hits均9、ACT均0。目标与计算未匹配，不能排名方法。72条ACT的完整参数与尾部原件已齐，真实GEMM、激活和全执行误差仍需绑定。缺失的新成熟标签不能写成零标签或有效新样本。

证据：[本轮诊断](pocket_r43_diagnosis/)、[checkpoint与后端观察](pocket_current_backend_metadata_v1/)、[72条ACT分析](act_captured72_actual_v1/)。

## 6. 六类权重问题的定位与下一步

| 层次 | 当前证据 | 下一项可检验修改 |
|---|---|---|
| 状态表示 | 固定12维非负表示存在严格负上界 | 从稀疏冲突确定新表示方向，重新定义物理成本，保留原标签与主分析 |
| First-Passage / Reset | high_hazard原joint中current和编辑后均22/32，parent为24/32 | 绑定首达、reset、停止与共同轨迹，区分状态缺项与读出缺项 |
| Call / Put双通道 | 不同优化产生相同动作；非负系数与正确保护参与具体冲突 | 在通道语义、费用和对称性条件下做结构消融 |
| Belief | 边际或独立化设计得分不能替代原joint表现 | 保存belief联合状态、转移和校准统计，分开检验表示与读出 |
| Continuation Q | 静态分类margin和平方目标不含完整continuation payoff | 在同一执行图上形成后续价值和停止条件目标 |
| NDU价值控制 | 全轨迹数学路线已有，真实联合payoff改善未验证 | 绑定费用、reset、停止、终值，检验全局目标或有效下界 |

后续项是研究任务，不是已观察到每类权重损坏。解析算子通过单元验证也不自动识别端到端原因。

## 7. 全局NDU与原生WSP的数学连接

目标J(G)=E[G]−βΔ(√(1+Var(G)/Δ)−1)，Δ>0、β≥0。有限二阶矩下，已审连续性界为：

|J(G')−J(G)|≤√(1+β²Δ)·‖G'−G‖₂。

共同轨迹在首次动作分歧前一致，分歧概率p、payoff范围R给出R√p的轨迹误差项。费用与首达/reset改变轨迹时，必须重新绑定。令k=β√Δ，则：

J(G)=sup_{s>0,m} { E[G−k(G−m)²/(2s)] − k(s+Δ/s)/2 + βΔ }。

对基线G₀取m=E[G₀]、s=√(Δ+Var(G₀))时取等。固定m、s后，真实联合轨迹上的代理期望提高，给出相对基线的全局J改进下界。期望必须包含完整策略、成本、停止和reset；当前静态分类LP不能代替它。

WSP闭环应绑定模型语义及输入/运行时身份，用解析状态和因果消融定位参数块，在明确可解域生成编辑，独立验证约束和数值语义，再以原始消费者及全轨迹目标决定原生采用或回滚。GPT提出可核验假设与程序，语言确信不能替代数值行为。完整“自主理解任意checkpoint、全局最优修改、无需训练普遍提升”的系统尚未实现。

证据：[联合轨迹与NDU方法](global_ndu_dag_source_v2/)。

## 8. 最新论文及适用范围

本次已核一手材料：

1. [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)，2026-12-29：给定程序语义确定性编译到权重，支持解析结构到参数路线，不等于识别任意既有网络的电路。
2. [A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)，2026-12-30：系统检验写入、读取及迁移；已核材料的数据拟合仍低于BP，teacher/student迁移困难。
3. Alan Turing Institute的[Replicating Weight-Space Programming](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights)：同设置复现与新任务泛化应区分，权重解码、数据模板和理解任务不是相同证据。
4. 作者[ALTER](https://lzrbit.github.io/ALTER/)材料：先训练LoRA，再闭式编辑。本项目复现相关闭式组件，未将全流程宣称零梯度，未冒称完成完整agent基准。
5. [REA](https://github.com/morluto/rea)：可借鉴反向工程agent的工具、假设检查与反馈组织；仓库本身不证明权重编辑提高收益。

本轮精确QP、KKT、原生算术及真实字段工作是Hepta解析结构可验证编辑的进展，仍需数据、参考计算和验证。没有证据支持只把大量浮点数交给GPT，就能普遍理解并最优修复模型。

## 9. 云资源、CI与保管

优先沿原HeptaRuntime云身份恢复。原Colab保留submit_attempts=1，未重提交或换key。正常读取1a2d64f8abc-2493-1a02 exit2，报告fixed_cloud_runtime_no_longer_exists / IntegrityError；原30条阶段记录身份链与成对事件已核。错误不能替代provider停止回执，原任务未擅自标为停止或重放。

Kaggle qiqian readiness 1a2d65c42ec-2493-1b0c exit4，刷新HTTP401 UNAUTHENTICATED；ready、认证、inventory与quota未通过，计算提交0。刷新远端效果仍unknown，未改凭据或绕过认证。精确小问题在云未就绪后使用ROG有界CPU执行，未用长时空跑替代研究。

HIA manifest四个源码身份陈旧，导致原consumer报Python manifest source identity differs。已核54件源文件，仅更新build.py、consumer_manifest.py、joint_module_roles.json、toolchain.json的描述身份，未改verifier或放宽门禁。修复提交8fcb091d7b848314b25fe8b02cdeebe11de59de7，本机原校验器修改前失败、修改后通过。保存远端查询中v8-canary、HIA native NDU bridge与PR工作流成功，其他仍排队或执行，CLA Assistant为startup_failure。未宣称全绿，也未代签CLA。

原三项LP的126成员完整包与固定21的288成员完整包均逐字校验入Library。两组新LP原件完整保留在执行机，打包转存继续；公开仓已有结果、清单、终态与源审查。失败、UNKNOWN和原始返回不覆写。[私有原件索引](R43_PRIVATE_CUSTODY_INDEX.json)列出字节、SHA与Library身份。

证据：[云观察](cloud_r43_reconciliation/)、[CI实际校验](ci_manifest_identity_repair_v1/)。

## 10. 当前完成边界

| 工作 | 状态 |
|---|---|
| 同目标DIRECT/BP128 | 完成，动作相同，代理目标与成本有别 |
| 原379域共同修复不可行性 | 三项精确LP完成 |
| 第108/109条及原IDEAL正确数上界360 | 精确支持计算完成，实际后端解释仍有条件 |
| 四条与全部22条错误保护消融 | 两项新LP完成，严格负最优且相同 |
| 正确保护与非负表示的稀疏冲突 | 支持已定位，独立展开与结构消融继续 |
| 原生original379固定21案例 | 实际通过，完整原件入Library |
| 三字段真实编辑与回滚 | 科学前发现release重放缺口，修复复核中 |
| Pocket训练/服务链 | 窗口、内存与启动拒绝已定位，服务恢复未闭合 |
| 新盲样本、完整费用、金融NDU改善 | 未完成 |
| 全HIA自主WSP子系统 | 局部组件已实现，完整闭环未完成 |
| 云可用性、原任务终态、完整CI | 按实际错误继续处理 |

后续以具体冲突、原始执行图与真实消费者改善推进。未声明所有blocker闭合，也未声明连续20小时研究已完成。
