# Own-C → E6 固定 196 参数头：v2 待审执行协议

## 1. 问题、历史失败和范围

比较直接球约束二次规划编辑与同目标全批量投影梯度训练。父模型固定为 E6，SHA `e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4`。core、W1[48,85]、b1[48] 与部署结构不变；编辑 W2[4,48] 和 b2[4]，共 196 个 binary64 参数。没有新增规划表进入部署，没有 GPT API 调用、全网反向传播、Torch、模型采纳或生产修改。

原 v1 在首个 baseline F64 字身份门失败，未进入 teacher 转换、Gram 或拟合，原记录保留。之后首 368 行双实现诊断证明原始 AST `@` 逐字匹配历史缓存，checked sum 有 362 行差异但动作相同。确认 64 原始 AST 独立资格已执行完成：57,622 次两个父模型完整 Actor，全状态动作不变，512 个价值数组和 256 个 PMF 按冻结条件复用；其协议为 `e98e9725633dcc48dfc446f576c39adc52fdd7b82363fa11a210cf99ca6155f9`，结果发布于 private-ci `c03d9015622c5190432b2b436aeb31bf7fcc8200`。

本 v2 不是失败事件重试：在全部 305 世界明确采用同一个原始 NumpyPolicy AST `@` 头程序，后 64 世界替换为已独立资格的新原始 AST 缓存，保留全部旧事件。前 241 与后 64 来自不同历史执行过程，不能称同一个 epoch。过去未记录的 dispatch/FPE 仍未知；本次要求当前每行 baseline out4/out8 与其已选缓存逐字相等，失败保留，不改容差或另选后端。

## 2. 数据和信息域

305 世界、134,211 状态均已曝光：development177 有 76,984 状态用于拟合；previous_validation64 有 28,416 状态；new_confirmation64 有 28,811 状态。后两组只作固定审计，不能称新未见 holdout。不生成世界、不重跑 full Actor、不重跑 teacher max-DP。

准备只复制、核 SHA：允许的 public/states/masks/root、E6 forward50、固定 own-C 的 RAW_OWN_GRAPH/OPTIMAL、四份白名单函数源和 E6 模型。后 64 另外复制资格事件的 X85。独立 law 和既有评价仅登记路径/SHA，实际载荷等七组权重与全 305 动作表封存后才打开。准备计数为 1,290 文件、29,919,854 字节；4,880 项评价引用推迟读取。

own-C teacher 图来自原有两次六臂事件的允许模型表和 public 数据，其既有数值实现与新 Actor `@` 资格分别注明来源。全部 305 个 C 图和最优证据保持原字；不重新选择 teacher，不把原先生成 teacher 的计算视为免费。本事件仅记录复用后的新增成本。

## 3. 原始算序和线性代理目标

forward50 布局为 Q6、belief、logit、mass33、bank9。仅从原白名单 public_features 构造 public43，拼接原 mass/bank 成 X85。`head_programs.py` 提取原 predict 的 out 赋值，保留两项 MatMult 原 AST，只在 tanh 外包裹不改变返回数组的捕获函数。移除捕获后 AST 必须与原式完全一致。原式为

\[
h_i=\tanh(W_1 @ X_i+b_1),\qquad o_i^0=W_2^0 @ h_i+b_2^0.
\]

每行的四个原始 out 字和全部八个 Q/belief/logit 字必须与缓存严格相同。确认 64 的全部 X85 也逐字比较，共 2,448,935 字。sigmoid 使用原静态函数体。实际候选头用同一外层 AST，只以缓存 h 替换原隐藏表达式；还原替换后 AST 必须一致。W2 必须是连续的 4×48 数组、bias 连续四元素，禁止直接把 4×49 的非连续切片作为原部署矩阵。

定义 phi=(h,1)、theta0 为各行 W2 与对应 bias 拼接的 4×49 数组。残差中心固定为 **r=y−实际 o0**，不是 phi49@theta0。候选模型仍执行原 48 项矩阵向量乘法再加 bias；phi49·delta 只是线性代理。实际候选输出与 o0+phi49·delta 的逐字差异、最大绝对差以及原始行目标与存储 Gram 目标差分别报告。

Q1..3 teacher 为保存的 exact C Q 转成 F64，只使用合法行；belief teacher 为 log(pclip)−log1p(−pclip)，pclip 固定截到 [2^-24,1−2^-24]。每 world/head 总权重 1/(4×177)，在该 head 合法行平均分配；无合法 Q 行则该 world/head 权重为零，不向其他行补权。belief 使用全部行。

