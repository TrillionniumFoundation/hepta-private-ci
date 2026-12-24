# hepta-private-ci：面向联合输出 NDU 控制的仓库审计

审计日期：2026-12-23（America/New_York）。初次主线审计固定在 `17568f4011b1947a3731dbc764689244b6ef0ac5`；后续刷新到 `379cf946f195d3a46fca7a08138da6b699d47deb` 的完整 20 路径差分和新增联合律实现另见 [主线增量审计](MAIN_379CF_DELTA_ZH.md)。研究结果按准确提交与实际产物读取，不能把研究分支成果自动算成主线能力。本报告保留初次审计基线，补记本轮 V1/V2、未用官方分区确认的真实 Colab 结果及 HIA 控制核执行，保留原负结果、首次数值检查失败和剩余边界。

最新主线另刷新到 `8ff72549f6972c29fa4466e1b77be918ad353b83`：18,380 个叶路径，三次提交共 42 新增、3 修改，全部属于联合律实验目录，生产 Rust 源码变化为零。[最新增量与剩余接线缺口](../ndu_natural_phase_20261223/MAIN_DELTA_AND_REMAINING_ZH.md) 已核对全部变更路径及所读原 Git blob，并单独审阅有限期、分阶段独立样本条件下的误差推导；该结果不能转写成八个自然 context 上神经联合训练的总体保证。

早期自然输出三臂进度：零更新 pilot 已真实完成并收取，冻结十一模块 reader 首次独立检查通过，覆盖全部参数、梯度、八棵实际树与 584 个终端 atom；文本全部为空这一质量缺口完整保留。八树到 typed model law 的首次实际转换也通过。driver 两条通用 I/O 最终化失败路径已单独修复，六项定向检查首次通过；原实际转换继续绑定旧版原字节。三组正式请求在派发前共同公开冻结后，现已全部完成收取与独立审计；[完整六项比较](../ndu_natural_phase_20261223/FORMAL_THREE_ARM_RESULTS_ZH.md)保留主项微正、两组phase均低于plain及文本始终全空的结果。相同初始参数仍产生了部分不同的状态与PCM字节，初始律控制项未通过，未恢复phase训练的因果归因。[pilot 完整报告](../ndu_natural_phase_20261223/PILOT_RESULTS_ZH.md) 给出数值、成本与证据范围。

[可观测后验构造器](../ndu_natural_posterior_20261223/README_ZH.md) 已实现完整公开历史、精确非 dyadic 后验、五动作条件核及全部 584 原叶的无损投影。首次 15 项合成检查通过；独立源审发现的终端内层可变类型缺口另经六项定向检查修复，旧源码与首轮证据完整保留。[完整原件driver](../ndu_natural_posterior_driver_20261223/README_ZH.md)现已处理三组各七批，411份完整输出全部通过门禁，12,264个原叶投影保持精确质量和路径。生产消费者与新的策略优化仍待接入。[完成约束与真实输出训练推导](../ndu_natural_phase_20261223/QUALITY_FEASIBILITY_AND_TRAINING_ZH.md) 进一步说明了正 STOP 下界、全空文字头和离散提案平台的具体限制，给出可行性恢复及有限候选训练接口；这些后续设计没有改写本次正式比较。

当前研究进度已继续推进：固定 head8 的文字头训练、五检查点训练分区内容配对、带全局约束的精确组合优化、整数策略部署接口及 HIA 验证均已有独立结果。固定 initial/head8 在既有八个评价输入上的单次 Colab 运行也已完成：文字质量0→0.143149357805、有效且非空的联合完成率0→1、原费用与深度不变，pooled CE约0.091735217315→0.180341743672；但文字正确配对减错配仅0.003476977487。完整原件复核和资源释放已通过。[评价结果与范围](../ndu_heldout_eval_audit_20261223/RESULTS_ZH.md)。这些是冻结两个检查点在复用评价分区上的字节/SSE结果，不代表全模态语义学习或总体泛化完成。

2026-12-23 21:02:43（America/New_York）再次只读核对main，仍为 `8ff72549f6972c29fa4466e1b77be918ad353b83`；研究分支成果未自动计为主线生产能力。[本次刷新](evidence/main_refresh_20261223_210243_ET.json)。

完整F64 carry、Torch桥和有限DAG递归效用已经接入一次实际联合更新。第7.6节记录新的关键负结果：代理平均条件CE提高0.000948740800，实际原codec CE下降0.005197287442。原特征尺度压缩和常量输出高SSE分数的问题也保留；第7.7节进一步显示概率贡献为正，主要负贡献来自输出内容/反馈；第7.9节的固定三步长回溯进一步取得实际CE与四模态质量共同改善，选中1/128；输入条件语义、实际概率梯度和独立新任务验证仍开放。

## 1. 覆盖范围与结论

本次完成主线全部 **18,322 个 Git 叶路径**的盘点，并沿 encoder、Hepta Neuron、NDU、Bellman 学习、联合生成、执行成本和 HIA 相关链路选读实现与研究证据；没有把路径盘点冒充全仓逐行正确性证明。盘点原件为本目录 `evidence/audit/repo_audit_17568f4_inventory.json`。主要目录：`codex-rs` 10,417，`research` 4,988，`tools` 1,194，`qualification` 689，`docs` 244，`scripts` 191，`.github` 159，`sdk` 118，`apps` 93，`experiments` 37，`qa` 31。

整体判断：目标有可研究、可实现的受控生成定义，仓库也已有真实实现和实验；当前证据没有建立一个达到任务质量、可通过普通产品入口运行的全模态联合模型，更没有证明动态策略在相同生成器、免控制器费用的静态对照及实际控制费用下普遍获益。最近最明确的科学缺口是**真实生成器的可见状态条件收益是否能学到并覆盖决策费用**。这比再写一个有限 Bellman 求解器更接近剩余距离。

本轮已把这个缺口推进到明确、有限的正结果：冻结三份真实 digits 双输出生成器后，V1 additive 头仍输静态；V2 按当前 token 选择线性系数，使已复用开发 cohort 上的平均净效用差变为 **+0.00717117**。随后保持策略、生成器、质量、费用和静态路线不变，在全部 **3823** 个未用官方图像上完成确认，期望差为 **+0.00713063146**，图像行配对 bootstrap 95% 区间 **[+0.00647827416,+0.00782599299]**，独立算术及有明确数值 profile 的同源回放已核验。两个 cohort 的三个固定种子均为正，期望数字 token 正确率提高、像素误差下降。这关闭了该小任务、冻结模型、固定价格下的未用分区确认子项；跨任务/重新训练、端到端墙钟获益、一般递归 NDU 联合训练及四模态模型仍开放。[确认核验](evidence/confirmation/independent_audit/summary.json)。

主线已包含可训练的表格 Bellman/operator 与动作条件转移模型，不能笼统说“仓库没有 learned continuation”；这些有界资格实现也不能等同于神经联合生成控制器。已有研究分支还包含 Qwen 控制器 critic、一般递归推导和有限风险过滤器，因此这些主题本身不是本轮新颖增量。

## 2. 准确快照与未合主线的区别

| 对象 | 固定提交 | 本次实际读到的主要内容 |
| --- | --- | --- |
| 初次 main 基线 | `17568f4011b1947a3731dbc764689244b6ef0ac5` | Hepta 原生运行时、Neuron、NDU 有界接口、表格学习与资格设施；少量 v6 continuation 参考 |
| 后续 main 刷新 | `379cf946f195d3a46fca7a08138da6b699d47deb` | 18,338 个叶路径；新增精确配对 outcome/successor 计数、固定 eta CE 与完整候选动作表；原合成实验全量数组核查通过，真实模型接线仍需完成 |
| 主要研究分支 `research/ndu-portfolio-native-20261219-1786` | `0da0c244afc878464e9e68d2667eeb763213cf32` | `experiments/multimodal_output_portfolio` 下 6,495 个路径，包含 physical portfolio、有限风险过滤与控制论证 |
| 原本地整合研究快照 | `c11481263abbf48c01b4b5ae5c928df5b2810f0b` | `research/ndu_completion_20261219` 下 1,985 个路径，包含一般递归、资源控制、真实文本实验、joint digits、原生/HIA 验证与未决问题 |
| 自然媒体与 PyAV 后继 | `27025a1e2a3e6f0f7211a5a7e870290792e5ee85` | 完整16视频 V10 assembly 证据、P4真实解码错误及 side-data 修复；本轮新 P16 与 E64 均已完成并独立检查，四模态联合训练另行验收 |

