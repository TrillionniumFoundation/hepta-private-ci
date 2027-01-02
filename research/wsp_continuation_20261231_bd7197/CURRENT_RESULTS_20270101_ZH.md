# Hepta Neuron / HeptaTrader 权重空间研究：R29 持续工作记录

**更新：2027-01-01 19:20（America/New_York），对应 2027-01-02 00:20:37 UTC。本轮继续执行推导、真实权重恢复与正常 Colab 实验。全部 blocker 尚未闭合；没有把后台运行或单个长实验计作完成连续 20 小时研究。**

## 实际候选权重已恢复，原消费链验证继续推进

新的固定恢复任务实际退出 0。它使用原两参数投影和已固定的 τ=1/2，执行 24 次 nearest-even 参数量化。两组 payload、NPY、NPZ 共六个文件的哈希全部与原结果一致；每组 354 条完整 48 维约束通过，总计 708 条；两项相对原母模型的预算检查通过。每组改动 48 个 F32 字，原有旧特征的 48 个权重字不变。没有重新选择 τ、调用评分器或生成新样本。[实际结果](real_anchor_fixed_recovery_v1/actual/actual_once/RESULT.private.json)、[外层退出](real_anchor_fixed_recovery_v1/actual/science_outer/OBSERVATION.json)。

新运行完整 57 件已保全：Real_Anchor_Fixed_Tau_Recovery_Complete_v1.private.zip，1,260,818 B，SHA256 5231eb815d3ad679d9e576adca26812ffa1c75f19679dfc3dc9664ff4feae5b4，逐件索引、CRC、Library 保存均成功。[保存回执](real_anchor_fixed_recovery_v1/actual/CUSTODY_RECEIPT.json)。

原运行虽曾真实成功，但本地执行容器重置导致 26 个原始实际文件及 ENVIRONMENT 全文丢失；原 RESULT、TERMINAL、stdio 与外部工具回执保留。此次新任务恢复可逐字验证的参数并产生新检查记录，不能恢复旧运行时记录，不能把原运行改记为完整保全。[原保全范围](real_anchor_f32_v1/retained_original_reads/PRESERVATION_SCOPE.json)。

原 F64 C.score 后续实验源已冻结：每种表示比较 parent、current、mixed_sign_control、recovered 四种字段，预计 5,632 次原评分；核对原有六种字段 1,920 项已存评分的逐位一致性。任何差异将保存，不放宽误差后冒称原字一致。TRAIN 的 354/30 分区与既有 64 条已暴露流分别报告。该评分没有已定义的概率校准映射，不能虚构 Brier；mixed_sign_control 也不能冒充 BP。实际消费、同一 48D 域的 BP 对照和新未见数据仍待完成。

## PRIMARY12 首轮：两项 HCSN 返回，完整保留容量失败

正常 HeptaRuntime Colab 私有 60 秒路径完成 plan、execute、inspect、collect，自有运行时确认释放。原科学子任务失败，保存 223 条原始记录；HCSN L1/L2 两项返回由 owner 检查的 KKT 结果。EWMA 输入、域与独立构造均返回，但下一条大型诊断记录触及 2,621,440 B journal 上限（另留 65,536 B 失败空间），EWMA 求解入口尚未进入。

失败包完整 29 件、1,592,042 B，SHA256 d91afbe430736aefd9d98c46ded79d2717832da2e1e4884a200edc813b292f93，28 个索引原件逐件验证并保存 Library。后续仅补 EWMA 两项，使用新身份、原数学源码、每项 64 轮及原资源上限；不重跑 HCSN 或 20 项固定 checker。[失败摘要](primary12_private_colab_v1/first_actual_observation/normal_outputs/PRIMARY12_SUMMARY.json)、[原 stderr](primary12_private_colab_v1/first_actual_observation/normal_outputs/stderr.log)、[完整保存](primary12_private_colab_v1/first_actual_observation/CUSTODY_RECEIPT.json)。

原任务不能改称四项成功，容量失败也不能推断数学问题不可行。HCSN 保存件仍需独立核验。12D 二次目标是物理后验加权 L2² 的一半，解释成本时须补因子 2，不能把尚未计算的旧 24 维常数默认为已包含的完整字段成本。

## ALTER 作者公开算子与梯度对照已实际运行

固定作者树 770e482888011db216801645a3971f4627831254，八个 MIT 文件保持原字。原 minimal ridge 示例执行一次：seed 0、输入 24、输出 16、rank 4、新样本 40、保护样本 200。原 P1/P2/GE/family 检查通过。随后在同一个 s1 二次目标、同一初始化下，各执行 256 步 dense GD 与固定 B 的 A-GD，共 512 次明确梯度更新。

| 同一个二次目标 | J |
| --- | ---: |
| 初始参数 | 411.5628648754296 |
| 闭式直接编辑 | 0.7052909052168512 |
| dense GD，256 步 | 0.8231131985746583 |
| fixed-B A-GD，256 步 | 0.9989170019114042 |

固定算子实验中闭式编辑得到更低目标。原例子包含多次求解，不能将总时间当作单次编辑时间；这里没有等 FLOP、等时间或完整模型质量优势的结论。结果不能替代 HeptaTrader 实际收益、跨状态泛化或完整 GPT/REA 复现。80 件完整包已在 Library；独立保存件审计源已准备，尚待独审和实际执行。[实际结果](alter_public_reproduction_v1/actual/RESULT.json)、[正常链路](alter_public_reproduction_v1/actual/NORMAL_OBSERVATION.json)、[保存回执](alter_public_reproduction_v1/CUSTODY_RECEIPT.json)。

## NDU 混合法则、支付优化与原生保护的新增进展

混合概率法则下，固定支付的均值仿射、方差含负二次项。本研究 NDU 关于混合系数的二阶导数非负，因此最大值在端点，最小值可能在内部。已有反例：两个端点相对基准均正，内部最小值仍为负。因此端点 gain 检查不能保证全区间增益。

数学 R2 给出精确极值结构、差值保守下界与完整覆盖法，修正交易摩擦 κ≥0 的条件。固定概率而改变支付时，NDU 对支付向量凹；因果 log-payoff、成本 epigraph 与 NDU 的有限指数锥/SOC 表示还需要支付序单调性等条件。现有充分条件 β(b−a)≤1，不能无条件松弛支付等式，否则可能用人为降低代理支付抬高目标。实际全支付、费用、β/Δ、概率法则和策略类仍待绑定。[R2 推导](ndu_mixture_log_bridge_v2/reviewed_originals/THEOREM_ZH.md)、[有理数参考源](ndu_mixture_log_bridge_v2/reference_component/source/mixed_law_ndu.py)。18 项新手工边界用例尚未执行。

另有标量仿射 NDU 固定 20 项实际完成并通过独立保存件审计：17 返回、3 拒绝，包含 14 个最大化返回、3 个最大化拒绝及 3 个根式返回；123 次二分、142 次导数符号、172 次 F32 解码、8 次目标比较。它验证有限优化分支，不代表真实交易全 NDU 已接入。[20 项实际原件](scalar_affine_ndu_fixed20_v1/actual)。

新的 raw-word48 HIA 源及 ABI 已通过独立静态审查。数学 R2 把严格正 slack 化为 D·Pi≥D·Qi+99·Vi+1，D=2^53−99；零分子必须拒绝。在声明的幅度和 dyadic 网格 K≤432 域内可用 u512 精确实现。原生源负责 raw F32/F64 解码、有限值、符号和边界检查。新 Core 尚未生成，尚未编译/执行 VM/native，也未对真实 708 行完成原生资格。此前 joined587 install/restore 与完整范数执行仍有效，但不能充当新算子的执行证据。[新源](guard_dyadic_u512_v2)、[独审](guard_dyadic_u512_v2/independent_source_review)。

## 当前尚未闭合的任务级环节

1. 原消费链实际收益、同一 48D 表示/数据/预算的 BP 对照、新未见 cohort；旧 64 流已暴露。
2. 首轮 HCSN 独立保存件 KKT 核验、EWMA 两项补做、其后的量化与消费检查。
3. 完整路径费用、First-Passage/Reset、真正 Call/Put 动作、风险法则与 Continuation Q/NDU 消费。
4. 新 raw-word48 原生资格、完整 planner、参数编辑/消费验证/失败回滚的整条链。
5. Pocket v9/v11 保持原观察时间：窗口等待、零新报价及服务重启；尚无新合格数据，不能用旧暴露集替代。
6. ALTER 公开算子已实际执行；完整 GPT/REA 隐藏会话和 checkpoint 仍不可得。

