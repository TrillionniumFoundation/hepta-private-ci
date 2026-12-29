# 七类细胞的神经科学映射与递归改进研究方案

日期：2026-12-29。对象：PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN。

## 1. 研究定位与当前基础

保留七个细胞族，把可变亚型、状态和组织结构放在族内及连接图上。七族提供稳定的职责与接口；亚型决定具体算法、时间尺度和可塑性。不能由生物细胞分类推出“七”是最优数目，应以同预算的合并、拆分和动态分化实验决定。

本方案接续同期仓库主审已经确认的实现基础：Sparse、Temporal V1/V2、CellRoleKernelV1、CellRoleEncoderV1、泛型 typed update、parent freeze/fence，以及 Rust 侧更细的角色划分。七族是研究与组织层级，Rust 的 11 个角色是实现层级，二者应通过显式映射保持一致。Communication 是横切的消息传递能力。当前工作重点是把已有内核接到真实 provider、learner、执行结果和独立评价流程；下文新增公式、状态字段及实验均为研究设计，不代表已经完成生产接线。

最新研究提供了三条直接线索。第一，发育中的细胞类型持续细化，支持稳定大类与可变亚型并存 [1]。第二，局部可塑性具有多种时间尺度，并与调制和稳态机制协作 [2–5,14]。第三，持续学习既要保留旧能力，也要保留学习新任务的能力 [7–10]。这些线索应转化为可执行机制及消融实验。

## 2. 干细胞：共享状态机与受约束的分化

建议用一个公共状态表示定义干细胞：

\[
S_i=(r_i,z_i,h_i,\theta_i,e_i,\chi_i,m_i,q_i,\nu_i).
\]

其中，\(r_i\) 是七族之一，\(z_i\) 是亚型配置，\(h_i\) 是快速运行状态，\(\theta_i\) 是可学习参数，\(e_i\) 是资格迹，\(\chi_i\) 是稳态及元可塑性状态，\(m_i\) 是记忆引用，\(q_i\) 是计算与动作预算，\(\nu_i\) 是模型、接口及谱系版本。一次分化同时产生亚型、参数初始化、输入输出类型、学习规则和资源要求，沿用公共的更新、复位、序列化和候选隔离语义。

同一族允许多个实例和亚型；同一实例可按显式状态迁移切换模式。跨族迁移必须检查接口兼容、状态转换及旧功能保持。未经评价的分化实例先作为候选运行。生物学上的连续分化 [1] 为这种表示提供动机，软件中的迁移正确性仍需由状态机与实验验证。

HIA 内核适合承担紧凑状态更新、稀疏路由、资格迹、数值约束和候选参数应用；provider 适配、外部动作、评价数据分配与结果留存需要与这些内核形成完整生命周期。typed update 与 freeze/fence 应贯穿该生命周期，避免出现内核已版本化而上游 observation 或下游 outcome 仍无法归属的情况。

## 3. 七族的机制、相互作用与验收

| 细胞族 | 机制与输入输出 | 关键相互作用 | 优先验收 |
|---|---|---|---|
| PERC | 将多模态 observation 编码为含时间、缺失标记和置信度的表征；稳定特征与快速上下文适应分离 [2] | 向 PRED、CTRL、MEM 提供同版本表征；接收受限的 LEARN 更新 | 感知漂移、输入缺失、旧任务保持、表征有效秩 |
| MEM | 分开存储情景轨迹与程序/技能记忆；按结果、惊讶度和预算进行局部回放 [6] | 为 PRED 提供真实轨迹，为 LEARN 提供训练样本；记录 ACT 结果和失败 | 前向迁移、后向迁移、遗忘、回放成本、来源追溯 |
| PRED | 学习行动条件转移与预测不确定性，输出正负残差及有限长度想象 [3,11] | 接收 PERC 状态和 ACT 结果；为 CTRL 提供分布而非仅单点预测 | 多步误差、校准、分布变化下的规划收益 |
| CTRL | 基于当前状态、价值与执行成本选择动作和学习预算；维护活动与资源反馈 [4,5] | 调节 PRED 想象长度、MEM 回放配额与 LEARN 速率；读取 VERIFY 结果 | 成功率、真实成本、饱和率、新任务适应速度 |
| VERIFY | 固定评价规则，检查 typed 候选、父代版本、真实结果和外部任务表现；分配新鲜晋级样本 [13] | 消费全部族产生的证据；输出接受、拒绝及原因；评价规则独立版本化 | 错误晋级率、数据复用、假阳性、版本错配、可复现性 |
| ACT | 执行被选动作，回传成功、失败、超时和实际成本；动作意图与实际结果分开保存 | 结果回流 PERC/PRED/MEM/CTRL；执行回执绑定父代和请求 | 幂等、失败恢复、真实环境成功率、延迟分位数 |
| LEARN | 产生参数、学习规则、亚型或连接图候选；维护资格迹和改进器版本 [7–10,12,14] | 从 MEM 和真实 ACT 结果学习；提交候选给 VERIFY；仅晋级结果进入下一代 | 同预算增益、可塑性保持、改进器迁移与递归效率 |

