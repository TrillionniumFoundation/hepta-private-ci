# 输入—输出边界、参数场与 Hepta 去中心化训练：研究审计及本轮结果

日期：2026-12-27。本轮科学源码冻结在 `0cf32885d130afd83b7c44281ce7eda3e595da3f`，研究基线为 `9c6a95edc220021af828db888ba555263b9cc29f`。

## 一、结论与审计范围

**已知输入和答案，可以构造参数学习的终端目标，并在结构明确的参数块中直接求解或迭代求解满足边界的权重。一般大模型的全部历史权重，无法仅由一对文本端点唯一反推出。** Hepta Neuron、NDU 和 HIA 可以分别承担状态与局部计算、未来效用评价、数值实现与工件执行；高效去中心化训练还需要共同参数语义、可计算算子、真实任务收益和完整成本证据。

本轮发现并筛选了 37 个仓库条目，聚焦读取 PFT 当前论文、相关研究分支、Neuron/NDU/Cell、运行时、HIA 和训练代码。这是来源固定的专题审计，不代表对所有仓库逐行复核。已完成两项实质推进：一是非线性 tanh 参数块的有效区域与局部边界求解；二是此前只有协议的词表参数分片方案，实际完成双 peer 各自持有并更新参数的固定 200 步训练。下文分别记录数学范围、实际执行和剩余目标。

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

## 七、Hepta Neuron、NDU 与 Cell 的实际位置

当前实现值得复用，不能沿用旧审计的“只有测试调用者”判断。main 提交 `52232ed6968dfb1ab94af122ea11f635ae7b2725` 已有可配置的 Agentd shared-terminal owner 调用链：读取真实 ledger，冻结数据，训练候选，发布工件，再由 current registry 加载消费。其默认 bootstrap 仍为空，需要产品显式配置；源码存在和本轮实测线上启用是两类证据。[实际 owner 调用路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)

这条训练 profile 当前处理固定状态、固定 action set 的 terminal-value 表格，最多 128 个动作、4096 个源记录。要接入本轮 50304×9 读出场，须增加真实可加载的版本化参数工件：绑定 encoder、词表、特征坐标、目标、teacher、分片布局、数值尺度、前驱及评价。把数组交给已有 owner 生命周期是合理实施路线；直接给数组换一个 tabular 名称不能完成类型和消费语义。[当前训练范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)

Hepta Neuron 已有 Q24 sparse kernel、leak/clip、局部 top-k、侧抑制、有界 homeostasis，以及持久化、crash/reopen 等接线声明。它适合承担局部状态、冻结表示上的计算与候选生命周期；eligibility trace 的当前范围是对角局部 head，不能直接用作完整 dense 权重梯度。HCSN 若参与参数求解，也要明确神经状态与可编辑参数状态的映射，不能用一个电位状态图替代权重空间的实际控制通道。[Neuron 执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/EXECUTION.md)

NDU 可以评价候选干预的未来收益、成本与继续训练价值。现有条件协方差构件求解 \(Z\Sigma=B\)，处理的是 utility 与创新增量之间的噪声敏感度；取得 \(dU/d\theta\) 仍须正确的 unroll、adjoint 或适用估计器。其外部目标、观察来源、行为策略和未来结果应固定，避免用候选自身的评分替代实际任务收益。推理时间与学习时间分开记录，拓扑变化则结束旧坐标 epoch 并声明状态迁移。[NDU 数值构件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-ndu/COVARIANCE_REGRESSION.md)；[学习与参数梯度合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/docs/learning/NDU_FBSDE_SPEC.md)

动态 Cell Split owner 尚未装入 canonical Agentd startup，状态迁移、shadow child、独立选择和路由切换仍有真实 adapter 与目标机资格要求。当前证据登记也保留 systemLearning=`L0_STATIC`、ndu=`D0_SPECIFIED_ONLY`、neuron=`N0_METAPHORICAL`。这些等级限定现有证据，没有抹去上述实现；本轮同机双 peer 成功也没有自动提升整个产品等级。[Cell Split 接线状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)；[能力证据登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/docs/evidence/CLAIMS.json)

## 八、HIA 有用之处与实现边界

HIA 已经有直接构造权重的原生实例：Q48 READ-bias 构造器求可行区间中的最小绝对值整数；Q53 maximum-margin 实例直接优化受限整数权重，并送入实际 affine159 kernel。后者保留 32 次 optimizer 调用和 8 次 affine 调用的精确比较记录，范围是八个归档状态、一个可编辑坐标。这是可复用的真实有限子问题成果，主机仍负责提供并绑定比较包络、参数域与舍入条件。[原生权重构造](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/examples/hia_maxmargin_q53/README.md)

因此，HIA 最直接的下一步是实现本轮已明确的数值算子：局部矩与 JVP/VJP、共享归约、稳定线性求解、约束与残差检查、确定布局的权重输出，以及独立 reference replay。语言层可以减少执行和调度成本，保持坐标、溢出、舍入及版本语义；它不增加输入输出中不存在的识别信息。原生化应在同精度、同任务质量、同完整成本口径下评价。