以下保留 R28 原文供追溯；当前状态以以上 R29 及 CURRENT_EVIDENCE_STATUS.json 为准。

---

# 本轮连续研究结果与当前阻塞项（2027-01-01）

## R28：83 项正常 Colab 完成，真实二维边界与 F32 回退组件取得实际结果

**本轮实际完成四组工作：正常 Colab 的 83 个 NDU 固定病例、24 个规划误差界病例、18 个量化回退病例，以及 HCSN/EWMA 两个真实保存字段的精确连续投影。** 全部新增实际外部退出码为 0；前三组和连续投影的保存件均经过复核。此前原 Stage A 外层 exit 3、首次投影 ENOSPC exit 1 仍按原身份保留。

| 工作 | 本轮实际结果 | 可以支持的结论 |
|---|---|---|
| [NDU 83 项](ndu_moment_control_normal83_v2/independent_actual_review/REVIEW_ZH.md) | 83/83；1,180 原记录；73 原 API 调用含 12 预定拒绝；29 区间调用含 1 预定拒绝 | 固定矩界、控制和相关性反例按协议执行；完整链路收集和释放通过 |
| [规划误差界 24 项](ndu_planner_finite24_actual_v1/MANIFEST.json) | 24/24；25 API 调用，19 返回、6 拒绝；100 原记录 | 有限格点/Bellman/realizability 误差组合和拒绝条件通过；实际金融前提仍须绑定 |
| [量化锚点 18 项](quantized_anchor_fixed18_v1/actual/README_ZH.md) | 18/18；13 返回、5 拒绝；10 路径候选；3,193 二分比较 | exact nearest-even、原约束重查和显式原词回退有限组件通过 |
| [真实二维投影](stage_a_remaining_projection_v2/README_ACTUAL_ZH.md) | 两次调用两次返回；11,934 消元对；740 原约束检查；两份 dual 检查 | 两个保存字段的固定二维可行区间已精确得到 |

### 1. 真实参数的二维衰减几乎被保护行锁定

HCSN 的最小 alpha 为约 **0.9995423862796531**，对应最大差异衰减约 **0.04576137%**；EWMA 为 **0.9996126761334198**，最大衰减约 **0.03873239%**。HCSN 的活跃保护行是 24020014、24020021，EWMA 是 24020001、24020014，均属于原 selected_static_truth。两者原 alpha=1 锚点仍可行。

该结论限定于 a_k=gamma+alpha*u_k 的二维族。它不能证明完整 12 维权重空间无更好方向。新 [12 维规划源码](primary12_protected_planner_v1/README_ZH.md)保留全部 354 条原保护条件、原 parent 预算 4 和全部旧 24 列参数；分别研究 posterior L1 与 parent 加权 L2 两个目标，附独立原行 KKT 检查和物理 F32 构造。其 20 个手写病例及实际四次规划目前尚未执行。

对上述两组真实连续点，F32 路径集成源码正在审查：重建真实 12 维行系数，固定至多 64 个 dyadic 步长，舍入后重新检查全部原保护和母锚预算，并保存实际字段。连续点可行不等于其舍入结果可行，真实字段结果尚不计入本轮已完成数。

### 2. 正常 Colab 链路的剩余控制问题已在这个新任务上闭合

83 项的正常 plan、execute、inspect、collect 各执行一次，最终 COLLECTED、provider succeeded，四个 CLI 子进程均退出并回收；原 release key 匹配，phase=released、effect=confirmed，runtime 与 kernel ownership 均为 true。外部 H job 的日志完整、持久、终态发布已确认。整个宿主链约 **91.8874 秒**，实际科学子进程 CPU 约 **1.4268 秒**，Python 3.13.18；公共入口 90 秒、profile 600 秒配置均未修改。

科学源原字不变，1,024 个控制中心、4,096 条 F 恒等式与 4,096 个 Bellman 动作值按固定协议执行，局部 NDU 重选、遗漏累计支付状态和误计独立样本的反例完整保留。源准备阶段曾发现的过大运输封包未提交；这次使用已审修订的新封包。

原 43 成员 ZIP 和包含原件、宿主原记录与独审的完整私包均已入 Library，分别为 1,403,110 B 和 1,488,694 B。原始 H capability 状态未伪装为已纳入文件；私包保存的是明确标记的安全状态投影和实际宿主原件。

### 3. NDU 解析优化继续推进，并发现不能只查风险域端点

[仿射完整支付的 R2 证明](ndu_affine_payoff_v2_review/THEOREM.r2.md)已通过独立数学审阅：固定概率、完整支付仿射、保护域凸时，NDU 对编辑参数为凹；完整 SOCP 表述还要求保护域有有限 SOC 表示。单个非负 F32 参数的全域离散最优可以用导数符号二分和相邻词精确根式比较求得。20 个固定病例、独立手写 oracle 和有限 owner 已准备；此次发布点尚未执行。

结合主线新 PRED→VALUE 对数财富研究，新增 [混合律与对数财富推导](ndu_mixture_log_bridge_v1/THEOREM_ZH.md)。它当前是待独审源码：固定完整支付时，NDU 对混合概率参数可为凸，因此最坏值可能出现在域内；候选和基线之差一般又不凸。原主线期望对数收益的端点验证不能直接升级为 NDU 的端点验证。正文给出精确根式反例、固定支付的最坏律闭式点、收益差的有界覆盖方法，以及对数财富接入凹规划所需的单调性条件。尚未把这些前提认定为 Pocket 真实任务成立。

### 4. 最新研究、仓库进展与直接编辑对照

[更新记录](latest_research_update_r28/REVIEW_ZH.md)固定了本次看到的 CI 主线 387b242、Runtime 主线 837d0b1 和 Trader 主线 a871130。CI 新增的费用感知价值结果已阅读：其指定合成风险域下，费用 1/200 使 quarter 子集原接受的 16 个候选全部失去正的价值下界。该结果是主线上游的条件分析，本轮未重新执行，也没有被改写为市场收益。

最新 WSP compiler 的公开代码仍是此前已实际复现的 90f9f4a，无需重做同一实验。新读 ALTER 的协方差 ridge 编辑和 Weather 的公开冻结评测协议；它们可用于设计受保护权重提案和匹配基线，尚不算本项目复现。ALTER 的特定公开程序还对 time_mlp 将 B 置零，不能笼统说所有编辑都保持 B 原字不变。原 REA 未公开的 Editor 会话和隐藏 checkpoint 仍缺，公开组件复现范围不扩大。

既有直接编辑与传统训练对照保持原结果：Pocket 固定训练面板上直接编辑的 Brier 改善略大于 64 步 BP，但 hit 和 ACT 选择未改善、没有新 holdout；公开固定三种子对照中 Adam 强于解析编辑。当前没有直接编辑普遍优于训练的证据。

### 5. 本次仍开放的目标

真实 F32 修改的完整消费语义、真实完整金融支付与 beta/Delta、Continuation Q/NDU 全局闭环、未暴露的新评价 cohort、完整原生有限输入域和作者未公开 REA 会话仍开放。Pocket 当前训练与服务记录沿用已验证的 v9/v11 观察，没有把缺失成熟字段改写为存在新数据。生产采用、真实交易均为 0；没有宣称全部 blocker 或连续 20 小时工作已验证完成。

本轮完整原件和失败记录均保存；GitHub 持续提交源码、实际结果与范围。下一步执行已准备的标量规划、真实 F32 路径与 12 维受保护方向，继续做推导与实际验证。

## 历史 R27 快照

## R27：真实两参数诊断完成；精确约束冲突已定位

**正常 Colab 的 Stage A 科学分析已完成：HCSN、EWMA 在 alpha=0 时的可行区间均为空，但原 alpha=1 锚点满足全部保护条件，完整二维参数族仍非空。** 原始30成员包已完整进入Library；科学结果、原控制器失败及实际释放字段分别保留。[完整源与实际结果](two_parameter_stage_a_v2/README_ZH.md)。

