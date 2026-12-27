# R1 真实 head 的局部可塑性：两代参数改进计划 V1

状态：仅冻结研究设计；0 新模型训练、0 HIA build/native、0 Rust 测试、0 新科学 T/V/E 读取。设计日期按用户上下文为 2026-12-23。R1 仍是未执行候选，不能把本计划称为已实现学习。

## 1. 本片要证明的具体命题

在相同原始序列、标签、参数类别、训练预算上，HIA 局部学习规则能产生不同的真实 head 数字；这些数字经实际参数文件、原 owner/CURRENT 读取闭包和普通 Sequence Reader 执行，进入真正提交的 Cell 数值；独立评价者对未用于提出候选的数据计算任务效用。目标是完整地测量这个链条，而非再增加一批只证明 digest/receipt 相等的例子。

本计划不预设 HIA 胜过最小二乘、反向自动微分或有限扰动。若局部算法输给同信息的强基线，保留结果；若两代中只有一代被采用，不报告两代连续成功。参数更新使用局部梯度/eligibility，所谓“无 BP”只指没有通过整个网络反向传播或保存时间展开的反向图，不等于没有梯度，也不等于无需方向信息。

第一版只训练当前真实 Reader 的 value、local、bias 共 2d+1=25 个参数；query/key 共 24 个系数冻结。原因不是假定注意力无需学习，而是这个边界可以给出与实际 Reader 相符的闭域、量化偏差和强优化基线。全 Q/K/V 学习、共享 encoder/adapter 训练、七细胞跨层信用另立后续命题，不能借本片的结论覆盖。

## 2. 已有真实入口与仍缺的接口

实际已读源码是 model_worker_sequence_v3.rs。该算子确实执行 query/key/value/local 四投影和 bias，使用真实行顺序、mask、时空距离、Q24 舍入。它不是 Transformer 或 encoder 前向。

R1 当前草稿的公开路径是：

    AgentdCellParameterReaderV1::load
      -> PreparedSequenceParameterCellV1::bind
      -> PreparedSequenceParameterCellV1::into_stage
      -> 原 AgentdIntelligenceProductRunnerV1::prepare_cell_for_run_start

三组件实际文件与完整 manifests/原 owner receipt/CURRENT 必须由这条路径读取。shared_base、adapter 在 R1 中只是被核对的上游原物；本实验直接从公开传感器记录做冻结的确定性预处理，不宣称执行它们的学习型前向。

训练时每个参数版本要经过真实 JSON 解码器和普通 Reader 数值执行。最终候选、parent、两代实际 next-use 还必须走完整 R1/Cell/Agentd 消费路径。不能用 Python 点积替代主效用分数、只给末尾一个有利例子跑 R1。若吞吐预算不足，应返回预算不足，不改成全量 Python 代理分数后仍声称普通 reader 验证。

Sparse 读出固定为合法窄配置：width=5、top_k=1、drive_index=0，temporal_decay=0、inhibition_gain=0、inhibition=[]、threshold_rate=0、threshold_min=threshold_max=0、eligibility_decay=0。活动率相关字段固定合法值，不参与本任务评分。现有 Sparse 转移中这使 axis 0 的 activation 等于非负 Reader score，其他轴为零，不让历史状态或阈值学习成为未受控变量。仍使用真实提交，不绕过 owner。每个评估分数都核 actual Reader score=committed activation[0]；违反即失败，不事后重标尺。

独立任务评价者读取实际提交的标量及窗口 ID；它持有标签，scorer、reader 和 HIA eligibility 没有 V/E 标签。任务候选为“上楼/下楼”的纯预测，不触发外部动作。评价者逐个核实际选择与预先固定阈值一致；签名/来源 fixture 与数值任务收益分开报告。

## 3. 数据、划分与样本单位

固定采用 UCI Human Activity Recognition Using Smartphones，官方 DOI 10.24432/C54S4K。官方数据来自 30 位受试者，50 Hz，128 点/2.56 秒窗口，50% 重叠，并按受试者分开约 70% 训练和 30% 测试。这是小型公开任务，不代表通用 agent 或自然语言能力。只使用 WALKING_UPSTAIRS(label 2, y=1) 与 WALKING_DOWNSTAIRS(label 3, y=0)。

