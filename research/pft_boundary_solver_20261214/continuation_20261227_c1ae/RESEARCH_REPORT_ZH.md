# 输入—输出边界、参数场与 Hepta 去中心化训练：研究审计及本轮结果

日期：2026-12-27。研究基线为 `9c6a95edc220021af828db888ba555263b9cc29f`；首轮科学源码冻结于 `0cf32885d130afd83b7c44281ce7eda3e595da3f`。后续单线程诊断和跨宿主协议分别独立冻结，保持原始结果与各自计量范围。

## 一、结论与审计范围

**已知输入和答案，可以构造参数学习的终端目标，并在结构明确的参数块中直接求解或迭代求解满足边界的权重。一般大模型的全部历史权重，无法仅由一对文本端点唯一反推出。** Hepta Neuron、NDU 和 HIA 可以分别承担状态与局部计算、未来效用评价、数值实现与工件执行；高效去中心化训练还需要共同参数语义、可计算算子、真实任务收益和完整成本证据。

本轮发现并筛选了 37 个仓库条目，聚焦读取 PFT 当前论文、相关研究分支、Neuron/NDU/Cell、运行时、HIA 和训练代码。这是来源固定的专题审计，不代表对所有仓库逐行复核。已完成非线性 tanh 参数块的有效区域与局部边界求解，补充矩阵自由求解和非线性保护的全局化条件；此前只有协议的词表参数分片方案已分别完成同机和真实两宿主的固定 200 步训练。下文记录数学范围、实际执行及剩余目标。最新一次六仓 HEAD 复核窗口为纽约时间 2026-12-27 13:42:17–13:42:28；新增 HCSN 三尺度稠密事件骨干执行与 HeptaTorch 冷链接失败已纳入，具体版本和读取范围见 [最新来源附录](MAIN_LATEST_REFRESH_20261227_ZH.md)。

## 二、PFT 的边界究竟是什么

当前权威稿是 hepta-papers 的 `journal/jmlr` 提交 `da4625531ec6f317aaf05e4e8b8f50040b47a3b4`。Makefile 和复现说明均以 `source/main.tex` 为入口；75 字节的 `JMLR.tex` 只是兼容包装。旧版本“必须读取巨大展开稿”的判断已过时。[当前正文与来源说明](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/REPRODUCE.md)

论文中的完整训练状态和观测场为

\[
X_k=(\mathcal U_k,M_k,\mathcal C_k),\qquad
Y_k^h=\frac{H_k(X_k)-H_k(\bar x_k)}{\sqrt h}.
\]

这里包含权重、优化器记忆和抽样上下文；时间表示训练演化。给定监督对 \((x_i,y_i)\)，应先定义

\[
\Phi_D(\mathcal U)=\sum_iw_i\ell(F_{\mathcal U}(x_i),y_i)+\mathcal R(\mathcal U),
\]

再研究哪些训练动作降低未来成本。终端条件是 \(V_T=\Phi_D(X_T)\)，伴随边界是 \(p_T=\nabla\Phi_D(X_T)\)。标签提供损失的目标，实际终态、轨迹和导数仍需计算。[训练状态定义](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/02_framework.tex)；[有限步价值与伴随](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/03_analysis.tex)

当前稿针对指定递归系数族，在明确强制性条件下给出全局可解性定理与证明，并有 field 维度的 Riccati 求解、一阶干预及投影余项。它们可作为新算法的基础。系数已知时 FBSDE 解唯一，与未知模型参数能否由观测识别，是不同的数学问题。原稿本身就给出 attention 因子变换保持整个输入输出函数不变的例子；因此需要选择函数等价类、固定坐标，或明确最小改动先验。[控制求解](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/05_feedback_control.tex)；[参数对称性与观测几何](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/appendix/08_field_estimation_geometry.tex)

## 三、能够形成共享直接求解的结构

对固定表示、共同基准和共同坐标，若各节点观测满足 \(d_i=K_i a\)，带先验的共享解可写为

\[
a_*=(\sum_iK_i^TW_iK_i+\lambda R)^{-1}
(\sum_iK_i^TW_id_i+\lambda Ra_0).
\]

这里要求 W_i 为半正定权重，λ>0，且括号内系统正定（例如 R 正定）。各节点可汇总充分统计量，保留本地原始数据。精确硬边界还要求目标属于可达值域；稳定性取决于有效奇异值，低残差不能替代可辨识性。已有研究已完成这些线性结果、有限参数图的非二次边界势和路径误差推导，本轮沿用而不重复登记。[既有结果与未闭合项](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/REPORT.zh-CN.md)

这个解可以直接从一个明确的前后向控制边界问题得到。以确定性线性特例说明：令参数坐标满足 da/dt=u、a(0)=a₀，最小化终端平方误差与运行努力

\[
\mathcal J(u)=\tfrac12\|Ka(T)-d\|_W^2
+\tfrac12\int_0^T u(t)^TRu(t)\,dt,\qquad R\succ0.
\]

最优性条件是 da/dt=−R⁻¹p、dp/dt=0，以及 p(T)=KᵀW(Ka(T)−d)。联立即可得

\[
a(T)=\left(K^TWK+R/T\right)^{-1}
\left(K^TWd+(R/T)a_0\right).
\]

这正是上式 λ=1/T 的选择问题，展示了“由监督目标形成边界，再求一个共享参数场”的可执行路线。它是无扩散、固定线性表示的特例；一般随机 FBSDE、随权重变化的表示和未知网络系数需要各自的求解与条件。此解释不另计为新的线性理论成果。

本轮也完成带固定加性扩散的随机线性二次特例，而不把随机边界直接替换成确定性答案。设 da=u dt+Σ dB，原终端平方成本与运行成本不变，记 H=KᵀWK、b=KᵀWd、S=R⁻¹，则实际 FBSDE 为

\[
da_t=-S p_t\,dt+\Sigma\,dB_t,\qquad
dp_t=Z_t\,dB_t,\qquad p_T=Ha_T-b.
\]

其反馈解为 p_t=P_ta_t−η_t，其中 P_t=H[I+(T−t)SH]⁻¹、η_t=[I+(T−t)HS]⁻¹b、Z_t=P_tΣ。完成平方给出所有有限能量适应控制中的唯一最优性；最优终态均值仍满足上述 ridge 方程，但终态协方差是

\[
C_T=\int_0^T(I+\tau SH)^{-1}\Sigma\Sigma^\top
(I+\tau HS)^{-1}\,d\tau.
\]

因此有扩散时，“均值命中”与逐路径硬端点不同。标量固定噪声 σ≠0、控制成本 ρ>0、终端权重 λ 的最优成本含有 **(ρσ²/2) log(1+λT/ρ)**；令 λ→∞，可证明不存在使 a_T=d 几乎必然成立的有限能量适应控制。这个结论针对声明的固定扩散模型，并不排除无噪声、可控扩散、允许奇异控制或其他问题设定。完整 Riccati、状态转移、矩阵协方差、价值函数及硬端点证明见 [随机 LQ 边界附录](theory/STOCHASTIC_LQ_BOUNDARY_AND_WEIGHTS_ZH.md)。a₀ 是已知初始参数状态，文本 prompt 只通过 K、d 或损失进入目标；已知系数的最优过程仍不能提供未知大模型权重的唯一识别。

因此，项目可以把目标明确设为：在任务约束、保留要求与计算成本下，选出一个有效的新权重场。即使可行权重不唯一，固定先验或最小改动原则仍能定义一个具体解。真正需要验证的是该选择在未见任务上的收益，以及取得表示、导数、通信和求解的总成本。

边界选择还须固定信息条件。逐样本允许用目标答案生成独立控制，可以得到端点轨迹；面向未知答案的推理，需要把多样本约束落实到同一共享参数对象，并只消费推理时可获得的输入。端点目标、保留要求和外部效用应在共同版本中固定。统计量可归并说明所选经验目标的代数等价，泛化则取决于表示和数据条件。不同非线性 encoder 输出形状相同，也不意味着其坐标具有相同语义；合并需要共享表示或有效的坐标运输及误差条件。已有研究保留了未知非线性表示不可直接混合的反例，不能由一次分片求解绕过。