Communication 统一事件序号、因果时间、请求身份、模型版本和背压。它应支持局部并行与回放，而不额外充当第八个认知族。最短的真实学习回路为：PERC 观察，PRED 预测，CTRL 决策，ACT 执行，真实 outcome 回流，MEM 留存，LEARN 产生候选，VERIFY 晋级。任何环节用预制成功值替代真实结果，都会改变该实验所检验的能力。

稳态是分层机制：每个细胞有局部活动控制，CTRL 协调组织资源，VERIFY 判断外部性能。不能让其中一个机制代替其余两个。

## 4. 三因子更新与稳态的明确形式

### 4.1 资格迹、调制与更新

对连接 \(i\to j\)，设 \(a_{i,k}\) 为突触前活动，\(\psi_{j,k}\) 为局部可塑性响应，\(0\le\rho_e<1\) 为资格迹衰减：

\[
e_{ij,k+1}=\rho_e e_{ij,k}+a_{i,k}\psi_{j,k}.
\]

设预测残差 \(\varepsilon_k=y_k-\widehat y_k\)，价值误差为

\[
\delta_k=r_k-c_k+\gamma V(s_{k+1})-V(s_k).
\]

这里 \(r_k\) 是固定定义的任务收益，\(c_k\) 是实际执行成本的固定换算，\(0\le\gamma\le1\) 是折扣率。真实环境缺失结果时，相关样本保持缺失状态。由固定反馈映射 \(B_j\) 与系数 \(\beta_j\) 定义调制：

\[
M_{j,k}=\operatorname{clip}
\left(w_p B_j^{\mathsf T}\varepsilon_k+w_v \beta_j\delta_k,
-M_{\max},M_{\max}\right).
\]

可显式保存 \(\delta_k^+=\max(\delta_k,0)\) 与 \(\delta_k^-=\max(-\delta_k,0)\)，使正负通道的组合及符号可检查。若接入全局 NDU，必须明确它如何生成上述调制，以及与外部任务效用之间的对应关系。

令 \(I_{ij,k}\ge0\) 为参数重要度，\(v_{ij,k}\ge0\) 为可塑性不确定度指标，\(c_0>0\)、\(0\le g_{\min}\le g_{\max}\)，并取 \(\eta_k,\lambda,M_{\max}\ge0\)、\(W>0\)：

\[
g_{ij,k}=\operatorname{clip}
\left(\frac{v_{ij,k}}{v_{ij,k}+c_0}
\frac{1}{1+I_{ij,k}},g_{\min},g_{\max}\right),
\]

\[
\theta_{ij,k+1}=
\Pi_{[-W,W]}\!\left[
\theta_{ij,k}+\eta_k
\big(g_{ij,k}M_{j,k}e_{ij,k}-\lambda\theta_{ij,k}\big)
\right].
\]

这给出“局部资格迹 × 调制 × 可塑性增益”的候选更新规则。只有另外推导出 \(v\) 的统计模型时，才能将其称为后验方差。MESU [7] 为不确定度控制可塑性提供参考，e-prop [14] 为资格迹与学习信号的分解提供参考；上式不自动等于全局目标的精确梯度。

对含 first-passage/reset 的 HCSN，还需把连续演化、触发事件与复位映射都纳入更新的导数或有限差分核验。只处理连续段会漏掉事件时间改变的贡献。研究顺序应是可微小系统的精确对照、事件边界对照，再进入大规模在线实验。

### 4.2 局部稳态与一个可直接证明的界

令 \(o_{j,k}=\phi(v_{j,k}-b_{j,k})\)，其中 \(v_{j,k}\) 为活动驱动量、\(b_{j,k}\) 为阈值，\(\phi\) 非减，\(0<\alpha\le1\)、\(\kappa\ge0\)，以 \(\bar o\) 跟踪活动率：