原始下载、ZIP 完整 SHA、原 README、文件表和每份 split 的精确 ID/字节/标签计数必须在任何模型执行前由独立 curator 封存。当前没有下载数据，也没有假造 archive SHA。若来源、标签编码或人数不符合这个 profile，停止本版；不能在看过效果后换数据。训练用的标签同样是人工标注，不是由 Hepta 自己发现的奖励。

1. 保留官方 test 的全部受试者为 E，候选/选择进程不读取其标签或数值内容。最终一次性评价前，仅 curator 可构建封存材料。
2. 将官方 train 受试者按数值 ID 升序列出，用 0-based rank。rank mod 7=5 为 V1，=6 为 V2，其余为 T。若官方 train 恰有 21 人，则得到 15/3/3；人数不符时 fail closed，不偷偷改比例。
3. T 内按受试者、类别、原文件行建立固定列表。每类别从各受试者列表轮询取样，优先原全局偶数行；不足时停止，不回填被跳过行。每类前 128 个用于 T1，接下来的 128 个用于 T2。因此 T1/T2 各 256，ID 不重叠。偶数抽取只是减少相邻重叠；统计单位仍是受试者，不假设剩余窗口独立。
4. V1/V2 各受试者各类别最多取前 32 个合法偶数行；E 各受试者各类别最多 64 个。每人每类必须至少 16 个，否则本版数据资格不满足。精确数量由独立数据冻结回执记录，不手工补足。
5. 8 个预定 seed 为 20261223101 到 20261223108。它们只决定 Q/K 和初始化、T 的顺序及预定扰动；不决定谁进入 E。各臂同一 seed 使用相同初始数字、顺序和数据字节。

两代的标签预算：generation 1 只用 T1。generation 2 的 256 例固定为 T2 每类前 64 + T1 每类前 64，各 128，形成显式 1:1 保持样本；所有学习臂相同。每代只产生一个最终候选，不对 V 做网格搜索、不根据 V 的数值改学习率。第二代若第一代被拒绝，必须从真实保留的 parent 开始，记录链条没有连续两次采用。

预处理仅用 T1 估计每个六轴通道的 scale=3*RMS；若该通道 RMS 恰为零，则 scale=1（原数据单位），记录这个声明分支，不加入不明 epsilon。之后 clip(raw/scale,-1,1)，对每个连续 8 点块取 signed mean 和 mean absolute，共 16 行、12 列。再除以 48，Q24 nearest-even 量化并以 floor(Q/48) 作合法坐标上界，保证每行 L1≤1/4。这项公开、固定的有界预处理属于任务模型，所有臂一致；不是学习出的 encoder。normalizer 估计、clip 率、量化变更数必须报告。

时间坐标 t*160000 微秒，空间坐标 0，mask 全 1，声明 profile 为加速度/角速度两类传感器的 Multimodal 序列。不是把惯性数据伪称为音频。注意力固定 Causal。官方提供的 561 维人工特征不进入任何一臂。

## 4. 主模型与原生局部规则

记 Q=2^24，d=12，n=16。固定 query/key；它们由每个 seed 预先给出 ±1/2 的系数。可塑性变量 θ=(v,l,b)，v/l 的各项在 [-1,1]，b 在 [1/4,3/4]。初始化 v/l 为 seed 固定的 ±1/64，b=1/2。所有臂相同；没有按标签选择初始化。

实际前向的整数定义、局部 eligibility、量化误差和下降充分条件见 THEORY_ZH.md。关键是先用原 Reader 产生真实 s_Q，再用监督残差 (s_Q-y) 与 HIA 计算的有界局部 eligibility 相乘；bias、value、local 的归属明确，不让广播标量自己充当全部高维方向。

HIA 分为两个必要数值入口（当前尚未实现）：

- eligibility kernel：从原量化 X、固定 Q/K 和坐标按完整已声明算法生成 25 项 eligibility；输出不授予采用权限。固定 n=16,d=12，没有调用旧两状态 native 后重命名为真实 head 学习。
- update kernel：消费同一当前 θ、固定 batch 的梯度和，应用 η=1/2、λ=1/1024 的投影 Q24 更新，产生真实下一组数字。batch=16，4 次完整 epoch，每代 64 次更新。每个前向必须对应该 batch 固定的同一参数版本；不能边算 batch 边改参数。

