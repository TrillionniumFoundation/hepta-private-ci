# Hepta Continuous Spiking Network：仓库审计与连续自由边界网络研究

日期：2026-12-22，America/New_York。审计基准为 `f3f73e2a24371ddea2d72e50733649bb4c50d298`，tree 为 `c815337cc5bd7f234b145acf101044563babafc5`。本轮在基准之后继续提交实现与证据；基准统计不随新增文件回写。

## 1. 结论与实际推进

**已经构造出可反传的多层 Continuous Free-Boundary Flow 参考网络：每个相位单元保留位置、恢复状态和实际边界，层间传递连续 margin/Risk，边界按解析时间流演化，完整离散反向已经验证。** 金融自由边界方法提供了可用的建模工具；目前真实任务结果仍未支持 HCSN 优于同宽 reservoir，更未建立全模态大模型或 Transformer 的质量／训练速度优势。

本轮持续完成了推导、实现、独立复核和预先封存的实验。此前已核实远端提交 [e551400](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e55140041978c97454b0ba0d66f7b6b833e97850)，包含完整五种子 history/phase 结果、实际反向重放、移动边界单元、可逆消息几何和九组周期轨道记录。之后新增的共享时钟网络与接点收敛包，按各自源码身份和资格记录交付。

| 已完成的研究环节 | 具体证据与作用 | 入口 |
| --- | --- | --- |
| 固定物理上壁的成本逆解 | 兼容成本单调性、形状导数与九组独立数值检查 | [标量算子](../../tools/hcsn/fixed_upper_cost_20261222/README.md) |
| 概率型时序参考 | SG/BE、移动几何、FIFO 不应期、重置及整网 VJP；质量与稳态事件率检查 | [时序理论](../../tools/hcsn/fixed_upper_temporal_20261222/THEORY.md)、[闭环参考](../../tools/hcsn/fixed_upper_closed_loop_20261222/README.md) |
| 概率网络五种子任务 | 全部执行、10475 项独立检查与选定真实物理重放；BP 平均准确率54.69%，对应 reservoir 为60.63% | [完整结果](../../tools/hcsn/fixed_upper_pilot_20261222/results/AUDIT_FIVE_SEEDS_FINAL_ROG.json) |
| 历史表示五种子对照 | 全部执行、5363 项独立检查；HCSN48为81.33%，reservoir48为86.17%，负结果保留 | [混合版本审计](../../tools/hcsn/fixed_upper_history_probe_20261222/results/AUDIT_FIVE_SEEDS_MIXED_V2_V3_FINAL.json) |
| 相位动力学与阈值行为 | 有界性、Hopf、输入阈值研究；九组固定参数实验中六组周期轨道跨越边界 | [相位理论](../../tools/hcsn/fixed_upper_phase_20261222/THEORY.md)、[周期轨道](../../tools/hcsn/fixed_upper_phase_pulse_20261222/README.md) |
| 相位网络五种子任务 | 9606 项审计；保存产物诊断与200次forward、160次reverse重放；60次Adam终点未充分优化 | [完整审计](../../tools/hcsn/fixed_upper_phase_pilot_20261222/results/AUDIT_FIVE_PHASE_SEEDS_FINAL_ROG.json)、[重放](../../tools/hcsn/fixed_upper_phase_pilot_20261222/results/PHASE_PHYSICS_REPLAY.json) |
| 真正移动边界的相位单元 | 三状态、实际b场形变、解析边界流和完整RK4逆链；保留初次接点检查失败及修正依据 | [单元证明与实现](../../tools/hcsn/fixed_upper_moving_phase_20261222/README.md) |
| 可逆 margin/Risk 几何 | 在边界盒内全局单射，两个接点均非退化；显式逆Jacobian与扰动界 | [几何定理](../../tools/hcsn/fixed_upper_geometry_20261222/THEORY.md) |
| 共享时钟的多层移动网络 | 上层读取下层步首状态；直接目标边界使每步成本逆解次数为零；全52个坐标、因果性及分块反向检查 | [网络](../../tools/hcsn/fixed_upper_moving_network_20261222/README.md) |
| 接点处的连续梯度收敛 | C1,1条件下保守界，有限横穿下状态O(h³)、灵敏度O(h²)充分界；保留非单调细化结果 | [接点研究](../../tools/hcsn/fixed_upper_moving_contacts_20261222/THEORY.md)、[根审阅](../../tools/hcsn/fixed_upper_moving_contacts_20261222/ROOT_REVIEW.md) |
| 局部权重编辑 | 固定读出ridge/RLS与CE/Newton已执行；五种子相位head诊断完成；已知下一margin/Risk的移动隐式控制可反解并做线性编辑 | [读出实验](../../tools/hcsn/frozen_readout_ce_20261222/README.md)、[相位编辑](../../tools/hcsn/fixed_upper_phase_edit_20261222/THEORY.md) |
| 静态容量与显式权重构造 | 实际有限步单元具有sigmoidal子类；有限锚点可直接构造并编辑，代价与局限单独证明 | [容量与构造](../../tools/hcsn/fixed_upper_capacity_20261222/THEORY.md) |
| HIA原生边界核 | Q30算子实际机器码执行，28672反馈步与精确整数参考一致；完整浮点场后端仍待接通 | [原生执行](../../tools/hcsn/hia_q30_boundary_20261222/results/QUALIFICATION.json) |
| 仓库与能力审计 | 17829路径、17174个blob条目、5863 heads的结构清单；语义深读聚焦本任务依赖，HIA能力以实际契约为准 | [仓库覆盖](REPOSITORY_REVIEW_ZH.md)、[HIA刷新](HIA_REFRESH_V3/OBSERVATION.json) |