\[
\bar o_{j,k+1}=(1-\alpha)\bar o_{j,k}+\alpha o_{j,k},
\qquad
b_{j,k+1}=\Pi_{\mathcal B}
\left[b_{j,k}+\kappa(\bar o_{j,k}-o_j^*)\right].
\]

当活动超过目标 \(o_j^*\) 时提高阈值。活动反馈与权重更新分别记录，便于判别“输出稳定但已失去学习能力”。同时监控有效秩、休眠单元比例、新任务学习曲线及旧任务保持 [8–10]。

**有界性命题。** 若 \(|a_{i,k}\psi_{j,k}|\le C\)、\(|e_{ij,0}|\le E_0\)、\(|\theta_{ij,0}|\le W\)，则

\[
|e_{ij,k}|\le\rho_e^k E_0+
\frac{C(1-\rho_e^k)}{1-\rho_e}
\le E:=\max\{E_0,C/(1-\rho_e)\},
\]

\[
|\theta_{ij,k}|\le W,
\qquad
|\theta_{ij,k+1}-\theta_{ij,k}|
\le\eta_k(g_{\max}M_{\max}E+\lambda W).
\]

**证明。** 迭代资格迹递推并取绝对值，得到几何级数界。区间投影保证参数范围不变；投影非扩张且当前参数在区间内，故单步变化不超过投影前变化。此命题给出数值更新的确定性范围，不承担闭环任务性能或一般非线性系统稳定性的结论。

## 5. 两种时间尺度分离

**第一种：运行状态与参数可塑性。** 快速状态 \(h\)、动作和资格迹按事件演化；参数 \(\theta\) 以较慢节奏更新。一个事件的预测、决策和结果必须绑定同一参数版本。MEM 的情景记忆可即时追加，程序记忆通过较慢回放巩固；程序性回放与情景回放可以独立发生 [6]。实验比较即时全部更新、分离更新和无回放三种设置，并报告延迟奖赏下的信用分配误差。

**第二种：细胞学习与组织/改进器演化。** 在一个代内固定细胞类型图、接口和改进器版本，让局部学习形成可比较结果；代际才提出新亚型、连接图或学习规则候选。现有 parent freeze/fence 用于构造共享父代的候选分支。候选通过独立评价后才能成为下一代父代；控制面记录新旧版本和状态迁移。时间尺度分离既可通过步长实现，也可通过冻结的阶段实现，但不能仅靠配置中写两个不同的时间常数就声称获得了随机逼近收敛。

建议按顺序验证：短期适应、长序列可塑性保持、代际改进器迁移。将三项混入一个长时间运行总分，会无法定位改善来源。

## 6. 适应性新数据晋级定理

本节复用既有 `hepta.improver-factorial.fixed-family.v1` 协议与 `admission.py` 消费者，固定来源为提交 `4c70ce172c273b4acd582653c9253a76ae28609f` 的 `research/cell_rsi_audit_20261228/improver_identifiability/`。采用其**父代优先、改进器次之**的四格顺序 `00/01/10/11`、全局候选编号及成本范围，不另建第二套晋级协议或错误预算账本。原始理论、协议、独立审阅和 `VALIDITY_ADDENDUM.md` 应一起保留。

每格质量 \(Q\in[q_-,q_+]\)，成本 \(C_r\in[0,C_{r,\max}]\) 及权重 \(\lambda_r\ge0\) 事前固定；净效用为

\[
U=Q-\sum_r\lambda_r C_r\in
[u_-,u_+]:=[q_--\sum_r\lambda_r C_{r,\max},q_+].
\]

未知成本保留 unknown，消费者拒绝；不能先填零或在看到超界后裁剪。对事前固定的线性 contrast \(D=c^{\mathsf T}U\)，逐项按系数正负选取端点，得到精确矩形支持范围 \([L,H]\)。若单格效用宽度为 \(r=u_+-u_-\)，两格简单差宽度为 \(2r\)，原始四格交互宽度为 \(4r\)。只有单格效用已统一归一到 \([0,1]\) 时，简单差才属于 \([-1,1]\)；交互仍属于 \([-2,2]\)。

