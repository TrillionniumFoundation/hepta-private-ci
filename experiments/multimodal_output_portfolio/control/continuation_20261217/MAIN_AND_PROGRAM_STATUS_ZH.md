# 主线与研究计划状态：已读范围、实际结果和剩余接口

本文用于后续 CURRENT_STATUS 和 PR #8570 的状态更新。主线已有真实的整数神经执行、Cell 调度、条件矩与协方差计算、候选评估和 HIA 原生执行部件；本研究也已有可追溯的训练、解析验证与区间计算原件。将这些部件接成文字、音频、图像、视频的完整生成、一般递归 NDU 控制和联合训练闭环，仍有明确的实现与证据缺口。

主线结论固定在 8e49e8b6d8ce994d898e19e336b2aa9c6884374c：最后远端观察为 2026-12-18 01:43:42 UTC（纽约 12 月 17 日 20:43:42），与先前审计 SHA 相同。正文主要引用研究快照 6cd237998986fa96a6ef9d9dcc0c7ff9658a4981 已有的固定提交；另补 TT 02:10:46 UTC 的只读排队观察和记录创建于 02:15:08 UTC 的 desktop CPU 准入实际回执。这些结论不保证该时间之后的 main 或运行状态保持不变。[主线原观测](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/5c67660640cfdbf0165463d04ea47a4d357ffd9a)

## 1. 全仓盘点与源码审阅的范围

| 证据层 | 已完成的工作 | 可得结论与限制 |
| --- | --- | --- |
| 目录盘点 | ce719c539b3b2e59be459aae7286c18f57cb0709 的完整树：14,255 个节点，12,586 个文件、1,669 个目录，176,092,691 字节；树结果未截断 | 完整文件清单。数字属于固定旧快照，不是当前文件数，也不代表逐行审计了 12,586 个文件。 |
| 54 源模态边界扫描 | 取得 54 份研究源文件，扫描桥接标识，核指定 bit/slot 和调用边界 | MP1/feedback 的 T/A/I/V 槽位与 rollout 的 text/image/audio/video bit 顺序不同；已读调用处没有发现实际无映射跨越。顺序不同本身不是已证 bug。 |
| 20 源主线接线审计 | 固定 8e49，对 Cell、shared encoder、Group、planner、agentd 等作全文或指定区段阅读 | 20 是清单条数，包含局部阅读；不能改写为 20 份文件全部逐行审完，也不能与 54 相加当作无重叠覆盖数。 |
| 主线数学与契约 | root 全文读 6 份数学实现/规范，并读 PAPER_TRACEABILITY 的 3 个 NDU 条目及 source_lock | 结论限于明确实现与契约；没有全文读所有论文追踪条目。 |
| 本稿补充源码 | 全文读 cell_batch.rs、cell_worker.rs、memory_model.rs；读 neuron lib.rs 模块/导出表 | 补足队列、worker 和真实 Q12 执行的能力描述。模块导出表不是各模块内部算法的新认证。 |
| 新 main 增量观察 | 01:43:42 UTC 解析 main 并作 exact-SHA compare，ahead/behind/commits/files 均为零 | 原接线结论适用于该 SHA；此次 ref 观察新增源码阅读为零，未重复旧 20/54 审计或测试。 |

原件：[目录/54 源审计所在提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dd7bd13a68f8ad74f08c7cf4afdcd752c699f35d)；[20 源接线说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c7efab33ba7234fad631f953fa1b894d63f609f1/experiments/multimodal_output_portfolio/control/continuation_20261217/MAIN_CELL_NDU_INTEGRATION_8e49_ZH.md)；[主线 NDU 映射与阅读范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d36fef2f8a9e8975fbefc49d52c060b44cc36cb4/experiments/multimodal_output_portfolio/control/continuation_20261217/NDU_OUTPUT_PORTFOLIO_IMPLEMENTATION_ZH.md)。

## 2. Hepta neuron、Cell、队列与 HIA 的真实能力