上表的准确率来自同一128行fit／256行已曝光development子集，但各实验的模型、初始化与时钟按各自协议固定。不同实验、机器与计时口径不能合并成速度胜负。完整模型预训练、内部目标发现、长期信用分配、产品接入和原生数值后端仍需要各自的证据。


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

**历史 reflected 整网保持固定 `L`；本模块保持固定 `H`。** 后续新增的 fixed-H 时序实现已独立更新归一化、网格几何和反向规则，见第 5 节。历史 fixed-L 实现继续保留其原有模型身份；两个实现不共用不匹配的几何导数。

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

这些导数针对数学平衡映射，不针对浮点迭代、ULP 或精度回退分支。数值导数界使用 1% 余量及额外 `rho<0.8` 准入，并非区间算术证明。原耦合文档中的泄漏递归流与下面实际执行的概率网络是不同模型；其稳定性结论不能直接相互替代。

### 已接通的移动边界时序图

新 [时序实现](../../tools/hcsn/fixed_upper_temporal_20261222/temporal.py) 使用固定物理上壁和质量坐标

$$
y=\frac{x-b}{H-b},\qquad \rho=(H-b)p,\qquad
a(y)=\frac{\mu-v(1-y)}{H-b},\quad d=\frac{D}{(H-b)^2}.
$$

控制器给出目标边界 `t=beta(K)`；实际边界按 `b+=(1-alpha)b+alpha*t` 松弛，`alpha=1-exp(-gamma*dt)`。每步用旧几何与步内速度冻结系数，采用正性 SG 通量和隐式 BE 三对角求解。它是连续移动边界方程的一种明确离散近似；局部价值场闭式不使整条时序演化变成闭式。

吸收质量在步末加入 FIFO 队尾，旧队首在步末按新几何的三次 B-spline 分配回活动网格。没有质量裁剪或人为重归一化。反向覆盖生成元、速度、实际边界、目标边界、完整重置 stencil 和不应期观测。Risk 在剩余不应期 `u` 内为 `1-exp(-ru)+exp(-ru)*P_b(R)`，包括必需的运行源项；Call 使用已支付干预成本的继续价值，单条轨迹在重置处仍有规定的跃迁。

固定边界的独立续生计算给出