共享坐标还决定通信形式。观测行分片 \(K=[K_1;K_2]\) 的 field Gram 含跨节点项；参数列分片 \(K=[K^{(1)},K^{(2)}]\) 则满足 \(KK^T=\sum_jK^{(j)}K^{(j)T}\)。行分片 ridge 的参数 normal matrix 仍可相加。词表参数分片还需全局 softmax 最大值和指数和，不能把每个局部词表各自归一化。异质数据不破坏这些恒等式，但会改变目标冲突、秩和条件数。[词表分片目标与协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/PEER_OWNED_VOCABULARY_FIXED_STEP_ZH.md)

## 四、最新已有实验：有限边界成功，未见质量仍有失败

**真实输出头直接构造已经成功。** Pythia-14M 上用已有 backbone、目标及保护 hidden 构造新输出头，固定 64-token 提示的 greedy 输出命中指定八 token，32 个保护前缀的 argmax 均保持，backward、梯度与 optimizer 调用为零。新 16 篇文章在参数落盘后才读取，平均 ΔNLL 却为 **+0.0208048296**，最差四篇为 **+0.1282363073**，改善/恶化为 8/8；`endpoint_and_protection_pass=true`，`heldout_all_gates_pass=false`。这证明有限约束可执行，也保留了其迁移失败。[真实八 token 边界结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/direct_sequence_boundary_v1/RESULT_REVIEW_ZH.md)

随后 tail 阶段 A 对 full/bias 各做一次固定 L-BFGS-B，32/32 训练任务均改善。完整字段训练平均 ΔNLL 为 −0.0790012330，保护 KL 为 0.0006760510，梯度 L2 为 6.1321e−7；两族都通过事前资格门。系数与选择先提交，再读取阶段 B 新文章，没有按新验证结果重新拟合。[阶段 A 原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/task_tail_fit_v1/postrun/RESULTS_ZH.md)

新 16 篇文章的父模型 NLL 为 3.8555103244。下表负值表示改善，三行使用同一队列：

| 字段 | 平均 ΔNLL | 最差四篇平均 ΔNLL | 改善/恶化 |
|---|---:|---:|---:|
| 旧均值字段 | −0.0005405105 | +0.0387540106 | 7/9 |
| 新完整 tail 字段 | +0.0016917002 | +0.0249093064 | 7/9 |
| 新 bias tail 字段 | +0.0007986615 | +0.0181193137 | 7/9 |

完整 tail 相对旧均值字段改善了样本尾部，但平均 NLL 高于父模型，尾部也劣于 bias；冻结主门 `primary_success=false`。不同特征参数化下同一系数正则不等于同一函数正则，不能据此证明全部上下文特征无用。这批队列已曝光，后续须使用独立新队列；它与更早测试集的绝对 NLL 不能横向替换。[阶段 B 完整核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/task_tail_fresh_validation_v1/RESULT_REVIEW_ZH.md)

### 协方差加权头：fresh8 已完成，两个质量门失败

AQ 原构造保留原八个端点和 32 个保护约束，使用原 64 行训练 hidden 的未中心化二阶矩，直接求出加权最小改动输出头。理想 F64 缓存 logit 扰动风险从 **0.6198376660** 降为 **0.3131409573**，降低约 **49.48%**；F32 原生八 token 输出、保护条件和全部 18 项构造/原生检查通过。Frobenius 扰动随之增大；这些构造结果不直接决定新文章的 NLL。[已提交构造结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/covariance_head_fixed_endpoint_v1/RESULTS_CONSTRUCT_ZH.md)

本轮从固定 Git 对象恢复实际 50304×128 F32 权重及九个绑定工件，没有重新构造或拟合候选。原源码 **381592a13f9d834dbf6aadf393692fa9af7f5a7d**、科学协议 SHA **ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50**、候选构造提交 **9c6a95edc220021af828db888ba555263b9cc29f** 和发布 binding 的提交 **3282f8ec127ca3aca00a2d0b4a683b7a11d60659** 均保持不变。已发布 [BINDING.json](aq_fresh_evaluation/BINDING.json) 的原始 SHA 为 **60086b2d5f614ce055811b907d598c7fc7f06b34bb82a171456f820ab0079d7b**，在 validation 文件首次访问前核验；[归档回读](aq_fresh_evaluation/ARCHIVE_READBACK.json) 保留实际参数身份。

原先冻结的 **8 篇新文章、各 2 个位置，共 16 行**评价现已唯一执行完成。评估按原种子和排除规则重现旧 32 篇队列并排除，读取的是原 validation parquet 并进行固定选择，不能把 I/O 描述成只读八篇原始文本。AE 是冻结参考，AQ 是唯一主候选；下表使用同一面板，负 ΔNLL 表示相对 Parent 改善。[原始 RESULTS.json](aq_fresh_evaluation/execution_v1/RESULTS.json)

| 实际指标 | AE | AQ |
|---|---:|---:|
| 平均 NLL（Parent 为 6.0483506260567665） | 6.054316671417205 | 6.053654801892327 |
| 相对 Parent 的平均 ΔNLL | +0.005966045360438527 | **+0.005304175835559631** |
| 最差两任务平均 ΔNLL | +0.023642893595466896 | **+0.02268287088603982** |
| Parent→候选平均 KL | 0.0011445327067688784 | 0.0011580295598940678 |
| 改善 / 恶化任务数 | 2 / 6 | 3 / 5 |
| 新面板实际 native logit 平方扰动风险 | 0.3515549789494503 | 0.3315033857775341 |

**原六个科学验收门有 4 个通过；平均 NLL 非增门、最差两任务平均 NLL 非增门失败，primary_success=false。** 子进程 exit 0、delivery_complete=true 表示执行和交付完成，不改变这一科学结果。构造/native 条件、KL≤0.01、独立全词表分数和独立指标检查四门通过；没有改阈值、候选、种子或任务聚合方式。[COMPLETION.json](aq_fresh_evaluation/execution_v1/COMPLETION.json)；[RESULTS.json](aq_fresh_evaluation/execution_v1/RESULTS.json)

本次新增真实模型工作为 **2 次 backbone、4 次 head 调用 / 48 行 head 输出、1024 个输入 token、0 次 gradient/optimizer**。完整科学子进程 wall **10.04125928785652 秒**，回收 user/system CPU 分别 **4.994807 / 0.766420 秒**，报告的非加性 maxRSS 为 **743960 KiB**；包括导入、模型加载、固定选择、三头实际分数、原独立 F64 对照及子进程结果/完成文件写出。外层监督器收据、最终 manifest、派发和回收另计。[完整生命周期 LAUNCH_RECEIPT.json](aq_fresh_evaluation/execution_v1/LAUNCH_RECEIPT.json)

恢复成本与科学子进程分别记账，以下准备窗口均不能算作零成本，也不包含在上述 10.041259 秒内：

| 准备阶段 | 实际墙钟，秒 | 结果与范围 |
|---|---:|---|
| 原精确依赖恢复 | 333.6254613981582 | 单列环境准备 |
| 输入恢复 attempt 1 | 300.0033134468831 | 超时失败，原失败与 partial 留存 |
| 输入恢复 attempt 2 | 84.28141568694264 | 必要 28 文件恢复成功，不重跑构造 |

两次输入准备均为 **0 次 validation 访问**；合计收到 **66,576,798 字节响应正文**，不是 HTTP/TLS 网络 wire 总量。恢复尝试属于输入准备，科学 evaluate 保持一次执行；准备失败不能从成本与作业记录中删去。[恢复范围与失败保留约定](aq_fresh_evaluation/README_RESTORE_ZH.md)