| 部件与入口 | 已读源码确认的能力 | 接入本轮目标时仍需的内容 |
| --- | --- | --- |
| hepta-neuron：cell/runtime/sparse、head、owner、journal、learning/plasticity 表面 | 已有有界状态、稀疏调用、不可变证据、头部与更新契约。已读 cell/head 主体执行 Q24 状态与动作/值计算。 | 类型与模块存在不等于本轮随机 actor 已训练，也不等于一般 NDU 全参数反向链已接通。未全文读的内部模块不作新算法结论。 |
| memory_model.rs：MemoryCellArtifactV1 / MemoryCellModelPortV1 | 校验 HMCELL3 全长、i16 权重、维度、manifest/config；实际执行两层整数 Q12 hard-tanh、Q24 logits 和位读出。NeuronModelPort 返回实际延迟、自有存储字节及输出摘要。 | 这是实际模型后端。预测头显式为零；置信由外部校准，源撤销/服务授权由宿主负责；resident_bytes 不是 RSS。它没有自动成为自然媒体 decoder 或随机 reset actor。 |
| multimodal_stem.rs | 消费已准入 Q24 特征，作仿射投影、缺失/零值处理。 | 原始文字、波形、像素、视频编码及语义须由真实前端提供；维度吻合不能证明信息充分。 |
| shared_encoder.rs / CellInputEncoderV1 | 调用一次宿主提供的 encoder driver，生成不可变共享特征与绑定。 | 需要 encoder 来源、输入语义、因果性和训练/部署一致性；该 trait 自身不提供通用语义模型。 |
| cell.rs / cell_head.rs | cell 选择合法激活中首个最大正值，否则 abstain；策略回执为 one-hot ppm。独立 head 的仿射动作行不是 masked softmax。 | 与研究的 147 参数、16 特征、85 策略坐标、1.5 tanh logits、随机 categorical/count-gap 状态转换作显式适配；不能交换策略概率或 score。 |
| cell_batch.rs / cell_worker.rs | FairCellQueueV1 按 scope 有界轮转、同 generation 批处理；共享缓存、失效 fence、路由和不可变 head 批评分真实存在。reference encode 是哈希整数特征 fixture；SharedWorkerPoolV1 为进程内组织。 | 队列计数不是模型执行回执，缓存身份不是语义 encoder，with_delta 不是训练器。FairCellQueueV1 与参数记忆模型应按全名区分，不能统称一个已学习的 CellQ critic。 |
| hepta-ndu/group.rs、planner_ndu.rs、vertical.rs、agentd | 消费另行提供的候选值/风险/成本，作预算与 abstain 评估；已读生产路径用确定性候选评估，神经阶段用 sparse_tick。 | 需要真实条件 action-value/partition producer、合法动作与费用映射，以及生产链到研究控制器/HIA selector 的接线。表摘要不证明数值正确。 |
| recursive / conditional_moments / covariance / coefficient_profile / evaluator | 固定 Q32 投影递归、外部条件样本的矩、协方差分解、坐标/单位绑定、受约束候选与标量化均有实现。 | 条件样本、driver、训练与生成器仍须接入；martingale exposure 不等于参数梯度；规范闭合不等于全部 FBSDE 执行与训练闭合。 |
| HIA 语法与普通 CPU route | 固定审阅 catalog 有 54 opcode、16 类型，包括整数、buffer/chain；v9 word-buffer 和 CPU ELF/shared 路线有真实原件。本轮有理 selector 实算见第 4 节。 | 这些快照没有被准入的 F64 数值算术、tensor shape/device/autograd 或 GPU 后端。binary64 文本到位模式转换不是浮点算术。VM、ELF、backend 证明和部署各有范围。 |

补读固定来源：[memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/memory_model.rs)、[cell_batch.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-infer-core/src/cell_batch.rs)、[cell_worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-infer-core/src/cell_worker.rs)、[neuron 导出表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/lib.rs)。其余文件与指定阅读区段见 20 源清单。

HIA 分别对应已读的固定 Hepta/runtime 快照：[能力审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0347ac64df272bbd7d96072248da63203c0f0bb8/experiments/multimodal_output_portfolio/control/continuation_20261217/hia_current_main_capabilities/README_ZH.md)、[后续上游与原生/证明范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0347ac64df272bbd7d96072248da63203c0f0bb8/experiments/multimodal_output_portfolio/control/continuation_20261217/upstream_snapshot_2300/AUDIT_ZH.md)。旧小 profile 的独立 backend 证明只覆盖指定 u32 运算，不覆盖本轮 173-op u64 排序/乘法/选择/打包或整个 ABI。

## 3. 一般递归 NDU 与固定 η 分支分别闭合到哪里

固定 η 的 entropic monetary 分支使用 CEη(R)=−log E[exp(−ηR)]/η；在固定共同 root 目标下，最小 partition 与最大 CE 排序一致。一般递归 NDU 的 driver 可依赖 Y、martingale Z、状态、控制和即时效用，不能无条件改成一次总回报的指数期望。martingale Z、partition Z 和参数梯度是不同对象。

