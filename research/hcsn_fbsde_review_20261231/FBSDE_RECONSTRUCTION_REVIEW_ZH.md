# HCSN 是否需要解析耦合 FBSDE：结构审查与接入决定

## 决定

现有证据支持把 FBSDE 作为“联合状态、未来价值与动作成本”的建模和比较工具，并在明确可解的控制子问题中使用。当前没有数学或实验依据支持把 HCSN 的 first-passage、reset、belief、连续状态传播与参数编辑全部替换为一个声称全面更强的解析 FBSDE。

最合理的实施顺序是保留已经明确的 HCSN 动力学与首达/状态算子，用真实任务定义联合价值与控制，再选择能解决该问题的动态规划、解析求解或 FBSDE 表示。新增的连续观测控制模块已经提供一个独立验证的切入点；它在给定成本模型中联合优化速率和停止，而没有声称得到通用模型能力。

## 1. 已有 HCSN 结构并不缺少“后向”数学

| 已有对象 | 当前数学内容 | FBSDE 增量应解决什么 |
|---|---|---|
| R4 连续金融反馈 | 贴现首达 Green 表示、导数空间收缩、参数灵敏度和 reset 组合 | 参数由其他 cell 随机状态和真实控制持续驱动后的联合问题 |
| R9 耦合稳态率 | 保持盒与加权收缩下的唯一确定性稳态、局部反演后直接编译偏置 | 有限群体瞬态、相关噪声、时变通信与任务层价值 |
| R17 指数状态时钟 | 操作时间及状态积分的联合首达变换、0F1 表示、物理不应期 | 对实际任务的控制收益、校准后的信息输入和真实执行费用 |
| R18 完整状态 resolvent | 活动分布与不应期年龄、正核、质量守恒、顺序传播、参数导数 | 带任务价值与可执行控制的联合闭环及可靠数值实现 |
| 二元停止参数场 | 已知观察律下的 Bellman 最优策略与精确有理权重 | 未知/变化观察律、不同物理成本、共享资源和复杂任务 |

R4 的边值问题、R17 的 Feynman–Kac 方程和 R18 的 resolvent 已经把“将来的事件/读出”映射为当前状态的函数。重新写成后向随机方程可能改善求解途径，但并不会自动补上缺失的信息、控制目标或实现证据。

R9 的已执行内容是两个 cell 的耦合稳态字段编译与量化误差传播；其文档明确记录新增随机路径、网络前向迭代均为零。不能把这项资格描述为已运行任意随机耦合网络，也不能将 FBSDE 的另一种表示当作对这项缺口的实验闭合。

## 2. “解析解”必须分层

| 层次 | 可以如何实现 | 仍需承担的计算 |
|---|---|---|
| 有限初等闭式 | 例如固定系数标量模型 | 浮点误差、溢出、参数域和实际成本 |
| 特殊函数表示 | R17 的 0F1/Bessel 形式 | 级数截断、参数范围、非零分母与舍入 |
| 正积分或收敛级数 | R4/R18 的 Green 表示 | 求积、尾部、函数/算子误差和迭代次数 |
| Riccati/矩阵指数 | 确定系数 LQ 控制的解耦场 | 矩阵计算、条件数、随时间/状态更新 |
| 隐式 PDE/固定点表示 | 一般 Markovian FBSDE 的解耦场 | PDE、迭代或学习求解器；通常没有有限闭式 |

Four Step Scheme 的核心是通过准线性 PDE 构造解耦关系，其标题中的“explicitly”不能读成任意非线性耦合都有初等闭式。非 Markovian 问题还可能要求随机解耦场与 Riccati 型 BSDE。引用存在唯一性结果时，必须核对具体假设、时间范围和准入域。[1–3]

## 3. 同一模型与改变模型的区别

设同一受控过程、信息滤过、动作集合、运行费用、终端支付定义价值
\(V=\sup_\pi J(\pi)\)。若 HCSN 当前策略已经取得 V，则任何表达同一问题的 FBSDE 策略仍满足 J≤V。

因此“更好的解析方程”可带来三类不同结果：

1. 对同一问题降低求值/编辑成本或改善数值误差。
2. 对尚未取得最优值的实现减少控制或近似误差。
3. 扩展状态、观察或控制模型，从而解决原来没有覆盖的新任务。

只有第一类才能直接称为同模型实现优势。第三类需要新的任务与数据证据；不能修改目标后再把它算作旧任务的严格收益。