另按冻结审计源码 **bc2c16c9cfe96243f9ced3a86713308428c833cb** 单独执行一次只读工件回算：仅核验九个许可工件，从三组实际 F32 native scores 和 16 个 labels/tasks 用标量 math.fsum/logsumexp 重算。**226 项身份、事件/调用计数与数值一致性检查通过，最大 native 指标差 8.881784197001252e−16；独立重现相同的 4/6 门和 primary_success=false。** 该审计没有模型 forward、重新选择、权重修改或原 parquet 访问，也没有重复原 48 次 F64 matvec；继承的构造和 F64 诊断范围单独标注。其完整子进程 wall 为 **0.5650756149552763 秒**，CPU 限额 100%、MemoryMax 512 MiB，实际使用标准库 Python 3.14.4；这与科学评价的原环境分开记录。[独立审计结果](aq_fresh_evaluation/artifact_audit/execution_v1/AUDIT.stdout.json)；[审计监督收据](aq_fresh_evaluation/artifact_audit/execution_v1/OUTER_RECEIPT.json)

新增的[输出风险与 NLL 事后诊断](theory/OUTPUT_RISK_AND_NLL_ZH.md)证明了有限改动恒等式 ΔCE=(p−e_y)ᵀδ+KL(p‖q)、softmax Hessian≤½I 和 KL≤¼min_c‖δ−c1‖²，并给出固定 hidden 下的 trace 风险及有条件的分布转移界。本次 AQ 标签方向项均值约 **+0.004146146275665563**，加上正 KL 后产生已观测的正 ΔNLL；新面板 logit 风险比 AE 低约 5.70%，KL 却略增。原缓存的 49.48% 风险下降不能替代标签方向或新分布覆盖条件。后续应另行固定 CE/任务尾部与保护目标、新候选和未暴露队列，不能使用推理时未知标签；**本次八篇队列已经曝光，原失败结果保留。**


### 针对标签损失的下一步：保持原参数预算的单步合同

源码审查明确了 AQ 失败的一个方法层面缺口：原协方差构造使用训练 hidden 的二阶矩，但不使用这 64 行的真实训练标签。平方 logit 风险下降不决定交叉熵下降方向。现已补全一个标签感知的条件性方案：以实际 AQ F32 头 W₀ 为起点，联合保留 32 个原保护 hidden 和八个目标正确前缀；在相对 Parent 头 Wp 的已有 Frobenius 预算内，执行一次标准投影梯度。[原始源码合同与既有强基线](theory/AQ_SOURCE_CONTRACT_REVIEW_ZH.md)

令 N 的正交列张成全部 40 个锚点的联合零空间，T₀=(W₀−Wp)N，R=||T₀||F，B=HN。完整词表 CE 的梯度坐标为 G_N=(P−Y)ᵀB/64，保守曲率取 Lbar=||B||F²/(2×64)。非退化时一次步为

\[
T_1=\operatorname{Proj}_{\|T\|_F\le R}
\left(T_0-G_N/\overline L\right),\qquad
W_1=W_0+(T_1-T_0)N^\top.
\]

在精确算术和声明的固定表示条件下，全部锚点 logits 保留，||W₁−Wp||F≤||W₀−Wp||F，且 F(W₁)≤F(W₀)−(Lbar/2)||W₁−W₀||F²。R 完全来自原 AQ 改动，不另挑数值半径；训练概率来自实际 W₀h，不能使用旧 Parent F32 缓存 logits 代替。此式是标准约束凸 CE 的一次解析梯度优化，上界子问题可直接计算，不是一般 CE 全局极小的闭式解，也不是零梯度训练。[完整证明、退化分支与 F32/greedy 条件](theory/LABEL_AWARE_PROTECTED_SINGLE_STEP_ZH.md)；[独立数学审查](theory/LABEL_AWARE_SINGLE_STEP_REVIEW_ZH.md)

数值构造和真实部署仍须独立验收：浮点零空间、实际 F32 总预算、训练 CE、全部原锚点及实际八步 greedy 不能由实数证明替代。输入审计发现 AQ 原保护 hidden 与旧 study/typed 缓存同形但字节不同，后续固定使用 AQ/direct 原始保护数组。当前只读来源、dtype、raw SHA 与父头 F16→F32 的明确转换合同均已保存；本节尚未登记新候选执行成功。[输入索引与读取范围](label_aware_single_step/input_audit/README_ZH.md)

未来队列的排除账本也已闭合到具体身份：该谱系共 137 篇，validation 40、test 48、train 49；每篇保留 split、article index、文章摘要和 first64-token 原始摘要。首次失败 study 的 dev16 是重复暴露，未增加独立样本。后续已事前声明 validation 新 16 篇、seed 2026122701，先排除同 split 的 40 个索引，再核对跨 split 的 137 组内容/前缀身份；不足或冲突失败，不更换队列。执行前必须先提交唯一候选并通过原生资格。本账本只覆盖已审计的研究谱系，不声称排除全部预训练或其他分支使用。[完整排除账本](theory/EXPOSED_COHORT_LEDGER.json)；[新质量合同](label_aware_single_step/FUTURE_QUALITY_CONTRACT.json)

## 五、本轮推进一：非线性参数块的有效区域与边界求解

针对原稿真实使用的 \(a_\theta(z)=V\tanh(Uz)+b\)，本轮允许两个因子同时变化。设参数球半径为 \(R\)、\(V_R=\|V_0\|_{op}+R\)、\(Z=\|z\|\)，得到整个球上有效的交叉熵 Hessian 界

\[
\|D^2\ell\|_{op}\le
\tfrac12(m+V_R^2Z^2+1)
+\sqrt2\left(Z+\tfrac4{3\sqrt3}V_RZ^2\right).
\]

由此得到多 panel 联合场的 Jacobian Lipschitz 常数 \(L\)。当固定共同干预子空间内的 Jacobian 满行秩，最小奇异值有下界 \(\sigma\)，且目标残差与累计步长满足明确球内条件时，反复求解

\[
\delta_k=K_k^T(K_kK_k^T)^{-1}r_k
\]

收敛到真实非线性边界，并满足 \(\|r_{k+1}\|\le L\|r_k\|^2/(2\sigma^2)\)。含观测、Jacobian 与线性求解误差时，实际余差界为

\[
\epsilon_r+\epsilon_s+\epsilon_J\|\delta\|+\tfrac L2\|\delta\|^2.
\]

证明给出了全部迭代的有效区域，不将有限方向差分当作全域曲率证明。它关闭了声明参数族的局部非线性余项义务；完整随机多步 PFT 与全模型范围仍需另外的条件。[证明及代码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0cf32885d130afd83b7c44281ce7eda3e595da3f/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/nonlinear)

三例均使用 **27 维参数张量上的固定低维干预**，\(B\) 分别为 \(27\times2\)、\(27\times3\)、\(27\times4\)，独立干预自由度为 2、3、4。目标按事前半径规则设定，属于小型算术资格。

| Field/干预维度 | 第一次线性更新后的真实残差 | 实际迭代步数 | 最终残差 |
|---|---:|---:|---:|
| 2 | 1.12090e−6 | 3 | 4.44089e−16 |
| 3 | 8.29337e−8 | 2 | 3.77188e−14 |
| 4 | 7.87491e−9 | 2 | 8.88178e−16 |

一次线性解留下的非线性误差真实存在，后续重算消除了它。全词表与分组损失最大差 4.44e−16，独立方向差分最大误差 4.76e−11，分布式算子差不超过 1.98e−17；陈旧 snapshot、秩不足和超有效域的情形被拒绝。浮点结果为数值核验；同三例的跨环境重放仍只计三个冻结算例。[实际结果与源码身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0cf32885d130afd83b7c44281ce7eda3e595da3f/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/nonlinear/NONLINEAR_RESULTS.json)

### 新增：矩阵自由求解、非线性保护与全局化

本轮进一步推导了完整可微训练映射的 JVP/VJP 组合界，以及真实非线性保护的法向校正。若保护 Jacobian 最小奇异值至少为 γ，且该 Jacobian 的 Lipschitz 常数为 L_C，切向步满足 ‖s‖≤γ/(4L_C)，固定法向迭代的收缩系数至多 5/16，实际校正大小不超过 (L_C/γ)‖s‖²。这样才能把线性零空间保护推进到真实有限步；仅有 DC(a)s=0 并不能保持非线性边界。