$$
j_{N,\Delta t}=\frac{1}{\tau+\Delta t+m_Q},\qquad
m_Q=\boldsymbol1^T(-Q_N)^{-1}d_R.
$$

额外 `dt` 来自本实现的步末时钟合同。零漂移时进一步独立得到 `m_Q=m_cont-dx^2/(24D)`；六个配置的最大绝对误差为 `2.24e-13`。20 个模型时间单位、2,000 步的实际轨迹累计约 `16.81268` 次期望事件，质量漂移 `6.33e-14`，终点事件率与离散 oracle 相差约 `5.4e-14`。这里的模型时间不是运行小时数。

新 [闭环实现](../../tools/hcsn/fixed_upper_closed_loop_20261222/closed_loop.py) 把每细胞的 `y dot active` 送入耦合成本控制器，再更新真实概率律并输出实际边界的 Call／Risk。当前反馈摘要是无条件第一矩；实际群体 Call／Risk 是输出，尚未直接作为该控制器反馈。三细胞状态有 63 个标量，八步分类协议使用 72 个 controller 参数与 70 个 head 参数。完整 180 坐标检查执行了 361 条独立前向序列，含 64,980 次标量逆解和 9,747 次群体线性求解；最大缩放误差 `3.43515e-11`。这些是梯度资格工作量，不是训练样本或速度优势。

### 稳定分布与持续事件流

[稳定性推导](../../tools/hcsn/fixed_upper_closed_loop_20261222/STABILITY.md) 证明了边界盒与逐细胞非负单位质量的不变紧域，以及固定网格、有限时域上的可微性。FIFO 通常阻止一步严格收缩；在 `L=1+max(M_i)` 步后结合 Doeblin 共同质量与控制器反馈增益，可得到显式二维小增益充分条件。

对默认参数，高精度评估得到 `log10(epsilon)=-775.366`；充分条件矩阵的两个对角元约 `4.862`、`20.178`，因此默认参数不通过。可证明的非空小反馈邻域极小，不能作为实用训练预算；该充分条件失败也不等于实际网络不稳定。长期局部谱与更紧的全局界须分别验证。

当分布收敛到稳态时，正的吸收—重置通量仍可持续存在。因此群体分布稳定与个体持续放电兼容，不需要群体状态形成极限环。当前重复事件轨迹支持续生机制；它没有验证默认闭环的全局收缩。

### 三状态相位单元与共享时钟的移动边界网络

概率律模型之外，现已实现另一条低维相位路线。单元状态为 $(x,v,b)$，给定步内恒定 drive $u$ 和目标边界 $b_*\in[b_{lo},b_{hi}]$，

$$
\dot x=u-\kappa x-Ac(x;b)-BP(x;b)-v,\qquad
\dot v=\epsilon(x-\gamma v),\qquad
b(t)=e^{-\lambda t}b(0)+(1-e^{-\lambda t})b_*.
$$

边界流是解析的；$x,v$ 使用显式声明的 RK4 离散。每个 RK4 阶段都在该时刻的实际边界计算场与形状导数，反向同时覆盖旧边界和目标边界。Call/Risk 在 $x\le b$ 与 $x\ge H$ 的常数延拓满足 C1 接触，因而无需对二值阶跃使用替代梯度。[移动单元](../../tools/hcsn/fixed_upper_moving_phase_20261222/THEORY.md) 给出了有界性、常目标下 Hopf 结构的保留及离散充分条件；有界轨迹并不等于相邻轨迹或梯度收缩。

实际网络把 $m=x-b$ 与 Risk 成对发送。新 [几何定理](../../tools/hcsn/fixed_upper_geometry_20261222/THEORY.md) 证明：在声明的紧边界盒内，$(x,b)\mapsto(m,P)$ 全局单射，其 Jacobian 行列式 $J=P_b+P_x$ 有正下界。它允许从两个观测恢复位置与实际边界；恢复变量 $v$ 还需要时间导数和已知控制。接点附近的 Call/Risk 则共享二次主项，可能近乎负线性相关；[展开与实测诊断](../../tools/hcsn/fixed_upper_geometry_20261222/FEATURE_GEOMETRY.md) 解释了为什么保留内部双通道力的同时，应另行检验 margin/Risk 通信。

