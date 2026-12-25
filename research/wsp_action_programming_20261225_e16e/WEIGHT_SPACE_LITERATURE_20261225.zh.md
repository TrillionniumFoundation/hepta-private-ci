# Weight-Space Programming：2026-12-25原始资料审阅与Hepta路线

本轮以作者论文、代码和项目页为依据，区分作者报告、保留参数重放、独立机制验证与新编辑发现。下列2026年新论文在本轮读取的是arXiv版本；不据此宣称已通过顶会或期刊审稿。新鲜度以具体版本日期为准。

## 1. 最新进展及可移植部分

| 工作与本次原文 | 核心方法 | 对Hepta有用的部分 | 本轮证据范围 |
|---|---|---|---|
| [LoopedWSP，12月24日v1](https://arxiv.org/abs/2612.41432v1) | LLM把单步算法写进权重，循环Transformer反复执行 | 将已知解析更新或控制步骤编译为可检查电路，减少重新学习已知结构 | 重放作者两个实际模型、四个小输入，含no-op、破坏、恢复；未重新用GPT生成权重或复现整个规模基准 |
| [Knowledge Editing探索，12月22日v1](https://arxiv.org/abs/2612.36214v1) | Agent读取模型、寻找并修改存储知识的机制 | 要保留完整策略轨迹、修改范围及旁路损伤，不把成功案例外推到任意模型 | 阅读原文；未执行其知识编辑benchmark |
| [NeuroCRISPR，12月22日v2](https://arxiv.org/html/2612.29914v2) | 用广义Schur补吸收冗余贡献，再写条件行为和跨层信号 | 同时补偿共享读出消费者、计算腾空误差与可写秩 | 八项独立合成检查，以及真实E6的48个单通道吸收计划和32世界原Actor压力检验 |
| [Standard Library，12月14日v1](https://arxiv.org/html/2612.22773v1) | 形状、预算、保护方向、patch构造的工具化 | 将Agent计划交给有明确输入／输出范围的原生算子，避免任意大范围张量修改 | 阅读论文和作者接口表，部分实现入口不可读；不声称逐行审计作者全部库 |
| [Sim-to-real WSP，12月11日v1](https://arxiv.org/html/2612.17806v1) | 结合部署日志和语义定位输入／输出偏移 | 优先寻找尺度、单位、符号、输入映射错误，再决定是否改模型 | 论文、项目页和日志目录可读；单轮代码／日志不完整，未复现完整流程 |
| [WeightCode，11月26日v2](https://arxiv.org/html/2611.25476v2) | 冻结LLM生成可重执行的权重程序，写入新能力 | 保存能在新checkpoint重算的程序，而非只移植一份固定delta；用条件gate保护原功能 | 协议及作者工程示例审阅；未复现ImageNet或完整LLM搜索 |
| [WEBench，11月30日v2](https://arxiv.org/abs/2611.37841v2) | 区分只读权重、给定结构及未知数据等读取／诊断／编辑任务 | 区分构造网络和训练网络，核对失败是否进入分母 | 读取论文；同分支固定作者数据审计重算11张表，未重新运行模型或编辑器 |
| [WeightBench，11月13日v1](https://arxiv.org/abs/2611.18553v1) | 42任务、五类能力，包括识别不可行编辑 | “不可行／不确定”必须是planner的合法输出；小网络读写不等于大模型普遍可修 | 阅读registry与论文范围。42任务和某模型只跑38任务的分数不能直接混排 |
| [COOL-MC策略编程，11月8日v1](https://arxiv.org/abs/2611.11604v1) | 写权重后构造策略诱导链，以概率模型检查任务性质反馈修复 | 检查完整闭环策略的终止、费用和风险，而不仅是动作模仿准确率 | 同研究分支并行成果已在Colab重放作者24个run、72阶段、18附加性质；本工作读取其固定提交和结果，未将并行执行冒称为自己的新GPT搜索 |
| [Sparks作者报告，11月2日](https://rikiyat.github.io/blog/weight-space-programming/) | 展示LLM读写小网络及定位特定推理循环缺陷 | 先以结构解释定位狭窄故障，再用原网络验证修改 | 作者报告Qwen3.5-0.8B少量权重修复特定循环，MATH-500显著改善；不是任意checkpoint无训练普遍提升的定理，本轮未重跑该大模型例子 |

补充阅读包括 [SELFWRITE](https://arxiv.org/abs/2611.29513)、[TowerBridge](https://arxiv.org/abs/2611.31233)、[WSPScope](https://arxiv.org/abs/2611.09382) 和 [ICL-inspired weight writing](https://arxiv.org/html/2611.26841v2)。这些作者结果没有计入Hepta实验数量，也没有拿尚未拿到的实现声称完成复现。

## 2. “无梯度”要按实际程序区分

第一类是**解析构造**：任务公式已知，把比较、计数、状态更新或循环规则直接写入网络，避免从标签重新学习。LoopedWSP是清楚的例子。它依赖任务可描述、网络算子足以实现程序；未知市场机制不因权重可写就变成已知规则。

第二类是**闭式补偿与线性求解**：固定激活后解读出补偿、投影或受约束局部问题。它可不执行原神经网络反向传播，但可能仍需校准激活、标签、矩统计或线性代数拟合。NeuroCRISPR核心吸收属于这一层；若用下游敏感度度量，可能要Jacobian/VJP，其复杂规则和部署环节也可能包含局部梯度或蒸馏。不能把整篇系统一律称为零梯度。

第三类是**Agent规划与工具执行**：LLM读源码、输入合同、参数统计及行为反例，提出局部变换，交由确定性执行器验证和撤销。本轮Hepta方向与此一致。LLM提供结构判断和方案，严谨的数值解算、代价核算、原前向验证与持久化边界仍由工具完成。

第四类是**传统训练**：对同一surrogate用Adam，或对整个编码器与读出进行BP。本轮把159维matched Adam与4287维完整编码器BP分开记录，没有把手工实现的反向传播改名为直接编辑。

WeightCode主协议对autograd、手工BP、有限差分目标优化及迭代标签拟合有更严格限制。其作者公开ridge-head工程示例明确不是论文实验程序。因此本轮使用显式surrogate导数、活动集及线性子问题的直接求解器属于“无原模型BP”，不能冒称遵守WeightCode的全部严格主协议。

知识编辑方法也须逐实现判断。例如[AlphaEdit作者compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)包含Adam与反向传播的目标向量求解；“最终权重更新可写成矩阵公式”不代表其完整方法没有梯度步骤。

## 3. 已完成复现能说明什么

LoopedWSP重放固定作者commit `eaf9d7023ebcf00a848e05a754792b647ff801fb`，两个Maze输入与两个Hanoi输入各做baseline、no-op、单权重符号破坏和精确恢复。两次执行各51项检查通过，合计1.256620 CPU秒。基线／no-op／恢复通过，四个破坏控制失败，源文件hash未变。这检验了真实保存权重的功能与恢复，不代表独立发现其电路或长尺度benchmark复现。见 `loopedwsp_reproduction/README.md`。

此后同分支的[有限迷宫Reset消融](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5860195c82035d28dde354a4e1eb19777bb666ea/research/wsp_looped_maze_20261225_7b12)完成140次求解和17683次block循环，独立BFS核对全部输出。12个主例在原float64／实际float32下均通过，删除40个缓冲清理系数或8个旧指针清理系数后均失败，恢复原系数后恢复12/12。该并行工作的解析检查定位 `x−ReLU(x)+ReLU(−x)=0`，区分持续状态、每步工作区和替换写入。它验证已知解析权重的清理机制，不能直接外推到Laya或Hepta物理reset；本工作已读取其固定提交、保留原协议措辞勘误与31.231413722 CPU秒成本，没有重复执行或冒称新发现。

Schur核心的八项独立检查覆盖精确冗余、满秩残差、错误补偿、奇异保留矩阵、输出贡献抵消、非均匀权重与bias、ridge目标、分布变化。后续真实E6实验保护全部四个读出；第39通道的联合补偿显著优于直接删除和错配补偿，却仍引起29个原Actor动作变化。该结果说明吸收是有用的工程原语，同时直接反驳“低均方读出误差必然保住策略”的过强推断。见 `actual_schur/README.zh.md`。

并行研究的[COOL-MC固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/10a47b16d2f7fa71d9dc01eca2e50f9934e7dd9d/research/wsp_weight_space_20261225_7b12/literature/coolmc_replay_v1)实际运行原Torch forward 412913次。保留一个阶段准确率约37.87%升到98.39%，安全概率却从1降到0的反例，以及模型检查反馈后恢复的阶段。五种FrozenLake策略的有理数精确值均为68523329/83337029；默认浮点最优值出现约1.26e-5偏差。它提示Hepta在小收益差上应先审验收数值精度，不能不断编辑正确权重来追逐求解误差。

## 4. REA式系统的正确落点

[REA作者仓库](https://github.com/morluto/rea)的定位是对应用、运行行为和原生二进制开展逆向分析。这里借鉴其“有范围的检查工具＋Agent假设＋可追踪实验”的组织方式；没有证据把REA本身称为任意神经网络语义的自动读取器。

Hepta的系统应以数学合同作为中间表示：模型和数据来源、可编辑切片、归一化与单位、状态语义、合法动作、消费者关系、目标与保护域、期望效果、成本和恢复目标。Agent在此基础上调用检查、局部可行性分析、参数程序、原生执行和完整质量验收。

实际权重矩阵通常存在神经元置换、缩放及分布依赖等不唯一表示。只给一堆数值而缺少forward、normalization、输入分布与目标，无法可靠指定“第几个数字表示Reset”。本轮源码审计就发现多个同名Reset和Call/Put实际属于不同计算图；缺失通路或错误效用单位应首先修正合同，不能靠训练损失下降掩盖。

## 5. 解析结构与全局目标的结合

对固定eta的有限DAG，Bellman差可沿轨迹相加得到访问概率加权regret。本轮将它转成固定159维空间中的凸hinge上界，且独立重放完整路径验证恒等式。但其八个端点／射线方案仍全部超出calls预算，说明单一支持值surrogate不足以满足多个硬预算。

继而沿三路Continuation Q的共同负bias方向，利用“同一路径更早停止”证明调用单调性，枚举精确动作切换，并以实际完整PMF筛选mean、CVaR、calls和J。第二批512世界中，teacher-occupancy direct/Adam加偏置的两个方案通过各域经验预算；旧未加权direct仍失败。这是用结构定位目标错位并编译小范围编辑的实证。

这里的J是明确固定的研究代理 `E[R]-CVaR95/4-E[calls]/100`。它不等同于项目中所有递归NDU合同；CPU秒也不能未经价格／效用换算就从J中扣减。全159维最优、一般FBSDE目标、跨law硬约束和真实编辑成本都需要各自的理论与执行证据。

同分支[两步33维belief alpha-value编译](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/635d94a26f248075e8c0a20566f339b39c0b9d68/research/wsp_weight_space_20261225_7b12/neuron/alpha_value_v2)已在Colab完成1029个alpha向量、105个belief检查、490个合法动作精确Bayes匹配，并把巨大有理系数转换为Q48外向区间。这提供另一种可编译的解析价值表示；它只覆盖固定两步，不等于完整时域多预算全局最优。因该并行Colab执行成功，本轮早先某次staging失败也不能被泛化成“Colab不可用”。

随后读取的[全六步 factored-value v2 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d37d0b7e951a25f829c64b7424774a11b970ee68/research/wsp_weight_space_20261225_7b12/neuron/factored_value_v2/RESULTS.zh.md)必须保留失败状态：原12个检查只完成2个，第三个在规范化Bayes的有理数运算中超出预算。已完成两例的十个值与独立路径完全相同，但498.883535556 CPU秒不能计为12例通过。图含396个费用扩展节点、437条边，保存15,841个Q48外向区间标量；精确中间量达到13,624 bits。该结果定位的是有理数计算开销，不能把未完成的域判为已验证。采集后的Colab租约已释放，后续共同分母整数化是独立版本工作，本文未冒称已完成它。

## 6. 当前采用准则

优先选择语义明确、修改范围小、可回滚且能直接验证任务性质的编辑。保存生成程序与源身份，重执行时根据新checkpoint重新计算；对于局部不可行、格式未覆盖、状态不充分、预算失败或统计证据不足，planner应输出具体原因。质量比较必须包括真正父策略、匹配训练、数据／结构消融、分域结果和全部失败成本。

“无原模型BP”已经在本轮若干路径上实现；“GPT能普遍理解并最优修复整个实际模型”“所有风险和市场收益同时改善”“所有执行链完全HIA原生”仍不能由现有实验推出。工程推进应逐项闭合这些具体条件，而不是把一个成功的解析算子或小网络例子当成端到端完成。

## 7. 最新基准数字的分母审计

同分支[WEBench固定数据审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d37d0b7e951a25f829c64b7424774a11b970ee68/research/wsp_weight_space_20261225_7b12/literature/webench_v1/README.zh.md)核对作者commit `93c7c9ec800ac1bccdef7553af533ec3d713a519`，作者脚本与独立SQLite重算的11张表一致。作者已计分范围为1,218/1,461，约83.37%；已构造网络为478/478，phototrained网络为593/819。Repair为84/138，Edit为38/58。若把158个未计分失败一并纳入相应失败分母，则为1,218/1,619，约75.23%；这属于明确改变纳入规则后的敏感性分析，不能冒称作者原主分数。

这里没有重跑任何GPT、神经网络或权重编辑。记分核验仅用0.11477 CPU秒。构造网络上的满分与训练网络上的结果差异，支持Hepta首先利用已知解析结构和限定可写子空间；它不证明读取任意大模型权重即可无训练修复。底层作者数据采用CC BY-SA 4.0，代码MIT，作者为Ali Sharifi-Zarchi与Amir Bahmani；本报告只给来源与少量汇总，不复制完整数据表。