每代 HIA 主臂计划 1024 次实际 Reader train forwards、1024 次 eligibility native、64 次 update native。两代为 2176 次 HIA 数值调用/seed。它们都只是计划上界；运行回执必须给 actual/attempted/confirmed/unknown，不能提前填 PASS 或 exact count。原 HIA CPU ABI、返回字宽、source、compiler、library、缓冲区/错误零写合同要新版本冻结。旧 MEM u32 ABI、H12 u64 ABI 和旧二状态 eligibility 不得互套。

梯度/参数输出交给普通 JSON writer 只作无损序列化；writer 不改变浮点/整数、排序后挑更好数字或修正失败。全量候选 numeric vectors 与父向量和逐 batch 改变量均保存。候选数据相关 provenance 不能继续标成 DatasetIndependent。

## 5. 冻结强基线和机制消融

所有臂共享参数集合、相同 X/Q/K/初始化、相同标签与 T1/T2、同一 Q24 普通 Reader 评价。每个 generation 的共同上界是 1024 次普通 Reader 训练前向、同一个 label 集、同一个 wall/CPU/RSS 上限。少用预算的算法不被强迫浪费计算；按真实成本给效用曲线，不能仅因共同 ceiling 就称逐指令同预算。

| 臂 | 冻结规则 | 能回答的问题 |
|---|---|---|
| frozen | 保留 θ0，不更新 | 有无真实任务改进；不是主要竞争基线 |
| hia_local | 上述 HIA 局部规则，4 epoch、η=1/2、λ=1/1024 | 本片被测方法 |
| reverse_mode | 相同固定注意力所诱导的实数 affine head，用 float64 reverse AD 算 batch gradient；相同4epoch/η/λ，每步投影回同 Q24 网格，最终用实际 Reader | 同参数类的 BP/自动微分对照；不是完整 BPTT 对照 |
| box_lsq | 同一 affine feature 和相同 T，解带上述 box 及 λ 的有界最小二乘，最后投影到 Q24；固定求解器与 KKT/optimality 终止门 | 强监督优化基线；解同一连续凸优化问题；仅在独立残差满足阈值时称数值收敛，不称严格精确全局解或整数 Reader 全局最优 |
| two_sided | 预定 Rademacher 方向；c=1/128，η=1/8；每 batch 两边实际 Reader loss，投影扰动、32更新/2epoch，总1024forward | 同参数类的零阶候选；投影/量化处不声称无偏梯度 |
| last_row | 同 HIA 规则和实际前向，但只用最后一行的局部 credit（bias 保持1），保持调用预算 | 全序列信用是否比便宜截断有效 |
| shuffled_credit | 同 batch 内将 eligibility 按固定循环位移1给另一条残差，bias 仍为1，调用预算同主臂 | 对象归属方向是否必需；不交换标签/数据划分 |

CPU exact integer/Fraction oracle 只核 HIA 定义和真实原件，不作为另一个独立科学方法重复增加分母。BP/least-squares 使用的浮点误差和量化差异单列；对 Python 框架开销取得的速度差不得归因于普遍的生物学习优势。若 HIA 只有不劣的可塑性而成本更高，应明确报告。

box_lsq 可以用官方 scipy.optimize.lsq_linear 的 bounded-variable 路线；版本、BLAS、tol、max_iter、KKT 判断和输出不收敛行为须在源码冻结前固定。设计值 tol=1e-10、max_iter=500；必须同时核 final KKT residual，不用 success=True 单一布尔冒充最优性。所有拟合时间和矩阵/feature 内存计入其成本。

## 6. 独立选择与两代真实采用

每代每臂只有一个候选，因此 V 不用于候选搜索。独立 evaluator 读取 parent/candidate 在相同 Vg 上的原实际预测，按“每受试者先对两个类别分别平均，再平均类别和受试者”计算 Brier。阈值固定为 s_Q≥Q/2 判上楼，tie 判上楼。

采用条件同时满足：
- Brier(parent)-Brier(candidate) 严格大于 1/512；
- balanced accuracy(candidate) 至少为 parent-1/50；
- 当前参数、read-use、原 owner 结果与 cost gate 完整，任何 missing/failed/overflow 不被当成零损失；
- 没有看过 E，且 parent 数字确实为上一实际被采用材料。