对真实固定目标、统一正定搜索度量和可复核的投影残差，带回缩 Armijo 在明确的紧次水平集及有效域条件下收敛到一阶驻点。只有额外采用纯边界目标，并在迭代区域持续满足 **JPJᵀ≥σ²I**，才可推出真实目标残差趋零。该条件衡量保护后剩余的可用控制方向；加 ridge 使线性系统可逆并不能替代它。证明同时给出了有限精度误差、预算耗尽、驻点未解和非一致 owner 的拒绝条件。[完整新推导与算法](theory/MATRIX_FREE_PROTECTED_GLOBALIZATION_ZH.md)

矩阵自由节省的是完整 Jacobian 存储，仍需模型导数和真实回放。不同数据的行分片通常每次算子作用要聚合参数维向量；参数列分片可归约较小的 field 向量，但全模型激活与伴随通信仍存在。[具体通信与成本](DISTRIBUTED_COST_MODEL_ZH.md)

独立审阅还补全了近可行基点的条件：保护残差很小，并不能保证该点的 Jacobian 满行秩。修订稿单独要求实际基点的 γ_a>0，并在法向回放前检查包含整个试探与校正的参数球。当前 tanh 实例的偏置导数是 I₃，因而所有点均有 DDᵀ≥I₃，独立满足这项条件。[更正记录与独立审阅](theory/GLOBALIZATION_INDEPENDENT_REVIEW_ZH.md)

### 全 27 参数的真实非线性保护资格

本轮新增实现允许全部 U、V、b 的 27 个坐标更新，求解器只用 JVP/VJP 和三维保护 Gram。正常例的两个目标输入给出六个组 logit，一个保护输入给出三个真实非线性保护输出；固定 witness 只生成目标，不传给求解器。源码修复版冻结于 `9ee3c96ff5904a0eb5193ba62563c4c5b58f9445`，真实结果为：

| 同一冻结两例 | 正常可达例 | 零初始化例 |
|---|---:|---:|
| 返回状态 | TARGET_MET | STATIONARY_UNSOLVED |
| 接受步数 | 3 | 0 |
| 独立目标残差 L2 | 1.7641209708e−11 | 8.6800729542e−4 |
| 独立保护残差 L2 | 1.1607743887e−12 | 0 |
| 独立最终投影梯度 L2 | 2.8810071381e−12 | 0 |

正常例第一步的纯切向候选实际保护误差为 5.5743936002e−5，经三次法向更新降至 4.8644219508e−13；全程共四次法向更新、18 次 CG。两个算例加两个固定拒绝条件合计 **58/58 个具名检查通过**。零初始化虽有可达 witness，当前位置投影梯度仍为零；实现保留“局部驻点但未解”，没有用零步伪装成功。[完整数值与轨迹](protected_matrix_free/execution_v2/outputs/RESULTS.json)

固定 U、允许全部 V,b 的保护零空间最小二乘是强基线。它在正常例的独立目标/保护残差为 8.33e−17/6.21e−17，本体及验证耗时约 0.000390 秒，优于本次全参数求解器；后者的参数改动范数较小，但没有全参数最小改动的全局最优性证明。本试验核对实际非线性保护与失败处置，尚未展示编辑表示层相对强读出的必要性。

科学调用台账为 1,071 次分类 oracle 操作，含 forward 22、JVP 348、VJP 245、小型保护求解 128、独立标量 forward 287 等；它们不能全部解释成模型前向。修复版子进程启动至退出 0.253325 秒，科学进程峰值 RSS 27356 KiB；源与输入 staging 5.238837 秒另列。原 v1 因 NumPy 布尔值不能被 JSON 编码而未保存数值结果；保留其退出 1、stderr 和源输入副本。v2 只修复编码函数，其他代码与协议不变；总尝试为一次程序失败加一次修复验证，不增加独立科学样本。[结果与执行身份](protected_matrix_free/execution_v2/RESULT_REVIEW_ZH.md)；[原失败记录](protected_matrix_free/execution_v1/RESULT_REVIEW_ZH.md)

### 六目标表示分离：固定阻尼未达到冻结端点门

为检验改变表示层的实际作用，另在提交 `44f8fa6e4e05bca1a347cba2a08407ddecc8b167` 事前冻结一个七输入、六目标人工案例，保留原 θ₀、27 个全部物理参数、R=0.25 参数球、真实保护和 20 步预算。强基线在固定 U 下使用全部 V,b，并在保护零空间内求最优最小二乘；独立审计还计算同一球及容差下的对偶下界。这个新人工任务随后只运行一次。[冻结协议及独立静审](protected_matrix_free_multitarget/PROTOCOL.json)

| 实际结果 | 固定 U 强基线 | 全 27 参数，固定阻尼 |
|---|---:|---:|
| 独立真实目标残差 | 0.005344995276145994 | 2.348849536979787e−8 |
| 独立真实保护残差 | 0 | 6.938893903907228e−18 |
| 参数改动范数 | 0.06765425731447244 | 0.07651357605431704 |
| 最终判定 | 保留不可约残差 | BUDGET_EXHAUSTED |

独立固定 U 最小二乘不可约残差为 0.005344995276146019，F64 对偶下界代入值为 0.005344995274982991，三个预定分离门通过。全参数求解器明显降低了该人工目标的误差，但 **2.34885e−8 仍高于事前 2e−10 的端点门**：38 个具名检查中 36 个通过，`expected_solver_status` 和 `final_true_target_met` 失败，原 `representation_capacity_demonstrated=false` 保留。球内 witness 证明可达性，不能替代有限预算求解成功；浮点对偶代入也没有冒充区间下包络。[失败结果、基线及完整轨迹](protected_matrix_free_multitarget/execution_v1/RESULT_REVIEW_ZH.md)

此次 20 次接受步均为 Armijo 全步，438 次 CG、32 次真实法向更新。分类 oracle 共 14,877 / 50,000，科学子进程启动至退出 0.566366995 秒，外层源/input staging、启动与收据准备合计 0.633688838 秒；它是单机小模型数值开发，不能用来估计大模型吞吐。后续算法对照需另行冻结，并明确沿用这个已经曝光的人工任务，不改变本版失败记录。

随后的[阻尼与端点收敛推导](theory/DAMPING_AND_ENDPOINT_CONVERGENCE_ZH.md)将一步残差分为保护切空间内的可控分量和不可控分量。统一非零奇异值下界为 σ 时，前者的线性收缩因子至多 μ/(σ²+μ)，真实法向校正额外引入二阶误差；固定 μ 可收敛，但可达性本身不能保证 20 步命中。令 μ 随残差下降，在统一谱、残差兼容、步长控制、足够准确的线性/保护求解及最终全步条件下，可以得到局部二次界。证明特别保留实际 CG 算术项在零空间中的 a_k/μ 放大，未将 binary64 固定容差外推为无限精度。[独立审查与记号修复](theory/DAMPING_AND_ENDPOINT_CONVERGENCE_REVIEW_ZH.md)

### 同一六目标任务：残差缩放阻尼在四步达到原门

在先完成阻尼推导和独立源码审查后，另将唯一搜索变化固定为 μ_k=10⁻⁵ min(1,r_k/r₀)，提交 `4614e257736b56da80b77172d43aeb6a2313fe2b` 后只运行一次。输入文件与上述固定阻尼版本逐字相同，SHA-256 为 `56056f74cf60f37c381f4cb17e5a8780b686042c48857426d9a8191dfea741a7`；目标、保护、初值、半径与预算未变。

| 同一人工任务的实际观测 | 固定阻尼 | 残差缩放阻尼 |
|---|---:|---:|
| 状态 | BUDGET_EXHAUSTED | **TARGET_MET** |
| 接受步 | 20 | **4** |
| 独立目标残差 | 2.348849536979787e−8 | **2.7933396633976525e−11** |
| 独立保护残差 | 6.938893903907228e−18 | 2.8609792490763984e−17 |
| 改动范数，R=0.25 | 0.07651357605431704 | 0.07653774407247473 |
| CG 次数 | 438 | 135 |
| 分类 oracle 操作 | 14,877 | 4,429 |
| 具名检查 | 36/38 | **44/44**，含六个新增阻尼审计门 |