本次科学计算重建740条半空间、核验708行原裕量，F32 alpha0范围均含0个词，无需网格搜索。模型、优化器、训练、候选落盘及新采样调用均为0。科学阶段写summary前约2.380秒；正常宿主控制流程约183.401秒。

原宿主外部终态是 **exit3**，冻结控制器要求不存在的outcome.resource_released字段。实际正常collection已完成，release key与provision key一致，phase为released、effect status为confirmed，且本任务拥有runtime/kernel。事后按实际源码核对这些字段，原exit3不改为0，也未补跑科学任务或手动释放。

### 独立重算给出的具体冲突与实际存储失败

[首次保存字节复核](stage_a_saved_projection_v1/README_ZH.md)保存了42个固定病例的通过记录，以及740条约束和708行完整48列裕量的独立重算。它不导入原Stage A helper；独立解码9216个q值、18432个feature值、384个权重值与96个RMS值，分别重算33984个margin乘积和scale乘积。

两组alpha0的最小冲突均来自原保护行 **24020009、24020015**，角色均为selected_static_truth；其中一行给出正下界，另一行给出负上界。这不是原wrong-sign两行导致的冲突。该定位排除了“把全部差异系数压成统一强度”的特定编辑路径，其余二维区域仍有原锚点证明非空。

HCSN连续投影调用返回并完成独立原行/dual检查后，写点时工作区ENOSPC，结果文件0B；EWMA未调用。实际exit1、3.502秒，完整ZIP亦0B。包含60个执行原件、17件冻结源、原StageA包和新保管清单的79成员失败包已入Library，838699字节，SHA6a77e678b0504aba0296d989b7303fd9e4dd2359308337a61843a76f91fcf705。不得把返回计数解释为已保存的最优点。后续仅继续剩余两组投影，新ID、新目录和新外部终态；已通过42病例不重复。该短时保存数据分析在本地单CPU运行，与正常Colab83准备并行。

### 可接入权重规划的数学进展

[修正的NDU gap证明与条件参考](ndu_planner_gap_v1/README_ZH.md)已独立审阅。完整覆盖时，格点上界加Lipschitz半径才给全局上界；Bellman策略损失为2倍累计残差加Q/greedy误差。受限权重族与完整策略类不同，只有realizability gap的下界能从完整类上界扣除；候选误差不能当全族一致误差。未覆盖、未测误差保持未知。概率段落已修正：粗概率上界可能大于1，须先截至1再用于1减乘积。原稿和修正稿均保留。24例有限程序已准备，尚未执行。

[量化锚点路径](quantized_anchor_path_v1/THEOREM_ZH.md)在固定有限dyadic步长上精确nearest-even，并重查原保护行和母锚预算，最后显式回到原词。即使原锚点有零裕量，原词舍入单元仍给足够小步长的保留保证；不保证一定找到改变模型且收益提高的候选。当前仅源码解析，独立审阅与有限病例继续进行。

[仿射完整收益中的NDU直接优化](ndu_affine_payoff_v1/THEOREM_ZH.md)给出新子类：每个情景的完整支付确实对编辑参数仿射、概率固定、保护域凸时，NDU目标凹；保护域有有限SOC表示时，完整问题可写成SOCP。协方差正定时有无约束闭式解与临界无界分类。单个非负F32参数可用解析导数符号，在最多31次二分比较加端点检查后只比较两个相邻词，根式差可用有理符号比较。独审要求补充有限SOC域和精确有理输入前提，R2已补入；有限数值尚未执行。Pocket完整支付是否满足该前提仍未证明。

### 资源及当前剩余目标

83项NDU原运输稿没有提交：实际adapter源码上限262144字节，原渲染至少349351字节；已完成有界压缩修订，false权限模板渲染154124字节，最终实际权限封包仍须重新核限。科学源码与病例原字不变。实际公共runner采用fresh Python子进程。调度器scoped-new-science只选择专用发布，不禁止其他新key走正常release；tomas新任务仍须正常plan验证账户、ledger、profile与ownership。

Pocket4当前服务观察仍为v11：58条catchup-invalid、8条event-readiness-timeout及execution status6，具体E1至E6分支未知。训练最新完整观察仍为v9的114completed/2failed/0running和前向窗口等待，成熟字段缺失保持未知，没有合格新cohort。

当前尚未闭合：完整金融支付和全局NDU/Continuation Q消费者、合格未暴露评价、实际F32候选与完整前向域、原Colab收尾资源门、作者未公开的完整REA会话。历史直接编辑对Adam的固定对照及负结果保留。生产采用、真实交易为0；所有blocker与连续20小时完成均未宣称。

## 历史 R26 快照

## R26：联合 587 项独立重算完成；两个新规划组件通过源审

**新增实际结果：同一保存候选的 587 项原生编辑、范数检查和恢复事务，已通过独立保存字节重算。** 本次没有重跑原生事务。独立解码 1,182,208 个 F32 词、591,104 对完整有效权重；重建 582 个整数范数输出，逐字核对 94,016 B 原生输出；核对 5 次参数操作、正向和逆向各 768 个词、四个新租约释放和六份保存 SQL 数据库的旧行。真实外部 exit 0，日志完整持久，终态确认。CPU 前缀约 0.883 秒，terminal 写入前 wall 约 0.960 秒。[完整源、独审、结果和保管导出器](owner587_saved_audit_v1/README_ZH.md)。

原生参数暂存后运行 582 次范数，再执行逆修改。私有 receiver 的恢复由原保存源码执行校验支持，此独审没有重跑 receiver。这里关闭的是这一保存候选的有限事务；任意 F32 前向域、实际收益和生产采用仍需独立证据。

新独审保全 14 份原件、4,321,666 B，连同保管元数据共 17 个 ZIP 成员，压缩包 1,141,642 B。该审计包、原 13,671,012 B 事务包与 609,847 B NDU 原件包均已在工作区恢复后完成 Library 保管，完整 SHA、CRC 与 Library 版本 xattr 已核；旧失联 receiver 和到期记录保留，没有重启原科学任务。

### 精确二维规划和最终 F32 词

[证明与源码](affine_cell_planner_v1/PROOF_ZH.md) 和 [独立审阅](affine_cell_planner_v1/independent_review/INDEPENDENT_SOURCE_REVIEW.json) 已完成。原保护条件形成
\[
c_i+p_i\alpha+q_i\gamma\ge0.
\]
每对下界 \(q_i>0\) 和上界 \(q_j<0\) 可以消去 \(\gamma\)，得到
\[
(q_ic_j-q_jc_i)+(q_ip_j-q_jp_i)\alpha\ge0.
\]
这给出精确有理可行区间，进而求得先最小 \(\alpha\)、再最小 \(\gamma\) 的连续点。不可行时，最多四条原约束的非负组合就足以给出可独立累加检查的矛盾。该次序是预声明的差异衰减规则，不是对金融 NDU 最优性的声明。

物理层实现了不经过 float cast 的 nearest-even F32 半字提案和 48 个载荷相对偏移。连续点可行，舍入后的词仍可能越过保护边界；连续区间非空，也可能没有合法的存储词。证明给出两个精确反例，因此最终必须重新检查原 parent 预算、全部保护行、原两 F64 点积和动作的零分支。

目前仅执行源码解析和数学源审，**数值执行、真实候选、模型前向及物理写入均为 0**。该模块不修改 Stage A 的冻结算法，也没有把暴露过的诊断集当新 holdout。

### NDU 总体矩界和全局控制的有限核验

[83 例固定协议](ndu_moment_control_finite_v2/source/PROTOCOL_ZH.md) 已通过 [完整源审](ndu_moment_control_finite_v2/independent_review/INDEPENDENT_SOURCE_REVIEW.v2.json)。计划保存 1,180 条原记录、1,024 个控制参数网格中心、完整策略收益和精确二项式质量，覆盖矩域极值、区间算术、局部 NDU 重选、遗漏累计收益，以及误把相关配对当独立成员的反例。

源审在执行前修正了两个问题：可捕获期限信号可能进入过期失败收尾；只收最终 ZIP 会遗漏失败前缀。新版本要求实际 provider 独立期限和完整 raw 目录收集。**83 个病例尚未执行**，正常 Colab PUBLIC_ML 90 秒入口与收集器仍在绑定，不能把源码通过记作实验通过。