\[
F(\Delta)=\tfrac12\sum_{i,j}w_{ij}(\phi_i\Delta_j-r_{ij})^2+
\tfrac{\lambda}{2}\|\Delta\|_F^2,\qquad\lambda=0.001.
\]

lambda 的实际 binary64 hex 记录在协议。Gram/g 用原 checked_mm 显式归约并核 matmul 差，固定对称化后存储 A=G+lambda I。此统计量实现不等同于 Actor 的 `@` 数值路径；直接和 PGD 共用完全相同的 r、A、g、常数及正则。另保存对称化前 Gram。

## 4. 固定七臂与真实参数约束

半径固定为 rho²=1/4×sum(Fraction(theta0[j,k])²,j<3,k<49)，即旧三个 Q 头绝对范数预算的 0.5 倍半径，不是 Pocket 的 0.005。四头共同球约束，不给每头各一个完整球。

七臂固定为 direct_q147、direct_belief49、direct_joint196、PGD20/100/500/2000。前三者分别允许修改前三头、仅 belief 头、全部四头。inactive 头逐字保持。直接解按共享 mu≥0 处理所有 active block：(A_j+mu I)delta_j=g_j；球外解最多 60 次扩 bracket，再固定 100 次二分。没有将无约束解径向投影冒充球 QP 最优。保存 eigenvalues/vectors、mu、bracket、完整二分轨迹、stationarity 和互补残差。数值 KKT 门为源中已冻结 1e-10 级门，不在结果后调整。

PGD 从零开始，以同一 A/g 全批量梯度、step=1/maxeig(A)，每步做同一个联合球投影，固定运行 2,000 步，保存 20/100/500/2000 以及完整参数/目标轨迹。四个 checkpoint 共享前缀计算，成本记录为累计，不将一次训练虚报为四次独立训练，也不称全网 BP 或 Torch 训练。直接和 PGD 的共同统计量成本单列，teacher 原有生成成本没有消失。

theta0+delta 序列化后，使用每个新旧 F64 字所代表的精确 Fraction 差，精确计算实际 rho² 条件。若仅舍入导致超界，最多四次固定 (1−2^-40) 收缩；全部尝试保留，仍超界则失败。参数 MODEL.json.gz 读回后必须恢复同一 W2/b2 字。实际序列化 delta 与算术求解 delta 的差另外报告。

存储 A/g/常数、theta0、七组参数和 mu 的精确身份写入 EXACT_QP_AUDIT_INPUTS.json，供独立 Bareiss/强凸 primal-dual gap 后处理使用。该独审核验的是存储二次目标，不会把它自动提升为端到端 NDU 质量证明；不因此重跑拟合。

A 和未正则 Gram 的实际数组形状均为 [4,49,49]，g 为 [4,49]，head-major 顺序为 Q1/Q2/Q3/belief-logit，每头 48 权重后接 bias。目标的四头求和及 L2 正则无交叉项，共享球是约束耦合。额外按原字导出四块 A/Gram/g 和稠密 196×196 block-diagonal A/Gram：四个对角块逐字等于实际求解输入，每个矩阵全部 12 个非对角块逐字为 +0。稠密矩阵只是原四块目标的导出嵌入，没有改拟合算序；独审可先核这些字身份，再逐 49 块做 Bareiss，不得把共享球改为四个独立球。常数另导出为实际 np.sum 后的单个 F64 字。

## 5. 部署、评价与 C 差距解释

七组参数及其父身份全部封存后才应用到审计组。开发组复用原始隐藏缓存，后 128 世界只重建固定隐藏层和 baseline 头；所有 305 世界、每臂完整 Q6/belief/logit 与 canonical first-legal 动作保存。最后 SEALED_ACTIONS 绑定 2,440 份动作文件（七候选加 E6）和七参数 seal。评价阶段先核此绑定和全部输出 SHA，才打开独立 law 载荷。

评价使用同一完整世界/掩码/转移费用，两 law 各做 legacy 值、posterior-canonical 值、完整二元 ±1 支付 PMF、95% 损失 CVaR、包含终点决策的 calls、continuation 和任务费用。E6/R3 对照复用已固定且与实际评价动作绑定的价值/PMF。若 baseline 动作字不一致就失败，不借用错误控制组，也不临时重算追通过。

learned law 必须逐字等于允许域 own-C 原始图；保存 C 的全 Bellman 最优证据在评价阶段核验，0 次新 max-DP。每候选精确检查

