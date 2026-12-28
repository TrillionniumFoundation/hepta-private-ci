# Weight-Space Programming / REA 一手研究核验

检索截止：2026-12-21（用户时区 America/New_York）。本文区分文献核验、可执行复现入口与本研究提出的方法。文献表的数字均为原作者报告，本分支没有重跑这些作者实验。另行完成的 Hepta B49 Adam1000 / F32 存储修复是真实 checkpoint 实验，见独立结果报告，不与文献数字混用。

## 一、直接结论

1. 直接权重编辑值得作为 Hepta 的受约束研究分支。证据已经包含能力安装、可复用权重程序和多任务控制改进，不应概括成只能修复故障；WeightCode、iWSP、AstraForge 提供了不同范围的正面结果。其优势通常来自可明确表达的任务知识、结构和可检验假设。
2. 这些结果尚不支持 GPT 普遍读懂完整权重、免数据增加任意能力或总比梯度训练便宜。最新 WSP/GRPO 对照在其 LLM 推理设置中仍发现能力收益不足。必须核算编辑器推理、前向请求的实际 batch、生成 token、诊断工具、候选筛选和最终评估成本，不能把某一任务族的正面或负面结论扩到整个 WSP。
3. Hepta 解析算子正确但端到端收益不足，有可能来自状态不可辨识、目标错配、收益/成本尺度、策略选择或模块耦合；这些问题有些能编辑权重，有些必须改状态、接口、数据或目标。必须先做因果定位，不能把低收益自动判定成参数缺陷。
4. REA 最合理的对应为 [morluto/rea](https://github.com/morluto/rea)，全称 **Reverse Engineer Anything**。它是 MCP/CLI 调查与工具组织框架，不是名为 REA 的神经权重优化算法。可借鉴其“检查—证据—解释—修改—验证”工作流，应用于自有模型。

## 二、一手文献与实现

| 研究 / 日期 | 核验到的主要证据 | 对本任务的作用 | 一手来源 |
|---|---|---|---|
| Sparks of Weight-Space Programming，2026-11-02 | Qwen3.5-0.8B MATH-500 7.9%→48.1%；主要消除循环。新增 Gemma 3 270M 对照从6.8%到最高7.7%，50请求为7.0%，没有稳健的新能力增益。 | 优先寻找明确行为故障；同时记录失败编辑。 | [作者文章](https://rikiyat.github.io/blog/weight-space-programming/) |
| 原始 Experiment 8 完整日志 | p50c：50成功前向请求、158 turns、80 Python runs、20.3小时，其中4.7小时等待服务；每个请求最多512生成或1024 teacher-forced文本。 | “50 passes”不是50个样本，也不是一次纯读权重。 | [官方日志说明](https://github.com/RikiyaT/lm_understand-logs/blob/main/exp8_math/README.md) |
| 原始 p50c 精确 patch manifest | 两个 MLP down projection，每层64列；触及131,072个位置，但实际 BF16 变化130,188个值（65,260+64,928）。 | 区分 touched entries、FP32变化和持久化位级变化；验证dtype后的回滚。 | [官方 manifest](https://github.com/RikiyaT/lm_understand-logs/blob/main/exp8_math/runs/p50c/edit/manifest.json) |
| 原始 Experiment 4：Kinetix | 171,664参数、PPO约10亿环境步失败的car任务；一次无工具回答给51条编辑，改变6,073参数，作者独立测试1024/1024成功。 | 一个更便宜、规则清晰的公开修复重放入口；不等于通用训练替代。 | [官方实验说明](https://github.com/RikiyaT/lm_understand-logs/blob/main/exp4_fix_car/README.md) |
| Exploring WSP，2026-11-06 | 0.8B/9B、7组任务、16条轨迹；6条保留原始权重。一次单列编辑实际变动1023个BF16值，MATH提升29.45个百分点。 | 保留原模型必须是合法结局；发现、确认和提交选择要分开。 | [论文](https://arxiv.org/abs/2611.09382) · [全文](https://arxiv.org/html/2611.09382v1) |
| WSP-Scope 官方仓库 | 本次网页文件树只有 WSP-Scope-Project.pdf，没有可直接运行的完整 harness。 | 不能声称克隆此仓库就已拿到完整官方复现代码。 | [仓库](https://github.com/WSP-Scope/WSP-Scope-Project) |
| Replicating WSP，Turing Institute，2026-11 | 对小网络读写的复核支持规则编译；在新游戏上，读权重较擅长输入几何，却通常没有恢复动力学规则。MNIST写权重低于数据拟合模板基线。 | 必须加解析/手工构造基线与未知规则任务，区分程序编译和机制发现。 | [研究机构发布](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights) · [论文PDF](https://www.turing.ac.uk/sites/default/files/2026-11/paper.pdf) |
| WeightBench，2026-11-13 | 42任务、5轨道、2K至7B目标；有代码、任务注册、预算与结果记录，研究仍指出可靠修复大模型和判定不可能编辑困难。 | 导入独立任务，防止只挑成功案例。 | [论文](https://arxiv.org/abs/2611.18553) · [官方实现](https://github.com/Aayush-Marasini/WeightBench) |
| Self-WSP，2026-11-21 | 0.8B自编辑选优可有较大提升，但随机编辑有时相当；保留编辑仍常损害独立验证，解释有失真，普通运行弱于择优运行。 | 必须有同位置/同范数随机编辑、编辑器盲测与全轨迹成本。 | [论文全文](https://arxiv.org/html/2611.28833v1) |
| Edits Without Abilities，2026-11-29 | 视觉语言模型12运行，闭式修改可改善输出/OCR误差；缺失的识别技能未凭空得到，teacher forcing可能高估自由生成改进。 | Hepta 同理要测闭环rollout，局部算子/单步拟合不够。 | [论文](https://arxiv.org/abs/2611.39858) |
| CoreTab，2026-12-01 | 30二分类任务，稀疏ReLU、非零权重中位238；强调推理速度/精度Pareto。 | 对结构化状态、小型解析head更有参考意义；不能把部署推理加速当成开发成本下降。 | [论文全文](https://arxiv.org/html/2612.01168v1) |
| Where Does WSP Help in Repairing Vision Models?，v2 2026-12-06 | 新版扩到5网络/3任务/2主要agent。已知故障或有原权重时脚本常足够；无可靠参照会误判。降质输入导致低分的完好模型，在10次中9次被编辑且损伤原分布。 | 必须包含“模型正常但输入分布变差”负对照，禁止把低分当作故障证据。 | [最新版本](https://arxiv.org/html/2611.28781v2) |
| Tool Use and Reasoning … Open-Weight LLMs，2026-12-16 | 14种30B–550B编辑器；没有模型在全部读/修/写任务都可靠，工具和推理预算显著影响效果。 | 不能把云端强编辑器表现直接归给手机/本地小模型编辑器。 | [论文全文](https://arxiv.org/html/2612.27474v1) |
| WeightCode，v2 2026-11-26 | 用可执行程序安装新计算：SCAN 新组合0%→99.8%，BabyAI 新 pickup 动作0%→98.4%。程序在5个独立训练 ViT 上重新计算编辑，保持源收益的83%–110%；直接复制固定 patch 效果差。 | 对解析 Hepta 更值得借鉴的是“根据各 checkpoint 结构重算参数的程序”，而非固定数值补丁。 | [全文](https://arxiv.org/html/2611.25476v2) · [官方实现](https://github.com/Gen-Verse/WeightCode) |
| Can WSP Replace GRPO?，2026-12-16 | 5个0.27B–4B模型、4个推理任务。相同训练分割/评估下，FCS 在原输出已成功解析的20种设置中，WSP显著内容改善1种、GRPO为12种。 | 为 Hepta 区分读出修复、原动作恢复与真正 NDU 增益；此结论限定于该 LLM 实验。 | [全文](https://arxiv.org/html/2612.25872v1) · [官方实现](https://github.com/Day333/wsp-vs-grpo) |
| AstraForge，v2 2026-12-16 | 从规则构造共享控制器，再按每任务一条诊断 episode 逐轮修复。Atari10 held-out HNS 12.08%→54.22%，CW10共享 head 成功率94.13%。 | 全任务平均分门可接受个别任务回退；Hepta 应明确 NDU 聚合目标与必须保留的约束。 | [全文](https://arxiv.org/html/2612.21586v2) |
| WSP Needs a Standard Library，2026-12-14 | 20个原始 WeightBench 任务、222次核验运行；静态代数工具改善若干修复/编译任务，例如 Sonnet loop repair 0.110→0.542。 | HIA 应原生提供可审计代数及持久化检查，减少 Agent 临时脚本错误；工具提升不等于全任务可靠。 | [全文](https://arxiv.org/html/2612.22773v1) · [官方实现](https://github.com/Exorust/wsp-toolkit) |
| iWSP，2026-11-13 | 代理用代码编写透明特征与权重，在算法/NLP及脑编码任务上迭代改进；部分模型可由简短解释重建。 | 可将 Hepta 解析算子编译成透明权重程序；仍须防止通过数据伪相关提高验证分。 | [全文](https://arxiv.org/html/2611.18114v1) · [官方实现](https://github.com/csinva/weight-space-programming-autoresearch) |
| ROME，NeurIPS 2022 | 使用因果定位与rank-one参数更新，并测局部性和泛化。 | 作为成熟的确定性结构编辑比较基线；它与通用LLM自主写权重应分别标记。 | [作者项目](https://rome.baulab.info/) |

### 最新正面结果的成本与准入边界

WeightCode 的一次合成通常需要几十至百余分钟，限制8次外部检查，但这不等于8次全部计算：标签无关探测和程序内部选择另有成本。论文采用证据、检查、选择、最终测试隔离；v2 把3条有限差分探索轨迹移出无梯度主张。原作者报告部分任务 API 成本约5–13美元，跨模型重放无需新 LLM 调用。它支持重用程序的价值，尚不等于合成全过程计算更少。[方法与补充材料](https://arxiv.org/html/2611.25476v2)

WSP/GRPO 使用同一评估，不是相同 FLOP 预算。WSP 最多50个请求，每个可生成512条或探测1,024条文本；GRPO 使用 rank16 LoRA 和固定一轮训练。其低成本约束解码对照可恢复不少 WSP 收益，说明必须加入接口/读出基线；不能由该结果否定视觉程序的能力安装。[实验设置](https://arxiv.org/html/2612.25872v1)

AstraForge 的“一条诊断 episode”没有包含候选选择的所有环境步。Atari 十轮的控制器 wall 为6.89±0.75小时、环境交互约133万步，另有大量编辑器 token；论文的 PPO wall 参考为1.97–4.50小时。它有较少交互下的质量收益，但不是该设置中更快的 wall 结果。固定选择种子与最终 held-out resets 分开；均值改善仍允许任务间损失。[成本与干扰分析](https://arxiv.org/html/2612.21586v2)

wsp_toolkit 的静态代数和预检有明确工程收益，然而线性化代理不能替代完整非线性因果验证。iWSP 的“无反向传播”也不是全流程无拟合：脑编码评估拟合 ridge 读出，并重复使用验证反馈搜索；其语言/音频分支记录了数百至数千迭代。两者都需要把搜索和评估计入总成本。[工具边界](https://arxiv.org/html/2612.22773v1) · [iWSP 方法与成本](https://arxiv.org/html/2611.18114v1)

## 三、最小可复现路线与边界

### A. 公开固定编辑重放

这是验证“给定公开patch能否复现行为”，不是验证“代理重新发现了patch”。优先在CPU可承受的小网络上重放官方Kinetix实验；完整取用该目录中的输入权重、编辑语句、环境版本和独立测试种子。重放原始和编辑版时使用完全相同的环境、采样规则、动作读出和种子对。

如已有Qwen3.5-0.8B与合适GPU，可独立重建p50c，只替换manifest记录的两个tensor；执行前检查base tensor身份，执行后核对实际BF16变化。评估必须匹配thinking模板、32,768输出上限、temperature 0.6、top-p 0.95、top-k 20、presence penalty 1.5。应另设合理低成本decode/harness基线，说明收益有多少来自循环消除，多少来自能力。

### B. 重新发现编辑

以未见的、预先生成的已知故障副本为校准任务：错位的输入通道、单位变换、读出符号/标签约定、局部饱和。给代理架构与非测试诊断材料，不告诉故障类型或位置。固定编辑预算和每次请求最大样本数。与预注册脚本、随机同范数编辑、局部梯度训练比较。必须加入未损坏模型，允许拒绝修改。

### C. 真正的Hepta任务迁移

真实checkpoint的原因未必是一个可逆故障。先冻结数据和模型身份，诊断端到端目标；之后才定义候选、对照与验收。每种结论只能依赖其真实执行结果，不能由公开Qwen/Kinetix成功类推完成。

### D. 新方法的可执行入口与当前复现状态

| 官方实现 | 最小可核验入口 | 该入口实际验证什么 | 本轮状态 |
|---|---|---|---|
| [WeightCode](https://github.com/Gen-Verse/WeightCode) | 固定提交后执行 `uv sync --locked` 与 `uv run weightcode reproduce scan` | 原训练 checkpoint 上重放正式公开程序，重建并核对论文测试集、child 参数哈希与 base/child 结果；不调用 LLM | 本仓12月18日已经完成九臂实验；本轮核当前 HEAD、官方常量和旧结果，去重后没有再跑 |
| [WSP vs GRPO](https://github.com/Day333/wsp-vs-grpo) | 先用已有预测日志核 `analysis/fcs.py`；完整训练沿 `grpo/scripts` 的固定配置 | 严格/宽松解析及内容变化分解；正式质量比较还需模型、数据、GPU训练和编辑器预算 | 已核官方实现；未重跑五模型×四任务 |
| [wsp_toolkit](https://github.com/Exorust/wsp-toolkit) | 先在合成权重上核 `inspect` 和 `check_patch`，再选纯代数单项任务 | tensor身份、有限值、形状、稀疏支持、范数和局部代数行为；不自动证明真实模型质量 | 已核 MCP/CLI/SDK；本轮 F32 格点检查是自有独立实现，不能标为 toolkit 官方复现 |
| [iWSP](https://github.com/csinva/weight-space-programming-autoresearch) | `uv run experiments/evolve/setup_run.py demo` 后按官方运行目录执行 `interpretable_transformer.py --task addition-five-digits` | 给定透明程序的 evaluator 与输出；从零重新发现还需 Agent 迭代和完整成本 | 已核公开代码/日志；未运行其模型构造实验 |
| AstraForge | 根据论文固定构造、诊断、选择与 final seeds；先取得作者可核验工件 | 可复现必须包含候选轨迹、所有选择 episode 和被拒编辑 | 本次未定位可核验的作者公开实现/原始轨迹；不能把同名无关项目当官方代码 |

这些入口优先处理接口和复现资格。真正复现主结论必须另外冻结作者版本、完整环境、数据分割与预算，再执行全部指定评价。不能将一次演示、保存输出重分析或本轮 B49 对照计成上述论文的独立复现。

### E. 已有 WeightCode SCAN 复现的本轮去重审查

2026-12-21 新鲜读取的 [作者仓库 HEAD](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a) 仍为 `297c24db4b63c09a78d3552ac5f90865eaf95c9a`。本仓 [12月18日实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_weightcode_scan_20261218_6016) 已经固定该源码和模型库修订 `4c27541829737b8a4c438634d12792043409706d`。本轮独立核对官方 `scan.py` 的程序、child、test 三个 SHA 与旧原始摘要和冻结九臂计划，完全一致，故没有再次执行。

既有实验在803,975参数的模型上改257个标量，公开程序使新组合命令由0/2,568提高到2,563/2,568，旧命令保持996/1,000。仅 embedding、去 bias 的组合、反向编辑均没有新命令 exact-match 改善；head加bias为683/2,568。随机同支持/同范数的第三个对照改善634个新例，同时损坏25个旧例。因此必须同时保留机制消融和旧任务保护；三个随机种子不足以估计通用随机成功率。[原结果与全部消融](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_weightcode_scan_20261218_6016/RESULT.summary.json)

原程序编辑约220.613秒，其源码审计计入10次 forward / 15,195序列；原 base/child 评价另含7,136序列。九臂评价实测72次 forward / 32,112序列、265.803秒。这些不包含最初编辑器搜索或基座训练。旧包 `weightcode_scan_reproduction_20261218.tar.gz` 已在 Library 保留；本轮只核元数据和 Git 证据，没有重新下载模型或再测数据。[原成本与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_weightcode_scan_20261218_6016/README.md)

这是真实的固定程序独立重放与消融，历史编辑器为 Claude Opus 5.5；既不是本轮新 GPT 重新发现，也没有新增充分训练基线或证明 HeptaTrader 收益。新增去重记录见同交付目录的 `WEIGHTCODE_PRIOR_REPLAY_DEDUP_AUDIT.json`。

## 四、Hepta六模块的诊断映射（本研究提出的实验设计）

| 模块 | 首要可证伪假设 | 定位实验 | 允许的首轮编辑 | 必须保留的对照 |
|---|---|---|---|---|
| 状态表示 | 单位、尺度、通道顺序、时间对齐或信息缺失造成状态别名 | 对齐同一轨迹的原始输入、编码、动作；检查同编码不同最优动作 | 可逆单位/通道修正、线性读出修复 | 原编码、明确单位修正、扩状态版本分开；不能以权重掩盖缺失信息 |
| First-Passage / Reset | 阈值/复位事件与离散步长或后续状态衔接不一致 | 边界附近事件时间、复位前后状态、越界概率、再发放间隔 | 受界约束阈值、局部gate或尺度修正 | 不改解析公式的基线；步长减半与事件精确模拟 |
| Call / Put 双通道 | 符号、对称关系、阈值或融合权重错误 | 成对反向输入、通道交换、单通道消融 | 符号/增益、融合head，保持约束 | 单通道、对称构造、随机等范数和反向编辑 |
| Belief | 后验校准不足、混合状态不稳定或重复计证据 | 可靠性图、Brier/log score、冻结belief后的闭环收益 | 温度、偏置、投影/归一化常数 | 校准改善与端到端NDU改善分别报告 |
| Continuation Q | 后继目标、折扣、终止标志或读出错误 | 同状态动作比较、Bellman残差、horizon分层校准 | 固定特征上的局部低秩/读出编辑 | 同特征ridge/闭式最小二乘、局部Adam、oracle标签 |
| NDU 价值控制 | 即时指标改善却偏离全局NDU，成本权重或约束不匹配 | 同随机轨迹的价值增量与风险/成本分解 | 决策head、效用/成本尺度的受约束编辑 | 固定原始效用定义，报告收益、风险、周转、算力；不能改目标来造提升 |

## 五、解析编辑可以提供什么

下面是候选数学工具，不是已验证的Hepta实证结果。

设某个已定位的线性读出为 y = W k，目标是把特定状态特征 k 的读出改为 y*，同时减少对其他校准特征的影响。令 r = y* − Wk，C为正定校准二阶矩加正则，求

min tr(ΔW C ΔWᵀ), subject to ΔW k = r。

其唯一最小扰动解为

ΔW = r (C⁻¹k)ᵀ / (kᵀC⁻¹k)。

这可以用拉格朗日乘子直接验证。它只保证该线性子层的一点约束和二次度量最优，不保证非线性下游、闭环轨迹或NDU改善。C应通过训练/校准数据确定，不能用最终测试集。求解线性系统而非显式求逆更稳健。

若必须在保护特征B上保持完全不变，令P = I − BB⁺，A为要修改的特征矩阵，K = PA。精确约束 ΔWA = D、ΔWB = 0 的可行性要求 D K⁺K = D。满足时最小Frobenius范数解可取 ΔW = D K⁺；不满足时必须报告冲突，不能声称同时精确保护和修复。若P几乎把k消掉，编辑范数会变大，这是定位或表示不足的实际信号。

这一条应标成“代理选择机制＋解析求解”，与“代理直接给出数值patch”“梯度训练”“随机搜索”分别记账。无BP不等于没有优化，也不等于没有使用数据。

## 六、HIA子系统应承担的具体职责

建议由主代理结合真实HIA语法实现，不在未核验的语法上编造代码。

1. 模型身份：checkpoint版本、tensor名/shape/dtype、数据划分、原始目标与环境版本。
2. inspect：受界读取tensor切片、统计量、结构化模块语义和诊断激活；为每次读写记录上下文。
3. propose：保存可解释假设、目标tensor、稀疏或低秩patch、保护集、预算、预期不变量。
4. validate：shape/dtype、有限数、数值边界、支持集、范数、保护tensor与实际持久化变化。
5. evaluate：只在校准/开发集做候选筛选；所有前向/rollout与梯度基线成本统一计数。
6. commit_or_restore：先写独立副本，原子地提交经过验证的版本；失败恢复原始字节，而不是简单加负delta。
7. evidence：报告每个候选，包括拒绝和失败；代理给出的解释不被自动视为事实。

运行中训练器会继续改变参数，故patch必须绑定一个冻结版本。否则“读取θ₀、训练器写θ₁、再应用基于θ₀的patch”会破坏因果比较。若日后接续训练，还要验证优化器状态、动量和量化重新打包语义。

## 七、消融与算力核算的最低要求

- 同一冻结checkpoint与同一未触碰测试窗口。
- 原模型、明确接口/单位修复、LLM直接patch、解析结构patch、随机同位置同范数patch、等预算局部训练、编辑后局部训练。
- 分别改变六模块；再验证有机制依据的组合。只有在训练/开发集选好组合以后才开最终测试。
- 编辑方向反转、错层/错通道、取消保护约束、取消因果诊断、只给统计不给原tensor等消融。
- 对连续时间/交易样本，按时间块分割和配对统计；相邻步不能当成独立样本虚增置信度。训练/验证/测试间隔按标签实际依赖窗口设置。
- 报告所有候选数、编辑器token、CPU/GPU秒、环境步、前向样本数、生成token、峰值内存、权重写入/加载成本。至少给质量对计算预算曲线。
- 比较真实闭环NDU、风险与成本；局部解析正确性、预测误差、单步Q误差只能作为诊断指标。
- 回滚验收包含异常中断、坏shape、NaN/Inf、base版本不匹配、持久化后读取一致、最终输出/模型字节与原版一致。

## 八、版本、核验与本轮实证的关系

以上链接优先指向已核正文版本或作者仓库。Vision repair 的2026-12-06版本已更改标题、作者与实验范围；WeightCode 采用11月26日 v2，AstraForge 采用12月16日 v2。搜索摘要不能代替这些版本的实验设置。

本轮实际 Hepta 证据另见 [B49 实验公开报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0ebe31f0dfeae7d5ebfdef5a8f0908ffabd7d1a/qualification/wsp_b49_adam_f32box_actual_20261221_4f65/README_ZH.md)：固定 Adam1000 的原候选因存储越界拒绝；确定性第二候选通过几何门后出现显著动作退化，同样拒绝。该实验使用已曝光数据，未完成新 OOS 或充分收敛训练对照。

这份负结果不会否定上述新能力证据；它限定了当前 B49 / 固定 Q / 既有保护目标的可行方向。对 Hepta 原生子系统，下一步应把“可执行权重程序＋精确持久化合同＋全局价值与局部保护验证”组合起来，并用真实冻结 checkpoint 和未曝光评价决定是否晋级。
