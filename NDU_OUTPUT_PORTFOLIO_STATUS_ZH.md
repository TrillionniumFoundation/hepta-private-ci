# NDU 多模态输出组合：R17 研究、实现与实际验证

## 当前结论与新增结果

**encoder → 受控生成初值 → 全局递归 NDU → 动态输出资源分配，是可以继续实现的训练与推理框架。共同可行起点 θF 已存在；本轮从同一 θF 出发的均值、NDU、资源三组固定候选及独立冷重放全部完成，但六个非零更新没有产生满足完整原约束的新可选解。三个组最终均保留 θF。**

当前实物仍是 827,123 参数、固定预编码训练银行上的四输出生成研究实现。全模态原始 encoder、共同资源控制 w、在线 target-free critic、规模与泛化仍是实质开发目标。研究对象已经从“有没有可行起点”推进到“如何在真实 codec 与动态分支约束下得到可采用的训练更新”。

本次提交包含 HNMF 独立参考 crate 的五个源码文件及独立 Cargo.lock 修复，并归档实际 14 项测试通过和旧过滤器反例失败的证据。F57 已验收修复继续保留；F60 的完整 core gate、F61 原生验收及跨主机数值一致性仍按各自证据状态记录。

固定全仓审计分母为提交 9b849ab60cb26677831b3fcac409317093e9585e、树 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。正式语义覆盖为 **3,193 / 12,636 条固定路径**，余 9,443 条；当前 main 和并行分支变化不能自动继承覆盖。完整 R16 原文保留在 [R16_STATUS_PRESERVED_ZH.md](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/R16_STATUS_PRESERVED_ZH.md)。

## 1. 要优化的数学对象

初始条件应写为 s₀ = Eφ(x, m)，其中 x 是可用模态，m 包含缺失模态标记、时间对齐、任务条件和预算。encoder 输出共同语义状态及各模态状态，而不是已经确定的最终答案。生成状态 sₜ 至少包括共享语义、四模态生成进度、已形成的输出、剩余预算及使未来回报具有条件 Markov 性的历史摘要。若该摘要不充分，控制器应处理 belief state 或完整历史。

在连续时间解释中，可以研究

dsₜ = bθ(t,sₜ,aₜ,wₜ)dt + σθ(t,sₜ,aₜ,wₜ)dWₜ，

并按需要增加跳跃、首次到达、reset 和停止机制。这里 a 是生成或 refine/STOP 动作，w 是算力、时延或其他资源的连续分配。实际离散实现不必假定已经存在一个合法的连续扩散极限。尤其是把每一步任意噪声叫作 Brownian motion，不会自动给出正确的尺度或生成元。

全局递归效用可用带控制的 BSDE 表示：

dYₜ = −f(t,sₜ,Yₜ,Zₜ,aₜ,wₜ)dt + ZₜdWₜ，Y_T = G(s_T)。

在适当的状态充分性、可积性、比较原理及动态规划条件下，目标为最大化 Y₀。相应 HJB 形式为

∂ₜV + sup_(a,w) { L^(a,w)V + f(t,s,V,σᵀ∇V,a,w) } = 0，

终止、障碍和 reset 机制需要各自的边界或拼接条件。这是问题的结构表达，并未证明当前神经网络实例的最优解存在、唯一或全局可求。

有限生成树可以直接实现嵌套的条件风险调整。以收益的 entropic certainty equivalent 为例，α>0 时

CEα(X | h) = −(1/α) log E[exp(−αX) | h]。

逐节点折叠条件 CE 与事先指定的效用聚合器，才构成与该离散树一致的递归目标。只在最终输出分数上加一次风险罚项，通常是另一问题；预承诺风险与动态条件风险不能混用。