上述两个大型研究目录包不以相同包体出现在当前 main。这一事实来自 Git 树比较，不能自动推出每一个研究分支 Rust 修改都未合入；逐提交祖先关系和发布合并应由独立整合审阅判断。当前独立 clone 为稀疏/按需取 blob 的工作树，因此不存在于当前磁盘目录不等于不存在于 Git 树；本审计主要用 `git show <commit>:<path>` 读取精确版本。

主线 `docs/DEVELOPMENT.md`、`docs/STATUS.md`、`docs/CURRENT.json`、`docs/learning/ALGORITHM_STATUS.md` 是状态和资格登记入口。旧基线中的 D0/N0 或设计闭合标记不能替代当前源代码和实际结果；同样，源代码存在也不等于最终模型已验证。

## 3. 主线实际成熟度

| 能力 | 主线证据路径 | 已实现的范围与实际边界 |
| --- | --- | --- |
| 多模态输入 stem | `codex-rs/hepta-neuron/src/multimodal_stem.rs` | 有界 Q24 模态投影与 missing mask；是可执行 stem 合同，不是已经训练好的通用文字/语音/图像/视频 encoder |
| 共享 encoder 接口 | `codex-rs/hepta-neuron/src/shared_encoder.rs` | backend/shared feature batch 接口，显式容量限制；没有由此建立任务质量的通用联合表示 |
| Hepta 研究数值核 | `codex-rs/hepta-neuron/src/hcsn_qvi.rs`、`continuous_time.rs` | 研究 CPU QVI 推断与时钟规划合同；QVI 固定小模型和时间契约不等于全模态神经生成骨干 |
| 输出组合 owner | `codex-rs/hepta-ndu/src/modality_portfolio.rs` | MP1 固定成本、预算、最多两次精修、外部 continuation 驱动的动作选择与反馈；不自行计算真实神经 continuation |
| 通用生成反馈 | `codex-rs/hepta-ndu/src/feedback_generation.rs` | Emit/Refine 有界状态机、预算和反馈语义；模型执行与 continuation 估计由外部提供 |
| 生成结果接入 NDU | `codex-rs/hepta-ndu/src/generation_rollout.rs` | 将完整联合 rollout 的证据接入已有评价器，避免重复收费；是适配层，不是生成器或求解器 |
| 有限递归效用 | `codex-rs/hepta-ndu/src/recursive.rs`、`RECURSIVE_UTILITY.md` | 有界 Q32 有限序列递推与独立终值引用；不是对任意高维神经随机过程已求解的 FBSDE |
| 条件矩与协方差 | `codex-rs/hepta-ndu/src/conditional_moments.rs`、`covariance.rs` | 有界分层条件矩、全秩协方差线性求解、残差/条件限制；前提和统计识别仍须由实际实验支持 |
| 学习 Bellman/operator | `codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md`、`src/lib.rs`、`src/learned.rs` | `train` 兼容入口仅构造调用者提供 continuation 的目标；另外确有 `fit_tabular_operator`，拟合冻结 sensor×action 网格的均值、范围和计数，未知格点拒绝，不是神经 critic |
| 学习转移模型 | `codex-rs/hepta-bellman-operator/src/world_model.rs` | 动作条件表格转移计数、精确归一的 Q32 分支概率及平均 outcome；只支持已有 state/action，预测不能冒充独立真实 outcome |
| 外部目标合同 | `codex-rs/hepta-objective/src/objective_function_v1.rs` | 成功条件、硬约束、软效用维度与资源禀赋的规范投影及绑定；它定义目标接口，不证明奖励对真实任务已经校准 |
| 持久运行与推断接口 | `codex-rs/hepta-runtime/ORGAN_COMPOSITION.md`、`codex-rs/hepta-infer-core/src/` | owner/执行/恢复/feature binding 等工程设施；需要实际 encoder、模型、预算结算及产品入口装配才能形成端到端应用 |

`modality_portfolio.rs` 的 MP1 固定预算为 351,232 MAC，初始化 3,584，四 decoder 成本为 6,656/69,632/53,248/200,704，各精修 8,704，最多两次。这些数值限定其研究 profile；不能直接用于任意大模型的 GPU 墙钟价格。

`hepta-bellman-operator/NATIVE_MAPPING.md` 明确把目标构造、表格拟合、模型资格、宿主加载和最终生产选择分开：上述 crate 不自行选择/激活在线策略。真实宿主测量、holdout 多步校准、OOD/变化点、未来窗口评价、保留与回退仍是集成义务。

## 4. 已有理论覆盖：本轮不应重复的内容

### 4.1 资源分配、风险暴露、样本数量已经区分

`c114812…:research/ndu_completion_20261219/conditional_bridge_20261219/MERTON_RESOURCE_ALLOCATION_ZH.md` 已明确区分三种物理机制：

- 线性随机输出/风险暴露的方差是二次型 `wᵀΣw`。
- 独立计算时钟份额的噪声振幅是 `sqrt(a_i)`；独立源下瞬时协方差按份额线性变化，相关源还存在平方根交叉项。
- 独立样本平均的方差随样本数倒数变化，不能把样本数和上述份额/暴露当成同一变量。

该文件也已有异质成本、离散预算、整数 DP 和贪心反例。重新指出三种方差不同是必要的解释，但不能把它包装成本轮新增理论或实际实验闭合。

`0da0c244…:experiments/multimodal_output_portfolio/control/continuation_20261217/MERTON_PHYSICAL_PORTFOLIO_NDU_ZH.md` 已区分真实物理组合与随机路由；`FINITE_RISK_WEIGHTED_FILTER_CONTROL_ZH.md` 已有有限隐藏状态下的风险加权过滤与控制论证。有限推导不自动提供真实模型的可观测状态估计器。

### 4.2 一般递归和条件状态也已有研究

`c114812…:research/ndu_completion_20261219/conditional_bridge_20261219/GENERAL_RECURSIVE_NDU_ZH.md` 涵盖一般递归、HJB/BSDE 与参数梯度前提；`discrete_recursive_20261220/finite_ndu.py` 是有限隐式递归实现，区分标量求根可解和 Bellman 单调性，包含有限控制与参数导数检查。

`generative_controller/critic.py`、`fit_critic.py` 是真实冻结文本生成控制器的条件矩/期望值拟合。`observation_projection/THEORY_ZH.md` 及 `main_integration_20261220/ENCODER_STATE_SUFFICIENCY_ZH.md` 已分析观察投影和 encoder 充分性。故“再添加 generic learned continuation”必须先说明它填补哪个真实任务缺口。

### 4.3 0da 研究分支也已有执行进展和明确负结果

`0da0c244…:experiments/multimodal_output_portfolio/control/continuation_20261217/{BLOCKER_ACCEPTANCE_ZH.md,NDU_MULTIMODAL_RESEARCH_DECISIONS_ZH.md}` 登记了以下实际执行原件。此次审计读了登记及其范围限定，没有重跑这些历史任务，故以下属于分支中已保存的报告证据：

- 联合 world-model 与 entropic backup 后继已有保留 joint atoms、count/N 和完整 continuation 的实现；修正 harness 后的固定测试快照记录 59/59 通过。旧 V1 的 mean-outcome/next-state 边际用途与新的联合接口并存，不能把“已有表格模型”混同为“全部联合分布消费者已接通”。
- 正常 Colab 的四媒体、两参数有限训练枚举 262,144 条路径，得到该固定参数类的结果；更大的历史反馈策略类仍存在更好值。它是有限 codec 机制，不是自然语义全模态大模型。
- 报告登记了 15 个固定模型资产、总计 1,525,810,627 字节的核验，以及 first12 真实四模态前向；完整 64-bank、真实四模态训练、decoder/生成策略获益和普通入口接线仍开放。不能据此说“没有真实多模态前向”，也不能说“全模态模型已训练闭合”。
- Natural36 是 8 张图、36 个预设计划的图像特征重构，尚无 NDU learner、像素或四模态联合输出。7→25 步的额外计算没有稳定的大幅质量收益；固定同图重构还应保留 identity-copy 对照。
- 25 步统一网格的共享 cursor 后继已有 12 端点、600 batch trace、36 checkpoint 的固定机制核对。它解决分段执行/恢复的一项语义问题，没有执行在线 NDU actor 或自然中间质量评价。
- policy90 的有限结构修复和逐态等价已验证特定表示障碍；没有新增训练/rollout/自然任务收益。count-tail v5 虽收紧区间，CE 改善区间仍跨零，登记 `accepted=false`。

