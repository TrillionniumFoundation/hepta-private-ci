# Hepta Continuous Spiking Network：全仓定位、数学建模与本轮研究综合
日期：2026-12-19。主线固定版本：45f4d808197b04a6a68ba4b2ac3d6f0c80944573；原 HCSN 研究基线：d6bb277d16ff65ca9af6e193a53b8b6387b49552。本轮分支：research/hcsn-renewal-audit-20261219-b963。

## 1. 核心判断

**这条建模路线具有明确的数学可行性。本轮从带重置成本和不应期的最优控制问题推导出内生自由边界、价值匹配、光滑贴合和八参数解析梯度，完成冻结资格与原数组独立审核。仓内也存在实际可运行的 renewal/输运、BP、T4 与有限 HIA 运算实现。**

现有证据也给出两个必须解决的问题：解析神经算子尚未在任务质量或同质量训练成本上普遍胜过匹配单元/Transformer；直接权重编辑 V3 虽完成全部训练可行门，但所有九个正例的留出 CE 都恶化。可行性、表示能力、优化成功、泛化和系统采用是不同结论，需要逐项建立连接。

本轮持续提交推导、源码、冻结协议、结果和失败证据。新增结构化风险保持编码器完成135门与867条独立复核；极端log反解完成1755门与6485条独立复核。有限多层传播、直接终端平方损失、CE凸块、稳定内部坐标、相变和状态闭合均有明确推导与独立数学审阅；三层有限编辑四类案例完成1706项原门及13113项独立复核。终端平方损失进一步完成886原门与12866独立复核，one-hot例改善0.12143%，其固定可达空间的最大改善仅0.12682%。活动预算、负漂移长期率和联合风险/活动再校准也已有解析条件。HAR 三个原始 Colab T4 作业已完整回收并复核；新增平稳 QVI 的5,672项原数组检查全部通过。固定网格隐式伴随的科学门8/8通过；额外8个跨浮点算术FD一致性失败已通过235项分阶段只读诊断定位主要来源，原失败保留。负反馈精化补齐N512后达到约二阶，并通过896节点原数组残差复核。真实任务尚未建立普遍优势，直接编辑也未证明比BP更快且保持泛化。

本地环境曾恢复，随后又发生executor替换。最新三层实验中断前已推送完整归档，后续逐282份原文件哈希恢复一致，228份NPZ未重跑，见[原件恢复记录](stationary_reset_qvi/multilayer_edit_v1/ORIGINAL_RECOVERY_20261219.json)。更早的/tmp研究工作树及V3/原耦合NPZ仍不存在，不能把新复现称为那些原数组的恢复。原始归档、当时的执行观察和后来新执行分开记录，见[恢复观察](LOCAL_RECOVERY_OBSERVATION_ZH.md)。计算预算、未知远程生命周期和等待时间均不写成实际持续研究时长。

## 2. 从 He–Xiong 模型到神经元，应保留什么结构

