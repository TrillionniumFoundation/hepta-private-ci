# Hepta Weight-Space Programming 文献与方法核验

核验日：2026-12-21（用户时区 America/New_York）。本文件是研究分工笔记：文献和公开代码已读；本分工已完成 WeightCode 官方 SCAN 程序的真实原样重放、全部六个固定张量子集消融及零新增前向的测试输入交集审计。参数身份和论文指标精确匹配，但发布程序探测过 299/2568 新测试输入与全部 1000 旧测试输入，不能称测试输入从未暴露。另实跑 ALTER 官方小矩阵代数检验，通过；没有复现机器人任务性能。本分工没有运行 HeptaTrader 实际 checkpoint。作者发布数字与本次运行数字必须分栏。

## 1. 核心结论

直接编辑最值得尝试的对象，是已有能力被可识别的表示错位、输出偏置、门控/重置故障或错误目标遮蔽的模型。Hepta Neuron 的解析算子和明确模块边界能减少搜索空间，但局部数学正确不能推出端到端回报提升。编辑必须针对实际失败轨迹、校验可表达性，并由冻结的端到端任务验证。

最新证据支持三条互补路径：用激活与因果干预诊断故障后做稀疏方向编辑；把可表达的计算安装进闲置或低利用单元；让 Agent 写可复用的数值编辑程序，并在新 checkpoint 上重新计算补丁。第三条通常更工程可行，需明确闭式拟合、有限差分与训练之间的界线。