### 当前实际环境与尚未闭合部分

新的正常 readiness 于 21:20:44 UTC 完成：qiqian 和 tomas 均认证、ready、active runtime 为 0；sunfo active 为 1，须正式显式绑定。非原子 readiness 不保证分配。更早一次只读 H launch_unknown 和缺失远端 job 目录保留 UNKNOWN，新的独立观察没有替代原记录。

Pocket4 v11 于 21:18:58 UTC 的两个 journal 查询均 return 0，实际保留 58 条 execution catchup-invalid 原因码与 8 条 gateway event-readiness-timeout 原因码。execution status 6、tools/supervisor socket 缺失仍在；细分 E5 仍未知，训练成熟行没有重新读取。v11 只修正固定源码已确认的两个日志前缀；v10 空结果与旧失败原样保留。v9/v10 的 85 份原件及 v11 的 29 成员私包均已保管。

Stage A v2 的信号登记窗口已修复并完成最终独审。实际 metadata 任务 exit 0，核对 9 原输入、15 传输输入和全部冻结源；单一固定 qiqian 的正常 plan/execute/inspect/collect 流程已派发，此发布快照的科学结果仍待返回。

仍开放的是：合格新数据和 cohort、真实完整支付的 NDU/Continuation Q 消费者、任意权重 F32 前向域、原 Colab 收尾资源门、新两参数候选及未暴露评价，以及作者未公开的完整 REA 会话/隐藏 checkpoint。历史直接编辑与 Adam 的固定对照及负结果保持原样。**生产采用、真实交易、所有 blocker 闭合与连续 20 小时完成均未宣称。**

## R25 及更早的完整记录

以下保留当时的实际结果和历史状态；当前状态以 R27 与机器可读文件为准。

R25 完成 NDU 条件算术核的真实原生资格，总体矩界和全局 NDU 控制证明通过独立数学复核。Pocket4 新观察定位前向窗口等待、未登记 owner 与实际行情连接故障。两参数 Stage A 在正常 Colab 科学提交前被所有权检查拒绝，尚无数值结果。生产采用和真实交易仍为 0；全部 blocker 与 20 小时持续研究均未宣布完成。

## R25：实际执行与数学进展

[完整 NDU 源、审阅和实际记录](ndu_u512_v1/actual/README_ZH.md)：原 16 次编码得到 9 合法实例、7 次宿主拒绝；独立 Fraction 参考产生 7 个 Core status 0 和 2 个 κ 边界 status 2。18 VM、18 native 均符合完整预期输出长度及哈希，计 36 个输入/输出比较和 72 个缓冲区身份。两角色使用同一 ELF，因此这里检验算术实现，没有把它作为编辑后的模型收益对照。外部科学终态 succeeded / exit 0；实测 wall 前缀 17.569195892 秒，120 秒为预算。新模型、梯度、科学采样、候选优化、参数 owner 和生产采用调用均为 0。

113 份原件共 3,480,899 字节，609,847 字节 ZIP 含 116 成员，保存实际 50,976 字节 ELF 与关闭的 SDK store。预期输出原字节、实测完整缓冲区长度/哈希均保留；实测输出原字节和外部完整 Runtime 镜像未保存。

[全局 NDU 控制证明](ndu_global_control_dual_v1/THEOREM_ZH.md) 和独立审阅给出
\[
J(\pi)=\mathbb EG^\pi-\beta\Delta(\sqrt{1+\operatorname{Var}(G^\pi)/\Delta}-1)
=\max_{\lambda>0,b}\{\mathbb E[(1+2\lambda b)G^\pi-\lambda(G^\pi)^2]-\lambda b^2-\Delta\lambda-\beta^2\Delta/(4\lambda)+\beta\Delta\}.
\]
每个策略可拥有不同的收益 law；共有界收益下得到紧搜索域及统一 Lipschitz 上界。Continuation Q 应针对全局固定的两个标量、完整累计收益/费用/停止重置状态和终端效用计算。逐状态重选局部 NDU 的四策略反例已给出。首次审阅发现的策略类缺口已补齐：Bellman 等式要求完整反馈类与历史拼接闭包；任意受保护神经参数族未证明同值时只得到松弛。原缺口及未通过审阅保留。当前负 Brier Q32 消费者尚未替换为这个全局消费者，数学 PASS 不代表实际端到端收益。

