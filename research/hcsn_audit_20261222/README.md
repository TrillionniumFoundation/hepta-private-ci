# Hepta Continuous Spiking Network：全仓复核与可执行续研

日期：2026-12-22，America/New_York。审计基准为 `f3f73e2a24371ddea2d72e50733649bb4c50d298`，tree 为 `c815337cc5bd7f234b145acf101044563babafc5`。本轮在基准之后继续提交实现与证据；基准统计不随新增文件回写。

## 1. 结论与实际推进

**利用内生自由边界、解析价值场和首达／重置结构构造可反传的神经网络可行，仓库已经具有相关原型。本轮进一步把固定物理上壁下的成本到边界逆映射做成了可运行、可验证的标量算子。** 目前的训练证据尚未显示直接编辑优于 BP，也未形成优于 Transformer 或现代状态空间模型的全模态预训练结果。

这项研究的关键价值是把“阈值”变成具有控制含义、解析灵敏度和明确作用域的状态接口。解析性能够减少局部求解与求导成本；表示学习、时序信用分配、可达性和整网稳定性仍各自需要解决。

| 本轮交付 | 已观察结果 | 入口 |
| --- | --- | --- |
| 固定物理上壁 `H` 的兼容成本逆解与特征导数 | 9 组数学／数值资格检查通过，含独立原公式与 ODE 对照；交叉审阅发现的消去、实际边界舍入、曲率接口与极端尺度问题均已修复 | [实现与复现](../../tools/hcsn/fixed_upper_cost_20261222/README.md) |
| 固定 `H` 的耦合边界层 | 新增唯一性／稳定性证明与三单元隐式 VJP 参考；活动区、停止区与接触点检查通过 | [耦合推导与实现](../../tools/hcsn/fixed_upper_cost_20261222/COUPLED_BOUNDARY.md) |
| 独立归一化 BP 对照入口 | `just fmt` 成功；Rust 1.95.0 编译原始、归一化、测试三种程序；8 项测试通过，其中 6 项新增 | [实现与构建证据](../../tools/hcsn/reflected_normalized_bp_20261222/README.md) |
| 固定特征的读出 ridge／RLS | 实际执行后两种解相符；平方目标下降但分类 CE 与准确率退化，负结果完整保留 | [实验、推导与原始结果](../../tools/hcsn/frozen_readout_rls_20261222/README.md) |
| 固定特征的 CE／Newton 读出 | 4 次更新达到固定驻点要求；fit/dev CE 下降，但 dev 正确数减少 8 个 | [目标一致的跟进实验](../../tools/hcsn/frozen_readout_ce_20261222/README.md) |
| 完整主树与远端 heads 清单 | 17,829 个文件路径、17,174 个唯一 blob、5,863 个 heads；深读聚焦本任务依赖 | [结构审计](REPOSITORY_REVIEW_ZH.md)、[机器清单](REPOSITORY_INVENTORY.json) |
| 最新训练／编辑文献与数学适用域 | 核验正式来源与作者代码；区分预训练、局部编辑和固定特征读出拟合 | [训练与对照](TRAINING_AND_COMPARATORS_ZH.md) |
| 旧断链定位 | 155 个相对链接中 3 个目标缺失，均指向旧 normalized 目录；当前比较 README 已改指本次独立实现 | [审计记录](REPOSITORY_REVIEW.json) |

首批实现提交：[`a1535f1`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a1535f113aea8049e3235af9848b01a7ab51ed64)、[`5d65818`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5d658182fc331a27af187bde178cf8b519526b89)、[`da672f6`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/da672f63fda2628b231c56b5f31b9d044018c827)。后续审计、RLS 与 HIA、耦合层、CE 实验分别发布于 [`07135ec`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/07135ec9870afe25c07ef4feae23e9a41618f385)、[`3e55820`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3e5582080276697f985a8d139a272de43ffa3e0a)、[`b2de9dd`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b2de9dd4e3987b37acce8831f859a0009c34713e)、[`f723203`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f72320394c0dcda5e2ebb7db84ec74ce03bc9246)。发布均使用预期旧 head 约束，并核对 Git tree 或逐文件 blob 身份；工作区重连后，完整本地 index 与最后实验 tree 再次一致。

## 2. 金融原模型提供了什么