canonical 原文将 NF 的一般形成状态/递归 driver 与其 entropic monetary 附录分开；AoS 的可识别 quotient、外部恢复 jets/shifter 和指定正则条件，不直接证明当前 actor SGD 可识别、有效或泛化。全局 z-Lipschitz 条件不能直接覆盖 quadratic-entropic driver。OR 的仿射递归情形和跨动作反例也各有范围。

[canonical NDU 桥接说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20e8366bc31406dd2cdb13389025a4b83cc67cb1/experiments/multimodal_output_portfolio/control/continuation_20261217/ndu_canonical_source_review/NDU_CANONICAL_BRIDGE_ZH.md)的最终正文为 1d197431fdf8206e484fd130f4d109c3f46ed6a5，阅读范围为 fe65f52c1071fdf89311ca2a868bd3b66fe302db。它依据 NDU 仓库 f44cdee08c20f5883f1bd8588245f11301326dd5 的明确章节，不是对全部论文实证的新复验。

训练侧要保留正确 g_y / g_z 传播、参数影响状态和分布的项，并且每个 policy score、reset score 和路径导数只计一次。完整回报包含 encoder、policy、refinement 和 decoder/FINISH 的实际费用时点；forced termination 未发生的 policy 调用不能收费。STOP 若仍有随机 decoder 输出，应使用 terminal kernel 的有效值。

完整可观测 history 可作未压缩控制状态；若过去费用隐藏，仅保留普通预测 posterior 或纯未来 CE 可能丢掉过去指数权重与未来的相关性。风险信息态/encoder 压缩误差须连接条件核、合法动作与 terminal，不能只凭重建 MSE 声称充分。

[610bcd5 的 encoder 信息状态证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/610bcd5b4d04b14385c8ce35b439c2540d081660/experiments/multimodal_output_portfolio/control/continuation_20261217/ENCODER_INFORMATION_STATE_NDU_ZH.md)给出条件链和误差界，没有声称当前 encoder 的统一误差已实测。共享 85 参数类通常不对逐状态拼接封闭，state-wise Bellman/odds 放松的解不自动由该类表示。

[0347ac6 的等位移 adjoint 证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0347ac64df272bbd7d96072248da63203c0f0bb8/experiments/multimodal_output_portfolio/control/continuation_20261217/RECURSIVE_ADJOINT_MATCHED_STEP_ZH.md)区分导数正确与一次更新收益：在指定三概率坐标、相等 L2 位移下有新的解析比较。它不改写原同 RATE 两个真实 proposal 的结果。本文未取得新增等位移门的实际终态，不把候选源码写成执行成功。

## 4. 已归档的实际结果与尚待原件的项目