[共享时钟实现](../../tools/hcsn/fixed_upper_moving_network_20261222/README.md) 让所有上层读取下层步首状态，然后各层推进。目标边界直接由盒内 sigmoid 给出，兼容成本作为解析元数据，每个 step/pullback 的成本逆解次数为零。初始化边界盒仍有单独记录的求解成本。两层、每层三个单元、五维输入共有18个动态状态与78个body参数；六维十分类 affine head 再加70个参数。

这个时钟有明确的流水线延迟：$L$层的第$k$个步末状态只可能依赖到第$k-L+1$个输入。因此八个观测、两层网络的最终读出需要第九步，一次零输入收尾使第八个观测能够到达上层；时间与操作账本均计入这一步。历史读出取上层第2至9步，而非遗漏最后一个观测的第1至8步。推导见 [时序因果锥](../../tools/hcsn/fixed_upper_moving_network_20261222/PIPELINE_LATENCY.md)。

现有52坐标完整检查包含全部32个训练参数、8个输入、12个初态坐标；两档差分宽度最大缩放误差为 $2.78\times10^{-10}$、$5.18\times10^{-10}$。同目标的成本／边界参数化前向在三个固定样例中逐位一致，流式前向也逐位一致，分块反向最大差异约 $1.96\times10^{-17}$。这些是小规模正确性证据。

[接点收敛研究](../../tools/hcsn/fixed_upper_moving_contacts_20261222/THEORY.md) 另外处理连续模型与离散灵敏度的差别：一般紧域 C1,1 情形给出保守的状态 $O(h^2)$、灵敏度 $O(h)$ 充分界；有限次横穿接点时可提升为状态 $O(h^3)$、灵敏度 $O(h^2)$。两个固定样例保留所有细化结果，包括一次灵敏度误差暂时增大。保存的 Hermite 插值事件检查不替代真实 ODE 的区间包围证明。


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

### 完成的三组五种子实验

以下是固定种子11、29、47、71、101的完整结果。每组使用128行fit和256行development；development已经在历史研究中曝光。表中“±”是同一数据划分下的样本标准差，反映初始化变化，不能当作五次独立数据重复。不同组的初始化、特征归一化和时钟按各自预先封存协议固定。

| 实验及方法 | 开发集准确率，均值±样本标准差 | 同组解释 |
| --- | ---: | --- |
| 概率网络，冻结body的CE head | 52.11% ± 4.09个百分点 | 只优化70个head坐标 |
| 概率网络，body+head BP | 54.69% ± 6.63个百分点 | 60次固定Adam更新 |
| 同组reservoir，CE head | 60.63% ± 2.80个百分点 | BP臂平均仍低5.94个百分点 |
| 历史探针，HCSN末态6维 | 51.80% ± 4.32个百分点 | 与历史48维共用冻结body |
| 历史探针，HCSN历史48维 | 81.33% ± 1.01个百分点 | 更完整的历史显著改善读出 |
| 同组reservoir历史48维 | 86.17% ± 1.22个百分点 | HCSN历史臂平均仍低4.84个百分点 |
| 同组原始输入40维 | 85.55% | 相同输入与零head先验使五个结果相同 |
| 固定边界相位网络，冻结body的CE head | 38.44% ± 5.74个百分点 | 初始Call/Risk末态特征 |
| 固定边界相位网络，body+head BP | 31.72% ± 10.10个百分点 | 固定60次更新尚未到驻点 |
| 同组reservoir，CE head | 60.94% ± 2.78个百分点 | 现有相位方案未取得质量优势 |