选择用整数平方和与 Fraction 等独立精确汇总，避免浮点 tie 在临界值更改结论。不通过就保留 parent，不反复尝试学习率或另换 seed。gen2 使用 V2，不再次根据 V1 答案调整规则。V1 可以在所有决策结束后作为描述性保持指标，但不是额外选择机会。

连续两代“系统自己提出并采用参数改进”的最低证据是：两份 Proposal 均由冻结代码读真实 parent 与训练数据产生；两份独立 Selection 均由预注册 V 接受；每次 NextUse 实际从所选参数文件重新加载并完成普通 Reader/Cell 工作；第二代的初始化逐字等于第一代采用的实际数值；没有人工填新权重、改标签、重选候选或删除失败。仅写两个 receipt、仅连跑两个 epoch，或只改模型 ID 都不满足。

上述流程仍是人类设计的固定学习器：数据、标签、结构、规则、阈值、预算和基线均由本计划指定。它证明 automated parameter learning；不证明学习器本身变强、结构分化有益或严格 RSI。若只完成候选 utility 而没有真实 NextUse，则只能报告“改进候选已测，采用链未闭合”。

## 7. 不偷换 owner/generation 的实施边界

learning_generation=0/1/2 是实验层的采用代数，不自动等于 Cell runtime Generation 或 Artifact generation。CellScopeV1 包含 agent_id/cell_id/run_id/principal_digest，R1 要求参数 owner、definition 和 source 逐字段相容。现有单链参数 owner current 与 CJ04 immutable definition 不能由训练脚本就地覆盖。

最小研究实现使用明确隔离的研究 scope/run 和合法现存参数记录：每个冻结候选由真实 Artifact Owner 发布其 actual bytes；在稳定的 CURRENT 下为该 scope 建一个合法 R1 当前闭包；普通 Reader/Cell 进行本轮工作。训练 minibatch 的瞬时参数文件与完整 candidate publication 分别记账。每次采用后，新实验工作必须按原 host/feature owner 真正构造合法 source 与 definition；不可把旧 source 只改 generation 字符串。

同一批 parent/candidate 评价材料先完成发布再捕获 CURRENT；评价窗口中不并行发布使其失效后悄悄重载。未选 candidate 不更新当前 serving selector。所有 baseline/candidate 的 role、scope、parameter/source generation 都在输出表中明确列出。

这个隔离研究 next-use 是真实执行出口，但不等于旧在线 Cell 原地升级、默认生产 provider 安装或跨机器原子切换。若最终实现只能沿单一 serving owner 做 generation successor，则必须先有独立审过的单 head activation/新 run 绑定合同，再执行本计划；不能以实验成功倒推该生产合同已存在。参数 owner 目前的内存 records 也不能被称为新的 durable owner reopen。

## 8. 最终 E、跨 seed 与失败分母

全部 8 seed × 各臂 × 两代决策完成或明确失败后，才一次打开 E。对 θ0、实际 adopted1、实际 adopted2 以及未被采用的候选（描述性单列）运行同一真实 R1/Reader 评价。公开所有 per-window 原预测、每受试者/每 seed 指标和配对差。

主要读数是 adopted2 对 frozen 和 box_lsq 的受试者宏平均 Brier 配对差；两代改善链另列 Δ01、Δ12。预注册的描述性成功标记要求主臂至少 6/8 seed 在 V 上连续采用两次，且 E 上两段配对 Brier 改善的 seed 均值都严格为正。它不是 p 值、并不保证样本人群之外的泛化；任何 seed 失败留在分母。不能用窗口数或 8×9 seed/受试者组合当作独立重复。

全部 eight seeds 同一 E 受试者，随机初始化重复不等于八个独立数据集。首版不报告通用统计显著性或因大量重叠窗口产生的窄 CI。可以完整给 paired per-seed/per-subject 表和条件于该公共数据集的描述性分布。不能在看 E 后选择最好 seed、重训、改阈值，或把这个 E 继续当下一轮的独立测试。

## 9. 全成本、资源与失败处理

CPU 小头不需要 GPU。后续科学执行优先由 HeptaRuntime Colab 路线取得可审计算；Kaggle 只有在同版固定 manifest 和资源合同下作为明确新 attempt，不自动换 seed/改任务。当前没有申请任何云资源。

