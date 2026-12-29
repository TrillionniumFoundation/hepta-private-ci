# θ 正记忆、Parameter Field Theory 与 HCSN 直接权重构造审计

核查日期：2026-12-29。本文是本轮全仓审计中的随机分析、参数场和局部权重编辑分报告。只将实际读取的固定版本和已执行的数值工作列为证据；仓库其他模块的覆盖由主审计报告汇总。

## 1. 结论

**可以把 θ 的正谱记忆、明确时钟的首达／重置机制，以及 PFT 的完整学习状态与价值控制接到 HCSN。可以无 BP 地构造部分神经算子、求解固定特征上的局部权重编辑。当前证据不能支持“由解析解或助手知识直接得到全模态基础模型全部有效权重”。**

本轮完成了一个可复用的正记忆状态模块：以指定容差产生正速率、正权重的指数模式，用精确常值输入步进处理任意非负时间间隔，并提供完全独立的单位 DC 增益低通入口。修订 4 的 42 项 CPU F64 数值资格通过。原无正则读出在未见时间点上失败，记录保留；后续按独立验证集选择的正则化候选在新 1,024 点留出集上改善，详见第 7.4 节。两个结果共同表明：线性方程的拟合、候选选择和样本外评价必须分别检验。[E1]

三条最有价值的迁移路线是：

1. 用正谱模式实现具有可控误差的连续记忆，使 HCSN 状态扩充仍然可以显式、稳定地推进。
2. 将边界、重置年龄、记忆模式、时钟、参数和优化器状态分别放在其所属时间尺度上，避免把低维读出误当成完整 Markov 状态。
3. 先检查目标在允许参数族和保持约束下是否可达，再求局部编辑；用独立任务表现和实际重放决定是否采用，不能从零训练误差直接推断训练优势。[P1–P4,W1–W3]

## 2. 固定版本与读取范围

下列简称均指固定提交，不指会变化的分支名：

- **H**：`TrillionniumFoundation/hepta-private-ci@26b5b860643ba82f8ce475b364257d4a92e355b2`。
- **T**：`TrillionniumFoundation/theta-theory@787f82f0da061dcf0d4fec34ce8143e9784610d1`。
- **P**：`TrillionniumFoundation/hepta-papers@da4625531ec6f317aaf05e4e8b8f50040b47a3b4`，本次查询的 `journal/jmlr` head。

| 编号 | 仓库与路径 | Git blob / 审计用途 |
|---|---|---|
| T1 | T `program/clock-audit-20261228-1173/geometry/reciprocal-mode-count.zh.md` | `17421aa1315e6f5e8e05d8263c1574e5f0bae2c9`；正窗口模式与渐近状态数 |
| T2 | T 同目录 `check_reciprocal_modes.py` | `a4423448cd94ab2749ef59713330540ffea92dfa`；原高精度构造 |
| T3 | T `program/clock-and-generator-20261219/reciprocal-history-range-and-minimal-realization.md` | `ac947121c60e50357a510a6f30263399b23a4e21`；观测历史、状态恢复和最小实现边界 |
| T4 | T `program/clock-audit-20261228-1173/doob-clock.zh.md` | `56af85e0826bc7fba9e77869443f8f5c1441d8b6`；指定风险规则下的非线性时间一致评价 |
| P1 | H `docs/learning/NDU_FBSDE_SPEC.md` | `be04f02fbc5e509ef0076bce890f1584e7bd6d5d`；当前规范与论文指针 |
| P2 | P `papers/LLM_theory/source/sections/02_framework.tex` | `3c015f2b4511d16ec2c7b095cbe2481735e684db`；完整学习状态、梯度噪声和价值 |
| P3 | P 同目录 `03_analysis.tex` | `77b99207cddc0194951b3e1ce2d24bd516b24232`；条件性适定性、有限优化器和状态闭合 |
| P4 | P 同目录 `05_feedback_control.tex` | `c952d61f7c9bacc26e73f7d037de6c395a39e495`；动量、HVP、局部场控制成本 |
| H1 | H `tools/hcsn/linear_work_scan_20261228/SECOND_ORDER_PROFILE.md` | 当前 C1 接触与分支 HVP 资格说明 |
| H2 | H `tools/hcsn/sequential_preserved_edit_20261227/README.md` | `0397478e904a2e29332a47fb5fd292ca303c163f`；顺序编辑与保留合同 |
| H3 | H 同目录 `preserved.py` | `1ca9b4bae7d92c8dfdcced63625035788cc38087`；实际 null-space 编辑与采用门槛 |
| W1 | H `research/wsp_continuation_20261226_e044/root_theory/BELIEF_PROTECTED_REPRESENTATION.zh.md` | `ae4ee7c79143ab2205d3274aead6c03290c0e3f9`；同宽函数保护与有限锚点的区别 |
| W2 | H 同目录 `RECURSIVE_NDU_SAFE_EDITING.zh.md` | `187088aa4e6a1ff58c4f025b625f557c97abff1f`；有序递归与全支持安全改善 |
| W3 | H `research/wsp_continuation_20261226_e044/literature/fixed_representation_bound/METHOD_REVISED.zh.md` | `8ab7ebd942ebad56b7aa6f52a9ef572d89e22b01`；固定表示收益上界与精确对偶 |