概率组完成10475项保存数据审计，历史组5363项，相位组9606项；另对概率／相位组各重放200次实际forward和160次reverse，零次学习更新。相位重放最大缩放误差 $1.71\times10^{-14}$。入口分别见 [概率结果](../../tools/hcsn/fixed_upper_pilot_20261222/results/AUDIT_FIVE_SEEDS_FINAL_ROG.json)、[历史结果](../../tools/hcsn/fixed_upper_history_probe_20261222/results/AUDIT_FIVE_SEEDS_MIXED_V2_V3_FINAL.json)、[相位结果](../../tools/hcsn/fixed_upper_phase_pilot_20261222/results/AUDIT_FIVE_PHASE_SEEDS_FINAL_ROG.json)。

历史对照说明，压缩到末态六维是当前配置的一项明显瓶颈；它没有证明历史拼接后的模型优于传统表示。48维读出有490个head参数，6维读出有70个；真正对应的对照是相同维度的reservoir历史臂。它们仍使用同一已曝光development，而不是独立test。

相位保存轨迹揭示了进一步问题：五个BP终点的fit停止区占比约27.6%至45.1%；60次更新中有46至56次触发梯度裁剪；终点完整fit正则head梯度无穷范数仍约20.4至58.3。部分设计矩阵降秩，多对非恒定Call/Risk接近负相关。新版 [列诊断](../../tools/hcsn/fixed_upper_phase_pilot_20261222/results/COLUMN_DIAGNOSTIC_ADDENDUM.json) 用精确范围检查常数列，修正了“浮点方差恰为零”会漏掉常数Risk列的问题。原诊断和全部模型结果保持原样。

因此后续分成两个可独立判定的问题：固定已有BP body后重拟合CE head，检验头部未优化的影响；用真正移动边界和margin/Risk，在同一冻结轨迹上比较末态与历史、Call/Risk与margin/Risk。前者协议已在 [e551400](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e55140041978c97454b0ba0d66f7b6b833e97850) 发布后执行五个拟合，审计单列；后者要先封存包含8+1时钟的新协议，再进行真实数据计算。

原概率组五次科学窗口共844.38秒，完整控制命令窗口1296.85秒已包含这些科学工作，不能相加。历史组seed11在Colab，其余四个transport-v3在ROG，九个科学源文件和两个数据文件逐字节不变；跨机器计时不合并比较。相位组五次均在同一ROG CPU环境，每个科学窗口约6.90至7.49秒。完整资源、失败和产物账本保留在各组目录，局部head求解时间不能代替端到端训练成本。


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

### 五种子相位 head 重拟合的结果

在 [e551400](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e55140041978c97454b0ba0d66f7b6b833e97850) 封存后，五个原 joint body 各进行一次头部重拟合，全部到达原协议规定的驻点。每个问题固定原body、已存六维特征、原fit归一化和原随机head先验，优化相同的正则CE目标；这次没有调用神经元forward或reverse。

| 比较端点 | 开发集正确数，seed 11/29/47/71/101 | 平均准确率 | 平均CE |
| --- | --- | ---: | ---: |
| 原joint60 | 63 / 108 / 86 / 47 / 102 | 31.72% | 2.02880 |
| 固定joint body，重拟合head | 67 / 136 / 90 / 66 / 135 | 38.59% | 2.07152 |
| 原始body，原冻结CE head | 79 / 103 / 102 / 90 / 118 | 38.44% | 1.71648 |

新head相对原joint平均增加6.875个百分点准确率，五个seed的fit CE均下降。但相对原始body的冻结CE端点，平均准确率只增加0.156个百分点，平均开发集CE增加0.35503。尤其seed47的开发集CE从2.25360增至3.51484。头部未收敛确实解释了部分问题，单独修复它仍未产生稳健泛化收益。

原独立审计保留1908项检查和seed47的一项低精度残差标量比较失败。附加核验逐位复现冻结源的残差，并用80/120位独立协方差HVP验证原来的 $10^{-10}$ 残差门限；七项附加检查通过，没有放宽门限或重新执行科学拟合。完整原错误和对应解决证据见 [组合验证](../../tools/hcsn/fixed_upper_phase_head_refit_20261222/results/COMBINED_VERIFICATION_FIVE_HEAD_REFIT_SEEDS.json)。