[He 与 Xiong 的 Journal of Finance 2012 正文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf) 第 II 节给出债券定价、带 rollover 收支的 equity 方程、有限责任匹配与内生违约边界；equity 闭式解在附录 A7，边界在式 12。可借用的主要工具是最优停止、自由边界、Laplace 变换、首达估值以及光滑粘贴。

原文的 equity 具有 $E(V_B)=E_V(V_B)=0$。原文没有另外提供一个与 equity 对称、同时满足相同零值和零斜率条件的独立 vanilla Put 神经元。违约概率、首达变换、违约损失价值、期权 Put 是不同对象。神经模型中的“恢复力”和“再生／panic 力”需要各自定义动态方程、符号与源项；金融价值本身不能自动当作物理力。

| 原模型结构 | 神经系统中可操作的定义 | 需要新增的内容 |
| --- | --- | --- |
| 内生违约边界 | 有代价的触发／重置边界 | 神经任务的收益、干预成本和边界控制器 |
| Equity continuation value | 零值、零斜率的 Call 型续存场 | 输入尺度、反馈符号、归一化与耦合 |
| 首达与债务损失估值 | 接近边界的 Risk 场或通量 | 明确选择概率、价值或平滑源项观察量 |
| 终止与回收 | 重置位置与不应期 | 允许重复事件的 renewal 动力学 |
| 流动性恶化的反馈 | 风险反馈对边界／驱动的影响 | 有界性、可达性与稳定性约束 |

仓库的 `boundary_channels_20261221` 已有针对原 He–Xiong 通道的实现。下文的反射／重置模型是有明确控制目标的神经扩展，采用更简洁的常系数算子；它不是原金融模型所有项的同一份公式。

## 3. 一套明确的神经算子定义

设物理状态为 $x\le H$，重置位置 $R<H$，触发边界 $b<R$，生成元

$$
\mathcal L=\mu\partial_x+D\partial_{xx},\qquad D>0.
$$

固定折现 $r>0$、运行收益斜率 $Q>0$、不应期 $\tau>0$，令 $\delta=e^{-r\tau}$。在续存域上，价值满足

$$
(r-\mathcal L)V_b(x)=Qx,\quad V_b'(b+)=V_b'(H)=0,
\qquad V_b(b)=\delta V_b(R)-K.
$$

在固定环境、正且兼容的成本 `K`、强制不应期内无运行收益等假设下，这是已有验证定理覆盖的干预问题；完整条件见 [STATIONARY_VERIFICATION.md](../../tools/hcsn/reflected_network_20261221/STATIONARY_VERIFICATION.md)。定义

$$
I_H(b)=V_b(b),\qquad C_b(x)=V_b(x)-I_H(b).
$$

于是 $C_b(b)=C_b'(b+)=0$，停止区域延拓为零。$C_b$ 可以作 Call 型通道；它的恢复作用还需显式定义反馈方程、坐标方向与增益，再检查参照状态附近的稳定性。

折现首达变换 $h_b$ 满足

$$
(r-\mathcal L)h_b=0,\quad h_b(b)=1,\quad h_b'(H)=0.
$$

它在边界通常有非零空间斜率，直接在停止区延拓为常数会产生导数折点。现有反射 profile 采用

$$
\phi_b(x)=2h_b(x)-h_b(x)^2
$$

构造 Risk 观察量，再配合规定的延迟匹配幅值。因为 $\phi_b'(b)=2(1-h_b(b))h_b'(b)=0$，可以与停止区的常值一阶平滑地连接。这个修改有明确代价：