He 与 Xiong 的 *Rollover Risk and Credit Risk*（Journal of Finance, 2012, 67(2), 391–430）研究债务流动性、滚动融资损失和内生违约阈值的反馈。股权价值承担滚动融资损益，违约边界由股权价值匹配及光滑贴合条件决定。[作者公开正式论文](https://www.princeton.edu/~wxiong/papers/rollover.pdf)

适合迁移的是扩散状态、吸收边界、首达风险、价值函数和反馈决定的阈值。神经元还需要明确的重置、不应期及再生过程。金融论文中的违约终止机制没有自动提供这些再生动力学。equity 与 default probability 也不是两个可以原样当作力的普通 Black–Scholes call/put。

| 金融结构 | 神经元中的对象 | 必须补充的定义 |
|---|---|---|
| 基本面 V 与违约阈值 V_b | 激活潜力、动态阈值、对数 margin X=log V-b | 输入怎样改变漂移、扩散或边界速度 |
| equity value 与 smooth pasting | 阈值处值/一阶导数连续的恢复读出 | 读出进入漂移还是控制器、符号与稳定范围 |
| first-passage default risk | 指定时间区间的触发概率与通量 | 群体概率流还是单条随机事件轨迹 |
| rollover feedback | 消耗、补给、压力和跨 cell 耦合 | 有界速度、因果延迟与适定性 |
| default 后终止 | spike 后 reset 与 refractory queue | reset gap、质量守恒、再生核、完整 warm state |

“恢复力/恐慌力”可以作为解释，但正值通道输出本身不证明稳定性。边界若可学习，必须明确其控制律或停止问题；任意 sigmoid 输出不能直接称为金融原模型重新求出的最优自由边界。


### 2.0 已有完整金融核及实际训练接线

固定主线R11 FullHX已有原论文式8/9债价和首达量、式12内生边界及A5/A7股权表达式，输出boundary/equity/F/G/debt及九参数加状态的5×10 Jacobian。[完整源码与原记录补核](FINANCIAL_KERNEL_SUPPLEMENT_ZH.md)列出身份和调用链。后文二次Call是另一原型，不能据此概括整个仓库。

近边界实际采用十阶Taylor和C²混合，部分可去奇点使用固定8点求积差商；完整方程实现不等同每点直接评价精确A7。mixed32内部使用FP64。default区F/G常数延拓仍非C¹，状态拼接的C²不自动扩展到全部参数分支。

本轮核对原归档35成员，并由192条保存的五输出与5×10 Jacobian重新计算原误差及通过判定，记录全部一致；没有重跑金融算子或80位参考。箱内32个开发点的结果：

| 模式 | 箱内通过 | 最大值误差 | 最大Jacobian误差 |
|---|---:|---:|---:|
| 原R11 FP32 | 2/32 | 0.0162873 | 61.8149 |
| 新StableHX FP32候选 | 20/32 | 2.07109e−6 | 5.22242e−4 |
| 原R11 mixed32，内部FP64 | 32/32 | 4.41371e−8 | 6.88322e−8 |
| 新StableHX FP64候选 | 32/32 | 2.48340e−15 | 2.49767e−12 |

误差分母为max(1,abs(reference))，不代表极小尾概率的相对误差。候选接缝FP32仅3/33通过，FP64为33/33；固定开发面板尚不提供全域误差界。

| 实现 | 实际范围 |
|---|---|
| R11 FullHX | 完整金融公式、稳定数值分支及局部一阶AD |
| R12 unified cell | 已有Torch训练接线；普通forward采用prices=False，主要由VB参数化有限CTMC/prior，拟合sigma/liquidity/maturity及emission logits |
| R20 native financial | 原生静态VB及合成再生律，不含完整equity/debt |
| 新平稳reset QVI | 自己定义运行收益、重置成本、不应期及内生边界的神经family |

R12确实调用FullHX并回传参数梯度，但桥接经CPU/NumPy，支持一阶导数。普通训练的prices=False意味着现有记录尚未验证A7/债价双通道的净任务贡献。有限CTMC矩阵指数的exact语义也不代表原连续过程没有空间离散误差。

FINAL_RESULTS与FIT_TIMING已从归档读到。固定树缺少历史replay直接要求的R11 reference.py与EVIDENCE_ARCHIVE.json，须恢复固定输入后才能完整重放；未展开的结果不能误报为丢失。

### 2.1 可精确实现的基本算子

在相对边界坐标中定义

\[
X_t=\log V_t-b(t),\qquad
dX_t=(\mu-\dot b(t))dt+\sigma dW_t,\quad X_0=x>0.
\]

先在一个区间内取相对漂移 \(a=\mu-\dot b\) 为常数。令 \(\tau\) 为首次到达零点的时刻，则

\[
F(t;x,a,\sigma)=\mathbb P(\tau\le t)
=\Phi\!\left(\frac{-x-at}{\sigma\sqrt t}\right)
+e^{-2ax/\sigma^2}\Phi\!\left(\frac{-x+at}{\sigma\sqrt t}\right),
\]

\[
f(t;x,a,\sigma)=\frac{x}{\sigma\sqrt{2\pi t^3}}
\exp\!\left[-\frac{(x+at)^2}{2\sigma^2t}\right].
\]

它们有直接概率意义，在正扩散、正距离、正时间的内部可以解析求导。变速边界需要保留历史或解输运/Volterra 问题；一个区间的公式不能覆盖任意时变反馈。

仓内四通道原型使用恢复读出、平滑风险矩、累计放电数和即时通量。例如

\[
C(x)=\kappa(x_+)^2,
\]

以及 \(z=x/(\sigma\sqrt T)\ge0\) 时

\[
P(z)=2(1-z^2)\Phi(-z)+2z\phi(z),\qquad P'(z)=-4z\Phi(-z).
\]

对 \(z<0\) 将 \(P\) 延拓为 1 后，值和一阶导数在阈值连续。这里的 \(P\) 是选定的平滑风险读出，不等于原金融论文的完整 put 定价解。原始首达概率 \(2\Phi(-z)\) 的零点右导数不为零，直接接常数 1 不会获得相同光滑性。

加入 reset distance \(x_r>0\)、固定不应期 \(r>0\)，在冷启动、常相对系数下有有限和

\[
M(t)=\sum_{k\ge0:kr<t}F(t-kr;x+kx_r,a,\sigma),\qquad
J(t)=\sum_{k\ge0:kr<t}f(t-kr;x+kx_r,a,\sigma).
\]

正不应期令有限区间内的项数有限。求和依赖相同首达机制和再生结构；有历史反馈的完整网络须保留 active density、refractory age queue 及因果消息，只保留 \(b\) 或单一 margin 不足以代表一般 Markov 状态。

### 2.2 BP 为什么可以用，哪里仍有尖点

用 \(b\)、margin、\(C,P,M,J\) 或质量守恒状态的连续读出传层间信息，可以避免把离散 0/1 采样阶跃放在每层计算图中心。群体期望流适合解析导数、自动微分与隐式微分。仓内已有实际参数梯度、暖态和分块对照。

连续值不等于对所有参数处处光滑。reset 源密度在注入位置可以有空间导数跳跃；移动注入点时，该点参数导数也可能不唯一。弱观测和 \(L^1\) 读出可有更好的可微性。正扩散接近零、margin 接近阈值、长时间反馈及有限网格误差都可能造成刚性。单条事件轨迹的事件拓扑变化需要单独处理。

现代 SNN 已有精确事件梯度：2025 年 EventProp 延迟学习支持递归和多脉冲，对权重及延迟求精确梯度。[Nature Communications 正式论文](https://www.nature.com/articles/s41467-025-65394-8) 有效比较应包含这些方法，不能仅以弱 surrogate-step baseline 代表整个 SNN 范式。


### 2.3 与既有连续神经群体理论的关系

[Schwalger、Deger与Gerstner（2017）](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005507)从广义integrate-and-fire单元推导有限规模群体方程，处理不应期、适应与群体波动。[Montbrió、Pazó与Roxin（2015）](https://journals.aps.org/prx/abstract/10.1103/PhysRevX.5.021028)在指定分布条件下给出放电率和平均膜电位的精确宏观闭合。这些连续模型应进入机制对照。

Kryukov（1976）已用移动边界首次通过描述神经元发放，并给出Volterra关系和部分显式变换。出版年份是1976，页面2016年日期为出版社上线时间。[期刊原始记录](https://www.cambridge.org/core/journals/advances-in-applied-probability/article/abs/walds-identity-and-random-walk-models-for-neuron-firing/AF177FA8DAF5A4D03065F085586AA2F1)。首次通过和移动阈值本身已有明确先例。

HCSN的研究贡献应落实到可检验的组合：目标函数决定的内生边界、再生概率流、可训练Call/Risk接口及受保护的权重更新，并与既有群体动力学和现代SNN训练比较。连续输出或双变量状态本身尚不构成新颖性证明。

## 3. 本轮新增的数学与实验

### 3.0 内生自由边界：可完整求解的平稳重置子类

active 状态满足
\[
dX_t=\mu\,dt+\sigma\,dW_t,\quad\sigma>0.
\]
运行收益为 \(a(X_t-c)\)，折现率 \(\rho>0\)。触发支付 \(K>0\)，经历固定不应期 \(r>0\)，期间无收益且不能再次干预，随后重置到固定 \(H\)。允许适应信息的干预策略，不额外允许免费永久退出。

令 \(q=e^{-\rho r}\)、\(\mathcal MU=-K+qU(H)\)，最优值满足
\[
\max\{\tfrac12\sigma^2U''+\mu U'-\rho U+a(x-c),\ \mathcal MU-U\}=0.
\]
定义
\[
\lambda=\frac{\mu+\sqrt{\mu^2+2\sigma^2\rho}}{\sigma^2},\quad
\chi=1+\lambda[(1-q)(H-c+\mu/\rho)+\rho K/a].
\]
在正 reset-gap 区域 \(\chi>q\)，
\[
y+qe^{-y}=\chi,\qquad
\boxed{y=\chi+W_0(-qe^{-\chi}),\quad b=H-y/\lambda.}
\]
边界由目标函数决定。对 \(x>b\)，
\[
U(x)=a[(x-c)/\rho+\mu/\rho^2]+\frac{a}{\rho\lambda}e^{-\lambda(x-b)};
\]
对 \(x\le b\)，\(U(x)=U(b)\)，满足
\[
U(b)=-K+qU(H),\qquad U'(b)=0.
\]
广义Itô验证中，光滑贴合消除边界局部时间项；正不应期避免有限时间无限重置。完整假设与两个regime见[平稳QVI推导](STATIONARY_RESET_QVI_THEORY_ZH.md)。

在 \(\chi\le q\) 时，每次不应期结束后立即再次干预，
\[
b_{\rm cycle}=c-\mu/\rho-1/\lambda-\rho K/[a(1-q)]\ge H,\quad U(H)=-K/(1-q).
\]
当前已资格接口只实现正gap。两支边界在接口处为 \(C^1\)，一般不是 \(C^2\)。进一步[拼接推导与接口规格](TWO_REGIME_SEAM_INTERFACE_ZH.md)给出稳定根括区，并证明原始U/Call/Risk可一阶连续拼接；精确事件计数的参数梯度仍有折点。新两分支接口尚未完成数值资格，log通道仍限主动域。 同时已有跨两支、全状态及交界处的成本导数恒等式 b_K=−ρ/(aD)、U_K=−N_ρ、C_K=(1−R_ρ)/D；它们只使用连续事件值，不要求event Jacobian在折点存在。[独立推导](TWO_REGIME_COST_SENSITIVITY_ZH.md)。

光滑贴合也有训练代价：近阈值F(z)=z²/2+O(z³)、1−P(z)=z²/2+O(z³)，因此原始Call/Risk的状态梯度趋于零；在立即干预区，C=0、P=1，二者局部梯度为零。边界b和完整价值U仍含可训练参数敏感度，但不能仅凭通道C¹就宣称避免了梯度消失。主动域log坐标改善数值范围，同时需要明确其无法直接延拓至C=0、P=1的边界。

价值剩余与平滑风险双通道为
\[
C(s)=\frac a\rho[s+(e^{-\lambda s}-1)/\lambda],\quad
P_s(s)=(1+\lambda s)e^{-\lambda s},\quad s=x-b\ge0.
\]
在 \(s<0\) 分别延拓为0和1后均为 \(C^1\)。精确折现首达量和事件计数则为
\[
R_\rho(s)=e^{-\lambda s},\qquad N_\rho(s)=\frac{e^{-\lambda s}}{1-qe^{-y}}.
\]
它们接立即触发分支时仍有阈值尖点，因此平滑风险与精确事件量在API中分开。

模型给出价值和脉冲成本的精确关系：
\[
\boxed{\partial_K U(x)=-N_\rho(x),\qquad
\partial_K b=-\rho/[a(1-qe^{-y})].}
\]
成本对最优价值的影响由折现事件次数控制。通道反馈进入drift或boundary之后，整体稳定性仍需分析。

八个物理参数的Jacobian通过隐式标量方程解析计算，避免对求根迭代轨迹求导。冻结5个正例、6个数值域拒绝、1个精确事件API拒绝均通过；80组两步参数差分、15次独立积分通过。原科学阶段含总结写出约0.32437秒，这不是网络训练时间。

[独立审核](stationary_reset_qvi/independent_review_v1/QVI_INDEPENDENT_REVIEW_ZH.md)完成5,672/5,672检查、读取120个NPZ。最大参数差分误差 \(1.7481\times10^{-7}\)，对应原门的最大误差占比0.001784；最大保存积分差 \(7.77\times10^{-16}\)。140个原科学门中135项能从保存数组重构，另5项Brent对照只有摘要，未补跑冒充原根值。

这是固定系数、固定reset水平的平稳最优控制解，为可训练解析算子提供基础；任意输入驱动时变网络的全局最优性还需新推导。


### 3.0.1 双通道解析反解与对数输出稳定性

将 a/ρ 固定为1，令 z=sλ、F(z)=z+exp(−z)−1，则 C=F(z)/λ、P=(1+z)exp(−z)。固定λ时，两个输出只沿一条曲线变化，不能任意独立指定C和P。允许(s,λ)共同变化时，Jacobian行列式为 −z exp(−z)C<0；主动区存在全局解析反解：
\[
z=-1-W_{-1}(-P/e),\qquad
\lambda=F(z)/C,\qquad s=z/\lambda.
\]
这里使用Lambert W的−1分支。物理QVI参数还必须满足原控制问题条件；有限样本的独立可逆性也不自动满足共享encoder的矩阵可达条件。

冻结资格覆盖21个内部工作点、84组前向FD、84组逆向FD、21组物理实现、9个域拒绝及可达/不可达共享更新对照，270项原门全部通过。[独立原数组复核](stationary_reset_qvi/dual_chart_v1/independent_review_v1/QVI_DUAL_CHART_INDEPENDENT_RAW_REVIEW.json)完成782/782检查，不导入原算子、不再调用Lambert W或求根。48个原文件哈希不变。

raw反解仍可能病态。实际最大逆Jacobian差分绝对差约0.06484，但按事先相对误差门通过；不能把它写成各坐标绝对误差都很小。应在目标坐标与真实路径中控制这种条件数。

令 ξ=log C、η=logit P，u=log s、v=logλ。定义
\[
\alpha=\frac{z(1-e^{-z})}{F(z)}\in(1,2),\quad
\beta=\alpha-1\in(0,1),\quad
\omega=\frac{(1+z)[1-(1+z)e^{-z}]}{z^2}\in(0,1).
\]
新证明得到
\[
D_{(\xi,\eta)}(u,v)=
\begin{pmatrix}1&\beta\omega\\-1&-\alpha\omega\end{pmatrix},
\qquad \|D\mathcal I\|_{1,2,\infty}\le3.
\]
整个有限对数输出域为R²，故逆映射全局3-Lipschitz；多cell/多样本按Frobenius范数合并不增加cell数因子。对可实现编辑R及固定几何K=S†，有
\[
\|R K L\|_F\le3\|\Delta\Xi\|_F\|K L\|_2.
\]
它给出带保护子空间与输入二阶矩因子的充分扰动预算，不能自动证明未知任务损失改善。[完整证明](stationary_reset_qvi/dual_chart_v1/LOG_OUTPUT_INVERSE_STABILITY_ZH.md)

这改变的是内部目标坐标。已舍入为0/1的原始概率信息不会恢复，阈值本身对应无限log坐标。稳定log-domain版本已按自己的冻结协议完成资格；前述270/782项仍只属于raw双通道版本，新结果见下一节。

![内生边界、价值匹配与两类风险读出](figures/HCSN_Stationary_QVI_Operators.png)

图从已资格的正漂移参数直接计算解析曲线，不新增边界求解、训练或任务比较。平滑风险与精确事件transform在阈值附近的区别在图中明确可见。

### 3.0.2 极端区间数值资格与内部坐标

稳定log实现先推送冻结提交718dd5ad，再执行一次固定协议：ξ与η各取−1000、−40、−4、0、4、40、1000，共49点；1755条原门全部通过。包括正逆各196组向量中心差分、1176个无序点对的三范数比较、3个级数切换点和7件拒绝控制。7个唯一风险值使用600位工作精度W−1参考；52个直接前向参考绑定实际binary64输入。600位是工作精度，不等于每个输出都具有600位正确数字。

η=−1000与1000时，原P在binary64已经分别成为0与1，而内部log目标仍能返回有限坐标。实际返回(u,v)需要通过forward回放和u+v一致性门；(ξ,η)=(10¹⁶,0)的坐标相消被明确拒绝。随后只读独立审核6485条记录全部通过，原1755条门均从保存证据重建，159件原文件前后hash不变；未重新调用W或求根。网格反解坐标最大绝对误差1.137×10⁻¹³，实际返回坐标回放误差最大5.366×10⁻¹¹，两种指标分别保留。[独立原数组审核](stationary_reset_qvi/log_chart_v1/independent_raw_review_v1/LOG_CHART_RAW_AUDIT_ZH.md)。所有输入、输出和异常均保存。原程序含摘要0.530605秒，控制器0.770290秒，不能据此宣称训练加速。[冻结协议及原结果](stationary_reset_qvi/log_chart_v1/)

另一项纯数学改进是内部直接使用q=log(sλ)，在需要概率含义时再解码P。映射(u,v)→(ξ,q)与其逆都显式，不需要反复Lambert求解；两个方向的欧氏Lipschitz常数均不超过(3+√5)/2。外部概率目标转换成q仍需反解；新消息接口尚未单独实施数值资格。另由|dP/dq|=z²e^(−z)≤4/e²，可全域控制q误差导致的概率绝对误差，不能据此控制相对尾概率或逆误差。该结论也明确了logit逆稳定不等于logit前向梯度全局有界。[内部坐标推导](CONDITIONED_INTERNAL_COORDINATES_ZH.md)

### 3.0.3 相变与BP：可精确分析的边界反馈例子

对一个独立设计的标量外层controller，取b=β+gP(V−b)、a=gλ。a<e时固定点映射是全局压缩；a=e时仍唯一，但在无量纲输入v=3、margin z=1处具有立方根逆响应，静态均衡梯度不再有限。a>e时两个折叠点为−W₀(−1/a)与−W₋₁(−1/a)，存在三主动固定点的输入区间。

对应连续ODE τ_b bdot=β+gP(V−b)−b有唯一初值解，两个外侧均衡稳定，中间均衡不稳定。多个长期均衡与初值问题不唯一是不同问题；有限时间流的参数敏感度也不能与折叠处的静态反解混同。固定输入的一维自治ODE没有非恒定周期轨道，多稳态本身未产生重复放电；持续spiking仍需要reset/renewal或其他明确定义的动态机制。

因此连续通道确实可以产生阈值、临界与多稳态行为，但不能同时无条件要求静态反解单值、光滑且梯度统一有界。选择a/e≤1−ε提供明确梯度余量；需要多稳态时必须保存动态分支状态。这个controller并未冒称前述QVI的最优边界，二者组合还需状态一致性。[完整相变推导](SCALAR_BOUNDARY_FEEDBACK_BIFURCATION_ZH.md)

![连续风险反馈的临界点与多稳态边界](figures/HCSN_Boundary_Feedback.png)

图为所列标量controller的解析均衡曲线，没有模拟时间轨迹或新增训练。

### 3.0.4 表示能力与状态闭合

log-Call激活φ(q)=logF(expq)连续、非多项式，导数两端极限分别为2与1。允许可学习偏置、宽度及线性读出时，已有Leshno等1993通用逼近定理可应用于这一HCSN子类。这个定理应用证明表示可能性，没有提供优于Transformer的宽度、样本或训练复杂度结论。

完整群体动力学也不能由两个通道均值自动闭合。已构造严格反例：在同一吸收Brownian过程下，相同边界和平均margin可产生不同累计触发概率；还可构造两条光滑初始密度，其Call与SmoothRisk均值完全相同，未来首次通过概率却不同。层间可用边界通信，群体内部仍需实际密度、age queue或有依据的降维状态。[表示与闭合证明](REPRESENTATION_AND_STATE_CLOSURE_ZH.md)

### 3.0.5 活动预算、长期率与联合再校准

固定其余物理参数、仅改变K时，正gap模型的N_ρ=e^(−λ(x−b))/(1−q_r e^(−y))严格递减，U_K=−N_ρ。初值x≥H，记A=e^(−λ(x−H))，给定预算n可直接反解

\[
y_*=\log(q_r+A/n),\qquad
K_*=\frac a\rho\left[
\frac{y_*+q_re^{-y_*}-1}{\lambda}
-(1-q_r)(H-c+\mu/\rho)\right].
\]

需要0<n<A/(1−q_r)及K_*>0。固定策略集的价值关于K凸，匹配预算的最优策略达到预算问题及对偶的共同最优值。群体替换E[A]要求共同动力学及固定初始分布；已有不可移除成本K₀时，总成本须K≥K₀。[完整直接校准与可积性条件](DIRECT_ACTIVITY_CALIBRATION_ZH.md)

正gap模型仅在μ<0时有正长期率ν=1/[r+(H−b)/(−μ)]。指定ν可先设y_*=λ(−μ)(ν^(−1)−r)，再用同一K公式与正成本门。μ=0时无限次触发但长期率零，μ>0时最终逃逸、总事件有限。立即循环从H则有1/r。时间齐次折现价值与持续spiking不能混用。完全解析例ρ=a=σ=λ=1、μ=−1/2、r=ln2、H=1/2、c=0、K=1/(2e)，给出b=−1/2、N_ρ(H)=2/(2e−1)、ν=1/(2+ln2)，两种反解都恢复原K。[独立数学复核](DIRECT_ACTIVITY_CALIBRATION_REVIEW_ZH.md)

另已构造同步重设μ(λ)与K(λ)的定参模型家族：在严格可行区间内，可保持SmoothRisk、指定ρ的首次通过变换和折现事件计数，同时改变Call。若还固定同一个严格正长期率，λ及Call被锁定。指定风险、活动和Call目标的必要可行条件已推出；此为不同定参实例的离线再校准，不是任意输入相关参数组成同一时变最优过程的证明。[联合再校准及独立审阅](JOINT_RISK_ACTIVITY_RECALIBRATION_ZH.md)

### 3.0.6 输入驱动时的持续活动保证与通道作用

对已有适定的因果margin过程 dS=m_tdt+σ_tdW，若主动期始终−M≤m_t≤−δ<0、噪声有界、reset gap和不应期均处在严格正的有界区间，并明确有限初始事件停止时刻，则无需周期独立或平稳假设，也能证明

\[
\frac1{r_{\max}+\ell_{\max}/\delta}
\le\liminf_{t\to\infty}N(t)/t
\le\limsup_{t\to\infty}N(t)/t
\le\frac1{r_{\min}+\ell_{\min}/M}.
\]

证明先建立条件首达均值、指数尾部和统一二阶矩，再用事件时刻过滤的martingale差与计数反演。一般不能将两侧极限替换为一个固定发放率；它也不单独证明任意耦合模型适定。[完整推导及初始化条件](CONTINUOUS_FLOW_ACTIVITY_BOUNDS_ZH.md)。

一个具体双通道设计为m=−δ−(M−δ)sigmoid(I+w_P P−w_C C)，w_C,w_P≥0。独立增加Call减缓向阈值运动，增加Risk加速向阈值运动，同时保持上述漂移界。实际绝对状态需dX=(ḃ+m)dt+σdW，否则移动边界会改变margin漂移。局部C/P在此作为解析特征，不能继续冒称新自适应过程的精确价值或首达概率；其非负局部漂移斜率也不提供耗散流保证。[因果动力学设计及独立审阅](DUAL_CHANNEL_CAUSAL_MARGIN_DESIGN_ZH.md)。目前这是明确条件下的理论与接口设计，尚无该动态family的数值或任务成绩。

### 3.1 连续 reset 源：从半阶端点误差到二阶重建

考虑 Gaussian 源积分

\[
S[J,c](y)=\int_0^L J(s)q_\sigma(L-s,y-c(s)-\mu(L-s))\,ds.
\]

当 \(c\) 为有界速度 Lipschitz 路径，已经证明源强度和中心位置的稳定性：

\[
\|S[J,c]-S[\widetilde J,\widetilde c]\|_\infty
\le B_0\|J-\widetilde J\|_\infty+
B_1\|\widetilde J\|_\infty\|c-\widetilde c\|_\infty.
\]

另有全空间 \(L^1\) 对应界。若 \(J,c\in C^2\)，分段线性重建使两项误差为 \(O(h^2)\)，密度值的结论包括 reset cusp 本身，不要求该点空间导数存在。源积分使用 \(\tau=u^2\) 去除显式平方根奇性；当前实现仍有数值求积。

[理论与常数](THEORY_ZH.md)、[实现](reset_source.py) 和原始结果已经推送。唯一完成的有效资格版本通过 5 组检查：两个非仿射源的末级误差阶约 1.915、2.015；旧 reset rectangle 在对应点约为半阶，新重建误差约 \(2.36\times10^{-6}\)、\(9.75\times10^{-7}\)。弱观测解析导数与中心差分最大差约 \(6.55\times10^{-11}\)。负密度和质量残差均保留，没有先 clipping 再宣称高精度。

这推进的是给定源或带受控源误差的重建。它没有单独证明反馈求解产生的 \(J,c\) 已有二阶精度；下一节分别处理误差传递。

### 3.2 概率约束修正：知道修正了多少

对带少量负值的近似密度 \(q\)，令 \(a=\int q_+\)、\(n=\int q_-\)，目标质量为 \(m\)，采用

\[
\Pi_m(q)=m q_+/a.
\]

若真实 \(p\ge0\)、\(\int p=m\)，记 \(E=\|q-p\|_1\)，有

\[
\|\Pi_m(q)-p\|_1\le E-n+|m-a|
\le E+\left|\int q-m\right|\le2E.
\]

修正本身的 \(L^1\) 大小恰为 \(n+|m-a|\)。原总质量已经正确时不增加该误差；质量不正确时可能变差。保存数组的一组实测由 \(1.288\times10^{-6}\) 变成 \(1.381\times10^{-6}\)，另一组略改善。质量依赖参数时，JVP 必须包含质量导数；positive part 的一般 \(L^1\) Frechet 可微性不能无条件假定。

[完整推导](PROBABILITY_RECONSTRUCTION_ZH.md) 和 [实现](probability_projection.py) 已发布。八个网格及零点控制通过，离散质量残差不超过约 \(1.11\times10^{-16}\)，JVP 与中心差分最大差约 \(1.81\times10^{-9}\)。连续全空间归一化还需要尾部与求积控制，有限数组检查不自动提供它。

### 3.3 自洽边界反馈：残差稳定性和二阶条件

联合未知量为通量 \(J\) 与边界速度 \(w\)，边界由积分得到。在指数加权 sup 范数下，新证明给出

\[
E_J\le\eta_J+A_\lambda E_J+B_\lambda E_w,\qquad
E_w\le\eta_w+(L_b/\lambda)E_w+L_JE_J.
\]

若 \(A_\lambda<1\) 且
\(1-L_b/\lambda-L_JB_\lambda/(1-A_\lambda)>0\)，可显式把方程残差变为解误差，再接 reset-source 稳定界。对 \(J,w\in C^2\) 的子类，分段线性联合配置、精确积分边界及足够小网格得到二阶误差。一般 Lipschitz 反馈只给适定性，不自动给所需的 \(C^2\) 正则性。[完整证明](COUPLED_RENEWAL_STABILITY_ZH.md)

本轮 2 cases × 4 grids 的真实结果为一例通过、一例未通过。负反馈末两级的通量/密度经验阶为 1.620/1.449，低于冻结门 1.7；边界为 1.956。原数组把通量峰误差分解为精确节点插值误差与数值节点误差，主项在首次 reset 之前。这支持启动高曲率未解析充分的解释；不撤销原 false，也不代替更细网格的新结果。[执行观察](EXECUTION_OBSERVATIONS_OFFLINE_ZH.md)


后续跨主机运行逐字复现N128的八个历史标量并完成N256；N256通量误差0.00128653、密度误差 \(3.20272\times10^{-7}\)。原600秒任务在N512完成前超时，无最终summary。同一已声明环境中的新只读进程显示OpenBLAS为32线程，作业配额只有一个CPU；这是新观察，不能追溯声称测到了已结束进程。[原运行及超时证据](coupled_remote_results/run_v2_git/)

独立本地环境补全唯一N512：256→512通量、边界、密度阶分别为1.999558、1.968138、2.003370，均通过原1.7门。N512通量/边界/密度误差分别约3.2173e−4、7.7185e−9、7.9881e−8；质量缺口−2.7361e−8保留。读取128/256/512原数组的896节点均通过2e−11残差门，最大4.1456e−13；13+14个false solver flags原样保留并逐项核残差。[完整精化及复核](coupled_local_results/N512_COMPLETION_REVIEW_ZH.md)

新N512含写出约17.0602秒，控制器跨度18.3198秒；原600秒超时成本保留。N128/256来自Python3.14.4/SciPy1.16.3，N512来自Python3.12.16/SciPy1.17.0，合并阶明确属于混合环境。旧未知远程请求已获未来不再启动的官方fence，但历史执行及成本仍unknown；这不改变原V1失败或旧timeout。

### 3.4 隐式BP：有限网格实现与统一逆界

固定网格联合残差 \(F_h(z,\theta)=0\) 满足
\[
D_zF_h\,z_\theta=-D_\theta F_h,\quad
(D_zF_h)^\top\psi=\ell_z^\top,\quad
\nabla_\theta\ell=\ell_\theta-\psi^\top D_\theta F_h.
\]
实现包含精确积分边界的hat-basis导数、历史核Jacobian、初始速度和制造forcing的参数导数。当前固定delay、diffusion、drift、reset gap和cuts，验证offset与两个feedback gains。

唯一资格覆盖4工作点×N16/N32，包含非零offset以避免制造解中gain梯度消失的盲区。108条base/perturbed/parent轨道、48组loss FD完成，科学门8/8通过，最大loss FD绝对误差约 \(5.30\times10^{-9}\)。[实际结果](ADJOINT_RESULTS_ZH.md)

独立审核10,378/10,386项通过，8项失败是数学等价但累计顺序不同的state FD数组在额外严格容差下不一致，差值约 \(3.4\times10^{-8}\) 至 \(2.17\times10^{-7}\)；原冻结科学JVP门仍通过。后续[分阶段只读诊断](adjoint_arithmetic_diagnostic_v1/ADJOINT_FD_DIAGNOSIS_ZH.md)完成235/235检查，112次保存状态残差评估、0 primal/linear solve。原独立路径与同环境producer的扰动残差只差约3.1e−13，除以2e−6后放大至2.17e−7；只共享边界积分求值时最大FD差降至3.33e−10，八组通过原严格identity门，只共享求积规则没有改善。原293文件未改，原8项失败仍在；这是当前算术差异的定位，不能据此宣称真导数误差更小。

本轮证明：在网格无关的闭凸候选状态盒内，固定正gap/扩散/不应期、统一controller导数界和正权Gauss规则下，可选足够大时间权重 \(\omega\)、足够小网格 \(h\)，使
\[
\|D\mathcal T_h\|_{\omega,\kappa}\le3/4,\qquad
\|(D_zF_h)^{-1}\|_{\omega,\kappa}\le4.
\]
这里使用指数时间权重与通道缩放；普通未缩放sup范数界为 \(4e^{\omega T}/\kappa\)，可能很保守。证明直接控制实际离散正权和，保留插值因子和reset出生时刻，未假定 \(C^0\) 全空间上不成立的求积算子范数收敛。[统一逆界](COUPLED_UNIFORM_INVERSE_REVIEW_ZH.md)

它落实了[梯度误差定理](COUPLED_IMPLICIT_ADJOINT_ZH.md)的统一逆界前提。网格根存在、留在共同状态盒、连续解与真实参数切向的正则性和一致性仍是独立条件。

## 4. 直接编辑权重：已经走到哪里

### 4.1 V1→V2→V3 的实际变化

V1 的执行阻断是 NumPy bool 不能 JSON 序列化：正例在一次已接受更新后落盘失败。最小修复后，原 V1 失败目录按原字节归档；V2 保持原科学协议，15 个案例中 14 个通过，一个 overcomplete 正例在 6 次更新后停滞。

V2 并非不存在其他下降方向。它坚持固定 raw 输出射线，一个 \(\kappa\) 离物理上界仅约 \(7.05\times10^{-8}\)，latent Jacobian 条件数约 \(1.71\times10^8\)。只读训练态诊断找到了其他可改善全部真实类别 margin 的物理方向。

V3 改为按解析 Jacobian 选择盒内方向，构造真实物理目标，再求 encoder 权重更新。它使用每样本 LP 与固定回溯，没有教师隐藏状态或反向传播计算图，但仍计算解析导数、优化和多次前向验收。

设输入为 \(X\)，保护输入基为 \(Q\)，\(P=I-QQ^T\)、\(S=PX\)、目标 latent 增量为 \(\Delta Z\)。可实现条件为

\[
\Delta Z=\Delta ZS^\dagger S.
\]

满足时的最小 Frobenius 范数编辑是

\[
\Delta A=\Delta ZS^\dagger,\qquad
\Delta AX=\Delta Z,\quad\Delta AQ=0.
\]

实际修改 encoder \(A\)，固定读出不变；保护范围为 \(\operatorname{span}(Q)\)。重复输入且冲突标签、位于保护空间又要求改变输出等负控应被拒绝。条件证明和全部冻结实现见 [V3 理论](../hcsn_continuation_20261218/inverse_target_learning/physical_target_v3/THEORY_ZH.md)。

### 4.2 训练门已过，泛化问题更清楚了

离线前保全的执行观察记录：V3的9个正例均完成8次接受更新，6个负控均拒绝，总计15/15；当时独立原数组审核36,325项通过。V3原NPZ后来随临时工作树缺失，当前不能重新读取，证据层级保持为已保全的执行观察。但 **9 个正例留出 CE 全部恶化**。原停滞案例的训练 CE 从 3.40456 降至 0.112055，留出 CE 却从初始 3.48834 升至 9.72714。该面板仅 12 个训练输入、输入维度 32，任意批次插值没有提供学习分布规律所需的约束。

完整墙钟约为 V2 的 1/9.33，主要来自避免重复压缩历史数组；扣除记录 I/O 后的内部时间由约 3.155 秒升至 3.988 秒。不能据此写成“对 BP 的训练加速”。

训练态诊断显示 V3 总 \(\|\Delta A\|_F\) 是 V2 的 2.23–4.38 倍。最坏单坐标 slack 变好，但更多坐标同时接近边界。条件于训练数据 \(D\)，以新输入的条件原始二阶矩 \(M_D=\mathbb E[xx^T\mid D]\)，有

\[
\mathbb E[\|\Delta Ax\|_2^2\mid D]
=\operatorname{tr}(\Delta A M_D\Delta A^T).
\]

从此恒等式可建立 raw/logit/CE 扰动预算，再把样本间目标耦合。后续经独立复核的精确 latent SOCP 直接约束真实有限步权重的累计范数，并同时保持保护和半 slack；真实 margin/CE 仍须回溯。这是稳定预算与算法方向，尚无新的泛化成功实验。

### 4.3 精确latent SOCP：保护、可达性和累计预算

新方案将latent增量 \(R\) 与共同分类margin增量 \(\gamma\) 放进一个二阶锥问题，同时要求 \(R=RS^\dagger S\)、保护空间不变、有限sigmoid步后的半slack域，以及真实权重相对固定 \(A_{\rm ref}\) 的累计预算
\[
\|(A-A_{\rm ref}+RS^\dagger)L\|_F\le\rho_A.
\]
这是累计预算。接受时重新计算全部真实类别margin、每样本CE、平均Armijo和保护残差。[理论与冻结实现](../hcsn_continuation_20261218/inverse_target_learning/exact_latent_socp/README.md)

原V1缺cffi，在求解前失败，0 solver、0 case，原包已保全。补充固定cffi/pycparser的环境V2后，数学源码和12案例未变。已读回12份原summary显示6正例接受、4严格不可行、2域拒绝，共10次solver；但driver在最后一个含大写Q的审查分片文件名处抛异常，无总summary，进程exit1保留。[原摘要与执行观察](EXACT_LATENT_SOCP_ENV2_PARTIAL_FINDINGS_ZH.md)

HCSN小例原摘要报告 \(\gamma=0.0988991\)、真实最小margin增量0.0982491、平均CE下降0.0874193、累计范数约0.25、最小半slack比0.912804。一个标量端点比值为0.49999999999939093，按冻结 \(10^{-12}\) 容差接受，不能说浮点恰好不小于0.5。随后独立原数组审核完成1,096/1,096检查，172份原读取文件哈希不变，0新solver。6/4/2结果、真实候选约束与KKT/不可行分离均从原数组复核。[完整结果](EXACT_LATENT_SOCP_ENV2_RESULTS_ZH.md)与65份原NPZ归档已经发布。原driver exit1及缺失的最终分片/账目保持原状态。独立后续runner只将审查分片名转为小写，完成27项静态和真实序列化检查，不重跑10次求解，也不把新恢复行冒充原缺失分片。

小面板只能验证限定约束下局部更新是否正确构造。未知新任务的损失改善、多层credit assignment和相对BP总成本仍需新证据。

### 4.4 与最新 editing / weight-space programming 的关系

近期研究支持局部修复、保护子空间和小模块权重生成，但没有普遍消除表示学习成本。

- [ICLR 2026, Fine-tuning Done Right in Model Editing](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html) 重新审视强微调基线；编辑比较仍应保留合理调优的 FT。
- [IJCAI 2026, BetaEdit](https://ijcai.org/proceedings/2026/508) 分析近似零空间的知识泄漏与历史感知约束，关联有限子空间保护不能外推全分布保持的问题。
- [ICML 2026, The Labyrinth and the Thread](https://proceedings.mlr.press/v306/wang26ki.html) 在所分析编辑目标中建立一次与连续编辑的等价性，强调累计约束和冲突处理；并非任意多层非线性训练的等价定理。
- [Program-as-Weights 作者研究页](https://programasweights.com/research/) 描述训练编译器生成 LoRA/prefix 等程序；生成时不反传不等于编译器和解释器不用训练。
- [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) 是 2026-11-02 的作者博客早期结果，可作研究线索，不能当成全模态预训练优于 BP 的同行评议证据。

截至2026-12-19的进一步原始来源检索还核实两项未正式发表线索：[11月6日WSP范围研究](https://arxiv.org/abs/2611.09382)报告16条编辑轨迹中6条保留原权重，说明局部收益与可靠选择并存；[12月14日标准库研究](https://arxiv.org/abs/2612.22773)提出静态代数工具原语并在WeightBench检验。两者均按预印本身份记录，不用作全模态预训练普遍替代BP的已发表结论。对Hepta的直接启发是提供有输入域、残差、保护与成本记录的算子接口，而不是仅给agent任意改权重权限。

优先落地方向是已训练模块的低秩修复、固定表示的读出精确解、可观测物理参数辨识及累计扰动受控的局部 encoder 编辑。多层 credit assignment、分布泛化和包含所有成本的 BP 比较仍需新独立实验。

### 4.5 固定风险的编码器直接解与有限多层传播

本轮新增canonical编码器q=BX、v=DX、ξ=h(q)−v、η=k(q)。固定B并令D←D−R，在全部定义域输入上严格有Δη=0、Δξ=RX。对输入保护RQ=0、S=(I−QQᵀ)X，受保护ridge子问题有直接矩阵解；γ=0实际实现使用有明确截断阈值的SVD。

冻结后唯一执行135条门全部通过；使用80位独立直接公式的原数组审核867条记录全部通过。7个固定案例包含2个精确拟合成功、2个ridge及3个冲突，42条方向FD最大原误差约1.453×10⁻¹⁰。另一个截断负控保留了“算法未拟合但原问题可达”的见证。不是把fit=false统一解释成数学不可行。[源码、结果与独立审核](stationary_reset_qvi/dual_chart_v1/ENCODER_RESULTS_ZH.md)

多层扩展需要额外条件。编辑第k层，令G_k=I、G_j=−D_j,C G_(j−1)。若所有下游B_j,C G_(j−1)R=0，则完整有限编辑满足Δη_j=0、Δξ_j=G_jRX。保护旧log-linear head可再加H_old,C G_LR=0。guard满列秩时只允许零编辑；非零零空间并非普遍存在。[有限多层定理](stationary_reset_qvi/dual_chart_v1/MULTILAYER_RISK_PRESERVING_EDIT_ZH.md)

已按冻结提交9f6b39f实现三层固定网络，唯一原运行1706/1706门通过：4次正ridge、12次基线与60次路径前向。共同保护例的非零Call变化传至末层，保存面板风险及旧logits不变；省去head约束后旧logits最大变化0.375；满秩guard仅有零编辑；违反guard的下游风险logit漂移达0.295756。独立原数组复核13113/13113通过，全部1706原门重建，283份原输入身份不变。[独立审核](stationary_reset_qvi/multilayer_edit_v1/independent_raw_review_v1/MULTILAYER_RAW_AUDIT_ZH.md)保存80位全链参考和完整检查。[原结果与范围](stationary_reset_qvi/multilayer_edit_v1/MULTILAYER_RESULTS_ZH.md)。原runner含总结0.428925秒、controller0.616857秒，属于小型算术资格，不是训练速度比较。

风险保持的物理含义也已细化：固定z=sλ会固定SmoothRisk及指定ρ下的折现首次命中变换e^(−z)，但一般不固定重复事件计数。给出一族正gap QVI嵌入后可严格证明，在同一z下改变λ会改变renewal count。[物理嵌入与反例](stationary_reset_qvi/dual_chart_v1/PHYSICAL_CHART_EMBEDDING_LIMITS_ZH.md)

### 4.6 直接终端目标：可闭式求解的训练块

在多层guard条件下，固定新任务log-linear head的有限logits变化精确为MRX。用左右保护子空间基写R=UZVᵀ，令A=MU、S=VᵀX、Y为终端目标与原logits差，则终端平方损失成为

\[
\min_Z\|AZS-Y\|_F^2+\gamma\|Z\|_F^2.
\]

双侧SVD给出其唯一正则解，不再要求先知道中间神经元的目标；零正则时可达性由AA†YS†S=Y精确刻画。交叉熵对同一Z是凸的，γ>0时有唯一有限解和显式Hessian上界，可采用Newton等方法；它仍需要数值凸优化，并非无导数或任意任务一步求解。[终端目标定理与独立审阅](END_TO_END_GUARDED_READOUT_ZH.md)

同时已证明：若整个固定架构中每个神经元的风险始终在全部输入上精确保留，则全部非线性特征h(q)固定，最终输出只能留在初始有限特征空间内。保护约束还会进一步缩小可达集合。因此方法论应明确区分学习新风险/状态特征与快速受保护读出更新；严格风险冻结本身不能解释任意新表征的形成。

终端平方损失已实现并先冻结后唯一执行：7个固定案例、5次拒绝控制、84次真实三层前向，共886项检查通过；独立审核12866项通过，逐项重建全部原门并保存80位全链参考。直接one-hot目标从445.877255降至445.335846，下降约0.12143%；可达构造目标的真实网络损失约1.58e−30；五个阻碍案例保留非零目标残差。对保存one-hot目标的正交投影表明，在同一固定约束下零正则的最大平方损失改善也只有0.12682%，其余残差属于不可达方向。[终端实现、完整结果与投影诊断](terminal_square_v1/TERMINAL_SQUARE_RESULTS_ZH.md)。

该实现推进的是受保护特征子空间内的终端平方损失；固定head的CE凸块和新内部坐标消息API仍为解析推导。不同资格各有独立范围，真实多模态训练质量、泛化及同质量成本仍须使用任务数据评估。

## 5. 与 SNN、Transformer 和全模态 encoder 的比较

HCSN 最有希望的场景是含不规则时间、触发风险、长期活动状态和反馈控制的流式数据。解析首达概率可把风险直接纳入损失，连续群体流可减少二值事件采样的信息损失。代价包括 \(\Phi/\exp\) 运算、密度/队列状态、反馈求解及连续浮点通信对事件稀疏性的影响。

| 维度 | HCSN 的具体机会 | 必须比较的代价 |
|---|---|---|
| 时间语义 | 连续监控、显式时间跨度、首达/不应期 | 非仿射耦合仍需求积/输运 |
| 梯度 | 正扩散内部解析导数，弱观测可微 | reset cusp、近零扩散、网格/反馈梯度 |
| 流式状态 | 固定离散化可不保存全部历史 token | 压缩是否保留任务需要的信息 |
| 事件硬件 | 可从概率流产生事件 | 密集概率计算不自动保持稀疏能耗优势 |
| 内容寻址 | 可与外部记忆/attention 混合 | 边界通信不自动提供内容相关检索 |
| 多模态 | 共享连续状态、风险和动态门控 | 原始模态编码、对齐、解码仍须建立 |

现代 SNN 基线持续推进。[SpikingLM](https://proceedings.mlr.press/v306/liang26ae.html)、[SmoothSpike](https://proceedings.mlr.press/v306/zhou26ax.html) 与 [Plug-and-Play Spiking Operators](https://proceedings.mlr.press/v306/yuan26e.html) 均为 ICML 2026 正式论文，分别研究深层脉冲语言模型、饱和信息损失与非线性算子实现。它们覆盖不同目标；预训练 ANN 转换不能当成从零训练。比较一个弱 LIF 网络也不能外推整个 SNN 范式。

### 5.1 原Colab T4 HAR结果已完整回收

三个原始seed的checkpoint、预测、ridge五个正则候选及日志已逐字归档，未重跑训练替换结果。原冻结准备程序重建的43,466,769字节数据包与原SHA256一致；独立复核6,720项通过。[原结果审核](har_original_results/HAR_ORIGINAL_RESULTS_AUDIT_ZH.md)

| 方法 | 平均test macro-F1 | 平均test CE | 每seed完整方法墙钟 |
|---|---:|---:|---:|
| HCSN | 0.884891 | 0.472580 | 11.2589秒 |
| 参数匹配GELU | 0.893783 | 0.448618 | 5.0176秒 |
| LIF | 0.873960 | 0.518075 | 10.4400秒 |
| 小Transformer | 0.873030 | 0.696199 | 24.7128秒 |
| 冻结HCSN特征+ridge | 0.664799 | 1.421902 | 0.7792秒 |

HCSN耗时约GELU的2.24倍。固定三个训练seeds、对9个测试subjects作配对bootstrap，HCSN-minus-baseline的macro-F1差与95%区间：

| 对照 | 平均差 | 95%配对区间 |
|---|---:|---:|
| GELU | −0.008892 | [−0.021701, 0.001485] |
| LIF | 0.010930 | [−0.000954, 0.024461] |
| Transformer | 0.011861 | [−0.022605, 0.054487] |
| 冻结特征ridge | 0.220091 | [0.185876, 0.250129] |

前三个区间跨零，且未覆盖训练随机性的总体不确定性。预定validation F1=.85门，HCSN三个seed均未达到，GELU 2/3、Transformer 3/3达到。ridge快但精度明显下降。

![HAR原任务质量、完整方法时间与配对差值](figures/HAR_Original_Comparison.png)

神经模型均40 epochs、1,880更新；HCSN/GELU/LIF约102k参数、Transformer约107k。FP32、T4、固定SDPA MATH；LIF为8静态步弱基线。输入flatten 128×9整窗，属于解析特征分类器，不是因果连续边界流网络。

准备加科学阶段合计219.961秒、wrapper221.279秒，重叠不可相加。资格、首次下载失败、恢复/审核及传输归档成本在[成本表](har_original_results/HAR_COST_SUMMARY.json)单列。图表读取原统计，没有新训练或测试选择。

### 5.2 其他历史任务与公平比较

固定旧研究基线已含不利任务记录，见 [既有综合报告](../hcsn_moving_boundary_20261218/SYNTHESIS_ZH.md)。本轮是复核保存记录，没有重新训练：

| 任务 / 口径 | HCSN / HX | 对照 | 当前结论 |
|---|---:|---:|---|
| Digits，5 seeds、30 epochs | 82.56% | 宽 Transformer 87.00% | 未领先 |
| AudioMNIST，同协议 | 82.49% | 宽 Transformer 85.61% | 未领先 |
| 264.5k 参数字符模型，BPC 越低越好 | 2.56156 | leak 2.52415 | 未领先 |
| Flickr8k，mR | 2.928% | attention 3.382%、no-risk 3.480% | 风险通道增益未建立 |
| 固定 30 epochs | 1.394 秒 | attention 1.946 秒 | 该口径较快 |
| 首次到 validation CE=.45 | .813 秒 | attention .329 秒 | 同质量排序反转 |

新平稳QVI、已有解析特征模型和完整moving-boundary density模型须使用不同family身份，不能把一个模型的资格或得分转给另一个。全模态 encoder 优势应分别评估冻结编码器、联合微调和原始模态学习，计入前处理、验证选择、失败及恢复成本。

## 6. 主线工程与 HIA 的实际用途

[全仓审计](REPOSITORY_AUDIT_ZH.md) 读取并核对主线全部 12,595 个 tracked blobs、176,183,843 bytes，0 读取/对象身份错误；对 HCSN 数值、clock、artifact、worker、Agentd 调用链做定向语义审阅。它不等于逐行审完 348 万行或全部 5,832 条分支，也不等于全仓安全审计通过。

主线确有固定 PenDigits 的 HCSNPD01 loader 及真实调用链；HCSNQ001 为 research-only。完整 moving-boundary 研究状态尚未成为同一默认产品 family。明确缺口为：

1. V1 clock 用区间内零阶保持 boundary；连续 polygon 需新 profile，不能静默改旧语义。
2. candidate 仅接受真实 BP 记录；直接解需要独立学习规则和约束/残差身份，不能虚构梯度步数。
3. 当前主线没有找到非测试 HcsnSupervisor 实现及 publication 函数 caller；需接训练—产物—加载闭环。
4. Q24 multimodal stem 消费既有特征，不是原始全模态训练与生成系统。

HIA 的价值是把明确的算子下沉为可验证、可复用、可调精度的执行后端。已保存并本轮复核的 330 个 HIA 标量案例含 324 returns、6 traps；前向 L1 误差约 \(5.76\times10^{-8}\)，状态 VJP Linf 约 \(5.80\times10^{-10}\)。循环、kernel 准备及正负 lane 组合仍由 host 执行，完整物理参数梯度和 batch ABI 尚未覆盖。checked multiplication 的独立 machine refinement 仍为 unsupported。

共享核 T4/CPU 检查支持真实前/反向和显存节省的工程结果；batch=1 时 GPU 较慢，batch=32 时更快。HIA 与融合核能减少执行成本，但不会自动提供更好的标签目标、可识别性或泛化。[实时能力读取](HIA_LIVE_CAPABILITIES_ZH.md)的profile为hepta.hia.program.direct-linux-x86_64.v1：外部ABI为整数/布尔标量、最多单返回值；所读catalog无float、exp、CDF或GPU运算，self_hosted与universal_backend_refinement_proved均为false。这是该profile观察，不是全部HIA仓库结论。

[最新HIA接口与环境补核](HIA_CAPABILITY_REFRESH_ZH.md)完整读回同一直接backend，上述ABI与指令限制仍成立。另一次language读取返回unknown，观察原job后得到目录缺失，原始返回已保留且未重放。host清单未直接列出Colab/Kaggle别名，不能据此推断外部notebook资源不存在。仓库要求的just fmt已尝试，因just不存在退出127，cargo亦不可用；本轮未改Rust，未完成全仓格式化与Rust CI。

应固化模型family、状态/内存ABI和概率/误差语义，实现批处理特殊函数、输运、renewal和VJP，并测量整个训练步。整数ABI演示不能代表完整浮点HCSN已原生部署。

## 7. 状态与可判定的完成条件

| 工作项 | 当前实际状态 | 剩余可判定条件 |
|---|---|---|
| 全仓定位与调用链 | 全量tracked清单及HCSN定向语义审阅；再次读取main仍45f4d808 | 新主线增量另审，不外推全部历史分支 |
| 平稳内生QVI | 推导、八参数导数、冻结运行、5,672项独立审核通过 | 立即循环数值API；输入驱动时变控制另证 |
| 活动预算与联合再校准 | K直接反解、预算对偶、长期率分类及严格可行域已证 | 数值接口与时变耦合状态一致性 |
| 双通道反解 | raw 270/782通过；稳定log 1755门与6485条独立复核通过；实数逆3-Lipschitz | 新内部q消息接口数值资格 |
| 结构化风险保持编码器 | 135门及867条独立复核通过；VJP、保护ridge与截断反例完整 | 真实任务与留出质量 |
| 有限多层直接编辑 | 三层4例1706原门与13113项独立复核通过；228 NPZ完整归档恢复 | 真实任务、一般guard数值几何与完整成本 |
| 终端目标直接解 | 平方损失7例886原门、12866独立审核；固定空间误差下界明确 | CE实现、特征学习、真实任务与同质量成本 |
| 表示与状态闭合 | 标准通用逼近定理可应用；两个通道均值不能闭合任意密度已证 | 明确可控状态降维与因果网络 |
| 连续边界相变 | 标量controller的压缩/临界/多稳态分支已证 | 与QVI参数状态一致性及多cell动态 |
| 输入驱动的持续活动 | 非独立周期的活动率界及具体双通道控制律完成独立审阅 | 动态数值接口、耦合适定性及任务验证 |
| 连续reset源 | 稳定界、二阶重建和原数组资格通过 | 自洽状态整体误差及尾部/质量预算 |
| 概率投影/JVP | 推导和离散资格通过；保留一项误差略增 | 连续尾部与全状态实现 |
| 耦合配置 | 新N512精化三通道约二阶；896节点复核通过，原失败/timeout保留 | 一般反馈/非制造解和共同不变域 |
| 固定网格隐式BP | 8/8科学门通过；235项诊断定位8个原严格FD差异，原失败保留 | 更多物理参数/移动cuts及连续梯度一致性 |
| 连续梯度支撑 | 指定盒与网格下统一逆界已证 | 根存在/共同留盒、真实切向正则及一致性 |
| V3 encoder编辑 | 训练门通过、9/9留出CE恶化的观察 | 可泛化受控方案与新独立评估 |
| 精确latent SOCP | 12案例与1,096项独立审核通过；原exit1保留，后续记账修复已核 | 多层/真实任务泛化与完整成本比较 |
| 原证据回收 | HAR/V1/V2完整归档；旧V3/原耦合NPZ缺失 | 找到同身份原存储才能称恢复 |
| HIA/产品采用 | 有窄实现及真实运算记录；live profile有限 | 新family、完整ABI、worker/adopter/加载闭环 |
| 全模态与训练优势 | 尚未建立 | 因果网络、强基线、多任务、同质量总成本 |

优先让新边界算子在同一可复现family中贯通forward、VJP、状态持久化和恢复，再验证流式任务与共享encoder受控编辑。全模态研究应分别设置冻结编码器、联合微调、原始模态学习三种模式，明确真正学习了什么；冻结强编码器的收益不能归给HCSN从零表示学习。

成功条件应包含质量、泛化、时间、内存和失败率：相同validation目标的总成本、独立测试集及subject/seed不确定性、长流warm-state一致性、事件/质量预算、编辑前后旧任务保持。小批次可插值和一次矩阵求解变快不满足这些条件。

## 8. 证据入口与版本边界

- [主线审计及清单](REPOSITORY_AUDIT_ZH.md)：45f4d808全部tracked内容身份及定向调用链。
- [完整金融核与192条原数值记录补核](FINANCIAL_KERNEL_SUPPLEMENT_ZH.md)。
- [内生平稳重置理论](STATIONARY_RESET_QVI_THEORY_ZH.md)、[源码和冻结结果](stationary_reset_qvi/)、[独立审核](stationary_reset_qvi/independent_review_v1/QVI_INDEPENDENT_REVIEW_ZH.md)。
- [活动预算与长期率](DIRECT_ACTIVITY_CALIBRATION_ZH.md)、[联合风险/活动再校准](JOINT_RISK_ACTIVITY_RECALIBRATION_ZH.md)、[两分支拼接及接口规格](TWO_REGIME_SEAM_INTERFACE_ZH.md)。
- [输入驱动活动率界](CONTINUOUS_FLOW_ACTIVITY_BOUNDS_ZH.md)、[独立审阅](CONTINUOUS_FLOW_ACTIVITY_BOUNDS_REVIEW_ZH.md)、[双通道因果漂移设计](DUAL_CHANNEL_CAUSAL_MARGIN_DESIGN_ZH.md)、[设计审阅](DUAL_CHANNEL_CAUSAL_MARGIN_DESIGN_REVIEW_ZH.md)。
- [三层编辑原结果](stationary_reset_qvi/multilayer_edit_v1/MULTILAYER_RESULTS_ZH.md)、[冻结源码与完整归档](stationary_reset_qvi/multilayer_edit_v1/)。
- [直接终端目标实现及原结果](terminal_square_v1/TERMINAL_SQUARE_RESULTS_ZH.md)、[12866项独立审核](terminal_square_v1/independent_raw_review_v1/TERMINAL_SQUARE_RAW_REVIEW_ZH.md)。
- [连续源理论](THEORY_ZH.md)、[概率修正](PROBABILITY_RECONSTRUCTION_ZH.md)、[耦合稳定性](COUPLED_RENEWAL_STABILITY_ZH.md)、[统一逆界](COUPLED_UNIFORM_INVERSE_REVIEW_ZH.md)。
- [隐式伴随理论](COUPLED_IMPLICIT_ADJOINT_ZH.md)、[结果及8项保留失败](ADJOINT_RESULTS_ZH.md)、[235项算术定位](adjoint_arithmetic_diagnostic_v1/ADJOINT_FD_DIAGNOSIS_ZH.md)。
- [N512精化及896节点复核](coupled_local_results/N512_COMPLETION_REVIEW_ZH.md)。
- [双通道反解与原结果](stationary_reset_qvi/dual_chart_v1/)、[对数逆稳定性](stationary_reset_qvi/dual_chart_v1/LOG_OUTPUT_INVERSE_STABILITY_ZH.md)。
- [结构化编码器结果](stationary_reset_qvi/dual_chart_v1/ENCODER_RESULTS_ZH.md)、[有限多层传播](stationary_reset_qvi/dual_chart_v1/MULTILAYER_RISK_PRESERVING_EDIT_ZH.md)、[终端目标推导](END_TO_END_GUARDED_READOUT_ZH.md)。
- [稳定log实现资格](stationary_reset_qvi/log_chart_v1/)、[内部坐标条件界](CONDITIONED_INTERNAL_COORDINATES_ZH.md)、[相变与梯度](SCALAR_BOUNDARY_FEEDBACK_BIFURCATION_ZH.md)、[表示与状态闭合](REPRESENTATION_AND_STATE_CLOSURE_ZH.md)。
- [HAR原审核](har_original_results/HAR_ORIGINAL_RESULTS_AUDIT_ZH.md)、[配对分析](har_original_results/HAR_PAIRED_ANALYSIS.json)、[成本](har_original_results/HAR_COST_SUMMARY.json)。
- [V2编辑结果](INVERSE_TARGET_V2_RESULTS_ZH.md)、[V3执行观察](EXECUTION_OBSERVATIONS_OFFLINE_ZH.md)、[稳定预算](WEIGHT_STABILITY_BUDGET_ZH.md)、[精确latent实现](../hcsn_continuation_20261218/inverse_target_learning/exact_latent_socp/)。
- [本地恢复状态](LOCAL_RECOVERY_OBSERVATION_ZH.md)、[HIA具体profile观察](HIA_LIVE_CAPABILITIES_ZH.md)、[最新backend与环境补核](HIA_CAPABILITY_REFRESH_ZH.md)。

全部更新自动推送research/hcsn-renewal-audit-20261219-b963；未合并受保护主线或将研究结果写成生产部署。失败和证据身份保留在Git历史与归档中，本报告持续更新实际完成内容。