自适应版四步均为 Armijo 全步，共 12 次真实法向更新；第一步纯切向候选的保护误差 0.00109655 经六次校正变为 1.26121e−13。每步 μ、实际 CG 阈值、真实投影残差和独立标量回放分别核对。固定 U 强基线仍有 0.005344995276146019 的不可约残差，同球/保护容差下的 F64 对偶下界代入值为 0.005344995274982991。因此，本数值资格已展示这个已知模型任务中允许改变表示层的作用，并满足原严格边界和保护要求。[唯一运行、全部门及原始工件](protected_matrix_free_multitarget_adaptive/execution_v1/RESULT_REVIEW_ZH.md)

子进程启动至退出为 0.265751834 秒，源码和输入 staging 为 13.728430202 秒，其中真实 Git 读取为 13.696409329 秒；不得将约 0.056602 秒求解阶段当作交付全成本。新旧版本都是同一已曝光任务上的开发，不构成两个独立泛化样本。原 20 步失败完整保留；本例成功不等于一般全局收敛、27 个独立参数识别、大模型训练完成或稳定加速。

![同一冻结人工任务的目标残差与真实保护轨迹](protected_matrix_free_multitarget_adaptive/figures/Protected_Endpoint_Damping_20261227.png)

图只读取两版 SHA 绑定的已存原始轨迹，没有重跑模型、导数或求解。曲线是原生 accepted-state 读数，终点文字为独立回放；原输入、阈值和失败均保留。[绘图源与工件摘要](protected_matrix_free_multitarget_adaptive/figures/FIGURE_MANIFEST.json)

## 六、本轮推进二：两个参数 owner 的真实固定步训练

原 Dec22 方案现已执行。输入是原冻结的 17,810,025 字节训练/保护缓存，没有读取新 held-out。50304×9 的共享读出参数按词表分成两块，各 peer 常驻、计算并更新自己的 25152×9 参数；中央启动器在 peer 臂中没有代写参数。训练 64 行、保护 32 行，固定 \(\mu=.1\)、\(\alpha=10/11\)，从零开始，200 次更新后再作第 201 次梯度评价。固定目标及精确梯度下，输入合同给 \(L\le1.1025020005<1.11\)、收缩系数 \(10/11\)、\(\|B_*\|<29\)，支持预先确定的 200 步预算。[冻结实现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0cf32885d130afd83b7c44281ce7eda3e595da3f/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/peer_owned)

| 实际结果 | 中央臂 | 双 peer 臂 |
|---|---:|---:|
| 完整臂墙钟，秒 | 14.553807614 | 7.721043456 |
| 回收子进程 CPU 秒 | 24.816284 | 9.110266 |
| 独立重算完整目标 | 4.42134168618327 | 4.42134168618327 |
| 独立完整梯度 L2 | 4.5343825809e−10 | 4.5343825809e−10 |
| 声明梯度与独立梯度最大坐标差 | 1.8895610987e−17 | 1.8895610987e−17 |
| 训练 CE | 4.362028829579483 | 4.362028829579483 |
| 固定保护字面损失 | 0.001164543628251 | 0.001164543628251 |

六个固定快照 \(B_0,B_1,B_{10},B_{50},B_{100},B_{200}\) 的跨臂最大参数差均为零，完整 logits 最大差为零；独立终态梯度及目标的跨臂差也为零。**19 个具名检查全部通过**；汇总 `all_checks_passed` 是结果布尔，不另算第 20 项。该证据覆盖固定快照、消息链与终态独立重算，没有把它称为全部 200 步的另一路完整重放。[结果与检查明细](peer_owned/execution/outputs/RESULTS.json)

通信实际发送 **816544 应用层字节、1606 帧**，接收字节相同；发送和接收不能相加成净负载。传输是同机 Unix-domain socket，物理训练宿主数为 **1**。共同预算是 2 CPU，中央 BLAS 两线程、每 peer 一线程；环境为非独占。双 peer/中央的单次完整臂墙钟比为 **0.5305171**，这是一次顺序实验的观测，不能外推为稳定加速、跨主机或 WAN 效率。[通信、环境及计费范围](peer_owned/execution/outputs/RESULTS.json)

完整 driver 从启动到退出为 **26.057796379 秒**，进程树 user/system CPU 分别为 27.262769/10.199776 秒；包括导入、源检查、准备、两臂、独立核验、序列化与最终 hash。最大报告单进程 RSS 为 321668 KiB，并非同时总内存。这些窗口包含臂内成本，不能重复相加。新增 backbone forward/backward 均为零，指复用既有缓存；历史缓存生成成本依然存在。本次没有新增未见质量证据。[完整生命周期计量](peer_owned/execution/MEASURE.json)

### 单线程中央后验诊断

为检验上述差别是否主要来自中央 BLAS 两线程配置，又单独冻结 `4bb772eb2d2b10c3bc56682c783fb5f91c45e103` 和新协议 `6723ba91…`，实际运行一次单线程中央诊断。原六个训练源文件、原协议和原输入保持逐字节不变。新 worker 的完整臂耗时 **11.247207346 秒**，是原中央两线程的 **0.7728017 倍**，也是原双 peer 的 **1.4566953 倍**。它保留 200 次更新和 201 次评价，七项执行门与五项数值门全部通过；终态参数与原中央完全一致，独立梯度范数仍为 **4.5343825809e−10**。根端另外回读并比较了全部 201 条日志，参数状态、梯度摘要、归一化摘要、目标与梯度范数均与原中央一致。[后验诊断结果](peer_owned/blas1_execution/outputs/RESULTS.redacted.json)；[独立回读](peer_owned/blas1_execution/INDEPENDENT_READBACK.json)

因此，两线程中央并非最强已测单进程配置；加入单线程基线后，原双 peer 的优势仍存在于这些记录中。三次顺序观测来自非独占宿主，既没有随机交错重复，也没有隔离宿主负载、缓存和实现差异，不能把差值归因于去中心化本身。此诊断 driver 的 **11.960664145 秒**只到最终收据写出之前，口径不同于原 `measure.py` 的完整生命周期，不能混为同一种总成本。原始结果、单线程结果和各自限制均保留。

### 真实两宿主 TCP 参数持有训练

冻结 TCP 扩展 `b452cc5667a82501dd8273c396fa8b78f8b3a29a` 后，ROG 和 ai395 各完成唯一一次训练。两端 host/boot 摘要不同；各自实际 cgroup 为 CPUQuota100%、MemoryMax 1 GiB，affinity 两个逻辑 CPU，OpenBLAS getter 全部为 1。源代码、输入、固定 200 次更新和 201 次评价均保持原合同，没有重连、额外拟合或参数搜索。独立 qualifier 的 **20 项协议门、6 项数值门全部通过**。[公开结果](peer_owned/tcp_execution/PUBLIC_RESULTS.json)

六个固定检查点的拼接参数和完整 logits 相对原中央均为零差，独立目标仍为 **4.42134168618327**，梯度 L2 为 **4.5343825809e−10**。根端另外逐项复核公开文件 hash、全部 1,606 个发送/接收配对和两端状态链；两端合计 402 条 TRACE 的参数状态、梯度摘要、normalizer、目标和梯度范数，与首次同机 peer 记录全部一致。[根端独立回读](peer_owned/tcp_execution/INDEPENDENT_READBACK.json)

| 本次计量范围 | owner 0 | owner 1 |
|---|---:|---:|
| 核心函数调用 wall，秒 | 5.221941687 | 5.208471378 |
| 建连/等待 wall，秒 | 4.333188921 | 0.000528741 |
| 进程入口至最终收据前 wall，秒 | 9.878835895 | 5.667721686 |

单一 ROG 单调时钟记录的 controller 窗口为 **54.793680568 秒**，包含派发、READY 读回、终态轮询及控制器延迟，不是训练内核时间。两台异构非独占机器的本次核心耗时，也不能与前表的完整臂耗时直接相除得到加速比。固定 qualifier 自身在最终收据前另用 1.879875776 秒。[完整成本和执行状态](peer_owned/tcp_execution/README_ZH.md)

| 跨宿主负载类别 | 逻辑应用字节 |
|---|---:|
| owner 1 输入块与新 manifest | 21,138,037 |
| 803 次训练交换、1,606 个发送帧 | 816,544 |
| owner 1 完整输出树回收 | 26,698,515 |
| 上述三项合计 | **48,653,096** |