[矩域证明和精确参考](ndu_cluster_moment_bounds_v1) 给出支持在固定区间、满足 \(\mu^2\le\nu\le\mu\) 的全部可行 law 的 NDU 精确上下界，处理空域、退化范围及端点/内部驻点；下界不能错误截断到收益下限。参考使用有理数、整数平方根及带余项的对数级数。固定 \(K\) 个 law、独立 cluster 向量及预先固定权重的两矩统一半径为
\[
t=\sqrt{\tfrac12\sum_r w_r^2\log(4K/\delta)}.
\]
等大小的 \(n\) 对样本对应 \(1/n\)，不能用 \(1/(2n)\)；二阶矩平均成员平方而非 pair 均值平方。基础集中界见 [Hoeffding (1963), JASA 58(301), 13–30](https://www.tandfonline.com/doi/full/10.1080/01621459.1963.10500830)。实际收益范围、风险参数、独立性、抽样设计和 ε/η 仍需当前模型绑定。新有限核验包仅完成源码冻结，数值尚未执行。

## Stage A 与 Pocket4 的新事实

[Stage A 完整调度记录](two_parameter_stage_a_v1/actual_dispatch/README_ZH.md) 保留 9 原输入与 15 私有输入的逐字封存和独立源审阅。qiqian 首次计划预检在写入计划前拒绝已有 assignment；Root 根据正常 inventory 初次选择当时空闲的 sunfo，冻结相同科学代码、输入与预算。execute 随后得到非本任务 runtime，provider REJECTED / COLAB_RUNTIME_NOT_TASK_OWNED，runtime/kernel submit 均为 0。正常 inspect/collect 保持拒绝并释放预约。H 控制命令 exit 0 不代表科学通过。

观察与期间 assignment/inventory 变化相容，创建者未确认。完整 229,778 字节原始调度回执已在 ROG 保全；原拒绝身份不重放、不绕过所有权。新身份的正常 plan→核验→execute 紧接流程正在准备，算法、输入和科学预算保持不变。

Pocket4 v9 在 20:29:07 UTC 实际成功，完整 stdout 为 374,086 字节，SHA-256 b7eabd002d657a35d87df76eeed27019dbc321843eb4a6a71c260d88c18eacf6。控制器 114 COMPLETED、2 FAILED、0 RUNNING，仍为前向窗口 hold；本次 memory PSI avg10/60 都为 0，资源 blocker 为空。mature/new_mature 缺失，保持 UNKNOWN。canonical false 来自未登记配置与源码常量，不是连接探测。

行情段 152 次 socket 连接失败、0 报价；固定 tools/supervisor socket 缺失，TCP 4002 无监听，execution auto-restart/status6。完整 source-health 单 fd 读取仍显示陈旧报价，24 项 operational probes 不能当训练行。父子 adapter 及消费元数据 SHA 未变，live-serving 模型身份未建立。观察没有刷新报价/标签、前向、训练、控制服务或下单。私 stdout、process status 和页身份已在 Pocket4 任务目录 create-only 保全。

## 环境中断与开放事项

本地执行器再次离线。587 原包 13,671,012 字节与 NDU 原包 609,847 字节均在原截止内完成远端全 SHA 校验，ROG 原件不变；587 本地最后确认 12,386,304 字节，随后 receiver 写入 UNKNOWN。两份新包的 Library 保存尚未完成，见[准确传输状态](r25_archive_transfer_state)。原 48 维恢复审计的完整 Library 保存保持有效；没有重启 UNKNOWN receiver 或延长原期限。

仍开放：实际数据入口及新 cohort；完整收益、风险参数、策略可实现性与全局 Q 的真实绑定；端到端金融价值与训练基线比较；全 A 浮点前向域；原 Colab 收尾资源门；完整作者 REA 私有会话/checkpoint；587 保存结果的完整独立算术审计。以下保留前序记录，当前状态以 R25 本节和机器状态文件为准。

---

## R24 历史记录：事务闭合、原始记录保全与数学独审

### 联合 587 项实际结果

v3 沿原 guard 直接事件入口修复调用帧，保留精确来源、文件描述符、祖先、叶名和 flags 约束。实际作业 `1a2d2a52e84-5600-1a45` 已 succeeded/exit 0，外部输出完整、持久和终态确认均为 true。2 个页操作、3 个参数状态转移，加 578 个范数页与 4 个合并，共 587 次 native。768 个 A 的 F32 字与预先保存目标和私有预算接收器逐字相同；完整适配器、A 和原状态在 582 次范数调用前恢复。4 个新租约全部释放，owner generation 不变、epoch 增加 2。完整 591,104 对 F32 值与所有范数输出通过精确整数参考；新训练、前向、编译、VM、候选选择与生产采用均为 0。

外层终态写入前 wall 前缀 114.280169519 秒，reaped worker CPU 107.309664 秒；这是不同计量，不能相加成总 wall。完整 [原结果](joined587_v3_actual_early/original_receipts/RESULT.private.json) 和 [外部终态](joined587_v3_actual_early/original_receipts/EXTERNAL_TERMINAL.private.json) 保留。独立保全进程也实际 exit 0：2,641 份原始文件共 43,371,683 字节，ZIP 13,671,012 字节、2,644 成员；两遍原字节、最终身份、全 ZIP CRC/SHA 均一致。完整包 SHA-256 为 `2599fd4a29c06d5a09c52ed0023f6f2f74a7f7407f2223e02c109971c6b1d67e`，见 [保全记录](joined587_v3_custody/README_ZH.md)。独立保存数值审计和完整包 Library 传输继续推进。v1/v2 的失败均保持原样。

### 48 维结果的新恢复审计

本地执行器恢复后，从 ROG 恢复原 2,618,199 字节科学 ZIP，SHA 不变。原 62,221 字节旧审计全文仍缺失，未重建或改名充作原件。新 `saved-recovery-audit-once-v2` 在外部 0.735488064 秒实际 exit 0，完整新报告 62,608 字节，SHA-256 `28431a32ca89f5fce304aa7c6f5997e4fe30ca1d9b0b264352a2ad3d578dc914`。

新审计复算 1,920 个 score/action、2,112 个 payoff、128 项 Brier、128 项已保存 NLL、86 个配对对照和 66 个汇总；读取 32 个独立种子对的 64 条依赖轨迹，没有新增模型、过滤器、RNG、拟合、求解、参数编辑或 native。完整报告、实际外部终态、源冻结和不利 IID 结果见 [新审计目录](representation48_saved_recovery_audit_v2/README_ZH.md)。包含原科学 ZIP、新审计和恢复历史的 3,014,672 字节私包已进入 Library，SHA-256 `7f8e4011dce29da514b160a186666c66e4efe52d9d2fece73c8e4801a6569bf8`。

### 两项数学复核的可用范围

[收益耦合独审](complete_payoff_coupling_v1/independent_review) 通过有限历史首分歧、有限范围与 Lp 尾部到 L2/NDU 的条件推导，同时明确：非零 alpha 只保证公共 gamma 项摆脱关联，整个 posterior 项仍有 alpha 加权的关联；数值 eta 也不能自动覆盖总体收益与有限样本统计误差。实际完整 payoff、风险参数与误差项仍待绑定。

[正值过滤独审](positive_filter_roundoff_independent_review_v1/INDEPENDENT_REVIEW_ZH.md) 通过固定 64 步 binary64 模型的归一化抵消、指数预算和无下溢证明：posterior L1 严格小于 2^-43，累计证据相对误差严格小于 2^-44。固定读出迁移还需系数无穷范数乘以 posterior L1，再加消费者自身舍入界。它不自动覆盖 F32 状态、另一套 24 维 Belief、真实 law 或收益。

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

582 运行没有新增训练、模型前向、模型构造、编译或 VM 病例。外层实测前缀约 113.35 秒，内层约 112.89 秒，两区间重叠，不能相加。独立审计从原字节重算全部权重对、582 输出和 2,352 条 journal 记录通过。完整私包 12,441,745 B 已入 Library，重连后正常恢复并逐字核 SHA；包含原 12,272,985 B / 2,494 成员包及包外终态、工具观察。Root 又独立核了恢复整包 SHA，本次保全没有重跑 native。

该结果只闭合本次同图像范数与执行链的有限义务。它不证明任意 A 的 nested-F32 前向等价，不补齐实际 FENV/FTZ/DAZ/BLAS/pow 域，也不证明模型质量或交易收益。相应正式源码和实际报告继续写入 [hepta-runtime PR 764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)。

## 4. 从权重可编辑到价值可改进

[protected_value_planner_v2](protected_value_planner_v2) 已完成独立理论复核。固定受保护特征 P、目标特征 X、目标变化 D，令 Π=I−PP⁺、E=ΠX，则满足 AP=0 与 AX=D 的条件是 D=DE⁺E，最小 Frobenius 范数解为 A*=DE⁺。固定 B 时还需目标落入 B 的像空间。母锚预算在因子坐标中应是带中心及不可消除残差的二次约束；分别可行不等于这些约束的交集可行。

固定路径法则和仿射收益下，NDU 的均值—方差形式可写为凹目标与二阶锥约束，能够先算全局可行目标再反推权重。该结论依赖固定路径法则；状态、策略及后续转移一起改变时，不能把同一结论直接称为原系统全局最优。完整因果控制相同才推出同路径收益相同；缓存类别相同本身不足。

实际 Pocket 48 维状态已有 24 个联合 Belief 分量，不能误诊为“没有联合信念”。其当前两输出为 ACT/ESCALATE，Call/Put/首达值已融合为特征，不能把输出名称解释成金融双通道价值。实际消费者已逐源钉住：当前 predictive utility 在候选训练/测量之后计算，以负 Brier/N 为瞬时值，再做带时钟折扣的 Q32 投影递推，最终作为 proposal 的 digest。它没有在这条路径上求解动作条件 Q 或全局均值—方差 NDU。预测头、PRICEv3、ACT、稀疏轨迹编码和执行收益数据仍是不同空间；完整依据见 [Trader 消费路径](https://github.com/TrillionniumFoundation/heptatrader/tree/9fee87aae9ce09e34ca3f8aea1bce0fd4c7ab6ad/docs/research/wsp_checkpoint_20261231_bd719)。旧 r5 的 ACT 选择次数为 0，语义是 40 行全部 ESCALATE；原指标不变，说明文字已在 Trader 提交修正。

## 5. 最新论文与原生目标字语义

已继续读取 2611.28781v3（12 月 24 日修订）。论文报告的最终有限 DSL 重建结果是 159/160 个修复程序，含作者重写；原始 45 次会话使用较早 DSL。这是作者报告的结果，现有材料不足以宣称原作者全部 builder/会话已复现。详细来源与版本差异见 [v3 主文复核](vision_repair_v3_primary_review)。

本任务独立组件实际完成 34 个冻结病例：21 次 builder 尝试、7 次成功、14 次预期拒绝、7 次原字恢复（含一次声明的中途失败）。F32 的 2^25→1 例说明“先存差值再相加”可能得到 0，而直接目标字是 1；安装合同必须核对实际目标字。三组空间反转负对照保持诊断核求和但映射不同，均保留未识别状态；相同前层均值与二阶矩也不能唯一确定 ReLU 后统计。见 [组件记录](vision_repair_component_v1/README_ZH.md)。这是有限标准库组件验证，不是作者深网 benchmark 或已经接入 HIA 的原生事务。

## 6. 已识别的阻塞项及正在做的修复

| 阻塞项 | 当前证据 | 继续推进的具体工作 |
|---|---|---|
| Pocket 最新数据链 | v8：tools.sock 缺失、execution 自动重启；未取得新成熟样本 | 按实际消费者与服务来源定位；不把陈旧行情或旧评估当新样本 |
| 实际金融价值语义 | 现有 ACT/ESCALATE 与融合特征尚未构成 Call/Put、Continuation Q、NDU 完整价值链 | 钉住函数与参数映射，构造可验证最小接入 |
| 全 A 浮点前向域 | 条件几何曾排除 31/32 原始目标；实际域排除仍为 0 | 将后端与舍入误差域绑定到真实 forward；范数通过不代替前向证明 |
| 新联合状态实验 | 不重合 32 种子 v4 及独立保存件审计已完成，见第 7 节 | 完整私包正在传回；五设计实际诊断与独立复核已完成；继续推导固定旧特征与原母锚预算下的受保护权重修改 |
| Colab 收尾 | 原科学保存结果独审通过；两次打包测试均外层失败，v2 功能全过但 CPU 超门 | 保留全部失败；原 Colab 剩余 CPU 内完成仍无证明，不扩大预算后改称原方案通过 |
| 精确作者 REA 复现 | 当前源码和机制已比较，原作者完整会话/隐藏材料不全 | 继续区分作者结果、独立复现、改编与新实验 |

Dec9 收尾的具体机制是 owner 函数在同一外层进程降低累计 CPU 限额，外层随后先 hash 全树再筛选，并再次 hash 全树求大小。两个信号共用同一 handler，保存记录不能区分实际触发信号。最小修补已测量：完整内包情形导出＋尺寸门 CPU 从 1.21923 降至 0.33997 秒；前缀情形从 2.46503 降至 1.92673 秒。两组 26 / 1,674 成员逐字相同，夹具恢复完整；整个第二次组件 CPU 达 10.50617 秒，超过预定 10 秒，最终 FAIL。四份新 ZIP 容器在宿主重启时丢失，只有全部文字原件和逐成员比较已持久保全；不重造容器冒充原件。详见 [两次失败记录](dec9_finalizer_two_failures_v1/README_ZH.md)。

14:41 UTC 的正常资源检查显示 Colab 账号已认证、CPU 可申请、活动 runtime 为 0，但容量观察不保证分配。Kaggle 返回 401 UNAUTHENTICATED。下一轮完整 trace 的原 profile 不在正常 CLI 列表中，使用符合原始 CPU/内存/时间上限的 ROG 路线作为后备，不缩减 trace、不修改 profile 或账户。既有 Dec9 科学比较已实际使用正常 Colab。

## 7. 新种子实际诊断：高 hazard 改善，IID 仍有退化

科学源继续固定 `5965ebe7`，仅预先更换已证实重合的种子；18 个科学文件、协议、方法与完整轨迹合同在 v3→v4 控制修订中逐字相同。新两段种子为 202701030900000–015 与 202701030910000–015，合计 32 个独立镜像对、64 条相关轨迹、4,096 观测。这些数字标签不表示未来日期。

| 家族／指标 | 原 rho=1/128 | Gaussian | Gaussian−原基线 |
|---|---:|---:|---:|
| IID 全程隐态 NLL | 0.46191918 | 0.43058189 | −0.03133728 |
| IID 全程准确率 | 79.1992% | 80.5664% | +1.3672 pp |
| IID 下一观察 NLL | 0.63632736 | 0.63805555 | +0.00172819 |
| IID 终值 NLL | 0.71622144 | 0.80638374 | +0.09016230 |
| 高 hazard 全程隐态 NLL | 0.48679264 | 0.44929587 | −0.03749678 |
| 高 hazard 全程准确率 | 78.1250% | 83.0078% | +4.8828 pp |
| 高 hazard 下一观察 NLL | 0.68606852 | 0.67915469 | −0.00691383 |
| 高 hazard 终值 NLL | 0.58382657 | 0.45394528 | −0.12988129 |

主要指标的预定描述性配对 bootstrap 区间为 IID [−0.07050739, +0.00343162]，高 hazard [−0.05617496, −0.01938733]。每族独立单位为 16 个镜像对，不能按 32 条流或 2,048 时间点扩大样本数。没有多重比较校正或总体部署保证。所有五方法、14 项指标、全部配对差和不利结果在 [原 RESULT](pred_fresh_seed_v4/actual_root/RESULT.json) 中保留。

Gaussian 与 direct-complement 在本面板的 summary 最大绝对差 5.55e−16、evidence 最大相对差 1.45e−15。原保存件验证器读取 8,320 帧、20,775,168 槽与 20,480 分数行；29 类 entered/completed 均相等、failed 均为 0。baseline 权重保持原字，本轮属于表示与推断对照。新实验不产生 Pocket checkpoint 编辑质量或金融收益结论。

唯一实际外层任务 `1a2d1dda2fa-5600-11c7`、owner 和 child 均 exit0。owner 前缀 42.2619 秒、child CPU 40.701142 秒、owner+child CPU 41.649977 秒，属于不同口径；child maxrss 97,943,552 B。两个原 RAW.zip 分别为 72,545,220 与 72,477,792 B，均保留。cgroup 只读观察到达时 unit 已结束，返回的默认 infinity 不证明运行中的限额；请求中的 1 CPU/1 GiB 与实际活跃 cgroup 观察分列。独立保存件审计已由真实外部 exit 0 确认完成。新审计读取 8,320 帧、20,775,168 槽、20,480 保存分数行并精确聚合 2,240 配对指标，未重跑原评分函数或状态递推；CPU 10.785309 秒，RSS 45,592,576 B。原 bootstrap 未存重采样索引，端点不声称独立重现。92 成员、265,874,792 B 的完整私包正传回，Library 保全仍在进行；审计成功与整包保全分列。详见 [独立审计源码与实际终态](pred_saved_audit_v2/README_ZH.md)。

[配对差图](pred_fresh_seed_v4/figures/PRED_FRESH_V4_COMPARISON_20270101.svg) 同时显示隐态、下一观察和终值 NLL。图只使用已存区间与 96 个配对差，没有新增 RNG、模型调用或重采样。

## 8. 实际原生接入与最新研究增量

现有 PagedF32Owner 已执行精确目标字 triples。新降低器复用原 Scorer3AOwner.stage，分别绑定有／无换行的写集摘要，为 stage 和 rollback 预留两个 epoch，并绑定原完整 typed head、选中 A、完整 adapter 与数值事实来源。Root 在未执行的 v1 中发现 UNKNOWN 分类缺口，v2 修正控制流，v3 把名义 Python 符号链接与实际普通可执行文件的字节身份分列；没有放松 O_NOFOLLOW。

唯一 v3 离线运行的外层 exit0，85/85 病例通过：53 次降低尝试中 7 次返回、46 次预期拒绝；9 次原 FixedPlan 构造中 3 次返回、6 次预期拒绝；3,072 次内存 u32 写、两次全容器还原、一次中途失败注入。19 个控制流病例实际调用 18 次模拟 stage、11 次模拟 restore 和 8 次模拟 postcommit；四类未确认 stage 返回保持 UNKNOWN。完整独立保存件审查和私包 Library 保全均完成，见 [v3 实际结果](target_word_contract_v3/independent_actual_review/README_ZH.md)。这些模拟调用不是 native；SDK、SQL、模型前向、梯度与真实 native 均为 0。当前 issuer 仍强制 AlwaysRestore；先前 fullnorm582 与一次新 native stage 的 587-call 同图像事务已完成新源审、真实 metadata 与唯一首次执行。该次在原 owner 的传递导入 `word_patch` 处被原访问守卫拒绝，尚未进入参数 service 构造；三个原 SQL 文件经外部全 SHA 复核均未改变，SDK journal 为空。完整失败原件已保全，下一版本补全原源码依赖，保持守卫和算法不变。

12 月 30 日的 [A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142v1) 报告：权重计算有助于语义识别，但写整网仍依赖数据拟合且落后于完整 BP；每条件仅一次 writer run。其结论支持继续以可验证的局部电路和任务知识为编辑对象，不能据此推断 Hepta 收益。

最新 main `57c7b86a` 相对实验 pin 新增 27 提交、157 路径。已定向读取 PhaseBelief 的真实 HIA 数值入口、Cell 状态和 NDU 模块门结果；这些上游代码／测试属于各自版本，未改动本轮科学 pin。当前 Gaussian 生产单入口已有独立固定点和有限实际资格，其与新 main 的组合仍须自身验证。完整范围见 [上游增量](LATEST_MAIN_INTEGRATION_20270101_ZH.md)。

## 9. 实际 48 维读出的五设计消融已完成

固定原 old24 与六个 2×48 F32 字段，不改变任何权重，比较原 joint、去掉原关联、仅换 Gaussian 符号边际、换 Gaussian 假设质量及完整 Gaussian joint 粗分格。真实 2×33×33 状态按预定节点映射聚合；不从六个摘要重构。实际运行外层 H、owner、worker 均 exit0；只执行了一次科学任务。64 条流来自每族 16 个镜像对，且此前已经暴露，属于机制诊断。

两个非负 primary 字段在本面板得到相同计数：

| 设计 | IID 正确／32 | 高 hazard 正确／32 |
|---|---:|---:|
| 原 joint | 22 | 22 |
| 原边际去关联 | 22 | 26 |
| 仅替换 Gaussian 符号边际 | 22 | 26 |
| Gaussian 边际独立乘积 | 20 | 26 |
| 完整 Gaussian joint 粗分格 | 20 | 26 |

两个 parent 字段在全部设计下均为 IID 20/32、高 hazard 24/32。混合符号字段、两个 stem、全部 33 方法的 2,112 个逐流 payoff 和 86 个配对比较都保留，没有只报告 primary。

高 hazard 的 4 个 primary 修复已经由去掉旧关联取得；此处没有证据把这 4 个修复归因于更精细的 Gaussian joint。IID 中替换假设质量造成两个退化，恢复 Gaussian 关联没有修回。不能将 Gaussian 整体替换宣布为普遍改进。

准确符号边际与固定头输出还存在差距。Gaussian canonical 边际在高 hazard 达 28/32，固定 primary 仍为 26/32；IID canonical 两者均为 22/32。proper-score 结果进一步说明评价不能只选单一指标：

| 终值指标 | IID 原边际 | IID Gaussian | 高 hazard 原边际 | 高 hazard Gaussian |
|---|---:|---:|---:|---:|
| Brier | 0.2573715074 | 0.2462988865 | 0.1871082590 | 0.1422176646 |
| NLL | 0.7576743259 | 0.8063837370 | 0.5644891639 | 0.4539452830 |
| 正确数／32 | 22 | 22 | 26 | 28 |

这与第 7 节的原 rho=1/128 终值基线不是同一个比较对象：本节“原边际”取实际 48 维状态原 old-Bayes 的符号边际。两者来源与数值均分别保留。

实际新增 8,320 次 Core step、1,920 次原 C.score、640 个关联恒等式、384 个固定头理想区间。64 条预测在评价前完整封存；既有 mixed-role 输入拆分时已解码 4,096 个旧隐态值，预测器仅接收观察与无标签状态，此面板不称新盲测。3,503 个选定运行库文件在运行前后相同；不是完整操作系统或 FENV 证明。

独立保存件复核只读取已保存结果，核了 64 条预测、64 条评价、2,112 payoff、128 个精确 Brier 和 86 个对照，没有重新调用模型、评分器、对数或 RNG。完整原包为 151 成员、7,613,663 B 原字，压缩包 2,618,199 B，SHA `2ca2d20286aec256cd675d6f01577b477de5d5dfe03f850033d267adf83236dc`。科学成功、归档过程失败和修正、独立复核均单列；没有重跑科学来修打包。

据此，下一步优先限制 posterior 的增益／关联权重，保持原 old24 权重及原 parent 预算基线。历史 primary 同时改了 10 个旧 24 维物理权重字，不能把全部收益归给 posterior。已有 [价值归因与受保护家族](representation48_value_followup_v1/VALUE_ATTRIBUTION_PLAN_ZH.md) 给出源级下一步：候选生成需重新冻结 TRAIN／保护行及评价角色，已暴露的这 64 流不能转作独立验证。上述结果不构成金融 PnL、Continuation Q 或全局 NDU 的改进。全部 33 方法和 86 对照见 [原结果字段的公共投影](representation48_actual_r3/AGGREGATE_RESULT.public.json)，真实外层终态见 [外部观察](representation48_actual_r3/ACTUAL_EXTERNAL_OBSERVATION.public.json)。

## 10. 当前 Q32 utility 的整数域结论与实际核验

令 Q=2^32、L̄=100001/50000、B_N=ceil(L̄Q/N)，1≤N≤512。在 -B_N≤I_i≤0、0≤D_i≤Q、终端为零的整数域内，负整数乘法的 ties-even 舍入保持收缩：w≤RNE(Dw/Q)≤0。因此 -(N−i)B_N≤W_i≤0，NB_N<L̄Q+512<3Q<8Q，所有 ±8Q 投影均不触发，i64 值与 i128 乘积均有足够空间。

在同一组已经量化的输入上，与精确线性折扣和比较，根误差不超过 (N−1)/(2Q)，最大为 511/8589934592。该界不包括原 loss/discount 的量化误差，也不自动资格化 Rust JSON、libm、部署 binary 或完整 FENV。完整证明见 [PROOF_ZH.md](q32_negative_brier_v1/PROOF_ZH.md)。

Root 唯一实际运行外层 exit0：512 个整数包络、512 个本机最大 loss 端点、24 条固定路径、6 个 signed tie 和 3 条目标反例路径完成；共 2,359 个 Q32 步、2,365 次独立 Fraction round 对照、2,386 个状态行、3,444 条总记录，投影改变为 0。九份原始 JSONL 全部进入 Git 与 Library，后续保存件审查只核身份、顺序、结构和已存字段，不重跑算术。源码 15 件和 48 个选定 runtime key 前后相同；不是完整 loader 闭包。见 [实际运行与独审](q32_negative_brier_v1/independent_actual_review/README_ZH.md)。

N=1 下，确定性 G=−1 与 G∈{0,−2} 各半有相同平均标量 utility −1，但 β=Δ=1 的全局 NDU 分别为 −1 与 −√2。这是目标区别的精确反例，不是实际 checkpoint 已实现这些收益 law 的断言。它解释了为何应把全局价值计算接到候选选择之前；修改 digest 或名称不构成价值优化。

## 11. 最新 WSP 编译论文：实际有限复现与修补

已读取 [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094v1)（12 月 29 日）和 [Looped Weight-Space Programming](https://arxiv.org/abs/2612.41432v1)（12 月 24 日），并固定作者代码。作者 wsp-compiler 提交 `90f9f4aa60c087e9e13657a148a26fc40fb9c918` 的 MIT 原始模块逐字保存。

本次公开合成组件通过正常 HeptaRuntime Colab `public-ml-600s-work1g-art32m-v1` 路线执行一次，正常收集状态为 COLLECTED，provider 成功，持有的 kernel/runtime 已释放。实际 24 次编译、28 次 Torch forward、12 次 NumPy forward、4 次 splice，保存 90 条完整记录；没有梯度或优化器步骤。构造器确实改变了 24 次 Torch RNG 状态，因此仅称“无需梯度训练”，不称全流程无随机状态变化。

最小修改为五行：CSE 用完整 float.hex 键替代九位小数键；小系数与 max 常量分支只删精确零，保留非零小量。有限病例结果如下：

| 病例 | 原实现不符数 | 修补后不符数 | 比较范围 |
|---|---:|---:|---|
| CSE，F32 | 5/8 | 0/8 | 固定目标浮点求值顺序 |
| CSE，F64 | 6/8 | 0/8 | 固定目标浮点求值顺序 |
| 小系数，F32/F64 | 各 6/7 | 各 0/7 | 保存参考 |
| 小 max 下限，F32/F64 | 各 5/7 | 各 0/7 | 已执行右侧分支 |

F32 的 CSE 修补仍有 1/8 与实数 dyadic 参考不同，来自消去；没有把目标浮点顺序与实数语义混同。阈值附近 > 与 ≥ 的原实现各有 3/7 反例，连续 ReLU 电路不能在全部实数域精确实现不连续布尔分支。其他 LinearExpr 路径也未据此宣称修复。

门函数 M=50 在输入 ±60 的泄露发生在作者声明域外。直接把四个 F32 字或四个 F64 字改为 M=64 后，14 个已保存点匹配，整个模型逐字等于独立编译的 M=64 结果；两种 dtype 随后都完成全状态和输出恢复。此处是已知门域的解析参数修改，没有拟合。

拼接实验中，最小范数／尾神经元选择未保证隔离，零 patch 也能改变母模型；另一例存在 selected→retained 连接，同样改变母模型。新守卫分别拒绝这两例，两个隔离通道例通过。守卫给出实数电路隔离的充分条件，有限 F32 面板通过不扩成全部输入上的浮点等价或容量证明。

[完整原始记录与独立复核](wsp_compiler_semantics_v1/independent_review/README_ZH.md) 已保留原作者源码、MIT 许可、修补 diff、所有负例、逐参数字、运行环境与实际外层观察。它是当前源码的有限机制复现，不是作者全部 GPT 会话、全 benchmark 或实际 Pocket 模型质量结论。

## 12. Pocket 最新训练状态与联合事务修复

2027-01-01 12:24:30–12:24:48 America/New_York 的只读观察显示，Pocket 状态为 HOLD_NEW_TRAINING_FORWARD_WINDOW：114 completed、2 failed、0 running；这些是任务累计数，不表示 114 次累积继承权重。每次 episode 从配置 parent 开始，episode 内连续优化、episode 间重置。所见 parent/child 元数据仍与此前 SHA 相同，canonical owner 未连接。当前 status 没有 mature_rows／new_mature_rows 字段，因此新成熟样本数量仍是未知；文件修改时间不能代替行情业务时间。

联合事务 v1 的新 metadata 实际核了 92 个 runtime key、492 个 compiler 文件、11 个原 snapshot 部件、两个 retained service 与原 DIRECT owner；把原 768 triples 复制为新 stage key 的精确 IR，没有重算候选。唯一科学入口在导入缺失绑定的原 `word_patch` 时失败，实际外层 exit1，失败发生在 retained service 构造前。参数及范数的构造／acquire／native 入口计数均为 0、journal 为空，外部三个 SQL 完整 SHA 与执行前相同。未执行逆操作，也未重放失败 identity。

完整 v1 失败包保存 75 成员、5,014,998 B 原字；其修复是补齐原源码传递依赖并保存更早的资源观察，而不是移除守卫或改变科学预算。联合 587 个调用的实际闭合仍等待修复版本完成。原始失败、stderr 与外部三库身份观察见 [失败记录](joined587_v1_failure)。

## 13. 本地掉线后的原件状态

本地 executor 在上述独审完成后掉线。WSP 编译器完整原包和独审已经进入 Library 与不可变 Git 树；实际 48 维科学完整原包仍在 ROG，原 40 个传输块曾完整保留；18:50 UTC 的执行环境替换随后清除了各 agent 的易失缓存，完整 ZIP 仍在 ROG。其 62,221 B 独审报告在掉线前实际生成并返回 exit0，但全文尚未迁入 Git／Library；目前保留执行观察、SHA 和核验摘要，不能把摘要当完整原报告。PRED 传输的最后本地连续前缀为 35,258,368 B，Library 持久前缀为 25,755,648 B，原 receiver 的终态因断线仍未观测。没有因此重跑科学或自动延长原三小时传输期限。远端源代码修复、数学推导与 Git 发布继续进行。

## 14. 本次端到端接线发现：第二次实际失败与精确根因

v2r2 的56个源码文件、32个Python AST先通过；新metadata再次核对31个原输入源码、92个runtime key、492个compiler源码、三份当前SQL和768个旧编辑三元组。实际科学作业仍以exit1结束，约2.716秒外层前缀、2.310秒子进程CPU前缀。真实cgroup观察为1CPU、1GiB、nice15，已在服务构造前持久保存。

失败来自wrapper改变Python调用帧：新PairedOpenGuard.audit调用super().audit，原审计方法读取的直接caller变成wrapper，无法识别原安全加载器的descriptor-relative读取。它据规则拒绝了该读取。参数及norm构造入口均为0，journal空；Root另读的三份SQL完整SHA全部与执行前相同。原始失败包92成员、5,667,928 B，ZIP1,420,540 B，完整CRC、原字读回和原件未改核对均通过。

修复限定在正确传递真实事件caller，同时保留原CodeType、模块、fd、祖先、leaf、flags和冻结写拒绝；不放开相对路径通配权限。新v3仍待源审和实际执行，不能把前两次失败计成587调用成功。见[joined587_v2_failure](joined587_v2_failure)。

## 15. 可直接编程的 posterior 方向

[两参数源码与证明](representation48_two_parameter_v1/PROOF_AND_PHYSICAL_MAPPING_ZH.md)已核实际2×48映射：每个假设存储四个F32词[-x,+x;+x,−x]，有效系数a=2x。令ā为12个有效系数的不加权平均，使用

a'_h=γ+α(a_h−ā)。

α=0保留可调非零符号边际增益，并消除理想读出的假设间关联影响；(α,γ)=(1,ā)恢复原系数。α同时改变关联项和假设质量加权增益，因此还不能把两种效应分别归因。

固定当前old24原字，预算仍锚在原parent；其既有成本C_old不能重置。原parent预算与354条保护，在包含Γ99和渐进下溢项后仍是精确有理半平面。代码为每个stem设计370条半平面及α=0的合法F32半字区间，不以已暴露64流选参。此轮只有源码和推导，尚未计算当前区间、运行solver或物化新候选。实数非空、F32可存、实际两dot读出和最终保护通过是不同的验证步骤。

[原浮点护栏的独立仿射补充](protected_posterior_roundoff_review_v1/PROTECTED_ROUNDOFF_AFFINE_SUPPLEMENT_ZH.md)保留旧预算、符号及实际观察包络，没有因新增族而降低原约束。

## 16. 从权重误差连接到 NDU 的完整收益界

[NDU L²/W₂源与独审](ndu_payoff_l2_w2_v1/THEOREM_AND_ACCEPTANCE_ZH.md)证明κ=√(1+β²Δ)及给定方差上界时的更紧常数，并说明其尖锐性、单位、parent／candidate两侧扣界和选后有效性要求。精确有理接口的中间量界小于2^451；512位原生实现仍需实际carry、borrow、乘法、内存和ABI核验。16个固定源病例尚未执行。

Root进一步给出[首次分歧、完整收益与尾部传递](complete_payoff_coupling_v1/PAYOFF_COUPLING_AND_TAIL_ZH.md)：共同环境与完整语义下，若T步首次分歧概率≤d、完整净收益区间长度为R，则L²收益差≤R√d；若只有p>2的尾部控制，则为M_p d^(1/2−1/p)。Belief线性动作差分可用osc(w)·TV，严格margin再传递到动作一致。连续首达、Reset费用、采样区间穿越和真实时钟仍须独立绑定。

反例同时表明：分歧概率趋零、均值差趋零，仍可有不消失的NDU损失。当前分类改善不能代替尾部和完整净收益条件。该补充尚待独立全文审查；没有把当前实际误差填零，也没有据此开放生产采用。

## 17. 新论文的真正复现范围与公平预算

[两项作者协议与源码审计](wsp_literature_protocol_audit_v1/README_ZH.md)固定2611.26841v2与2611.36676v1及正确作者仓库。前者公开的是七个已存编辑的复核，完整Editor harness未发布；后者的作者项目是MoreiraP12/OpenWSP，Agent harness与27个作者微调subject仍未发布。读到demo或评分节点不能称完整Agent会话复现。

两项目的“pass”计数单位不同：一处默认在forward之前按批计，另有整个generate归一请求的模式；另一处在完整请求成功后落盘，内部可有多批生成、retention基线和OOM尝试。下一轮四臂比较继续固定同信息、同目标、同参数域及原父预算，分别报告实际行数、token、解码步、求解、梯度、Editor成本和全部失败。未发布组件保持未闭合，未来日期的UnWSP条目不纳入当前成果。

实际48的[全部66个聚合与86个对照](representation48_saved_review_v1/README_ZH.md)现已完整公开保全，独审源码也有确切Git原件。62,221 B完整独审报告仍仅在离线本地workspace，未将摘要伪装成原报告，也没有为补存储而重跑科学。

## R24.1 运行时发布与计时字段校正

同一份联合事务源码、独审、运输、保全导出器和去除私有能力字段的实际结果已推送到 hepta-runtime 提交 fdcbf9e478567cd0d3d534bfa5b853c777913c35，研究目录共 534 件文件。原结果字段 success_wall_seconds 表示 600 秒成功预算；实测 elapsed_before_terminal_fsync_seconds 为 114.280169519 秒。机器状态已用这两个明确字段分别记录，不把预算当作实际耗时。
