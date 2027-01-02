# HCSN 跨仓进度审计、固定预算 FBSDE 与重构决定

日期：2027-01-01，America/New_York。主仓：TrillionniumFoundation/hepta-private-ci。

## 1. 结论与已落实工作

建议把可解析耦合 FBSDE 发展为 HCSN 的一种控制层，保留首达、reset、确定不应期年龄、完整 belief 与事实程序状态。当前证据支持这一具体扩展，不支持为了“有解析解”整体替换现有 HCSN，或据此承诺所有任务、速度、稳定性与学习能力同时提高。

本轮已经完成一条实际实现链：固定原终点、固定起点求得的预算乘子、保留历史计数与跨 cell 费用，计算后续完整状态上的价值、风险、动作与 Z。代码接在既有 R19 目录；独立高精度参考、有限面板和真实 Colab 执行均有独立身份。第二个增量进一步构造双 cell 的完整物理单步核，核对多次命中、不应期、确定原子及原目标的组合关系。

已发布的源码、数学与审计增量：

- [反馈器及独立参考，5b068d19](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5b068d1927e00699835ff7c5f02a4642e3a96445)。
- [第一轮资格、云端原件与证明补件，710693ab](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/710693ab5068235c173ab28067524fb4b0407d13)。
- [完整物理核的冻结参考、协议和推导，b892c654](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b892c6542b3b52fc780efdcdfb300feb9aa6862b)。

- [已回收完整核结果及明确缺口，64bea0bc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/64bea0bc04ed9ac7e9bc4aa38a39e076159bac0e)。
- [完整research目录元数据，b16af72e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b16af72e22148822ae4956c71bf6e508e480de83)。
- [207模块进度及来源身份，38d2d070](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/38d2d0709b4ec52dda4a4b69e94ef05a4931cf49)。
- [动作幅度约束推导，a609fb85](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a609fb859425294f779d9d59c55dfb981f75f4e1)。

每次发布均读取当时 main，核对相关前像，再以 expected_sha 更新；保留其他并发任务的提交，没有强推。完整核的运行回收状态、后续发布以及模块覆盖以各自规范结果目录与本报告后附的审计清单为准。

## 2. 审计范围与版本

当前连接可见 **41 个仓库**：37 个 TrillionniumFoundation 仓库与 4 个 ProfHepta 仓库。逐仓默认分支 HCSN 字面索引共返回 340 条命中，7 仓有命中、34 仓零命中；主仓与 hepta-papers 各触及 100 条上限。零命中、目录完整和全文语义审阅是不同覆盖层。索引也不是各仓同一时刻的原子快照。[跨仓清单](CROSS_REPOSITORY_DISCOVERY.json)、[个人仓补充](PERSONAL_REPOSITORY_SUPPLEMENT.json)与[跨仓分析](CROSS_REPOSITORY_REVIEW_ZH.md)保留具体范围。