设 \(\mathcal D\) 为固定任务/改进器实验块分布。全局第 \(k\) 次候选检验前，根据历史 \(\mathcal F_{k,0}\) 固定四格干预、全部效用定义、contrast 家族、样本数 \(n_k\)、门槛 \(\eta_{kh}\) 与权重 \(w_{kh}>0\)，其中 \(\sum_h w_{kh}\le1\)。使用既有约定

\[
\delta_{kh}=\frac{\alpha w_{kh}}{k(k+1)},\qquad
LCB_{kh}=\bar D_{kh}-(H_{kh}-L_{kh})
\sqrt{\frac{\log(1/\delta_{kh})}{2n_k}}.
\]

在候选和协议冻结后，取得条件 iid 的新鲜独立块。仅当 \(LCB_{kh}>\eta_{kh}\) 时声明该 contrast 超过事前门槛。**定理：** 任意一次错误效应声明的概率至多 \(\alpha\)。

**证明。** 条件于 \(\mathcal F_{k,0}\)，干预与 contrast 已固定。记 \(\mu_{kh}=E[D_{kh,i}\mid\mathcal F_{k,0}]\)。对有界独立块应用 Hoeffding 单侧界，有

\[
\Pr(LCB_{kh}>\eta_{kh},\ \mu_{kh}\le\eta_{kh}
\mid\mathcal F_{k,0})\le\delta_{kh}.
\]

取条件期望并对所有 \(k,h\) 作并集界：

\[
\Pr(\text{至少一次错误声明})
\le\sum_{k\ge1}\sum_h\delta_{kh}
\le\alpha\sum_{k\ge1}\frac1{k(k+1)}=\alpha.
\]

不同 contrast 可共享同批配对块；并集界不要求它们相互独立。单位区间效用的简单配对差是该定理宽度为 2 的特例。消费者用精确有理数、log 上界及向外平方根取整计算半径，因此不会依靠浮点舍入越过接受门槛。

\(k\) 计数所有实际最终检验，包括失败、拒绝和跨分支检验；不能逐代重置。相同块内允许共同随机数，不能把相关时间步当作独立样本。只产生一次四个子模型、随后测很多任务时，统计对象是 `fixed_offspring_tasks`；每个独立块重新执行四次改进，才是 `improver_episodes`。该区别由既有协议和消费者显式编码。

候选不能看过最终结果后继续在相同批次上调整。仅换 batch ID 不产生新数据；冻结评分代码也不能解决重复使用 holdout 的适应性过拟合 [13]。本消费者不实现可选停止，真实采样、未泄漏、隔离及全局账本由运行所有者和独立评价者核实。输出始终是条件性研究判断，`adoption_authority=false`、`rsi_established=false`；系统晋级还必须满足预定的多个效应和功能约束。

这是固定分布上的条件性晋级保证。它不保证总能找到下一次改进。若晋级形成同一条连续父子谱系，效用有界且每代至少改善固定 \(\eta>0\)，该谱系上的晋级次数至多为有限数量。因此，“无限 RSI”不应作为该命题的推论。

若 HCSN 记录的是有限内层样本的 `sample_root_cost`，还需复用既有 `METRIC_BIAS.md` 的区分：外层均值首先对应这个日志统计量的期望，并不自动对应总体指数 root-risk。要声明总体风险改善，应为各臂内层指数矩建立有效界，经单调 log 变换后把相应误差及错误预算一并计入；增加外层重复不能消除估计对象错位。

## 7. 同父代四格实验：检测改进器是否进步

遵循现有消费者的父代优先索引，记 \(M_0,M_1\) 为冻结的基准/当前父代，\(A_0,A_1\) 为冻结初代/更新后的改进器。每行的两个改进器从完全相同父代启动，获得相同训练资料和总预算 \(B\)。四格均须实际执行；不能插补缺失组合。

| 目标父代 / 改进器 | 冻结改进器 \(A_0\) | 新改进器 \(A_1\) |
|---|---|---|
| 基准父代 \(M_0\) | \(\mu_{00}\) | \(\mu_{01}\) |
| 当前父代 \(M_1\) | \(\mu_{10}\) | \(\mu_{11}\) |

其中

\[
M'_{ba,j}=A_a(M_b,D_j;B,\xi_{ba,j}),\qquad
\mu_{ba}=E[U_{ba,j}],\quad b,a\in\{0,1\}.
\]

\(U_{ba,j}\) 是在新鲜未来任务上测得的实际子模型净效用，包含既有协议要求的成本。消费者输入直接使用该四格净效用；相对父代的增益可另报，但不能混入其中改变其他 contrast。分别检验

