# hepta-private-ci 全仓盘点与 HCSN 专项审计

日期：2026-12-30。固定基线：[8de88fd39f823b7707b6906dbe7892b8855b20dd](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8de88fd39f823b7707b6906dbe7892b8855b20dd)，根树 977c81d6b1f66717767f2c4cbc41b0ed875a9970。本报告的历史结果来自该基线的保存材料；阅读、元数据核查和公式审阅不计作新的模型训练。

发布前另审阅到 c6638a0f5c1438fca7316b7ab20d50e26e0f0961 的完整差量：6 个提交、35 个新增文件，原有文件未改。该批真实 sigmoid/tanh 解码器的受限 MSE 凸域是相关理论进展，已在 [BASE_DELTA_REVIEW.zh.md](BASE_DELTA_REVIEW.zh.md) 单列。下文全树计数与 53 份来源均继续对应原固定快照，未混入差量或宣称已经诊断实际 checkpoint。

## 1. 结论

HCSN 的核心思路已有多条可执行研究实现：完整 He–Xiong 金融特征、有限分布状态的首达/恢复/重置、参数梯度、直接读出编辑、theta 正指数记忆和限定 HIA 原语。当前有价值的工作是连接具体接口、修补数值误差并验证独立任务收益。一般 CTMC、Erlang 恢复、矩阵指数拼接和阶乘矩不应重复记为首次闭合。

证据支持“可构造、部分可微、部分可直接求解、可作受控实验”，尚不支持全模态基础模型优势或从编辑器自身知识恢复未知模型有效权重。固定特征逆解、有限模型正确性、任务泛化、总成本与生产运行是不同结论。已有负面结果需要保留；新推导也必须继承适用域。

## 2. 实际覆盖范围

经 GitHub 接口读取 main 根树，各根子树及全部 172 个 research 子目录；所有分块返回均未截断。合并检查路径唯一性后得到：

| 项目 | 文件数 | Git 文件大小合计，字节 |
|---|---:|---:|
| 全仓 blob | 30,551 | 623,107,288 |
| research | 16,006 | 352,759,868 |
| codex-rs | 10,502 | 110,529,897 |
| tools | 1,665 | 85,380,732 |
| experiments | 696 | 20,360,717 |
| qualification | 683 | 40,191,722 |
| docs | 244 | 4,154,998 |
| scripts | 194 | 2,987,661 |
| .github | 160 | 1,880,392 |

全仓共 **35,233 条记录，4,682 个 tree、30,551 个 blob**。大小来自 Git 元数据；没有下载全部二进制或完整克隆历史。HCSN、rollover、stem、parameter field、theta memory、first-passage、renewal 路径过滤命中 4,148 个文件，其中 866 个代码类路径、543 个 Markdown 路径。路径匹配仅用于定位。

专项取得并阅读 53 份源码/报告，重新计算 Git blob 身份，53/53 一致。完整树分块与来源清单已归档到本目录 [audit](audit/FULL_TREE_MANIFEST.json)；读取文本及根 AGENTS 的原始取证另保存在工作目录 audit_baseline。它们构成**全仓元数据盘点加专项内容审阅**，不是逐行审查 30,551 个文件、全仓安全认证或全部测试重跑。

hcsn 分支名称查询完整翻页取得 **259 个名字**，下一页为空；另保留根分支列表第一页。未逐分支比较与 main 的合并关系或审阅内容，不能称为全部分支内容审计。main 固定于合并 #8870，保护检查包括 CI required 和 Architecture required。根 [AGENTS.md][agents] 约束既有模块边界、小而可审阅的修改和 Rust 的 just 工作流；本审计只写研究报告。

## 3. 可复用实现地图

| 能力 | 已有来源 | 实际范围 |
|---|---|---|
| 完整金融核 | [R11 kernel.py][r11] | 股权、边界、有限期限首次到达、债权与一阶 Dual 导数；差商和局部 ODE 稳定处理 |
| 统一分布 neuron | [R12][r12report] | 每内容 8 个 active 格点、2 个 Erlang 恢复阶段；联合状态、矩阵指数、Rust uniformization/Gillespie |
| 原生有限传播 | [R19][r19] | 40 状态 FP64，READ/REFRESH、RESET、首达/重复计数、冷进程续算 |
| 连续空间投影 | [hcsn_qvi.rs][qvi] | 有限体积密度、移动边界、确定年龄队列和重置；不同于 Erlang |
| 正/反极性均值流 | [hx_renewal][renewal]、[hx_opposed][opposed] | 固定输入区间的仿射状态/ready/事件均值；F 被声明成独立神经时间率 |
| 随机计数及反馈 | [阶乘矩][moments]、[joint_feedback][joint] | 两状态 PGF、0/1/2 阶乘矩；四状态随机 ready 耦合、tilted law 与分段 Jacobian |
| 实际 Brownian 首达重置 | [first_passage_reset][first] | 固定 drift/diffusion/reset 和确定 refractory 下的单日期计数分布；不是一般 restart 状态 |
| theta 正记忆 | [memory.py][theta] | 均匀 log 网格显式容差、M5 非均匀正窗口；raw convolution 和 unit-DC lowpass 分开 |
| 自然文本原型 | [integrated_operator][integrated]、[概率修订][probability] | HX、renewal、记忆和读出；已有目标统计错配修复 |
| 权重直接编译 | [weight_edit.rs][weightedit] | 冻结仿射特征、明确 decoder 的最小范数候选；retention 仅覆盖给定行 |
| PFT 读出 | [逆解][pft]、[mergeable QR][pftmerge] | 已知 H、完整概率观察；共同坐标下的 R/G/e 摘要 |
| HIA 执行 | [r2 native][hia] | guarded mac32 已验证；完整向量循环/carry/符号/舍入仍部分在 host |