本文没有重新运行 PFT 既有 64 篇文章评估、原 HCSN 二阶资格或原 WSP 任务；引用这些结果时按其原始范围报告。新执行的只有第 7 节的独立小模块资格。[E1]

### 已发现并准备修正的陈旧段落

H 的 `research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md`（blob `8b2284379fe339f510e40ddbe9a8985e3f168abd`）仍有“主线 NDU 规范保留旧 ICLR 固定源”的当前时态描述。固定 H 的实际 NDU 规范已经转到 JMLR 的 P，并把旧源保留为历史工程依据。

最小修正补丁见 `HCSN_PFT_POINTER_CORRECTION.patch`。它保留原核查历史，补充当前指针及原规范已经记录的独立任务失败：R17 的构造拟合／原生读出资格通过，独立 64 篇文章的 mean-NLL 与 upper-quarter-CVaR 门槛未通过。补丁没有修改任何结果或把失败标成闭合。[P1]

## 3. θ 中可严谨迁移的结构

### 3.1 时钟必须连同生成元、扩散和折现一起变换

设物理时间过程满足

\[
dX_t=b(X_t)dt+\sigma(X_t)dW_t,
\qquad \theta=A_t=\int_0^t a(X_s)ds,\quad a>0.
\]

在可定义逆时钟的区间内，令 \(Y_\theta=X_{A^{-1}_\theta}\)，则 θ 时间生成元为 \(\mathcal L/a\)：漂移为 \(b/a\)，扩散为 \(\sigma/\sqrt a\)。物理时间折现 \(\exp(-\int r\,dt)\) 也变为 \(\exp(-\int(r/a)\,d\theta)\)。这直接由时间变换和二次变差得到；只改变神经元“速度”而保留其他系数，不能继续把旧闭式解称为同一模型的精确解。

另一种约定是在物理时间 ODE 中把全部动力学乘以速度 \(v(t)\)，其瞬时生成元是 \(v\mathcal L\)。这与上述逆时钟约定兼容，但参数定义必须明确。

HCSN 所需实施项：时钟应有严格正下界、有限上界或单独的退化分析；重置、延迟、折现和输入保持区间采用同一时间单位；当边界 \(B_t\) 变化时，\(\log(V_t/B_t)\) 的漂移包含 \(-\dot B_t/B_t\)，随机边界还改变联合扩散。冻结边界闭式解只能作为局部算子，不能自动代表运动边界下的全局精确解。

### 3.2 一次首达与可反复发放之间需要 renewal 层

设首次触及时间为 \(T\)，重置核为 \(R\)，不应期为 \(\tau\)。对测试函数 \(f\) 定义

\[
K_r f(x)=\mathbb E_x\left[e^{-r(T+\tau)}
 \int R(X_T,dy)f(y)\right].
\]

若 \(g\) 是一周期贡献，且对应函数空间上 \(\|K_r\|<1\)，则所有周期贡献由

\[
U=g+K_r U=(I-K_r)^{-1}g
\]

给出。正不应期或其他可验证的非爆炸条件不可省略；若无折现，事件计数的无限时域 resolvent 可能发散。

固定重置点 \(y_0\)、固定不应期时，令 \(h_r(x)=\mathbb E_x[e^{-rT};T<\infty]\)，折现事件计数是

