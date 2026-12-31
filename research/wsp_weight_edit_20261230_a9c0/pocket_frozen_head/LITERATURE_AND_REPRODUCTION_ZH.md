# 最新 Weight-Space Programming 文献与本次复现边界

检索口径为客户端日期 2026-12-30；链接优先指向作者论文、作者项目或官方源码。本报告把作者报告、代码核查、有限例执行与真实 Pocket4 工件验证分开。论文中的成绩不记成本次实验成绩，旧研究结果也不因本次重新引用就成为新的独立验证。

## 1. 已核对的一手进展

| 工作与版本日期 | 一手来源 | 对本任务的意义 | 本轮执行状态 |
|---|---|---|---|
| Sparks of Weight-Space Programming，2026-11-02 | [作者报告](https://rikiyat.github.io/blog/weight-space-programming/) | 展示 LLM 阅读、构造及修改权重的早期实例，也包括小型语言模型编辑；属于作者实验报告 | 没有调用外部模型重新运行该 GPT→LLM 编辑实验 |
| WeightLoop，v2 2026-11-14 | [论文](https://arxiv.org/abs/2611.07319v2)、[作者代码](https://github.com/limengran98/WeightLoop) | 将实验反馈用于可重复执行的权重更新程序；强调同反馈、同可写参数比较 | 文献/接口分析，本轮未重跑四个科学预测器 |
| WeightCode，v2 2026-11-26 | [论文](https://arxiv.org/abs/2611.25476v2)、[作者代码](https://github.com/Gen-Verse/Weight-Intelligence) | 用冻结 LLM 产生可执行权重程序，编辑后能力独立运行；保持原能力的约束是核心 | 本轮未重跑官方导航、ImageNet 或跨 ViT 完整实验 |
| FWSP，v4 2026-12-07 | [论文](https://arxiv.org/abs/2611.34612v4) | 将 forward 可观测编辑整理为带保持约束的解析求解后端，并研究能力边界 | 本轮做了自有真实头部的有界 ridge/PGD 对照；未据此声称复现该文跨模型成绩 |
| From Diagnosis to Repair，2026-12-09 | [论文](https://arxiv.org/abs/2612.14947v1)、[全文](https://arxiv.org/html/2612.14947v1)、[作者代码](https://github.com/FabSchmeiss/FromDiagnosisToRepair) | 把诊断、参数支持、bias 权限、数值基线和失败控制拆开测量 | 研读方法并采用相应控制思想；未运行其完整编辑会话 |
| Looped Weight-Space Programming，2026-12-24 | [论文](https://arxiv.org/abs/2612.41432v1)、[作者代码](https://github.com/mbzuai-oryx/LoopedWSP) | 将已知算法的单步写进循环 transformer，重复执行已知计算 | 本轮未复现其迷宫与其他完整 benchmark，不等同未知训练电路修复 |
| Weight-Space Programming as Compilation，2026-12-29 | [论文](https://arxiv.org/abs/2612.46094v1)、[作者代码](https://github.com/ahmedehabb/wsp-compiler) | 把可写明的 Python 规则编译成权重，并通过 splice/prune 等机制接入网络 | 固定源码执行了下述有限控制逻辑/剪枝/splice 审计；未复现全文全部成绩 |

这些工作展示了不同能力：从数字权重中推断结构、用代码计算修复、把明确算法编译成参数，以及在反馈循环中选择候选。它们不能统一缩写成“GPT 已经能理解任意模型并一次修改得到全局最优权重”。对 Hepta 而言，明确数学结构可以减少定位与求解的搜索空间；是否提高实际目标，仍须由原计算图、保持约束和未暴露样本来检验。

## 2. 12 月 9 日研究为什么改变比较口径

From Diagnosis to Repair 在 MNIST/Fashion-MNIST 小型网络上研究人为参数故障及训练诱发缺陷。作者报告 629 个编辑会话、147 个获接受修复，其中 146 个仅改输出层；禁止 bias 调整后，定位式微调可以取得相近改进。这些是论文结果，本次未复现这些会话或其测试集成绩。[一手全文](https://arxiv.org/html/2612.14947v1)

对本次实际实验，关键是把允许支持与目标分开：Pocket 的七个 PRICE 选项共享同一个 scalar scorer 和 bias，不能直接沿用该文普通分类头的逐类别 bias 自由度。将其改成七个独立 bias 会扩大支持集，必须重新定义同支持基线，而不能继续声称当前预算下的公平胜出。

本次因此同时比较约束解析解、Adam、强 PGD、标签置乱、等范数随机方向和软保持版本，保留全部候选与失败。直接法优于某个 Adam 配置，不代表超越同集合内的充分优化；本次强 PGD 与 direct 的方向及结果高度接近。具体数值来自本目录 [RESULT.public.json](RESULT.public.json) 和 [全部候选](ALL_36_FIT_CANDIDATES.public.jsonl)，不是把论文结果迁移到 Pocket。

这也要求把“能发现一种修复策略”与“可靠地实现并提交正确工件”分别验收。输入来源不一致、选择后异常和合法空选择都可以破坏研究流程，即使数值方向合理；本次五模块审阅发现并修复的三个控制流问题记录于 [公开审阅](review/Pocket4_Five_Module_Review_20261230.public.md)。

## 3. 12 月 29 日编译工作：已做的有限复现

官方源码固定为 [commit 90f9f4aa60c087e9e13657a148a26fc40fb9c918](https://github.com/ahmedehabb/wsp-compiler/tree/90f9f4aa60c087e9e13657a148a26fc40fb9c918)，tree 为 `4b13129b77a9f181a025971686c0e8cc640536b5`。27 个官方文件逐一核对 Git blob、长度和 SHA-256，原文件及 MIT 许可保留；修复在隔离副本执行。

该工作将已知 Python 控制逻辑编译为网络，核心编译/剪枝/splice 路径不要求 LLM 手写浮点数，也不需要梯度下降。论文还讨论与梯度学习相连的其他实验，不能把整篇所有实验概括为从未出现梯度。[论文](https://arxiv.org/abs/2612.46094v1)

独立有限审计的新编号为 `recovery_r1`。它没有调用外部模型、没有下载大权重、没有编辑真实 Pocket checkpoint。选择的五个官方测试函数在原始与修复副本均通过；这不是完整 pytest 套件、WeightBench 全任务或论文 Qwen 安全 LoRA 的复现。

| 已执行项目 | 原始固定版本/负对照 | 隔离修复或有限结果 |
|---|---|---|
| 正容差剪枝反例 | hidden bias 为 5e-10、输出增益 1e9，仍活跃的 ReLU 被判死，输出 0.5→0 | 改为计算所得 pre_hi≤0.0 才判死，保留该单元；7 个邻界 bias 回归均保持输出 |
| 激活类型反例 | Linear→Tanh→Linear，hidden bias=-1，输出约 -0.761594→0 | 只接受明确支持的 exact Linear/ReLU Sequential；六种不支持激活均拒绝且不改原参数 |
| 已知 dead-slot 剪枝/splice | 6→24→24→3 合成结构 | 64 个 Boolean 角点加 512 个随机输入的剪枝输出差为 0；512 个 off-trigger splice 输入差为 0；128 个 trigger 输入均执行目标动作 |
| live-slot min-norm 负对照 | 用低范数但并非死槽的单元编辑 | 512 个 off-trigger 输入中改变 7 次动作，最大输出差 0.29282718896865845 |
| strict/inclusive 边界 | x>0.5 与 x≥0.5 编出相同权重；在精确 0.5 两者 logits 都为 [5,5] | strict 在五个邻界输入错 1 个，inclusive 错 0 个；**本次未修复此问题** |

修改成本从原始参数累计：843 个参数中 original→pruned 改 318，pruned→spliced 改 20，但 original→final 仍为 318/843，约 37.722%。只报告最后 20 个会掩盖剪枝成本。NumPy float64 区间传播没有 outward rounding，因此上述剪枝条件不是自动严格的实数区间证书；有限测试的零差也不是对任意输入的普适非干扰证明。

独立审计结果 SHA-256 为 `44466dd7c564a3b864164d3afc224aff3cf95f3d073574b937a6bf27bd970ebc`，修补 diff SHA-256 为 `0f005d689d0f7ec4d1440df57e031330912e49780e9c8d51edce08cf4743d928`。完整源码、许可、输入输出和反例保存在已持久保存的编译器独立审计包；本 Pocket 目录不携带该执行包，也不把这些合成结果计入 Pocket 的 9 次 native 调用或模型质量成绩。

## 4. “无需梯度”必须逐阶段核查

一次矩阵更新有闭式表达，并不说明产生目标向量、定位位置、选择步幅与训练基础模型的全过程都无梯度。本次核对的三个官方目标向量实现都包含可求梯度的 delta、Adam 和 backward：

| 官方实现 | 一手源码 | 已核对 Git blob |
|---|---|---|
| ROME 的目标 value | [rome/compute_v.py](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py) | `7bd8e22c8c8c576822d2850963181884620b0c2f` |
| MEMIT 的目标 value | [memit/compute_z.py](https://github.com/kmeng01/memit/blob/main/memit/compute_z.py) | `9aceb7c4a4b7fde9d66965c7d234fe262abb9fdd` |
| AlphaEdit 的目标 value | [AlphaEdit/compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) | `b204c90be297ed25571e563344eefab9a5f0dd9b` |

上述结论限定于这些已核对源码，不把所有后继变体一概归类。本轮没有完整运行它们，也没有把其闭式写回步骤算成本次无梯度 LLM 修复。源码链接的 main 可以继续变化，表中 blob 固定本次核查内容。

Pocket 的 direct/retained/permuted ridge 求解使用缓存前向信息、SVD 与标量二分，没有 backward；Adam 基线有 backward，PGD 使用解析梯度，因此仍属于梯度优化，不能因未调用 autograd 就称为无梯度。生产父/子 checkpoint 的既有训练也没有被抹去。8 个研究候选的 F32 写回与验证不使用梯度；这与“模型从未训练”是不同命题。

已完成的本轮证据范围如下：

| 内容 | 实际完成 | 没有据此声称 |
|---|---|---|
| 真实 Pocket 冻结头 | 36 个完整拟合记录、8 个真实物化候选、同支持 Adam/PGD、全量历史重放 | GPT 自主发现任意深层电路、全模型训练替代、独立未来泛化 |
| HIA F32 物化与 publisher | 真实内核/ABI/来源绑定、完整分块收据、有限值与旧字检查、发布不确定性记录 | 新的科学模型质量收益、production CAS、任意故障下崩溃安全 |
| 离线恢复 | 8 次父 PRICE logits 逐位恢复、最终 selector 保持父权重 | ACT 或真实交易路径已验证、生产服务已升级 |
| 编译器独立审计 | 固定源码的有限控制、剪枝、splice、两项修复和边界负例 | 完整论文重现、LLM checkpoint 的通用非干扰、全局最优编辑 |

## 5. 从这些成果到 Hepta Neuron 的合理接口

REA 的明确身份是 [Reverse Engineer Anything](https://github.com/morluto/rea)，它为 agent 提供软件内部观察与证据，并不是一种已证明能修复所有神经网络的权重优化算法。这里借鉴的是“观察→提出可检查修改→执行→验证→保留或恢复”的控制流程；不能仅因接口形似 REA 就获得自动电路理解或优化最优性。

| Hepta 目标 | 可借鉴的结构 | 当前缺口与必须单独验证的条件 |
|---|---|---|
| 状态表示 | 固定 feature 的可达集合、残差与分离性分析可先判断读出是否有空间 | 相同表示对应不同最优动作时，确定读出不能同时满足两者；需状态/记忆或观测证据，不能靠任意权重增量补出缺失信息 |
| First-Passage / Reset | 把已知事件和吸收规则写成可编译的明确程序 | 精确阈值、重复命中、离开和 reset 后首状态必须路径级核验；本次 compiler 的 > / ≥ 反例仍是未闭合语义问题 |
| Call/Put 双通道 | 在共享状态下写出两通道的输出和保持约束 | 必须有真实通道经济含义、独立干预及另一通道的退化检查；不能把 PRICE 的任意两类改名替代 |
| Belief | 已知归一化和支持约束可编译或作为解析编辑门 | 后验更新需要观测似然与实际反馈；概率校准、未观测状态不能由 splice 自动保证 |
| Continuation Q | 在真实状态/动作下加入 continuation 与吸收边界约束 | Bellman 递推、折扣和终端效用必须来自实际契约；固定 readout 的小损失不证明 Q 已正确 |
| NDU 价值控制 | 用同一全局目标选择候选，并把保持、预算和拒绝纳入控制器 | 本轮只测 log-score NDU；财富轨迹、执行费用、ACT 与独立未来结果仍缺，不能宣布金融 NDU 优化完成 |

目前 native 子系统验证的是受控参数替换和完整工件的证据链，Pocket 控制器验证的是一个明确、很小的末层编辑集合。通用 agent 还需要可信的张量到数学算子映射、可因果检验的定位、适配该算子的保持条件、独立评估器及生产激活/恢复协议。把参数文件写成功与找到有用的修改分别设门，能防止“正确执行了错误修复”。

## 6. 复现和后续研究的验收口径

- 把方法论文、固定源码、实际输入、参数支持、目标、候选数、反馈预算及失败结果绑定到同一次编号执行；只提供一个正例或复用旧测试分数不构成新验证。
- 无梯度法至少与同支持、同约束、足够优化的梯度法比较；还应保留标签置乱、随机同范数及不编辑基线。本轮做了这些控制，但没有按族实现等墙钟预算。
- 有限非干扰样本、区间估计和正式全域证明分别标注；不把数值近零 KKT/gap 当成向外舍入的证书，也不把小数值损失当成分类能力上界。
- 对状态/事件/Q/NDU 的编辑，质量门必须覆盖对应语义与真实动作结果；本轮 PRICE 缓存不能替代这些契约。
- 复用 agent 写出的编辑程序与直接复制某次参数差分是不同实验；跨 checkpoint、跨分布和累计编辑都需要新的源码/数据/保持验证。
- 未调用外部 GPT 编辑器、未下载并重现论文中的目标 LLM 时，应写“未复现”。本轮没有把 GPT 编辑大 LLM、全文所有 benchmark 或未在本包运行的其他模型实验写成完成。

Pocket 的可执行步骤与真实指标见 [README_ZH.md](README_ZH.md)。它给出了本轮完整、可审核的失败结论和有限工程修复，不把这批历史 32 行包装成已经关闭原始全部研究目标。后续新样本或新模型执行应保留独立编号与阶段，不倒填本包历史口径。