这些目录的状态布局、事件含义和数值合同不同，代码量不能相加为一个已经训练完成、统一执行的基础模型。

## 4. 金融映射的数学约束

[12 月 28 日数学稿][math28] 已包含 killed Green 核、自由边界仿射求解和局部二次贴合；[12 月 29 日数学稿][math29] 补充了停止问题适用域及 renewal 稳定性。应保持以下接口含义：

1. 股权 E 的正值本身不是恢复力，必须在状态方程中规定方向、增益与时间尺度；原模型的外生流动性成本也不自动产生神经元间恐慌传播。
2. 原 default 是吸收终止。重复 spike 必须增加 reset/refractory/renewal，这些是神经扩展。
3. smooth-pasting 给股权零延拓一阶贴合，不保证 F/G 风险通道全域可微；它们的边界右导数一般不为零。
4. 固定参数下 b 为常数，单传 b 不携带样本信息；安全距离、分布状态或受控边界变化才是信息载体。
5. F(x,m) 用作神经 firing rate 是另一个明确模型，不能称原金融首达的瞬时 hazard。恢复年龄、历史及与内容的相关性需要足够状态。
6. expm 对声明的有限生成元给出精确时间传播表达；网格、反射上界、系数冻结及浮点误差仍需分别控制。

[R12 理论][r12theory] 已说明固定 Q 的完整状态满足 semigroup，时变 Q 给 chronological evolution family；Erlang-2 不等于确定 delay，合并两个恢复阶段通常不满足 Markov 闭合。

## 5. 已执行的任务证据

### 5.1 不规则时间分布任务并非空白

[R12][r12report] 有八种子、HX/GRU/连续对角 SSM 共 24 次拟合。每核心约 20 CPU 秒，训练/验证 384/96 条长 12 序列。参数数目 15/5,844/3,444；计算预算匹配，但容量和结构先验不同。IID 间隔 0.15/0.45/1.05，OOD 为 0.05/0.75/2.10。核心与控制器作 2×2 分解：

| 域 | D−B utility | 95% 配对区间 | Holm p | 原增益门 |
|---|---:|---|---:|---|
| IID | +0.00296498 | [-0.00533478, +0.01126475] | 0.71875 | 未通过 |
| OOD | -0.00557774 | [-0.01880359, +0.00764811] | 0.71875 | 未通过 |

分布推断改善 posterior Brier，却未稳定转成收益；同模型通用 HMM 得到相同后验，不能归为金融核独有收益。保守成本门也未通过。内容与恢复相关性被 factorization 丢弃后，3,192 次构造比较有 52 次动作改变；另一个 1,764 次均值压缩目录没有动作变化，两者均须保留。

N8/N16/N32 保存首达误差为 0.286815/0.174220/0.097476；半格吸收修正候选降至 0.146659/0.028757/0.006371。投影误差能够改变动作。重做固定 Q 的普通不规则时间任务容易重复旧结论。

[R19][r19] 的 64 个正式数值案例通过；状态与 SciPy expm 最大差 8.88e-16，首达/重复计数差 4.55e-15/1.41e-13，64/64 冷进程续算和 64/64 时间切分成功。这是有限传播资格，不是任务优势。

### 5.2 直接训练已有统计修复

最新 [概率目标修订][probability] 已修复“单标签平滑 log 概率回归再 softmax”的错配，采用 one-hot 概率 ridge、simplex projection 和正混合。不能把旧问题继续列作完全未处理的 blocker。

| 方法 | Alice 固定测试 NLL，两种子 |
|---|---|
| 旧 centered-log 直接解 | 4.769873 / 4.752126 |
| 概率直接解 | 2.994752 / 2.997454 |
| 同特征同平方目标 BP | 3.280389 / 3.200161 |
| 固定特征 CE | 2.783355 / 2.787990 |
| embedding 与 CE 联合 | 2.713810 / 2.703525 |
| 同池 bigram | 2.377333 |