\[
\frac{h_r(x)}{1-e^{-r\tau}h_r(y_0)}
\]

，前提是分母严格正。这说明首达算子可以成为持续发放网络的组成部分，但“有首达解析解”与“反复 reset 的整个网络也有同一个解析解”是不同结论。本轮 HX 主数学报告独立处理实际采用的 renewal 状态与稳定域。

### 3.3 正谱记忆有明确可实现形式

T1–T3 中本次使用的**指定本构核**是

\[
r_\rho(t)=e^{\rho^2t}\operatorname{erfc}(\rho\sqrt t)
=\int_0^\infty e^{-\lambda t}
 \frac{\rho}{\pi\sqrt\lambda(\lambda+\rho^2)}\,d\lambda,
\quad \rho>0.
\]

正谱测度给出完全单调的记忆；用正指数混合 \(r_N(t)=\sum_jw_je^{-\lambda_jt}\)、\(w_j>0\)、\(\sum_jw_j=1\)、\(\lambda_j>0\) 就能得到有限维状态。T1 给出的正窗口构造及其在指定自治线性实现类中的渐近模式数有价值，但其中未指定的渐近常数不能直接当成有限精度验收界；同样，该本构律不是从神经生理或 HX 信用模型自动推出的事实。[T1–T3]

本轮添加了每个常数都显式的保守容差构造。令 \(\lambda=\rho^2e^{2x}\)，则

\[
r_\rho(t)=\int_\mathbb R
\frac{e^{-\rho^2t e^{2x}}}{\pi\cosh x}\,dx.
\]

取解析带半宽 \(a=\pi/6\)、网格间距 \(h\)、截断 \(|j|\le N\)。无限梯形和误差与正尾部质量分别满足

\[
T_h\le\frac{2\sec a}{e^{2\pi a/h}-1},\qquad
D_{h,N}\le\frac{4h}{\pi}
\frac{e^{-(N+1)h}}{1-e^{-h}}.
\]

归一化有限正和后的全时域误差不超过 \(2(T_h+D_{h,N})\)。取

\[
h=\frac{2\pi a}{\log(1+8\sec(a)/\epsilon)},\quad
N=\left\lceil\frac1h\log
\frac{16h}{\pi\epsilon(1-e^{-h})}\right\rceil-1
\]

即可令此界不超过 \(\epsilon\)。证明与实现位于 [E1]，真实 F64 舍入误差另行测量；有限精度版本没有声称机器上绝对零误差。

### 3.4 必须区分两种记忆端口