这些先行结果进一步说明：真正缺口在真实输入、联合任务质量、可部署条件控制和成本闭环，而非缺少抽象有限例子。

### 4.4 自然媒体后继的当前原件核验

后续精确分支表明16个原视频已完成 V10 assembly，共1,956,384,776字节，不能再把它们写成尚未下载。本轮重新核对16份完整文件 SHA，以及445份依赖元数据共5,728,332字节；39个包的 METADATA/WHEEL/RECORD 和 av、NumPy、Pillow 的84份原生文件也已核对。该核验是当前安装与保留记录的身份一致性，不是独立 publisher wheel 证明，也没有替代真实 ABI 导入与解码。[当前准入](../ndu_natural_p16_20261223/evidence/current_admission.json)、[独立复核](../ndu_natural_p16_20261223/evidence/root_current_admission_review.json)。

旧 P4 在第一份 context 中因 PyAV19 的 side_data 迭代返回 Type 而失败，实际完成 context 为零、encoder forward 为零。新候选仅把该遍历改为保留原序的 `side_data[:]`，并恢复与 V10 assembly 相容的原 prepare；旧失败完整保留。11份新源及执行绑定在运行前公开核准，本轮单次 P16 已 succeeded、exit 0，收齐16 contexts、128份 clean/damaged 四媒体、16份轨迹及全部152原件，共2,115,973字节。实际墙钟61.397237秒、CPU58.702226秒、RSS高水位117,899,264字节。独立标准库核验首次通过128媒体格式、64损坏关系、80视频查询和256,000音频插值坐标；未重新解码原视频，也未重算未保存的原PCM值。[公开数值汇总](../ndu_natural_p16_20261223/evidence/P16_STATUS_SUMMARY.json)。

P16准备完成后，E64按原五科学源、当前P manifest/result和冻结资产单次成功完成16个上下文、64次encoder forward，language/vision/audio为64/32/16。全部295原件2,766,359字节已收齐并在原主机保留；实际墙钟501.274517秒、CPU467.640044秒、RSS高水位4,990,132,224字节。独立首跑核过98,304个有限F32词、64组raw→unit正向共线性与原norm界、16次拼接及144份P原件字节；不重放transformer内部张量，也没有执行生成器训练或质量评价。[E64实际结果](../ndu_natural_p16_20261223/e64_verification/README_ZH.md)。[E64源码与资源协议](../ndu_natural_p16_20261223/E64_PROTOCOL.json)、[最终执行前读回](../ndu_natural_p16_20261223/evidence/e64_readiness/final_preexecution_readback.json)。仓库经连接器确认是public；媒体包及逐context来源记录尚待具体公开授权，完整私有原件保留。公开的数值摘要不把文件披露或四模态学习记为已完成。

## 5. 已恢复的真实 joint digits 证据

完整原包身份：`hepta-ndu-joint-20261220.tar.xz`，9,199,020 字节，SHA-256 `fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b`。本次验证身份并以受控路径解包到独立 scratch，共 584 项，原源码没有修改。包内的 terminal-law 大缓存被原交付省略；保存的 per-input metrics、sampled images、traces、checkpoint、data 均可用于核对。

源证据在 `c114812…:research/ndu_completion_20261219/joint_control_digits_20261220/{model.py,train.py,data.py,REPORT_ZH.md,FIVE_ROUTE_COST_AND_ADAPTIVITY_ZH.md}`。完整归档在独立工作目录受控恢复，未修改旧工作树或原源码。

### 5.1 实际模型和任务

数据是 sklearn digits 的 8×8 重建和数字 token 双输出：1078 个训练图像、359 validation、360 test；同一 360 test 被三个种子复用，不能当作 1080 个独立任务，也不是 writer-independent 划分。观测输入含缺失/噪声像素和 mask，encoder 是 128→32→16，文本 head 16→10，图像 head 16→64。T/I refiners 由共享状态、当前 token 和当前图像驱动。

根节点先抽样 token，再选择 STOP/T/I；最多各执行一次 T 与 I。五路线为 STOP/T/TI/I/IT，叶数分别 10/100/100/10/100，共 320。训练直接枚举完整终端概率律并微分，**没有 critic**。不能把该负结果归咎于 critic 残差。

原静态路线生成成本为 5792/8992/13920/10720/13920 MAC；动态 actor 为每次 1536 MAC，动态终端成本为 7328/12064/16992/13792/16992。费用价格固定为 `5e-6` 每 MAC，硬预算 18000；静态路线不执行控制器。

终端质量为 `1[text correct] × (1 - foreground-weighted pixel MSE)`。数字 token 不正确时，图像改善没有该终端质量收益；净值改善不自动意味着像素质量或所有模态同时改善。

### 5.2 原负结果及新算出的原因分解

原 joint 相比 supervised+controller 的 test 动态净值平均提升约 0.018399，但全部 12 个 seed×arm 动态策略都输各自 validation 选择的静态路线 T。joint 平均动态净值约 0.565405，同 checkpoint 静态 T 约 0.583673，差约 −0.018267；像素重建质量也未建立全面改善。

原文件已证明 `dynamic − static = S − M − actor_fee`。本次读取原保存逐输入分数重新计算实际 S/M，而非仅引用一个上界：

| joint seed，test | 选择收益 S | 静态混合损失 M | actor 费用 | 动态相对静态 T |
| --- | ---: | ---: | ---: | ---: |
| 1103 | 0.000012165 | 0.002205876 | 0.015304018 | −0.017497757 |
| 2207 | 0.000022289 | 0.003686577 | 0.015281078 | −0.018945398 |
| 3301 | 0.000051854 | 0.003143421 | 0.015267200 | −0.018358796 |

所有 12 个冻结策略即使免去 actor 费用，`S−M` 仍为负。因此仅把原策略加速或把控制费从账本删除不能修复这一结论。原模型基本选 T，偶尔偏离产生的混合损失大于实际条件选择收益。

使用真实目标逐输入选择固定路线的事后诊断在三个 joint seed 上仍有约 0.0170/0.0158/0.0109 净值空间，但这不是可部署策略，且只涉及初始固定路线类；不能把它当作所有使用后续 token 历史的自适应策略类上界。它仅说明应该研究可见状态能预测多少异质收益。

新分解原件：`evidence/audit/joint_digits_failure_decomposition.json`；公开复核脚本为 `analyze_baseline.py`。这是已使用开发评价集上的诊断，不能被说成独立确认。

## 6. 本轮实现的针对性闭环

本轮选择冻结真实 joint generator，训练廉价的可见状态 continuation heads，保持原任务质量、费用和硬预算。子头与根头按原 training 的完整图像 ID 分离训练；根标签评价冻结后续子策略的实际动作，不能按隐藏目标在后续节点直接取最大值。比较同 checkpoint 的五静态路线、旧动态策略与新控制策略，并单独保留质量、成本及真实选中路径。

`research/ndu_continuation_20261223/numpy_model.py` 已实现无 PyTorch 依赖的原冻结生成器回放：90/100 维可见特征、完整 320 叶转移、独立 target scoring 和只执行选中 refiner 的单路径 rollout。100 维是在原 90 维上增加当前 text probability；这是特征消融，不能据此声称原特定两精修模型的 90 维状态必然不满足 Markov 条件。尤其 T 后执行 I 的图像只依赖当前 token j、h、image0，`imageTI[n,i,j]=imageI[n,j]`。

独立数值核对已完成：

- validation/test × 3 seeds × 4 arms 共 24 组；5 静态路线与原 actor 动态指标逐输入最大绝对误差 `7.748603820800781e-7`。
- 重建旧控制器 320 叶 law 的总质量偏差最大 `4.1600986766532344e-7`；原 trace action probability 最大误差 `2.384185791015625e-7`。
- 17,256 张原 sampled uint8 图像中 11 张有最多 1 灰度差，其余完全一致。不同 float32 实现及舍入不构成 byte-identical cache 声明。
- 两个真实输入 × 两个宽度 × 全 320 条 token 终端路径，共 1280 次 selected-path 核对；只调用所选 refiners，路线、token、MAC 正确，图像最大误差 `1.1920928955078125e-7`。