头部优化窗口平均约2.886毫秒，只计已给定特征的小矩阵问题；取得这些body的原joint训练、特征计算、来源核对和评估必须分别计入全流程。这个局部速度不能证明从头训练已被权重编辑替代。

### 已知内部目标的边界和驱动编辑

新 [移动隐式单元](../../tools/hcsn/fixed_upper_moving_implicit_edit_20261222/THEORY.md) 采用准确边界松弛端点与隐式Euler相位步。全盒强单调条件保证每一步的唯一根和C1隐式反向；能量估计另外保证有界输入下的状态控制。它是独立定义的离散模型，性能不能直接继承RK4网络结果。

给定旧状态与下一步目标 $(m_*,P_*)$，可逆几何确定 $(x_*,b_*)$。若 $b_*$ 严格位于一步可达边界区间，目标边界logit和所需drive可显式反解；随后对这些已知控制目标作带先验的线性最小二乘编辑，无需神经元BP。16-anchor合成验证的pair误差 $2.62\times10^{-7}$ 低于包含两侧数值残差的界 $9.81\times10^{-7}$。改变旧状态后，忽略漂移的旧界确实失效；完整漂移项重新覆盖误差。相同特征对应矛盾内部目标的不可实现下界也被保留。

这解决的是“已知下一状态，如何实现参数编辑”。从任务标签发现有用内部目标，以及跨深度、跨时间分配信用，仍需独立方法。

### 显式构造一个无梯度的有限锚点网络

[静态容量证明](../../tools/hcsn/fixed_upper_capacity_20261222/THEORY.md) 把实际单元写成 $x_T(u)=a_Tu+r_T(u)$：线性增益非零，非线性余项对drive一致有界。固定边界的归一化Risk因而是连续sigmoid，实际一层网络的线性读出包含经典Cybenko逼近族；容量结论不依赖用一个假设激活函数替换真实动力学。

进一步的 [显式权重构造](../../tools/hcsn/fixed_upper_capacity_20261222/CONSTRUCTIVE.md) 用分离投影对$n$个给定输入排序，构造$n-1$个真实相位单元，并通过目标差分直接写入head。八个合成锚点的全网络输出最大误差为 $2.22\times10^{-16}$；随后改变两个目标，零神经元forward／reverse的代数head编辑保留其余六点，最大变化同量级。

这种有限记忆构造无需梯度或优化迭代，但宽度随锚点数增长，投影间隔小时权重会很大。当前参考还逐对验证分离条件，完整构造成本是 $O(n^2d+nq+n\log n)$，另计有理数位复杂度与物理初始化；后续head编辑为 $O(nq)$。它给出了实际可执行的无BP子类，尚未给出未知样本质量或大模型time-to-quality优势。独立审查发现的一般参数舍入和复杂度说明问题已修复，原证据保留，默认数值数组逐位不变；见 [更正复核](../../tools/hcsn/fixed_upper_capacity_20261222/CORRECTION_REVIEW.json)。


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

### 已执行的 HIA 原生 Q30 边界核

本轮进一步把一个明确子算子落到真正原生机器码。令 $S=2^{30}$，归一化实际边界、目标边界和松弛系数用整数 $B,T,A_q\in[0,S]$ 表示，原生 [kernel.hiaasm](../../tools/hcsn/hia_q30_boundary_20261222/kernel.hiaasm) 实现

$$
B^+=\left\lfloor\frac{(S-A_q)B+A_qT+S/2}{S}\right\rfloor.
$$

输入先作范围检查；互补系数使最大中间值不超过 $2^{60}+2^{29}<2^{63}$，输出保持在整数盒内。$A_q=0$、$A_q=S$ 和 $B=T$ 的对应更新完全精确。一般单步舍入误差不超过 $1/(2S)$，另有明确的状态、目标和系数量化误差递推。指数系数在核外用有理数Taylor包围预计算，原生核本身没有浮点指数调用。