| 端口 | 模态方程 | impulse kernel | 可用增益 |
|---|---|---|---|
| `step` | \(dq_j=-\lambda_jq_jdt+u\,dt+dU\) | \(r_N(t)\) | 有限时域 \(\sum_j w_j(1-e^{-\lambda_jT})/\lambda_j\) |
| `lowpass_step` | \(dq_j=\lambda_j(s-q_j)dt\) | \(-r'_N(t)\) | 单位 DC 增益；保持有界输入范围 |

\(r_N(0)=1\) **不是**第一种端口的 DC 增益等于一。理想核满足

\[
\int_0^T r_\rho(t)dt
=\frac{r_\rho(T)-1}{\rho^2}
 +\frac{2\sqrt T}{\rho\sqrt\pi},
\]

其长期增益随 \(\sqrt T\) 增长。若给 HCSN 的 small-gain 组合使用“增益至多一”的前提，必须接第二个端口。第二端口使用同一正模式集合，但 impulse kernel 已改变。

两端口都有精确常值输入步进，因此不需要显式 Euler 的刚性步长限制。全时域 \(r_N-r\) 的一致界不自动给出导数核的一致误差；对有界变差输入，可经分部积分得到低通输出误差界 \(\epsilon(|v-s(0)|+\operatorname{TV}(s))\)。对 Brownian 输入不能使用有限总变差论证。[E1]

### 3.5 非线性评价需要外加、可核查的风险规则

T4 的非线性 θ-HJB 来自明确的继续值风险聚合规则。相同的底层几何和时钟配上纯均值规则可以仍然是线性评价。因而不能仅凭“存在时钟／Doob 变换／相变”就宣称 HCSN 获得某种特定非线性风险智能。应把风险聚合器当成网络定义的一部分，并单独校验其单调性、时间一致性与比较条件。[T4,W2]

## 4. PFT 提供的是学习动力学控制，不是逆向恢复全部知识

### 4.1 完整状态与两个时间轴

当前 PFT 原文从离散优化器、动量、抽样梯度和数据 context 构造前向学习状态；后向价值定价未来损失与控制成本。H 的规范已经明确区分环境／推理时间 \(t\) 与学习时间 \(s\)。将一次神经元内部流动时间直接视为训练优化时间，会把两种动力学混在一起。[P1–P4]

对 HCSN，候选完整状态至少要检查

\[
S=(V,B,\text{reset age},q_1,\ldots,q_N,
 \text{clock},\theta,\text{optimizer memory},\text{data context}).
\]

哪些分量必须保留取决于目标、采样 law 和控制。有限维可观测字段只是 \(S\) 的投影；闭合误差需要用额外状态或历史的残差可预测性来检验。有限 probe 上误差小不能推出全域 Markov 充分性。[P1,P3,P4]

### 4.2 唯一性需要看清对象

P3 的适定性是在指定系数、强制性／单调性、终端条件、控制类别和期限下，对前后向状态及价值问题的条件性唯一性。它不是“给一个输入和正确答案即可唯一决定未知大模型全部权重”。即使固定网络函数，隐藏单元置换、符号和低秩因子 gauge 等等价结构也可能给出不同参数；相同输入输出样本更不足以消除不可识别方向。[P1–P4,W1]

PFT 能做的实际工作是：估计当前参数变更对将来任务损失、记忆和预算的影响；比较候选局部干预；在可证闭合范围内优化控制。助手知识可被写成显式目标、规则、校准样本或算子结构，再由编译器求权重。它并没有提供把一段语义知识直接转换为任意已知／未知模型精确参数的通用逆映射。

### 4.3 PFT 本身并不普遍免除导数

P2 明确写出 minibatch gradient 和梯度噪声协方差；P4 的控制构造包含优化器 Jacobian、方向协方差、Hessian-vector product 与局部 Riccati 反馈，并把这些导数计算纳入成本。用小维场控制减少搜索可能有用，但不能把这些成本重命名为“完全无 BP”。[P2,P4]

NDU 的后向噪声系数 \(Z\) 也不是参数梯度。当前规范采用中心化矩

\[
\Sigma=\mathbb E[\widetilde m\widetilde m^T\mid\mathcal F],\quad
B=\mathbb E[(U'-\mathbb E[U'\mid\mathcal F])\widetilde m^T\mid\mathcal F],
\quad Z\Sigma=B.
\]

只有 \(\Sigma=dt\,I\) 时才可以化为 \(Z=B/dt\)。一般情况要解有条件数检查的线性方程，并明确原坐标或白化坐标；不能用一个时间步长替代完整条件协方差。[P1]

### 4.4 C1 的 HCSN 不自动满足经典二阶条件

H1 已记录现有接触算子在 \(x=0.825-\mathrm{drive}_{pre}=0\) 连续可微，但两侧二阶导数分别为 \(-3/2\) 与 \(1/2\)。已有 626 参数两层 HVP 资格支持被测平滑分支及跨段状态的实现，不给出全局经典 C2 性质。其原结果 SHA256 为 `ea633cd4468bfcc6c665e06f5a23df416197a3768960e14809b572beff97ec7f`。[H1]

因此，若 PFT 控制器需要经典 Hessian，应限定在平滑域、采用带误差说明的平滑模型，或单独证明所用弱导数／广义 Itô 公式成立。value matching 和 smooth pasting 给出的 C1 联系并不等同于任意次数可微；一阶 BP 可以可用，二阶理论仍有额外条件。

## 5. 无 BP 权重构造：可达、保持与采用是三个问题

### 5.1 固定特征的精确线性编辑

固定特征、读出 \(\Theta\)，用 \(X\) 表示编辑样本设计矩阵、\(K\) 表示保留样本设计矩阵、\(Y\) 表示所需输出。若 \(Q\) 是 \(\ker K\) 的正交基，则所有精确保留的候选满足

\[
\Delta\Theta=QZ,\qquad
XQZ=Y-X\Theta.
\]

