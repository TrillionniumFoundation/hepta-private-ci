# 本轮新增 WSP 研究与官方程序复现

日期：2026-12-17（America/New_York）。本轮接续已有 WeightLoop 与 wsp-toolkit 复现，增加公开真实数据任务的程序重放、结构消融、传统学习器对照。这里的小网络结果不是 HeptaTrader 生产 checkpoint 的收益。

## 已完成：20 个作者程序的精确重放

来源：[Knowledge or Memorisation? Weight-Space Programming on Post-Cutoff Tabular Data](https://arxiv.org/abs/2612.26234)，2026-12-16；官方 [lusob/wsp-automl](https://github.com/lusob/wsp-automl)，固定 commit `bac252ee6ad0a9a13430c8e67477bdfb1eafd288`。本轮选择 FX 负对照与 river 正例、named/blind 两条件、5 个原始划分，总共 20 个已发现的权重程序。57 项上游源码/数据的 Git blob SHA1、SHA256 全部核验。原 preprocessing、split、Net、lib 和 build.py 均按字节保留。

**20 个 test AUC 和 accuracy 均与原作者记录完全一致，最大误差为 0。** 每个程序实际构造权重、保存并重读 checkpoint。每次只用 32 个训练样本；FX 测试 2,560 行，river 测试 2,172 行。

| 条件 | 作者 WSP | LogisticRegression | sklearn Adam MLP，64 hidden | 冻结 hidden 的解析 ridge | 32 次结构置换均值 |
|---|---:|---:|---:|---:|---:|
| FX named | 0.495539 | 0.497607 | 0.507760 | 0.491002 | 0.499917 |
| FX blind | 0.518526 | 0.514282 | 0.509733 | 0.519724 | 0.500368 |
| River named | 0.761197 | 0.563260 | 0.583002 | 0.737906 | 0.500116 |
| River blind | 0.652236 | 0.576799 | 0.572595 | 0.635336 | 0.499027 |

表内是 5 个划分 AUC 的描述性均值，划分相互重叠，不能当作 5 个独立实验来构造常规置信区间。LR 为原作者 `max_iter=5000`，MLP 为原作者 `max_iter=3000, random_state=split`，无 convergence warning。WSP 网络只有 20–368 个参数，架构与 64-hidden baseline 不同；严格同架构对照另外冻结在云上执行。

解析 ridge 是本轮新增诊断，固定 λ=.1、signed labels(-1,+1)、bias 不惩罚，只改最后线性层，没有测试集选参；正规方程残差最大约 1.98e-13。结构消融共 640 次：每个 weight/bias tensor 内重排数值，保持形状、数值多重集、Frobenius norm 与零值数；报告预定全部 seed1000–1031 均值，没有挑选测试最优 draw。

正例说明领域结构可以被编译进小网络；river 在置换后回到约 .5，支持其效果依赖具体电路结构。FX 条件没有提供稳定创造预测信号的证据。两者均不能证明任意 checkpoint 可被直接修好。

### 与 Hepta 端到端目标的关系

River blind 的 AUC=.652236，但默认阈值 accuracy=.709300，低于常量先验的 .735727；Brier=.213689 也劣于先验 .194636。解析 ridge 又把 Brier 改善到 .201053，同时降低 AUC。因而局部算子、排名、拟合误差和行动价值要分别报告，不能从一个指标改善自动推断 NDU 根收益改善。

本轮使用原随机行划分，是作者程序重放，不是重新让 LLM 发现程序，不是论文全套任务，也不是时间外推交易验证。重放耗时约 14.98 秒 CPU，不能把它当成编辑发现成本：原作者 20 个 agent 搜索记录合计 6.5862286 美元、1,047.2587 秒。

初版 accuracy 一项曾差 .00092081，因为 4 个 p=.5 样本在 `>=.5` 与原 argmax 的 class0 平局规则之间不同；改为 `>.5` 后完全一致。原记录保留于 `run_v1_tie_rule`，`PROTOCOL.json` 记录修订，没有改模型、数据划分或选参。两版 AUC 均已完全匹配。

证据：`SOURCE_MANIFEST.json`、`PROTOCOL.json`、`run/records.json`、`run/SUMMARY.json`、`run/EXECUTION_RECEIPT.json` 及每 run 的权重、预测和置换分数。代码 MIT；数据保留 `upstream/bench/fresh_data/README.md` 的 Open-Meteo/ECB 来源与许可说明。

## 最新原始研究：作者结论与本轮实测分开

| 研究 / 日期 | 结论与适用边界 |
|---|---|
| [Can WSP Replace GRPO?](https://arxiv.org/abs/2612.25872)，12-16 | 5模型×4任务的格式/内容分解：base已解析样本上WSP仅1/20设置改善，GRPO为12/20；应加入constrained decoding基线。其非thinking/greedy且允许embedding编辑的协议不同于MIT原探索，不能概括所有WSP。 |
| [Knowledge or Memorisation?](https://arxiv.org/abs/2612.26234)，12-16 | named/blind差异支持领域知识作用；直接预测、FeatLLM式规则与student蒸馏有竞争力。我们实际复现其两任务20程序，非整篇全部结果。 |
| [AstraForge](https://arxiv.org/abs/2612.21586)，12-14、v2 12-16 | 任务源码构造policy，每任务一episode闭环修复；固定初态的平均分门禁允许单任务退步，不能替代条件NDU保留。未重跑Atari/CW10。 |
| [FWSP](https://arxiv.org/abs/2611.34612)，11-25、v4 12-07 | forward-only解析编译与retention保护；冻结特征可达残差限制有用。论文给出的 `github.com/synsis/weight_space_programming` 本轮API/网页不可取得，未复现官方源码。 |

上述数字是作者报告，不能记为本轮实测。genui{"citation":{"refs":["turn108912064view0","turn108912064view1","turn108912064view3","turn108912064view2"]}}

| 新增研究 | 对 Hepta 的意义与限制 |
|---|---|
| [Scaler 1](https://www.alphaxiv.org/abs/2612.scaler-1)，12-13；[官方源码](https://github.com/WeightLabs/Scaler-1) | 编辑Agent自身经LoRA/SFT；252生成式heldout，solved112→151，gauge forensics5→14，但dynamics control10→7。平均提升不保证控制提升。编辑目标可无梯度，编辑器自身已训练。未重跑Agent；官方默认attention脚本与论文FlexAttention设置不同。 |
| [Sim-to-Real Policy Repair](https://arxiv.org/abs/2612.17806)，12-11；[官方日志](https://github.com/MinahilRaza/sim2realwsp_logs.git) | 少量部署反馈用于仿真偏移修复，启发输入/输出补偿与窄范围policy编辑；未重跑机器人/16种偏移条件，不外推交易表现。 |
| [Theta](https://www.weightspacelabs.ai/theta/)，12-08 | 权重latent编码、解码与refinement；主要优化包含梯度，可用于模型表征先验，不能当作GPT无梯度修好任意checkpoint的证据。 |

来源均为原作者发布。genui{"citation":{"refs":["turn165806924view0","turn611089500view3","turn165806924view2"]}}

[REA](https://github.com/morluto/rea) 的全称是 Reverse Engineer Anything，属于软件/二进制逆向MCP/CLI平台，可借鉴证据、定位和会话交互；它不是已验证的神经权重编辑算法。genui{"citation":{"ref":"turn893257070view2"}}

ROME/MEMIT/EMMET 的 preservation/memorization 框架可组织低秩修改，EMMET扩展等式约束到批量。但闭式weight update不等于完整流程无反传：AlphaEdit官方 [compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) 对latent delta使用Adam与 `loss.backward()` 生成target。genui{"citation":{"refs":["turn750917804view3","turn815804214view2"]}}

## 对 hia 原生子系统的设计推导

这里是由方法与实验边界推导的设计建议，不是已完成生产实现的宣称。令目标特征为F、保留特征为K、期望残差为R，N的列是K的精确零空间基。设ΔW=NZ，则KΔW=0。固定λ>0可直接求

\[
Z^*=(N^T F^T F N+\lambda I)^{-1}N^T F^T R.
\]

在λ=0的仿射受限类，最小残差由 `||(I-P_FN)R||` 给出。若该残差超过目标容差，应报告当前特征/可编辑子空间不可达，避免反复搜索相同类。该结论不限制所有无梯度方法：直接增添解析basis或修改上游电路也可改变可达空间。

近似零空间不能声称严格保留。若丢弃奇异值≤ε，可报告 `||KΔW||≤ε||ΔW||`，再传播下游误差界或执行真实Actor回放。Hepta可利用解析结构实施比平均MSE更强的约束：Bellman安全动作集、Call/Put符号关系、First-Passage/Reset质量守恒和条件化NDU保留。

最小编辑对象应同时携带：base checkpoint hash、参数坐标与shape/gauge、支持状态集、编辑公式/系数、local effect、保留证书、真实Actor回放、candidate hash与回滚目标。Agent负责语义假设和规划；算术、范围和接受/回滚由运行时核验。证明固定QCQP已最优，不等于证明NDU根收益已经最优。

## 同架构80run对照：Colab实际完成

20个作者架构各跑WSP初值与3个官方random_like初值，共80run。同32样本，NumPy float64 full-batch Adam200步，lr=.003，β=(.9,.999)，eps=1e-8，无weight decay；预定报告0/10/50/200步，未按测试选择epoch/seed。这是新同架构诊断，不冒充上游PyTorch float32逐位复现。

入口自带36次方向差分、forward一致性、首步Adam公式和80个保存重读检查。无用 `__future__` import按AGENTS.md机械删除，科学协议/AST未变，改动单独留证。公共freeze已推Git：`c1af481d7e0409cf10e0354e62a76d0eedb2ff79`，7个文件完整远端核验。

Colab transport 62,707B，内嵌26冻结文件，57上游文件按固定commit正常public raw下载，83输入执行前后逐项SHA/size核验；oneclaim、530秒child、600秒总限、错误日志与delivery.tar.gz均独立于科学逻辑。控制器plan job为 `1a28688aca1-774e-3a78`，实际execution job为 `1a2868a3529-774e-3a89`，collector job为 `1a2868b8d82-774e-3a9b`，provider adapter job为 `533c74a4-2466-4a5b-b9c0-6d8b539f5972`；稳定request为 `wsp2a7-postcutoff-samearch-20261217-v1`。实际执行完成并释放资源：科学执行6.7654秒、transport总11.0985秒；80run、36方向差分、全部checkpoint重读均通过，梯度最大绝对差4.416e-11。没有在本地重复运行80run。

下表全部使用**同一次Colab内的step0和训练结果**。WSP各条件为5个split均值，random为每split预定3初值的15run均值；不是按测试挑选最优随机seed。

| 条件 | WSP初始AUC | WSP+Adam10 | WSP+Adam50 | WSP+Adam200 | 随机同架构+Adam200 |
|---|---:|---:|---:|---:|---:|
| FX named | .495577 | .495803 | .494034 | .488702 | .494078 |
| FX blind | .518526 | .516799 | .514637 | .508006 | .508058 |
| River named | .760981 | .742270 | .709819 | .674874 | .571486 |
| River blind | .652437 | .638628 | .641318 | .621257 | .585524 |

| 条件 | WSP初始Brier | WSP+Adam200 Brier | 随机+Adam200 Brier | WSP训练loss：0→200 |
|---|---:|---:|---:|---:|
| FX named | .285113 | .351735 | .329727 | .580230→.377793 |
| FX blind | .312613 | .379096 | .333096 | .485642→.236888 |
| River named | .175319 | .228472 | .261730 | .301596→.066252 |
| River blind | .213689 | .246993 | .235480 | .283246→.088028 |

固定200步使四个条件的训练loss都下降，但测试AUC和Brier都恶化；这与32个样本上的过拟合相符。River的领域程序仍明显强于同架构随机初值训练，而FX没有呈现稳定超越随机预测的证据。该结论只覆盖预注册的单个Adam配方；不证明所有梯度法都会失败，也没有把LLM搜索成本、领域先验或超参搜索预算匹配为同等。特别是Hepta的价值安全约束训练与这里的二元交叉熵训练不是同一任务。

云环境为Python3.13.18、NumPy2.4.6、sklearn1.6.1；本地20程序精确重放环境不同。云内step0与本地记录的AUC出现微小差异，例如River named .760981 vs .761197，而accuracy/Brier在所报精度一致。完整预测回传后的只读审计确认：**20个模型的全部初始参数数组与测试label顺序相同；没有重跑forward或训练。** 47,320个概率字中9,512个发生数值变化，最大绝对差2.945e-14；分类阈值动作变化为0。跨类pair中91,585对的胜/负/平局关系改变，均处于原概率差≤2.432e-14的近平局范围。

独立Mann–Whitney计数以整数和Fraction重新计算全部AUC，与两个环境各自原始metric的最大差仅1.11e-16；因此保存预测的浮点位差及近平局排序已经足以完整解释观察到的AUC差异。Brier的最大差同为1.11e-16。本审计没有唯一确定上游差异来自NumPy、BLAS、CPU还是preprocessing路径；应保留环境信息，并以同平台内对照为主。原20程序“与上游完全一致”的结论只指其原记录环境。

执行来源：父任务保全的 `COLAB_SCIENTIFIC_SUMMARY.json`，其中含原始 `ENVIRONMENT.json`、`TRANSPORT_STATUS.json`、`same_arch/EXECUTION_RECEIPT.json` 与完整0/10/50/200的 `same_arch/SUMMARY.json`。完整云原件 `WSP_Postcutoff_Same_Architecture_Colab_20261217.tar.gz` SHA256=`b663d828d7d98cce43a82d45f118e9303c974184e472d16024f57415dcf9e8cc`。只读差异证据为 `prediction_rounding_review/RESULT.json`、`READ_LEDGER.json` 与 `METRIC_RECORD_CONSISTENCY.json`，没有改变冻结模型或训练结果。

冻结包 `FREEZE_PUBLICATION.json` SHA256：`c3706ac9cf5717fed48af469bb5d45f8c76a1322efbf91dc8a9f406ef7a32bb5`。runner：`c7f7ded5a16149e29556acfe31f8a97c660ca3396921526f186aee774b3eec8b`；protocol：`8cc69b8cbaa10caa84bedaac98d9bf50d39dee24f7b1b34b3b97943629861e6e`。