核对原件为 `evidence/audit/numpy_replay_identity.json` 和 `evidence/audit/numpy_rollout_identity.json`。原 terminal-law cache 没有在归档内，不能声称本次与该缺失缓存逐字节比较。

本轮 V1/V2 均已真实完成 Colab 拟合、评价、产物收取和释放。公开证据分别在 `evidence/v1/` 与 `evidence/v2/`；版本发布身份在 `PUBLICATION.json`。下文只报告该固定实验范围，不把同一冻结 digits 上的改进推广成全模态大模型已完成。

### 6.1 当前 runner/fitter 接口审阅

初次 V1 审阅读取 `fit_policy.py`、`runner.py`、`PROTOCOL.json`、`METHOD.md` 与当时的四项行为测试；其 additive heads 为 `[d,k]`/`[k]`。当前 V2 已增加两项行为测试，共六项，token-conditioned bank 为 `[10,d,k]`/`[10,k]`，每次按实际当前 token 选择一份 `[d,k]`/`[k]`。这两个版本均与对应 NumPy core 接口相容，不能把 V1 的四项测试和单组形状写成当前 V2 的完整状态。

两版的 root T/I 顺序与 STOP 平局规则一致；T 后 `q0[:,None,:]` 是正确的新 token 停止质量；I 后 T 期望用 `p_it*q_it`；根标签使用冻结 child 的实际动作；两阶段控制费用与单路径执行一致。概率总和 gate 已从不适用的 `1e-10` 改为符合原 float32 law 的 `2e-6`。测试与独立审阅原件分别见 `evidence/audit/SOURCE_REVIEW_V1.md`、`evidence/audit/SOURCE_REVIEW_V2.md` 和 `test_continuation.py`。

训练 child/root 按图像分离、validation 选择、随后写 selection seal，再读取 test 的调用顺序符合协议；原 test 已复用的限制也已写明。此次静态审阅没有发现新的目标标签进入 core rollout 的路径。实际运行还保存了同一顺序下封存的 `policies.json`，评分强制重新读封存策略并检查 split 摘要。

初审指出的两点可复核性缺口已经修复，并在实际 V1/V2 产物中核到：`fit_head` 保存训练响应加权 MSE/MAE、目标范围、有效权重和正则化系统条件数；validation 保存单独的响应诊断，不再用 normal-equation residual 代替预测误差。`selection_inputs.json` 保存 train/validation inputs/targets 摘要，`scoring_inputs.json` 保存 test inputs/targets 摘要；外层 dispatch 另绑定输入归档和源代码身份。故这两项不应继续列为未关闭的源码 blocker。

V2 的独立审阅见 `evidence/audit/SOURCE_REVIEW_V2.md`：按当前 token 的系数 bank 选择没有使用真实 label；after-T 正确使用重新采样的 j，after-I 仍使用 i。训练与单路径执行分别验证真实状态概率、固定 child 决策和代价。该审阅另执行 300 条强制 token 路径覆盖全部五路线，不重训、不读取 validation/test。

### 6.2 实际 V1/V2 结果与可得结论

V1 发布源码 `9b0495cb42b13068b5ff451d719f952c32cf27d3`，加法特征的 width100 头在三个种子的 validation 都输免控制器费用的静态 T；test 主差值为 −0.0015196658，按图像配对 bootstrap 95% 区间为 `[−0.0015917110, −0.0014593998]`。所有根路径几乎都 T，主要保留了约 0.0015 的决策费用。不能把这一真实负结果改写成“已经有收益”。

V2 发布源码 `d215b4eb4595fc53379b8e3577704c262d8c8871`，让当前 token 选择一份线性系数，使输入×当前 token 的条件关系可表达。width100 的系数/偏置总数由 404 增为 4040，但只计算被选择的一份，root/child dense MAC 仍为 200/100；索引、访存、系数检查和运行时开销并未因此消失。其三个 validation 均选择动态，test 结果为：

| seed | V2 选择收益 S | 静态混合损失 M | 控制费用 | V2 − 免控制器费用的静态 T |
| --- | ---: | ---: | ---: | ---: |
| 1103 | 0.058739192 | 0.047724279 | 0.001319559 | +0.009695354 |
| 2207 | 0.053111877 | 0.046834689 | 0.001340711 | +0.004936477 |
| 3301 | 0.052328441 | 0.044126822 | 0.001319940 | +0.006881679 |

`S−M−fee` 的逐种子残差在数值舍入范围内。平均差 +0.0071711698，按同一图像跨种子配对 bootstrap 的 95% 区间 `[+0.0048749138,+0.0094976293]`。这是完整终端律上的期望结果；一次 sampled rollout 的随机收益不要求每个种子都胜，不能混用两种评价。

三个种子数字 token 正确率从静态的 0.638593/0.664581/0.684507 提高到 0.647139/0.669244/0.689451；像素误差从 0.055458/0.057000/0.053134 降至 0.054633/0.054744/0.052103。平均 MAC 为 8800.96/9253.65/8722.84；其中一个种子高于静态的约 8992，不能声称每个模型都降低计算量。

V2是在看过 V1 后继续开发，并复用了同一组 360 个图像；三个 generator seed 不是三套新数据。上述开发结果本身支持“小任务存在可学习且能覆盖控制 MAC 费用的条件策略”这一窄结论，不能当作独立确认。原 360 图像实际一次抽样的平均动态−静态净效用差仍为 **−0.0005070371**；完整期望为正不允许删除这个负结果。条件噪声诊断的 MCSE 为 0.0105933021、z 为 −0.7248174，只针对固定 law 的随机抽样，不是数据泛化 CI。[结果总报告](RESULTS_ZH.md)、[条件噪声诊断](evidence/v2/sampling_noise_diagnostic.json)。

### 6.3 未用官方分区的完整确认与有限核验

冻结协议 SHA-256 为 `d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611`。Colab 已完成并收取完整 9,221,712 字节 ZIP，SHA-256 为 `fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264`；提交与释放各一次。没有训练、重新选 head、路线、fallback、corruption 或样本子集。[原产物](evidence/confirmation/confirmation_results.zip)、[执行回执](evidence/confirmation/public_execution_receipt.json)。

来源 gate 在读取新 tra 前，将官方 tes 的全部 1797 行按原始 ID 精确对齐旧数据；独立 checker 进一步核对全部 3823 个 tra 行及逐位 corruption。tra 内重复像素组和与 tes 同像素的 tra 行均为 0，全部行保留。22,938 条实际路径的动作、token、路线、整数 MAC 与预算逐项核对；5000 个同图像行配对 bootstrap 值逐值相同。主净效用差 +0.0071306314568；三个 seed 差为 +0.0096822840503、+0.0058852706793、+0.0058243396408。

pooled 期望差为 accuracy +0.00552891882、G +0.00627591037、weighted MSE −0.00119581111、MAC −170.94421790。实际一次抽样均值净效用差为 +0.00351163601，但并非每个 seed 的每项 sampled 质量都改善；seed 2207 的期望 MAC 增加约 50.44574，不能声称每个模型都节省计算。[逐指标核验](evidence/confirmation/independent_audit/metrics.csv)。

首次 checker 的 $2\times10^{-7}$ score 容忍确实失败：18,660 次调用中 10 次超限，最大差 $8.124998585\times10^{-7}$。NumPy 2.4.6 生成端与 2.3.5 核验端的最大图像差为 $1.192092896\times10^{-7}$；全部 score 误差均小于记录决策余量，全部离散字段一致。最终明确采用此前 HIA native 已有的 $2\times10^{-6}$ 跨版本 profile，原更紧阈值失败保留，没有修改实验或结果。首次临时失败文件在环境重连后丢失，现记录注明由工具日志恢复，不能当作该原文件原字节。[首次失败](confirmation/CHECKER_FIRST_FAILURE.json)、[完整诊断](evidence/confirmation/score_replay_diagnostics.json)、[最终核验](evidence/confirmation/independent_audit/summary.json)。

独立积分另写 bank 决策、终值与费用求和，最大效用误差约 $8.23\times10^{-7}$、expected MAC 误差约 0.0039063；生成状态转移仍复用冻结 NumPy core。同源重放是可重现性证据，不是第二套独立神经内核或未来状态统一误差界。官方元数据声明不同 writer 集合，但无逐行 writer ID；区间没有 writer 聚类校正，不含重新训练或新 benchmark 不确定性。

