# Weight-Space Programming / REA 一手证据复核（2026-12-20）

本文件由公开论文、作者项目页与官方仓库核验形成。这里没有把既有 WeightCode SCAN 九臂、WeightLoop 18 测试或 wsp-toolkit 基础运行重复算作本轮新复现。主工作区离线后，本副本暂存 rog:/tmp/hepta-wsp-ef9a-hcsn/literature_review.md，待主代理归档。

## 近期增量及日期核验

截至本次检索，未核验到 2026-12-18—20 提交的新 WSP 一手方法。搜索结果中的 Dec18 更新时间主要是索引页日期；arXiv 原始记录仍为 Dec16/17 v1。Dec19 的 WISP 笔记是二手解读，不能当新论文。这个结论是已查范围内的“未核验到”，不是穷尽性不存在证明。

- [WISP](https://arxiv.org/abs/2612.29333)，Dec17；[作者项目页](https://um-arm-lab.github.io/wisp/) 截止本次仍写 Code · Coming soon。VLM 根据 rollout 之间的图像、传感器轨迹写小型神经控制器。执行网络用传感器闭环，20 Hz；六个实机任务开发用 2–13 个 rollout。与从已有大型模型定位修复权重不同，它主要是小型策略合成。没有官方可运行代码，不能宣称已经复现其机器人结果。项目页 web ref: turn984094442view1。
- 新补充：[Weight-Space Programming of Reusable Neural Representations for Human Activity Recognition](https://arxiv.org/abs/2612.28354)，Dec17 10:31 UTC、v1。七种架构、六个 HAR 数据集、五个标签预算，LLM 以确定性公式构造 encoder，随后训练线性/非线性 probe 或微调。**仅 encoder 构造不使用传感器预训练，最终分类器仍拟合。** 可迁移的是“结构知识→确定性特征电路→常规读出”的分工、架构匹配对照及权重排列干预，不能把收益归于全部流程无训练。作者给出 [WSP-HAR GitLab release](https://gitlab.di.unimi.it/ewlab/public/wsp-har)，声称公开七种 encoder 构造器/checkpoint、划分与分析代码、六份原始权重提示；GRU 的原始提示未恢复。本次 web 打开 GitLab 失败，因此下载可用性、代码许可证未独立确认；不能记已跑。论文说明 downstream 测试是相同参与者群体的后期录制/时间块，尚未证明 unseen-participant 泛化。refs: turn874072913view1, turn205596988view3, turn984094442view0。
- [Beyond Training in Human Activity Recognition](https://arxiv.org/abs/2612.29121)，Dec17 16:48 UTC v1。四数据集上，所测传统训练即使用 10% 训练数据仍优于 WSP。每个 WSP 实验报告 17.7–24.3M tokens、39–62 分钟；3.3–50 kWh 为估算，非电表实测。ref turn205596988view0。
- [Tool Use and Reasoning are Key…](https://arxiv.org/abs/2612.27474)，Dec16 19:57 UTC v1。14 个 30B–550B 开放权重模型没有一个全面胜任所有 WSP 任务；工具、推理训练和大 token 预算很关键。ref turn205596988view1。

## 可运行的原始成果与适用边界

| 工作 | 原始来源和已核验许可证 | 对 Hepta 可复用的内容 | 边界 |
|---|---|---|---|
| Sparks of WSP，Nov2 | [作者文章](https://rikiyat.github.io/blog/weight-space-programming/)，[原始日志](https://github.com/RikiyaT/lm_understand-logs)；脚本 MIT，日志/数据/网络 CC BY 4.0，第三方 MinAtar 另有 GPL | 读矩阵、提出机制假设、有限 forward 反馈、生成确定性修改 | Qwen3.5-0.8B 的循环方向修复是特定推理设置下的退化修复；原基线不能当一般训练水平；日志不包含早期提示探索 |
| WeightCode，Nov19、v2 Nov26 | [论文](https://arxiv.org/abs/2611.25476)，[官方代码](https://github.com/Gen-Verse/WeightCode)，MIT | 保存可重跑的 p(W,I)，重新读目标 checkpoint 后算补丁；独立模型迁移、旧能力保护 | 严格主协议排除标签驱动求解器拟合和有限差分搜索；本轮 HCSN ridge 不应冒称严格 WeightCode。官方 SCAN 约10MB、无需GPU/API；此前已跑，不重复报新成绩 |
| WSP Standard Library，Dec14 | [论文](https://arxiv.org/abs/2612.22773)，[wsp-toolkit](https://github.com/Exorust/wsp-toolkit)，MIT | 9 工具/34 数值函数，inspect/forensics/rank1/head patch/check patch；CLI、MCP、SDK 共用确定性核 | 静态代数工具无内部 forward 不等于整个工作流无 forward；分布式语义电路和未知激活几何仍是失败来源 |
| From Diagnosis to Repair，Dec9 | [论文](https://arxiv.org/abs/2612.14947)，[仓库](https://github.com/FabSchmeiss/FromDiagnosisToRepair)，Apache-2.0 | bias-only、no-bias、相同可写层的局部 Adam 与零编辑对照；检查解释是否真能因果预测 | 146/147 个接受编辑在输出层；成功调输出不证明修复 body 成因 |
| WeightLoop，Nov5、v2 Nov14 | [论文](https://arxiv.org/abs/2611.07319)，[仓库](https://github.com/limengran98/WeightLoop)，MIT | 可重用编辑代码、反馈和交叉验证 | 包含数值拟合，不是完全无训练；已有18测试不可重复统计 |
| Knowledge or Memorisation?，Dec16 | [论文](https://arxiv.org/abs/2612.26234)，[仓库](https://github.com/lusob/wsp-automl)，MIT | named/blind、简单规则+logistic、蒸馏学生，对齐LLM语义先验和成本 | 9 个新数据任务上的语义收益 Holm 校正 p=.086；不可把未校正统计当稳健证明 |
| CoreTab，Dec1 | [论文](https://arxiv.org/abs/2612.01168) | 小稀疏 ReLU 规则编译；只部署网络 | 训练数据可见、构造不拟合；与 TabPFN 的 CPU/GPU 推理比不能直接推论生成成本或 NDU |
| WeightBench，Nov13 | [论文](https://arxiv.org/abs/2611.18553)，[仓库](https://github.com/Aayush-Marasini/WeightBench)，MIT | 42任务/5轨、前向预算、独立评估及作弊陷阱 | benchmark 分数不等于真实交易/控制效用 |
| iWSP，Nov13 | [论文](https://arxiv.org/abs/2611.18114) | 透明特征构造与脑编码评估 | evaluator 仍拟合 ridge readout |
| 独立复核，Nov16 | [论文](https://arxiv.org/abs/2611.21449) | 为“读懂权重”加入输入布局、机制未知和新游戏的分离对照 | 读输入布局成功不能冒称恢复机制；简单分类器可胜过构造网络 |

[REA / Reverse Engineer Anything](https://github.com/morluto/rea) 是 MIT 许可的软件逆向分析 MCP/CLI/skill 工作流，**不是一个已存在的神经权重优化算法**。适合迁移证据记录、工具调用和可追溯性，不应声称复现了不存在的 REA 神经优化器。

## 方法分轨与成本

A 轨：纯解析/语义编辑，不基于标签优化损失，也不以有限差分做代理梯度。B 轨：无反向传播但使用标签的闭式拟合，例如 ridge、受约束最小二乘、校准。C 轨：相同 checkpoint、标签、写集、选择预算上的梯度基线。本轮真实 HCSN 固定 body 的 ridge / 手写解析梯度 Adam 属 B/C 的同目标求解比较，不能证明 GPT 静态理解所有电路。

所有候选应计入 LLM 输入/输出 token、API 费用、模型 forward/backward、CPU/GPU时间、墙钟、失败候选、恢复和特征缓存成本。独立最终测试不反馈给规划器。必须区分无需目标模型梯度、无需目标模型标签、无需数值拟合、无需任何既有训练四件事。

## 六模块迁移：先证伪假设，再改权重

| 模块 | 首要可证伪假设 | 允许的候选编辑 | 不可宣称闭合的情况 |
|---|---|---|---|
| 状态表示 | 输入单位、次序、归一化或坐标不匹配，饱和和缺失历史 | 已知坐标的精确重参数化、保留域内低秩读出 | 所需信息不在状态里时，头编辑不能制造它 |
| First-Passage / Reset | 新旧移动框架、时钟、hit/release/age顺序错误 | 解析合法域内的边界/门控编译 | 实现时序错误可能必须改算子；不能靠矩阵掩盖 |
| Call/Put 双通道 | 符号、通道交换、错误共享和抵消 | 精确符号/置换等价变换、通道约束 | 不可逆混合后的信息缺失 |
| Belief | 概率规范化、先验和更新时钟 | 温度/bias、概率单纯形投影 | 不可辨识 regime，缺观察不能靠校准恢复 |
| Continuation Q | discount、终止mask、成本与bootstrap契约 | 固定表示上的受保护残差头 | 数据覆盖不足或目标本身错误 |
| NDU | 局部损失与全局成本/风险效用错位 | 已定义目标下的可行约束投影与联合候选 | 没有目标契约、缺状态或不可达全局最优 |

## 原生 HIA 子系统的可执行设计

确定性执行层负责 checkpoint schema/别名/有限值检查、受预算 probe、参数写集、解析约束与求解、完整重编码、端到端验证和原子提交/回滚。GPT 负责提出机制假设、选择干预、写编辑程序；接受决策不交给同一个已看过验证反馈的模型。WeightCode 式程序应绑定原模型/数据/算子版本，REA 式证据保留每个失败。局部解析正确与 NDU 实测改善都必须成立；只改90参数输出头不会修复冻结的76参数状态体。

## Web 引用定位（主代理引用前重新打开来源）

- REA: turn547878686view1
- 原始 Sparks: turn315446004view0, turn315446004view3
- WeightCode: turn547878686view2, turn315446004view2
- wsp-toolkit: turn805401236view0, turn805401236view3
- From Diagnosis: turn804584408view2, turn601847857view1
- WeightLoop: turn654652289view0, turn601847857view2
- WISP Dec20复核: turn984094442view1
- HAR 表征新补充: turn874072913view1, turn205596988view3, turn984094442view0
- 日期复核: turn205596988view0, turn205596988view1
