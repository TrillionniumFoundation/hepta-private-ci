# Hepta Neuron Weight-Space Programming：证据、数学边界与原生实现

证据日期：2026-12-01。本文汇总已完成的研究与仓库内既有实验，严格区分实际原件实验、制造控制、条件证明和未执行草案。研究链尚未达到“全部 blocker 闭合”或生产收益验收。原始权重、市场样本、完整隐藏状态和私有执行定位信息不在本文中。

## 1. 当前能够支持的结论

最关键的新结果是否定的：在原候选选定后独立生成、已完整保存的 6592 个世界上，原四方向最优的直接编辑未通过任何一项预先固定的统计验收。IID 与 OOD 的平均 NDU 都低于 KEEP；不能因为它高于某些梯度对照，就将它视为值得替换原模型的改善。该结果见第8节，原8192世界实验的未知后缀仍单独保留。

直接参数编程在结构明确的问题上确实能够构造有效权重：本轮在作者公开策略网络上定位一个隐藏单元，只修改一个 F32 偏置，使精确可达性性质从0变为1。Hepta 原件研究也得到可复用的数值实现、无效搜索排除证书和逐位一致的增量 NDU 核。但它没有在现有 Hepta 实验中显示普遍优于梯度训练的端到端模型质量。

本轮最有用的结果包括：

- 原 32 个 Renewal GEN 世界、四条预先固定编辑方向上的完整二进制浮点步长区间已闭合：上界等于已有直接编辑见证，精确 gap 为零。
- 实际 Laya 最后一行在明确有效权重预算及因素范围内，对全部 84 条已存表示和 1008 个比较均不能翻转 PRICE 类别。继续在这个条件范围内优化 NLL 无法解决这些行上的类别错误。
- 原32世界指定正概率支撑策略单元的657行约束已有精确半径夹界：原Q147预算及扩大14%的预算均被排除；新有限字见证与下界相差不超过1.85×10⁻⁷。新完整checkpoint已实际达到32个固定B目标初值，平均0.302091；这说明原拟合问题在更大的明确研究域内可实现，并不证明新世界收益。
- Rust 已有受控的原件解析、固定 B 的 Q147 编译、真实字节编辑及完整逆变换恢复链。原2157行终止读出与五组旧 NumPy 基准已逐位相同；原2579事件的增量价值核也已实际逐位通过。这些数值结果与独立质量失败分别记账。
- 对独立前缀中 IID/OOD 各一个最坏案例，已从原始保存的表示、动作和价值定位到唯一有正访问概率的 WAIT→READ 翻转。精确残差分解排除了浮点误差解释；Belief 与终止读出没有变化。该诊断尚未产生经独立验证的新修复。
- 大量保留的负结果说明：代理二次损失、局部残差或概率校准改善，不能直接充当 NDU、检索质量或交易收益改善。

## 2. 最新文献的可迁移部分

### Bench the Weights，2026-11-27；12月1日作者源码核查