Oz 固定文本上，概率直接解 2.973213/2.991459，完整 CE 2.716044/2.723659，bigram 2.445920。修复有效但没有超过强简单基线。16 候选验证约 9.85–11.79 秒，不能只拿约 0.06–0.07 秒 SVD 对比 BP 总训练。Alice/Oz 已被反复查看，不能再称盲测。

更有信息量的自然文本实验是固定同池 bigram 条件均值，仅让动态 HX/theta 学残差，并加入 no-state、打乱状态及同特征 GD。上游报告已提出该方向，本轮应复用其动机。

### 5.3 规模与直接编辑

[foundation 结果][foundation] 的 0.1B/0.5B/1B 是物化解析规则网格及读出，参数数目不代表学到相应知识；紧凑 1,438 参数版本在固定比较中更快且更准确。16 scene × 64 tick 的保存植物任务里，zero-action 成本 0.171136，analytic drive 0.201206，phase drive 0.325937，没有收益优势。不能用这一个任务否定所有后继控制器，也不能忽略它泛称已胜出。

[反射模型同支持比较][reflected] 修改相同 32 个 upper 参数、固定另外 134 个；24 次更新后 direct dev CE 增加约 2.52e-6，匹配 BP 下降。direct 总训练 18.2196 秒、带匹配搜索 BP 17.0487 秒、plain BP 2.78327 秒。没有 backward 仍需支付目标构造、回归、搜索与 replay 成本。

## 6. PFT、编辑器知识与 HIA

[PFT 逆解][pft] 需要已知 H 和完整有限 log-probability；数值秩决定可观测方向，共同词表平移 gauge 和隐藏零空间无法由这些观察识别。greedy token、top-k 或编辑器知道的事实不能替代数据合同。未知 backbone 和未观察输入没有由此得到唯一正确权重。

[QR 摘要][pftmerge] 保存 R/G/不可拟合残差 e，坐标相同时保持平方目标。256 隐藏行、128 维、50,304 词表面板与中心 SVD 字段差约 2.75e-15，但满摘要 51,642,376 字节；拓扑比较在单进程完成，未测得网络提速。

[最新补充][pftdelta] 引用的 R17 独立 64 篇留出仍为平均 ΔNLL +0.01101750、CVaR ΔNLL +0.07173769，两个 ≤0 门均失败，准入 DENY_ALL。119 次参数更新不用 autograd，但仍是手工梯度迭代。本审计读取保存报告，未独立重跑全部外仓日志。

HIA 用于把已定义的数学/数值合同降低成原语，检查内存、ABI、return/abort 及实际机器输出并计费。[r2][hia] 的 471 个唯一输入、两侧共 942 次调用通过，但两侧同一 ELF；这是执行资格。151 项聚合的遍历、carry、符号和最终舍入仍在 host。HIA 不增加参数识别信息，也不自动修复标签、反馈稳定性或模型泛化。

## 7. 本轮增量的去重

| 拟做内容 | 基线已有 | 合理的本轮增量 |
|---|---|---|
| killed resolvent 股权 | [R11][r11]、[数学稿][math28] 已有 Green 核、零流动性处理、十阶展开 | 较短非局部等价式、独立参考、接缝与成本 |
| 非均匀 theta 模态 | [memory.py][theta] 已有 M5 非均匀窗口和渐近界 | 最新 reciprocal-variable-step Q4 的可计算全时间界、实现误差分层 |
| 分布 CTMC/Erlang/reset | [R12][r12theory]、[R19][r19] 已执行 | 复用，不重复计首创 |
| 计数条件矩与 tilted carry | [六维矩][moments] 已逐段携带；[joint_feedback][joint] 已有 32 段 tilted law | 不将一般矩系统/分段相乘计新 |
| Duhamel 控制 | [有理数 CTMC][rational] 已有静态量化扰动 t‖Q−Qhat‖∞ | 连续仿射 Q(t) 的 midpoint 抵消界、自动分段和整数包络 |
| 动态任务 | 固定 Q 不规则时间、部分分段输入已有 | 连续输入变化、整轨迹拆分、顺序反转/OOD 与总成本 |

本审计独立核对以下实数局部界：Q(s)=A+sD，s∈[-h/2,h/2]，全部 Q(s) 严格保守、非对角非负，则

\[
\|U-e^{hA}\|_\infty\le
\min\left\{\frac{\|D\|_\infty h^2}{4},
\frac{\|[A,D]\|_\infty h^3}{12}
+\frac{\|D^2\|_\infty h^4}{64}\right\}.
\]