连续观测模块属于第三类的明确小模型：它加入了可控信息速率及物理时间成本。其独立 CTMC 数值参照用于检查该扩展，不是与原离散观察任务作未经匹配的排行榜。

这一问题类别已有直接先行研究：Campbell、Gaitsgori、Groenewald 的 *A Sequential Testing Problem with Signal Control*（arXiv:2509.18209v1，2025 年 9 月 21 日预印本）允许更一般的损失和可测控制费用，并在相关费用函数取得全局极小值时给出常数最优信号强度；极小值不取得时还区分显式价值与不存在最优控制。[8] 本轮有界二次费用模型是明确合同下的实现和验证，不认领“常数最优速率”或控制信号顺序检验的原创性；本文件的自包含推导不把预印本作为未核查定理的替代。

## 4. fully coupled 的适定性不是免费获得的

一般系统写作

\[
dX_t=b(t,X_t,Y_t,Z_t)dt+\Sigma(t,X_t,Y_t,Z_t)dW_t,
\quad dY_t=-f(t,X_t,Y_t,Z_t)dt+Z_tdW_t,
\quad Y_T=g(X_T).
\]

耦合反馈可以代表未来价值对当前动作的影响，也可能产生无解、非唯一或病态解耦场。一个最简单的反例是

\[
dX_t=Y_tdt+\sigma dW_t,\quad dY_t=Z_tdW_t,
\quad X_0=x\ne0,\quad Y_T=X_T.
\]

平方可积解要求 Y 为鞅，所以
\(\mathbb EY_0=\mathbb EX_T=x+T\mathbb EY_0\)。T=1 时矛盾。系数全局 Lipschitz，σ 可严格正。由此，必须根据具体模型验证单调性、短时收缩或解耦场正则性。[2–3]

若扩散也依赖 Z，关系 \(Z=D_xv\,\Sigma(t,x,v,Z)\) 本身可能是需要可逆性条件的隐式代数问题。它不能因为称作“神经算子”而跳过。

## 5. reset、首达与 call/put 通道

普通固定终点 FBSDE 不能自动代替有首达终止和 reset 的过程。

- 单次首达应使用随机终端时间和正确边界支付。
- 最优停止涉及 obstacle/reflected BSDE。
- 可选择的 reset 涉及非局部 intervention operator，通常对应 QVI 或带跳约束的 BSDE。[4]
- 固定物理不应期必须继续携带年龄/剩余时间；把它随操作时钟缩放会改变原过程。

例如，最小化费用下的固定强制 reset 只在触发边界 \(\Sigma=\{(t,x):g(t,x)=0\}\) 上要求
\[
V^-(t,x)=c(t,x)+V^+(t,R(t,x)).
\]
**固定 reset 函数不等于固定跳时。** 本段令 \(\lambda^\pm=\nabla_xV^\pm\) 表示正号价值梯度；将其认作特定 FBSDE 的伴随，仍须该问题相应的正则性与验证条件。若 \((g_t,n)\ne0\)、两侧有所需 \(C^1\) 迹，并取 \(c,R\) 的 \(C^1\) 延拓，边界恒等式仅确定时空切向导数。记 \(n=g_x,A=R_x\)，一般只能写成
\[
\lambda^-=c_x+A^\top\lambda^++\nu n,\qquad
V_t^-=c_t+V_t^++(\lambda^+)^\top R_t+\nu g_t.
\]
这里同一标量 \(\nu\) 不能仅凭 value matching 设为零：给 \(V^-\) 的延拓加上任意 \(a(t,x)g(t,x)\) 不改边界值，却会改变法向导数。实际价值函数的法向导数还受域内方程约束。原来不带 \(\nu n\) 的全梯度等式，在匹配于状态开邻域内成立时可由普通链式法则推出；当外部跳时固定且匹配对所有邻近状态成立时，即属于这一合同。在仅有边界匹配时，该式精确成立当且仅当 \(\nu n=0\)，不能以“可微”代替这个附加条件。