$$
(r-\mathcal L)\phi_b=r h_b^2+2D(h_b')^2.
$$

它是有非零运行源项的场，不能再解释为原始违约概率或 vanilla Put。该源项身份使双通道具有可检查的数学定义。

### 连续传输与真正的重复放电

若每个神经元的边界是固定常数，仅向下层发送 $b$ 不携带当前输入。可用信息接口应包括动态边界、归一化 safety margin、Call／Risk 观察量，或它们的受控组合。概率模型也可发送吸收边界的流出通量；后者代表群体事件率。

要保留重复放电，必须有重置和不应期、适应状态、群体分布等额外状态。单个自治一维平滑 ODE 不能产生非平凡周期轨道。现有 QVI 研究实现已经包含活动概率网格和 refractory 队列；“跨细胞只传边界”不等于“每细胞内部只有一个标量”。本次主树中相应 8-cell 状态含 400 个数值分量。

局部价值场的闭式解与整条时间演化的闭式解不同。现有网络仍逐步推进概率律；闭式通道没有消除全部时间步、轨迹存储或求解成本。

## 4. 本轮实装的关键：从成本解析地控制边界

固定物理上壁 $H$ 时，区间长度为 $L=H-b$，会随边界变化。已有 [形状导数证明](../../tools/hcsn/reflected_network_20261221/BOUNDARY_COST_SENSITIVITY.md) 和 [全局成本范围证明](../../tools/hcsn/reflected_network_20261221/GLOBAL_COST_RANGE.md) 给出

$$
a_H(b)=-\frac{V_b''(b+)}{h_b'(b)}>0,\qquad
\partial_bV_b(x)=a_H(b)h_b(x),\qquad I_H'(b)=a_H(b).
$$

兼容成本为 $K_H(b)=\delta V_b(R)-I_H(b)$，因此

$$
\boxed{K_H'(b)=-a_H(b)\,[1-\delta h_b(R)]<0},\qquad
\boxed{\frac{db}{dK}=-\frac{1}{a_H(b)[1-\delta h_b(R)]}}.
$$

其数学定义域为 $K>K_{\min}$，其中 $K_{\min}=\lim_{b\uparrow R}K_H(b)$；正成本最优控制解释还要求 $K>0$。这提供了非退化的隐式导数，而不需要对求根迭代反传。对物理状态固定的价值敏感度为

$$
\frac{\partial V_{b(K)}(x)}{\partial K}
=-\frac{h_b(x)}{1-\delta h_b(R)}.
$$

它等于负的预期折现干预次数，具有独立的 renewal 解释。停止区取 $h_b=1$。本轮实现还计入了归一化 Call 的分母随 $b$ 改变的导数，以及 Risk 延迟幅值的导数。

实现用 `gap=R-b` 的单调括区间求根，近边界二阶展开、`expm1/log1p`、稳定特征根和可检测的高精度后备处理消去。求根之后重新以实际返回的物理边界检查成本，不把内部 gap 的零残差误当成返回策略正确。

| 资格检查 | 实测最大误差 |
| --- | ---: |
| 独立高精度原场，scaled | $2.99\times10^{-14}$ |
| 独立 ODE 边值解的 Call | $6.80\times10^{-13}$ |
| 成本逆导数与有限差分，相对 | $6.19\times10^{-11}$ |
| 非接触点 normalized Call 成本导数 | $4.21\times10^{-11}$ |
| 非接触点 Risk 成本导数 | $7.79\times10^{-11}$ |

接触点为 C1、分片 C2，中心差分存在一阶截断偏差：本次步长下两个特征分别约 $7.50\times10^{-7}$、$1.64\times10^{-6}$，减半步长后下降。这些数值在 [原始资格记录](../../tools/hcsn/fixed_upper_cost_20261222/LOCAL_QUALIFICATION.json) 中分开保留。

极端参数回归覆盖了不可表示的边界、大成本时的 `H-x` 消失、小折现率／短区间消去、空间曲率接口不一致，以及两次数值消去为零被误判收敛。有限精度收敛检查是计算证据，不是任意 binary64 参数可计算的定理；超出解析精度或实际可表示域会明确报错。

**现有整网保持固定 `L`；本模块保持固定 `H`。** 整网接入还须更新归一化、网格几何和反向规则。把本模块插入旧 fixed-L reverse 而不修改这些导数，会改变被求导的模型。

普通成本 `K=0.01` 的后续回归进一步将 Brent 相对容差收紧至 `4*eps`，并在需要时检查每侧至多 16 个相邻可表示边界。所有候选继续满足原有的两项成本残差要求；本机该例在收紧求根容差后无需邻点偏移即通过。独立高精度原方程残差为 `1.38e-17`，原不可表示策略仍被拒绝。

![固定物理上壁的标量解析算子与灵敏度](fixed_upper_stationary_operators.png)

图采用预先固定的正成本范围 `[0.01, 3]`，右图 17 点解析导数与中心差分最大相对差为 `1.14e-10`；它是标量数学说明，不使用训练数据。见 [SVG](fixed_upper_stationary_operators.svg)、[绘图源](plot_fixed_upper.py) 与 [输入／输出身份](FIGURE_MANIFEST.json)。

## 5. BP 可用，但光滑边界不是全部条件

已有研究实现具备全 166 参数／输入 reverse，历史整网和局部差分验证分别为 750、134 项。见 [原生整网结果](../../tools/hcsn/reflected_network_20261221/RESULT_REPORT.md)。因此 BP 可用性已有计算证据，无须重新把 HCSN 当作只有概念的架构。

可训练性仍要求：

1. 通道、控制器和损失复合的导数定义一致；若保留离散 reset，须使用正确的事件导数／跳跃条件。
2. 使用隐式边界时，残差 Jacobian 可逆。直接以 value matching 的零斜率分母求导会退化；应联合匹配与光滑粘贴条件或采用上述非退化成本方程。
3. 互相耦合的边界方程 $b=T(b,x;\theta)$ 要满足 $I-T_b$ 可逆；紧域上的收缩界是充分条件。单细胞可微不能自动保证整个耦合网络稳定。
4. 检查实际有限步离散模型的梯度、时间步／网格细化和梯度放大。C1 接触并不保证处处存在平滑二阶导数。

[EventProp](https://www.nature.com/articles/s41598-021-91786-z) 已给出特定连续时间 SNN 的精确事件反传。因此优势应比较梯度代价、状态成本、优化条件和任务表现，而不能建立在“普通 SNN 都不能 BP”的前提上。

### 已实现的固定 `H` 耦合扩展

新 [COUPLED_BOUNDARY.md](../../tools/hcsn/fixed_upper_cost_20261222/COUPLED_BOUNDARY.md) 从两个端点标量场推导整个有限正成本盒上的导数界，构造输入依赖的方程 `K=T(K;s,u)`。`T` 用 sigmoid 保持成本位于盒内；Call、Risk 和可选有符号 margin 参与非对称耦合。显式增益界 `rho<1` 保证唯一平衡，并给出可在训练期间保持该条件的平滑权重参数化。

对 `G=T_K`，反向先汇总边界和特征对成本的 cotangent `q_K`，再解 `(I-G)^T v=q_K`；随后计算实际耦合权重、输入、状态及编码器的 VJP。这样不必保存固定点迭代图，但前向仍需迭代，反向仍支付小矩阵求解成本。

[coupled.py](../../tools/hcsn/fixed_upper_cost_20261222/coupled.py) 和 [qualify_coupled.py](../../tools/hcsn/fixed_upper_cost_20261222/qualify_coupled.py) 已完成三单元参考：`K` 固定在 `[0.05,0.8]`，每个有限差分的正负侧从不同成本盒角点独立收敛。329 次检查用前向共涉及 7,923 次标量逆解（包括端点、接触配置与拒绝检查）；这不是训练样本数。输入、状态和耦合 `W` 逐坐标检查，其余参数矩阵按固定方向检查。

最大固定点残差为 `3.33e-16`，全部伴随调用的最大残差为 `1.39e-16`；停止区和活动区混合损失梯度最大缩放误差分别为 `4.37e-12`、`1.90e-11`。接触点误差随步长减半由 `7.36e-7` 降到 `3.68e-7`；boundary-only 与 margin-only 损失检查也通过。未收敛、超耦合预算、非有限输入及盒外初值均拒绝。详见 [COUPLED_QUALIFICATION.json](../../tools/hcsn/fixed_upper_cost_20261222/COUPLED_QUALIFICATION.json)。

这些导数针对数学平衡映射，不针对浮点迭代、ULP 或精度回退分支。数值导数界使用 1% 余量及额外 `rho<0.8` 准入，并非区间算术证明。文中的泄漏递归流另有定量稳定性定理；本次没有执行该流或移动概率网格。全局收缩域在恒定输入下有唯一吸引平衡点，不能用它同时证明自主持续放电。

## 6. 已有真实比较与本轮方法学修复

下表来自已保留的原 Colab CPU 三臂运行，本轮未把这些历史计时重标为新测量。完整输入、源码、失败候选、查询成本和独立保存数据审计见 [原比较报告](../../tools/hcsn/reflected_comparison_20261221/RESULTS_REVIEW_ZH.md)。

| 方法 | 开发集 CE | 正确数／1495 | 训练窗口秒 |
| --- | ---: | ---: | ---: |
| 共同 warm start | 0.8831609066 | 1135 | — |
| BP + 八点搜索 | 0.8825013838 | 1133 | 17.048734187 |
| Direct + 相同搜索 | 0.8831634244 | 1133 | 18.219592977 |
| Plain BP | 0.8825013838 | 1133 | 2.783270812 |

两个 BP 终点参数逐字节相同。Direct 在这次实验中没有质量或速度优势。搜索 BP 的所有选择都为 `tau=1`，额外查询未带来终点改变；训练窗口包含轮次产物写出，排除最终评估、编译、分配和传输。

三个方法使用相同的 32 个有效坐标、134 个冻结 raw 参数、24×32 个互异训练样本和同一初值。BP-search 与 Direct 共享八点搜索规则；Plain BP 使用同一 BP 方向的固定 `tau=1`，不做候选搜索。训练仅覆盖 fit 前 1000 行中的 768 行；256 行 fit selection panel 属于这些训练行。每条序列是 8 个原观测点各重复 10 次，形成 80 个数值步。1495 行 development 已曝光，不是独立测试集。

原方案共同使用最大 $L_\infty$ 步幅 0.01，但这只是上限，实际方向大小不一致。本轮新增规则

$$
D=-0.01\,g/\|g\|_\infty
$$

用于非零有限梯度；零梯度不编辑，NaN／Inf 明确拒绝。它统一最大坐标幅度，不统一欧氏范数，也不等于泛化最优步长。原真实梯度文件保留，归一化结果独立记录；科学预检继续使用原始梯度程序。

构建与逻辑资格已经完成。本轮归一化 BP 首次远端科学请求返回超时且没有 job ID，状态恢复单列在 [计算观察](COMPUTE_OBSERVATION.json)；没有把缺失输出解释为确定失败，也没有盲目重放。新增训练质量和同机计时必须等待该请求的确定状态与实际完整产物。

## 7. 权重编辑能替代 BP 到什么程度

固定解析特征 $Z$ 和已知监督目标 $Y$ 时，带先验／anchor 的读出拟合是明确可解的无反传子问题：

$$
\min_W\|ZW-Y\|_F^2+\lambda\|W-W_0\|_F^2+\mu\|AW-B\|_F^2,
\quad \lambda>0,\ \mu\ge0.
$$

其唯一解由

$$
(Z^\top Z+\lambda I+\mu A^\top A)W
=Z^\top Y+\lambda W_0+\mu A^\top B
$$

的稳定线性求解给出。固定特征的流式 RLS 可与累计批量目标等价。它避免了这个读出子问题的反向传播，但维度为 $d$ 时通常仍需 $O(d^2)$ 协方差存储。若边界或 encoder 改变，旧特征统计不再对应新的精确问题，必须重算或明确采用近似。

ROME、MEMIT 的官方代码会用 Adam 和 `loss.backward()` 求目标向量；闭式写入权重不意味着整个方法无 BP。[StableEdit](https://proceedings.mlr.press/v306/ma26f.html)、[RLSEdit](https://ijcai.org/proceedings/2026/265)、[GLIME](https://aclanthology.org/2026.emnlp-main.170/) 分别提供归一化、递归二次拟合、偏好与重放等可借鉴模块，研究对象仍是已有表示中的编辑。详细适用条件、公式和原始代码来源见 [训练与对照](TRAINING_AND_COMPARATORS_ZH.md)。

最值得验证的组合是：解析动态／边界块负责可解释的状态演化，稳定读出或低秩记忆支持快速编辑，表示主干保留精确 BP。若要编辑 recurrent coupling，必须同时满足可达性与稳定域；候选目标下降不能保证自由运行网络的任务损失下降，现有 [目标实现误差界](../../tools/hcsn/reflected_comparison_20261221/DIRECT_REALIZATION_BOUND.md) 和 [残差传播界](../../tools/hcsn/reflected_comparison_20261221/DRIVE_RESIDUAL_PROPAGATION.md) 正是在补这一环。

### 本轮真实执行的读出实验

进一步用原始初值保留的 256 行 fit 特征执行了一个独立子问题：冻结全部 76 个 body 坐标，编辑 90 个读出坐标；保留原八维特征和 intercept，固定 `lambda=1`、one-hot 标签及原 head 先验，求解平方损失。协议在新拟合前封存，开发集只在两个解固定后评价。这与旧 upper32 内部编辑的参数空间不同。

| 读出方法 | Fit CE | Fit 正确／256 | 开发集 CE | 开发集正确／1495 |
| --- | ---: | ---: | ---: | ---: |
| 原始 head | 0.8309671710 | 195 | 0.8831609066 | 1135 |
| 批量 ridge | 1.8241077713 | 181 | 1.8462851005 | 1019 |
| 流式 RLS | 1.8241077713 | 181 | 1.8462851005 | 1019 |

两个解的最大参数差为 `3.55e-15`，正规方程缩放残差分别为 `3.88e-15`、`5.59e-15`，原 body 的 608 字节保持不变。fit 正则平方目标从 `34976.63818` 降至 `741.85569`，但 CE 和准确率同时退化。这给出了直接的反例：局部线性问题的解析最优权重不自动等于分类任务改进。

批量求解和 RLS 一遍的单次窗口分别为 `0.002307599 s`、`0.006399056 s`；它们排除了历史特征提取和 body 前反向，不能与第 6 节的整网训练窗口作速度胜负比较。完整 source、输入身份、全部负结果和独立保存数据复核见 [固定特征读出实验](../../tools/hcsn/frozen_readout_rls_20261222/README.md) 与 [INDEPENDENT_REVIEW.json](../../tools/hcsn/frozen_readout_rls_20261222/INDEPENDENT_REVIEW.json)。

### 目标一致的 CE 跟进

在保留上述负结果后，另行封存协议，从原始 head 而非 ridge 结果出发，优化同一 256 行上的 `sum CE + (1/2)||W-W0||_F^2`。这采用精确头部梯度、Hessian、Cholesky 求解与固定 Armijo 规则，属于有导数的读出优化；没有 body BP，也没有开发集调参。

| 指标 | 原始 head | 固定 Newton 终点 |
| --- | ---: | ---: |
| Fit CE | 0.8309671710 | 0.7716253177 |
| Fit 正确／256 | 195 | 200 |
| 开发集 CE | 0.8831609066 | 0.8665090093 |
| 开发集正确／1495 | 1135 | 1127 |
| Fit 正则 CE 目标 | 212.7275958 | 202.5128891 |

实际 4 次更新与 4 个候选均采用 `alpha=1`；终点梯度无穷范数 `2.60e-11` 低于固定阈值 `5.23e-10`。单次头部优化窗口为 wall `0.054201575 s`、process CPU `0.191210358 s`，后者可包含数值库线程，且排除历史特征提取和 body 工作。完整五个状态、四个方向、候选和计数均已独立复核，没有重拟合；原 76 个 body 坐标保持逐字节不变。

正则 CE 强凸，因此读出子问题有唯一解；在实数域，梯度范数给出参数误差与目标差上界。从零先验惩罚的 `W0` 单调降低正则目标还能保证 fit CE 不增。但开发集准确率仍下降，不能把 CE 改善写成所有任务指标胜出。此结果支持目标一致的局部优化研究，尚未支持无需梯度的整网预训练或端到端加速。见 [CE 实验与证明](../../tools/hcsn/frozen_readout_ce_20261222/README.md)、[原始结果](../../tools/hcsn/frozen_readout_ce_20261222/RESULTS.json) 和 [独立复核](../../tools/hcsn/frozen_readout_ce_20261222/INDEPENDENT_REVIEW.json)。

## 8. 与 SNN、Transformer 和多模态 encoder 的比较

| 方向 | 可检验的潜在收益 | 实际需要比较的代价 |
| --- | --- | --- |
| 连续／不规则时间输入 | 时间、风险、重置语义可直接进入算子 | 实际时序推进、状态网格、延迟队列与内层边界求解 |
| 梯度 | 解析／隐式导数减少局部求导成本 | 耦合 Jacobian 条件数、反向轨迹存储、事件条件 |
| 可编辑性 | 低维成本／边界参数及线性读出结构清楚 | 目标求解、协方差、候选 forward、保留测试的完整成本 |
| 相对二值 SNN | 连续 margin 可增加通信精度 | 浮点多通道通常增加带宽；不能继承二值稀疏能耗结论 |
| 相对 Transformer | 部分流式状态可避免完整 KV 轨迹 | 内容寻址与长程检索能力、训练并行度和硬件利用率 |
| 多模态 encoder | 可作时序融合／adapter 或连续控制模块 | 图像、音频、语言表示、对齐目标与大规模训练仍需建立 |

[CfC](https://www.nature.com/articles/s42256-022-00556-7) 已将闭式近似连续时间细胞用于学习；[Mamba-2](https://proceedings.mlr.press/v235/dao24a.html)、[Gated DeltaNet](https://proceedings.iclr.cc/paper_files/paper/2025/hash/4904fad153f6434a7bcf04465d4be2cc-Abstract-Conference.html) 及后续状态空间模型是更接近的计算对照。一般非线性边界递推不自动具备并行 scan。新的贡献应落在内生可控边界、双通道语义、编辑质量或质量／成本优势上。

优先落地路径是 encoder 后的 residual HCSN 时序块，加稳定可编辑读出／记忆；随后再检验是否替换更大比例的主干。公平实验要同时固定输入预处理、参数预算、训练样本、调参预算、验证选择规则和计时边界，报告多个种子与未经选择的独立测试结果。

### 与仓库 NDU 主线的连接

基准中的 [NDU FBSDE 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/docs/learning/NDU_FBSDE_SPEC.md) 已区分 System 1 神经状态与 System 2 递归估值，并定义将任务动作和参数编辑共同纳入资源约束控制。对应 [recursive utility 实现说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/codex-rs/hepta-ndu/RECURSIVE_UTILITY.md) 是有限时域、最多 512 事件的 Q32 标量向后递推；[modality portfolio 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/codex-rs/hepta-ndu/src/modality_portfolio.rs) 管理给定效用、预算与实际输出确认，不能单独作为已求解全模态 Bellman 方程的证据。

HCSN 可以成为这个架构的连续状态块。全局 NDU 的 continuation estimate 和资源影子价格进入局部边界控制器，控制器输出始终满足 `K>max(0,Kmin)` 的成本，再由本次逆映射得到边界；Call／Risk、事件通量和实际计算成本返回上层。每个 cell 是注册主体的优化单元，不能通过私有神经元奖励替换全局目标。计算、训练、编辑和验证成本按实际物理工作计入一次。

固定环境的 `Qx` 价值场可以提供可微特征与局部控制解释；当效用、漂移和成本依赖其他细胞或整段轨迹时，原标量解并不自动成为整个 NDU 耦合问题的精确解。整体梯度仍须通过实际控制器、状态演化和外部目标传播。规范也明确递归效用 `U` 与噪声敏感度 `Z` 不是参数梯度。

还需分别声明训练精度与实际效用算术：当前 Q32 舍入／裁剪不能被直接当成处处平滑的 f64 节点。浮点训练代理、离散策略梯度或其他估计器必须写明其偏差与条件，并在真实效用计算和独立任务结果上验证，不能把解析边界的精确导数外推为整个定点评价流水线的精确导数。

## 9. HIA 的具体作用与现状

HIA 最适合承载稳定解析场、融合前向／伴随、批量小矩阵解、显式 state／reset 生命周期以及可回滚的权重写入。编译时可共享特征根和归一化常数，融合通道计算，减少解释器与调度开销。数值合同应保留 `expm1/log1p`、定义域检查、精度／后备策略和导数规则。

本轮 pinned main 的 13 个 `.hia` 文件位于 WSP 研究路径，当前产品 PEN 加载／消费路径与 QVI/reflected 研究路径也仍分开。后续刷新已成功读取能力 manifest。新的分页读取进一步完成了整个 backend profile 及 Core 文档第一页，两个读取作业均 exit 0；完整 backend 原字节已按服务给出的 SHA256 核验并保存在 [HIA_BACKEND_PROFILE.json](HIA_BACKEND_PROFILE.json)，读取身份见 [HIA_READBACK.json](HIA_READBACK.json)。先前关联到旧作业的 exit 127 历史记录仍保留在 [计算观察](COMPUTE_OBSERVATION.json)，不再作为当前读取状态。

实际发现的 `hepta.hia.program.direct-linux-x86_64.v1` profile 声明整数／布尔标量 ABI、50 个整数／布尔／所有权／缓冲等 opcode，以及分配与内存操作的 runtime imports；这个 profile 没有声明本次 f64 HCSN 所需的浮点算术和 `exp/expm1/log1p/sqrt` 数值接口。当前可先承载受支持的状态与资源管理部分；数学内核要先补齐并资格化对应数值 profile、批量接口和伴随规则，再接入原生前向／反向。此结论限定于本次实际读取的 profile，不能推为所有 HIA 实现的永久能力边界。

HIA 的性能主张应在同一数值精度与任务质量下比较编译器后端、向量化、批量吞吐、内存和实际设备能耗。用 HIA 包装 Python／Rust 调用的路线与原生算子 lowering 应分别记录。

## 10. 当前仍需闭合的工作

| 工作 | 当前状态 | 明确完成条件 |
| --- | --- | --- |
| 固定 `H` 标量成本逆解 | 本轮完成实现与限定范围验证 | 已有源、9 组验证与独立复核 |
| 归一化对照构建 | 本轮完成 | `just fmt`、三种程序编译、8 测试、身份记录 |
| 原科学执行状态与新增对照 | 请求状态恢复中 | 原请求得到确定状态；训练产物、预检、冻结坐标与候选选择可复算 |
| 同机 Direct／BP 时间比较 | 未完成本轮重跑 | 同一硬件、编译器、输入和计时范围，保留完整成本 |
| 固定 `H` 耦合边界层 | 三单元隐式层已实现并通过限定梯度资格 | 已有唯一性／稳定性推导、前向和 VJP；实际递归流另需验证 |
| 固定特征读出子问题 | Ridge／RLS 和 CE／Newton 均已执行并复核 | 完整目标、指标取舍和成本保留；尚无独立测试或整网提速结论 |
| 固定 `H` 概率网络接入 | 移动概率网格／不应期链未接入 | 几何／归一化／概率律一致的时序 forward+reverse 与差分验证 |
| QVI／reflected 产品集成 | 研究实现与 PEN 产品路径分离 | 明确模型格式、生产消费路径、状态恢复与实际工具调用闭环 |
| HIA 原生 HCSN | 已读到 backend，发现具体数值接口缺口 | 资格化 f64／稳定超越函数／批量与伴随接口，再通过原生前向反向及端到端一致性 |
| 全模态主干优势 | 研究假设 | 匹配现代基线的多种子质量、time-to-quality、显存与实测能耗 |

运行时优先观察了 Colab／Kaggle 的现有资源；6 个候选均未 ready，包含 transport、bootstrap 和 busy 情况。独立编译改用已配置 desktop CPU，标量数值验证在当前执行环境完成。没有把历史云端成功当成本轮资源可用，也没有设置定时续研任务或以固定时长的空跑替代研究。

## 11. 复现与证据布局

固定 `H` 标量验证：

```bash
python tools/hcsn/fixed_upper_cost_20261222/qualify.py --output /tmp/hcsn-fixed-upper-check.json
```

固定 `H` 耦合平衡及隐式梯度资格：

```bash
python tools/hcsn/fixed_upper_cost_20261222/qualify_coupled.py --output /tmp/hcsn-coupled-check.json
```

归一化入口的构建／逻辑测试：

```bash
python tools/hcsn/reflected_normalized_bp_20261222/run.py --out /tmp/hcsn-normalized-build
```

科学执行须额外提供三个原输入路径，并使用新的输出目录；入口先核对 19 个依赖身份、原输入 SHA256 和真实梯度预检，具体命令见该目录 README。未恢复的原请求不能靠换 key 盲目重放。

主树与分支清单保留为 `main_tree.json.gz`、`remote_heads.tsv.gz`，属于路径／对象 inventory。研究目录与限定源读审计见 [REPOSITORY_REVIEW_ZH.md](REPOSITORY_REVIEW_ZH.md)；它明确区分当前主树覆盖、历史分支证据、本轮实际执行和未执行部分。

本次工作以可复查的推导、实现、验证和提交计量。20 小时连续研究与所有科研目标闭合并未被这些有限产物证明；不据此宣称已完成全模态训练或获得通用训练加速。