\[
\tau_{A|0}=\mu_{01}-\mu_{00},\qquad
\tau_{A|1}=\mu_{11}-\mu_{10},\qquad
I=\tau_{A|1}-\tau_{A|0}.
\]

\(\tau_{A|0}>0\) 支持新改进器在相同基准父代上更有效；\(\tau_{A|1}>0\) 支持它在当前父代上更有效。交互 \(I>0\) 不能替代两个简单效应为正，对角差 \(\mu_{11}-\mu_{00}\) 也混合了父代与改进器变化。既有反例已经精确展示这两种误判。实验应覆盖多个冻结父代与任务族，并报告重复运行分布、置信区间、失败和退化，避免只保留最好的谱系。

预算必须包含候选生成、训练、搜索评价、回放与执行成本；更新 \(A_1\) 的额外成本另报，并同时给出计入该成本后的收益。共享 parent freeze/fence 可支持同父代可比性，仍须核对初始快速状态、记忆可见范围和 provider 版本。跨训练随机性的改进能力使用 `improver_episodes`，同一子模型上的多题结果只支持 `fixed_offspring_tasks` 范围；改进器由系统自主产生的谱系另行验证。

DGM 已展示以冻结基础模型改进工具与工作流 [12]，因此比较基线至少包括固定 agent、冻结改进器和具有候选档案的自修改 agent。架构消融包括：七族与合并角色、动态亚型与固定亚型、三因子与标准梯度对照、有无稳态、有无回放、有无可塑性保持机制。比较在等数据、等总预算条件下进行。

## 8. 基于 HIA 的落地次序

1. **贯通真实事件。** 统一 provider observation、typed encoder、role kernel、ACT outcome 与 MEM 记录的请求、时间和版本字段。把超时、缺失和失败作为真实结果。
2. **贯通候选学习。** LEARN 从版本明确的轨迹生成 typed 更新；在冻结父代上构造候选；VERIFY 核对更新目标、数值范围及评价样本身份。
3. **完成可塑性对照。** 在可重放的小型任务上比较精确更新、三因子近似、仅稳态及无学习版本；复位边界单独验证。再运行长序列任务和秩/休眠监测。
4. **完成独立晋级。** 保留发现集和每次新鲜评价集，记录全部候选；执行第 6 节规则。先验证参数改进，再验证亚型、拓扑和学习规则改进。
5. **验证递归效率。** 使用第 7 节四格设计和多个父代重复实验。达到既定外部收益、成本及保持条件后，将有证据的候选提升为新版本。

这一路线继续使用已有 typed kernels 和 freeze 基础，把仿生机制落实到真实闭环与可检验的改进效率。

## 9. 来源与核验范围

以下均为已检索到的正式发表论文。Nature 系列条目通过出版方原文索引核对题名、作者、发布日期、摘要及返回的指定正文段落；本轮直接读取其 HTML/PDF 多次失败，未声称审阅完整方法、补充材料或原始数据。2026 年高时效条目 [2–4,6] 已再次按官方 DOI 页面核对。ICML 页面核对了正式会议记录与摘要；DGM 正式 PDF 核对了研究范围与实验设置；NeurIPS 页面核对了正式记录及摘要。下面的工程设计是本方案推导，不是原论文已经验证的 Hepta 结论。