接收观测不重复累计，SSH/TCP/IP、重传、Git、控制器及后续归档开销未由应用日志推算。输入分发和输出回收的 SCP 调用分别为 0.208936912 与 0.218755382 秒，不能据此填写实际链路 wire 字节。19 个完整数组共 57,956,754 字节保留在远端并按身份校验，公开的是完整日志、资源、数值核验与数组身份。[传输分类收据](peer_owned/tcp_execution/CONTROLLER_AND_TRANSFERS.selected.json)

该实验已经闭合此固定读出场的真实多宿主参数持有与等价更新。所有 96 行样本仍在各词表 owner 共享，backbone 未训练；不同私有数据上的联邦学习、WAN 扩展、故障后恢复和稳定速度提升仍需独立验收。

## 七、Hepta Neuron、NDU 与 Cell 的实际位置

当前实现值得复用，不能沿用旧审计的“只有测试调用者”判断。main 提交 `52232ed6968dfb1ab94af122ea11f635ae7b2725` 已有可配置的 Agentd shared-terminal owner 调用链：读取真实 ledger，冻结数据，训练候选，发布工件，再由 current registry 加载消费。其默认 bootstrap 仍为空，需要产品显式配置；源码存在和本轮实测线上启用是两类证据。[实际 owner 调用路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)

这条既有训练 profile 处理固定状态、固定 action set 的 terminal-value 表格，最多 128 个动作、4096 个源记录。本轮已经另建 50304×9 读出场的 typed F64 profile、真实两片加载与数值消费接口，并进一步验证原 hidden→φ 的实际计算，绑定 encoder、词表、特征坐标、目标、teacher、分片布局和数值格式。接下来需要将已验证接口接入完整 Agentd actor，建立在线 backbone 的 hidden 与 base logits 同次来源、CURRENT 撤销/过期、独立选择以及下一 generation 加载恢复，使前驱、评价和实际消费处于同一生命周期。[原表格训练范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)；[本轮 typed F64 接口与实测](typed_f64_consumer/execution_v1/RESULTS_ZH.md)

本轮已实现并验证其中的数值消费部分。冻结提交 `bc2c16c9cfe96243f9ced3a86713308428c833cb` 为 Neuron 增加 F64 词表校正模块，为 Agentd 增加调用现有 `load_pft_parameter_shards_v1` 的 adapter，两个 lib 仅添加模块与导出。实际链路为授权文件、原 manifest/storage 复核、两个 25152×9 原始 F64 张量、完整 `base+Bφ` logits。冻结 profile 另绑定原 checkpoint、tokenizer、128×8 basis、hidden 提取及九维特征的归一化；B 没有被冒充为原 50304×128 输出头。[源码与 profile](typed_f64_consumer/README_ZH.md)

四个真实仓库 crate 加逐字 Agentd adapter 已编译。冻结后 304 个编译输入与原二进制逐字核对，再执行唯一一次 96 行缓存资格：**4,829,184 个 logits 最大绝对差 1.7763568394e−15**，六个总体验收和其中包含的 16 个拒绝案例全部通过。原两 owner 参数拼接与中央 checkpoint 相同，输出保持 DENY_ALL。子进程启动至退出 2.468352229 秒，实际 cgroup 为两 CPU/1 GiB，memory.peak 为 407883776 字节。没有新增训练或 validation 访问；完整 Agentd actor、在线 encoder→φ、CURRENT 撤销/过期及下一 generation 消费仍需接上已有生命周期。[真实跨语言结果](typed_f64_consumer/execution_v1/RESULTS_ZH.md)

随后冻结 **358cf2055f707f80e25a39a6eeae35ea3a5b55ff**，增加实际 hidden 特征生成器和组合 Agentd helper。加载器从完整 feature document 读取并验证原 128×8 basis，先核对 checkpoint，计算 F32 hidden→F64 投影→范数归一化→九维 φ，再将私有字段、不提供任意 φ 构造入口的类型交给原 correction forward。[产品源码与固定资格](typed_feature_producer/README_ZH.md)

该新链路的唯一一次 96 行资格也已完成：native φ 对原缓存最大差 **2.220446049250313e−16**，原 NumPy 公式重算 φ 与缓存字节相同；全部 **4,829,184 个 logits** 对此前冻结全量基准的最大差 **8.881784197001252e−16**。16 个总体验收门通过，其中两项汇总原 16 个和新 19 个底层拒绝案例，不能相加成 51 个独立验证；三个归一化 fixture 与 NumPy 字节相同。资格子进程启动至退出 **1.967731852 秒**，外层入口至收据 **1.989091553 秒**，cgroup 峰值 **427,577,344 字节**；冻结取源/核验另计 17.945001292 秒，编译与回收成本分别保留。没有新增样本、训练、backbone 或验证集访问。[原始结果与成本](typed_feature_producer/execution_v1/RESULTS_ZH.md)

这使 supplied hidden→computed φ→真实参数分片→logits 成为已验证链路。旧直接 φ 接口仍保留；生产 caller 迁移、hidden 与 base logits 的同次在线模型来源以及完整 actor/registry 生命周期仍需实现。这里的数值兼容性不提升原候选的语义质量结论。

Hepta Neuron 已有 Q24 sparse kernel、leak/clip、局部 top-k、侧抑制、有界 homeostasis，以及持久化、crash/reopen 等接线声明。它适合承担局部状态、冻结表示上的计算与候选生命周期；eligibility trace 的当前范围是对角局部 head，不能直接用作完整 dense 权重梯度。HCSN 若参与参数求解，也要明确神经状态与可编辑参数状态的映射，不能用一个电位状态图替代权重空间的实际控制通道。[Neuron 执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/EXECUTION.md)

NDU 可以评价候选干预的未来收益、成本与继续训练价值。现有条件协方差构件求解 \(Z\Sigma=B\)，处理的是 utility 与创新增量之间的噪声敏感度；取得 \(dU/d\theta\) 仍须正确的 unroll、adjoint 或适用估计器。其外部目标、观察来源、行为策略和未来结果应固定，避免用候选自身的评分替代实际任务收益。推理时间与学习时间分开记录，拓扑变化则结束旧坐标 epoch 并声明状态迁移。[NDU 数值构件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-ndu/COVARIANCE_REGRESSION.md)；[学习与参数梯度合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/docs/learning/NDU_FBSDE_SPEC.md)

本轮新增一个精确的控制方向识别条件。先建立共同 Markov 状态、值函数、Brownian driver 及足够正则性，使真实 Itô 系数满足 z=pᵀG；G 是状态扩散矩阵，不是增量回归中的协方差。若 D 是要作用的参数漂移通道，则 **对任意 p，仅凭 z 可以确定 g=pᵀD，当且仅当 range(D)⊆range(G)**。条件成立时 g=zG†D；一般情况下有完整恒等式

\[
g=zG^\dagger D+p^\top(I-GG^\dagger)D.
\]

第二项是噪声不可见方向，不能通过把协方差回归做得更准确而消去。可实施的条件性方案是预定义 D=GN：此时所需方向导数为 zN，并在成本最小化的二次运行成本下使用 −R_u⁻¹(zN)ᵀ。保护约束、固定状态掩码和非线性有限校正都要在同一可控子空间内建立；一次编辑保护也不等于整个随机路径的不变性。预定义、固定权重的不同局部效用可以在共同坐标下线性归并，但完整 critic、跨时梯度和净训练收益还需独立验证。[方向识别、缺项与误差界完整证明](theory/NDU_NOISE_AND_PARAMETER_CONTROL_ZH.md)；[独立复核](theory/NDU_NOISE_CONTROL_REVIEW_ZH.md)