另外完成全部五固定路线的事后强对照，三个 seed 及 pooled 的最佳静态路线仍是 T。该诊断没有改变原 primary/CI 或部署策略；冻结动态相对 T 的 pooled ΔG 为正、ΔMAC 为负，仅支持这个固定对照和线性登记费用的代数比较，不能推广成全成本或全策略最优。[五路线诊断](evidence/confirmation/posthoc_static_routes.json)。原确认 raw 实现的动态/静态实际循环合计为 13.702644/2.164813 秒，动态约慢 6.33 倍；MAC 获益不等于端到端速度获益。随后完整执行并独立核验五组同进程性能实验：预备 NumPy 相对 raw 快 7.398593 倍，但仍比静态 T 慢 6.9257%；HIA 相对预备 NumPy 又慢 8.4572%。全部预备动态输出逐字节相同，17 MB 完整原包按精确字节分卷保留。[性能完整结果](inference_benchmark/RESULTS_ZH.md)。

## 7. HIA 的实际用途与边界

c114 状态报告引用的 HIA 证据包含 376 个唯一输入的四候选整数核，以及 17 状态有限求解器到 HIA 的精确桥接。joint digits 原包还记录 8628 条路径、17256 次控制调用，greedy actor 全部 T→STOP，对齐并不等同于真实推理加速。

HIA 适合先承接有明确输入/输出/成本的控制核：dot product、预算合法性、threshold/argmax、确定平局规则、精修/停止状态机和恢复。它不能仅凭语言名称解决 encoder 充分性、奖励校准、critic 偏差或端到端梯度。大张量算子、自动微分、GPU/NPU 后端、分布式训练和权重更新必须各有实现与测量。

主线 `.hia/.hepta` 扩展路径共 13 项，此数值只是源码盘点，不是语言功能评测。对新线性 continuation heads，HIA 若要声明落地，必须实际核对同特征的 score、margin 边界、动作、token 随机流、图像、路线和 MAC，并测量匹配硬件上的控制时延；float score 相近不能保证阈值附近动作相同。

### 7.1 本轮已完成的 HIA 控制接入

`hia_gate/gate.hia` 实现六个 u32 输入的预算、阈值和 STOP/T/I 核。已真实导入 Core、HIA direct emit 为 object/ELF，并完成 Core admission、encoding check 和独立 Core→最终 ELF 的全输入模型 refinement；没有依赖 C/Rust/LLVM codegen 或外部汇编器。GNU ld 只链接生成对象。精确 Core/ELF、profile、完整 scoped checks 和脱敏原件均在 `hia_gate/`，不会以报告文字替代真实回执。

控制核保留 root 的未来 child 费用、精修的 3200/4928 MAC、18000 硬预算、严格阈值和 T 优先平局规则。浮点线性头、encoder 与 refiners 仍在 NumPy；HIA 消费已经得到的量化 scores。adapter 只读封存 policy 和实际 trace，不读 targets/labels，逐路径核对状态、行动、路线和成本。

| 实际原生比较 | V1 | V2 |
| --- | ---: | ---: |
| 1080 条 rollout 中实际达到的决策 | 2160 | 1798 |
| 另加同一套边界 case | 252 | 252 |
| 真实 ELF 调用数 | 2412 | 2050 |
| float/Q24/native 动作差异 | 0 | 0 |
| 最小 score−threshold 绝对距离 | 0.000317970 | 0.000024023 |

量化为 Q24 加无符号偏置，舍入误差最多 `2^-25`，非有限或超出范围直接拒绝。上述全部真实路径保持动作，从而保持已记录路径的选择与账本；它没有重新执行完整神经生成器，也没有证明未来任意接近阈值的浮点输入都等价。V2 更丰富的 STOP、T、I、IT、TI 路线仍逐项通过，证明接口不依赖 additive 或 token-bank 的 head family。

独立 Safe Core 模型检查 238 条机器指令、16 条机器终端路径；五项 SMT 义务得到预期 sat/unsat。可信前提包括独立 Python Core/x86/ELF 模型、Z3、合规调用者、loader/libc；未证明完整硬件 ISA、整个 HIA 语言、并发/信号/故障、checker 自身或时间性质。`hia_gate/machine_validation.json` 逐项保留这些边界。

另有真实 HIA evaluate 的 252-case workload 完成回执；该次使用同一 ELF 作 baseline/candidate，结果 unchanged，明确不声称优化获益。本地调用总计 4462，但其中重复了两次同一套 252 边界，不能扩大为更多不同边界。完整 measurement/成本账本的后续只读分页存在原 job 目录缺失，已记录缺页，不补造完整本地账本，也未重提未知执行。当前证明和功能执行闭合了这一标量控制核的特定资格，不关闭完整训练/推理 HIA 化或速度收益 blocker。

### 7.2 HIA 已进一步真正驱动 V2 逐步生成

在分数/路径回放通过之后，本轮新增 `hia_gate/native_rollout.py`，以精确 V2 `d215b4eb…` 的源码与 policy seal 重新执行全部 1080 条动态生成路径。每一步先由冻结 NumPy encoder/head 产生当前 scores，再调用已验证的 HIA `choose`，由其返回值立即决定实际执行 T、I 或停止。原参考 trace 和 clean target 在全部生成完成且 seal 写出之后才读取；没有用保存的 score 或原 float 动作驱动新路径。

真实生成中调用 HIA 1798 次，实际执行 T refiner 639 次、I refiner 245 次。token、route、action、MAC、forced-stop 全部与原 V2 一致，最大实际 MAC 14220，没有越过 18000 预算。跨本地 NumPy 2.3.5 与 Colab 2.4.6，图像最大差 `5.960464477539063e-8`，score 最大差 `2.8758247871962794e-7`；13 个量化分数坐标改变、最多 5 个 Q24 单位，但没有动作变化。以同一独立 float64 评分函数比较，最大逐图净效用差为 `5.939966296608645e-10`。

`hia_gate/live_v2/receipt.json`、generation seal、压缩的完整输出与逐路径比较记录保存了真实执行证据。量化/参数准备共约 0.010963 秒，ctypes 调用共约 0.007627 秒，包含浮点模型的三个生成循环合计约 1.21104 秒；这些是带计时器、Python 和 FFI 开销的单次记录，不是端到端加速对照。此步骤关闭了“新 HIA 核只做事后 trace 比较、尚未实际驱动生成”的接入子项；浮点头、生成器、训练和效用评价仍在 NumPy。

### 7.3 固定生成器组合求解与固定头数学进展

固定公共历史上的组合求解器已经实现物理 occupancy、严格正动作下限、精确条件核、固定精度 CE 上下界、连续 LP 导出与精确 primal/dual/Farkas 检查。首次18项合成资格全部通过，12项预期拒绝原trace保留；root核对完整165成员归档和41份来源前后身份。完整原件driver的首次12项资格已通过，随后对三臂全部15个固定训练图完成30个请求，所有完整门及原包逐成员检查通过。[全部数值](../ndu_natural_portfolio_results_20261223/RESULTS_ZH.md)显示每图FREE都选择(1,1,1,1,12)，CE提升主要来自费用下降，文本仍精确为零、失败质量为1，hard-zero全不可行。独立路径reader的15项合成资格通过；旧实际15图路径检查曾观察到native退出0，但执行宿主断连后尚未读到其内层终态与完整原归档，因此该子项仍未验收，不能写为从未执行或已通过。后继通用全局约束LP optimizer与a16固定图适配已另行完成，见下节；共享神经策略的可实现性证明仍开放。[源码与范围](../ndu_natural_portfolio_solver_20261223/IMPLEMENTATION_ZH.md)、[首次资格](../ndu_natural_portfolio_solver_20261223/evidence/synthetic_first/SUMMARY.json)。

固定文本头的理想实数损失已证明凸、一般不强凸，显式矩阵梯度与17×17 Gram给出可核验的光滑上界。实际threshold=20分支在可达阈值处存在微小实数向下跳，已量化其与理想函数至多log(1+exp(-20))的目标差；F32 Adam、全模型联合训练及实际NDU最优性各有独立边界。原32步计划没有更改。[完整推导](../ndu_natural_proposal_20261223/FIXED_HEAD_CONVEXITY_ZH.md)。