Duhamel 中令 F(s)=U(-h/2,s)D exp((h/2−s)A)，对 ∫sF(s)ds 减 F(0)，用 F′=U([A,D]+sD²)exp 和 Markov 收缩，即得 1/12、1/64；跨段 telescoping 可累加。tilted generator 不保守，不能沿用该收缩。浮点近似行和不是严格保守，应精确重建对角或另计行和缺陷。时间离散界不等于 expm 浮点误差界。

当前 main 元数据及 commutator midpoint、Qmid、Duhamel、time-ordered 内容检索未找到相同连续仿射选步实现。这支持限定的当前基线增量定位，不证明未合并分支及全历史绝无同类方法。

## 8. 最值得做的动态实验

1. 复用 R12 完整状态和公开观测，让生成元随 ramp 输入连续变化；加入积分输入相同、顺序相反的轨迹。比较细积分参考、粗冻结、自适应有界传播和同模型通用 CTMC，分开测数值误差和任务输出。
2. 按整条独立轨迹拆 train/validation/test，不让相邻窗口跨拆分。间隔、坡度、反转频率、缺失率设置独立 OOD 面板；候选冻结后生成测试轨迹。
3. direct/GD 使用相同特征、目标、参数支持和验证预算；另报学表示的 SSM/Transformer。不能只向 HCSN 提供真 Q 或教师后验；已知 law 的方法应明确列为 oracle 或同信息结构对照。
4. 保留 no-state、打乱状态、等均值不同分布的控制。指标包括概率/Brier/NLL或实际策略收益，测误差是否改变动作；状态不同不能代替机制收益。
5. 总费用包含特征构造、expm/包络准备、选择、验证、缓存、导出和运行。按独立种子/轨迹群报告配对不确定性，不将同一拟合的时间点当独立实验。

这仍是合成动态任务，只能关闭该任务的问题。全模态主张需要真实内容任务、同数据/调参预算、强 SNN/Transformer 和端到端费用。

## 9. 剩余 blocker

| 问题 | 当前身份 | 关闭所需证据 |
|---|---|---|
| 统一事件语义 | F-rate、真实首达、Erlang 和确定年龄队列各有成立范围 | 明确网络状态/事件/reset/输入合同并保持接口一致 |
| 连续变输入/移动边界 | 固定及分段传播成熟；连续冻结误差须单独处理 | 时间流定理、实现级包络、独立参考；移动边界另需域/变换证明 |
| 参数识别 | R12 三金融参数仅两个可识别方向 | 可识别坐标、额外校准或实际观察；有梯度不够 |
| 无 BP 普遍替代 | 固定特征凸子问题可解 | 同支持同质量总费用比较及未知任务评估 |
| 动态/基础模型优势 | 多个保存任务未过收益或费用门 | 新冻结独立留出、机制控制、端到端费用 |
| HIA 全链执行 | 部分原语和有限合同通过 | 完整时序算子、buffer/循环、真实 forward 与费用 |
| 全项目闭合 | 不能从资格检查数量推出所有研究目标 | 每项绑定明确定义、证据、适用域及剩余条件 |

本审计没有新增训练、生产采用或 20 小时研究进程。产出是完整 main 元数据、专项来源、重复工作识别，以及新增数学/实验需要补上的具体差距。

[agents]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/AGENTS.md
[r11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py
[r12report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/unified_cell_r12_20261031/REPORT_ZH.md
[r12theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/unified_cell_r12_20261031/theory/PROPOSITIONS.md
[r19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/native_kernel_r19_20261101/REPORT_ZH.md
[qvi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/codex-rs/hepta-neuron/src/hcsn_qvi.rs
[renewal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/hx_renewal_20261229/model.py
[opposed]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/hx_opposed_20261229/model.py
[moments]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/stochastic_renewal_20261229/qualify.py
[joint]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/joint_feedback_20261229_r2/model.py
[first]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/first_passage_reset_20261229_r2/model.py
[theta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/theta_memory_20261229/memory.py
[integrated]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/integrated_operator_20261229_r2/model.py
[probability]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/integrated_operator_20261229_r2/probability_revision/REPORT_ZH.md
[weightedit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/codex-rs/hepta-neuron/src/weight_edit.rs
[pft]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/parameter_field/README.md
[pftmerge]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/parameter_field/MERGEABLE_READOUT.md
[pftdelta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/research/hcsn_rollover_theta_20261229/LATEST_PFT_HIA_ADDENDUM_ZH.md
[hia]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/research/hcsn_continuation_20261229_r2/HIA_NATIVE_ZH.md
[math28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/research/hcsn_rollover_review_20261228/MATHEMATICS_ZH.md
[math29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md
[foundation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/research/hcsn_foundation_20261227/RESULTS.md
[reflected]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/reflected_comparison_20261221/RESULTS_REVIEW_ZH.md
[rational]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/research/wsp_continuation_20261226_29b5/robust_law_identifiability/ROBUST_LAW_IDENTIFIABILITY.zh.md