| 项目 | 实际结果 | 支持的结论与限制 |
| --- | --- | --- |
| 首次 teacher policy-only 训练 | 原 run 50148127313：512 train worlds、一次 85 维更新、1,024 incumbent + 1,024 candidate heldout、16 次真实 static，共 2,576 次轨迹调用；62 参数冻结。candidate mean utility 0.5213081062490933，incumbent 0.5209133912527438，static 0.5866760644788783。 | 相对 incumbent 的样本差 +0.0003947149963494965，相对 static −0.06536795822978506；accepted=false，完整数值/理想 law 误差未知。是外部 synthetic teacher 的一次训练，不是自然四模态联合训练，也不能据此判定整个 85 维类不可能胜 static。[原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0347ac64df272bbd7d96072248da63203c0f0bb8/experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/results/actions_50148127313/README_ZH.md) |
| teacher 原件后验检查 | 只读 ZIP/trace，核 2,576 路径、合法状态和费用、62 冻结参数、85 维梯度及 heldout 重算；梯度差最大约 6.59e−17。 | 不导入/重放 actor，不生新 RNG；原逐 world Torch utility/backward 中间字未保存，梯度使用新 expm1 参照。原报告另明确逐事件 normal/exponential 输入未保存，不据此推断所有 RNG 基数都缺失；固定 seed 不是 IID 证明。[后验原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0347ac64df272bbd7d96072248da63203c0f0bb8/experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/posthoc_review/actions_readonly_20261217/results/actions_50170476194/README_ZH.md) |
| 一般递归 NDU 两阶段有限模型 | job 1a286ca8ed1-774e-3dab，5 组全过：4 policies / 64 histories、28 exact Fraction 导数、Richardson/FD、正确与漏 g_y 各一次更新、固定全局 CE 严格分离、域拒绝。 | 验证指定有限 Euler 模型的非 entropic 递归链式方向。原同 RATE 两 proposal 都增 J，遗漏 g_y 者增益更大；这不使错误导数正确，也不能把正确更新写成原比较获胜。不是连续 BSDE 收敛或自然质量结果。[c8df697 实算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8df6972f8f0be5bcf62abe286f7e7ed557ccc91/experiments/multimodal_output_portfolio/control/global_ndu_20261216/recursive_two_stage/results/mac_20261217_v1/README_ZH.md) |
| λ500 固定候选的联合区间 v4 | job 1a286d5216a-774e-3e31 exit0；16 prompts、448 LP、896 极值，使用旧 CDF cache，0 新 CDF / RNG / actor。normalized partition [0.98473397862849824035,1.00165019932378032850]；CE gain [−0.00235548462991785355,0.02197678106365656085]。 | 界实际收紧，仍跨 1/0：inconclusive、accepted=false。V1/V2/V3 失败和前缀保留。范围是同一理想 law、固定候选/mesh/费用，未覆盖 F64 sampler bias；16 个 static 回报相同才允许该无权 normalized 平均。[2696b94 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2696b94c0c52c04f2818f27d04f9a6cf2fd08d05/experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/bounded_class_partition/joint_subtree_tightening/results/mac_v4_conservation_20261217/README_ZH.md) |
| 有理 odds selector 普通原生/VM 门 | run 50186452758：Rlo=20.085 / Rhi=20.086，各 415 病例，共 830 native + 830 VM、15 host 拒绝。实际 173 ops、175 VM ticks、1,536 字节 native frame；大于 2^53 的奇数 whole-u64 无损比较。完整 ZIP 逐成员核验已归档。 | 有限 cohort 的 ABI、原生/VM、corner oracle、传输闭合；不是全 u64 形式证明、旧 SafeCore 小 profile 证明、shared-85 最优或部署。旧 20/21 cohort 单独保留。[e0bfba1 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0bfba1210cd3ee75d16cd634cd969d38d4ad38e/experiments/multimodal_output_portfolio/control/global_ndu_20261216/bounded_odds_selector/rational_v1/native_verification/results/actions_50186452758/README_ZH.md) |
| TT 同状态条件 action-values | 已实收 16 prompts × 9 gap bins × 8 counts = 1,152 个有限状态、2,304 个 host requests；费用、覆盖和完整未来 count 尾按冻结合同处理。 | host prefix reference 不是 native 调用，也不是全状态价值函数；未在此执行 policy switch、端到端采样或质量改善验证。[60203a1 实际值与请求](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/60203a185844d76a0b9f99ce1b9e0b37145f3a0d) |
| TT 原件 → native/VM 消费者 | run 50206482207 / job 154840093780，触发 head 50fd1091a7566beea12732842655b0fddb5aa973；02:10:46 UTC 实读 run/job 均 queued、conclusion=null。 | 无其完成计数/终态日志。预定各 2,304 次调用不能写成 actual；原 20/21 CPU 秒风险保留，不因排队或超限自动扩预算。[原 run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50206482207) |
| 自然 source staging | job 1a286598d75-774e-3747 exit0；42 份 source、597,103 字节，身份已归档。 | 源码准备，0 模型 forward。[2da49e9 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da49e9b56a768e16d9576c6f29bc089e554d206/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/desktop_portability_20261217/results/source_stage_original/source_stage.json) |
| 自然依赖 | install V3 job 1a286b4e59a-774e-3c7b exit0；14 frozen wheels、pip-check、5 imports、freeze 成功。V2 的 METADATA 层级失败保留；V3 复用相同 wheels。 | 环境准备，不产生质量样本。Torch 2.14.1+cpu / NumPy 2.4.6 等为此次实际版本，不借用历史环境身份。[ee96719 原件目录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee96719a35538d4f77e7ab80ee42fddaee13a52b/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/desktop_portability_20261217/results/dependencies_resolution_install_20261217/README_ZH.md) |
| 自然资产 | job 1a2865fce6c-774e-379d exit0；12 件固定资产、2,251,181,069 字节，包括 MUNI、CLIP、8 图和统计量，完整 size/SHA 已验。 | 资产取得不等于模型 forward 或 36 plans 执行。[ef945c9 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef945c95d6e540754bd484b0f10389fe37daa89d/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/desktop_portability_20261217/results/public_assets_20261217/README_ZH.md) |
| 自然 CPU 准入 / 36 plans | desktop job 1a286ee6752-774e-3f3c 已由 root 核 H 终态 exit0；本稿实际读取最终 admission d7198f9f3e7a294dec33cb3241c7297fa2441664：complete=true，唯一原准入子调用 returncode=0、group_absent=true、model_forwards=0。 | CPU 准入已完成，原 36 plans 尚未执行；scientific_plan_count=36 是冻结计划数，不是完成计数。route=cpu_reference，实际 CPU/卷积 IEEE 精度条件已记录。提供方 ready、分配与自然实验成功仍是独立状态。[实际准入原件](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d7198f9f3e7a294dec33cb3241c7297fa2441664) |