Runtime 已有独立 safetensors 候选编辑、恢复和有界 F32 linear forward，可支撑确切字节的发布与回滚；它们尚不是整个 Transformer 训练器。HeptaTorch 当前验收 ledger 为 HOLD，完整 PyTorch 重写未完成，accelerator、distributed 和最终集成仍开放。本轮宽词表 200 步由 NumPy/SciPy CPU 实现，不能登记为 HIA 训练吞吐资格。[工件运行时](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ba4ff924efcf02d166394bf6da010631de2f4eac/docs/weight-runtime/NATIVE_ARTIFACTS.md)；[HeptaTorch 验收状态](https://github.com/TrillionniumFoundation/HeptaTorch/blob/5475867f9ca08c4a7a192796fdee896b0e489c32/compatibility/full-acceptance.json)

当前 PFT 论文也保留了效率异质性：校准后的 myopic-minus-rolling 目标均值，14M 为 +7.947818，70M 为 −1.046675，指定计算价格下的 70M 结果仍为负。论文的有限数值等价和本轮同机耗时进展应保留，同时需要更广泛的任务与成本验证。[论文科学缺口与保留结果](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/review/remaining_scientific_gaps.txt)

## 九、剩余关键目标与下一步验收出口

**第一，明确要解的共享模型类。** 继续使用低维可编辑参数族、可观察目标和可写控制通道，报告 rank、条件数、保留约束与实际非线性误差。面向更大模型时，优先扩展有意义的参数块与表示能力；单纯把已精确的读出再求一次，不会补回冻结表示缺失的信息。对一般唯一历史权重反演，应保留已证明的非唯一性，而采用明确的先验选择问题。

**第二，解决未见任务收益。** 冻结真实模型、输入信息、候选、预算和强基线后，在从未参与拟合或选择的新队列评价平均、尾部、保留能力及实际任务效用。已有八 token、tail 和共享场的成功与失败全部进入比较；新方案应解释它修复了哪类失败，而不是重复使用已曝光文章。NDU 还需独立未来结果和支持条件，训练目标下降不足以完成这一步。

**第三，完成独立宿主和故障闭环。** 在两个真实宿主上保持原参数 owner 语义与同一目标，实测网络发送、等待、初始化、加载、核验及退出；按共同质量报告整体资源。当前 PREPARED/COMMITTED 只覆盖固定无故障同步轮次，进程在局部提交后崩溃仍可能造成不同版本，需要独立的恢复或失败处置资格。同机单轮数据不能填补这项记录。

**第四，连接产品 owner 与下一代工件。** 为共享读出建立可消费 profile，进入已有数据冻结、候选生成、独立选择、下一 generation 加载与恢复链。同步更新 PFT 工程引用的实际理论对象；当前 NDU spec 仍引用旧 ICLR R26/R29，需逐条核对条件后接入本轮 JMLR 版本，而非只替换链接。

**第五，验证原生化的完整净收益。** 先选已验证的小算子部署 HIA，保留独立数值参考，再逐步增加真实数据与多节点工作量。把表示提取、导数、求解、通信、候选检查、工件加载与故障成本一起计入。当前已取得局部数学闭合和真实同机参数持有实验；广域高效训练、完整 foundation model 泛化与全部原目标 blocker 仍需上述证据。

## 十、相关已发表研究与必要比较

- [Maximum Principle Based Algorithms for Deep Learning，JMLR 2018](https://jmlr.org/papers/v18/17-653.html)：将训练转为状态、协态与 Hamiltonian 控制求解，说明替代常规参数梯度更新的路线有严格基础；前后向轨迹和 Hamiltonian 求解仍需要计算。
- [Fed3R，ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html)：在预训练特征上闭式求 ridge 分类器，是本研究可加统计和直接 readout 求解的必要基线。作者另外区分后续特征微调。
- [Aligned Diffusion Schrödinger Bridges，UAI 2023](https://proceedings.mlr.press/v216/somnath23a.html)：端点数据具有配对关系时，应保留该信息；仅匹配边缘分布会改变问题。
- [DiLoCo scaling，NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/99acb4c087266e80b547aed79247266b-Abstract-Conference.html) 与 [Factored Gossip DiLoCo，ICML 2026](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html)：真实低带宽训练已有低频同步和近似混合基线；新的效益主张应匹配模型、token、调参、网络与质量。
- [Backward SDEs-based Diffusion for Physics-Constrained Generation，ICML 2026](https://proceedings.mlr.press/v306/wang26c.html)：在冻结 score-SDE 系数下，由终端约束反求先验状态；这是状态反演的正结果，不能当作未知模型权重的识别定理。

本节核对的是上述官方出版页面及其可读取的原文范围。各论文的唯一性、收敛与经验效率依赖各自信息条件；应用到本研究需重新建立对应关系。