| 编号 | 作者、题名、正式发表信息 | DOI / 官方来源 | 本轮核验范围 |
|---|---|---|---|
| [1] | Gao, Y.; van Velthoven, C. T. J.; Lee, C.; et al. *Continuous cell-type diversification in mouse visual cortex development*. Nature 647, 127–142. 2025-11-05. | [10.1038/s41586-025-09644-1](https://www.nature.com/articles/s41586-025-09644-1) | 官方摘要、发育轨迹介绍及出版信息 |
| [2] | Yaeger, C. E.; Mojica Soto-Albors, R.; Liu, W.; Beltramini, A.; Harnett, M. T. *Dendritic plateau potentials drive rapid plasticity and learning in the neocortex*. Nature. 2026-12-23. | [10.1038/s41586-026-11327-4](https://www.nature.com/articles/s41586-026-11327-4) | 官方摘要、输入特异性讨论、完整作者列表和日期 |
| [3] | Meng, J. H.; Wang, X.-J. *Global error signal guides local optimization in mismatch calculation*. Nature Communications 17, 3868. 2026-03-12. | [10.1038/s41467-026-70354-x](https://www.nature.com/articles/s41467-026-70354-x) | 官方 PDF 索引的题名页、作者、日期与摘要 |
| [4] | Xu, H.; Rao, L.; Edwards, R. H. *Presynaptic homeostasis mediated by exocytosis of a SNARE protein*. Nature. 2026-10-28. | [10.1038/s41586-026-11201-3](https://www.nature.com/articles/s41586-026-11201-3) | 官方摘要、部分机制和讨论、完整作者及出版信息 |
| [5] | Sancho, L.; Boisvert, M. M.; et al. *Astrocyte CCN1 stabilizes neural circuits in the adult brain*. Nature 649, 948–958. 在线 2025-12-17；卷期 2026-01-22. | [10.1038/s41586-025-09770-w](https://www.nature.com/articles/s41586-025-09770-w) | 官方摘要、部分结果及在线/卷期日期 |
| [6] | Thompson, E. J.; Rollik, L. B.; et al.; Stephenson-Jones, M. *Replay of procedural memory is independent of the hippocampus*. Nature Neuroscience 29, 2237–2248. 2026-07-23. | [10.1038/s41593-026-02362-5](https://www.nature.com/articles/s41593-026-02362-5) | 官方摘要、病损实验及讨论；包含尚需选择性干预回放的说明 |
| [7] | Bonnet, D.; Cottart, K.; et al. *Bayesian continual learning and forgetting in neural networks*. Nature Communications 16, 9614. 2025-10-30. | [10.1038/s41467-025-64601-w](https://www.nature.com/articles/s41467-025-64601-w) | 官方摘要、MESU 方法概述、讨论中的假设与日期 |
| [8] | Dohare, S.; Hernandez-Garcia, J. F.; et al. *Loss of plasticity in deep continual learning*. Nature 632, 768–774. 2024-08-21. | [10.1038/s41586-024-07711-7](https://www.nature.com/articles/s41586-024-07711-7) | 官方摘要、持续重置机制及讨论 |
| [9] | Prakash, A.; He, N.; et al. *Spectral Collapse Drives Loss of Plasticity in Deep Continual Learning*. ICML 2026, PMLR 306, 99578–99625. | [官方会议记录](https://proceedings.mlr.press/v306/prakash26b.html)；未从记录取得 DOI | 正式记录与摘要；线性化 ReLU 结论范围 |
| [10] | Rosseau, A.; Müller, R.; Nowe, A. *Preserving Plasticity in Continual Learning via Dynamical Isometry*. ICML 2026, PMLR 306, 105718–105755. | [官方会议记录](https://proceedings.mlr.press/v306/rosseau26a.html)；未从记录取得 DOI | 正式记录与摘要；等距正则和 AdamO 描述 |
| [11] | Hafner, D.; Pasukonis, J.; Ba, J.; Lillicrap, T. *Mastering diverse control tasks through world models*. Nature 640, 647–653. 2025-04-02. | [10.1038/s41586-025-08744-2](https://www.nature.com/articles/s41586-025-08744-2) | 官方摘要、世界模型/actor–critic 设置及日期 |
| [12] | Zhang, J.; Hu, S.; Lu, C.; Lange, R.; Clune, J. *Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents*. ICLR 2026；正式记录发布 2026-01-26. | [正式论文 PDF](https://openreview.net/pdf/98932dd098fa5b83419746439f3e35a4e3cf54a3.pdf)；未从记录取得 DOI | PDF 中冻结基础模型、工具/工作流改进、候选档案及实验范围 |
| [13] | Dwork, C.; Feldman, V.; Hardt, M.; Pitassi, T.; Reingold, O.; Roth, A. *Generalization in Adaptive Data Analysis and Holdout Reuse*. NeurIPS 2015. | [官方会议记录](https://proceedings.neurips.cc/paper_files/paper/2015/hash/bad5f33780c42f2588878a9d07405083-Abstract.html)；未从记录取得 DOI | 正式记录与摘要；适应性 holdout 复用问题 |
| [14] | Bellec, G.; Scherr, F.; et al. *A solution to the learning dilemma for recurrent networks of spiking neurons*. Nature Communications 11, 3625. 2020-07-17. | [10.1038/s41467-020-17236-y](https://www.nature.com/articles/s41467-020-17236-y) | 官方摘要、e-prop 定位及出版信息 |