有限步回归到瞬时 Z 的理论连接也已补全。对 dY=−f dt+Z dW，精确总体回归 Z_t^(h)=E_t[ΔYΔWᵀ]/h 同时包含 Z 的条件时间平均与适应漂移交叉项；在明确时间正则性下可界定 O(√h) 或更强条件下的 O(h) 偏差。随机 LQ 的价值响应给出精确因子 log(1+ξ)/ξ，说明即使总体矩阵无估计误差，有限步系数仍可能不同于瞬时敏感度。若 Σ=hI 却固定 ridge λ>0，还会出现 h/(h+λ) 的缩放；critic 误差、样本矩误差和数值求解残差分别传到控制误差。该推导提供具体的步长、正则与采样合同，没有声称现有真实 NDU 队列已满足它们。[有限步连接与完整误差界](theory/NDU_FINITE_STEP_REGRESSION_BRIDGE_ZH.md)；[独立数学审阅](theory/NDU_FINITE_STEP_REGRESSION_BRIDGE_REVIEW_ZH.md)

动态 Cell Split owner 尚未装入 canonical Agentd startup，状态迁移、shadow child、独立选择和路由切换仍有真实 adapter 与目标机资格要求。当前证据登记也保留 systemLearning=`L0_STATIC`、ndu=`D0_SPECIFIED_ONLY`、neuron=`N0_METAPHORICAL`。这些等级限定现有证据，没有抹去上述实现；本轮同机双 peer 成功也没有自动提升整个产品等级。[Cell Split 接线状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)；[能力证据登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/docs/evidence/CLAIMS.json)

### HCSN 已有更直接的结构性反解入口

审计期间读取了 `48de20776b0e0cd863f6112b2c2295774f020d38` 的 HCSN 三状态路线。该版本选择固定物理上壁、移动边界的隐式单元，状态为 \((x,v,b)\)，保留 Call/Risk 双场。给定可达的目标 \(x_*,b_*\)，在当前状态和物理系数已知时，可以直接反算边界目标与驱动：

\[
t_*=(b_*-qb)/(1-q),\qquad
v_*=(v+h\epsilon x_*)/(1+h\epsilon\gamma),
\]
\[
u_*=(x_*-x)/h+\kappa x_*+Ac(x_*;b_*)+BP(x_*;b_*)+v_*.
\]

边界 logit 还要求 \(b_-<t_*<b_+\)；恢复变量 \(v_*\) 由动力学决定。这是“从目标状态直接求控制”的真实结构入口。再把多个状态/任务的控制目标写成同一共享参数问题 \(X\Theta=D\)，并在保留约束的零空间中求增量，才能从单次状态反解进入共享权重。已有代码采用增广最小二乘和实际自由回放，能力与本轮非线性有效域推导可以组合，但不能跳过可达性、表示条件和新轨迹验证。[HCSN 架构与已有反解审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md)

本轮直接读取的新 `program.py` 把七个角色的 14 通道解析数值规则写入四维 \((signal,target,uncertainty,budget)\) 格点；`model.py` 实际读取局部格点、角色矩阵并推进隐式 HCSN 状态。三个大规模标签对应更密的同一组规则采样，源码明确登记零梯度、零 optimizer、零标签拟合，并提供紧凑 `AnalyticStem` 作对照。其信息来源是显式规则，网格增大提升的是数值表示分辨率，独立语义知识量不会随格点数自动增长。这项实现是真实可消费的数值 stem，当前输入合同也明确没有 tokenizer。[权重生成程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/program.py)；[实际参数消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/model.py)

九个已审计的 Agentd、Neuron、NDU、Cell 与能力登记文件，已再次从更新后的 main `c0f2ddbc9fc412f910709ca9ee6585d26336e1d5` 读取，Git blob 均与上文初始 main 一致。HCSN 新线的数学、数值与原生化进展应纳入发展路线，同时不能把它们当成这些产品 owner 已自动接通的证明。[主线复核记录](MAIN_SOURCE_REFRESH.json)

同一 c0f 版本还包含三档四维规则场的实际写入和执行收据，参数分别为 **99,550,567 / 498,550,119 / 998,191,653**，不能再描述成仅有虚拟规模。然而同一任务下 **1,438 参数 compact** 的场中位延迟 11.950 μs、完整 step 241.065 μs，明显低于三档网格的场 587–671 μs、step 854–913 μs，且误差更小。数据来自固定归档的同协议比较，未控制 OS cache，不是普遍性能排名。该快照中新 dense event stem 的构造资格只有 37,212 参数；这个旧快照范围已被下一段的新独立执行记录推进。两套架构的参数计数、输入语义和执行记录分别保留。[c0f HCSN 追加审计及 16 项来源](HCSN_LATEST_ADDENDUM_ZH.md)

**最新 main `0ee2e903989acacb471fdb183b163f6d6208fd88` 已归档三个实际稠密 direct-stem 的 CPU 构造和 AMD Radeon 890M GPU 功能核对。** 三档参数分别为 **100,824,092 / 503,687,196 / 996,692,508**，每档原有 18 门全部通过，独立列出的 CPU/GPU 数值诊断也通过；完整资格子进程分别为 10.672394、26.106991、52.576657 秒。执行源码属于冻结 v1 `9f30703313a5e8f9f50860792524c18e8f3fc642`，后续 reporting v2 没有重跑三尺度资格。三档都执行了 ACT head 有限锚点编辑、完整 consumer、冷加载和回滚。它们是 32 维数值事件输入的两状态骨干，七个 head 仍是坐标探针，`semantic_quality_claim`、`NDU_quality_claim`、`production_admission` 均为 false。没有匹配的已训练或紧凑解析基线速度比较，不能从十亿个直接写入的参数推导十亿参数语言模型的知识能力。[新三尺度原始记录与范围](MAIN_LATEST_REFRESH_20261227_ZH.md)

同一新版还有 0.1B local-session v1.2：三个实际进程完成同配置 CPU 的 baseline/prefix/resume，十类输出逐字节一致，十种身份变化被拒绝；198,326 字节 snapshot，编排 wall 11.948370515 秒。其范围是研究本地续算，没有 production owner/fencing authority，没有 head edit。private-ci 的 `codex-rs`、`docs`、`evidence` 根子树仍与初始审计相同，因此新研究执行并未自动改变产品接线。[最新树身份与来源清单](MAIN_LATEST_REFRESH_20261227.json)

真实编辑、保护、冷加载与回滚已经执行；任务效用仍需改善。三状态路线的 1,762 参数预算控制器平均成本 0.168090670，零动作基线 0.168976286，平均约改善 0.52%；但仅 4 胜、12 负，中位成本差 +0.030611846，反转、切换和斜坡任务全负。这个任务结果不自动移植为新 direct-stem 的质量结论。当前 Rust PFT V1 又限定 2–16 个 owner、每 owner 恰一片、每片最多 64 MiB，完整 F32 容量最多 268,435,456 参数；研究 V2 多 chunk 格式仍需实际 native admission/decoder 才能承接完整 0.5B/1B。这些是明确的收益与集成缺口。

### PoN 的实际学习交接

补充读取 Trillionnium-Chain main `660e56ddb933c9a30740599d86ea932d07dc6f5e` 的现行交接文档、历史真实模型采纳报告及阶段核对代码。其产品分工把大规模训练与推理放在链外，链侧承接精确工件、任务接受、发布与结算事实；学习、选择、真实加载和下一任务仍由既有 Hepta owner 承担。[现行 Hepta 交接](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/protocol/pon-nakamoto-v1/details/HEPTA_HANDOFF.md)

2026-11-08 的归档报告记录两次真实的 10 步训练及原生生命周期：一例采纳新候选，一例回归后保留完整父模型，均有后续加载与冷恢复。采纳候选在四道已曝光题上由 1/4 提高为 2/4，方式是全部回答 no；下一任务也回答 no 并答错。因此，不能把现有链路描述成“完全没有真实训练”，也不能由此次采纳推出持续学习有效。该结果属于研究 owner 范围，未成为普通产品全链路的三代有效改进。本轮只复核归档报告及其来源身份，没有重跑这些历史训练。[实际模型采纳及保留父模型报告](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/hepta-real-native-adoption-20261108/README.md)

对本研究而言，PoN 可以承接可核对的参数场候选与评价事实；“网络确认某个工件”不等于“该工件改善了模型”。本轮分片求解可以为前者供应真实参数，后者仍需要与已安装父模型比较的实际训练、评价、加载及未来任务结果。这也解释了为何全量目标的关键出口是有效学习和下一代消费，而不只是增加账本或消息节点。