主代理已用 [REA 官方说明](https://github.com/morluto/rea/blob/main/docs/rea-guide.md) 核实：此处 REA 指 Reverse Engineer Anything，是 MCP、CLI 与工作流 skill 组成的软件检查工具。HeptaRuntime 已有 `docs/rea-native/UNIFIED_RUNTIME.md` 及隔离的 Rust REA parser。因此用户是在要求工具架构类比；REA 不是本笔记中的 WSP 论文缩写。本研究限神经网络权重与证据工作流，不调查无关安全机制。

## 2. 最新主来源及实际边界

| 来源 | 可核验日期/版本 | 与本项目的关系 | 重要边界 |
|---|---|---|---|
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | 2026-11-02，作者技术博客，非顶会录用论文 | 定位导致推理循环的 MLP 方向，再直接修改少量权重 | 作者 Qwen3.5-0.8B 实验编辑两层共 131,072 参数（0.016%），MATH-500 7.9→48.1；使用激活、练习题与最多 50 批前向反馈，并非只看权重。Gemma 3 270M 未获得明确提升。 |
| [WeightLoop](https://arxiv.org/abs/2611.07319) | v1 11-05；v2 11-14 | 固定编辑器利用累积实验反馈重算参数修正 | 作者报告四个科学预测器误差下降 5.10–18.56%。公开多层编辑器包含中心有限差分；不能称完全不用梯度信息。 |
| [HypoLoop](https://arxiv.org/abs/2611.23718) | v1 11-18 | 根据反馈修订可编辑位置和残差加权方案 | Agent 规划与数值求解分开；包括 native optimization，不是通用手写权重。 |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 11-19 可检索版本 | 保存可复用的权重程序，而非只保存一个数值 diff | 原程序在兼容新网络重新测量并重算。作者报告 SCAN 257 参数编辑、新命令 0→99.8%，旧能力保持；8 次检查、数据隔离、保留门槛是关键实验条件。 |
| [Robot targeted repair](https://arxiv.org/abs/2611.31715) | v1 11-24；v2 11-25 | 近静默神经元检测卡住状态并输出明确纠偏 | 适用于故障可由激活识别、纠正动作可明确指定的情况；报告约 0.0002% 参数编辑，并包含随机/反向控制。 |
| [Weights2Fix](https://arxiv.org/abs/2612.05434) | v1 12-03，投稿中 | 有损、漂移或压缩模型的维护和回放 | 作者报告修复 131 个受损网络中的 73%，健康训练充分网络提升很少。 |
| [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947) | v1 12-09 | 强数值对照、真实源 checkpoint、修复集/验证集/测试集隔离 | 仓库有伪逆、ridge、局部 Adam 与 QP。准确指出原因与修复成功不同；必须报告全部失败及 abstention。 |
| [Tool Use and Reasoning](https://arxiv.org/abs/2612.27474) | v1 12-16 | 工具辅助比裸权重文本更符合实用系统 | 14 个 30B–550B 开放模型没有一个全面强；工具、推理与 token 预算显著影响结果。 |
| [Beyond Training in HAR](https://arxiv.org/abs/2612.29121) | v1 12-17 | 成本审计的直接反例 | 文中传统训练即使只用 10% 数据仍胜过 WSP；作者给的 WSP 能耗是估计值，不能当现场实测。 |
| [Turing replication](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights) | 2026-11 工作笔记 | 读权重能力必须经反事实检验 | 复现小网络写入，但发现解释多来自输入层布局/程序编译；不能据此声称理解全部内部电路。 |

补充反事实研究 [Extinguishing the Sparks](https://arxiv.org/abs/2612.07194) 保留输入/输出边缘特征并改变中间计算，出现自信但错误的行为判断。其页面给出的提交日期与编号月份不一致，引用时保留 arXiv ID、实际访问版，不自行校正日期。该工作仅审阅已发布 Qwen 记录，未独立复现 Qwen 实验。

### 原始 Qwen 日志的成本和精度口径

作者 `exp8_math/README.md`（blob `9232f3da94a9fa6d6b9bc83eef7c8766e48120e5`）把 50 次 passes 明确定义为最多 512 个问题生成或 1024 段文本教师强制读取的一批，而非 50 个样本。最终 p50c 有 158 turns、80 次 Python 运行、20.3 小时墙钟，其中 4.7 小时是服务不可用等待。目标权重发布时转为 BF16；131,072 个触及参数中，130,188 个在舍入后实际与源模型不同。报告编辑成本必须保留这些区别。

### 旧 Hepta SCAN 复现状态核验（本次新增现场读取）

desktop 已有 2026-12-15/16 的 WeightCode SCAN 工作目录。`wsp_weightcode_scan_fourcpu_20261216_5177_v1/attempt/WORKER_RESULT.json` 记录原程序在 300 秒墙钟限制被停止，stdout 停在第 3/4 步；不属于已完成论文复现。其源 commit 与本次核验的 `297c24db...` 相同。另 `profile512...` 只对一个 512 条输入块计时：单线程 12.158 秒，四线程 19.620 秒。发布程序在全部 jump-free 语法命令上计算输出间隔，解释了原 300 秒时限的压力。这些是过去的实际记录，不是本次新跑指标。

### 补充检索：截至 12 月 21 日的最新关键进展

| 主来源 | 精确版本日期 | 本项目应吸收的结论与限制 |
|---|---|---|
| [ASPIRE](https://arxiv.org/abs/2612.29914) | v1 2026-12-18 02:40:42 UTC | G-Schur 用固定校准激活与输出权重，求腾空一组通道的最优局部补偿，再安装条件规则。所证最优性限固定局部二次目标；21 项实验不都免训练，3.28×部署加速分支有 AdamW 蒸馏。下游敏感度可以用 Jacobian，不能整体等同纯前向。作者[项目页](https://nju3dv-humanoidgroup.github.io/ASPIRE/)本次未发现代码下载链接。 |
| [Can WSP Replace GRPO?](https://arxiv.org/abs/2612.25872) | v1 2026-12-16 04:28:34 UTC | 5 模型×4基准分离格式恢复与内容改进；已可解析问题上，WSP 仅 1/20 设置显著改善，GRPO 12/20。约束解码可匹配许多 WSP 增益。本文的具体任务与编辑协议限制了外推，不能推成所有解析编辑均无效。作者[代码](https://github.com/Day333/wsp-vs-grpo)。 |
| [ALTER / Learn, Then Edit](https://arxiv.org/abs/2612.16706) | v1 2026-12-10 13:03:37 UTC | 先用梯度 LoRA 学新技能，再以闭式输入侧映射压低旧任务的更新响应；不是免训练学会全新任务。作者明示给定同一 practice rollout 的简单规则选强度可与 Agent 相当。固定源码 `770e482888011db216801645a3971f4627831254`，已核查 operators 与 ridge_path。 |
| [NeuralOS](https://arxiv.org/abs/2612.11933) | v1 2026-12-07 19:03:07 UTC | 删除历史中间程序后，后继编辑必须基于恢复后的状态逐个重算并重新经过准入；写位置不重叠不能证明无依赖。相同数值环境下比较参数字节、所有权与准入结果。论文有执行入口描述，本次未定位可访问的完整发布仓库。 |
| [FWSP](https://arxiv.org/abs/2611.34612) | v1 11-25；v4 2026-12-07 17:24:11 UTC | 四类解析编译：异常值/行范数、投影/秩一门控、矩匹配、多源加权 ridge。冻结表征的目标投影残差给出头部编辑不可消除的拟合下界。论文所列 `synsis/weight_space_programming` 在本次 GitHub API 两种入口均 404，网页亦不可访问，因此只确认论文公式，未声称作者代码可复现。 |
| [Theta](https://arxiv.org/abs/2612.25075) | 技术发布 12-08；arXiv v1 2026-12-15 18:37:40 UTC | 训练过的权重 VAE、潜空间梯度优化，应归为学习型权重空间模型。作者 ResNet-50 重建/10次refine 为60.4/67.4%，原模型76.3%，不是解码即提升。核查 repo `e389fc60f3961e72bec04a58a647c07d8971f879`（12-18）；有 Colab notebooks。自定义 LAPE 示例调用远端 embedding，不能直接拿私有结构照搬。 |
| [Autonomous Driving WSP](https://arxiv.org/abs/2612.19363) | v1 2026-12-11 20:36:09 UTC | UniAD 开环误差降9%未转化为闭环驾驶改善；在闭环编辑后能改善相似交通类型，但跨不相似类型转移失败。这比单看拟合误差更贴近 Hepta 的局部正确/收益不足问题。 |

### 本次真实复现：WeightCode SCAN 与 ALTER 代数

完整证据见 `weightcode_scan_evidence/README.zh-CN.md`。SCAN 从 0/2568 到 2563/2568（99.8053%），旧任务仍 996/1000；257 个参数，规范化子参数 SHA-256 与作者一致。六项子集 E、W、bias、E+W、E+bias、W+bias 的新组合准确率分别为 0%、0%、23.3645%、0%、79.5950%、26.5966%，全部旧任务仍 99.6%。两模型计算进程共 47,372 行前向、487.380 秒；零 LLM 调用、零梯度步。保留以前 300 秒失败，完整输入暴露审计也在证据中。

ALTER `examples/minimal_ridge.py` 在固定源码、Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0、单线程环境真实运行 0.666 秒，exit 0。稠密最优解与 BA′ 的误差 6.27e-13；梯度代数残差 2.53e-14；广义特征路径最大误差 2.94e-10；守护子空间残差 5.96e-15。全部官方检查通过。这是随机小矩阵公式校验，**不是**机器人 checkpoint、600 episode、闭环收益或无训练能力获得的复现。证据位于 `alter_algebra_check/evidence/`。

## 3. 已核验公开代码与可复现入口

| 仓库 | 当前核验 commit | 入口与限制 |
|---|---|---|
| [RikiyaT/lm_understand-logs](https://github.com/RikiyaT/lm_understand-logs) | README blob `63404d03e357ad223fe971740919e221d6297215` | `exp4_fix_car` 与 `exp8_math`；已公开完整报告实验日志、最终编辑和应用脚本，但早期提示试跑不在发布集。Qwen 最终权重另有作者 Hugging Face 模型。 |
| [Gen-Verse/Weight-Intelligence](https://github.com/Gen-Verse/Weight-Intelligence) | `297c24db4b63c09a78d3552ac5f90865eaf95c9a` | 原 WeightCode URL 重定向至此。`uv run weightcode reproduce scan`，作者称约 10 MB、CPU、无需 API，重建真实 SCAN 程序并核对字节等同。需下载 HF 数据与指定版本 SCAN。 |
| [limengran98/WeightLoop](https://github.com/limengran98/WeightLoop) | `cbd76b57e6ecfc0be0fda3c797146cb06e82f7be` | NumPy 编辑器、18 项单元测试、源表回放；完整科学任务需原数据、骨干、预处理与划分，跑 demo 不等于科学任务复现。 |
| [FabSchmeiss/FromDiagnosisToRepair](https://github.com/FabSchmeiss/FromDiagnosisToRepair) | `76a4b00513e4d1abb55794efd6617ce3dbd22168` | `python -m scripts.reproduce` 仅回放发布记录。真实数值实验入口 `scripts.study`，含源 checkpoint、MNIST/Fashion-MNIST 校验与划分、编辑、评估。 |

**必须避免误报**：WeightCode 的 `programs/resnet18-ridge-head/program.py` 明确标注只是示例，不是报告论文程序。运行这个示例不能称复现 WeightCode 的论文效果。ImageNet reproduce 默认只读 500 张预编辑网络结果，不重跑编辑器；SCAN reproduce 才重执行发布程序。

### WeightLoop 代码核查

`weightloop/functional.py` 的输出分支在固定 128 维 ReLU 表征上做有尺度和信赖域的 ridge 修正。多层分支先用 32 个随机正交方向作中心有限差分，再对隐层 bias 与输出权重分两段拟合。`selection.py` 对反馈折交叉验证，以排名损失和效用筛选，再在全部反馈上重拟合。实现允许保留原模型。

含义：该程序可以省去重复深层反向传播，但不是“不使用数据”或“模型自己看懂所有权重”。迁移到 Hepta 应按实际模块推导，不能复制固定维度和随机子空间就宣称 native Hepta 研究完成。

### HypoLoop 的梯度边界

进一步打开论文 §3.4（https://arxiv.org/html/2611.23718v1）后可确认，其两类求解器分别是原模型附近的局部线性响应与直接通过原网络的 Adam 优化。后者明确使用梯度训练。因此 HypoLoop 适合作为“Agent规划位置与目标、求解器执行、验证后部署”的架构参照，不能整体列为无需梯度的实验臂。公开仓库当前 commit 为 `6d3f856e68830082d6bf06d60f9731c550a44459`。

### 修复论文代码核查

`review_followup/methods.py` 用最低召回类别诊断目标行；先算真实特征和 logits，再构造目标 margin residual，做全部行或单行 ridge/伪逆修正。Adam 使用相同可编辑行/层，QP 保护原来正确的非目标样本。文件检验序列化后约束和字节等同；QP 可失败，应当拒绝而非强行保留。

## 4. 方法术语与公平比较

| 类别 | 更新怎么产生 | 是否反向传播 | 应报告的成本 |
|---|---|---|---|
| 手工/Agent 符号权重编程 | 从已知计算直接构造参数 | 不需要 | Agent token、推理时间、验证前向 |
| 固定特征闭式编辑 | ridge、伪逆、统计校准 | 不需要 BP；仍是数据拟合 | 特征前向、线性代数规模、条件数 |
| 零阶搜索/有限差分 | 候选比较或响应近似 | 不反传，但利用目标查询/导数近似 | 所有前向样本、候选、失败调用 |
| 学习型编辑器 | 训练好的编辑网络输出更新 | 编辑器预训练常需梯度 | 训练编辑器的摊销成本及每次编辑 |
| ROME/MEMIT | 定位后求目标向量，再求权重更新 | 常含目标值优化 | 不能仅因最终矩阵解闭式就称全流程无梯度 |
| MEND | 学习变换微调梯度 | 明确依赖梯度 | 编辑器训练+编辑反传 |

已核验历史主来源：[ROME, NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html)、[MEND, ICLR 2022](https://openreview.net/pdf?id=0DcZxeWfOPt)、[MEMIT, ICLR 2023](https://openreview.net/pdf?id=MkbcAHIYgyS)。这些方法是比较背景，并不自动适配时序交易模型。

## 5. 面向六个 Hepta 模块的可检验编辑假说

以下是研究设计，未宣称已在目标 checkpoint 上观察到这些缺陷。

| 模块 | 必须先记录的行为 | 候选编辑 | 严格反证/对照 |
|---|---|---|---|
| 状态表示 | 特征单位、训练/推理归一化、因果时间戳、饱和率、有效秩 | 将已知仿射输入坐标变换吸收进第一层；低秩表示修正 | 同一变换在输入侧实现应与权重补偿函数等价；随机等范数补丁不能复制收益 |
| First-Passage/Reset | 穿越时刻、边界命中、reset 后状态、终止标记 | 明确错误门控和偏置修复；解析边界参数校准 | off-by-one、符号、费用或序列重放 bug 应修代码；权重不能补偿不可能观测的事件 |
| Call/Put 双通道 | 条件响应、置换、符号反转、相同幅度的正负冲击 | 对称参数投影；共同项/差分项分解；有数据的分支局部修正 | 单边收益提升不能掩盖另一边退化；分别保留共同与差分编辑做消融 |
| Belief | 概率和为一、校准、极端状态、转移预测 | 简单可解释的 bias/temperature 校准或封闭映射 | log-loss、Brier 与端到端收益并列；对测试概率标签拟合属于泄漏 |
| Continuation Q | terminal mask、折扣、Bellman residual、行动覆盖 | 冻结表征与目标网络后的 ridge Bellman/readout 编辑 | 同行/同层 Adam、拟合Q与实际回报分开；目标由当前编辑自身变化会破坏闭式性质 |
| NDU 价值控制 | 风险项、费用、预算、约束活跃度与实际收益分解 | 约束投影、局部可证明的线性/二次目标解 | 价值头自报改善不能做验收；固定外部环境回报与尾部风险是必要独立检查 |

## 6. 推导与可执行接口建议

固定特征矩阵 H（n×d）、目标残差 R（n×m）、保留样本特征 H_p，考虑

`min_D ||H D - R||_F^2 + beta ||H_p D||_F^2 + lambda ||D||_F^2`。

lambda>0 时正规方程给出唯一解

`D = solve(H.T H + beta H_p.T H_p + lambda I, H.T R)`。

这是固定表征、固定目标下的精确解。它不证明改变全部网络后的 NDU 全局最优，也不保证未见分布保持。可按合法参数空间 E 写 `delta=E a`，将支持集、对称性或零空间保留约束纳入参数化；病态情况下应使用 QR/SVD 或报告数值条件，不能直接显式求逆。

若旧输入坐标与新坐标满足 x_old=A x_new+c，第一层 y=W x_old+b 可精确改为 W_new=W A、b_new=b+W c。只有变换可表示、后续路径输入一致时才有函数等价；这是有证明的补丁类型，可优先实施。

对于线性 Continuation Q，若策略 pi、特征 phi、终止标记 d 均冻结，可构造 `psi_i = phi(s_i,a_i) - gamma_i*(1-d_i)*phi(s_i_next, pi(s_i_next))`，对 `Psi*w-r` 作有保留约束的 ridge。这是固定策略线性 Bellman residual 的精确参数问题。如果 `max_a Q` 随 w 改变、belief/reset 会因编辑改变未来状态，或 NDU 按新策略重新分布，就必须重新模拟和验证；不能把这一步闭式解称全系统全局最优。

FWSP 的冻结表示限制可以变成停止无效头部搜索的检查：令 `H_tilde=[H,1]`，目标 Y 在其列空间之外的残差为 `||(I-H_tilde H_tilde^dagger)Y||_F^2`。这是无约束仿射头最小拟合误差；加入支持集、范数和保留约束只会进一步限制可行解。若该量已经过大，重复优化同一个头无法消掉这部分误差，应检查状态是否混叠、扩展可编辑支持或更新表示。这个诊断只说明固定样本与二次拟合的边界，不等同证明市场价值无法改善。

ASPIRE 的固定层通道腾空可作为原生编译器候选：校准激活 A、`G=A.T A/N`，保留 S、腾空 R，补偿为 `U=solve(G_SS, G_SR W_R.T).T`，更新 `W'_S=W_S+U, W'_R=0`；最小局部误差为 `tr(W_R (G_RR-G_RS G_SS^-1 G_SR) W_R.T)`。实现应解线性系统，不显式求逆；病态/欠秩时应使用声明的正则或伪逆。此式允许活跃但冗余的单元被复用；仍须重放整条 Hepta 状态链，检查 normalization 与共享消费者，不能把固定校准点的局部误差零写成全分布 NDU 保证。

ALTER 的低秩更新 `B A` 可按 `A'=A C_new (C_new+s C_guard+mu I)^-1` 抑制在保留状态上的响应。它精确优化固定矩阵的二次折衷；随 s 变化的单调性属于该拟合目标，并不保证闭环收益单调。一次广义特征分解可复用所有 s，避免为每个强度重复分解。本次真实运行已检验这个公式与官方实现的一致性，未把小矩阵检查称为机器人或交易模型效果。

建议 Agent 提交：`source_checkpoint_id`、源字节 hash、tensor 名和形状/dtype、因果失败假说、诊断样本角色、可编辑支持集、候选生成程序、旧值/新值或构造参数、数值误差界、预计受影响轨迹、固定验证协议。运行时返回独立候选快照，拒绝源不匹配、非有限值、形状/支持集越界、重复位置冲突和未通过预设验收的补丁。最终产物保留原模型哈希、候选哈希、编辑程序、前向预算和结果，失败自动返回原模型。

NeuralOS 给回滚加上第二层要求：若仅拒绝最新候选，恢复父快照足够；若撤销已经被后继程序观察过的历史编辑，就恢复未受影响的前缀，按原顺序重算存活请求，并重新生成依赖模型的证据及准入结果。只记录写入位置或从当前参数减 delta 不足以恢复该反事实状态。数值库、归约顺序、随机种子与证据生成规则也属于重放身份。

若训练任务仍在写权重，编辑必须针对一致性快照。验证通过后也应比较源版本；源已推进就重新测量和重算，不能把旧 diff 盲加到新模型。直接写入正在被 optimizer 更新的权重会令 Adam 状态与新参数不一致。对此要有明确编辑后 optimizer-state 策略或独立评估/部署工件。

## 7. 最低可信实验矩阵

1. 固定真实 checkpoint、数据版本、特征与费用定义，留出按时间区段且 purge/embargo 的外层测试。诊断/构造集、选择集、最终测试各自独立；一旦查看最终测试再选候选，则必须标为开发结果。
2. 原模型/no-op；解析规则直接在输出侧实现；解析规则编译进权重；等 L0/L2 随机编辑；反向编辑；同支持集 Adam；更大参数训练参照。所有分支都计入 Agent 推理、前向样本、数据、候选和 wall time。
3. 六个模块单改、全改、逐项撤销，并选预先指定的交互对（表示×Q、reset×Q、belief×NDU、Call/Put×NDU）。报告失败分支和保留原模型频率。
4. 先做机制反证：激活干预能否重现故障、替换模块是否移除故障、编辑方向反转是否反转效果。只有结果同变不能证明定位正确。
5. 同一市场/环境种子配对比较；以交易日或完整 episode 为统计单位，使用 block bootstrap，报告均值、中位数、区间、下尾风险、回撤、换手和费用后回报。避免把强相关 bar 当独立样本。
6. 在独立训练种子和之后 checkpoint 上比较“原程序重算”与“原 diff 复制”，分离方法迁移与一次幸运补丁。验证恢复后字节/函数等同。

## 8. 供主代理重新打开的浏览引用

- 原始博客：`turn701940708view0`、具体 Qwen 段 `turn913927724view5`。
- WeightLoop arXiv：`turn913927724view0`；HTML `turn988854409view5`。
- WeightCode：`turn701940708view1`；方法与预算 `turn988854409view1`；边界与有限差分 `turn988854409view2`；代码 `turn988854409view3`。
- HypoLoop：`turn991837015view1`。
- Robot targeted repair：`turn991837015view2`。
- Weights2Fix：`turn991837015view3`。
- Diagnosis：`turn913927724view3`；作者仓库通过 GitHub connector 已读。
- 最近两篇：`turn210311133view0` (12-16)、`turn991837015view0` (12-17)。
- 反事实控制：`turn988854409view8`；Turing `turn701940708view2`。
- ASPIRE：`turn104636599view0`、全文 `turn833436393view0`；局部公式 `turn724387964view2`，蒸馏范围 `turn580503732view5`。
- GRPO 对照：`turn833436393view2`，作者项目 `turn580503732view2`。
- NeuralOS：`turn833436393view1`、前缀重放与限制 `turn176911356view1`。
- ALTER：`turn459435626view2`，作者项目 `turn540091788view1`。
- FWSP v4：`turn459435626view0`、冻结表示范围 `turn652689283view3`。
- Theta：`turn540091788view3`；日期 `turn652689283view5`；官方项目 `turn459435626view3`。
- 开环/闭环驾驶差异：`turn104636599view1`。

主代理最终引用这些网页前需自己 open/search+find。每单一网页默认衍生摘要限 200 words；本文件按短摘要与自主设计分开，最终回答避免重复累计超过来源预算。