**可行性充要条件**是目标残差属于 \(\operatorname{Range}(XQ)\)。可行时最小范数解由 SVD／QR 线性代数得到，无需网络 BP；不可行时应报告剩余投影误差，不应把更长搜索当成解决办法。正则项可以改善条件数和样本外表现，但一般不再精确满足全部编辑等式。[H2,H3,E1]

这一结论有清楚的能力边界：若 \(K\) 已有全列秩，精确保留下只剩零更新；增加保留独立方向会耗尽自由度。数值近零奇异值不能自动作为无成本的编辑方向，需要实际 \(K\Delta\Theta\) 检查与更新范数限制。

### 5.2 保留有限行、保留函数与保留轨迹不同

仓库 `AtomicEditor` 已经包含版本、信任半径、真实轨迹重放及采用检查。新实验函数只生成候选数组，不能代替这一编辑事务机制。[H2,H3]

即使 \(K\Delta\Theta=0\) 精确成立，改变时钟、边界、共享表示或上游循环状态都会改变 \(K\)。由候选动作引出的新可达状态，也未必属于旧锚点。保留线性行的定理不能直接升级成保留整个网络函数或所有闭环行为。

W1 对一个特别明确的模型族给出了更强限制：在固定宽度的不可约浅层实数 tanh Belief 子网络中，若要求在非空开集上精确保留整个函数，所剩表示变换是置换与符号翻转；不能一面保持这个整个函数，一面仅靠同宽变更恢复一个全部隐藏单元都忽略的输入坐标。它不适用于任意深层网络、有限锚点、浮点饱和或仅近似保护。新增独立特征、改变结构或允许可计量的 Belief 变化，是不同的实验臂。[W1]

### 5.3 用可达收益上界决定是否继续编辑

W3 的方法先固定完整有限任务图、条件 law、真实表示别名类、动作 mask、解码规则和完整终端 loss 支持；再用占用 MILP、LP 松弛与可验证对偶给该固定表示参数族的收益上界。真实 head 策略是这些松弛策略的子集，所以松弛最优值通常只是上界，并非可实现的神经权重。[W3]

旧策略未访问的状态仍可能被新候选访问。旧占用不能作为所有候选占用的上界；CVaR 阈值集合也不能只取旧样本实际出现的 loss。若有效上界已低于任务门槛，应扩大表示或动作族；若上界还很松，应收紧可验证上界。这类上界方法可用于有限化的 HCSN 控制任务，但不能直接把有限图结论推广到连续全模态总体。

### 5.4 NDU 改善需要比较性质

W2 证明：在有限时域的完整支持上，若递归动作算子 \(T_{s,a}\) 保持序，且候选在每个状态满足

\[
T_{s,\pi(s)}(V_0)\ge V_0(s),
\]

则有限拓扑归纳给出 \(V_\pi\ge V_0\)。此条件必须覆盖新可达后继，并保持外部目标、条件 law 和终端评价固定。[W2]

含 \(Z\) 的显式 BSDE 步骤，仅有 generator 对 \(U\) 单调还不够。对于该文明确的离散模型，一个保守充分条件为

\[
1-hL_y-hL_z\max_i\|\Sigma^{-1}\widetilde m_i\|\ge0.
\]

否则改善后继价值仍可能降低根部值。这个约束提示 HCSN/PFT 的控制信号应携带协方差、步长、域和数值余量，而不只是一个“风险下降”标量。

## 6. 核对到 2026-12-29 的权重编辑一手研究

下表是本次核验的代表性原始方法，并非宣称穷尽所有 2026 工作。