主仓核心结构固定在 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`：`tools/hcsn` 有 207 个顶层模块目录、6 个顶层文件；递归树共 5,350 项，其中 4,768 个 blob 路径、582 个子目录。原遍历逐层复核包括根在内的 583 个 tree 对象身份。模块进度入口与核心源码/理论深读另列，不能把路径扫描称为全部证明或全部测试已审完。

实际消费者另固定在较新的 `1533030be50eb790c62095c4c766a631a43329f4`。其读取是对 Rust、HIA、NDU 与 owner 路径的增量补审，不回写 8403 的原目录数量。旧 185/199/201 模块表、273 个命名分支审计和旧快照继续保留其时点；本次没有把“273 个命名 refs”扩写为所有分支。

[207模块进度清单](MODULE_PROGRESS_207_ZH.md)有152个模块的进度内容审阅：143个全文报告模块、9个完整JSON解析及进度字段审阅模块；原55个目录已另完成限定主入口补审，保留两种不同深度。205份来源合计4,283,234字节全部核blob，包含188份全文进度审阅及17份JSON进度字段审阅，未逐数审完大型数组。

[55目录补件](source_supplement_55/MODULE_PROGRESS_SUPPLEMENT_55_ZH.md)全文审阅34个Python、16个Rust、4份ABI/协议Markdown和1份JSON协议，共475,011字节；加12份关联报告后为67份、527,010字节。原152个报告覆盖保持原身份。6个模块有明确关联的完成报告，Gaussian-node R1仍仅 authored/AST、candidate calls和provider dispatch均为0，计划1524比较等数字不能记成已通过。跨head报告不对8403全部代码转授资格。

同一1533030b的完整research元数据已通过分区获取和Git树重组补齐：38,997条目、32,469个blob路径、6,528个目录路径，包括根的6,529条树路径全部匹配，未解决子树0；对应4,933个不同tree对象。398次递归请求397成功，原NDU大分区失败经163子树分解闭合。名称筛选的57研究线和1193报告候选不是1193独立成果；[完整索引](research_tree/RESEARCH_TREE_COMPLETION_ZH.md)保留原错误和边界。

[57行研究概览](research_overview/DIRECTORY_OVERVIEW_57_ZH.md)初轮52目录有内容入口，5目录没有规范顶层入口。原72份入口含68份新全文进度审阅、3份同blob全文复用、1份FBSDE原选段加前51行；自由边界README明确跳转R2后，再取主文结论/边界选段及完整解析的75项ledger进度字段。共74份、918,700字节来源精确核对；五个目录的子包/源码补审独立记录。

五个原无顶层入口目录随后已完成[子包/源码补审](research_supplement_5/DIRECTORY_SUPPLEMENT_5_ZH.md)：47份全文进度、实现作用与适用范围材料，270,193字节、3,654行、47个不同blob。57条名称相关研究线由此都有明确内容审阅条目，深度仍按原概览与补件分列，未逐式重证全部数学或重验全部运行。两份关联实际报告的reviewer源码身份已核对；PFT三份整合审阅将历史PREPARED与后续18组/174检查、Phase4的7条hybrid/16次ODE/5次exact API结果区分。regime、dense64、renewal任务门失败以及HAR所选入口缺最终TEST结果继续保留，不据协议推定成败。

跨仓重点如下。

| 仓库/分支 | 本轮固定身份 | 对重构决定的影响 |
|---|---|---|
| hepta-private-ci 核心 | 8403ecd7 | R19 物理核、解析控制、Phase、owner 与原生资格 |
| hepta-private-ci 消费者 | 1533030b | 核对现有真实输入、状态、输出与采用合同 |
| hepta-papers/main | 43ed79bb | HCSN 11 维不可行、77 维二次提升、标量 LQ 已有基准 |
| hepta-papers/journal/jmlr | 258550eb | 正式 PFT 的耦合适定性、参数不可辨识、观测稳定性与 Riccati |
| NDU | aa2c161c | 实际写入、完整生命周期费用与未完成的独立确认 |
| hepta-runtime | 837d0b1b | 有界 ridge、有限 DAG Bellman、已有云计算与回滚机制 |
| heptatrader | a8711309 | encoder 兼容与 writer/rollback 已有审阅；没有由此证明 PRICE/ACT 提升 |

theta-theory、HeptaTorch 的所列 HCSN 命中属于归档编码子串；heptavideo 的命中是共享计算资源记录。这些没有被计为 HCSN 模型理论或多模态实现。正式 PFT 的具体树范围见 [PAPERS_TREE_COVERAGE.json](PAPERS_TREE_COVERAGE.json)，不以默认分支替代实际投稿分支。

## 3. 为什么选控制层扩展

HCSN 的主要应用要求同时保留几个对象：事件发生时间、reset 后状态、物理等待、在给定观察信息下的 belief、累计资源与费用、外部动作及其回执。把它们统一写进状态后，可以讨论同一个控制问题的值函数与 FBSDE；只替换一个连续方程并不能保证这些对象还在。

| 方案 | 适合解决的问题 | 当前边界 |
|---|---|---|
| 匹配二次费用的首达/reset 计数控制 | 已知被动物理下的事件率、共同资源风险与在线反馈 | 有限计数、已知信息、结构匹配；本轮已有实现与有限资格 |
| LQ/Riccati 耦合 FBSDE | 局部线性参数场、二次跟踪费用、可观测状态 | 原仓已有标量和参数场结果；不能把离散外部动作等同连续可控漂移 |
| Phase CTMC/belief | 已知隐藏状态转移律下的实时预测与 owner 消费 | Erlang 驻留律与确定不应期不是同一物理模型 |
| 一般非线性全耦合 FBSDE | 更丰富的互作用、递归效用与部分观察 | 需要适定性、离散化/近似误差和真实费用资格；没有一般闭式解保证 |

因此，应统一状态和费用合同、复用已有解析核，给每种可解家族独立能力声明。HIA 可承担有界数值求值、状态持久化、费用与动作接口；语言本身不会令不可辨识问题变得唯一，也不会令一般 FBSDE 自动可解。


当前应用要求可进一步拆开：多模态encoder、观察律、可生成输出集合和decoder仍需学习/校准；FBSDE只能对已声明状态、动作和效用作动态权衡。HeptaTrader仓内writer/rollback不证明PRICE/ACT提高，本轮未查看pocket4活跃权重。手机/Agent的离散动作、幅度、延迟、失败收费和回执应进入原问题，本轮没有设备执行。权重编辑仍受辨识性、读出容量和独立保持约束。

统一层次宜为观察/encoder与belief、首达/reset/年龄物理层、按问题选择解析或受限方法的控制层、原Cell owner执行与费用/回执。参数场/读出学习独立验收，不用一次控制问题的精确求值替代模型学习。

## 4. 可解析结构到底要求什么

考虑已知扩散控制

\[
dX_t=(b(X_t)+B(X_t)u_t)dt+\Sigma(X_t)dW_t,
\quad A=\Sigma\Sigma^\top,
\]

运行控制费用为 \(\frac12u^\top Ru\)。HJB 的控制非线性项由 \(BR^{-1}B^\top\) 决定。当

\[
A=\lambda BR^{-1}B^\top
\]

成立时，Cole–Hopf 变换 \(H=\exp(-V/\lambda)\) 可消去这一梯度平方项。还须正确处理首达费用、reset 拼接、年龄输运、终点和信息约束。这是线性化结构条件；是否能快速求出 H 又是下一层问题。

尤其要区分：**非线性的漂移耦合不必破坏上述代数线性化，但通常破坏当前独立被动核的乘积分解与有限计数求和公式。** 相关噪声也不能简单一概排除：若重新匹配控制费用，某些线性化仍可能成立；当前实现没有获得这类物理核的资格。Feynman–Kac 表示并不等于已有高效闭式求值器。

这些结构与已发表的路径积分控制、熵表示和耦合 FBSDE 适定性理论相容。一般耦合 FBSDE 的存在唯一性仍依赖单调性、局部时域、正则性或其他明确条件；不能仅凭把方程写成前向—后向形式就宣称全局可解。文末列出对应的一手文献。

### 4.1 本轮固定预算族

被动 cell 在 active 阶段采用

\[
dX_i=-\beta_i\,dt+\sqrt{2D_i}\,dW_i,
\]

首达零点后 reset，并等待确定不应期；状态保留 active 坐标或真实年龄。以计数势 \(F(n)\) 表示单节点及 pair 费用，资源越界事件记为 \(A\)。起点选定并存储 \(\delta\)，后续时刻保留同一绝对终点和该数值。定义

\[
H_\delta(t,S)=E_P\left[\exp\left(-\frac{F(N_T)-F(n_t)+\delta 1_A}{\lambda}\right)\mid S_t=S\right].
\]

对应

\[
V_\delta=g-\lambda\log H_\delta,\qquad
q_\delta=Q_\delta(A\mid\mathcal F_t),\qquad
J_\delta=V_\delta-\delta q_\delta.
\]

\(V_\delta\) 包含惩罚，\(J_\delta\) 是这条固定策略在原业务费用下的 continuation。控制从 \(V_\delta\) 导出；不能把 \(J_\delta\) 的梯度直接当作同一最优控制。

对控制费用 \(\lambda u_i^2/(4D_i)\)，

\[
u_i=2D_i\partial_{x_i}\log H_\delta,
\qquad Z_i=\sqrt{2D_i}\,\partial_{x_i}V_\delta.
\]

在受控弱律下的 active 区域，前向漂移为 \(-\beta_i-\sqrt{2D_i}Z_i/\lambda\)，后向过程满足

\[
dY_t=-\frac{\|Z_t\|^2}{2\lambda}dt+Z_t\cdot dW_t-dF(n_t).
\]

计数费用用势差支付；同时发生的多事件可用联合势差或正确更新历史后的望远镜求和。确定释放本身不额外收费。有限势和有限乘子给出正密度及有限熵，支持弱律/有限能量构造；这不自动证明任意状态参数下存在唯一强解。

### 4.2 风险不是每个时刻都重新承诺一次

起点机会约束控制 \(Q(A)\le\varepsilon\)。一旦具体历史已经发生，条件风险可能超过 \(\varepsilon\)，甚至等于 1。若每个中间状态都重新拟合乘子并要求风险回到起点上限，就改变了起点选定的路径律和时间一致性。本轮将起点求解与固定乘子继续执行分成两个接口。

若资源已越界，惩罚成为常数；系统仍要返回合法的剩余业务价值和动作。\(\varepsilon=0\) 的条件化极限还可能有有限相对熵，但不再是有限正倾斜参数的等价律。当前 finite-dual API 明确不接受这一极限，不能把 API 拒绝改写成所有零风险控制在数学上都不存在。

### 4.3 有限能量也不等于硬件可执行

单事件模型沿 \(x=c\sqrt{s}\)、余时 \(s\downarrow0\) 的反馈可能按 \(s^{-1/2}\) 增长。实际手机、机器人或交易动作有幅度、频率、延时和离散化限制，必须把这些约束纳入原问题。

固定乘子下的原目标比较还包含风险差：

\[
J(\hat u)-J(u_\delta)=
E_{\hat u}\!\int\sum_i\frac{\lambda}{4D_i}
(\hat u_i-u_{\delta,i})^2dt
-\delta\{Q_{\hat u}(A)-Q_{u_\delta}(A)\}.
\]

直接裁剪反馈可能改变风险；较低业务费用不能单独解释为在相同约束下更优。已有 [控制性能界](../../hcsn_fbsde_review_20261231/control_performance_20270101/THEORY_ZH.md)继续记录相位残差、终端误差、边界拼接和执行偏差。有限点上的小残差不是全域误差界。

本轮[动作幅度约束补件](../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/ACTUATOR_CONSTRAINT_EXTENSION_ZH.md)完成平方后得到非负加权投影距离ρK。受限最优动作使用受限值函数VδK的梯度；裁剪自由动作只是候选。Cole–Hopf后仍有依赖∇logH的非线性剩余项；惩罚目标差沿实际裁剪律积分ρK，原业务差还要扣除δ倍风险差。原自由动作在整个相关可达域已满足幅度集，才可按这一充分条件直接复用。这里未新增科学或设备资格。55目录源码补审还发现，既有round9 native schedule要求有限且绝对值至多1的driver，并只接收1或16段提交；它与新反馈u之间仍要明确单位和时序映射。round8纯物理probe明确native_owner_used=false，不能计为owner恢复。

## 5. 已实现的数值接口与四项修复

规范入口为 [fixed_budget_feedback_20270101](../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/README_ZH.md)。实现提供 `initial_state`、`solve_initial_budget` 和 `evaluate_fixed_feedback`。准入范围为 1–4 cell、每 cell 根历史 0–64、受物理可达性约束的新计数至多 8、完整联合计数网格至多 4096。模型费用按输入 binary64 的精确有理值组合；完整费用跨度与乘子合计受 512λ 的范围门约束。

新增接口及独立参考采用Python，当前资格不等于HIA原生移植；被动核仍为已知独立Brownian cell，跨cell费用在共同倾斜律下产生联合反馈。

准入上限不等于已经遍历了每个允许输入。第一轮实际最大联合计数网格为 81。状态时间采用 origin/duration/elapsed 分离；origin=2^53 时仍保留独立 duration=3，无法精确表示的剩余时间明确拒绝。代码不做随机路径采样、时间步进、重复拟合乘子或 owner 写入。

独立参考暴露并修复了四个实际数值问题：

| 问题 | 修复及意义 |
|---|---|
| 已确定越界时，巨大惩罚吞掉微小原业务值 | 先移除条件常数惩罚，保留原目标 continuation |
| 条件风险接近 1 时舍入超过 1 或抹去小尾 | 使用正的两侧尾与稳定 logistic；小尾参与导数，不以 `1-risk` 反推 |
| 先分别舍入费用和乘子，丢失微小残差 | 先做精确有理相加，再进入指数范围与求值 |
| λ 很大时，直接平方价值梯度发生中间溢出 | 按 λD(∂logH)² 的等价结构计算，保留可表示的最终结果 |

`CountPotential` 只增加显式历史增量关键字和相应非空分支。移除这一个新参数及其守卫块后，完整 AST 与原文件一致；[兼容记录](COUNT_POTENTIAL_COMPATIBILITY.json)保存具体差量。这证明默认调用路径结构保持，不把旧依赖上的资格转移给任何新源码。旧冻结理论/README 本身也是 manifest 的输入，因此未修改；新增证明单独放在实现目录的 `THEORY_EXTENSION_ZH.md`。

在后继main 1eae859c上，六份反馈/参考源及完整核五项协议/源码仍与各自发布身份一致；[11项复核](CURRENT_SOURCE_IDENTITY.json)不扩张为整个main资格。

## 6. 实际执行与证据口径

### 6.1 第一轮：固定反馈、独立高精度参考与单事件 tower

本地和 Colab 各完成同一套 **2129 检查**：25 个正向面板、3 个正向起点拟合、18 个拒绝案例（13 类）。单次运行实际 335 次候选入口，320 成功、15 预期拒绝；6 次拟合入口中3成功、3预期拒绝；75 位参考调用28次。288次单事件 tower 节点调用已包含在335内。两个后端执行同一套案例，不增加独立任务数。

单事件物理核把 killed Gaussian 与首达后年龄纳入；Gauss 96 的质量误差约 3.90e-15，风险 tower 误差约 4.27e-16。解析尾界的数值求值约 4.98e-19，未做向外舍入区间证明。第一轮本地 V1 仅修正了运行计数，候选和案例没变；旧计数及补丁保留在 history 目录。

一次同模型比较中，δ=0 的风险约0.516206、原费用约0.0831783；δ=1.2 的风险约0.192297、原费用约0.262450。它展示风险与控制费用的取舍，不能写成所有指标共同提高。

原 Colab 请求完成、原件逐项回收、全新科学子进程身份确认，且该请求自己的 kernel/runtime 已释放。科学执行约1.50秒是该有限套件时长，既不是整体研究用时，也不是跨设备性能基准。后端版本不同但 CASES 完整字节一致。具体来源、完整计数和限制见 [RUN_ZH.md](../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/RUN_ZH.md)。

### 6.2 第二轮：完整物理核和原目标组合

完整核取状态 \(S_s\) 包含两个 cell 的相位、坐标/年龄和累计新命中计数；已付费用 \(\Delta F(S_s)\) 可从该状态重建。定义

\[
Q_s(dS)=P_s(dS)e^{-\Delta F(S)/\lambda}
\frac{H_\delta(s,S)}{H_\delta(0,S_0)}.
\]

于是质量与风险 tower 成立；由于完整前缀密度仅依赖此充分状态，完整状态核 KL 等于前缀路径 KL，并有

\[
E_Q[\Delta F+J_\delta(s,S_s)]
+\lambda\mathrm{KL}(Q_s\Vert P_s)=J_\delta(0,S_0).
\]

该原目标恒等式与质量/风险 tower 数学相关，不能计成三个独立能力提升实验。粗化观察后的 KL 通常不能代替完整状态 KL。

三例分别覆盖：两 active cell 且 split 前有实质正概率两次命中；保留不应期年龄原子及零资源权重；恰好释放的 reset 原子、负 pair 费用以及 origin=2^53。独立参考重新实现首达密度、killed Gaussian 与物理层/原子，不调用候选物理 helper。

本轮 V2 的本地已观察运行和独立 Colab 运行各有 **14,735 次候选调用全部成功、44,273 项混合检查**。其中独立参考共48,756个状态网格点，最大精网格28,224点；实际候选最大节点网格14,400点。这个节点网格数与每次反馈调用内部的联合计数网格上限4096不是同一个维度。

| 面板 | 精网格质量误差 | 风险误差 | 原目标误差 |
|---|---:|---:|---:|
| 两 active、多事件、正 pair cost | 约2.85e-10 | 约5.74e-11 | 约2.59e-10 |
| 保留年龄原子、零资源权重 | 约9.06e-14 | 约9.14e-14 | 约2.91e-14 |
| 恰好释放原子、负 pair cost | 约3.25e-11 | 约1.87e-11 | 约1.05e-11 |

原 V1 第三例在20阶求积风险误差约8.38e-6，超过预定2e-6；不能记为通过。V2 保留模型、门限和六份候选源码，改为该例20/48/64阶，候选执行48阶，并提高独立参考的中间精度。主协议用独立 H 构造积分权重，再比较候选 logH/q/J；字段 `candidate_mass` 不单独证明由候选 H 重组的核质量。保存数组后处理与主门分开。

本地V1/V2数组、日志及历史后处理原件随环境中断丢失，已观察事实保留。云端十输入按发送前冻结哈希精确恢复；15件产物中11件核验回收：9件公开科学产物与2件私有attestation，stdout/stderr另计。三份云源副本下载完整性校验失败（发送前输入另有精确副本），858,900字节主npz未回收。原runtime正式核查FIXED_RUNTIME_NOT_FOUND，本任务未调用release，不能写已释放或整包交付。已回收结果、复现工具及缺口发布于64bea0bc；[回收状态](../../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/RECOVERY_STATUS_ZH.md)不以重跑伪造历史原件。

## 7. 首要能力瓶颈：表征与可实现性

正式 PFT 已区分“给定系数的 FBSDE 适定”和“由起终点辨识系数”。[附录13](https://github.com/TrillionniumFoundation/hepta-papers/blob/258550eb7ebe274ab802c8c9799e8d14df8f4b32/papers/LLM_theory/source/appendix/13_shared_static_realizability.tex)给出正扩散、真正耦合且对每组给定系数唯一可解的模型，不同参数场仍产生相同端点与整个后向过程。已知 prompt 和答案不能据此唯一反推整个历史权重场。

[附录15](https://github.com/TrillionniumFoundation/hepta-papers/blob/258550eb7ebe274ab802c8c9799e8d14df8f4b32/papers/LLM_theory/source/appendix/15_observation_design_stability.tex)要求联合状态/价值观测及明确参数族：有限基下要满列秩，还要控制最小奇异值；未加平滑先验的积分曲线求导逆不稳定。问题从形式上可辨识到数值上可恢复，仍有真实距离。

HCSN 的现成11维冻结读出已有更直接的障碍：同一639条终端约束，要求修复目标同时保持原637个正确终端与COLD，精确有理关系证明不可行。目标特征为5个旧负类特征的凸组合。换优化器、乘子、FBSDE 表示或并行节点都不改变这一函数类的可达集合。

已有二次提升将11维增加到77列，用同一639约束得到代数可行点。但该坐标基下权重范数约619,532.8893，尚缺实际77维消费者、FP32稳定性、事件保持及未见任务泛化。范数依赖特征尺度，不能仅凭这个数字宣布内在病态。旧P1/P2修复目标时新增104/96个错误，最终正确580/585，父代637；这些负结果继续保留。[详细来源](CROSS_REPOSITORY_REVIEW_ZH.md)说明应优先研究充分状态、额外有效信息和更强读出函数类。

48维posterior在固定TRAIN上满足354约束且成本在预算4内，但独立高hazard族的HCSN+q、EWMA+q分别退化4.6875、3.125个百分点，超过2个百分点保持门。fixed-H5联合dev为54.6875%，低于reservoir的60.625%；20个同任务门通过时，完整梯度forward/reverse中位耗时比仍为1.10349。这些[负结果](MODULE_PROGRESS_207_ZH.md)继续约束表征、泛化与性能结论。

## 8. 部分观察、NDU 与实际消费者

未知环境参数不能像已知可编辑配置一样处理。在 pooled Gibbs 中直接倾斜隐藏参数先验，会让策略“选择”不可控环境；即便保持先验，仍可能偷偷使用未观察参数。将 belief 加入状态后，其创新噪声通常并非任意可控，匹配条件也不自动延伸到所有 belief 方向。[部分观察理论](../../hcsn_fbsde_review_20261231/partial_observation_20270101/THEORY_ZH.md)应作为真实接线的约束。

本轮[33份实际消费者审阅](consumers/CONSUMER_AUDIT_ZH.md)识别了不同状态合同。原文371,110字节、6,963行及blob身份仍保留；当前派生说明按恢复状态重建，不冒充丢失旧稿字节。具体合同如下：

| 实际接口 | 现有语义 | 新反馈器接入前需要的工作 |
|---|---|---|
| Rust HCSNQ001 | 8 cell、40活动/8年龄 FIFO 概率网格和 Euler 传播 | 概率分布与充分 belief 到点态反馈的定义；离散化、质量与观察律合同 |
| Pen / HCSNPD01 | 24 cell 的确定阈值/reset；每次8点调用从零状态起步 | 持久随机状态、真实年龄和历史计数；不能静默当成同一随机核 |
| PhaseBeliefConfigV1 | 四态 Erlang-2 后验；forecast 只读且不推进保存状态 | 明确该隐藏律与确定不应期 Brownian 模型不同；保持原owner/journal语义 |
| NDU 现有 Q32 标量消费 | [0,1] 有界值合同 | 带符号且可能有单位的 J/V/Z 不能直接缩放塞入原值；需显式新类型/标度/费用映射 |
| BP publication | 要求真实 optimizer/gradient 及采用证据 | FBSDE 的 Z 是噪声方向价值暴露，不是自动获得的权重梯度 |

这些差异解释了为何“数学算子正确”尚未等于“端到端系统更强”。NDU 的一般递归效用/协方差驱动也不等同本轮路径熵加计数势的特定家族。接入必须说明原业务目标、状态充分性、控制作用方向、共同截止、真实外部费用及 pending/receipt，而不能仅为类型对齐改名。

fa087980的[HIA接受函数增量](CONCURRENT_HIA_INCREMENT_ZH.md)另审5份文件和295条保存比较。四路重放共享同一workload；baseline/candidate为同一13,720字节ELF，unchanged、未采用、外部成本unknown。限定整数比较与lowering资格不测量上游真实费用或证明正净收益，本次未重取原measurement/ELF。

## 9. 整理原则与剩余验收

主仓统一入口、机器台账与人读 blocker 表分别负责能力导航、精确证据和下一步退出条件。重复说明合并到这些入口，已有完整证明与失败原件保留固定路径；旧源/README若属于科学 manifest，保持其字节。相同 Git blob 不是可任意删除的文件清单，Git 本身已按对象存储去重。

原树有4544个唯一 blob，92组重复对象对应316条路径、224个额外逻辑副本；约1,053,971逻辑重复字节不等于可释放磁盘量。7组 Markdown 重复属于冻结镜像；95条空文件路径共享一个空blob 可能是正常空 stderr/stdout，必须保留其科学执行身份。

当前任务应依次闭合下面几类可验收差距，不能以一个总通过数互相抵消：

1. **同一物理模型的完整控制组合。** 当前增加有限双 cell/多事件证据；参数切换、相关噪声、一般多 cell、全域误差和树算法依赖仍需各自资格。
2. **实际消费者与充分状态。** 明确采用点态、分布、Phase 后验还是完整 belief；给有符号价值、时间、资源及动作回执类型，并保留真实 owner。
3. **共同 NDU/资源/费用。** 固定原目标及截止，计入采样、求值、等待、失败、延时和回滚成本；端点正确不足以通过。
4. **表征与学习。** 对11维不可行与77维可行进行真实消费者验证，测旧任务保持、独立泛化和精度/成本；不把仅修目标称为整体改善。
5. **原生与设备。** 原B6五库57源797测试中779通过、18失败，必需项40通过/14失败；单独Phase V5的559通过不能替代。设备/NPU任务仍要真实执行与强基线。

旧 arbitrary-prior 云任务 B9 的执行与释放仍为 UNKNOWN；本轮两个新请求不能覆盖它。B10 的原 R19 V4 云端范围已闭合，其他父级 blocker 保留各自缺口。没有创建定时续研任务，也没有把有限科学执行时长称为20小时研究或全项目完成。

Phase V5原件此前已审，5/559/14通过、实际重试0的审阅及成员摘要保留；原包当前未恢复，不能把保存审阅当作原压缩包交付。[恢复状态](PHASE_V5_RECOVERY_STATUS.json)单列。

## 10. 一手文献

- Kappen, H. J. (2005), “Path integrals and symmetry breaking for optimal control theory,” Physical Review Letters 95, 200201. https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.95.200201
- Lehec, J. (2013), “Representation formula for the entropy and functional inequalities,” Annales de l'Institut Henri Poincaré, Probabilités et Statistiques 49(3), 885–899. https://www.numdam.org/item/AIHPB_2013__49_3_885_0/
- Ma, J., Wu, Z., Zhang, D., Zhang, J. (2015), “On well-posedness of forward–backward SDEs — a unified approach,” Annals of Applied Probability 25(4), 2168–2214. https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MWZZ-AAP-published.pdf
- Park, Sungje, Tu, Stephen (2025), “Integration Matters for Learning PDEs with Backward SDEs,” NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/4aab410455f9aab47c4e312dd855ee3a-Abstract-Conference.html

最后一项支持认真处理数值积分方法的重要性，不是本轮三面板或通用HCSN能力提升的外部证明，也不表示本审计覆盖了2026年全部相关文献。