输入依赖诊断已实现并实际执行：五个固定检查点、八个训练输入的25张8×8表共1600个单元全部保留；独立读取器从原媒体重算6096项质量，未重新运行模型。head8的文字D约0.199167257981、错配B约0.161884451501、Delta约0.037282806479；后继评价分区的Delta降到约0.003476977487。两组各自的目标组成不同，这不是总体显著性比较。三种非文字模态的配对优势仍接近零，所有正负数值均保留。[训练分区完整配对结果](../ndu_natural_proposal_20261223/CONTENT_PAIRING_RESULTS_ZH.md)。该诊断把内容与费用分开，不以结构完成、路径数或SSE分数替代输入条件语义能力。[诊断定义](../ndu_natural_proposal_20261223/INPUT_DEPENDENCE_DIAGNOSTIC_ZH.md)。

能力训练的[完整报告](../ndu_natural_proposal_20261223/CAPABILITY_TRAIN_RESULTS_ZH.md)保留五个检查点、所有接受与拒绝理由、30件native原件及独立审计的全部51文件。72次语义目标读取全部来自训练分区，评价读取为0。即使只更新文本头，公开历史分组也由64变为72，因此新的a16检查点必须重新构建条件图，不能沿用旧图只替换终端奖励。新a16适配器已完成：首次19项资格通过后，对五个检查点重建图并执行十个请求，139份内层和256份外层原件已完整核验；第一版结果序列化失败保留，修复版另行执行。初始头在hard-zero约束下仍不可行；其余四检查点的FREE与hard-zero给出相同解，正CE增益主要来自省费。[五图实际结果](../ndu_a16_proposal_portfolio_20261223/actual_v4_results/RESULTS_ZH.md)。

[固定头可分性与正支持推导](../ndu_natural_proposal_20261223/FIXED_HEAD_SEPARATION_ZH.md)进一步给出精确二类盒约束margin、条件CE下界和正动作下限导致的错误概率下界。严格可分、正margin、非空文本及输入条件语义能力各有不同验收条件；这些证明没有改变既定32步实验。

### 7.4 全局约束、整数部署与递归 NDU

通用二阶段有理数LP优化器已完成首次27组资格；独立算术读取器核对23个原tableau、24份primal/dual/Farkas见证，并检查四项错误拒绝，不重跑优化器。[推导与接口](../ndu_natural_portfolio_lp_20261223/SIMPLEX_DERIVATION_ZH.md)、[结果](../ndu_natural_portfolio_lp_20261223/RESULTS_ZH.md)。它解决固定生成器、固定公共条件核、终端指数效用和线性全局约束下的连续占用流问题；离散count16与连续单纯形不是同一可行域。

a16全局约束适配器的首次10组资格、18项预定拒绝及16份完整/约化见证均已独立复算。双上下文示例的第一动作总概率精确为1/3：两行分别为(29/48,1/16,1/16,1/16,5/24)和(1/16,1/16,1/16,1/16,3/4)。该总概率不在等权两行count16政策的1/32格点上，不能把连续最优解当作count16可执行解。[完整资格与算术结果](../ndu_a16_constrained_runtime_20261223/qualification_results/RESULTS_ZH.md)。这是已固定合成合同的完整精确结果，未对真实自然模型做新的受约束训练。

整数化给出五动作正下界政策的稳定最大余数构造、TV≤6/(5M)及有限路径误差传播。首次74行、29个拒绝与独立完整285成员核验已完成。[整数化结果](../ndu_natural_hia_quantization_20261223/saved_audit_v1/RESULTS_ZH.md)。当前M=16政策嵌入M=256无损；对一般连续解仍需计入量化误差或按精确有理分母部署。

HIA整数采样核v4已通过Core、机器编码及独立native验证，两份原生核与两个VM在452合法加21非法输入上全部匹配。v4把等价u64上界改写成验证器可处理的形式，未改变域、预算或既定473项工作量。候选指令409→397、执行步432→420、栈856→824字节，但单次调用计时不构成可靠速度获益证据。旧v1–v3的UNKNOWN结果及首个回执绑定错误均保留。[HIA结果与证明边界](../ndu_natural_hia_quantization_20261223/hia_v4_results/RESULTS_ZH.md)。证明依赖声明的Python/Core/x86/ELF/Z3及ABI模型，不代表整个神经模型或硬件已经证明。

[递归偏好合同](../ndu_recursive_profile_20261223/DESIGN_ZH.md)对V=c+gamma CE_kappa(r+beta V')给出有效风险lambda=kappa/gamma。当根lambda匹配根聚合风险且每条继续边满足lambda_child=kappa_parent beta时，指数变换才能逐边消去后继矩的非线性幂；中间累计奖励还需适当公开状态。正count16反例的矩中点缺口精确为1/2048，一般递归NDU不能直接复用终端占用流线性目标。首次11组与11项预定拒绝检查已通过，root核对完整48成员并重算反例和M48算术。[资格结果](../ndu_recursive_profile_20261223/qualification_results/RESULTS_ZH.md)。共同分母接口可把上述全局解无损表示为M=48、计数(29,3,3,3,10)与(3,3,3,3,36)，超ABI分母明确拒绝。后继有限DAG递归求值/反向后端及Torch桥已经完成；第7.6节进一步登记一次实际自然输入联合更新。该更新使用风险时钟兼容的固定κ=γ=β=1特例，未把一般递归偏好缩成同一终端模型。

### 7.5 实际条件质量、完整状态与递归效用后端

固定initial/head8评价的35份执行源码、39份独立读取器源码及完整参数字节已冻结核对；实际评价16棵树、1168叶、1216次payload保留完整输出。独立审计重算全部640个跨目标单元、9344个叶—目标组合和2064项唯一质量缓存。普通收取与专属Colab资源释放均完成。[实际评价](../ndu_heldout_eval_audit_20261223/RESULTS_ZH.md)。

文字有效非空的改善及CE提升是真实固定检查点差异，非文字原字节、计数政策、状态字、费用和深度相同。未量化CE增益的数值界约为[0.08860652612435056,0.08860652659001185]，该区间包含Q32终值误差，不是统计置信区间。head8文字正确配对D=0.143149357805、错配B=0.139672380318、Delta=0.003476977487。八个输入属于此前使用过的评价分区，未重新训练或重选检查点。

新增[固定灰图/静音诊断](../ndu_natural_proposal_20261223/zero_raw_baseline/RESULTS_ZH.md)使用另一组原八个训练目标。三个原始非文本头全取零，经原codec得到RGB128图像/视频和全零PCM；常量图像q=0.937158229407、音频q=0.999760439326、视频q=0.935204362411。initial与head8的图像、视频只分别减少常量基线0.882507%和0.864571%的SSE，音频SSE增加0.571591%。原高绝对q主要反映当前指标尺度，尚不足以说明内容生成良好。本项只编码三个常量、解码24个训练目标并重聚合原16棵树；未定义完整常量生成器的费用或NDU。

[条件质量推导](../ndu_natural_proposal_20261223/CONDITIONAL_QUALITY_ZH.md)给出a(x,y)=q(x,y)−E_X' q(X',y)。输入与输出独立时其期望为零；q在[0,1]时，配对优势Delta满足I(X;Y)≥2Delta²。有限八行均匀独立配对与排除自身的错配不同：前者为后者的7/8。当前评价文字的均匀配对优势约0.003042355301，仅给很小的互信息下界，不能把下界当作互信息估计或语义保证。训练若使用该目标，负样本律及任务阈值应事前固定；原研究的评分和选择保持原定义。

[已保存特征几何](../ndu_natural_proposal_20261223/head_geometry/HEAD_GEOMETRY_ZH.md)进一步定位到具体接口：原152个训练site只有40种创新前状态，完整增广矩阵精确列秩17。固定动作后继的context均方根尺度约为根的0.00733。对box B=4的实数仿射头，两个目标类不同的输入若均有margin m，则m≤4||h_i−h_j||_1；原根28对的必要界为0.25724至0.68013，后继原状态对应最近界为0.001779至0.005283。满秩、信息充分性和有界读出的分离尺度须分别判断。重建tanh后的界另有明确误差口径，不冒充未保存的原Torch逐字特征。

原已运行模型的PhaseMedia.initial调用Hepta动力学，而advance调用基础MLP。完整16维phase state的仿射读出本身可逆；接口缺口在于跨步MLP替换、F32往返和固定零输入。新的[连续状态模块](../ndu_continuous_carry_20261223/DESIGN_ZH.md)现已实现：完整F64状态跨步携带，F32仅作读出，有界公开反馈进入驱动，并返回初态、逐步/held输入和全部28个body坐标的VJP。首次16项数值检查通过；12个方向的最大有限差分误差约4.82e−11。[结果](../ndu_continuous_carry_20261223/RESULTS_ZH.md)与[稳定性推导](../ndu_continuous_carry_20261223/STABILITY_ZH.md)明确分开前向有界、离散线性稳定与梯度/增量收缩。