这与 Merton 消费—投资问题共享“状态—受控动态—递归价值—预算—动态最优决策”的组织方式。经典 Merton 的 CRRA、同质性、可交易资产和线性财富动态并未在生成任务中成立，因此不能把其闭式资产权重直接当作多模态最优分配。理论参照为 [Merton (1971)](https://www.sfu.ca/~kkasa/Merton_71.pdf) 与 [Duffie and Epstein (1992)](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)；本仓实例需要自己的假设、状态、支付与误差分析。

### 1.1 区分三类控制

| 量 | 在生成系统中的含义 | 必须由什么确定 |
| --- | --- | --- |
| a / route | 选择生成、refine、分支或停止 | 条件价值、质量约束、实际可行动作 |
| q | 随机策略或输出分支的条件分布 | 概率单纯形、同一状态下的分支回报 |
| w | 对不同生成过程的资源份额 | 资源如何改变转移、质量、时延和协方差 |

q 的变化可以改变随机选择分支的概率，却不自动改变单个生成器的物理算力。w 的意义必须落实在实际转移核、费用和联合质量中。四个输出的公共语义与相关风险必须进入状态或联合支付；不能只分别优化四个局部评分，再把平均值叫作全局组合最优。

## 2. θF：原质量门下首次完成的共同起点

R4 v2 的 48 列方向受限于分散的 17 词写入，并具有正的受限 LP 缺口。R16采用明确的 top-8 方向集合 K = conv(B₁, B∞/8)。相应支持函数为 max(‖·‖∞, ‖·‖₁/8)。这改变的是可用方向几何；原质量下限、原参数半径、原候选步长菜单和最终实际输出验收保留。

有效数学上界与最紧整数界分开记录：ceil(√48)=7，8 仍是可用上界，相关 erratum 已随源码归档。精确受限 LP 模型达到零 primal/dual 缺口；这一局部模型事实与神经生成的实际质量验收分别核对。

### 2.1 完整固定菜单结果

| 候选步长 | 原质量坐标通过 | 最大质量缺口 H | 最终用途 |
| --- | ---: | --- | --- |
| 1 | 96/96 | 0 | 通过共同 θF 验收 |
| 1/2 | 95/96 | 2279/204550963200 | 保留未通过结果 |
| 1/4 | 93/96 | 2281/102275481600 | 保留未通过结果 |

完整步长还通过原文本、定义域、受保护参数、结构及严格 legacy CE 门。其相对原 θ₀ 的参数平方距离为

2370560502984563158905735403895464707 / 1361129467683753853853498429727072845824，

处于原 1/8 参数半径内。θF 有 3,308,492 字节、827,123 个 F32 参数字，完整 SHA-256 为 e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1。布局完整 SHA-256 为 ea938b7b80035d45c1123d2db3f9879ff1e0e8f875f1cad67e41b21646d71b57。

R16实施 48 条新 F64 质量 VJP、2,304 次收缩、一次 LP、一个方向和三个固定步长。三个候选共 24 棵生成树、1,824 份媒体、288 个质量位置。每个方向支持上的实际新写入由旧方案的 17 词增加到 816 词。相对原 θ₀ 的完整检查覆盖全部 827,123 词；受保护 291,920 词保持，535,203 个可变词中实际变化 528,646 个。

warm 作业 1a29a185161-d253-5669 正常退出，输出完整持久化；全 cgroup CPU 86.879081 秒、墙时 90.5322172991 秒、峰值 RSS 464,777,216 字节。资源记账记录的是实际执行，未用作持续研究时长的替代。

### 2.2 独立冷重算

cold 作业 1a29a1de6ac-d253-56f8 从保存的三组完整权重重新加载并重新产生原始输出，复核 24 份树归档、三组评估、endpoint、invariance 和最终决策。决策与独立生成的对应对象相符，原 96 项门的通过模式保持为 96、95、93。

cold 内部执行 3,383,589 次检查，读取 2,481,369 个参数字，273 次文件读取共 207,512,360 字节。实际 CPU 50.348422 秒、墙时 51.7474359842 秒、峰值 RSS 393,801,728 字节。ROOT 另完整接收 24 份选定对象共 7,020,864 字节，并进行 10,502 次精确有理数和身份核对，覆盖 288 个质量位置。

θF 的接收解决了“在原门下没有共同可行起点”这一具体阻碍。它没有完成全局 NDU 最优性、端到端训练优势、held-out 泛化或生产部署的证明。cold 复核也没有重新证明所有梯度、Gram 或自动微分语义。

证据：[ROOT_ACCEPTANCE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_actual/ROOT_ACCEPTANCE.json)、[ROOT_CHECKS.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_actual/ROOT_CHECKS.json)、[warm RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_actual/RESULT.json)、[cold RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_cold/RESULT.json)。

## 3. 同一 θF 的实际三组比较

本轮先修正目标导数收集范围：终端收益只对真正终端输出反传，动态费用与物理资源目标保持其实际定义。72 条 VJP 包括 48 条质量和 24 条目标；实际完整梯度审计覆盖 75 个梯度文件。终端资源目标的梯度为零，不能沿用旧的非终端代理梯度，或为得到一个非零方向而改变目标。

共同参数候选使用相同 θF、原 θ₀ 半径、质量门、数据顺序、三档固定步长和筛选规则。均值与 NDU 分别求解一次受限 LP；资源目标使用解析零方向，不额外求解不必要的 LP。没有按结果临时加候选或放松约束。

| 固定候选族 | 步长 1 | 步长 1/2 | 步长 1/4 | 完整可行性与最终选择 |
| --- | --- | --- | --- | --- |
| 均值方向 | 94/96 | 95/96 | 95/96 | 三个非零候选均不可采用，保留 θF |
| 递归 NDU 方向 | 94/96 | 95/96 | 95/96 | 三个非零候选均不可采用，保留 θF |
| 实际资源目标零方向 | 96/96 | 96/96 | 96/96 | 三个对照复现 θF |

九个候选的 864 个质量位置中 856 个通过。均值与 NDU 的方向逐字节相同，各档实际 checkpoint 也相同；本次固定模型和目标下没有 NDU 优于均值的结果。非零候选的原始 mean/NDU 虽上升，不能把违反硬质量门或固定分支结构的候选计为可实现收益。

完整步长、半步、四分之一步分别出现 40、12、4 处分支计数变化，具体表现包括 Hamilton 分配由 [3,2,2,3,6] 变为 [3,3,2,2,6]。四分之一步仍有视频质量缺口 3187/409101926400；该失败 context 的全部九个节点计数保持原值。因此分支跳变不能单独解释这个质量失败，也不能把缩小步长当作质量可行性的保证。

warm 作业 1a29b0cfd50-d253-69a7 退出 0，生成九组完整候选、72 棵树与相应评估。独立 cold 作业 1a29b2bdbab-d253-6b27 退出 0，从冻结的完整权重重新产生输出，九组 checkpoint、layout、edit、assessment、endpoint、structure 及 72 棵归档均与 warm 对应对象一致；cold 未新增 LP 或 VJP。cold 实际墙时 166.643 秒、全 cgroup CPU 162.931 秒，三个族均选择原 seed，strict_ndu_advantage=false。

ROOT 已完整接收此处链接的结果、候选选择和完整 cold receipt；大的原始权重/媒体逐字节 ROOT 独立接收仍须按清单继续，不能把 native 内部全量比对或一个结果摘要当成 ROOT 已独立收齐所有原始字节。

证据：[warm RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/warm/RESULT.json)、[warm 独立复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/warm/INDEPENDENT_REVIEW.json)、[cold RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/cold/RESULT.json)、[完整重放比较](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/cold/COMPLETE_COLD_RECEIPT.json)、[冻结选择](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/cold/TRAIN_SELECTION_FROZEN.json)。

### 3.1 固定条件分布下的理论结果

对固定归一化概率 p 和 x∈[0,1]，设 R(x)=F⁻¹(μ−Varₚ(x)/4)，F(r)=9r/8+r³/64。局部算子逐坐标单调、凹，L∞ Lipschitz 常数可取 8/9。含直接 STOP 的两层递归可取曲率上界 Ktree=18700/19683。若整个线段内的条件概率、公共分区、拓扑、profile 与费用坐标保持固定，精确终端梯度 g 满足

ΔNDU ≥ gᵀδ − (9350/19683)‖δ‖∞²。

这是关于真实终端 payoff 变化 δ 的界。把 δ 写成 JΔθ+e 时还须扣除至多 (8/9)‖e‖∞ 的 chart 失配；浮点梯度和算术误差须另行控制。它不证明共享神经参数目标凹，也不覆盖条件分布已跳变的候选。原生 VJP 的一个小残差不能代替统一梯度误差界。

独立数学复核和有理数核算见 [FIXED_LAW_NDU_PROOF.md](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/theory/FIXED_LAW_NDU_PROOF.md)。本轮实际非零候选均离开原固定分支单元，不能凭此定理宣布它们的更新已获接受。

### 3.2 正在推进的下一种更新

下一步直接处理真实量化与反馈边界：在共享视频 head 的一行权重和 bias 上构造有限维更新，要求全部可达内部视频 payload 保持原字节，从而保持随后反馈、状态与公共分组；再要求所有实际终端像素误差非增，并在正概率路径上产生严格改进。其他参数及原半径继续受保护。

这是一种待实际执行和验收的构造方法。冻结 flow 与 policy 本身不足以固定后继状态，因为 head 输出会通过 codec feedback 回到状态；必须检查整个内部输出和实际树结构。即使构造成功，也只给出该固定训练银行上的共同参数可行改进，仍需更一般参数空间、未见数据和公平基线比较。

## 4. 将它发展为真正的训练与推理实现

训练侧可以从完整有限树与可微生成器开始：encoder、Hepta cell/neuron 状态、跨 cell 共享表示、模态生成器、控制器及递归价值共同进入优化。在小规模上先保留显式树和精确折叠，比较自动微分、有限差分和局部方向模型，再引入近似 critic 与大规模采样。

若内层控制精确求解且满足合适正则性，可研究 envelope 型梯度；若控制器只是近似，直接忽略内层策略变化会产生误差，需明确估计对象和偏差。可微生成、离散 token、codec 截断和 STOP 有不同求导问题。当前实际输出验收已经显示：小步长并不必然保留质量，这需要由具体动态和边界分析解释。

推理侧应由当前输出、预算和可用状态驱动控制器；真实 target 不能作为运行时可见输入。监督 target 可用于离线训练和评估，在线则需要经过校准的 critic、约束检测和必要的回退。资源控制必须使用实测费用或时延模型，必要时对设备、输出长度与并发负载分别校准。

原始四模态路径还需实际的数据转换与编码、对齐、mask、batch、缓存生命周期和跨模态一致性评估。把当前固定 4×768 的预编码输入改名为“全模态 encoder”不能解决这部分工作。基础模型目标也要求规模与泛化实验；小型训练银行的可行性结果不能代替它们。

### 4.1 时间尺度和组合扩展

本轮归档了 q、w 和全局语义的设计，以及离散步长一致性分析。若某步内的噪声方差是 O(h)，其连续解释不同于固定方差的逐步重采样；每步误差累积通常带有 T/h 因子，要求的误差尺度必须明确。带固定最小费用的 STOP 和“每步可重复免费决策”也可能对应不同的极限。

q 的混合、w 对实际资源的影响、联合语义状态与协方差结构需分别实现和比较。当前扩展菜单及时间轨迹方案是已审阅的设计，尚无新的原生执行结果。

设计见 [full_theta_q_resource_global_semantic_design_v1](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_q_resource_global_semantic_design_v1)。

## 5. HIA 的作用与实际边界

HIA 可以承载状态更新、约束投影、效用折叠、资源计数、张量核及受验证的候选替换协议。其价值在于把模型运算、状态布局和执行前提变为可检查的明确契约，并在稳定算子上探索机器级优化。

现有 HIA 实证范围是局部数值核：固定 Q16 区间上的 F(u)=9u/8+u³/64 及相应 inverse 路径，3 块、284 操作、18 输入案例、1,304 次检查、288 次比较；36 次 VM 与 36 次 native 结果对应。此处的有限样本一致性不等于全张量语言、全树导数、GPU/NPU、原始编码器或整个训练环节已经闭合。

继续使用 HIA 需要分别补全张量与浮点语义、内存/别名、导数与优化器、控制流、设备调用、完整状态恢复及成本比较。应先把稳定的数值协议接通真实产品，再按实际瓶颈替换核；语言本身不会替代 NDU 建模、统计泛化或最优控制证明。

## 6. 已通过验收的生产修复：F57 内存导入

原实现存在清理旧目标早于新内容准备的失败窗口。生产修复将新内容先完整准备在同父目录的临时目录，再备份旧目标、发布新目标，并在可恢复失败时回滚；返回的同步状态与实际成功发布相符。错误路径保存必要的恢复位置，不把部分失败当作已同步。

四个生产文件为 memory_import.rs、memory_import_sync.rs、memory_import_sync_tests.rs 和该 crate 的 Cargo.toml。ROOT 对照固定基线、格式化后像及最终验收后像，确认R16 提交使用最终通过版本。

原五道门全部完成：

| 原验收门 | 结果 |
| --- | --- |
| bazel-lock-update | exit 0 |
| fmt | exit 0 |
| just fix -p codex-external-agent-migration | exit 0 |
| scoped clippy | exit 0 |
| crate 原测试门 | 191/191 通过、0 跳过，含 19 项内存导入相关测试 |

此前取消的 desktop fix 作业及首次 nextest 缺失保留在原执行历史；ROG 验收完成后才接受生产后像。该修复处理正常进程内的准备、发布及回滚失败，不将同父目录 rename 推广为跨进程事务或任意掉电后的恢复证明。

证据：[ACCEPTANCE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/memory_import_publication_transaction_v1/root_final/ACCEPTANCE.json)、[POSTGATE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/memory_import_publication_transaction_v1/root_final/POSTGATE.json)、[原测试输出](experiments/multimodal_output_portfolio/control/continuation_20261217/memory_import_publication_transaction_v1/root_final/GATE5_STDERR.txt)。

### 6.1 HNMF 参考实现：支持事件的有效性

本次修复 qualification/hnmf-adversarial-reference 的 Reference 类型适配及边支持过滤。扩展、settling 和 contradiction 三条路径均要求支持事件在当前时间可读、未过期且未被 tombstone；即使两个端点已经分别被选中，不可读支持也不能继续产生贡献。任意一个当前有效支持仍会保留合法关联与矛盾，不把整条边一概删除。

真实 native 最终测试为 14/14 通过、0 ignored、0 skipped。对照仅恢复旧过滤器，同一测试在成功编译后因过期支持仍贡献 39000 而失败，证明新增回归能覆盖该缺陷。最终与对照的完整 JUnit、stderr、格式化后像及完整源码身份都已接收；受保护工作区 1,663 个文件的前后原生身份记录一致。

独立 Cargo.lock 与该 crate 自身 workspace 的实际依赖对齐。ROOT 已核对 MODULE.bazel 的 Cargo 输入边界：本补丁的独立 lock 不在 codex-rs/tools 的 crate.from_cargo 输入中，因此未声称或伪造一次 Bazel lock 刷新。修复范围是这个独立参考 crate，不等价于主产品全测试或多模态训练完成。

证据：[HNMF RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/RESULT.json)、[最终 JUnit](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/final.junit.xml)、[旧过滤器对照 JUnit](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/control.junit.xml)、[独立复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/INDEPENDENT_REVIEW.json)、[ROOT 接受记录](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/ROOT_ACCEPTANCE.json)。

## 7. F60、F61 与真实产品桥接

F60 的 UTF-8 文档字节上限候选已通过 fmt、fix、scoped clippy。原 core 测试在隔离临时目录后实际报告 3,799/3,822 名义通过、23 失败、9 排除；其中 24 个远端用例因前置条件提前返回，不能计为实际 body 覆盖。此前 ENOSPC 及超时失败历史保留。23 个失败尚未全部解决，完整 gate 仍开放。

选中的 guardian 网络审批用例在较短临时目录下用真实二进制独立执行：1 passed、0 failed、0 ignored、0 measured。外层接受器用宽泛的 test .*ignored 表达式误把“test result…0 ignored”识别成跳过，因而原 H 作业退出 1。原 RESULT failed 与外层退出码保留；独立原始流复核单列，且不会把一个独立通过用例推广为全部 23 个失败的单一根因或整套通过。Docker daemon 在当前用户下返回权限拒绝，远端 24 个 body 仍未执行。

F61 对 thread resume 状态数据库读取错误的传递修改与边界测试已静态审阅；原生 fmt、fix、clippy 和 crate gate 尚未完成。B63/B64 后续 fd 泄漏与 rate-limit 候选仍按静态候选记账，未通过原生 gate 不计为已闭合生产问题。

真实产品桥接已执行，但 ROG 的固定训练银行保持 95/96。对 inference_mode、eval 和 inference flag 的 2×2×2 八格原始矩阵，64 次 initial 和 640 次 policy 已全部实际执行；未运行 head、advance 或媒体 decode，因此这项诊断未重新评估质量。相同环境八格的 fresh h₀、root policy 和固定 h policy 逐字节一致。三个开关没有解释跨主机的数值差异；具体 Torch/kernel/ISA 根因仍待识别，不能把这项排除实验算作 95→96 修复。

证据：[wrapper RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/wrapper/RESULT.json)、[34 份完整原始记录](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/wrapper/COMPLETE_ORIGINALS.json)、[wrapper 独立复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/wrapper/INDEPENDENT_REVIEW.json)、[guardian 原始结果](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/guardian/ORIGINAL_RESULT.json)、[guardian 原始 stdout](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/guardian/guardian.stdout)。

## 8. 全仓审计覆盖

B63、B64 各新增 50 条不重复固定路径，正式覆盖从 R16 的 3,093 增至 **3,193 / 12,636**，固定剩余 **9,443**，分类待处理 217。B64 完整阅读 485,878 字节、12,822 行，并对原始范围和路径树作独立交叉核对。

语义全读由明确的批次审阅者执行，ROOT 核对完整源身份、实际阅读区间、路径树、前驱索引与不重叠集合。ROOT 没有把这种交叉核对描述成自己再次逐行独立语义重审全部源码。复制、构建、哈希或生成索引均不增加语义覆盖数量。

证据：[COVERAGE_INDEX.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/COVERAGE_INDEX.json)、[B63_ACCEPTANCE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/B63_ACCEPTANCE.json)、[B64_ACCEPTANCE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/B64_ACCEPTANCE.json)。B65 正在审阅，未正式接受前不加入本计数。

## 9. 原目标的实际状态

| 目标 | 已完成的实质结果 | 仍需完成的实质结果 |
| --- | --- | --- |
| 原门下共同可行参数 | θF 原 96/96、严格旧效用、原半径及 cold 重算 | 新数据、新轮次的持续验证 |
| 同起点三组训练 | 九候选实际比较和独立 cold 全部完成；零方向保留可行性 | 实际可行非零更新、NDU 超过强均值基线、未见数据 |
| 动态输出组合 | 四输出、refine/STOP、递归效用与固定 law 分析 | 联合资源 w、真实费用/转移/协方差、在线控制 |
| 全模态基础模型 | 固定预编码银行、小型生成模型 | 原始四模态 encoder、联合训练、规模与泛化 |
| 产品推理 | 实际桥接、八格开关诊断完成 | 95/96 缺口、跨主机数值根因、在线 critic、时延与恢复 |
| HIA | scalar VM/native 有限范围一致 | 张量、设备、导数与全流程效果 |
| F57 / HNMF | F57 原五门与 191/191；HNMF 最终 14/14 和旧实现反例 | 各自范围之外的产品集成仍单独验收 |
| F60 / F61 | F60 三门与完整失败记录；guardian 单用例实际通过；F61 静态候选 | F60 完整 gate、远端 body、F61 原生 gate |
| 全仓审计 | 固定 3,193 路径正式覆盖 | 剩余 9,443 路径与当前 main 差异 |

既有云探测记录为 Colab ready=false、Kaggle 三个配置账号 HTTP_ERROR；本轮科学执行使用明确记录的 desktop/ROG。资源名称、排队时间和短作业耗时不代替持续研究时长。本轮未创建小时续研任务；所有开放项按实际证据保留，未宣称全部 blocker 关闭。