已执行402个工具用例，其中393个正常返回、9个越盒拒绝；另在七组4096步序列中，把每次原生输出回送下一步，共28672次实际native调用，与Python任意精度整数oracle零差异。最小非零系数案例的累计浮点比较误差约 $1.82\times10^{-6}$，比普通系数大，已完整保留在报告中。见 [执行结果](../../tools/hcsn/hia_q30_boundary_20261222/results/QUALIFICATION.json) 和 [独立审阅](../../tools/hcsn/hia_q30_boundary_20261222/INDEPENDENT_REVIEW.md)。

这个核实现了可部署的整数边界更新，完整HCSN的 $x,v$ 浮点场与反向仍未原生化。整数舍入映射也不是C1训练算子。现有native验证回执中，同实现编码检查通过；独立lowering核验明确返回unsupported，原因是当前Safe Core子集不含所用的 int.mul.checked。没有把有限运行、手工溢出证明或相同实现重编码冒充完整机器正确性证明，也没有修改或采用共享backend/runtime。


## 10. 已闭合环节与仍需证据的目标

| 工作 | 当前状态 | 下一项实际判据 |
| --- | --- | --- |
| 固定H标量成本逆解与形状导数 | 完成参考实现、证明与独立数值复核 | 在新参数域扩展时重新核对可解条件 |
| 概率网络时序／FIFO／reset／完整VJP | 研究参考已接通，守恒、稳态率与有限差分已核验 | 产品状态合同与生产加载路径 |
| 五种子概率任务 | 全部完成并独立审计 | 当前结果低于reservoir，质量差距尚在 |
| 五种子历史探针 | 全部完成；48维显著优于末态6维 | 历史48维仍低于同维reservoir和raw40 |
| 五种子相位任务及head诊断 | 原实验、物理重放、独立head重拟合均完成 | head修复未恢复稳定泛化优势，需继续改进表示与训练 |
| 三状态移动相位单元 | 解析边界流、实际场形变、完整RK4伴随已核验 | 在真实任务中验证当前构造 |
| margin/Risk几何及共享时钟网络 | 可逆坐标、52坐标反向、因果性和分块一致性完成 | 四种readout的预先固定真实对照 |
| 接点梯度细化 | 条件性收敛推导、两固定横穿样例、保存路径事件核验完成 | 擦碰／密集接点与更广参数域另行研究 |
| 已知内部目标的移动隐式编辑 | 唯一根、能量界、完整实现误差预算和合成负对照完成 | 从任务标签发现有用内部目标 |
| 静态容量与有限锚点显式构造 | 实际算子子类的证明、45次单元及56次全网络合成检查完成 | 压缩、泛化和大规模构造成本 |
| HIA Q30边界更新 | 真正原生执行与精确整数参考一致 | 独立lowering支持，以及完整浮点场／伴随后端 |
| 全闭环长期稳定性 | 不变域／有界性与有限时域可微已证；默认全局收缩充分条件不通过 | 更紧的全局条件、训练后长期敏感度与可靠梯度域 |
| 原归一化Direct/BP请求 | 请求状态尚未恢复为确定终态 | 不盲目重放；获得原请求状态与完整产物 |
| QVI/reflected产品集成 | 研究参考与PEN生产路径仍分离 | 模型格式、载入、状态恢复和真实工具调用闭环 |
| 全模态主干与训练优势 | 尚未建立 | 公平现代基线、未曝光独立test、多种子time-to-quality、显存与实测能耗 |

Colab/Kaggle始终优先检查。原概率五种子均实际使用task-owned Colab CPU并完成释放；历史seed11的科学结果已归档，但其原Colab释放仍缺少确定回执。该项保留pending，不把科学产物完成写成资源释放完成。其余历史seed按transport-v3转ROG，科学源码与数据身份保持一致。

最新一次 [只读资源观察](MOVING_FEATURE_COMPUTE_OBSERVATION.json) 仍为六个候选零ready：三个Kaggle候选HTTP_ERROR；两个Colab账号busy；第三个Colab账号已有runtime且要求显式绑定。没有借用其他任务的runtime。新moving实验据此使用已授权ROG fallback，保持科学协议固定，并分别记录物理工作、控制调度和历史成本。旧cleanup只有在出现新runtime/adapter线索时才有意义，未以重复失败调用充当推进。