实际成功、失败和未知状态不能互相替代：依赖安装 exit0 不能补回缺失科学输出；HIA 有限门不能补出统计收益；一般递归有限模型的 exact 导数不能补成自然生成任务的效用标定。

## 5. 从现有模块到原目标，仍需闭合的接口

| 原目标的组成 | 现有落点 | 尚未闭合的实现与证据条件 |
| --- | --- | --- |
| 原始四模态输入与最终输出 | Q24 stem、shared encoder trait、MP1/feedback/rollout；研究 frozen-feature 路线 | 逐模态真实 encoder 和最终 decoder；T/A/I/V 显式名映射；完整文字/波形/像素/视频输出。特征、调用者 latent/hash 或完成 TSV 不代替这些模型调用。 |
| 联合质量与统一效用 | teacher 外部 target、MUNI/CLIP 素材、标量化与 NDU 契约 | 预先冻结外部任务指标、尺度和联合效用/相互作用，独立数据分割。单项特征余弦或 synthetic quadrant 得分不直接推广到完整四模态质量。 |
| 信息状态和一般递归 NDU | 信息状态证明、条件矩/协方差、有限递归验证 | 真实条件 law 的充分状态、隐藏费用风险时序、driver 域/单位、solver/critic/encoder 误差和全参数梯度。条件统一界未由一次 teacher 或 8 图自动估计出来。 |
| 生产控制与预算 | Cell/Group 表、有理 HIA selector、预算势和局部改进证明 | 同状态 Q、legal mask、共同向外量化尺度、真实调用及 decoder reserve 接线；分别绑定逻辑 work units、效用费用、wall/RSS 和执行成本，计入选择器额外开销。 |
| 策略更新与候选类 | 85 维 bounded-logit 一次更新、λ500 固定候选、state-wise odds 外放松 | encoder、transition/neuron、critic、decoder、driver 的学习与认证尚未共同运行。局部可测 override 扩大控制器类；区间不降不等于原共享 85 维参数可表达。 |
| 自然执行到质量比较 | 42 sources / 14 dependencies / 12 assets 与 desktop CPU 准入已完成 | 取得原冻结 36 plans 的完整实际结果，按固定目标、失败记账和独立评估分析。有限数据/heldout 范围需保留，准入成功不能替代质量改善结论。 |
| 主线部署与发布 | 候选身份、代际、回执、qualification 和 effect-denial 边界 | 研究原件不自动授予服务 authority。主线接线、当次 required CI、独立资格与资源准入分别闭合；本文不判定可 merge/adopt 或全部主线门通过。 |

[主线调用映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c7efab33ba7234fad631f953fa1b894d63f609f1/experiments/multimodal_output_portfolio/control/continuation_20261217/MAIN_CELL_NDU_INTEGRATION_8e49_ZH.md)将断点落实到文件；[局部切换到全局 NDU 的条件证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4edf536263244e519690befbb5029015d26b82ef/experiments/multimodal_output_portfolio/control/continuation_20261217/LOCAL_POLICY_SWITCH_GLOBAL_NDU_ZH.md)依赖完整 history、同模型 continuation、正可积权重及真实开销。它尚不是已部署的 override 或无条件全局最优保证。

## 6. 后续更新与本次工作范围

新原件到达时，更新对应项目的实际终态和结论；保留旧失败、缺失原件、理想 law 与 F64 程序 law 的区别。区间跨零继续记 inconclusive，有限门成功继续限于该门的目标和输入。本文的调用边界结论仅覆盖已读路径，不构成“全仓不存在其他媒体模型或训练代码”的证明。

本次只作 Git/本地读取、文档编辑和候选 blob 创建：未重跑测试、训练、actor、LP、CDF、native/VM，未发 H/provider、触发 workflow 或修改 ref。TT 四份原始读取/错误记录在 status_observations_20261218/tt_run_50206482207_021046/；直接 job 子端点被工具 URL 白名单拒绝后，正常专用 jobs 工具返回 queued。该工具拒绝不是 job 失败。

来源身份与新增阅读范围见 main_and_program_status_sources.json；本页不覆盖现有 CURRENT_STATUS 历史正文和失败证据。