对已知光滑确定性两侧流、固定局部模式序列和孤立横截事件，令
\[
\gamma=g_t+n^\top f^-\ne0,\quad
v=f^+-Af^--R_t,\quad
b_c=L^--L^++c_t+c_x^\top f^- .
\]
事件时钟与完整成本给出闭合关系
\[
\nu=\frac{(\lambda^+)^\top v-b_c}{\gamma},\qquad
\lambda^-=S^\top\lambda^++c_x-\frac{b_c}{\gamma}n,\quad
S=A+\frac{vn^\top}{\gamma}.
\]
等价的正号 Hamiltonian \(\mathcal H=\lambda^\top f+L\) 满足
\[
\mathcal H^-=\mathcal H^+-(\lambda^+)^\top R_t-c_t-\nu g_t.
\]
这包括 moving guard、running/junction cost 和显式时间 reset，不能只乘 \(DR^\top\)。若使用已发布 reset 稿及单事件核的最大化符号 \(H=p^\top f-L\)，则 \(p=-\lambda,\ \mu=-\nu\)，须整体转换。以上只覆盖共同参考时刻的确定性局部变分，不保证一般最优解、事件拓扑或数值定位已经验证。[Pakniyat–Caines 2024, Theorem 2, (19)–(22)](https://pakniyat.github.io/Publications/Pakniyat-MCSS2024.pdf)

对扩散 first-passage，边界匹配在过程定义良好、强 Markov、即时强制 reset、费用可积及边界迹条件下仍适用，但不能照搬 ODE 的 pathwise saltation。对 \(C^{1,2}\) guard，Itô 公式含
\[
dg=\left(g_t+n^\top f+\tfrac12\sigma\sigma^\top:D_x^2g\right)dt
+n^\top\sigma\,dW.
\]
法向扩散非零时，不能把最后一项当普通时间导数使用隐函数公式；即使 \(g_t+n^\top f\ne0\) 也不够。法向梯度须结合相应二阶 generator/PDE、正则性与边界问题求取；value matching 不自动给出法向 smooth fit 或通用随机伴随跳跃。法向扩散退化也须单独证明可微性与适用条件。[Bect–Baili–Fleury 2005, §2](https://arxiv.org/html/math/0504583v1)

同理，两个 call/put 通道不自动构成一个双障碍博弈。应先确定它们是两种可选行动、两个独立支付，还是两名参与者的停止权，再选择对应控制方程。

## 6. belief、NDU 与参数编辑

**belief。** FBSDE 不能从不充分的 encoder 状态中恢复缺失信息。过滤模型必须记录观察规律、状态变化、相关性和信息可用时刻。部分观察下控制还可能改变观察滤过，完全信息公式不能直接照搬。[5]

**NDU。** 需要先固定 NDU 对应的奖励、成本、折扣、风险约束与终端支付。若目标不是动态一致的可加费用/递归效用，应先补充必要状态或重新指定动态规划语义。标量 Y 有时表示价值、有时表示 costate；这两种接口不能混用。

Lü、Ma、Wang 在 2026 年 SIAM J. Control Optim. 的 FBSDE 受控 LQ 研究中明确区分初始时刻预承诺解与动态一致的均衡策略；其均衡 Riccati 系统具有非局部、非对称的耦合结构。[7] 这项结果针对该类前后向受控系统及目标，不能推成“普通加性成本的前向 LQ 控制都时间不一致”，也不能因为标准最大值原理写出了伴随 BSDE 就作此断言。若 NDU 在后续时刻重新优化时会改变原先的后向状态/效用约束，接入前必须选定预承诺或均衡语义并检查尾策略一致性。仅增加状态不能保证消除偏好本身的时间不一致。本轮连续 belief 模型使用固定、时间齐次的可加观察成本与终端成功奖励，其 Bellman 验证没有把均衡概念与普通最优控制混用。

**权重编辑。** 解析参数反演可以替代某些已知、可识别子系统的优化步骤。它不自动识别未知观测规律、潜在表征或任意多层参数。R9 已有“局部逆映射+目标偏置”构造及保护子空间可解条件；这一条应继续复用，而不是用另一个 LQ 例子重新宣布全网 BP 已被替代。

使用神经 FBSDE 求解器时，求解器本身通常还需要估计/训练解耦场。若保留深网络，它是否比现有训练更省预算须实测。NeurIPS 2025 的一项研究还展示了特定一步自一致 BSDE 损失中的积分偏差及相应 Heun 处理；这说明训练目标、积分和执行路径必须一起验证，而不是只核对符号方程。[6]

## 7. Neural Circuit 与 HIA 的直接作用

对于确定系数 LQ 子问题，图耦合能够通过矩阵 Riccati/指数求解；若图 Laplacian 和控制/费用矩阵可共同对角化，可以逐模态使用标量解。一般异构、定向、时变图不具备这一简化。即使存在矩阵公式，解耦矩阵通常稠密，在线控制会要求更多通信与乘法；“存在解析表示”不等于每个 cell 只凭局部信息就能实现全局最优。

HIA 适合承担规范化参数、状态与观测身份、核应用、固定顺序的算子复合、预算限制、可回滚字段编辑及实际执行。它需要明确的数值原语、精度和源到机器码验证。语言本身不增加信息、改变 FBSDE 可解条件或自动给出多模态语义收益。

建议新增的控制接口只在以下输入都已经明确后启用：状态及其可观测性、控制如何影响状态、真实成本、终端/停止/reset 规则、参数可编辑域、可解条件与数值预算。输出分别提供价值、伴随量、噪声响应、动作和费用预测。由独立执行器验证实际结果，再接受或回滚编辑。

## 8. 已执行与仍需证据的项目

本轮 controlled-belief 的完整推导与实际结果分别保存在同目录 `CONTINUOUS_BELIEF_THEORY_ZH.md`、`CONTROLLED_BELIEF_RESULTS.json`。预固定的 8 个参数案例使用四层 belief 网格：28 次 CTMC 策略迭代与吸收求解，以及 4 个无信息端点检查；另有 19 个拒绝检查。数值运行不涉及外部传感器、GPU 训练、HIA 执行或手机任务。

同一轮还把已有任意有理先验停止理论补成了独立精确模块 `tools/hcsn/arbitrary_prior_stopping_20261231/`。17 个预定案例共 233 个保存状态通过了 34 条隐藏态条件吸收链的精确回报检查；小包络枚举 1979 个策略，另有 25 项拒绝检查。完整范围与证据见 [任意先验实现报告](../hcsn_arbitrary_prior_20261231/IMPLEMENTATION_AND_RESULTS_ZH.md)。这关闭了已有模型的一项具体实现缺口，原半先验代码和历史结果保持冻结，不把这一工作表述为 FBSDE 的新理论优势。

仍应分别取得证据的核心目标是：真实 observation law 与 encoder 后验校准；多 cell 预算约束和时变任务的联合收益；first-passage/reset 与 state propagation 的同模型数值闭环；持久状态、真实费用和反馈的执行闭环；HIA 原生误差与性能；同任务、同数据、同成本下相对现有方法的端到端改善。

当前适合关闭的是已声明模型的推导、实现和有限数值协议，不是通用 foundation model、全量 BP 替代或所有设备任务。

## 一手来源

[1] Ma, Protter, Yong (1994), PTRF 98, 339–359. [Four Step Scheme 刊出稿](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MPY-PTRF93publised.pdf)。

[2] Peng, Wu (1999), SIAM J. Control Optim. [论文 DOI](https://doi.org/10.1137/S0363012996313549)。

[3] Ma, Wu, Zhang, Zhang (2015), Ann. Appl. Probab. 25, 2168–2214. [统一适定性刊出稿](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MWZZ-AAP-published.pdf)。

[4] Kharroubi, Ma, Pham, Zhang (2010), Ann. Probab. 38, 794–840. [QVI 与跳约束 BSDE 刊出稿](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/KMHZ-AAP-2010.pdf)。

[5] Sun, Xiong (2023), SIAM J. Control Optim. 61, 1231–1247. [部分观察 LQ 论文](https://doi.org/10.1137/21M146586X)。

[6] Park, Tu (NeurIPS 2025). [Integration Matters for Learning PDEs with Backward SDEs](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4aab410455f9aab47c4e312dd855ee3a-Abstract-Conference.html)。

[7] Qi Lü, Bowen Ma, Hanxiao Wang (2026), *Forward-Backward Stochastic Linear-Quadratic Optimal Controls: Equilibrium Strategies and Nonsymmetric Riccati Equations*, SIAM J. Control Optim. 64(3), 1698–1729，2026 年 6 月 3 日在线刊出。[出版方摘要与元数据](https://epubs.siam.org/doi/full/10.1137/25M1753140)。本轮核对到出版方摘要，不声称审阅了付费全文中的全部适定性条件。

[8] Steven Campbell, Georgy Gaitsgori, Richard Groenewald (2025), *A Sequential Testing Problem with Signal Control*, [arXiv:2509.18209v1](https://arxiv.org/abs/2509.18209v1)。预印本；用于直接先行研究归属，不作为本轮数值资格或全域浮点误差证明。

本文件依据固定源码核对了 R4、R9、R17、R18；这些目录内各自的理论、实际执行和未完成项保持原有范围，未更改历史实验状态。