新增内容使用已配置主机进行限定资格与独立保存数据审计。仓库的just fmt通过仅覆盖该formatter实际列出的路径，其Python路径集未包括tools/hcsn；不把格式命令成功当作这些数学源文件经过自动格式化或验证。GitHub Actions状态以对应commit的真实run回执为准，queued不写成绿色通过。

本次持续推进以实际推导、代码、唯一科学执行、审计和远端提交计量。没有创建定时续研任务，也没有用固定时长空跑代替研究。有限产物没有证明20小时连续在线或全部科研目标闭合，报告据实保留上述剩余目标。


## 11. 复现与证据布局

固定 `H` 标量验证：

```bash
python tools/hcsn/fixed_upper_cost_20261222/qualify.py --output /tmp/hcsn-fixed-upper-check.json
```

固定 `H` 耦合平衡及隐式梯度资格：

```bash
python tools/hcsn/fixed_upper_cost_20261222/qualify_coupled.py --output /tmp/hcsn-coupled-check.json
```

固定 `H` 时序单元与完整闭环反向资格：

```bash
python tools/hcsn/fixed_upper_temporal_20261222/qualify_temporal.py --output /tmp/hcsn-temporal-check.json
python tools/hcsn/fixed_upper_closed_loop_20261222/qualify.py --output /tmp/hcsn-closed-loop-check.json
```

新真实任务的协议先发布在 `ccaabb0d4453510bca6dafca8fc5385127727dab`，科学源码、输入与 cloud package 构建入口冻结在 `836edf60ca41ba26eee07a67fb123d554d1c5c44`。时序与闭环实现分别发布在 `0cecfe71c8b0fcc0e387c8681e56bddbe4731a45`、`ccaabb0d4453510bca6dafca8fc5385127727dab`。实际五种子结果及独立保存数据审计已经完成，见第6、7节所列完整产物。

归一化入口的构建／逻辑测试：

```bash
python tools/hcsn/reflected_normalized_bp_20261222/run.py --out /tmp/hcsn-normalized-build
```

科学执行须额外提供三个原输入路径，并使用新的输出目录；入口先核对 19 个依赖身份、原输入 SHA256 和真实梯度预检，具体命令见该目录 README。未恢复的原请求不能靠换 key 盲目重放。

主树与分支清单保留为 `main_tree.json.gz`、`remote_heads.tsv.gz`，属于路径／对象 inventory。研究目录与限定源读审计见 [REPOSITORY_REVIEW_ZH.md](REPOSITORY_REVIEW_ZH.md)；它明确区分当前主树覆盖、历史分支证据、本轮实际执行和未执行部分。

### 新增参考与保存数据审计

共享时钟移动网络及静态容量的独立资格可在新的输出目录重跑：

```bash
python tools/hcsn/fixed_upper_moving_network_20261222/qualify.py --out /tmp/hcsn-moving-network-check
python tools/hcsn/fixed_upper_capacity_20261222/qualify_capacity.py --out /tmp/hcsn-capacity-check
python tools/hcsn/fixed_upper_capacity_20261222/qualify_constructive.py --out /tmp/hcsn-capacity-check
```

移动隐式编辑的完整命令与依赖身份见 [README](../../tools/hcsn/fixed_upper_moving_implicit_edit_20261222/README.md)。Q30原生验证必须绑定实际emitted image与ABI，流程见 [HIA核说明](../../tools/hcsn/hia_q30_boundary_20261222/README.md)，不能用Python整数参考代替原生执行。

概率、历史、相位及head-refit目录保存各自冻结protocol、逐种子ZIP、完整候选轨迹和独立auditor。复核保存数据与重新执行科学拟合是不同操作；已完成的科学种子不以同一协议任意重跑。新的研究假设需另行封存，保留全部失败和负结果。