| 原始研究 | 能借鉴的机制 | 对“完全免 BP 的基础训练”的限制 |
|---|---|---|
| [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | 投影到保留 key 的零空间，减少局部知识编辑干扰 | 保留的是定义好的 key 线性映射；不证明全部输入、全部层或闭环轨迹不变 |
| [EMMET，Findings EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/) | 将 ROME 的等式约束与 MEMIT 的最小二乘统一，批量等式编辑 | 解读出映射以前仍需要定位、特征与目标 value；没有消除获得基础表示的工作 |
| [AlphaEdit+，Findings ACL 2026](https://aclanthology.org/2026.findings-acl.728/) | 对冲突／不一致知识采用更灵活的约束与历史处理 | 放松严格保持可提高适配性，同时改变保持合同，不能沿用原严格不变结论 |
| [RLEdit，ICML 2025](https://proceedings.mlr.press/v267/li25an.html) | 在知识编辑序列层面训练编辑器／超网络 | 编辑器用强化学习训练，训练成本转移到编辑器而没有消失 |
| [UltraEdit，作者仓库与 TMLR 2026 指针](https://github.com/XiaojieGu/UltraEdit) | 由隐藏状态和其梯度形成单步参数改变 | “training-free”不等于“gradient-free”；原 TMLR 公告明确使用梯度 |
| [Model Editing at Scale leads to Gradual and Catastrophic Forgetting，Findings ACL 2024](https://aclanthology.org/2024.findings-acl.902/) | 直接研究连续规模化编辑的遗忘和能力退化 | 必须保留长期序列、任务能力与外部保留集评估，不能只报编辑命中率 |

UltraEdit 的作者 README 本次读取 blob 是 `252e6b57a2e2605b703c5399613335cf051709f9`，明确记载 2026-03 TMLR 接收，正式论坛为 <https://openreview.net/forum?id=GoJLp3BlRV>。本次论坛直接读取受浏览器验证页阻挡；机制表述由 [TMLR 原始周报](https://groups.google.com/g/tmlr-announce-weekly/c/7zAeuZUIHuU) 和作者材料交叉核对，未把验证页视作论文内容。

对 HCSN 最可用的组合是“解析／正谱特征 + 保留投影 + 可达性判定 + 风险与任务采用门槛”。给所有新网络参数套上某个编辑器名称，不能跳过表征学习、目标构造和独立验证。

## 7. 本轮新增实现与实际结果

### 7.1 文件与运行范围

E1 的发布实现位于仓库 `tools/hcsn/theta_memory_20261229/`：

- `memory.py`：`PositiveMemory`、容差构造、θ 原窗口构造、两种精确步进、固定特征读出候选。
- `qualify.py`：独立正积分参考、误差界、状态推进与反例资格。
- `RESULTS.local.json`：当前源代码绑定的最终实际结果；初版工作目录 `theta_memory_experiment/` 中保留的 v1/v2/v3 结果是修正过程记录，不替代本发布结果。
- `README.md`：完整公式、误差界证明、端口合同与结果解释。

执行为本地 CPU F64，无模型激活、无预训练权重、无自动微分，也未消耗 Colab／Kaggle GPU。如此规模的数值原语检查没有理由排成长 GPU 任务。

### 7.2 数值原语与实际候选门 42/42 通过

独立审查增加了实际浮点候选门：先计算 candidate，再检查实际更新范数、保留输出漂移与目标残差。3 个大权重舍入反例和 1 个独立范数反例现均被拒绝，另验证了返回诊断一致性；具体推导与原始失败证据见 `INDEPENDENT_REVIEW_20261229.md`。初版 37 项通过不再用作最终候选门已闭合的依据。

| 实际检查 | 结果 |
|---|---|
| 39 个独立正谱积分对照 erfcx | 最大绝对误差 `6.66e-16` |
| 4 个容差 × 3 个 rho，分别 1,002 个时间点 | 显式预算、正性与单调性检查通过 |
| θ 原窗口 A=12、24、36 | 143、537、1013 状态；误差约 `5.92e-6`、`3.42e-11`、`1.22e-15` |
| 分区常值输入精确推进 | 最大相对状态差 `3.49e-16` |
| 90 个不规则脉冲 | 误差 `1.40e-7`，BV 预算 `7.63e-6` |
| 分段常值连续输入 | 误差 `4.09e-9`，BV 预算 `1.04e-7` |
| 有限时域增益与独立低通 | 原卷积增长与单位 DC 低通均符合各自合同 |
| 冲突锚点、保留秩耗尽 | 不可达候选拒绝 |

199 个模式在 401 个时间点上拟合指定 scalar kernel 的最大误差是 `1.09e-8`；单个半衰期匹配指数的误差约 `0.258`。这不是等状态预算比较，只说明一个指数无法表达该长期核，不说明 HCSN 的训练成本或基础模型质量胜过 SNN／Transformer。

### 7.3 无 BP 读出候选没有通过任务门槛

独立规定目标函数

\[
f(t)=\operatorname{erfcx}(\sqrt t)
 +0.05\frac{t(t-0.2)}{(1+t)^3}.
\]

151 个正记忆特征；40 个拟合时间覆盖 \([10^{-2},10^2]\)；81 个事先规定测试时间约覆盖 \([10^{-3},10^3]\)；保留时间为 0 与 0.2。固定特征 null-space solve 的实际结果为：

| 指标 | 编辑前 | 候选 |
|---|---:|---:|
| 拟合集 SSE | `4.089e-4` | `1.985e-15` |
| 未见时间点 SSE | `5.598e-4` | `9.458e-1` |
| 保留点真实输出漂移 | — | `2.22e-15` |
| 更新范数 | — | `2.503` |

候选最小有符号读出系数为 `-1.292`；它不再是正归一记忆核。时钟倍率改为 1.7 后，原保留坐标出现 `9.89e-4` 漂移。最终 JSON 明确为 `heldout_quality_gate_passed=false`、`candidate_admitted=false`。没有在看到这组测试失败后通过调参把同一测试集重新包装成确认性成功。

初次 33/35 失败也保留：一个角度积分参考漏掉窄端点贡献，改为缩放正积分／补积分后修复；新参考编辑函数原来缺少独立保留泄漏与范数检查，使浮点近零方向可能冒充可用自由度，现已加入。这是新实验函数的问题，原仓库 `AtomicEditor` 已有类似防护。未见时间点质量失败在数值修正后仍然存在。

### 7.4 独立选择与新留出：正则化候选通过该标量任务

在保留上述原失败数据的前提下，另建 [theta_edit_selection_20261229](../../tools/hcsn/theta_edit_selection_20261229/)：冻结同一个显式目标、151 个特征、40 个拟合点和两个锚点，预先规定 6 个 TSVD 与 8 个 ridge 候选。使用 257 个新验证点进行选择，锁定候选后只评价 baseline、原无正则候选和锁定候选在 1,024 个新留出点上的表现；留出分数不参与选择。

| 读出 | 拟合 SSE，40 点 | 验证 SSE，257 点 | 新留出 SSE，1,024 点 |
|---|---:|---:|---:|
| 原正谱读出 | `4.089175e-4` | `1.614372e-3` | `7.055300e-3` |
| 原无正则候选 | `1.984829e-15` | `2.393965` | `13.103928` |
| 锁定 ridge=`1e-8` | `2.412976e-15` | `6.606488e-12` | `2.081844e-11` |

锁定候选的新留出 MSE 为 `2.033051e-14`，最大绝对误差 `8.529415e-7`，实际更新范数 `0.0106208263`，两个实际锚点的最大漂移 `1.110223e-16`。14 个预设调用中 1 个被 API 拒绝，13 个返回候选；11 个通过质量与约束门槛。所选读出有 2 个负系数，最小值约 `-1.06865e-8`，因此改善结论针对已评价的有符号读出，不继承正谱核或全时间域误差定理。

[独立复核](SELECTION_INDEPENDENT_REVIEW_20261229.md)仅使用封存数组和源文件，424/424 项一致性检查通过；没有重新选择或求解候选。它明确保留三项程序限制：预注册文件是外部流程记录、未被选择入口强制校验；平局阈值使用 baseline 验证 SSE 的尺度，本次不影响选择；留出防重标记仅约束当前输出目录。完整执行约 3.604 秒墙钟、2.137 秒 CPU，峰值 RSS 50,612 KiB；这是已知标量目标的局部构造成本，没有同质量 BP 对照或多模态能力结论。

## 8. 已闭合与仍待闭合的具体事项

| 事项 | 本轮结论 | 下一证据 |
|---|---|---|
| 固定 θ 正核能否有限状态实现到给定误差 | 已给显式正构造、证明与数值验证；有限 F64 profile | 接入真实 HX renewal 状态时逐端口保持语义 |
| 小增益能否从归一权重自动获得 | 已否定原卷积的误用；新增单位 DC 低通 | 在选定耦合范数下组合实际 Jacobian／增益 |
| 零 BP 是否能完成固定特征局部编辑 | 可以，有可达充要条件与数值拒绝 | 在真实 HCSN 特征上保留冻结 K 和参数版本 |
| 精确锚点保持是否足以获得泛化优势 | 不能；本轮有明确独立时间点反例 | 新目标与新封存测试族，不能反复用已暴露测试选参 |
| PFT 是否已消除梯度与学习数据 | 没有；原文明确使用导数与采样状态 | 实测所有构造、标注、Jacobian/HVP、执行成本 |
| 当前 C1 接触是否满足全局经典二阶假设 | 不满足该直接推断 | 限域／平滑／弱正则三者选择其一并给适用证明 |
| 多模态 stem 是否优于 SNN／Transformer | 本轮没有对应任务证据 | 等资源、等数据、同上下文与相同评价指标的任务比较 |
| 整个候选在 reset／时钟变化后保持既有能力 | 固定行证明不能覆盖 | 实际新可达轨迹和同一外部目标的独立评估 |

### 可立即执行、与已有检查不重复的后续实验

冻结主 HX→renewal 实现和当前正模式构造，建立**不规则时间输入下的长程续行／首达预测任务**。标签由独立首达参考或高精度仿真得到，输入包含不同时间跨度、reset 时点与可声明时钟变化；按完整轨迹划分训练、选择、封存测试，不能把一条轨迹相邻片段分到不同组。

预先区分四臂：原 renewal 无记忆、同状态数单一时间尺度组、θ 正模式加正则线性读出、同架构 BP 读出／可训练动力学。前三者的目标和 feature generation 成本全部入账，后两者有相同可调参数支持和总预算；必须同时报告准确度、校准、尾部误差、长时域稳定、真实设备吞吐和峰值内存。若只有线性读出变化，就把结论限定为读出训练，不称整网训练优势。

直接编辑臂可以使用保留投影、带预算的正则解或正系数约束，但选择规则先冻结，并使用全新的封存测试。PFT 控制器作为单独消融臂，记录残差闭合和全成本收益；若控制器仍计算 HVP，保留这项成本。此实验才会回答“正记忆与解析算子在有动力学的 HCSN 上是否值得”，不把已经通过的 scalar-kernel 重复检查累加成基础模型突破。

## 9. 原始链接

- T1：[正窗口模式数原文](https://github.com/TrillionniumFoundation/theta-theory/blob/787f82f0da061dcf0d4fec34ce8143e9784610d1/program/clock-audit-20261228-1173/geometry/reciprocal-mode-count.zh.md)。
- T2：[原模式构造代码](https://github.com/TrillionniumFoundation/theta-theory/blob/787f82f0da061dcf0d4fec34ce8143e9784610d1/program/clock-audit-20261228-1173/geometry/check_reciprocal_modes.py)。
- T3：[历史范围与最小实现](https://github.com/TrillionniumFoundation/theta-theory/blob/787f82f0da061dcf0d4fec34ce8143e9784610d1/program/clock-and-generator-20261219/reciprocal-history-range-and-minimal-realization.md)。
- T4：[Doob／时钟原文](https://github.com/TrillionniumFoundation/theta-theory/blob/787f82f0da061dcf0d4fec34ce8143e9784610d1/program/clock-audit-20261228-1173/doob-clock.zh.md)。
- P1：[当前 NDU 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/docs/learning/NDU_FBSDE_SPEC.md)。
- P2：[PFT framework](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/02_framework.tex)。
- P3：[PFT analysis](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/03_analysis.tex)。
- P4：[PFT feedback construction](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/05_feedback_control.tex)。
- H1：[HCSN 二阶 profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/linear_work_scan_20261228/SECOND_ORDER_PROFILE.md)。
- H2–H3：[已有顺序保留编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/sequential_preserved_edit_20261227)。
- W1：[Belief 函数保护](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/wsp_continuation_20261226_e044/root_theory/BELIEF_PROTECTED_REPRESENTATION.zh.md)。
- W2：[递归 NDU 安全改善](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/wsp_continuation_20261226_e044/root_theory/RECURSIVE_NDU_SAFE_EDITING.zh.md)。
- W3：[固定表示收益上界修订](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/wsp_continuation_20261226_e044/literature/fixed_representation_bound/METHOD_REVISED.zh.md)。
- E1：本轮新增 [theta_memory_20261229](../../tools/hcsn/theta_memory_20261229/)；修订 4 的完整结果见 [RESULTS.local.json](../../tools/hcsn/theta_memory_20261229/RESULTS.local.json)。初版工作副本名为 theta_memory_experiment。后续独立选择实验见 [theta_edit_selection_20261229](../../tools/hcsn/theta_edit_selection_20261229/)；原无正则失败记录保持原样。