## 八、HIA 有用之处与实现边界

HIA 已经有直接构造权重的原生实例：Q48 READ-bias 构造器求可行区间中的最小绝对值整数；Q53 maximum-margin 实例直接优化受限整数权重，并送入实际 affine159 kernel。后者保留 32 次 optimizer 调用和 8 次 affine 调用的精确比较记录，范围是八个归档状态、一个可编辑坐标。这是可复用的真实有限子问题成果，主机仍负责提供并绑定比较包络、参数域与舍入条件。[原生权重构造](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/examples/hia_maxmargin_q53/README.md)

c0f HCSN 版本增加了完整、有界的单 cell HIA moving-implicit phase：边界松弛、Call/Risk 表格读取、32 次二分、recovery 与输出都在原生代码中执行。归档 7×256=**1,792 步**，相对独立演化浮点参考的最大 x 差 **8.982329e−4**、真实物理方程残差 **4.965885e−5**；禁用 Python oracle 后仍能调用。它实证了 HIA 可承载真实求解内核。现有 baseline/candidate 是同一 ELF，没有速度提升证据；`full_foundation_model_native=false`、`runtime_slot_changed=false`，全输入统一误差界和整个模型原生化仍待完成。[原生轨迹资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/hia_phase/LOCAL_TRAJECTORY_QUALIFICATION.json)

最新 0ee2e903 另有两状态仿射 renewal Q24 原生核：12 条各 512 步轨迹，共 **6,144 状态步、12,852 次 native 调用**，与整数参考的 word 差为零，相对 F64 两状态最大误差约 **1.33835e−6 / 1.27452e−6**。固定实系数的统一量化误差界为 **8.69234e−6**，不覆盖未计入的上游系数制备误差。该核只计算两状态递推，矩阵、通道、归一化、gate 和 head 仍在外部，运行时 slot 未切换。新的有界核扩大了 HIA 的可用算子范围，完整模型和全成本 NDU 资格仍开放。[两状态原始资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/hia_renewal/QUALIFICATION.json)

因此，HIA 最直接的下一步是实现本轮已明确的数值算子：局部矩与 JVP/VJP、共享归约、稳定线性求解、约束与残差检查、确定布局的权重输出，以及独立 reference replay。语言层可以减少执行和调度成本，保持坐标、溢出、舍入及版本语义；它不增加输入输出中不存在的识别信息。原生化应在同精度、同任务质量、同完整成本口径下评价。

Runtime 已有独立 safetensors 候选编辑、恢复和有界 F32 linear forward，可支撑确切字节的发布与回滚；它们尚不是整个 Transformer 训练器。HeptaTorch 当前验收 ledger 为 HOLD，完整 PyTorch 重写未完成，accelerator、distributed 和最终集成仍开放。本轮宽词表 200 步由 NumPy/SciPy CPU 实现，不能登记为 HIA 训练吞吐资格。[工件运行时](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/docs/weight-runtime/NATIVE_ARTIFACTS.md)；[HeptaTorch 验收状态](https://github.com/TrillionniumFoundation/HeptaTorch/blob/5475867f9ca08c4a7a192796fdee896b0e489c32/compatibility/full-acceptance.json)

最新 HeptaTorch `c5bfac80356b7307869aa8d2f92d890f2f1298a2` 的实际冷构建记录进一步明确：64 个 compiler 子进程均成功，原 16 MiB 上限下 linker exit 2；需要 16,834,560 字节，超出 57,344 字节，没有生成新的 native image，两个 318 用例 workload 没有启动。这是实际链接容量瓶颈，不能用六阶段源级门的通过替代运行资格。[实际诊断](https://github.com/TrillionniumFoundation/HeptaTorch/blob/c5bfac80356b7307869aa8d2f92d890f2f1298a2/validation/r47-c192-original16MiB-link-diagnosis-v1/DIAGNOSIS.json)

当前 PFT 论文也保留了效率异质性：校准后的 myopic-minus-rolling 目标均值，14M 为 +7.947818，70M 为 −1.046675，指定计算价格下的 70M 结果仍为负。论文的有限数值等价和本轮同机耗时进展应保留，同时需要更广泛的任务与成本验证。[论文科学缺口与保留结果](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/review/remaining_scientific_gaps.txt)

## 九、剩余关键目标与下一步验收出口

**第一，扩展已验证的共享模型类。** 本轮已完成允许全部 27 个物理参数编辑的小模型资格，并在六目标任务上达到固定表示层最优读出无法达到的原严格边界。继续扩展有代表性的表示任务，报告可观察 rank、条件数、保留约束与实际非线性误差。面向更大模型时，优先扩展有意义的参数块与表示能力；单纯把已精确的读出再求一次，不会补回冻结表示缺失的信息。对一般唯一历史权重反演，应保留已证明的非唯一性，而采用明确的先验选择问题。

**第二，解决未见任务收益。** 冻结真实模型、输入信息、候选、预算和强基线后，在从未参与拟合或选择的新队列评价平均、尾部、保留能力及实际任务效用。已有八 token、tail 和共享场的成功与失败全部进入比较；新方案应解释它修复了哪类失败，而不是重复使用已曝光文章。NDU 还需独立未来结果和支持条件，训练目标下降不足以完成这一步。

**第三，扩展多宿主结果并完成故障闭环。** 本轮已完成两个真实宿主、相同目标与实际参数 owner 的等价训练，成本按网络发送、等待、初始化、核验和回收分别保留。下一步是有代表性的网络与工作量，以及同质量的稳定资源比较。当前 PREPARED/COMMITTED 只覆盖无故障同步轮次，进程在局部提交后崩溃仍可能造成不同版本，需要独立的恢复或失败处置资格。

**第四，连接产品 owner 与下一代工件。** 将已完成的 typed F64 profile、原始分片 loader、hidden 特征生成器和实际 logits 消费接入完整 Agentd actor，建立在线 hidden/base logits 的同次来源，完成 CURRENT 撤销/过期、独立候选选择、下一 generation 加载与恢复。同步更新 PFT 工程引用的实际理论对象；当前 NDU spec 仍引用旧 ICLR R26/R29，需逐条核对条件后接入本轮 JMLR 版本，而非只替换链接。

**第五，验证原生化的完整净收益。** 复用已经实现的 HIA 有界求解内核，保留独立数值参考，再逐步增加真实数据与多节点工作量。把表示提取、导数、求解、通信、候选检查、工件加载与故障成本一起计入。当前已取得局部数学闭合、真实同机和两宿主参数持有实验；广域高效训练、完整 foundation model 泛化与全部原目标 blocker 仍需上述证据。

## 十、相关已发表研究与必要比较

- [Maximum Principle Based Algorithms for Deep Learning，JMLR 2018](https://jmlr.org/papers/v18/17-653.html)：将训练转为状态、协态与 Hamiltonian 控制求解，说明替代常规参数梯度更新的路线有严格基础；前后向轨迹和 Hamiltonian 求解仍需要计算。
- [Fed3R，ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html)：在预训练特征上闭式求 ridge 分类器，是本研究可加统计和直接 readout 求解的必要基线。作者另外区分后续特征微调。
- [Aligned Diffusion Schrödinger Bridges，UAI 2023](https://proceedings.mlr.press/v216/somnath23a.html)：端点数据具有配对关系时，应保留该信息；仅匹配边缘分布会改变问题。
- [DiLoCo scaling，NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/99acb4c087266e80b547aed79247266b-Abstract-Conference.html) 与 [Factored Gossip DiLoCo，ICML 2026](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html)：真实低带宽训练已有低频同步和近似混合基线；新的效益主张应匹配模型、token、调参、网络与质量。
- [Backward SDEs-based Diffusion for Physics-Constrained Generation，ICML 2026](https://proceedings.mlr.press/v306/wang26c.html)：在冻结 score-SDE 系数下，由终端约束反求先验状态；这是状态反演的正结果，不能当作未知模型权重的识别定理。

本节核对的是上述官方出版页面及其可读取的原文范围。各论文的唯一性、收敛与经验效率依赖各自信息条件；应用到本研究需重新建立对应关系。