\[
V_C^*(root)-V_\pi(root)=\sum_s occupancy_\pi(s)\,[V_C^*(s)-Q_C^*(s,\pi(s))],
\]

并分解 terminal/continuation gap。这个恒等式限于同一个 normalized legacy own/learned 图；不把 C 直接称为独立真实 law 或 posterior-canonical/CVaR 的最优策略。

预定完整计数：隐藏重建 134,211 行，开发缓存复用 76,984 行；baseline out4/out8 比较 536,844/1,073,688 字。另做 134,211 次 parent cached-head 控制，在实际候选所用同一 h 行缓冲上重放旧头并逐字核 out4/out8，封堵隐藏缓存物理布局/部分求值带来的数值差异，成本单列，不重算 core/W1。实际候选头 939,477 次，线性 surrogate 939,477 次；legacy DP、canonical DP、完整 PMF 各 4,270；基线价值/PMF 复用 2,440/1,220；C occupancy regret 恒等式 2,135。full Actor、teacher max-DP、新世界均为零。这不等于零局部模型计算。

负根、负状态、CVaR 恶化均完整保存，按三组数据分别聚合，不只挑正收益。任务费用属于给定环境；任何额外 candidate-only charge ceiling 仅是假设量。生产模型计算单价未知，不能记为零；所有候选 production_NDU_qualified=false，不自动采用。

## 6. 有界唯一执行

仍采用 ROG 原 NumPy/BLAS profile，原因是严格比较既有 F64 字身份；不宣称 Colab/Kaggle CPU 不可用，不为本任务申请 GPU。冻结 H 请求为单 CPU、nice15、MemoryMax=2 GiB，实际 cgroup 值在释放科学门前读取确认。

三个子进程预先创建，分别等待 fit/applied/evaluation stdin token；未释放前不导入 NumPy/科学阶段或读取模型。控制器先保留 hard300 以创建各子分区，随后降低自身 CPU 为 soft30/hard32。fit 为 240/250 CPU 秒，applied/evaluation 各为 290/300；名义硬分区总数 882，给 900 秒总预算留下 18 秒 OS 粒度余量。运行中 CPU 采样只是额外早停检查，不拿未退出 children 的 getrusage 充当总 CPU 硬限。

科学子输出预扣 64/128/248 MiB；控制器元数据 16 MiB；六个 stdout/stderr 每个最大 8 MiB，共 48 MiB。合计 504 MiB，低于总 512 MiB。每文件 8 MiB，失败/部分写入仍先扣整文件预算；大 ALL_CASE_SUMMARIES 以 gzip 保存。终末收据自身字节计入总额。CPU、输出和内存依赖各进程上限与实际共享 H cgroup，不只事后查看是否超预算。

每阶段 wall watchdog 为 300/420/450 秒，控制器 watchdog/完成验收 1,200 秒，外层 H timeout 1,260 秒给失败清理和 supervisor 留余量。失败清理可能超过科学 wall 预算，必须如实拒绝，不能称失败路径也严格在 1,200 秒内。只终止本控制器直接创建的 PID，不做全局清理。GPU FD 仅采样自己的活动子 PID，零观察不能证明采样间隔绝无隐式访问。

最终须同时有完整阶段结果、终末资源收据、fsync 后 stdout 和 H durable exit0。RUSAGE_CHILDREN.ru_maxrss 标记为累计退出子峰值，不冒充单阶段峰值；memory.current 标记快照。没有自动科学重试；任何身份、数值、资源或评价失败原样保留。

## 7. 精确 F64 工件与审阅门

每个 theta49 原字封装为标准 safetensors：network.w2 为 F64[4,48]，network.b2 为 F64[4]。数据区依次为 192 个 W2 字及四个 bias 字，共 1,568 字节；映射列出原 theta49 索引、tensor 索引和实际文件偏移。每一字及逆重建都严格相同，0 数值转换。父头与七候选分别封存，metadata 绑定完整 E6 父 SHA 和 theta49 SHA。

这只是离线工件格式准备，0 live inspect/patch/restore/adopt；后续正式 F64 运行时事务须另有功能资格，不能因导出成功而接纳模型。现有 native 数值门也不能代替两 law 科学质量和未知成本拒绝规则。

冻结脚本仅解析 AST、compile 语法、核文件 SHA、整理协议和复现包，绝不导入或执行科学模块。只有 root 完整审阅精确 protocol/source SHA 后才以唯一新 H key 执行。若审阅发现问题，在未执行前保留旧冻结记录、生成有版本修订；不在执行后调整目标、阈值、数据或后端追通过。