[连续状态Torch桥](../ndu_continuous_carry_20261223/TORCH_RESULTS_ZH.md)已在一次Colab运行完成三项连接检查，全部原件收取且自有资源释放；保存的443个梯度坐标actual/reference最大差为零。它覆盖完整状态、两步共享参数、公开反馈和F64/F32读出接线，未执行新的自然任务训练。固定旧MLP与连续carry的[成对实际测量](../ndu_carry_state_measurement_20261223/RESULTS_ZH.md)现已完成。八个训练context上，旧固定动作后继RMS为根的0.007322至0.007334；零驱动carry为根的1.126419倍。28对输入中25对L1增大、3对缩小，未声称逐对单调分离。原MLP使用初始未训练flow，carry没有实际head/policy/质量评估；该测量支持保留条件几何的接口修复，不证明生成质量或速度优势。独立读取器核对896个保存数值词、336对几何、224项分动作对比，模型未重跑。

[有限DAG递归NDU后端](../ndu_recursive_dag_20261223/README_ZH.md)也已实现，定义V=c+gamma CE_kappa(r+beta V_child)，支持共享子图、策略与条件核logits，以及全部数值参数的一阶pullback；首次六项检查通过。它覆盖声明的有限支持与数值域，不代表任意连续时间SDU/FBSDE。[递归NDU Torch桥](../ndu_recursive_dag_20261223/TORCH_RESULTS_ZH.md)两项连接检查现已在单次Colab请求中完成，覆盖共享终端/别名和风险时钟不匹配的两步carry连接。独立读取器核对207个F64数组、4428个数值词，175个梯度坐标actual/reference最大差为零；共享参数与两步cotangent加法一致。这个核验使用保存值，未独立重演非线性物理VJP。该请求与成对测量一起COLLECTED，自有runtime已释放。kappa属于外部偏好或另行校准，不能自由放入模型最大化器来制造效用上升。

新的 [StatefulPhaseMedia](../ndu_stateful_phase_media_20261223/README_ZH.md) 与 [实际count16/codec消费者](../ndu_stateful_actual_20261223/README_ZH.md)已完成源码审阅和发布：共享18参数块、完整F64状态跨步、实际公开反馈、9决策节点/76输出/73叶/81边，评分在完整生成后另行读取目标。固定完整head8及train8..15输入已[实际准备并保全](../ndu_stateful_train_inputs_20261223/evidence/first_preparation_summary.json)。随后唯一实际联合更新已经完成，准确数值与结论见第7.6节。


### 7.6 首次实际持续状态联合更新：梯度正确，真实输出收益为负

已固定完整head8、八个原训练context、原四模态目标、研究价格和唯一一步更新，在Colab完成持续F64状态、公开反馈、adapter、四个头、policy与Hepta body的联合求导及更新。共享18个活动参数块共825,228个坐标，两份保存梯度逐项最大差为0；单次步长1/8、box投影及F32/F64参数词由独立读取器重现，实际参数变化L2约0.01098415。原四个大encoder保持冻结，只训练小adapter；phase.U_0四个坐标本次梯度为0，与初始held输入为0一致。[完整结果](../ndu_stateful_saved_audit_20261223/results/RESULTS_ZH.md)。

| 指标 | before | 固定一步after | after−before |
| --- | ---: | ---: | ---: |
| 连续代理平均条件CE | 0.198054802712 | 0.199003543511 | +0.000948740800 |
| 实际原codec平均条件CE | 0.283821154593 | 0.278623867152 | −0.005197287442 |
| 实际原codec pooled CE | 0.283141944321 | 0.277552000982 | −0.005589943339 |
| 实际联合质量G | 0.487080665141 | 0.476715280196 | −0.010365384945 |
| 实际研究费用 | 0.201278686523 | 0.196289062500 | −0.004989624023 |
| 实际文字质量 | 0.204681486591 | 0.188096744835 | −0.016584741756 |
| G正确配对减错配 | 0.025054135087 | 0.023663883740 | −0.001390251347 |
| 有效且非空文字完成概率 | 1 | 1 | 0 |

72个before节点的raw policy均匀，经破平手取整为(4,3,3,3,3)；after全部变为(3,3,3,3,4)，即把文字refinement的一个count移给STOP。原归一化概率TV最大约0.004762，而整数政策TV为1/16。STOP概率从87/256升到7/16，期望refinement深度从377/256降到21/16。费用减少未抵消质量损失；相同的72次残差迁移不能作为学得输入条件控制的证据。真实图像q略升，音频和视频q略降，三个非文本正确配对减错配均仍为负。

科学任务只提交1次，native exit0；完整1,672成员、130,263,906原始字节已保存，科学ZIP为98,448,793字节。普通收取与自有Colab runtime/kernel释放完成。唯一保存结果读取器和后置字节门均exit0，检查完整1,585科学文件、78个二进制文件、16实际树、1,168叶、640配对单元及9,344叶—目标对。此处的PASS表示数值/字节核验成功；真实输出收益未通过，after没有被登记为可交付改善。全部负结果保留，未按结果重跑、换目标或重选检查点。CE使用既定F64工程检查，并非外向区间或统计置信区间。

[代理到实际输出的误差分解](../ndu_soft_actual_transfer_20261223/SOFT_ACTUAL_TRANSFER_ZH.md)将同状态整数化、反馈引起的状态变化、指标本身差异分别处理。代理增量只有超过before与after的误差界之和，才能转移为实际增益；TV小甚至为0本身都不够。[递归成本与伴随](../ndu_recursive_running_cost_20261223/RUNNING_COSTS_AND_ADJOINT_ZH.md)同时区分当前节点成本、动作/结果成本、真实运行成本和离线枚举/训练成本。当前研究价格未成为设备实测价格。

### 7.7 实际退化的归因与精确整数策略桥

[固定保存路径诊断](../ndu_stateful_law_reweight_20261223/results/RESULTS_ZH.md)已完成三种法则、四种payload/概率组合、八个原训练context，共96格与7008条加权叶。M16原对角的所有精确期望与既有独立审计一致，两种CE变化差均为0。

| 同一下限概率法则 | 实际平均条件CE变化 | 概率Shapley贡献 | 输出内容/反馈贡献 |
| --- | ---: | ---: | ---: |
| 原M16 | −0.005197287442 | +0.007037711294 | −0.012234998735 |
| 连续中心 | −0.011884134047 | +0.000443721620 | −0.012327855667 |
| M256 | −0.011875111912 | +0.000447324578 | −0.012322436491 |

原概率变化在两种替换顺序下均提高有限表净效用。固定before输出只换after概率，条件CE升至0.291018528839；固定before概率只换after输出，降至0.271745818810。粗量化抵消了部分内容退化，不能把count16跳变直接归为本次下降原因。提高采样精度不能单独修复代理更新与实际输出质量的失配。

跨格沿保存动作/创新前缀重加权，未将旧NN actor放到另一检查点的物理状态重新forward，属于描述性路径测度分解，不是参数因果识别。每格72个公共key均不同，只确认有限支持表的一致性。所有原件、三档结果和负值完整保留。CE为稳定F64及保存词的精确有理分解；成本仍是同一组研究价格，不是设备实测费用。

[精确整数桥首次功能检查](../ndu_exact_policy_bridge_20261223/results/RESULTS_ZH.md)通过12组合法原F32输入、11组既有u32 ABI可接法则、21项预定拒绝、168个边界点与2688次count16票据检查。独立Fraction边际、最小16倍数分母及手算非平凡约分匹配；超容量明确拒绝。该次是Python参考执行，HIA native调用为0，已有HIA证明保持其原范围。

[相关舍入与最小分母推导](../ndu_randomized_count16_20261223/RANDOMIZED_COUNT16_ZH.md)给出保持同一floor中心的fresh count16混合或精确公共分母。完整路径/NDU等价要求相同反馈、信息图、奖励费用及条件随机量合同；采样新增成本仍需计量。当前优先项是实际输出质量与代理更新的对齐及事前固定的实际候选接受门。


### 7.8 精确概率到既有HIA ABI的实际接线

