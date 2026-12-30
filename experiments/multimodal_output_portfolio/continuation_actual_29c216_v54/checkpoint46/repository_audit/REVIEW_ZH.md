# main 2d7c → 025e：完整树差分与定向语义审计

## 结论

固定比较提交 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b` 与 `025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d`。本报告不宣称后一个提交一直是最新 HEAD。

本增量确有一次 Copy15 图像/视频有限目录、冻结模型实际输出和 owner 生命周期资格，以及一个已完成 native 功能对照的 HIA 六整数生成准入谓词。新增条件校准定理和 Copy15→5 剪枝证明/提案，尚无相应新校准数据或剪枝运行。

没有新增共享 W/真实 encoder 的 NDU 反向训练，没有实现随中间观测更新的动态份额 actor，也没有完成全参数或自然输入真实条件律上的全局 NDU 训练。Copy15 四组实际净值差全部为负；HIA baseline/candidate 是同一产物、outcome=unchanged、无 adoption。不得把功能 PASS 解释为优化收益。

| 项目 | 已有证据 | 尚未得到的结论 |
|---|---|---|
| Copy15 | 15有限计划、冻结模型输出、付费 native、11实际路径、owner拒绝与恢复 | 真实条件校准、参数训练、正净值 |
| 条件校准 | 有限 cell/plan 同时界、误差传播、选择遗憾定理 | 新独立 capture、实际误差/coverage |
| Copy15→5 | 具名 box/费用/同owner/耦合/可行条件下支配证明 | 剪枝执行器、费用实际下降、完整retained容量资格 |
| HIA | 六u64、16案例、native/VM、三项限定claim | 四轴owner原子扣费、epoch/state完整集成、性能收益 |

本任务只进行固定 Git 公开原件读取、本地字节/AST/保存整数与 Fraction 算术。没有运行项目函数、原 checker、模型、native、VM、根求解器，没有 H 调用，没有 Git 写入/refs，也未访问密码学研究内容。

## 1. 全量元数据差分

原 compare 的 ahead 68 commits / 300 files 被截断；本审以完整 tree 补足。

| 对象 | 身份或结果 |
|---|---|
| 旧 root tree | 7049ddd4ddc489e5aa4970860257452804267fb8 |
| 新 root tree | 40b846325699923ad7128ee37512cd3313a78937 |
| 相同 codex-rs tree | 899b9ba2c526fecd19c99c462736d79f7cbf3166 |
| 旧 research | 98ba230f317d6cb4ca2b946a2cdc455405600c12 |
| 新 research | 00bf2752fbe35e94a7f06fa831944b318cdc9069 |
| 新 NDU 子树 | d5c717b1f42e49d2e5c43a41a38b76b70f79c889 |
| 全仓路径 | 36,886 → 37,918 |
| NDU 子树路径 | 8,031 → 9,063 |
| 变化路径 | 1,035，含目录 |
| 非目录变化 | 882，全是新增；零既存修改/删除 |
| 新增分组 | calibration 10；HIA 65；natural_inputs 807 |

56个 root 子项仅 research 变化；173个 research 子项仅 ndu_portfolio_continuation_20261229 变化。独立按 mode/name/SHA 重建核对5,113个 Git tree 对象，包含 root。codex-rs、tools、WSP/HCSN 等其他顶层树均同字；这对提交没有生产核心 ABI 增量。相同树不等于其全部函数已证明正确，本审没有重复扫描相同正文。

完整原件见 FULL_TREE_SUMMARY、CURRENT_FULL_PATHS、FULL_PATH_DELTA、CURRENT_TREE_OBJECT_VERIFICATION。完整路径索引不等于882正文全审，也不等于全仓语义全审。

## 2. 实际读本和独立保存关系

选读277路径、249个不同Git blob，全部固定提交获取完整响应并核 byte length、Git blob SHA1、SHA256，再对完整tree。原封套在 originals/files，解码原字在 files。u64未经过JS数字重序列化。

全文语义范围：calibration四文稿；pruning三文稿；Copy15全部11个非空核心与qualification全部非空Python；实际transport五件；HIA谓词、方法/owner集成与实际说明、完整读报器和独立公开审计器。实际JSON依具体字段关系核验，不能把每个嵌套记录自动计作人工语义审过。READ_SCOPE逐路径说明，SOURCE_LOCATIONS记录源码定位。

45个已取Python只作AST，不import。独立CHECK_SAVED_RELATIONS.py只消费保存原件，3345项最终全通过；无新模型值、根、sqrt/exp/log。它第一次将 missing_unique_blobs 空列表误当整数0，唯一本地元数据检查失败；原源码/结果及单行更正保存在 provenance/local_metadata_schema_correction_v1，随后精确空列表检查通过。没有改变任何上游实际或输入。

## 3. Copy15：实际推理资格与负收益边界

### 3.1 入口和数学范围

copy_catalog.py定义image∈{absent,learned,copy}、video前缀k∈{0,…,4}，共15计划、8生成slot。copy_graph.py序列化原费用/法则；copy_selector.py::CopyConditionalSelector用同一已付费过去query，最多3组×5计划调用原native。copy_decision/admission/session绑定owner/frontier、generation/epoch/revision/state、四轴资源和支持动作。copy_image/video实现实际输出。

图像copy是同owner显式分支，目标为已观察同capture第3帧；视频第4–7帧仍由旧冻结模型生成。copy无神经调用不等于零总费用，仍有raw/clone/owner/output。copy_selector明确 no_intermediate_external_observation=True：开始时选有限开环计划，然后按slot/progress执行；不是观察新事件后重算连续份额，更不构成DS动态share或共享actor训练。

### 3.2 实际和费用

ROG唯一实际job `1a2c69eb8f4-49c7-21210`。公开运行/监督器/qualification记录成功，本次没有重跑。

| 实际记录 | 数值 |
|---|---:|
| 完整路径 | 11：4 NDU、4 direct、2强制功能、1恢复 |
| native尝试/成功 | 16 / 15 |
| 预登记 malformed native失败 | 1 |
| 神经调用 | 91 |
| dense MAC / events | 25,169,408 / 5,212 |
| 逻辑输出字节 | 572,032 |
| train updates | 0 |
| qualification gates | 16全true |
| post-seal Decimal根 | 2538=2340+198 |

positive_advantage_required=false：功能、来源、费用与失败路径通过不是优于direct的门。参数digest和training/requires_grad flags前后不变，实际是冻结模型推理资格。

四个普通NDU都选copy_video4，与各自direct完整output descriptor一致；完整binding不同，不为比较而伪称同binding。

| capture | native W | NDU setup ticks | direct setup | ex-post NDU−direct，近似显示 |
|---|---:|---:|---:|---:|
| bear | 166846 | 1466846 | 1100000 | −0.00004433440652946 |
| blackswan | 167296 | 1467296 | 1100000 | −0.00004437860570989 |
| bmx-trees | 162716 | 1462716 | 1100000 | −0.00004393336041890 |
| scooter-black | 165480 | 1465480 | 1100000 | −0.00004420145420966 |

原完整十进制见QUALIFICATION/TERMINAL_AUDIT及SAVED_RELATIONS。估计setup advantage也四项负。相同生成输出加额外付费决策/cleanup，未显示正净收益。

原native receipt.native_completed_work为null；成功VALIDATION以完整input/output SHA给actual W。本审分开核，不把receipt回填或失败工作量推定0。

### 3.3 独立数值核验与数据范围

原q_numeric在selection seal后以Decimal100位、每根280迭代重算，5case×3组=75plans、2340根。q_score独立终末评分再198根。它们不反馈选择。

本次只解析保存十进制为Fraction，核1725条state/action参考值在保存区间中、75plan关系、保存residual最大值和原流pin，没有重新求根。这不是primitive全域向外舍入证明；原formal_float_error_bound_claim和formal_full_setup_interval_claim均false。

cell law来自旧train-label bank，排除当前capture并保留同capture视频误差协方差。它不是新独立calibration，true_conditional_model_error_bound与full-past bound为null。当前capture的ex-post payoff不是总体条件律。

### 3.4 生命周期和持久化范围

BUILD_RUN核133冻结源、35输入25,458,304B；旧授权历史不作为新执行授权。RUN_COPY create-only、AS16GiB、单CPU，内部540s/科学树600s/外层900s。Linux subreaper要求owned树到ECHILD后才读成果；未知quiescence不准收成果。

观察本PID在2GiB cgroup、1CPU quota，不自动证明所有可能外逃进程的整体硬帽。retention为普通文件及公开allowlist副本；inclusive 1GiB帽是事后核验，不是filesystem写前配额。未知内容保留私有，未删除。

文件fsync/readback不等于全部目录项及监督器receipt的断电持久化定理。完整实际取回不能扩张为任意crash全量无损保证。已覆盖raw-before-admit、20owner/37接口拒绝、模型/原生已付费失败、exit77/78双恢复；新PID和epoch、不重新规划，仍只资格声明的路径。

### 3.5 规范main不等于实际source闭包

实际冻结133相对路径对当前完整tree：53同blob、80规范路径缺席、零同路径异字。见CURRENT_VS_COPY_ACTUAL_CLOSURE。

例如copy_session导入joint_real_forward_v1.joint_bridge、joint_state_v1.joint_owner、shared_capture_conditional_data_v1.capture_registry；其中依赖规范路径缺席，但实际science_repo快照有身份。q_score也依赖conditional_data和旧qualification_reference。

这是部署边界，不推翻原冻结actual。新运行须完整执行快照或显式新闭包，不能凭11核心文件/入口存在宣布main可运行。本审未取私有模型、raw、SQLite、ELF，不把descriptor当正文。

## 4. 条件校准：常数成立所需域与缺失实验

全文审CONDITIONAL_CALIBRATION_THEOREM及范围文稿。下列条件不可删：模型、K计划、C个cell/分箱先冻结；独立单位为capture，每capture保存全计划向量；n_c=0不支持；条件IID或明确替代集中条件；payoff∈[−D,0]，前序为指定确定性continuation链。旧开发bank不能追认为独立校准。

令 e=sqrt(log(4CK/ζ)/(2n_c))。两个归一矩分别Hoeffding并union bound，4CK常数正确：
ε_mean=D min(1,e)，ε_var=D² min(1/4,3e)。
3e由二阶矩e与均值平方2e组成，D²/4是方差共同范围。必须同时覆盖全cell/plan，才可看数据选计划。

对指定 h_j(u)=u+Δ_j(ρ_j u+λ_j logcosh u)，ρ_j>λ_j≥0时，逆Lipschitz α_j=[1+(ρ_j−λ_j)Δ_j]⁻¹。8生成slot加setup给乘积A。risk对方差Lipschitz为β/2，终末误差A(ε_mean+βε_var/2)，不能额外多乘Δ。每个费用位置误差乘对应前缀逆算子再求和。

有限选择遗憾≤2R+ξ；baseline严格改善充分门须扣双方误差。样本界中τ−2η−ξ必须正，未分离不等于下降或成功。这不是全网络参数、动态中间观测策略或所有自然状态的uniform证明。

TV采用sup-event定义，均值Dt、方差保守3D²t一致；压缩误差未知不可置0。报告事件H依样本时只知P(Eᶜ∩H)≤ζ，条件失败率一般ζ/P(H)，不能保留ζ。压缩、相关样本、记忆过拟合反例有效。

新增只是定理/范围/审阅，没有collector、独立n、实际coverage/error或新训练。后续应先冻结计划/分箱再取独立capture，保留同capture全计划对应；旧四案例不是总体概率证据。

## 5. Copy15→5：条件支配成立，尚未实施

全文审支配证明、实施提案和README。条件是同owner、同video coupling/前缀、完整可行性、指定payoff box/费用；不能直接搬给外部direct，也不能将省掉神经调用当零总费用。

Φ(Y)=E[Y]−β(sqrt(1+Var(Y))−1)，有限原子导数为
p_i[1−β(y_i−μ)/sqrt(1+Var(Y))]。
本box βM<1给所需坐标单调性。原F64参数及有理解释固定；ρ=4λ、β=.1、M=4、R=1/32是具名域，不是任意NDU。

d=(1+ρ+λ)⁻¹、C=(1+ρ−λ)⁻¹、S=10¹⁰。
learned→copy slot0/1费用减少3924640、1583680，严格下界
d·3924640/S+d²·1583680/S>0。
即使learned图像误差0仍有费用优势；learned floor误差不恒定，原证明以单调性处理才成立。

absent→copy终末改善1/2，slot1费用+131360、slot7费用−100000，保守下界
d⁸(1/2+100000/S)−C²·131360/S>0。
但absent可行不推出copy可行，例如output预算0。四轴、操作数、target及耦合要先过门。

明确缺口：PaidQuery没有足以证明retained容量的字段；4MiB owner保留帽不能从MAC/NN/events/output四轴推出。原提案正确列为待补，不能绕过。

actual仍全15计划计算、catalog_pruned_for_dominance=false。“3组减至1组”是设计调用数界，不是实测W/CPU/净收益。须新input/group身份、omission certificate、解析支配与原native值分栏、新saved consumer和actual，不能把原15计划改名5计划。

## 6. HIA：实际native必要谓词与接口限制

admit_generation.hepta仅一个无副作用函数、一个block、18整型操作；六u64→u64：
1≤requested≤15；available≤15；requested&available=requested；
1≤cost≤remaining；expected_revision=current_revision。
本次只以保存输入整数核布尔关系与四路实返，没有运行Core/native。16case含最大u64与最大值−1，任意精度原文保留。

唯一evaluate job为1a2c68269f6-49c7-20c53。新context900s总wall、10s native、256MiB、1candidate、0tokens；旧300s E_HIA_BUDGET与未知调用数仍null。

| 事实 | 保存结果 |
|---|---|
| native artifact | 13720B / b5dbe652ea44175aff4410415b74e4a70439df4825022726ddbda1f83471e5e1 |
| canonical Core | 2659B / b921f9f40ca8e26561e0d1857b1c6d9f2acd1a526246cc8e544d5c39a16c92d6 |
| baseline/candidate | 同artifact |
| native / VM | 各两侧16，共32 native＋32 VM，另计 |
| objective | artifact_bytes，两侧13720 |
| outcome/adoption | unchanged/false |
| 条件 | 1rep、0warmup |
| native调用和 | 99663ns |
| native子进程wall和 | 424812868ns |
| VM子进程wall和 | 1002514814ns |
| reference_wall另字段 | 1003749960ns |

VM两层差1235146ns；旧读报要求相等的AssertionError、旧source与patch均保留，不猜归因。嵌套成本不重复相加，单次FFI时间不是速度收益。

公开完整core/native verification可核三claim：core_admission、encoding_check、lowering_refinement，均proved、均无global_safety或执行授权。较早独立审计只见core投影，后续retained_artifacts_v2补完整receipt；本次已读原字，两个审阅时间范围分开。

同实现重发射逐字相同不能排除共同实现错；独立machine refinement限定unsigned scalar acyclic Core/x86_64 ELF模型与caller/loader/solver假设，不证明整个HIA语言/硬件/并发/侧信道/资源。未重跑SMT、未取回/装载ELF。

六参数谓词缺四轴向量、epoch、state digest、binding、pending/committed和原子debit。owner restore可以epoch变化而revision不变；revision等式不够拒绝旧owner。原addendum保留此缺口，未production adoption。

原私有账本7470历史项，公开只有任务request/context投影；本次不取私有全账，不声称独立重读它。external/model/discovery unknown仍null、full_search_cost_complete=false；后续读回也不在旧快照成本中。

这不是本线程225/340抽样、Q97 actor、动态份额或浮点NDU内核，只是窄整数前置谓词。

## 7. 对本线程研究定位与下一步

主线实际价值是把观察图像copy置于同一owner有限目录并核输出、费用、生命周期/恢复。四个结果说明全目录付费选择尚未打败direct，后续需有来源的剪枝和校准，不能从功能PASS跳到净收益。

既有frozen身份和准入不因新增文件自动失效或升级。B/sharedW/联合law/DS的输入、target、action graph、预算与费用不同，不能直接横比这里负4.4e−5和其J。新校准定理不能补当前自然条件律误差；Copy15开环选择不是动态actor/连续份额；HIA谓词要完整owner事务和实际adoption才是线上集成。WSP/HCSN和核心ABI本对提交未改，不据目录出现重跑旧科学。

最短可比新增实验：新同owner剪枝前后功能/成本对照，先补retained可行性，保存15原候选全值和省略证明；另做独立capture确认。方法选择、数据选择、成本收益分开准入。

## 8. 完整交付与保留未知

READ_SCOPE、SOURCE_LOCATIONS、SAVED_RELATIONS、CHECKS、FILE_MANIFEST及全部原封套/选中解码正文组成交付。Copy公开map683行均核tree大小，其中136正文在本次选读范围内全字SHA；不能把683或私有payload全部计作本地已读。完整包不含未取回的大模型/媒体/SQLite/ELF/全账。

仍未闭合：
1. 独立calibration及真实full-past同时误差。
2. 剪枝实现、retained资格、新成本actual和独立reader。
3. main规范路径完整Copy15部署闭包。
4. encoder/sharedW/actor同目标训练与hard endpoint改善。
5. HIA四轴/epoch/state原子接入、adoption及任何净收益。
6. 私有raw/model/ELF/fullledger的本次独立读取。
7. 通用finite-JSON、任意失败全量持久化、整个机器资源普遍保证。

未知不由局部PASS、文件数、论文或本次关系检查数替代。