源码冻结时必须声明每 seed/arm 可用的 core 数、thread、wall、RSS、disk、output cap。设计 ceiling：1 CPU worker、单 BLAS thread、每 seed/arm 1200 s、RSS≤2 GiB、写出≤128 MiB；整个 protocol 完整 ceiling 是 arm/seed 数量乘积，不能称只需1200s。需要先由 root 统一资源授权/排程；这不是长实验用满额度的目标。合规失败只保留，不自动重跑直到绿。

计费包含：原始数据解压/确定性预处理（shared 与 duplicated 两种口径）、所有 numeric forwards、HIA attempt/confirmed/unknown、Φ/attention 构造、proposal/baseline优化、验证/测试、Artifact Owner 发布/CURRENT、Cell journal/witness、序列编码、序列化、读回/冷启动、RSS峰值、日志和磁盘。分开一次性 build/load 与稳态，但不得省略总成本。低内存 eligibility 的200B只指25个i64逻辑值，不能排除 source、attention、library、host和数据副本后称总RAM200B。

每轮 source/version、raw input/output、失败原 stderr/return、时间和成本记为 create-only 原件。外层取消、编译失败、NaN/溢出、无结果、CURRENT失效、任务效果差均用不同原因码。没有自动重试、失败种子替换或不明 epsilon 修复。只读独立 checker 对原件复算效用，不再调用 HIA/Reader 生成新结果。

## 10. 文献与本计划的准确关系

- Francioni 等，Nature，2026-02-25，Vectorized instructive signals in cortical dendrites：小鼠任务中教学信号的符号与神经元因果角色相关，干预影响学习。这里支持检验“方向/归属”消融，不推出 Hepta 的一个 NDU 标量已经提供全部参数梯度。https://doi.org/10.1038/s41586-026-10190-7
- Wang 等，Nature Communications，2026-01-19，BrainTrace：有在线 trace/compiler 的可复用实现思路。当前官方 D-RTRL 文档明确保留对角/块对角项，跨位置混合时一般不与 BPTT 逐元素相等。本片完整 frozen-attention credit 不被写成 BrainTrace 已证明整个 Hepta。https://doi.org/10.1038/s41467-026-68453-w ; https://brainx.chaobrain.com/braintrace/tutorials/drtrl.html
- Cone、Clopath、Costa，2026-11-14 在线接受稿，gBTSP：理论框架分析 plateau 与行为时间尺度信用，同时指出深度/循环限制。这里只用它提出延迟标签/trace消融，未复现海马或认定少量 trial 必有收益。https://doi.org/10.1038/s41467-026-79000-y
- Ellenberger 等，GLE，2025-12-26 在线、2026卷：它是在线近似空间/时间反传的动力学框架，不能被改写成普遍“无梯度”。本片使用更窄且可对照的固定 affine head。https://doi.org/10.1038/s41467-025-66666-z
- Bellec 等，e-prop，2020：局部 eligibility 与学习信号分解提供基础；一般完整未来学习信号不能凭当前本地信息精确得到。本片的精确实数结论仅来自冻结 Q/K 后的特殊结构。https://doi.org/10.1038/s41467-020-17236-y

以上都是原论文或作者/项目官方文档；网页检索记录与 source refs 在 SOURCES_V1.json。没有把论文标题、摘要中的能力直接当成本仓库成果。

## 11. 更强 RSI 的下一步判据（本版不执行）

令 worker 参数为 θ、improver 为 I_φ、固定外部 evaluator 为 E。I_φ 用过去训练经验生成新的 θ 不足以证明递归改进。更强命题至少需要实际变化 φ→φ'，φ' 改变了未来候选生成/学习过程，并在一批未参与 φ 选择的新任务上，以同信息/全生命周期预算优于冻结 φ；第二轮由当前系统自己提出 φ'' 并再经过独立选择与 next-use。必须和“额外数据/额外搜索次数/人工补丁/只给 worker 更多算力”匹配对照。

本实验 φ（η/λ、credit算法、数据流程、selector）不变，所以即使两代 θ 都提升，rsi_verified=false。学习器 φ 的搜索/选择数据必须另建 meta-train/meta-validation/meta-test，不能复用本版已打开 E 后还称独立。这个后续门槛是定义，不是本轮新增实验或模型执行授权。