后续[唯一HIA原生接线](../ndu_exact_policy_hia_adapter_20261223/results/RESULTS_ZH.md)已经完成：11组可容纳的原F32精确法则，各取五个动作区间首尾，共110次调用全部匹配独立Fraction期望。使用既有13,720字节候选ELF及原run_native_batch，原caller子进程与外层实际exit均为0。第十二组所需最小分母16,712,711,143,440超过u32容量，未调用该核。完整22成员原包、完整caller返回值和外层日志已取回逐字核验；没有新增随机源、重编译或重跑原473项证明。该结果关闭这些固定边界的真实ABI接线子项。

[实际输出score梯度接口](../ndu_actual_score_gradient_20261223/ACTUAL_SCORE_GRADIENT_ZH.md)也已补齐：对声明的正支持可微实际事件核，CE梯度同时含风险权重下的直接回报导数和概率score。固定实际bytes后，后续Hepta状态对参数的依赖仍须进入log概率VJP；mean-conditional须逐输入归一化。旧确定性argmax/PCM管线的softmax标签不是其实际输出概率，显式随机输出核需要新profile。这是后续训练接口推导，当前三步长回溯仍评估原actual管线。

### 7.9 固定三步长的实际输出回溯已经取得有限正结果

沿原保存梯度，从同一before独立构造1/32、1/128、1/512三档，实际生成全部24棵树后按事先固定的降序first-pass门选择；没有重新求梯度或串接候选。Colab唯一科学提交exit0，完整收取后释放本次专属资源；独立读取器与字节门均exit0。逐词复算2,475,684次活动参数更新，重解码1824个实际payload并核对1752个终端。原1/8负结果保持不变。[完整独立结果](../ndu_actual_backtrack_saved_audit_20261223/results/RESULTS_ZH.md)。

| 更新 | 实际平均条件CE | 相对before | 四模态保护与选择 |
| --- | ---: | ---: | --- |
| before | 0.28382115459328755 | 0 | 原检查点保留 |
| 原1/8 | 0.2786238671517576 | −0.005197287442 | 原失败保留 |
| 1/32 | 0.28905906726934033 | +0.005237912676 | audio、video下降，拒绝 |
| 1/128 | 0.2912748883974565 | +0.007453733804 | 全门通过，按固定顺序选择 |
| 1/512 | 0.2910185541369616 | +0.007197399544 | 全门通过，未被first-pass选中 |

选中档的联合质量G从0.487080665141提高到0.489465692976；文字q从0.204681486591提高到0.208497307814，图像、音频、视频精确期望也均不降。平均研究收费从0.201278686523降到0.1962890625，有效非空完成率保持1。pooled CE另为0.283141944321→0.290540976977，不参与原mean-conditional选择。

三档各72个节点均为(3,3,3,3,4)，与原1/8后的计数一致；STOP概率均7/16，平均细化深度21/16。选中档相对旧“before输出、after法则”保存格的CE增加0.000256359558；这描述同计数律下的输出/反馈差异，未建立新的参数因果识别或输入自适应策略。结果关闭八个固定训练context上的实际CE与四q共同改善子项，条件语义、独立新输入、完整成本及全模态大模型仍需各自证据。

### 7.10 保存有限律的严格实数 CE 包络

[严格数值结果](../ndu_rational_ce_20261223/results/RESULTS_ZH.md)已对五个固定checkpoint的40个条件律、2,920个叶记录完成一次独立计算。源码与[级数余项证明](../ndu_rational_ce_20261223/PROOF_ZH.md)在执行前发布于593ad43f；计算只读取保存的精确概率、回报和F64结果词，未调用模型、codec、优化器或云端provider。

κ=1，采用2^128定点尺度的任意精度整数定向舍入及指数、对数的严格余项界。分别保留40个条件CE、5个平均条件CE、5个pooled CE和相对before的8组差值。平均条件目标先对每个输入求CE再平均；pooled先混合分布，两者没有互换。40个条件CE的最大区间宽度上界为1.6722×10⁻³⁶，8组差值的最大区间宽度上界为3.3105×10⁻³⁶；四个单点常量律均包含其精确奖励。

| checkpoint | 实数平均条件CE差（近似展示） | 严格符号与原门的关系 |
| --- | --- | --- |
| 原1/8 | −0.005197287441529985 | 区间严格为负；原负结果保留 |
| 1/32 | +0.005237912676052794 | 严格大于10⁻⁶；原audio/video质量门仍拒绝 |
| 1/128 | +0.007453733804169028 | 严格大于10⁻⁶；仍为原first-pass选中档 |
| 1/512 | +0.007197399543674049 | 严格大于10⁻⁶；原顺序中的后继通过档 |

选中1/128相对before的真实平均条件CE差位于以下向外舍入区间：

```text
[0.0074537338041690275024950604224274686596,
 0.0074537338041690275024950604224274719672]
```

实际进程退出码0、标准输出349字节、标准错误0字节；成功输出为64件、2,825,717字节。原F64选择协议、四模态精确质量门、价格和全部候选均保持原记录。这关闭保存有限分布上的浮点符号疑问；它没有增加独立任务、语义标注、模型规模或实际随机输出梯度，也没有把这些训练输入变成统计置信区间。

## 8. 仍然开放的 blocker 与最小验收

| Blocker | 当前证据 | 需要什么才能关闭 |
| --- | --- | --- |
| 实际条件自适应收益 | 原 joint/V1 负结果保留；V2 开发及 3823 未用官方行确认均为正，独立核验完成 | 已关闭固定小任务、冻结模型及原价格的确认子项；新任务、预算变化及全成本仍需验证 |
| 联合状态与 encoder 充分性 | 已有有限充分性理论及 stem/feature 合同 | 把内容、跨模态进度、cache、预算、时钟、偏好和模型版本接成真实状态；用实际执行核量化预测/抽象误差 |
| 任务质量的四模态联合模型 | 小型四模态重建、真实文本、数字双输出分别存在 | 至少先在有意义的双通道任务上同时建立生成质量、动态控制和总成本，再扩展真实音频/视频 |
| 递归NDU联合训练与真实目标 | 有限DAG/Torch与825,228坐标联合更新已实现；原1/8实际失败，固定回溯1/128实际CE及四q共同改善 | 已关闭固定八训练输入子项；继续验证实际随机输出梯度、不兼容递归偏好、输入条件质量和独立任务 |
| 质量约束 | 原G允许补偿；固定流LP支持全局约束；三档真实共享模型已按预定四q不降门选中1/128 | 扩展有意义的任务质量与输入条件指标，校准门槛并在独立数据验证；原门属于工程约束，不是NDU定义 |
| 普通产品入口及结算 | 原生反馈、同候选完成与许多 owner 接口存在 | 相同任务/候选/权限/预算下，将真实 owner 输入、生成执行、资源结算和恢复串成可验证链路 |
| 主线整合与回归 | 研究包和 main 边界明确；历史报告还保留超时及后继验证未决 | 对准备合入的精确提交跑必要 gate；不能以部分 fixture 修复重分类旧 suite 失败/超时 |
| 远端旧请求历史状态 | c114 记录过 v4 原 T4 请求历史效果、checkpoint、费用、释放未知 | 由原请求权威回执闭合历史；新实验成功不能替旧请求补造终态 |
| HIA 全模型接入 | 已在1080条V2生成中选动作；后继整数采样核v4已证明限定profile并通过473原生/VM对照，11组精确法则的110次原ABI边界调用也匹配。浮点生成头、phase训练和自动微分尚未全HIA化 | 明确需要移植的算子、张量/自动微分能力和一致性；不能以已闭合控制接入推断整模型原生 |
| Encoder初值与细胞联合学习 | 大encoder冻结；小adapter、F64 body、policy、四头联合更新与真实回溯通过，选中档实际CE增加0.007453733804且四q不降 | 保住输入内容对应与实际部署一致性；需要独立新任务、encoder联合训练及事件reset证据 |
| 泛化与性能 | 未用官方分区确认完成；五组匹配性能已核：预备动态比 raw 快 7.40 倍，仍慢于静态，HIA 有额外开销 | writer 聚类及重新训练/跨任务统计，完整内存/能耗/经济费用及新设备的端到端收益 |

这张表定义剩余工作的证据要求。理论成立、代码存在、测试通过、效果获益、主线发布与产品运行是不同层级，不能用其中一项替代另一项。