[新论文](https://arxiv.org/abs/2611.37936v1)研究42个含稀疏结构缺陷的网络。它强调联合缺陷造成的修复困难：正确的部分修复可能暂时不涨分，过早撤销会阻止完整恢复。根代理另外读取作者仓库57f94f81的完整树和关键执行源码，发现solver提示词本身建议仅保留明显涨分编辑，这个指令因素与代理能力应分别分析。作者预告的bug_injection与42个problems在本次固定完整树中尚未出现；不能把发布日期当作已取得实验材料。

本项目据此给出一个两处符号缺陷的全输入解析反例，并明确区分隔离候选保留与失败整体事务回滚，详见[联合修复推导与源码审计](BUNDLE_REPAIR_THEORY_ZH.md)。本文未执行作者42题，未把论文成绩记为本项目成绩，也未把新四臂设计插入已有Fresh5。

### 工具受限的量化权重修复，2026-11-24；12月1日公开原件核查

[量化修复论文](https://arxiv.org/abs/2611.33031v1)的保留P2修改以固定逐行尺度改变卷积整数码。root已读取作者固定源码和完整公开权重原件；尚未执行分类重放。需要区分作者的仅卷积核平衡77.63%、卷积核加FC行平衡77.80%和不改FC的LLM产物77.95%，这些都是作者报告。公开结果没有证明LLM优于确定性规则；有校准数据的AdaRound另有梯度和信息成本。

[源码审查与独立推导](PTQ_MECHANISM_AND_TRANSFER_ZH.md)给出结构迁移的严格边界：组残差和控制某类激活均值下的线性误差，不自动控制协方差误差、离散动作或NDU。若要求对全部激活向量统一缩小线性输出误差，新残差只能是旧残差的绝对倍率不超过1的共线向量。一般组平衡会改变方向，因此需要实际可达域或分布约束。新公开权重机制审计仍未执行；其本地源码写入在环境不可用时于dispatch前中止，新增数组解码和前向均为0。

### WeightCode，2026-11-26 的 v2

[论文](https://arxiv.org/abs/2611.25476)通过冻结语言模型生成可执行权重程序，将新计算装入既有网络。作者报告 SCAN、BabyAI 和 ImageNet 的能力改善，并比较重新执行程序与直接复制固定权重差值。其跨模型结果支持“按当前模型结构重新计算编辑”，不能推出任意模型只读权重即可提升真实任务能力。作者提供的程序重放与一次新的盲测发现应分开评价。

### WEBench，2026-11-27

[论文](https://arxiv.org/abs/2611.37841)覆盖 210 个任务、56 个家族。作者报告 1461 个计分实例中通过 1218 个；448 个答案由权重本身确定的实例全部通过。主要失败集中在已学习权重与不可见真实数据的结合。这与当前 Hepta 的代理目标失配、状态分布变化和未来收益验证问题直接相关。

### OpenWSP，2026-11-26

[论文](https://arxiv.org/abs/2611.36676)提供 152 个开放语言模型任务，模型规模 360M–1.7B。其 51.0 是 improvement index，不是通过率。技能改善比某些结构识别和事实写入更难；不能把可解释的小网络结果无条件外推到大模型端到端能力。

### FWSP、WeightLoop 与 Self-WSP

[FWSP 的 2026-11-27 v2](https://arxiv.org/abs/2611.34612)专门研究不依赖 LLM 的确定性前向优化：解析拟合、受保护子空间及其边界。它提示本项目必须加入相同表示、数据与可编辑参数范围的确定性编译器基线。保护某个有限子空间并不自动保护完整多步轨迹。

[WeightLoop 的 2026-11-14 v2](https://arxiv.org/abs/2611.07319)使用累积实验反馈生成可复用编辑程序，并通过独立折与保存/重载检验。它使用反馈数据；其预测指标改善不能替代 Hepta 的 NDU 评价。

[Self-WSP，2026-11-21](https://arxiv.org/abs/2611.28833)保留了一个关键反例：在 shuffled 接口和指定预算下，随机搜索可匹配一项任务上的自编辑增益，另一项任务则较弱。该结论不等于随机搜索处处相同；它要求把“指标上升”和“理解电路”作为两个待验证命题，避免忽略接口、反馈和搜索预算的差异。

### 识别不可能编辑、结构选择与失败保留

[WeightBench，2026-11-13](https://arxiv.org/abs/2611.18553)把42个任务分成读、修、写、识别不可能编辑与无数据压缩五条轨道。作者报告的困难包括语言模型修复，以及区分“不可能”与“只是很难”。这使本项目的半径下界、无翻转界和精确失败证据成为能力的一部分：一个合格Agent应能给出有范围的不可行证书并停止该方向，而不是用更多训练步掩盖约束。

[Weight-Space Programming Doesn’t Need Transformers，2026-11-17](https://arxiv.org/abs/2611.22055)比较固定Transformer与允许Agent设计结构的情形。作者在主要为选择题的设定中得到可解释稀疏表及关联记忆模型，同时明确预训练语言模型仍更准确。本项目的推论是：显式事件状态、解析转移与小型可编程价值读出值得成为独立架构选项；不能将此论文当成大规模已训练Hepta模型可被任意表替换的证据。

[Exploring WSP，2026-11-06](https://arxiv.org/abs/2611.09382)保留16条编辑轨迹中的6条未获可靠改善、继续保留原权重的结果。成功局部编辑与跨任务迁移并不稳定。因此本轮也保留所有拒绝、旧数值不一致和未确认调用，不以最终单个成功例子替代整条研究账本。

### 自改权重与独立复核：新增核对的三项研究

[Language Models Can Rewrite Their Own Weights，2026-11-18 v2](https://arxiv.org/abs/2611.21885)报告开放27B模型通过自己的推理、前向反馈和权重编辑改善自身；较小模型可能不编辑或破坏自身。论文的自修复与能力提升是其特定模型和任务的结果，本项目未重跑该27B实验。

[SELFWRITE，2026-11-22](https://arxiv.org/html/2611.29513v1)将激活差异、奇异方向和低秩投影组织成多代编辑。其五代实验使用每代八个候选、固定500题gate及独立500题test；最终test avg@4由76.30%到77.75%。这里的gate被多轮用于选择，不能称作每代全新的确认集。项目推论是将“候选搜索反馈”与“冻结后独立确认”分开；沿用其可重放程序机制，不直接沿用其接受规则作为Hepta尾部风险保证。

[Replicating and Extending WSP，2026-11-16](https://arxiv.org/abs/2611.21449)复现了小网络权重编写，但其新游戏和反编译对照将能力范围收窄到程序编译、输入层布局识别等。由此，识别了某个张量或构造了一个有效编辑，仍不等于自主恢复了未知电路的完整语义；需要保持条件不变的行为干预及未见任务对照。

以上是新增文献核对，未计入本项目实际复现实验的成功数量。检索涵盖截至2026-12-01已能核实的论文与作者原始页面，不宣称穷尽全部新稿。

### 规范编译与语义识别的两个新边界

[Spec2Weights，2026-11-25 v1](https://arxiv.org/html/2611.34711v1)把明确的符号任务规范编译成小型MLP、CNN、RNN或GNN权重。作者在15项主要任务中证明12项满足其指定性质，新30项规范的首次提交通过25项。证明依赖小整数、受限可达集合和声明的float32求和规则；论文排除了TF32等更弱算术。它没有证明任意已学习网络的浮点权重可直接修好，也没有给出Hepta未来市场分布的保证。作者明确指出，写权重的一方读到了规范，梯度对照只看到样本，信息并不对称；页面仍写将发布代码，因此本轮仅完成原文核对，没有声称复现其作者实现。

[Can an LLM Actually Reason and Program about Neural Network's Weights...，2026-11-05 v1](https://arxiv.org/html/2611.08070v1)用小CNN检查只读权重的推理。其探索性实验中，局部BatchNorm等算术能正确，而置换后的类别语义判断失败。样本规模和无前向核验限制了结论，不能据此断言所有GPT都不理解权重。对本项目有用的检验是：局部公式解释、动作语义恢复和实际干预效果应分别计分；输入/输出标签或隐藏坐标变换后，还应验证结论是否随等价变换正确迁移。

结合Hepta的解析结构，规范编译适合明确已知的转移、事件状态和受约束价值读出。它不能替代未知真实收益、来源新鲜度或共同环境误差界；这些是待观察的量，无法仅从一组权重中推导出来。

### iWSP 与 REA

[iWSP](https://arxiv.org/abs/2611.18114)强调显式权重/特征程序和可检验计算结构。[REA](https://github.com/morluto/rea)是 Reverse Engineer Anything，提供 agent 驱动的逆向工程思路，并不是一个已经证明能修复 Hepta 神经网络的现成优化器。

据此，Hepta 的 Agent 应输出可复用、绑定具体张量语义和数值契约的程序。程序必须声明读取了什么数据、是否用了解析导数或优化器、如何验证行为、哪些内容被保护。没有神经网络反向传播不等于没有优化，也不等于没有使用数据。


### 将 ICL 写入权重：作者 v2 与本轮复现范围

[Weight-Space Programming Writes In-Context Learning and Matches Fine-Tuning in Language Models，2026-11-23 v2](https://arxiv.org/html/2611.26841v2)已链接[作者公开源码](https://github.com/y3nk0/weight-space-programming-study/tree/82a218c340b4ba32b5f224d552100090cd70a69e)。该版本不能继续沿用旧稿“将发布代码”的判断。作者标准编辑条件允许编辑器利用先验知识增补实例，存在0–98%的测试输入重合；严格只允许16对样本时，部分结果低于其梯度对照。某编辑器在CPU重写前向还绕过了名义forward计数，所以“相同16个给定样本”和“相同调用次数”均不自动等于相同信息或计算。

公开仓库是七份Qwen2.5-0.5B保存补丁的重放集，未包含整个编辑器harness、轨迹和全部224次运行。本轮选择其中capital_fable_s2一个单元补丁，已核对114个测试输入/全部答案列表及三组各896个参数的原始delta。冻结比较为四种原wording×KEEP、原顺序16示例ICL、FULL、KEY_ONLY、VALUE_ONLY，共20个cell、2280个计划预测。单次ICL对齐原第一排列，不对齐作者三排列均值。

[原Kaggle入口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e44590a7d97abedc92dd6f7adae5a67d30c863c6/qualification/wsp_public_capital_kaggle_20261201)的ERROR现已完成全产物取证：实际Transformers5.20.2被旧版本门拒绝，拒绝位置在下载/加载/forward之前，三项均0，没有模型质量结果。第8.17节记录完整证据及保持原20cell任务不变的新兼容修订。补丁重放不计作GPT重新发现编辑，不作隐藏测试或完整论文复现；模型、配置、tokenizer和许可均绑定同一完整revision。


### 机器人策略的定向权重修复，2026-11-25 v2

[Targeted Repair of Robot Policies with Weight-Space Programming](https://arxiv.org/abs/2611.31715v2)把激活诊断与少量权重写入用于3.35B机器人策略。作者复用两个低活跃单元、修改约6000参数；锤击任务在200个留出场景中由56.5%提高到70.5%，其中修好41例、破坏13例。该例经过四轮模拟反馈，不能称为零评估；另两项任务未获明确改善。对Hepta有价值的是先定位可触发的失败子空间，再做有条件的局部干预，同时保存新增伤害。它没有证明固定H49、Q147编辑族足够，也没有给出真实NDU的全局保证。本轮已核对论文与作者来源，尚未取得并重放其作者权重补丁。[本轮方法审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bed56b323550f72c7bc008a4c119347e53388e91/qualification/wsp_robot_targeted_repair_audit_20261201)

## 3. 实际模型必须分开讨论

2026-12-01 已重新核对所研究的实际Laya适配器、完整候选清单和两个ScaleNet文件的完整SHA，与已完成实验的父件相同。当前服务、调度与数据可用性的详细观测单独保留在私有审计中。历史模型实验不构成实时训练、broker选择或未来收益资格。

### 3.1 当前 Laya 路径

实际基础网络有 321,908,995 个参数，适配器有 2,379 个因素参数。原始文件与训练样本的早期审计见 [PR 7670](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7670)。其中 32 条已用训练行的语义已核对；480 条未用行中，470 条的信息窗口与训练重叠，仅 10 条属于去重后的历史行，严格前瞻样本为零。

后续独立保存的 12 臂实际 CPU 实验读取同一适配器，在 RAW 与 COMPACT 表示下比较 KEEP、直接编辑、匹配代理 GD、AdamW 和因素变换等条件。[后续证书的公开身份桥接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11f12ddd7beccd23ef5aae070025ea5abd2de1ef/qualification/wsp_laya_last_row_certificate_20261130/PUBLIC_SUMMARY.json)绑定原 RESULT：633,155 B、SHA256 `8af319ba1edfeec7ddc51482b9744e5a8c68af02837d33351e37b6ec71b4564d`；内层 196 成员归档为 8,273,897 B、SHA256 `d3ba1b0d2efec6c77a1f8c00fe2765ca3d0ff234e57b23908d5485831bc75432`。8,413,471 B 外包是不同对象，不能混用身份。PR 7679 是前置的零前向因素几何研究，不是这次实际 12 臂试验。

关键端点：

| 表示与端点 | TRAIN NLL | 10 条去重历史行 NLL | TRAIN 正确数 | 历史正确数 |
|---|---:|---:|---:|---:|
| RAW KEEP | 2.3504296748 | 2.4257633709 | 1/32 | 0/10 |
| RAW DIRECT / 匹配代理 GD | 2.3393270948 | 2.4107206391 | 1/32 | 0/10 |
| COMPACT KEEP | 2.2862351556 | 1.8191091438 | 2/32 | 4/10 |
| COMPACT DIRECT / 匹配代理 GD | 2.2774302807 | 1.8185221954 | 2/32 | 4/10 |

每种表示的 DIRECT 与匹配代理 GD 得到字节相同的适配器。它们改善 NLL，却没有改变这些 PRICE argmax。直接解的测得 CPU 时间也没有优于这个很便宜的代理 GD，因此不能据此宣称速度优势。COMPACT 是原有输入构造方式，不能宣传为新发现的生产修复。

实际实验共 152 次完整前向、184 行，包含 116 项缓存一致性及 36 项选中条件的完整模型检查；128 个代理 GD 步、384 次神经反向，20 个更新应用、364 个超半径更新恢复。完整 CPU 447.141265 秒，墙钟 249.066835263 秒；表示采集成本包含在内。历史数据的分类结果和 ACT 诊断不等于交易收益。

### 3.2 ScaleNet 路径

这两个 30 张量、1,047,612 个 F32 字的 checkpoint 是三视图检索模型，不能与 Laya 或 Renewal 控制器混称。

[PR 7676](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7676)完整保留 36 个梯度试验、72 个端点和两个直接编辑结果。固定 DEV 规则是 Recall@10 严格提高且 MRR 不下降。梯度有 4/36 通过，两个直接编辑均失败。该比较使用相同父模型及 2048 对 TRAIN 样本，但负样本库和总计算量不同，不能声称等算力。历史 held 已被观察，只作描述。

[PR 7706](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7706)随后放开 P/W/c，共 47,552 个物理可写字，能在实数意义表示任意三个 692→16 的仿射读出，不再受旧固定投影行空间限制。六个直接 ridge 解均优于相应 GD128 的二次目标；十个优化端点却全部使原 TRAIN InfoNCE 更差且未通过 DEV。完整增量 CPU 39.889449794 秒，另有已完成的表示采集成本 168.087931 秒。

这排除了“这个代理目标只是没解好”的解释，未排除别的目标或所有可行编辑。

## 4. Hepta Neuron 端到端诊断

逐模块原始证据与历史研究范围见[完整阻断矩阵](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e8616fc639824a4e16cb0df676b6c25f2812e3ed/qualification/wsp_module_blocker_audit_20261130/BLOCKER_MATRIX.md)。研究 Renewal DAG 的动作是 STOP、WAIT、READ、REPAIR、SUBMIT0、SUBMIT1。Q147 是三条 49 维 continuation 读出：WAIT、READ、REPAIR。保护的 B49 是 belief 读出。它们不等同于真实金融 Call/Put 订单。

### 4.1 状态表示

在五个父模型、160 个既定世界、72,374 个状态中，以完整 H49、终止分数和合法动作构成相同上下文的分组，以 417 字节的完整决策键发现 9,731 个重复组、20,276 条重复状态；每组的完整 oracle 最优动作集合之交均非空。这里不是声称每个集合完全相同，也不是只比较一个任意选出的 argmax。

这只排除了所查有限集合内的一类精确碰撞。它不证明状态对所有未来情况充分，不证明线性读出可以实现 oracle，也不证明在当前范数预算内可实现。

[最新33质量分量的源码核对](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/14bd60f861108cc5a00feea3b7690bfd06883754/qualification/wsp_renewal_mass_observability_20261201)澄清了状态表示的实际含义：它包含31个内部状态及2个不应期状态，是checkpoint自身CTMC在合法历史下的后验。对当前截止时刻任务，bank[7]即零基输入83，已经提供该模型所计算的deadline正侧概率；既有structural="P"路线也已经使用它，不能当成新发现的算子。bank完整33维mask求和与只对正侧子集求和在实数上等价，但F64顺序不必逐词相同。

这个后验不是外部真实过程的已知真值。原始85维输入里存在某概率，也不代表固定48个tanh加bias后的H49可由受限B49线性读出准确复现。当前deadline后验、曾经命中事件的记忆、表示可观测性、受限权重的可实现性及真实收益，因而必须分别验证。

### 4.2 解析算子、First-Passage/Reset 与双通道

[PR 4840 的原件诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/README.md)使用当前同一组五个 Renewal checkpoint。原任务是截止时刻的 endpoint 正负事件；五个父件各64个TRAIN初态，合计320个schedule，乘9种比较共2880个endpoint/strict-first-hit值均不同。不能写成每个父件各320个初态。horizon=6、阈值0时，平均 endpoint 为 0.495064646，first-hit 为 0.888023654。差值来自事件定义，不能称为解析算子算错。

有限格点在阈值处存在质量，strict 大于与 strict 小于的概率之和不必为1。原诊断在阈值0测得相等质量约 0.04102377；两类外边界的首次命中概率加上尚未命中的 survival 才构成完整分解。累计进入次数也不能当概率。

原生成元已经包含边界到内部的内生 reset。320 个失败 READ 状态的同 tick WAIT/REPAIR 比较中，latent mass 与 endpoint bank 逐字相同，变化来自 sensor broken/charges、费用特征、后续 Q/Belief 与 READ 合法性。REPAIR 是传感器恢复；它不等于显式重置潜在过程。

原文已经提出联合事件历史 filter。下面是本轮的形式化复核，未执行新模型或改动任务。设有限保守生成元为 \(Q\)，事件集合为 \(A\)，\(U=S\setminus A\)，采用行概率约定：
$$
\mathcal Q=
\begin{bmatrix}Q_{UU}&R\\0&Q\end{bmatrix},
\qquad R_{u,s}=Q_{u,s}\mathbf1_{\{s\in A\}}.
$$
两层分别表示“未命中且当前在 U”和“曾命中且当前在 S”。\(Q_{UU}\) 保留原对角，不能将幸存质量单独归一；第二层继续执行原 reset。若观测在给定当前物理/传感器状态后与事件标志条件独立，则同一似然同时乘到两层，最后共同归一。

缺少历史的限制可以精确证明。对 \(Q=[[-1,1],[1,-1]]\)、\(X_0=0\)、事件 \(A=\{1\}\)，在 \(s=\log2,t=2\log2\) 观测过程。历史 \((X_s,X_t)=(0,0)\) 与 \((1,0)\) 的当前 filter 都是 \(\delta_0\)，但曾命中过1的后验分别为 \(9/25\) 与1。因此仅用当前物理边缘分布的无记忆函数不能同时恢复这两个答案。这个反例没有模拟；它不证明原 H49 完全没有历史信息，也不推翻前面的有限语料无别名审计。

若目标是互斥下/上边界中“首先命中哪一个”，需要 none/lower-first/upper-first 三块，保留 survival；若目标是两个“是否曾命中”指标，则需要四种 bitmask 或等价状态。累计命中标志不会被 sensor REPAIR 清除，但其条件后验可以在新观测后下降。已吸收事件、仅预测从现在起的未来首达、或状态已显式携带事件标志时，上述缺失论点不适用。

历史 PR6744、6958、7067 有实际 Call/first-hit/value-risk/feedback 训练消融，整体没有得到相应优势；PR6750 有 reset 引用别名的代码修复。这些不能当成当前模型的权重修复。当前 ScaleNet 两父全部17个 learned tensor 不同，full 与 noprice 也不能作为保持其余权重不变的单通道因果消融。

因此，固定解析语义的 Q147 编辑、改变状态/推断算法、改变事件目标、改变模型执行顺序，必须分别声明。原生双终止分数的 exp/terminal 路线现已在保留的原2157行 raw4 上完成逐位验收，见第7节；它不是金融 Call/Put 能力证明，也未据此改变原事件任务。

### 4.3 Belief

既有四臂、160 世界结果使用原图 posterior 构造反事实；它们还不是已编译并通过范数门的 B49 权重候选。结果如下：

| 条件 | 平均 NDU |
|---|---:|
| KEEP | 0.237746652729 |
| 仅 SIGN | 0.23831318 |
| 仅 CONFIDENCE | 0.23735754 |
| FULL | 0.23831430 |

仅 SIGN 未观察到伤害且占用分布未改变；CONFIDENCE 有 24 个世界变差，FULL 有 21 个变差，最坏变化约 -0.0635055。个别条件奖励增加但成本增加更多。概率误差下降不足以保证决策收益。

### 4.4 Continuation Q 和目标失配

在原 160 世界比较中，KEEP 平均 NDU 为 0.237746652729；RAW_DIRECT 为 0.182496600008，RAW_GD128 为 0.169898752046。直接解的代理损失和 KKT 诊断更好，却仍造成 92 个世界受损，最坏下降约 0.537668。

因此，Agent 需要直接验证改变后的策略占用、信息获取成本和终止收益。直接求解代理二次问题不能自动优化真实 NDU。

对于固定真实转移和奖励的有限 DAG，可写成
$$
V^{\pi'}(s_0)-V^\pi(s_0)
=\sum_s d^{\pi'}(s)
\left[r(s,\pi'(s))+\sum_{s'}P(s'\mid s,\pi'(s))V^\pi(s')-V^\pi(s)\right].
$$
这个恒等式展示了新策略的状态访问权重为什么重要；它不把一个学习得到的错误世界模型变成真实环境，也不直接给出金融收益证明。

## 5. 能够提前停止无效搜索的三类证书

### 5.1 四条编辑方向的完整最优性

[PR 7697](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7697)覆盖四条固定方向上全部有限 binary64 alpha∈[0,1]。最终保留 16 个已排除的父区间，完整细分其余区间的 2579 个事件单元。共同 alpha 必须在所有状态和世界中一致。

已有 RAW_DIRECT alpha=1/8 的值与完整上界精确相等：
$$
L=U=\frac{1063719923726071029}{4611686018427387904}
=0.23065749044398426.
$$

| 固定方向 | 完整方向上界 |
|---|---:|
| RAW_DIRECT | 0.23065749044398426 |
| RAW_GD128 | 0.22761240570977523 |
| ALIGNED_DIRECT | 0.2304716195489892 |
| ALIGNED_GD128 | 0.22440267868036937 |

直接编辑见证比其他三条方向的所有允许 alpha 都好。它在原 32 个世界中 8 个改善、24 个相同、0 个受损。六个独立最优平台区间已经保留，未跨越含糊间隙合并，也未据此再选择新 alpha。

这是四条方向与原世界的条件全局证明，不是全部 147 维权重空间、独立新世界或金融利润的全局最优性。原 literal49 读出与有序浮点 DP 的数值前提仍然明确。

事件阶段只重算 8747 个受影响节点，原始头/隐藏前向和完整 DP 重跑均为零。该阶段科学 CPU 3.417752 秒，完整独立读回 3.284782441 秒。全部非重叠界限收紧科学进程合计 343.543441 秒；资格测试、读回和原候选构建另计。

### 5.2 指定策略单元的半径夹界

这里的657行约束属于原32世界的一个指定正概率支撑策略单元：251个支撑节点中，200个节点有可变Q比较，51个节点只有已固定终止比较；原48条正对偶乘子覆盖45个节点，不是全部支撑。固定B、隐藏表示、合法动作和数值契约时，以 Aδ≥b 表示该指定单元的外松弛约束。任意 λ≥0 满足
$$
\frac12\|\delta\|^2
\ge \lambda^\top b-\frac12\|A^\top\lambda\|^2.
$$
这是配方平方得到的弱对偶界，不要求 λ 已经最优。

原 657 行、147 维系统的精确值为 L≈0.2949534994030081；原 R²/2≈0.22549397181824551。故必要半径至少约为原半径的 1.143692592902710 倍。已严格检查原统一数值包络在 1.14R 上的适用域，所以扩大 14% 仍然不够。

该下界本身未证明更大半径必然可行。真实代表点必须是 $q^{\sharp}=\operatorname{RN64}(q_0+p)$，对应约束位移 $d^{\sharp}=q^{\sharp}-q_0$，不能把优化器保存的 $p$ 直接当成实际写入位移。

[PR7725](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7725)已经完成这次原件精确验收：原 $p$ 和代表位移 $d^{\sharp}$ 都有26条负 INNER slack，最小值分别约为 $-1.1012302970\times10^{-14}$ 和 $-1.1019966684\times10^{-14}$。两者都在原 $R_0$ L2球外、在 $B_0$ L2球及原误差包络的 $B_0$ 坐标盒内。这是特定保存点没有通过充分约束的结论，不是整个更大域不可行的证明。所有1314个精确 slack 均保留；没有重跑旧 QP。完整 owner 外部成本为0.843312 CPU秒、0.888433342墙钟秒。

[PR7732](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7732)进一步解析原对偶见证的48条正乘子约束。$g=A^\top\lambda$ 在三条49维通道中的平方范数份额为 WAIT 41.1652639759%、READ 39.1641055614%、REPAIR 19.6706304627%，各通道49个坐标均非零。48行覆盖45个原决策，其中 WAIT>READ 14行、READ>WAIT 11行、WAIT>REPAIR 1行，其余22行是终止与 continuation 的比较，STOP为0。它定位了这个对偶见证的约束冲突分布；不是单个权重的因果重要性，也未假定旧乘子最优。该次归因完整外部 CPU 0.200455秒，无新求解器、模型或DP。

在独立样本结果揭晓前，另已冻结一条新的精确修复方法，见 [PR7749](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7749)。保持上述48行支持集 $S$、旧点 $p$ 和固定 $\tau=2^{-52}$，令
$$
e_j=2^{-53}(|q_{0j}|+B_0)+2^{-1075},\quad
\omega_i=\sum_j|A_{ij}|e_j,\quad
c_i=b_i^{\rm inner}+\omega_i+\tau\sum_j|A_{ij}|.
$$
求解精确有理系统
$$
G=A_SA_S^\top,\quad Gy=c_S-A_Sp,\quad
\delta=p+A_S^\top y.
$$
若相容，该式给出满足这48条等式、距离旧点最近的唯一修正，并保留旧点的零空间部分。固定行消元顺序，不搜索新支持集、余量或半径。最后直接舍入 $q^{\sharp}=\operatorname{RN64}(q_0+\delta)$，检查全部657条实际代表位移约束和原坐标域；不是先把 $\delta$ 舍入后再相加。奇异不相容时保留左零空间见证，只有满足额外非负条件的见证才可解释成相应系统的 Farkas 证书。

四项公共控制首次通过后，[PR7754的唯一原件投影](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7754)已经完成：精确秩为48，raw与实际代表位移的全部657条INNER约束均无负slack，代表位移的最小slack约为1.0628909041408177×10⁻¹⁴，平方范数约0.589907282925877，最大坐标绝对值约0.18966065405175986。B0坐标盒和B0的L2球通过，原R0的L2球仍不通过；原预算没有被提高。投影这一步只保存新147字，完整checkpoint与实际策略验收另行执行，结果见下文。完整外部CPU为21.228528秒、墙钟21.325911352秒，1,179,472次精确算术原语，最大保留整数13,316 bit；零模型、DP或新数值QP调用。全部657行与147个代表字已保存并独立完整读回。

这一结果修复了保存点的有限约束可行性，不能推翻原半径下界，也不能替代独立世界验证。方法支持集、余量和半径均来自揭晓前冻结；没有根据失败的独立样本重新选取。时间线必须区分方法和完整候选：方法Git冻结于01:01:06 UTC，6592统计于01:05:42启动；投影于01:43:04启动，新147字约在01:43:25保存。因此不能把这个候选称为在6592揭晓前已经冻结的完整权重，更不能用那批已看结果冒充该新候选的独立验收。

[PR7761](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7761)随后只绑定两个已完成证书的原始完整身份，复核保存的标量与四个定向平方根区间，没有重新形成矩阵、计算Aᵀλ、投影、余量或模型。指定策略单元的最小可表示修改半径被夹在下列区间之间：

| 量 | 精确有理包围区间 |
|---|---|
| 旧对偶给出的必要半径 | [0.768054033780186676, 0.768054033780186677] |
| 新代表字见证半径 | [0.768054218741018971, 0.768054218741018972] |
| 必要半径／原R0 | [1.143692592902710056, 1.143692592902710057] |
| 见证半径／原R0 | [1.143692868323871290, 1.143692868323871291] |

上下证书的绝对半径宽度不超过0.000000184960832296。半径宽度不是两个参数向量之间的距离，也不是收益增量。共同坐标域内满足 K_inner,F64 ⊆ K_selected,F64 ⊆ K_outer,real；内外约束不等价。原R0门仍然失败。新增标量研究完整外部CPU0.14111秒、墙钟0.156107609秒。

若实际读出在指定策略的全部正概率支撑上相同，有限DAG归纳可推出原32个初始值相同；不要求所有不可达状态最优。原系统记录各支撑节点的exact fixed-B最优动作唯一。只有额外接受原完整唯一性与合法动作证据时，才能用首个正占用分歧及严格Bellman损失，将该单元的必要性推广到所有同初始最优策略；半径夹界的主结论仍只写指定单元。

[PR7774](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7774)随后完成新147字的实际绑定：分别在32个原world shape上检查KEEP的完整六分数字一致，然后将新字写入独立B0研究checkpoint，读回全部196字并保护B49及非头字段。实际候选在全部251个正支撑状态上选中保存目标动作；32/32个精确初始值等于旧fixed-B目标。完整64次头读出覆盖28826行，64次精确策略DP和32次占用核算均计费；没有新H前向、最优策略DP、求解器或候选。唯一调用外部CPU1.671959秒、墙钟1.690670055秒；独立137成员读回另计0.124980291CPU秒，无DP或前向重算。

| 原32世界的策略 | 平均NDU | 编辑范围与结论 |
|---|---:|---|
| KEEP | 0.224402678680369 | 旧保存浮点展示值 |
| 旧四方向最优见证 | 0.230657490443984 | 原R0内，四条固定方向的完整最优 |
| 新固定48投影、实际完整checkpoint | 0.30209100870459216 | 新保存的32个exact初值之精确均值展示；B0盒及L2内，原R0外 |

这里还能得到一个范围严格的全局目标推论。固定H、B49、合法mask和读出规则后，任意Q147头如果选择终止动作，只可能选择同一个最低索引终止分数赢家。原exact fixed-B目标正是在“全部合法continuation＋这个固定终止赢家”的动作集合上求Bellman最大值。非负权有限DAG逆归纳因此给出每个允许头、每个原世界的共同上界；同一个实际候选同时达到全部32个上界，故在明确的B0坐标盒家族及B0 L2子家族中，原32世界的精确平均NDU最大值已达。

该推论继承原目标计算和完整图的源契约前提，已独立逐源审查；它不是新增的全动作最优性证书，不要求不可达状态最优，也不证明最小修改范数。形式证明见同目录 [THEOREM_FIXED_B_B0.md](THEOREM_FIXED_B_B0.md)。旧执行件的全局权限标记保持不变。原R0仍拒绝该点，新世界质量必须另测。

原 45 节点 forbidden-action 损失及全部旧阈值缩放已做过去重，不再次执行。

### 5.3 Laya 最后一行不可翻转证书

[PR 7692](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7692)先给出固定 B 证明，再扩展到 A/B 同时变化。后者显式限定
$$
2^{-16}\le |B|\le2^{16},\qquad \|A\|_2\le2^{32},
$$
固定更早层、已存 G 与共同 base(G)，保留原有效权重范数预算及新旧 F32 运算误差。

84 行、1008 个比较全部严格为正。原层预算下 RAW/COMPACT 的最小保守间隙约 0.00962491136/0.03510245887；只保留原全局预算的反事实下也仍为 0.00356718836/0.01408800201。

单次扩展计算完成且进程被回收，CPU 6.023749 秒、墙钟 6.040400966 秒，零新模型/头/梯度/求解器调用和零参数应用。随后执行环境不可用。恢复时原读回任务返回“写入读回源码失败”，确认没有执行独立读回；原临时结果目录未恢复。已返回的结果身份与聚合证据已持久保存，完整新增逐行包的可恢复性尚未闭合，不能将聚合返回当成独立完整读回。这不覆盖任意因素缩放、前层编辑、新输入或 ACT。

## 6. 最新方法的实际复现

### 6.1 WEBench 的无样本构造与固定消融

[PR 7694](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7694)复现 WEBench 的 stored-moment 编辑：五个原任务、六个固定消融臂；全部 30 个修订版候选在独立隐藏评估前封存。

A01–A04 均 0/5 通过，A05 和 A06 均 5/5；A05 在每个实例上误差都更小，因此额外输出缩放不是通过所必需。原 v1 五个拒绝结果保留。v2 构造 CPU 18.148685 秒，独立隐藏评估另计 0.497254 秒。

构造不读取输入样本、不调用神经反向传播，但确实运行了带解析 Jacobian 的 barrier/Gauss–Newton 数值优化。它是论文后方法复现，不是整个 WEBench 分数、全新盲测 GPT 能力或等预算神经训练胜利。

### 6.2 直接读电路、修改一个偏置的实际正例

[PR7641](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7641)使用作者公开 COOL-MC Transporter 策略网络，原模型1606个F32参数。先重放三个原性质得到1/0/1，并检查660个状态、628次网络及1884个层计算。没有重算作者报告的98.39%/98.4%训练精度。

随后在评价候选前固定一次编辑：第二隐藏层第26单元偏置从−2改为−1，其他1605个参数不变。该单元原激活前值可写为
$$
z=\mathbf1_{x=1}-\mathbf1_{y\ge2}-\mathbf1_{fuel\ge8}-passenger-1\le0.
$$
偏置增加1后，ReLU精确成为 $\mathbf1_{x=1,y\le1,fuel\le7,passenger=0}$；其唯一非零输出权重给 NORTH 增加10。16个关键状态中，NORTH与WEST分数同为10，原最低索引规则选择NORTH。

实际候选评价覆盖252状态、236次网络、708次仿射层计算，使目标精确PCTL可达性从0变为1；完整1606字参数的逆变换逐字恢复。只有一个评价候选，零神经梯度，完整外部 CPU 0.148617秒、墙钟0.165817322秒。沿这个单偏置方向，增量1是该构造的最小值。此前置单元恒死说明固定上游时，其入边的普通 ReLU 梯度不能直接激活它；这不证明任意全网训练都不可能修复。

这是结构明确的小型策略电路上的实际直接修复，尚非Hepta收益、盲测GPT成功率、全部论文复现或等预算训练优胜。AI阅读、推导和编程成本未测量，不能记成0。

## 7. HeptaRuntime 原生链的实际状态

### 已实际通过的受限闭环

[Runtime PR 251](https://github.com/TrillionniumFoundation/hepta-runtime/pull/251)注册固定源的 prepare、roundtrip 和 reconcile。内部从受控源胶囊生成图、隐藏状态、约束、候选和证书；闭合请求格式拒绝调用者提交权重、H、A/b 或自签证书。完整原 gzip 的逆变换在候选发布前保留。

一个真实源、一个 GEN 世界的 25 个固定检查全部通过：306 状态、318 条正边、37 行单元、一次求解、147 个 Q 字改变，B49 与全部非头状态保持。相同原生数值配置的初始值从 0.170872786671639 到 0.2790407908855565。

候选完整 gzip 被解码验收，原 gzip 逐字恢复。删去源后两次恢复在原先仍存活的 owner 下完成；关闭并回收该 owner 后，其他 owner 恢复被拒绝。这未执行新 cold-SIGKILL 或跨 owner 转移，旧 NumPy 严格0/5是该配置的原结果，不会因下述新配置通过而被改写。

### 新增的可审查原生组件

| 组件 | 证据 | 当前边界 |
|---|---|---|
| 共同 alpha 事件分段 | [PR 253](https://github.com/TrillionniumFoundation/hepta-runtime/pull/253)，4 项新控制通过 | 必要动作窗口的完整分段；不直接认证源或可实现性 |
| bounded NumPy/SVML exp 数值实现 | [PR255](https://github.com/TrillionniumFoundation/hepta-runtime/pull/255)，4项新控制通过 | 明确数值域[-700,700]；原2157行调用现已完成，见PR260 |
| raw4→19-word terminal薄层 | [PR256](https://github.com/TrillionniumFoundation/hepta-runtime/pull/256)，2项新控制通过 | 完整六分数与符号零；不自动扩展到原图生成资格 |
| 保留输入的原生比较接口及实际调用 | [PR259](https://github.com/TrillionniumFoundation/hepta-runtime/pull/259)、[PR260](https://github.com/TrillionniumFoundation/hepta-runtime/pull/260) | 原2157行×19字全部一致，五组六分数哈希5/5一致 |
| 增量有序NDU核及实际接入 | [PR257](https://github.com/TrillionniumFoundation/hepta-runtime/pull/257)、[PR261](https://github.com/TrillionniumFoundation/hepta-runtime/pull/261) | 原2579事件的82528个初始值字、5195个变化字全部相同 |

### 原2157行数值问题的分层闭合

PR260复用原FMA研究保留的raw4，先核对五个旧 NumPy 基准向量，再进行一次原生调用。全部40,983个19字中间结果和五组完整六分数哈希通过，0次新隐藏/头前向、图生成、DP或权重更改。完整外部 CPU 0.636095秒、墙钟0.639723462秒；原生0.002613秒属于其内部成本，不能相加。旧实现的74处终止值差异及原0/5均保留。

这一层闭合了给定原raw4后的数值缺口。随后组合v2保持原85项特征和49项归约顺序，绑定12份数学源码，增加实际raw4观察字。新配置的4项数值控制与1项受影响的旧逆变换回归均已通过；测试ELF的成功不当成root MCP可执行文件或实际事务。

[完整五图实际证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/9f1cbcf6ec05ea13541054952a0a39bd8dc74b3e/qualification/renewal_combined_v2_graph_20261201/evidence/actual_20261201)也已完成唯一调用及独立读回：五个原checkpoint实际生成2157个完整状态，105693个H49字、8628个raw4字、12942个六分数字和6471个终止效用字全部逐位相同；合法mask、最低索引argmax及2305条有序正边也全部相同。真实执行5次图生成、2157行隐藏/头读出、103536次tanh；没有Python隐藏/头重算、DP、优化器或权重应用。

完整外部CPU1.096305秒、墙钟1.112843394秒；原生0.14664CPU秒是内含成本。独立读回另外0.406525CPU秒，核对原actual32成员、FMA38成员和PR260的155成员，以及全部12帧；不重算原数学。旧数值配置0/5、旧74处差异及未知调用仍保留。该结果关闭新v2在这五张原图上的数值一致性问题。

### 组合v2的完整注册编辑与回滚事务

在上述五图资格之外，单独构建了完整 root MCP 可执行文件，并核对完整源码归档的6182个文件与冻结Git tree。实际使用的release ELF为29189264字节、SHA256 `4d51ff7a1361b8dac765ff83e9488e36871aa0a8d3bdff716102b8ded086dfb8`；此前的测试ELF没有被当成这个可执行文件。

[新v2实际事务证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/9ec7bded050e9b75892e2a1ab5caa9e110ec2564/qualification/renewal_registered_v2_actual_20261201/evidence/actual_20261201)已完成一次唯一注册调用，31/31检查通过。它从原fit53/world48重新生成一个完整306状态、318正边的图，产生37条约束、调用一次求解器并修改147个Q字。实际生成图的完整身份等于先前独立资格中的该图；没有调用者提供的候选或证明。

完整196字、受保护B49、非头字段、原半径球和整个gzip逆变换均通过。初始值从0.170872786671639达到该固定B图的上界0.2790407908855565。源删除后的两次reconcile都在原仍存活的owner下进行；随后先关闭并回收原owner，再确认不同owner被拒绝。该结果不包含冷崩溃后的跨会话恢复，也不是新世界质量结果。

完整外部CPU0.937386秒、墙钟1.010393124秒；原生0.082842379CPU秒属于其内部。独立原件读回另计0.133998CPU秒，核对65个ZIP成员（64份payload及manifest）、全字节逆变换和真实恢复回复，零新增模型、DP或求解器。root构建的676.406018CPU秒包含在构建命令合计689.111214CPU秒中，另有驱动0.864873CPU秒；上传和最终清理尾费未知。不能把事务本身不到一秒写成整个实现和构建只花不到一秒。

### 原2579事件的增量核实际接入

PR261保持PR257核不变，认证原三份归档后，直接使用原32个世界的图、父动作掩码、父值和固定四条事件序列。唯一原件调用通过全部2579个事件单元，比较82,528个初始值字及5195个变化字；4110个掩码变更、2700次局部apply只重算8747个受影响节点。没有重新计算隐藏表示、读出、完整基准DP或候选分段。

完整外部 CPU 0.249183秒、墙钟0.249953455秒；原生墙钟0.108230586秒是内含部分。随后独立读回只应用旧记录中的字节替换，四条方向的完整最终值哈希和逐方向工作计数全同，零DP算术。代码及公开聚合证据固定在提交 `15336f302054d06a78f2e636baacc6a8c047a97c`。

该结果支持原生编辑搜索复用既有值和依赖关系，以较少的增量计算验证候选影响。它没有创造模型源注册权限，也不能证明新候选在独立世界上质量更好。

## 8. 独立样本已揭晓的失败与未闭合项

### 8.1 原8192计划与已保存6592前缀不是同一个结论

[PR7695](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7695)原计划是4096 IID+4096 OOD、四臂、128×64批。已完整找到并认证的连续批次为000–102，共6592个世界：4096 IID和2496 OOD。103–127批的唯一后续调用终态仍未知；没有重新启动替代调用，也没有将这个前缀写成原8192计划完成。

在打开任何质量统计前，[PR7734](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7734)固定了独立的时间一致前缀补充分析。完整核对抽样表、103个原批包、外内层CRC/SHA、owner、源、四臂身份与成对差值字，并继承旧完整前向和DP读回；没有重跑这些科学运算。统计只调用一次，实际结果见 [PR7743](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7743)，证据提交 `05a07418644c63d603c664ee72d2453e5b8f802e`。

### 8.2 四臂均值与尾部结果

EDIT是此前原32世界中选定并证明为四方向最优的 RAW_DIRECT、alpha=1/8；没有使用这批新结果重新选alpha。

| 独立样本 | KEEP | EDIT | GD128完整步长 | GD128、alpha=1/8 |
|---|---:|---:|---:|---:|
| IID，4096世界 | 0.210528693552 | 0.210251961966 | 0.191523138088 | 0.210033741192 |
| OOD，2496世界 | 0.114535833108 | 0.114014420277 | 0.108774960031 | 0.113363819581 |

| 已固定的成对比较 | 平均差 | 差值低于−0.05的世界数 | 最坏差值 |
|---|---:|---:|---:|
| IID EDIT−KEEP | −0.000276731586 | 370/4096 | −0.591757260908 |
| IID EDIT−GD128(1/8) | +0.000218220774 | 193/4096 | −0.527782067826 |
| OOD EDIT−KEEP | −0.000521412831 | 62/2496 | −0.550039745226 |
| OOD EDIT−GD128(1/8) | +0.000650600696 | 39/2496 | −0.451347704735 |

八项统计门通过数为0/8；四项“没有世界下降超过0.05”的经验门通过数为0/4。直接编辑相对KEEP的样本平均差均为负，不能获得替换原模型的资格。它相对两个GD对照的均值较高只是已声明的描述结果，不能替代KEEP比较，也不是另选出来的显著性检验。

未拒绝改善检验的原假设，不等于证明总体均值必为负；尾部门不通过，也不能逆推一个未经检验的总体概率结论。这里报告的是明确的经验伤害及未获得预先规定的改善证据。

### 8.3 统计保证的具体前提

固定均值过程使用 $\mu=\mathrm{F64}(10^{-8})$，在条件均值原假设 $E[D_i\mid\mathcal F_{i-1}]\le\mu$、$|D_i|\le B$ 下，
$$
E_n=\sum_{\rho}w_\rho\prod_{i=1}^n
\left(1+\rho\frac{D_i-\mu}{B+\mu}\right).
$$
其中 $\rho=(1,1/2,1/4,1/8)$、$w=(1/2,1/4,1/8,1/8)$；IID/OOD的固定界分别为1263/500和3051/1000。每个乘数非负，且在该原假设下条件期望至多1。

尾部过程令 $Z_i=\mathbf1\{D_i<\mathrm{F64}(-0.05)\}$、$p_0=1/100$，在 $E[Z_i\mid\mathcal F_{i-1}]\ge p_0$ 下使用
$$
M_n=\sum_rw_r\prod_{i=1}^n
r^{Z_i}\left(\frac{1-rp_0}{1-p_0}\right)^{1-Z_i},
\qquad r=(0,1/4,1/2,3/4).
$$
固定权重同上。每项仅在严格超过160时拒绝原假设，八项并集错误界至多1/20。时间一致性来自固定非负超鞅及Ville不等式；它不允许看过结果后选择新的过程。可参照[有界均值投注方法](https://arxiv.org/abs/2010.09686)和[置信序列](https://arxiv.org/abs/1810.08240)。这里的具体均值/尾部过程为独立推导与精确整数实现，并非声称完整重放作者实现。

数值验收不能证明抽样前提本身。原抽样、条件有界性与条件均值/尾部前提仍需成立；若碰撞导致提前中止，该风险按原抽样设计的无条件范围处理，不能事后条件化删样本再声称同一保证。

统计单次完整外部 CPU 0.445571秒、墙钟0.480904997秒；body与owner计时内含其中。原103批科学 CPU 2055.180081秒、旧独立读回516.989389秒分别保留。新归档传输子进程16.974617 CPU秒、收集28.668745 CPU秒是新增取证成本，不能把整个研究写成“只花0.45秒”。没有为该统计新增模型前向、DP、训练或候选。

### 8.4 两个最坏案例：从收益下降定位到动作和权重读出

[PR7766](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7766)在既有6592前缀已经揭晓后，按固定规则选择 IID 和 OOD 中各一个 EDIT−KEEP 最小的世界。两例分别包含431和549个原状态。它们是用于解释失败的事后诊断，不是新独立检验，也没有根据诊断改权重或重新选候选。原始四臂、完整隐藏表示、图、前向结果、价值与占用均来自已封存原包。

| 诊断量 | IID 最坏例 | OOD 最坏例 |
|---|---:|---:|
| KEEP NDU | 0.541607925103 | 0.286071269295 |
| EDIT NDU | −0.050149335806 | −0.263968475931 |
| EDIT−KEEP | −0.591757260908 | −0.550039745226 |
| 正占用动作翻转 | 1次 WAIT→READ，tick 3 | 1次 WAIT→READ，tick 0 |
| 正的动作贡献 | 0 | 0 |
| KEEP→EDIT 期望终止奖励 | 0.627857925103→0.126100664194 | 0.630471269295→0.062831524069 |
| KEEP→EDIT 期望费用 | 0.08625→0.17625 | 0.34440→0.32680 |

两例的受保护 B49、全部终止分数和 H 都未改变。OOD 的费用反而下降，不能把其大幅收益损失仅解释为读取费用增加。真正的变化是 continuation 选择改变了随后访问的状态和终止结果。

为避免把保存的浮点价值误当成精确 Bellman 解，本研究使用包含显式残差的恒等式。令保存值为 $v_K,v_E$、保存占用为 $d$，$q_\pi(v)$ 是用原图权重与费用形成的局部动作价值，定义
$$
e_K=q_K(v_K)-v_K,\quad e_E=q_E(v_E)-v_E,\quad
c=q_E(v_K)-q_K(v_K),\quad x=v_E-v_K,\quad
f=d-e_{s_0}-P_E^\top d.
$$
则保存的成对差 $D$ 满足
$$
D=\sum_s d_s c_s+\sum_s d_s(e_K-e_E)_s
-\sum_s f_s x_s+(D-x_{s_0}).
$$
所有项均直接从保存的二进制浮点字转成精确有理数；不重新运行递归 DP、不归一化原边权。两例恒等式的精确残差均为0；Bellman 修正分别约为 $-1.33\times10^{-16}$ 和 $-3.27\times10^{-17}$，流量修正均为0。这些量比实际损失小约十五个数量级，足以排除“数值尾差造成约0.55–0.59损失”的解释。

对每个有正占用的翻转，再将 READ−WAIT 读出变化分为49项
$$
\Delta m(s)=\sum_{j=1}^{49}
\bigl(\Delta q_{\mathrm{READ},j}-\Delta q_{\mathrm{WAIT},j}\bigr)h_j(s)
+\varepsilon_{\mathrm{readout}}(s).
$$
完整项和实际读出残差已经私下保存。两例中，绝对贡献最大的偏置项都在抑制 READ；翻转由其他隐藏坐标合力产生。按权重变化大小直接选择“坏权重”会选错方向。该分解说明哪些参数共同推动了观察到的翻转，但尚未通过单坐标干预证明某一个参数是可独立修复的原因。

新增实际工作包括980个状态的局部残差核算、98个坐标乘积、2940次局部动作收缩和3054个边乘积；没有新隐藏前向、全头前向、递归价值/占用DP、优化器或候选。唯一实际诊断外部 CPU 为0.414548秒、墙钟0.433250353秒；独立读回仅核保存项与恒等式，耗时另记。完整取证、传输和既有前向成本没有被归入“零成本”。证据提交为 `7b2fd705acbd0e3cd26a1ba0016c29ceae6e2b89`。

下一步有价值的约束是：对能够触发动作翻转的 margin 同时验证其 NDU 后果，并在新世界上验证。将两个最坏例加入训练约束可能修好这两个例子，却不能据此证明泛化，也不能把事后选例当成新的验收集。

### 8.5 仍不能写成完成的范围

| 未闭合项 | 已有证据与下一处边界 |
|---|---|
| 该候选的独立收益 | 前缀补充分析实际失败，不能采用；两个最坏例已完成动作与权重贡献诊断，但尚无经独立检验的修复；原8192未知后缀不是继续宣传改善的理由 |
| 原8192全家族终态 | 原103–127批唯一后续调用未恢复；保留未知身份，不替代重跑 |
| 更广编辑域及新候选泛化 | 657行、32实际初值和明确B0头家族的原图目标上界已闭合，原预算仍不通过；新候选尚需独立世界对比，不能扩大到任意表示、Belief或金融全局最优 |
| First-Passage/Reset与真实双通道修复 | Rust公开机制的40项精确策略检查已通过，证明丢失事件历史时读出编辑存在上限；尚无当前checkpoint同其余条件固定的因果修复收益 |
| 真正前瞻的Laya/交易收益 | 现有10条历史行不等于未来窗口；最新只读权重身份已确认，但没有前瞻收益资格 |
| joint A/B完整新增逐行包 | 原实际计算聚合及身份保存，但环境丢失后的完整新增包和独立读回尚未恢复 |
| 更强恢复生命周期 | 完整公开F32事务在新HTTP进程中的同凭据恢复及异凭据拒绝已实际通过；发布中途突然退出、实际Fixed-B冷恢复和live rollback仍未验收 |
| Agent电路理解与规划能力 | 小型公开电路有实际单偏置正例；未完成新的盲测发现、与确定性编译器及同预算随机搜索的全面比较 |

### 8.6 新五头研究：执行控制已实际通过，独立质量尚未揭晓

新研究固定 KEEP、旧 EDIT、GD128_FULL、GD128_EIGHTH 和新 FIXED48。前四头仍用原预算，新候选的 B0 家族单独标识；不能把更大的允许编辑域解释成同预算优越性。最初完整完成 128 IID＋128 OOD，之后按预先固定的均值与严重退化标准决定是否进入确认。已固定的完整解析图 guard 另行记账，它依赖图的可用性，不能充当静态网络的泛化结果。

[四项公开执行控制](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4eae4a4b436bafd9c809c4537c6859ef4c4c71cd/qualification/wsp_fixed48_fresh5_20261201/evidence/public_controls_r1)在唯一 run 46575095132、attempt 1 中全部通过：前置拒绝终止且不重放旧 claim；最初八批与后续平衡批次准入；guard 语义及尾部统计超时后保留已返回前缀；第五臂失败时保留真实写盘、fsync 和帧编码的完整前缀。该控制实际提交了 32 个制造世界、1376 个 checkpoint ACK，但模型、H、DP、solver 和科学随机源调用均为零。不能将制造数据的通过计为五头实验质量通过。

完整 525491 字节原 artifact 的 SHA-256 为 `e4fb23adcbd845bc28b8430d1ff1485ac7d92f3e1395ce61b6128be4f595a97d`。独立只读 run 46576479925 检查了全部347成员，随后独立 V8 解压、CRC32 与 SHA256 逐一相同。原子写盘控制的 suite CPU 为0.936302025秒，完整 waited child 为1.22788秒，外层观察者另为0.092671492秒；层级内耗时不重复累加。独立读回0.068059025 CPU秒与0.941767993墙钟秒单列。原私有Dataset v1及六整件输入传递现已完成，见8.16；新真实五头研究仍为零科学执行、零新entropy，云数值profile及旧KEEP/FIXED48输出一致性核验继续作为前置条件。

### 8.7 Rust 事件记忆：精确机制边界已经执行

[独立完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ac1b753ac684f000e21888a6d8df5f5aaf17204f/qualification/wsp_first_hit_memory_rust_20261201/evidence/independent_archive_readback_20261201)来自唯一 run 46574504731、attempt 1。它用 checked-i128 有理数实现双状态 CTMC 的事件联合过滤与线性读出，并用独立普通路径原子枚举核对全部40个有限策略期望。目标是“预测正确奖励+1、错误−1，再扣READ费用”，不是准确率或金融收益。

| 观测成本 | 终点读出 | 只对已压缩表示改读出 | 保留事件历史的联合读出 |
|---|---|---|---|
| 1/8 | SKIP，7/16 | SKIP，1/2 | READ，19/32 |
| 1/4 | SKIP，7/16 | SKIP，1/2 | SKIP，1/2 |

未扣观测费用的完整历史最优价值为23/32；任何只依赖当前状态的策略均不超过1/2，严格信息缺口为7/32。该结论覆盖对同一个已压缩表示的任意读出权重、梯度训练和随机化策略。它并不证明现有85维输入或H49已经发生这种压缩；此前实际H49别名检查也没有找到“相同表示却必须选不兼容最优动作”的例子。相应工程决策是先核验信息是否存在，再决定改读出权重还是改状态 schema。

公开控制还区分三类操作：物理状态 reset 保留“本轮曾触达”事件位；新 episode 重新初始化事件；瞬时传感器修复不抹除事件记忆。本例瞬时传感器操作并不等同于原 Hepta 会推进时间的完整 REPAIR 动作。原Python/SciPy机制计划仍未执行，不能将这次Rust执行归到它名下。

科学体 CPU 0.002241秒、墙钟0.004446962秒；编译0.919464 CPU秒、32.743055149墙钟秒；整条外部 waited 链1.330283966 CPU秒、33.212007411墙钟秒，彼此是包含关系。原模型读取、梯度、随机采样均为零。原 artifact 1225004字节，SHA-256 `64dde605c4871e0c1105df74983cd178cbb4d2322873402eadd3ea64bbfac100`；独立读回全部6个外层和24个内层成员、编译源码与日志原字节一致，读回CPU0.070535646秒。最终写出尾部及平台 checkout/upload CPU 未测，不补造总成本。[原始ZIP的19块完整保留](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fdb9465705c350a9b8116acf426f3d7f5bfa6427/qualification/wsp_first_hit_memory_rust_20261201/evidence/public_artifact_original_20261201)已完成逐块Git读回和合并全字节SHA核对，无需重启原科学执行。

### 8.8 完整事务的公开 HTTP 冷恢复已通过

[原release ELF的实际冷恢复结果](https://github.com/TrillionniumFoundation/hepta-runtime/tree/7841cc321d77a35d45bb3d05986b5d815a474685/qualification/renewal_authenticated_cold_recovery_20261201/evidence/actual_20261201)在唯一 run 46573925223 中通过10项生命周期门槛。240字节公开F32模型只把一个权重1改为2，完整候选与逆变换逐字节核对；完成事务后终止并回收原服务器，删除原样例源文件，保留session快照。新进程使用原测试凭据恢复同一已完成journal两次，身份与逆变换稳定；另一个测试凭据被精确拒绝，全部保留字节未变。三个服务器均退出并确认回收。

该实验复用 SHA-256 为 `4d51ff7a1361b8dac765ff83e9488e36871aa0a8d3bdff716102b8ded086dfb8` 的原release ELF，未重编译。控制器自身CPU0.527242221秒，其完整waited外部过程CPU0.568415秒，两者互斥；其他owner/server数值嵌套在其中。完整60384字节artifact及全部18个外层、112个内层成员已经独立读回。独立reader CPU0.111964431秒；封包、上传和最终清理尾部未测。

这里证明的是**完整事务之后、保留快照条件下的新进程恢复**。SIGTERM发生在事务完成之后，逆变换此前已经存在。发布中途突然退出、实际Fixed-B冷恢复、实时交易回滚与真实用户身份均未获得这次实验资格。下一源码接点固定在inverse reserve和candidate rename/root fsync之后、outcome之前；新增research feature的binary身份必须另行核验，不能倒推成原release已有保证。

### 8.9 当前模型宿主机、源数据与云路径

12月1日04:33–04:34 UTC的[只读源状态摘要](CURRENT_SOURCE_OBSERVATION.safe.json)显示运行训练0、准入0，控制状态为HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE。可用内存2105765888字节，低于8589934592字节准入线；该观测没有证明是哪一个进程导致内存压力。当前feed段208条失败、0条QUOTE，失败码均为SOCKET_CONNECT_FAILED；源窗口0可用、24不可用，最后已记录权威quote约26.98天前。44个完成的训练记录尚无forward trial，已有历史评价拒绝也不是本次WSP质量结果。

同一只读采样中，execution服务以退出码6反复启动，报告IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID；gateway报告TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT和connect failed。公开源中的这个execution错误覆盖不止一种拒绝分支，当前没有定位到具体哪个OMS/baseline事件触发，也未证明该源提交等于当前部署binary。因此只能确定数据与执行启动受阻，不能据此认定权重导致收益问题。未改变服务、风险保持状态或broker指令。04:34审计没有重新计算checkpoint哈希，原权重身份仍以此前完整哈希核验为准。

主执行环境失联及随后V8替换均保留为平台事实；已持久Git原件无需重算。Colab此前正式检查为AUTH_KEYRING_LOCKED。Kaggle原437请求的完整本地账本仍为UNKNOWN/MAY_HAVE_BEEN_SENT，没有原version/session，其正式核对调用也尚无权威终态。另两个已有配置账户在04:01的正式token introspection均返回auth ready，但这只说明认证可用，不保证分配、CPU额度或新实验已启动。详见[云核对摘要](CLOUD_RECONCILIATION.safe.json)。新的私有Dataset与云数值资格在独立身份下推进；原未知调用不重发。

### 8.10 当前配置所指训练状态：09:56–09:57 UTC 的完整刷新

沿此前systemd ExecStart明确选出的wrapper与原配置路径，重新完整读取两个配置及control/evaluation/source-health三件状态。两份配置SHA均与06:09选择时相同；另一次typed service状态确认user scope的trainer仍active/running。这里没有重新读取当前ExecStart，也没有把配置文本当作运行进程binary的证明。[只读摘要](CURRENT_TRAINING_OBSERVATION.safe.json)保留各文件独立大小、SHA256和版本；五件文件是非原子快照。

| 当前观测 | 已核实结果 |
|---|---|
| trainer服务与训练任务 | 服务active/running；训练RUNNING=0、ADMITTED=0，未取得worker lease |
| 历史任务 | COMPLETED=114、FAILED=2；完成任务不代表114次累积更新；44个完成候选没有forward trial |
| 当前训练阻断 | HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE；资源检查报告HOST_FULL_MEMORY_PSI_PRESSURE |
| 内存与压力 | MemAvailable=13,361,709,056 B，高于8 GiB准入线；full PSI avg10=0.33、avg60=0.17，仍被原规则拒绝 |
| 交换空间 | SwapFree=131,072 B / SwapTotal=25,769,795,584 B；该字段仍是诊断，不能替代实际拒绝理由 |
| 当前source-health | 24个INPUT_UNAVAILABLE、0个可用；STALE_HOLD_HEARTBEAT，缓存不授予READY |
| 最后权威报价 | 2026-11-04 04:59:12.990 UTC，当前采样时约27.21天前 |
| evaluator | 0个active prediction worker；没有promotion或canonical-owner连接 |

05:54普查与06:15读取属于保留的早先观察，不再作为最新内存状态。现在有明确的资源准入拒绝，但仍未证明某一个进程造成压力。此次没有停止服务或训练、加载模型或发送订单。execution/gateway的最新日志仍以第8.9节已保存的历史读取为限，本次只刷新trainer服务及上述五文件。

evaluator保留的71个REJECTED计划是历史终态，不能解释为71次纯模型质量拒绝。诊断记录包含缺预测、缺结果、路径缺口、进程失败和资源/源准入阻断；诊断子集与总体计数有不同口径。最新候选注册记录仍是11月5日的NO_FORWARD_TRIAL，原因NO_CONTINUOUS_OPEN_WINDOW_FITS，未来观测数0，并没有新的forward性能评估。

早先8成员原件包20087 B、SHA256 `1e78f760223f923f957f42bec9e229a33f08129ad3346e0cd3482030847ec068`仍完整保留。新包按原字节包含旧包、新五文件及完整读取返回，79416 B、SHA256 `d1d2d7ad28d8a203643fe5461872b1a060b11fc0ee0c61e5ed8f65ee76d65734`；全部10个外层与8个旧内层成员CRC/SHA均已核对。当前状态读取没有重新哈希checkpoint，权重身份继续引用此前实际完整审计。

### 8.11 Kaggle配置核验、提交身份修复与输入传递

此前另一个profile请求的原始ACK与服务端v1/source已恢复，provider终态为COMPLETE；它与原437未知请求是不同身份，后者仍保持UNKNOWN。实际profile显示Python3.13.18、NumPy2.1.3、AVX2/FMA3可用、AVX512F不可用。该profile没有运行模型算术，不能证明与原NumPy2.3.5计算逐位相同。官方2.3.5轮包已完整读取并核验，尚不能把“文件已取得”写成“已安装或数值资格通过”。[配置和输入封存摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d28deb62d69c64824005b0a43ff5614095412e73/qualification/wsp_fresh5_private_delivery_20261201/evidence/profile_and_staging_v1)保留了该范围。

发现并修复了一个未来提交的命名边界：request stem截断后可能以连字符结尾，与nonce连接时产生双连字符；provider的规范化会使严格ACK身份比较失败。[新实现与4项实际离线控制](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/39385471e83c93cb3e81c0e3d6121d3613d6ae52/qualification/wsp_kaggle_prospective_slug_20261201)使用带版本的生成规则，旧journal缺少新标签时仍逐字恢复旧规则；没有放宽ACK比较。4/4通过，真实provider调用、旧请求重投、模型调用与live安装均为0。完整waited child CPU为0.166684秒，观察者另为0.017671158秒；旧未知记录没有因此变成失败或成功。

六个私有输入总计35227193 B。原Dataset前检GetDataset返回完整403/PERMISSION_DENIED，权限字段为datasets.get；原事务在任何Blob/PUT/Create之前停止，403没有被当成“不存在”。在核对官方Kagglehub直接Create与CreateDatasetVersion是分立接口后，另行冻结同一账户、同一目标的固定一次create-only continuation：[源协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/56471c558857cba5cd9370be9dfb8a20231b2f68/qualification/wsp_dataset_server_create_only_20261201)。它保护旧五件原journal，拒绝换版本、更新、删除、换目标和自动重试；只有取得private、version1和六个完整文件逐SHA读回，才会产生可挂载的dataset_source。

[两项新离线控制](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2a07373fe923dc9101527134e4cb4555769f7b0b/qualification/wsp_dataset_server_create_only_20261201/evidence/public_controls_once)实际2/2通过，使用真实文件锁、journal和fsync，但provider与SDK序列化接缝为mock。这不能证明线上服务原子性。wait4 child为0.212104 CPU秒，已测父窗口为0.001829031秒；父进程导入和前检没有完整外层计时，不能补成零。正式continuation在任何认证、claim或provider写入之前因本地错误对象层级检查失败而停止：原403正文的字段实际位于error对象中，最初实现误按顶层字段读取。完整原错误和这次R1失败均保留；R1没有创建固定slot。随后只修正这个精确的nested-error容器检查，[R2源和一项新控制](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65530f303f5118b34f28d3082131a755bd1884f6/qualification/wsp_dataset_server_create_only_20261201)保留原身份与预算。

R2正式执行已取得同账户认证和首个StartBlobUpload ACK，随后本地上传代码误复用下载域名校验，以UNSAFE_DOWNLOAD_HOST停止。[完整失败前缀与源码桥](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6b6bc1a3184b0d66e8c1e6c1965cdd7966639f45/qualification/wsp_dataset_server_create_only_20261201/evidence/r2_upload_host_stop)确认：实际1次Blob分配、0次HTTP PUT、0次Create；PUT_DISPATCHED是写入journal的意图，拒绝语句位于文件打开及HTTP构造之前。固定slot已经消耗，不能重新调用原continuation。全112成员私有原包已保存并独立校验，原上传URL和token没有公开。

[Google官方端点说明](https://docs.cloud.google.com/storage/docs/request-endpoints)明确www.googleapis.com为受支持的JSON API域名；[原会话上传协议](https://docs.cloud.google.com/storage/docs/performing-resumable-uploads)支持向原session URI一次发送完整文件。这一原ACK绑定的上传继续及随后的只读HTTP302修复现已完成，见8.16。旧下载allowlist没有被放宽，也没有重新分配Blob00或重放任何未知PUT；原private v1和六件完整输入现已核验，新五头研究仍为零新科学世界和零新熵。

### 8.12 发布中途恢复资格：保留编译失败与执行边界

[Runtime唯一资格构建结果](https://github.com/TrillionniumFoundation/hepta-runtime/tree/5e5d56619c67007308e6d03cea5868195ab8ddba/qualification/renewal_fixed_b_interrupted_publication_20261201/evidence/qualification_46584849515)明确为失败。release编译成功，ELF为29286832 B、SHA256 `3079eb63c7a995cca91686017f364ecda85c85e246092a08859d867a6ef88d31`；随后test ELF编译因LLVM out of memory / Allocation failed终止，cargo返回101。三项新增公开控制均未尝试，feature-off检查也未开始。不能将release构建成功写成这些控制通过。

完整外部累计CPU为1154.886954秒、墙钟1215.025045843秒；release和test编译是其中嵌套阶段，不再相加。原90578615 B artifact及4个外层、60个内层成员全部独立CRC/SHA读取，6312个源文件重建的Git tree与冻结tree相同。没有执行新ELF、模型、solver或私有发布事务，也没有用新源码身份重开这一构建。

私有“发布中断与认证恢复”编排源码准备曾被自动安全检查拦截，提示可能存在网络安全风险；未执行私有中断事务。该分支已收窄为原构建日志、artifact与未执行源码的只读保全，没有改用另一条执行路径绕过拦截。第8.8节已经完成的公开F32完整事务冷恢复仍保留原10项资格；中途突然退出、实际Fixed-B冷恢复与live rollback继续未验收。

### 8.13 直接法与全局GD的比较口径

[全局冻结头审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9c48e3c11562d031612d63a84c799a690f76b2e3/qualification/wsp_global_head_baseline_audit_20261201)全文核对了原训练程序、候选frame、四头封存和Fresh5装载源码。原程序先拼接32个世界的全部合法H与目标，fit53共10638行，然后对每种目标只做一次128步全批头部梯度。GD128_FULL是这个已经存在的全局RAW_GD头；GD128_EIGHTH由同一头与父头的固定1/8位移生成，不是每个新world重新训练。Fresh5只加载冻结字节。

原RAW/ALIGNED DIRECT与各自GD确实共享对应目标、父件、Q147和R0，可以研究该代理问题中的算法差异。它们不是完整encoder重训，计算预算也不相等。fit53的已有结果如下；本轮只是读取原结果，没有再训练或重新评分。

| 原32图臂 | 自身目标损失 | NDU均值 |
|---|---:|---:|
| KEEP | RAW 0.009316079141 | 0.224402678680 |
| RAW_DIRECT | 0.005704671642 | 0.157521537414 |
| RAW_GD128 | 0.006886972985 | 0.178848594555 |
| ALIGNED_DIRECT | 0.006015483710 | 0.165917451235 |
| ALIGNED_GD128 | 0.007263499751 | 0.170681880956 |

两种直接法都得到更低的对应拟合损失，却比对应GD有更低NDU；四者均低于KEEP。这是目标失配的明确证据。后来的FIXED48使用A657/S48、内侧约束、旧λ/p以及更大的B0最终域，不能仅因共享原32图就称其与旧GD同信息、同目标、同半径。最小同仿射目标迭代对照目前只有待审设计，未生成新候选、未改变Fresh5、未新增训练。没有为修正基线叙述重训一个已存在的全局头。

### 8.14 当前Laya候选身份与旧真实实验的完整绑定

[当前身份只读核验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0f12a7ca6a0d905465b04384234d855e92ed6fab/qualification/wsp_laya_current_identity_20261201)完整核对了配置、已安装目录布局源码、两个候选manifest及远端整件adapter SHA。配置父的15726 B manifest、9572 B adapter均与旧12臂实验parent相同；当前状态所指最近完成候选的219353 B manifest、9988 B adapter均与旧实验current相同。两个canonical candidate ID、parent link和共同base ID也通过检查。旧实验的KEEP使用current adapter，范数参考是parent，二者没有混用。

这是16次受限元数据/文件读取，零模型加载、张量解码、前向、DP、梯度和权重写入；base权重没有再次全量重哈希。完整私有配置、manifest、原读取返回和源码证据已封存。它闭合的是“此前实际分析的adapter是否仍对应当前配置/最近候选”的问题；配置父、最近完成候选、当前已部署模型是不同身份命题。此项没有证明部署或promotion，也没有改变09:56–09:57刷新观察中的零运行训练、源窗口不可用和无前瞻结果。


### 8.15 B49 五次弃权的原始证据与有限证书计划

[完整审计、理论与原始字节读回](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8406727491b06d31fd5d21a9419a663bc6e4561c/qualification/wsp_b49_saved_evidence_audit_20261201)确认：fit11/23/37/53/71的五个旧强B49系统均在49个active行时触发16行的exact-dependency support cap，五次exact_dependency_attempts均为0。它们没有返回候选、没有进入球或策略质量验收，也不是时间或全局搜索预算耗尽。故原记录只能说明有界求解器弃权，不能报告不可行。

旧VECTORS只保留RHS，没有λ、完整active集合或delta。fit53原H现已恢复并认证为[29215,49]，旧32世界实际使用其中14413行；原19060代理约束可以按已存SYSTEM行身份恢复并比对完整A SHA，不能将全H假作旧cohort。随后已按[冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/97848011d68e85cb0f6a672182c50bf3f41a7411/qualification/wsp_fit53_b49_finite_screen_20261201)完成2/2公开控制并唯一启动原数据筛查。外层观察为exit0，waited child CPU2.672045秒、wall2.677323317秒；内层RESULT尚未读取。执行环境恢复后，原临时结果目录读取返回不存在。[已保存的外层原观察](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93d6083db1c89f388f7ef5a2f0815296b280e10a/qualification/wsp_fit53_b49_finite_screen_20261201/evidence/actual_20261201_v1)不能替代数学证书，因此当前保持UNREAD，不宣称排除、未排除或可行，也未重跑。

该次筛查限定在旧margin、旧RHS、旧Q147定义的原球内。对预先指定的非负见证λ，令w=Aᵀλ、α=bᵀλ。w=0且α>0给出该代理系统的精确Farkas证书；α>0且α²>R₀²‖w‖²排除该代理cell与原球的交集。仅遍历单行λ=eᵢ及完全同H、相反符号的二行见证，不跑新的乘子搜索或active-set solver。没有发现见证只能称固定族内未排除，不能称已证明可行。

另有更强但前提不同的语义命题：同H的两个旧terminal若具有非零且相反的真payoff偏好，共享确定性B49无法同时达到两者的最优terminal收益。必须认证原reward、mask、类别与算序；零truth的任意标签、continuation slab或margin引起的代理冲突不能冒充这一证明。旧160世界SIGN保持STOP，而强B49允许STOP变为submit；两者的目标和可实现性不能混用。

### 8.16 上传响应修复：实际控制与唯一继续执行

[上传专用修复](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/45c68de9b29a232d25174ccde5d4813b3177921f/qualification/wsp_dataset_saved_blob_upload_repair_20261201)只消费旧R2的完整Blob00 ACK，不再次创建该Blob，也不重发旧slot。原匿名PUT保留严格同源文件SHA、无API bearer、无redirect及无自动重试。响应必须有完整受限body和HTTP message EOF；若有Content-Length须全部一致且与实收长度相等。此次窄实现拒绝所有Transfer-Encoding响应，不借CPython宽松chunk解析误报完整ACK。

首次两控因制造upload_id含点号失败；第二次因mock factory与父类实例属性重名失败；只修测试夹具后第三次2/2通过。三次FAIL/FAIL/PASS及每次原流全部保留，生产八件源未随夹具修正改变。控制总外部waited-tree CPU为0.805964秒，observer前缀另0.00224016秒，三次墙钟区间合0.823434727秒；这些是制造控制，真实provider调用为0。

随后按冻结协议仅执行一次原上传继续。独立读取其原生终态与完整原流确认：六次PUT均收到完整200/Content-Length/EOF，35,227,193字节各自whole-body SHA一致；余下五次Blob start及一次Create均已发出。Create返回完整183字节ACK，但原target字符串校验拒绝，原状态保持UNKNOWN_NO_WRITE_REPLAY，exit4且已回收，CPU0.40348218秒、wall44.249398855秒。原ACK的ref带官方/datasets/前缀，其后已由下面的新只读sidecar核对同一目标；没有再发写请求。挂载条件仍要求原private ref/id/version1和六文件整件SHA读回相同。原UNKNOWN历史不抹除，新验证须新增可追溯证据；每次操作与累计成本分别记账。本次没有新模型训练、模型调用或新世界采样。


后续第一次只读Get/List已确认原目标为private/version1及六件名称，但旧JSON下载函数将官方302拒绝为HTTP_ERROR。这个exit4与原上传exit4均保留。新的[仅HTTP302读取适配与2/2公开控制](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7ce2765e7683902a86ed526199a5f04737e4f452/qualification/wsp_dataset_redirect_readback_20261201)保持API认证仅用于固定官方RPC，实际文件GET使用单独匿名路径；没有自动重试或写入。

[唯一实际只读验收](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7df4832d24a62edca50e973e01d3bc0bb7f95248/qualification/wsp_dataset_redirect_readback_20261201/evidence/actual_readback_v1)已成功退出并完整回收。6次GET共35,227,193 B，六件均通过原始大小/SHA256、Content-Length和完整EOF检查；原目标id、private和version1一致。旧32项事件是新增56项的逐字前缀，39个旧文件及20个源/请求pin未变。原UNKNOWN记录没有被重写，由新的固定只读sidecar给出PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED结论。本次0次provider写入、0模型/H/DP/优化器/新熵调用。

本次观察含已等待child与parent记录前CPU为0.508086956秒、wall77.066100920秒，最终写出/退出CPU尾部未测，不能当成完全总CPU。独立恢复的163401 B回执包SHA256为`daf12e08e2c165b3cc4d1fe20a77fa809efe3008b87a6a7bef0a4073e030e45e`，118成员全部CRC/SHA、六GET回执和原事件前缀一致。独立本地reader另计0.014571815 CPU秒，35 MB输入没有再次复制。输入传递阻断已闭合；NumPy2.3.5尚未在provider完成安装/数值资格，不能据此记为Fresh5质量实验成功。

### 8.17 公开Qwen原执行的完整失败取证与兼容修订

原科学源为[50f4323d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/50f4323d4fa1932943685746f4e1a49e1b97d124/qualification/wsp_public_capital_replay_20261201)，模型revision为060db6499f32faf8b98477b0a26969ef7d8b9987，单个988097824 B safetensors整件SHA预先固定。两项公开离线控制一次2/2通过，仅检验地址、字节和恢复契约；它们没有加载Torch或模型，也不是GPU资格。

原请求08:29取得version1 ACK，09:27:10的身份核对状态为ERROR。原payload的已等待子进程加父前缀成本为0.197514615 CPU秒、0.557311859 wall秒，所有自身子进程已消失；这些数值不包括provider排队/启动、最后清单写入或GPU活跃时间。正常artifact入口继续以REMOTE_NOT_COMPLETE拒绝。这个门没有被放宽，原失败没有被改写为COMPLETE。

[新的ERROR-only完整只读取证](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/39db06ef8983a10a84d9d2b71d0f42db6876de42/qualification/wsp_public_capital_error_diagnostic_20261201/evidence/v2_actual)已闭合失败阶段。诊断v1误用了系统解释器，在SDK合同检查处停止；原失败及输出完整保留，0次provider HTTP。v2改用已存在的正式虚拟环境，仅对同一原请求做Get/Status/Files/Output及11件完整下载，未发新科学任务。v2实际exit0，完整产物清单、11件字节和原源码包相符；其自身前缀成本0.221184658 CPU秒、41.388438009 wall秒，最终记录写入和外层尾部仍未知，不能与嵌套原worker成本相加当作独立计算。

实际环境为Python3.13.16、Torch2.11.0+cu130、Transformers5.20.2、tokenizers0.23.3、safetensors0.8.0及huggingface_hub1.33.0。失败消息的SHA256与“5.20.2落在旧版本门之外”逐字相符；完整源码顺序证明拒绝发生在public_assets.obtain和科学runner之前。因此原请求的模型下载、加载、forward均为0。这个零来自实际输出和源顺序，不是由短耗时推测；没有准确率或权重编辑质量结果。

在这个已知完整失败之后，[独立的新兼容修订93115596](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9311559606c0f070e7b586a7406374ea0f2edda9/qualification/wsp_public_capital_observed_runtime_v2_20261201)固定上述实际版本及9件官方实现文件的整件SHA。它保持四wording、五臂、20cell、80batch、2280预测、原delta与评分器和原预算；只修正显式dtype、v5的None默认生成参数、三个set型加载报告的JSON保存及禁止自动compile等接口。依旧保持FP32/eager、原80–1280 forward观察门和每cell精确恢复。两项旧地址/恢复控制不重跑，也不冒作新运行时的数值资格。

兼容修订的21件文本和80355 B源码ZIP已完整Git GET核同；源包SHA为7e7c18f8c4ce5b1a016f657cf2e55146b895518709a9057221328c366bad0840，payload为116373 B/902d47ea89a1f052a85e64278a21b787c8ce00452db233d2cd7230140d389eaa。原源码ZIP写入虽然曾返回MCP timeout，之后同一文件整件身份和一次source-only stage的6件源码已确认完整相同，旧超时记录保留。唯一新请求11:42:38取得version1 ACK；11:52:57的正式状态为COMPLETE，源与版本身份核对通过，1474 B完整状态流和终态已读回。此快照仍在收集实际运行输出、20cell及恢复证据；COMPLETE不替代runtime admission、预测准确率或编辑质量验收，实际模型调用数暂不填写。上面旧请求0模型工作的结论不迁移到这个新请求。

Colab当前账户/GPU会话仍未建立新成功证据。[公开Runtime源码d3d75c3](https://github.com/TrillionniumFoundation/hepta-runtime/blob/d3d75c30719db966b004756f610007a7c723729e/tools/cloud-compute/colab/remote_runner.py)把128MiB artifact限额同时设为子进程所有文件的RLIMIT_FSIZE，原样不能容纳988MB权重文件。该公开源兼容性结论不代表当前部署已逐字核同。此次改动仍不构成完整论文复现、新GPT编辑发现、Hepta收益改善或生产授权。

### 8.18 原始49项浮点求和的独立整数参考

为分开“权重方法改变”与“执行后端改变”，已实现[只用整数的binary64 RN-even参考](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93b27dd85cbe0dc0d9f7a2e8a2c7cc5a35499d8a/qualification/wsp_integer_literal49_oracle_20261201)。它逐项舍入49个乘积，再按原NumPy2.3.5源的八lane、平衡合并、末项和正零identity顺序执行49个加法；没有用精确点积、FMA或另一加法树替换原计算。适用前提是原float64、C-contiguous的(n,4,49)乘积张量沿最后一轴求和，无where或caller initial；实际目标wheel的逐字比较仍必需。

唯一新public控制进程实际2/2通过：21个人工边界、450个与原独立Fraction/RN参考的固定比较、5个解析点积fixture，以及4096个固定公开dense点积。它共执行200704次乘法和200704次加法；公开容量样本CPU0.459970069秒，只代表这个样本，不保证私域129717点积在预算内完成。完整外wait4 CPU0.678513秒、wall0.691514337秒覆盖被观察进程的最终尾部；独立waiter自身另为0.001138976 CPU秒的记录前前缀，各层数值不重复相加。

完整96739 B原ZIP的SHA256为`2d34faff89a803db7b9c561e032a53b84df55e2f4e797a9f9068b4061d302c80`，46成员全部CRC/SHA及原字节一致。此次没有NumPy调用、私数组、模型、provider或旧四项控制重跑。下一数值资格保留32个原H与160个冻结head输出的区分：KEEP/FIXED48对照64个原NPZ；其余96个head的Q输出使用这个新参考。该步骤不生成新世界、运行DP、求解或训练。


### 8.19 原保留样本数值资格：最终源码和输入绑定已冻结

[原21件科学源3065315f](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3065315f930814b3c35dd7c711b914cdbf706049/qualification/wsp_fresh5_numeric235_20261201)及[最终封存bf7b4ca2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bf7b4ca2a3811aadab89fe24dfb918e4f67ad4f9/qualification/wsp_fresh5_numeric235_20261201/frozen)已完成root与独立源码审查。科学代码保持逐字不变，冻结协议仅增加已认证输入清单、调用位置和状态等元数据。整件26-member源码ZIP、七件正式入口文件和payload均已独立逐字核对；不含私有数组内容的公开projection与私有完整原件分开保留。

科学顺序固定：先整件认证六输入并安装声明的离线NumPy2.3.5轮包，验证实际数值profile和内存布局；再核32组原X/H、KEEP/FIXED48的旧完整读出逐词一致，之后才允许检查另三冻结头。129717个49项整数参考点积共6356133乘及同数加，全部计入固定预算。不得根据私数组结果更换dispatch、轮包、源、样本或候选。这个资格不生成新世界，也不做新优化或DP，不能代替Fresh5的独立质量结果。

挂载只在两个预声明位置做六已知文件的metadata定位，不递归搜文件、不先看数值；只有一个canonical对象时才建立固定目录链接。末级O_NOFOLLOW与整件六SHA在科学child中保持，metadata不证明文件内容，provider的Dataset版本参数也没有被虚构为已锁定。原v1 provenance与实际内容门必须分别成立。

原source-only stage的超时已通过原身份协调闭合：完整1207 B输出、正式exit0及7件源码字节均已核同，超时历史未删除。唯一business请求11:44:07取得version1 ACK；11:47:50的正式状态为ERROR，源/版本身份通过，完整1357 B状态流已读回。当前正在收集原失败产物，尚不能把ERROR解释成私有数组为零或数值不一致。正常COMPLETE artifact门保持；无换源、换profile或新身份重投。Fresh5的新世界、优化与质量统计均未因此启动。

### 8.20 同一657约束族的GD128：机制控制通过，原件已找回

[已审固定GD方法](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e686c392e2391dae9aedecdbff3972870f6bd8cf/qualification/wsp_matched_s48_rounded_gd128_20261201)使用同一A、S48、c、父Q及原固定支撑；优化目标为选定48行的平方残差。梯度由精确有理运算计算，每个坐标按预声明RN64舍入；步长向下取1/平方Frobenius范数，固定128步，最后只检查最终点。没有重启、最佳中间点选择、额外投影或候选调参。完整657条精确slack、B0及原R0各自验收，不把运行完成当成可行。此版本是精确梯度加逐坐标舍入的对照，不声称普通F64 GEMM训练吞吐。

[一次两个公开控制](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/625748f318c674272e5667c906815bbc55da121e/qualification/wsp_matched_s48_rounded_gd128_20261201/evidence/public_controls_20261201)均通过：完整128步的小例子将选中目标压到2^-2151，但被遗漏约束仍为−2^-55；另一例核对向下步长以及完整步/半步失败前缀。实际2907次有理primitive尝试、2906完成，0原657算术、NumPy、模型或provider调用。外层wait4覆盖已执行observer尾部，CPU0.260923秒、wall0.276976173秒；嵌套child0.061291秒不重复累加。59成员115669 B完整archive已CRC/SHA/逐字核同。

[原件恢复de611b6b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/de611b6bc263bb5ca3e43b29f20679d644e8ec6f/qualification/wsp_matched_s48_rounded_gd128_20261201/evidence/input_recovery_20261201)从此前持久的2937329 B包中找到matrix、vectors、rhs、system和original_result五个精确原件，总205880 B，35成员包全CRC/SHA通过。恢复没有解NPY数组、重建矩阵或执行新GD；21875 B原result与另一11171 B projection_result严格区分。[独立CPU云封套f2a43509](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f2a435093f2761b4f0ddb0fe7a30b81c4fbd9922/qualification/wsp_matched_s48_rounded_gd128_20261201/submission)已冻结。root独立核18件source/config、5件原输入与345142 B私有payload，9件科学源及原owner逐字未变；whole120 CPU/150 wall及固定128步未增加。新桥只分离owner与science协议，不改算法。该实验尚待远端source-only逐字校验及唯一一次实际GD，其结果不能预写成优于直接法，也不能插入已经冻结的Fresh5臂集合。解析法求最近原anchor的S48等式投影再验657不等式，有限GD压平方残差；两者信息与终验条件相同，但有限优化目标不同，不宣称同一最优问题的算法胜负。

## 9. 对 Agent 方法论的具体约束

Agent 的可执行计划需要同时携带：原件与张量布局、状态/动作语义、数值配置、主目标、允许编辑域、数据授权范围、候选与比较器、验收证据和完整逆变换。

下图表达当前研究所要求的责任边界；其中已实测的是特定Renewal源和数值配置的事务、恢复与数值内核，不是已完成任意模型的自主发现器。

```mermaid
flowchart TD
    S["原件、语义与数值契约"] --> P["Agent提出受限编辑程序"]
    P --> C["Rust编译与可行性证书"]
    C -->|不可行| K["保留原件与证据"]
    C -->|候选| T["字节事务与完整逆变换"]
    T --> V["真实目标与独立样本验收"]
    V -->|通过| A["封存候选"]
    V -->|失败或未知| R["回滚或隔离"]
    R --> K
```

Agent负责提出可解释的因果假设和编辑范围。固定源的Rust编译器负责从受控模型重新产生特征、约束与可写字，不接受调用者自报的隐藏状态、A/b或合格证书。验证器检查保护参数、数值模式、实际序列决策和明确的比较器。恢复器依据已保存的完整逆变换处理失败；不能用一个接口返回成功替代实际原件恢复。

NDU目标应直接写在验收契约中。例如在固定转移图上最大化初始策略价值，同时限定尾部退化、可编辑域、成本和状态语义。代理损失可以用于产生候选，但其下降不具有提交权限。本轮四方向精确最优与独立样本失败同时成立，正说明优化范围、证书范围和泛化范围必须同时出现在证据中。

首先用有限可证明结构排除无效方向，再计算真正可检验的候选。用解析目标与梯度对照时，分别报告神经反向、解析导数、数值优化、前向次数、数据量及完整计算成本。每个失败端点保留原身份；未知调用先核对，不默认失败。

### 9.1 从已知图验收到有模型误差的条件保证

新推导的[有限DAG鲁棒价值界](THEOREM_ROBUST_DAG_GUARD.md)给出已知图guard的一个严格扩展方向。对保存值向量v，保留精确名义Bellman残差η；若真实奖励和转移分别落在已证明的误差界e_r、E内，且非负转移上界P̄共享同一个有限DAG，则逆序解e=e_r＋E|v|＋|η|＋P̄e可界定真实值与保存值的误差。候选与KEEP的精确保存值差超过两者误差和，才在该不确定集合内有无退化保证。

此证明不要求把浮点转移重新归一，也不把保存的F64值当作精确Bellman解。前提包括完整状态和转移支撑、整个不确定集合中的动作稳定，以及概率与费用共同变化的误差覆盖。当前没有用数据建立这些误差集合。独立Rust原型现已实现并通过下述公开算术控制，尚未集成成Runtime生产接口；它不能转述为已经证明真实市场收益。

这是逐步收紧可实现域、数值误差和全局目标的程序化研究流程。它能够减少已经有证据排除的重复训练；现有证据仍不足以宣称自动理解任意神经电路、全局最优编辑、独立金融收益或全部 blocker 已关闭。


### 9.2 鲁棒DAG与共同误差抵消：两个Rust原型均已实际执行

[独立Rust鲁棒guard](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/62300e2f053273d4cfc31bb951c1cd0f95d6e770/qualification/wsp_robust_dag_guard_20261201)在唯一run46583893769、attempt1中实际4/4通过。它处理有限非负加权DAG，不擅自给每行附加概率和为1或上界为1的前提；所有有理运算checked，Binary64输入按原字精确导入，超出i128域或出现NaN/Inf即拒绝。声明相同state/action的两个策略还须通过奖励及转移区间的必要交集检查，不能借独立区间伪造同一物理动作。

四项控制覆盖带费用/转移不确定性的正下界9/50、漏掉Bellman残差会出现假阳性的反例、15类输入拒绝及中途预算前缀、1 ULP正改进和数值拒绝。反例中省略残差会给出+3/32，正确下界为−5/32，全部四个真实角点增益为负。负的下界只代表证据不足，并不一般性地证明退化。原型始终输出外部模型前提未验证、生产授权为false。

实际编译CPU0.84589秒，控制体0.002203秒；完整外部链1.166368241秒，两项是包含关系。独立读回另为0.284694701秒。完整2038458 B外包与6个外层、24个内层成员已经核验，32个原ZIP块和元数据全部持久保留。它没有读取当前模型、计算H、拟合误差界或采样新世界，不能算作实际模型质量改善。

该界会把候选与KEEP的共同误差各算一次。对共同物理状态和同一动作，奖励与费用真实相同，价值差有更紧的恒等式
\[
D_i=\sum_jP_{ij}D_j.
\]
令旧独立界为 \(I_i^0=[g_i-e_i^E-e_i^K,\;g_i+e_i^E+e_i^K]\)。若共同非负转移满足 \(P_{ij}\in[L_{ij},U_{ij}]\)，子节点差界为 \([\ell_j,u_j]\)，则对每条边：
\[
\underline t_{ij}=
\begin{cases}L_{ij}\ell_j,&\ell_j\ge0\\U_{ij}\ell_j,&\ell_j<0,\end{cases}
\qquad
\overline t_{ij}=
\begin{cases}U_{ij}u_j,&u_j\ge0\\L_{ij}u_j,&u_j<0.\end{cases}
\]
逆序用 \(I_i=I_i^0\cap[\sum_j\underline t_{ij},\sum_j\overline t_{ij}]\) 收紧；不同动作维持旧区间。这一收紧在已声明共同模型前提下不会降低旧下界，不要求各误差独立；空交集应拒绝，不能补成一个有利证书。

[完整推导与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a74826e3e807333cb33c6e62d4bc755be020f893/qualification/wsp_robust_dag_guard_20261201/proposals/coupled_difference)已落实为[新的Rust实现及完整实际证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/92aeceb0f88a88238b1b414e2ba3c7afe2863f05/qualification/wsp_coupled_dag_guard_20261201)。唯一run46591402903、attempt1实际3/3通过，旧4项控制未重跑。第一项以独立计算的四个物理角点/八个策略值，确认共同奖励[-1,1]、转移[0.4,0.6]、终点差1时，旧下界−8/5收紧成完整新区间[2/5,3/5]。第二项覆盖负子区间、跨零区间、不同动作不得抵消，以及缺少共同物理语义声明的拒绝；第三项覆盖新pass中途预算、已用进度拒绝、上界溢出和返回前预算中止。

9次API尝试保留4份新证书及5份不返回新证书的诊断前缀。输入经旧检查器内部认证，调用者不能塞入伪造的旧certificate绕过原门；新区间通过交集不弱于原区间。完整2063131 B外包的6个外层、25个内层成员及8件运行源码已独立核CRC/SHA，原ZIP全部32块保存且完整Git读回相同。首次临时下载引用过期的403失败也保留，只有同一原包换取新读引用，没有重跑实验。

本次外层完整waited CPU为2.555853107秒，wall42.435846438秒；其中编译1.885134 CPU秒，控制体0.002881秒，不能再次相加。独立成功读回0.359341282 CPU秒，过期引用失败另0.095932991秒。实现没有读取当前模型、拟合环境误差界、采样新世界或改变任何权重。其共同state/action、费用及后继坐标语义仍为调用者条件；整数标签相同本身不是物理语义证明，代码明确保留external premises和production为false。

### 9.3 为什么必须检验功能与编辑，而不是只评分语义故事

[新的权重解释方法审查](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/30a5c7b5a52a32f2999952fb9f8cb1b761388f0d/qualification/wsp_weight_interpretation_audit_20261201)将功能读取、受限编写和环境收益分开。若k个外部名称的全部k!映射对已提供观测完全不可区分，且隐藏映射独立均匀，则任何算法完整猜中命名的概率至多1/k!。已知物理输入、合法动作契约或标签可以打破这个前提；不能故意删掉全部锚点再把不可识别名称当成应有能力。

在固定线性接口，h′=Th、C′=CT⁻¹可保留实数函数，但一般T不能穿过非线性encoder。置换、ReLU正尺度、奇函数符号翻转分别有不同成立条件；参数球、F64求和顺序、动作索引和tie优先级也必须一起核对。单凭某个权重绝对值大或某个神经元名称直观，不能认定其有缺陷。

这项设计现在已经完成[一次预先冻结的四任务实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7b3d18c37a4431e07e715e804e8ff0f95e350700/qualification/wsp_weight_counterfactual_writer_20261201/evidence/evaluation_v1)。两个parent的第一层、原readout字节及全参数词multiset相同，只改变中间连接，各用两种预声明编码。共同目标不具有相应输入循环不变性，所以同一encoding给两parent同一个readout不可能全部成功。

四个独立fresh对话各只收到一份2839 B张量提示，首次回答后无反馈、修订或替换；作者和root没有担任writer。四份原回答全部持久封存之后才运行唯一评分。四任务均正确报告全部8个原logits，修改后的全部8个目标logits也正确，非readout参数词保持：功能4/4通过。两对counterfactual提交头分别不同。透明compiler同样4/4通过，且与四个writer各自的输出头逐F32参数词相同；该结果没有显示writer对该架构专用compiler的优势。

一次评分共32个parent、32个candidate、32个baseline exact forward，24个独立Boolean标签，3936次整数乘、3936次整数加、864个ReLU；4次compiler另有216次乘和216次加。入口wall77ms包含评分核5ms，V8 CPU未知；writer的控制器意图到收到最终回答区间合281秒，不是模型推理专用时间，CPU/token/build均未知。没有计算公平速度比。

这是有限公开小网络上的直接读写正例。评分使用整数解释器，binary32转移依赖已证明的RN与部分和范围，硬件F32 forward为0。工具能力没有被移除，fresh对话和禁工具指令不是安全sandbox；空工具自报不能独立认证隐藏过程。固定四例不产生随机泛化率、GD比较、真实Hepta修复或NDU收益结论。

### 9.4 显式Belief的齐次电路：条件定理与首次原生执行

[条件理论63d573e1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/63d573e1fc6058064a877d61aa7626abe8419e67/qualification/wsp_homogeneous_belief_circuit_20261201)把值函数写成F_u(m,b)=bV_u(m/b)，其中m为非负质量、b>0为独立尺度，零点取F(0,0)=0。b不能擅自等于sum(m)：原浮点转移行在实数解释下不保证严格行和为1。NoDue、失败和观测成功各有不同的非负线性映射；费用必须乘该分支实际尺度并在分支内扣除。完整控制状态还需包含费用前缀、pending/due、预算、损坏状态和观测历史。

有限无环递推的每个终止Q为线性函数；非负分支求和与有限max保留分段线性、凸性及正齐次性，max(x,y)=x+ReLU(y−x)给出精确的实数电路构造。每个不同的实际子输入须分别展开，不能因控制状态相同就复用其activation。该构造可能指数增长；不声称通用低成本，也不把已知law内的最优值当成未知市场的全局最优收益。最低合法action ID的tie语义必须单独保留。

[冻结Rust源42ff003a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/42ff003acdb4a5216e316070e42aa4267b894125/qualification/wsp_homogeneous_belief_circuit_20261201)的唯一正式run46636919878/job142605744892已完成，[完整实际证据5602976e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5602976e84c240de0bf477e712635439088d31e4/qualification/wsp_homogeneous_belief_circuit_20261201/evidence/actual_20261201)与独立全包读回均闭合。两项公开控制2/2 PASS，实际编译3个program、查询11次、参考枚举333个策略值；10个正尺度查询的全部六Q槽、值与最低合法ID均一致，另核零锥STOP。独立参考不调用compiler的branch、合法mask、pullback或ReLU，但共享有理primitive和公开常数。5个预定拒绝子项完整保留溢出、预算与非法输入前缀。

实际rustc/cargo为1.95.0，ELF1241368 B/9867723209d91affaed1582c6545b5a218938b212ff695a663158106ec07f7e1。外包544402 B、内包543315 B的全部CRC/SHA通过；7件源码与冻结原件完整相同。含工具链准备、构建、控制、压缩和全包读取哈希的成本为8.129251215 CPU秒、8.735119891 wall秒，观察预算验收为true。最终回执/上传/官方退出尾费仍未知，不把嵌套控制成本再相加，不宣称P_ALL清理资格。此结果范围是两类、至多两tick公开law的checked-i128有理机制；0原Hepta checkpoint、梯度训练或新随机抽样。

这个显式架构与旧48-tanh/H49/Q147不是同一可编辑族。实数或精确有理等式不自动给出F32/F64执行等价；还需按实际运算顺序对量化/舍入误差给界，并在动作间隔超过双方误差和时认证动作保持。间隔为零附近不能强推严格动作保证，必须保留未知或另给价值损失界。未知真实law、状态输入来源与新世界端到端质量仍是外部前提。

### 9.5 联合修复规划与浮点价值保证仍需分别闭合

最新源码分析支持保留有因果依据的隔离部分修复，并在冻结A、B、A+B的配对消融中检验交互；不能因开发集单步暂时零收益就删除该假设，也不能因组合涨分就宣称修到根因。最终失败组合仍须完整逆变换，UNKNOWN须协调原事务。[完整推导](BUNDLE_REPAIR_THEORY_ZH.md)明确了该分工，当前还不是已接入固定B v2的任意多候选规划器。

浮点层正在独立推导及写Rust草案：每个实际乘/加顺序须计输入、参数量化、舍入与下溢误差；动作间隔大于两侧误差和才认证严格保持，近tie保留未知并计算价值损失界。对同一已知非负有限无环law，缺口d可由非负分支传播成总损失界；任意已学习Q的纯舍入误差不能替代其相对精确Q*的表示误差或Bellman残差。这些仍非未知市场law或原H49全局收益证明。


### 9.6 权重残差的结构约束与全局收益不能混为同一目标

新量化论文的公开源进一步说明：无梯度规则可以精确实现一个受限结构目标，但该目标必须与任务收益建立关系。对线性读出，误差二阶矩精确分解为协方差项及均值偏移项；令组残差和接近零只控制特定激活结构下的一部分误差。新的[完整推导及精确反例](PTQ_MECHANISM_AND_TRANSFER_ZH.md)已经给出，不需要把这个反例包装成大规模训练实验。

Hepta可用解析状态定义受保护子空间、动作优势或已知law下的值界，然后让Agent提出满足这些条件的候选。仍须核数值执行和新世界NDU，尤其不能以代理损失、局部守恒或作者CNN准确率代替真实端到端验收。本次另外纳入联合修复理论的独立复核：solver保留建议与服务器硬门分开，正交互需要足够大才能产生正联合收益，最小实现只接受同parent的不重叠绝对参数字修改。
