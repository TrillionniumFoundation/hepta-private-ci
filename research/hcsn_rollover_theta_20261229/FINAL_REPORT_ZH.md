# Hepta HCSN：Rollover 自由边界、theta 记忆与直接权重构造的科学审计

**日期：2026 年 12 月 29 日｜对象：hepta-private-ci、theta-theory 及相关固定来源**

## 结论与本轮新增结果

**可以把 He–Xiong 的首达概率、贴现首达量和股权最优停止结构，接到具有恢复状态的连续神经单元；可以为固定区间动态提供精确更新和导数，再用 theta 正记忆扩充历史状态，并直接构造部分固定特征读出权重。** 本轮还给出了更直接的知识编译实例：把已知解析目标的正谱密度写入同一组 151 个指数状态的正权重，保持两个旧锚点，全程不需要拟合、SVD、BP 或梯度下降。这条组合路线已有明确模型、可计算适用域和可复现的失败处理。

当前能够交付的对象，是原 HX 特征驱动的连续 renewal 单元、正谱记忆模块，以及受可达性和保留条件约束的直接读出构造。真实运动边界下的反复发放、完整多模态基础能力、任意层权重的语义写入和同质量训练成本优势，仍需要对应模型与任务证据。

| 本轮真正新增的工作 | 得到的结果 | 证据范围 |
|---|---|---|
| HX 全局停止充分条件 | 两条现金流条件下，证明股权全域非负、停止区不等式、弱接缝与横截条件 | 固定债价表及声明参数条件 |
| 原 HX 核接入 renewal | 保留 R11 核，实际 E/G/F 驱动两状态系统，提供状态、通道、时长和共享参数导数 | 41 个金融 profiles 中 28 个准入，13 个域外或数值未决；160 组矩阵指数/Fréchet 对照 |
| Call/Risk 相反极性变体 | 独立实现 c→1−c，Call 降低神经风险读出、G 提高读出 | 360 组独立矩阵指数/Fréchet 对照；真实 HX 序列十方向导数与漏负号控制均通过 |
| 任意共同输入的稳定界 | 状态方形不变，收缩率至少 1/2，输入到状态增益至多 2 | 可测有界外部输入及明确的时钟、反馈条件 |
| 随机重复发放解释 | 二态点过程的就绪量、连续读出及计数均值精确满足现有方程 | 外生输入下非爆炸、计数分布与矩；1,195 项矩阵、闭式和积分核对通过 |
| 完整计数分布的非线性风险 | 精确 logMGF、倾斜 ready 跨段传播和全序列一阶导数 | 1,550 项检查通过；432 主输入、72 高精度输入、5 序列，原参考失败及错误串联对照保留 |
| theta 正记忆实现 | 显式误差预算的正指数模式、精确常值输入更新、独立单位增益低通 | 本地 R4、R5 各 42 项通过，R5 在 Colab 和后续 CI 均通过；首轮失败另有完整记录 |
| 实际 HX 特征的读出逆解 | 真实序列状态和事件数构成 H，调用完整概率读出 API | 合成目标复演、有限行保留、冲突拒绝及特征变化后的失败均留存 |
| 修复标量编辑反例 | 14 个预设候选经独立验证选择，在新留出点上改善 | 1,024 点新留出 MSE 为 2.033051×10⁻¹⁴；独立 424 项一致性检查通过 |
| 解析知识直接编译正权重 | 证明同一标量目标有正谱，显式构造并以固定两项质量转移保持旧锚点 | 151 个权重全部为正；R1 本地 37/37，身份接口修复后的 R2 本地、Colab 及最新 CI 各 41/41；实数界与 F64 网格分开 |
| 正谱权重的整数表示 | Q48 整数质量、严格正性和全时间核扰动界；Q61 聚合不溢出 | 195 项算术检查通过；未将其计为 HIA native 或完整记忆核执行 |
| 长时间间隔数值修复 | 消除旧 renewal 交叉积分的溢出及未选分支污染 | Torch CPU 适配执行 49/49；随后原四个 Torch unittest 在真实 CI 全部通过 |
| 固定树审计材料 | 全仓盘点、声明文本集合的完整读取与 Git 身份核对 | 22,789 个文件条目，18,902 个独立文本 blob；后续主干增量另列 |

已有的 20261228 金融 oracle、HAR 七臂训练、相位 continuation、二阶扫描和 AtomicEditor 修复，是本次工作的研究基础，未重复计作本轮创新。新增源码和数据见 [HX 接口][hx]、[theta 模块][memory]、[HX 读出集成][hxreadout]、[正则化选择实验][selection]和[数学推导][math]。

## 一、全仓审计实际覆盖了什么

初始全树固定于 `26b5b860643ba82f8ce475b364257d4a92e355b2`。共有 22,789 个文件路径、3,159 个 Git tree；在声明的 UTF-8 后缀和大小范围内，19,777 个路径对应 18,902 个独立 blob，全部读取并核对 Git 身份，未解决读取项为零。独立文本约 223.42 MB；含重复路径约 230.20 MB。主题索引覆盖 3,132 个路径，HCSN、parameter field、权重编辑、Cell 和 HIA 分类存在重叠。[全树清点][census]

另有 3,012 个路径完成元数据清点，处于上述读取规则之外，其中也包括 `.sql`、`.bazel`、`.snap` 等文本。因此准确的覆盖是：完整固定树盘点、声明文本集合的全量字节读取，以及关键研究链的语义、数学和执行审阅。字节读取不能替代每个模块的证明、测试或任务验证。

期间主干持续推进。可观测读出逆解、PFT/HIA 进展、typed/mixed Cell 迁移和本轮新增代码按各自固定提交核对，不并入初始扫描计数。theta-theory 从初始锚点 `787f82f0…` 核对到 `1c59a8ab…`，涉及 19 个新增提交、82 个变更路径；检查重点是 HCSN 直接依赖和正记忆增量，未把全部变更都标为已完成证明复核。

数学命题对应假设，数值结果对应输入、精度与源码身份，历史任务对应原训练记录，工程集成对应具体执行回执。后文按这四种证据分别报告。

## 二、原 He–Xiong 模型如何成为神经算子

### 2.1 原论文提供的机制

He 与 Xiong 的 *Rollover Risk and Credit Risk* 研究滚动融资、市场流动性与内生违约之间的作用。资产价值按扩散过程演化；债务持续到期并需要再融资，新债价格与到期偿付额的差额进入股东现金流。股东选择何时停止注资，形成内生违约边界。可迁移结构是首达、定价、最优停止与边界匹配。[作者正式版论文][hxpaper]

采用仓库核的记号，资产过程与首次触及时间为

\[
dV_t=(r-\delta)V_tdt+\sigma V_tdW_t,
\qquad \tau_b=\inf\{t:V_t\le b\}.
\]

金融期限为 m，流动性调整后的债券折现率记为 q=r+ℓ。F 是期限内首达概率，G 是贴现首达量：

\[
F=\Pr_V(\tau_b\le m),\qquad
G=\mathbb E_V[e^{-q\tau_b};\tau_b\le m].
\]

令 x=log(V/b)、s=σ√m、a₀=(r−δ−σ²/2)/σ²、zq=√(a₀²+2q/σ²)，二者可由正态分布函数 Φ 和指数的显式组合求得：

\[
\begin{aligned}
F&=\Phi(-x/s-a_0s)+e^{-2a_0x}\Phi(-x/s+a_0s),\\
G&=e^{(-a_0+z_q)x}\Phi(-x/s-z_qs)
 +e^{(-a_0-z_q)x}\Phi(-x/s+z_qs).
\end{aligned}
\]

债价由票息、存活到期偿付和首达清算收益组合；股权继续价值的运行收益包含滚动融资现金流。原 R11 核已提供边界、股权、F、G、债值和参数导数。本轮复用完整金融核，保留近边界展开和稳定消差处理，没有用另一个简化永久期权模型代替原模型。[原金融核][hxkernel]

### 2.2 Call、G、F 应分别解释

| 量 | 原数学含义 | 本轮神经模型中的用途 |
|---|---|---|
| 股权 E | 有限责任与最优停止下的继续价值 | 经 E/(E+b) 归一化，形成有界通道 c |
| F | 金融期限 m 内首次触及边界的概率 | 选其数值作为神经时间中的有界 renewal 率 h |
| G | 同一首达事件的贴现量 | 形成第二输入 p，表达首达风险相关特征 |
| 金融边界 b | 股权停止条件确定的候选常边界 | 定义安全距离 x，参与金融特征计算 |
| 神经读出 bₙ | 新增连续状态 | 聚合通道及事件流，传向后续模块 |

把 E 称为 Call-like 有助于理解有限责任非线性，但不能据此套用普通欧式 call/put 对偶。G 不是 vanilla put 的到期收益价值。边界处 E(b)=0、E′(b)=0；F 和 G 在立即首达的边界取值为 1，并不共享股权的零值、零斜率条件。双通道应分别采用真实的边界数据。

金融参数固定时，b 本身也固定。仅把这个常数传到下一层不能携带输入信息。本轮使用安全距离及其 E/G/F 特征、神经读出 bₙ、恢复状态和期望事件数作为消息。若要让 b 随输入改变，需要声明是改变金融参数、采用逐区间冻结算子，还是定义真正的随机运动边界；三者对应不同动力学。

### 2.3 BP 的可用范围

连续特征与精确区间更新可以直接使用链式法则，避免对 0/1 阶跃函数求普通导数。若边界由 Ψ(b,θ)=0 隐式确定，在 Ψb≠0 的局部区域可用 ∂θb=−Ψθ/Ψb。本轮保存了原核及归一化通道的实际 Jacobian。解析结构能定位病态来源，但不保证梯度始终足够大、条件数始终良好。

value matching 和 smooth pasting 约束函数值及一阶导数的接缝，没有自动提供全局 C2。仓库已有接触算子就存在一阶连续、二阶跳跃的接点。一阶训练、平滑分支内 HVP 和需要经典 Hessian 的参数场控制，应分别声明适用区域。连续期望特征也不同于随机单条脉冲路径的逐点可微性。

运动边界会改变方程：可微 B(t) 使 log(V/B) 的漂移增加 −Ḃ/B；随机 B 则需要联合扩散和协方差。硬 reset 的导数还包含事件时刻变化及跳转修正，横截分母不能为零。[EventProp][eventprop] 展示了对明确混合动力学处理事件梯度的路线；当前固定边界接口应与这类完整事件模型区分。移除阶跃是可训练建模的一步，不会自动完成所有边界和 reset 的导数。

还有一个尚未进入冻结实现的神经后变换：固定合格参数，若 F、G 可从右侧 C1 延拓到零、取值为 1 且右导数有限，可在 x>0 定义风险 1−(1−G)²、率 1−(1−F)²，x≤0 时都置 1。右导数中的 1−G、1−F 趋零，故跨零成为 C1，一般仍非 C2；范围保持 [0,1]，renewal 状态盒与同输入收缩保持，输入增益另计至多 2 的变换因子。它改变的是神经通道，没有使原金融 F、G 自身获得 smooth pasting，且边界梯度趋零。当前实际 HX 资格仍限于 x∈[10⁻⁴,3]，没有据此声称边界穿越已验证。

## 三、本轮选定的神经元及其数学性质

### 3.1 连续 renewal 单元与通道极性

令 (c,p,h)=(E/(E+b),G,F)，采用独立神经时间单位，状态为 (bₙ,a)：

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b_n=\tfrac34\left[\tfrac{3c+9p}{16}+\tfrac14ha-b_n\right],
\qquad \dot N=ha.
\]

a 是就绪占有量，N 是累计期望事件数。就绪部分以率 h 发放，非就绪部分以率 1/2 恢复。下面给出与此精确对应的随机重复发放过程；F 被选作神经率仍是新增建模约定，采样损失的训练估计器需要另行定义。

原冻结实现中，c 与 p 对 bₙ 的独立偏导均为正：∂c ḃₙ=9/64，∂p ḃₙ=27/64。因此它是双通道同向读出与 renewal 耦合，不能直接称为相互反向的 Call 恢复力和 Put panic 力。原代码及其已有结果保持原身份。

本轮随后在独立目录实现了相反极性变体：把 bₙ 定义为风险读出，将方程中的 3c/16 替换为 3(1−c)/16。Call 的独立通道偏导变为 −9/64，G 的偏导保持 +27/64；返回的通道 Jacobian 包含该互补映射的负号。变换保持输入立方体且在无穷范数下等距，后述不变域、收缩与输入增益界保持成立。[独立相反极性实现][opposed]

这一变体实现了明确的方向约定。真实 HX 的 c、p、h 共同依赖输入和参数，单独通道偏导的符号不能代替整条轨迹的总导数；就绪状态和期望事件数也不直接依赖 c、p。该读出尚不是经生理数据验证的膜电位作用力或金融运动边界。

固定输入下，连续状态趋向唯一平衡，同时其对应的随机计数仍可反复跳增。这两者并不冲突。自主极限环及生理性再生力没有从金融方程自动得到；仓库另一条相位 continuation 路线的周期、横截和 Floquet 条件按独立模型保留。

### 3.2 全局停止充分条件

对正候选金融边界 b，本轮增加两个可计算条件：

\[
\alpha b\le P,\qquad (r+\ell)\alpha b\le C.
\]

具体假设是 r、δ、σ、m、C、P>0，ℓ≥0，回收率 0≤α≤1，税率 0≤π<1，且 b>0 是原 smooth-pasting 方程的根。两条新增条件使债券现金流对延迟首达逐路径非降，进而使股权运行收益严格增加。结合边界方程，可证明继续区股权严格为正、停止区满足生成元不等式。零延拓在边界为 C1，广义 Itô 公式不产生导数跳缝局部时项；线性增长和 r、δ>0 提供横截控制。[完整证明][math]

验证对象是：按候选边界定价的固定债价表下，股权停止规则是否与该边界一致。债务发行政策、期限结构和其他价格均衡并未同时被优化。这些是充分条件，非完整参数域的必要条件；41 个 profiles 中有 28 个准入，其他 13 个保留为域外或数值未决，不因此被判定为原模型错误。

### 3.3 不变域、收缩与条件梯度

对任意共同可测输入 u=(c,p,h)∈[0,1]³，状态 z=(bₙ,a) 的 [0,1]² 方形不变。当前系数下：

\[
\|z(t)-\widetilde z(t)\|_\infty
\le e^{-t/2}\|z(0)-\widetilde z(0)\|_\infty
 +\int_0^t e^{-(t-s)/2}\|u(s)-\widetilde u(s)\|_\infty ds.
\]

共同输入的状态差至少按 exp(−t/2) 收缩，同初值的输入到状态增益至多 2。若合格参数紧域内输入参数导数由 M 控制，固定初值、固定时长和恢复参数时，状态参数导数由 2M 控制。可学习时长、时钟、恢复率或同层反馈需增加对应导数项；这是有条件的状态界，不是深网络所有参数的统一梯度保证。

事件流 ha∈[0,1]，神经时间 T 内的期望计数 N(T)≤T，但可超过 1。计数灵敏度可随 T 累积。采用共同正时钟 A(t)=∫v(s)ds 后，状态收缩变为 exp[−A(t)/2]，计数界变为 Nᵥ(T)≤A(T)。v 局部可积保证有限时间内 A 有限；物理时间的统一指数遗忘还需 v 的正下界。这不是单条脉冲路径的确定性次数界。

同层反馈的一个充分条件是 LMΦ‖W‖∞<λ，分别使用状态收缩率、输入作用界和特征映射 Lipschitz 常数。超出条件仅表示此证明不再给出收缩。反馈使系数依赖前态，也不能继续作为一列预先已知的仿射 scan。

### 3.4 实际数值范围

HX 接口限定 x∈[10⁻⁴,3]、神经区间时长∈[0,10⁴]。独立 oracle 的 b/F/G 最大缩放误差约 1.40×10⁻¹⁴；160 组增广矩阵指数和 Fréchet 对照中，值误差约 2.43×10⁻¹⁵、通道 Jacobian 误差约 9.08×10⁻¹³；24-token 共享参数总敏感度的有限差分误差约 2.32×10⁻¹⁰。零时长、极小时长、相等率、长时长和非法输入均有记录。[HX 执行结果][hxresults]

另一独立核查使用 1,000 个冻结映射、4,000 个方形角点及 50 对各 100 段的切换轨道，未观察到声明的不变域或收缩界被违反。有限样本检查核对机器求值，全域结论来自数学假设，二者分别记录。

新增相反极性变体另有 360 组独立矩阵指数/Fréchet 对照，值最大尺度误差约 3.11×10⁻¹⁵、通道导数约 9.10×10⁻¹³；20-token 实际 HX 序列的十方向总导数中心差分误差约 4.36×10⁻¹¹。独立偏导符号公式、不变域和收缩检查通过，故意遗漏 Call 负号的控制被识别；7 个非法输入均拒绝。该结果没有覆盖或替换原同向版本的数据。[相反极性资格结果][opposed]

### 3.5 连续均值对应的真实随机重复发放

取 R∈{0,1} 表示 inactive/ready。R=1 时以率 h 跳到 0，并使整数计数 𝒩 增加 1；R=0 时以率 ρ=1/2 恢复。连续随机读出 ℬ 满足 ℬ̇=(3/4)[d(c,p)+hR/4−ℬ]，其中 d 使用原极性或相反极性定义。对确定外生输入，直接对补偿强度和仿射漂移取期望，严格得到 a=E[R]、bₙ=E[ℬ]、N=E[𝒩] 的原方程。它是精确线性均值解释，无须先取无限神经元极限。[随机 renewal 推导与核对][spikelift]

率一 Poisson 提案经 thinning 构造发放，另以率 ρ 提案恢复，给出有限时间非爆炸。逐路径有 𝒩≤Poisson 提案数；只有期望满足 E[𝒩(T)]≤T，不能把它写成每条路径的确定性次数界。该 reset 是进入 inactive 后随机恢复，不是金融运动阈值的首达或膜电位硬重置。

恒 h>0 时，相邻发放间隔为独立的 Exp(ρ)+Exp(h)。计数生成函数由矩阵 A(z)=[[-h,ρ],[zh,−ρ]] 的指数给出，长期平均率为 hρ/(h+ρ)，长期 Fano 因子为 (h²+ρ²)/(h+ρ)²；h=0 时无发放，方差／均值之比未定义。90 组常输入、4 组平稳矩和4段外生输入的 1,195 项核对全部通过；比较包含独立等待积分、2×2生成函数和6×6阶乘矩，没有用 Monte Carlo 代替证明。

随机外生输入时，一项充分条件是将 (R₀,ℬ₀,完整输入路径) 作为一个联合对象，要求它与整对 Poisson 驱动 (Π,Q) 独立；分别的边际独立不足。也可直接证明扩大滤过下仍保留原补偿强度和可预测性。条件化后使用对应初始条件均值，不改变控制器的信息集，不授予未来信息。

有限随机互联会产生 E[hᵢRᵢ] 等相关项，非线性目标通常也有 E[ψ(ℬ,𝒩)]≠ψ(E[ℬ],E[𝒩])。原连续状态的链式导数直接对应均值统计量，不能直接当作采样事件损失的路径梯度。概率构造与统计核对已经完成，特定计数风险可用后文的完整分布接口；生产采样器和一般随机反馈闭合仍需接入。

## 四、theta 随机分析与正记忆的实际作用

### 4.1 把长历史转成可更新状态

本轮使用 theta 文稿中的指定本构核

\[
r_\rho(t)=e^{\rho^2t}\operatorname{erfc}(\rho\sqrt t)
=\int_0^\infty e^{-\lambda t}
\frac{\rho}{\pi\sqrt\lambda(\lambda+\rho^2)}\,d\lambda.
\]

正谱测度允许用有限正指数和近似：每个模式是一个可精确步进的连续状态。新增构造把截断尾部、谱求积和归一化影响分别计入显式误差预算；机器舍入另作数值检查。199 个模式在 401 个时间点的最大绝对核误差约 1.09×10⁻⁸，对应声明的实数一致误差上界约 9.51×10⁻⁸。[theta 实现与结果][memory]

这给 HCSN 增加了跨时间尺度的历史通道。基础 renewal 状态有明确遗忘率，不能独自承担任意长记忆；正谱模式提供慢时间尺度，同时增加状态、更新和量化成本。核的一致绝对误差也不等于尾部相对误差、任务质量或任意输入条件下的输出误差。

还必须区分函数与时间导数：r′ρ(t)=ρ²rρ(t)−ρ/√(πt) 在 t→0⁺ 时发散，而有限指数和的 r′N(0⁺) 有限。因此全时域 C0 误差界不能直接作为全时域时间导数误差界；可学习时钟尤其需要另行指定离零范围或加权导数准则。

### 4.2 两个记忆端口不能混用

| 端口 | 状态方程 | 增益含义 |
|---|---|---|
| 原卷积 | q̇j=−ωj qj+u | 脉冲核为 rN；有限时域增益为 Σwj(1−e⁻ωjT)/ωj |
| 单位增益低通 | q̇j=ωj(s−qj) | 脉冲核为 −r′N；有界初值和输入下保持范围，DC 增益为 1 |

正权重和为 1 给出 rN(0)=1，并不使原卷积的 DC 增益等于 1。理想 rρ 的长期积分随 √T 增长。因此，小增益组合若使用“记忆增益至多 1”，必须连接独立低通端口。原卷积适合在明确时间范围和输入幅度、总变差预算下使用。脉冲顺序、驱动单位和模式身份也属于模型定义。

### 4.3 时钟与重复 reset

若 θ=A(t)=∫v(Xs)ds，v>0 且逆时钟可定义，θ 时间的生成元是 L/v，漂移除以 v，扩散除以 √v；物理时间折现率和运行现金流率也分别除以 v。只修改速度、保留其他定价常数，不再是同一个价值问题。正时钟本身也不唯一决定非线性风险聚合器，风险规则需要另行指定。

对真实首次触及后 reset 的模型，还须给出重置核、不应期和非爆炸条件。若一周期贡献为 g、含折现及重置的更新算子为 Kr，在合适空间上 ‖Kr‖<1 时，多周期贡献满足 U=g+KrU。固定 reset 点和不应期可给出相应几何型计数公式，但分母严格为正等条件不可省略。当前两状态 renewal 是一个清楚的可执行实现选择，不能替代所有 first-passage/reset 模型的证明。

### 4.4 最新 theta 增量应怎样使用

核对到 `1c59a8ab…` 后，当前实现的四个直接依赖 blob 未变。新非均匀谱求积和 adaptive-history 文稿进一步讨论减少状态数；其中 variable-step 指谱节点间距，不是已实现的网络时间积分控制器。离线自适应历史编码使用整段已停止输入的历史，同维、任意持续输入下的在线自主更新仍需构造，解码表成本也不能略去。[最新 theta 增量核对][thetadelta]

这些结果可指导下一版模式库或检查点压缩。替换当前实现之前，仍要给出有限常数、浮点参考、在线更新和总成本；不能仅从渐近状态维数得出更小、更快的实际 HCSN 已经完成。

### 4.5 随机输入下可得到的误差界

对确定核 sup|r−rN|≤ε 和可预测 σ，只要 E∫₀ᵀσ²ds 有限，Itô 等距给出共同 Brownian 驱动卷积的固定时刻均方界 E|Y(t)−YN(t)|²≤ε²E∫₀ᵗσ²ds。它不要求 σ 与 W 独立，但不是逐路径界或 E sup 的界。[随机记忆说明][stochmemory]

指数状态必须共享噪声，并保留跨模态协方差。左端已知且区间内冻结的 σ 对应精确一步 Cij=σ²[1−exp(−(λi+λj)Δ)]/(λi+λj)；多个互异率、Δ>0、σ≠0 时该矩阵满秩，各模态独立噪声或共同一个标量 normal 都不等价。现有 O(K) 确定性步进没有实现这项相关 Gaussian 采样。又因 ∫₀ᵀr1²~log(T)/π，而有限指数和的平方积分有界，有限时均方界不保持无限时方差与长尾。

## 五、直接构造权重能够替代哪一部分训练

### 5.1 先判可达，再求权重

固定特征时，令 X 表示编辑样本，K 表示保留样本，Θ 是旧读出，Y 是明确给定的目标。若 Q 的列为 ker(K) 的正交基，保留旧线性输出的候选满足

\[
\Delta\Theta=QZ,\qquad XQZ=Y-X\Theta.
\]

可达性的充要条件是目标残差属于 Range(XQ)。可达时可用 SVD、QR 或带正则项的线性求解产生候选，无需对该输出头做 BP 或梯度下降；不可达时应报告投影残差。K 满列秩时只剩零更新；保护独立方向越多，可编辑自由度越少。[现有保留编辑器][editor]

必须检查实际浮点数组，而非只检查理想投影增量。即使理论上 KΔΘ=0，Θ+ΔΘ 的舍入也可能使真实 KΘ 改变，实际更新范数也可能超过预算。本轮 theta 原型补齐了这些检查，并保留大权重舍入、冲突锚点、秩耗尽等拒绝控制。候选求出、实际保留成立和任务值得采用，是三个不同步骤。

### 5.2 完整概率读出逆问题

新 parameter-field API 接收已知固定 H、完整有限 log-probabilities 和显式 prior W₀。记 P 为对应的正概率，CV 去掉输出维的共同均值，D=log(P)CV；问题变成 H(CVW)ᵀ=D，再在保留奇异方向上求距离 prior 最近的更新。[固定 API][inverse]

这一步的输入要求非常具体：隐藏特征坐标、词表顺序、偏置处理、softmax 温度和完整有限 log-probabilities 必须一致。正确 token、greedy 输出或 top-k 并不等于完整概率观察。rank(H)=r 时，可观测维数为 (V−1)r，剩余参数维数为 Vd−(V−1)r；即使 H 满列秩，共同行平移自由度仍存在。因此构造符合观察的读出，并不等于找回唯一的原始权重数组。

本轮对该固定 API 的 10 个数学与接口测试实际复跑通过。薄 SVD 在 n≥d 时主要规模为 O(nd²)，输出乘法为 O(nVd)，还要生成 H、获取 nV 个完整概率并保存读出。直接求解能免去这一局部问题的迭代梯度下降，计算与监督成本仍须完整计入。

### 5.3 真实 HX 特征已经接通

新增集成执行 24 条各含 8 个输入区间的 HX/renewal 序列，以最终 bₙ、就绪量 a、累计期望事件数和常数项构成四列 H。七类目标概率和 prior 都明确标为合成构造。可达目标的实际候选概率最大残差约 3.89×10⁻¹⁶；22 个编辑输入加 2 个保留旧输入的联合例子也通过。[集成结果][hxreadoutresults]

相同输入的矛盾目标、删除必需奇异方向、满秩保留集与冲突编辑都被明确拒绝。交换特征列但继续使用旧权重，输出概率最大变化约 0.205；金融波动率由 0.23 改为 0.35 后重新执行同一输入计划，旧读出的最大变化约 0.118。这说明固定特征求解真实可用，也说明上游表示或动力学改变后必须重新观察和复演。

助手知识可以转成已知函数、规则、目标分布、校准样本及结构先验，再交给这些求解器。它并不自动提供目标模型的隐藏坐标和完整目标行为，更不能使任意深层网络的所有参数成为唯一可识别量。编码器、递归状态或与输入共享的 embedding 一旦改变，固定 H 的线性逆问题就需要重新建立。

## 六、原失败与新选择结果如何共同约束结论

原 theta 读出实验使用 151 个固定指数特征，目标明确规定为

\[
f(t)=\operatorname{erfcx}(\sqrt t)+0.05\,\frac{t(t-0.2)}{(1+t)^3}.
\]

无正则候选把 40 个拟合点的 SSE 从约 4.089×10⁻⁴ 降到 1.985×10⁻¹⁵，同时保留 t=0、0.2 两个旧输出；但原 81 个未见时间点 SSE 从约 5.598×10⁻⁴ 升到 0.946。候选更新范数约 2.503，最小系数约 −1.292，未获采用。这一反例保留在原数据和第一幅审计图中。[原结果][memoryresults]

随后另建实验，冻结同一目标、特征、训练点和两个锚点，事前规定 6 个 TSVD 截断候选与 8 个 ridge 候选。用种子 2026122901 的 257 个验证时间点选择，锁定后才生成另一种子 2026122902 的 1,024 个新留出时间点；两组时间点均按 log10(t) 在 [−3,3] 独立均匀采样。只在新留出集上评价 baseline、原无正则候选和唯一锁定候选三列。[选择协议与完整结果][selection]

| 读出 | 训练 MSE，40 点 | 验证 MSE，257 点 | 新留出 MSE，1,024 点 | 新留出最大绝对误差 |
|---|---:|---:|---:|---:|
| 原正谱 baseline | 1.022294×10⁻⁵ | 6.281603×10⁻⁶ | 6.889941×10⁻⁶ | 6.720221×10⁻³ |
| 原无正则候选 | 4.962071×10⁻¹⁷ | 9.315038×10⁻³ | 1.279680×10⁻² | 0.6170764 |
| 验证选中 ridge=10⁻⁸ | 6.032441×10⁻¹⁷ | 2.570618×10⁻¹⁴ | 2.033051×10⁻¹⁴ | 8.529415×10⁻⁷ |

14 次调用中 1 个因可达性失败被 API 拒绝，13 个返回候选，11 个通过实际约束及训练、验证改善要求。所选候选实际更新范数为 0.0106208263，两锚点最大漂移为 1.11×10⁻¹⁶。它仍有 2 个负系数，最小约 −1.07×10⁻⁸，正谱权重性质没有保留。原正记忆状态没有改变，编辑的是有符号读出。

这一改进符合条件数分析：无正则反演容易放大小奇异方向，ridge 用 σ/(σ²+λ) 代替 1/σ，能够压低对训练点不敏感却影响区间外行为的系数。有限样本中的成功不等于任意目标、所有时间或全模型泛化定理，但它确实闭合了“能否用预先固定验证选择修复这个标量反例”的有限问题。

独立审阅从封存数组复算，424/424 项一致性检查通过，没有重新求解或选择候选。保留三个程序范围：平局阈值用 baseline 验证 SSE 作尺度；预注册文件属于外部流程记录，程序入口不强制校验；一次留出标记只阻止当前输出目录的重复执行。完整候选、失败和数据均保存，原失败没有被新结果覆盖。[独立回执][selectionreview]

本地单线程脚本记录总墙钟约 3.604 秒、CPU 约 2.137 秒、峰值 RSS 50,612 KiB，包含候选构造、选择及留出前向。这是已知标量目标的局部构造成本，尚无相同质量、相同监督获取成本下的 BP 对照。误差改善倍数不能被当作训练速度或基础模型能力倍数。

### 6.1 已知正谱目标的直接权重编译

进一步解析同一个目标，得到新的构造路线。记 λ>0，其 Laplace 密度为

\[
\mu(\lambda)=\frac1{\pi\sqrt\lambda(1+\lambda)}
+\frac1{20}e^{-\lambda}\left(1-\frac{11}{5}\lambda+\frac35\lambda^2\right).
\]

多项式最小值为 −61/60，且 sqrt(λ)(1+λ)e⁻λ≤2/e。因此 μ/μ₀≥1−61π/(600e)>0.8825；修正密度的积分恰为零，总质量仍为 1。目标本身完全单调，先前无正则或 ridge 出现负系数并不说明它必须依赖负谱。[完整正性及误差推导][analyticproof]

新编译器读取原 151 个率和 prior，将每个权重乘以显式密度比 μ/μ₀，再归一化。随后只在预先指定的“最接近 0.1 和 10 的两个率”之间转移质量，使 t=0.2 的读数恢复到旧离散核的输出，同时保留总质量。规则由解析目标确定，未使用拟合点、验证误差或留出误差选择权重。[编译器与实际结果][analytic]

这次固定规则选中索引 69、81，转移量约 4.720×10⁻⁹；最终最小权重约 2.721×10⁻⁸，更新 L2 范数约 0.0106216，两条旧锚点的最大实际漂移约 4.44×10⁻¹⁶。所有权重保持严格为正，因此该有限核继续具有完全单调结构；按独立低通定义连接时，理论上的单位增益条件也得以保留。

新误差证明直接处理新密度的条带求积与截断，再计入归一和锚点质量转移，不能沿用旧核的 10⁻⁶ 参数。实数构造给出全时间 C0 界 2E+|η*|，其中 E 是新谱求积与截断误差预算，η* 是理想转移量；其数值尺度约 1.42444×10⁻⁶。固定 2,002 点、覆盖零及 10⁻¹² 至 10¹² 的 F64 网格最大误差约 1.19512×10⁻⁷。13 个独立正密度积分与解析目标的最大差约 6.66×10⁻¹⁶，R1 独立资格在本地 37/37 通过。它没有重跑原 train/validation/heldout，也没有改变旧选择结果。

R1 随后在 Colab 的 NumPy 2.4.6 上因本机重算基准不满足与冻结数组逐位相等的要求，在编译前拒绝。R2 将身份绑定改为冻结 JSON 字节 SHA 和严格数组一致，公式重建与历史派生锚点分别作为容差明确的数值比较；正性和实际候选的 10⁻¹² 锚点门保持不变，新增单 ULP 输入改动和字节改动拒绝。R2 在本地和实际 Colab 各 41/41 通过，云端结果已收取；R1 源码、失败和原图数据保留。[原 Colab 三项回执][cloudthree]

云端复验固定源码 `707912548aa705b49e1f7451bd194346991e4b6e`，Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3，16 个输入文件前后未变。实际锚点最大漂移 4.44×10⁻¹⁶、最小权重 2.72×10⁻⁸、2,002 点核误差 1.1951139034×10⁻⁷，13 个独立积分差约 6.66×10⁻¹⁶。本机公式重算与冻结率、权重的最大相对差分别为 1.72×10⁻¹⁶、1.92×10⁻¹⁶；实际编译仍使用原冻结数组。记录的封装和核验主体耗时分别约 0.7555、0.0548 秒，这些局部计时不构成大模型训练成本比较。云端日期由同一配方生成，部分浮点日期末位不同；151 个最终权重与本地逐位相同。[R2 Colab 原始回执][analyticcloud]

这直接支持“将已知函数规律编译成可递归记忆模块的权重”这一有限结论。输入知识是完整解析目标及可推导的谱表示；它解决的是记忆核读出参数。全时间 C0 界不控制零附近的时间导数或无限远的相对误差：有限指数库在极长时间下仍失去原代数尾部。未知语义目标、全模型隐藏表示和大模型同质量成本仍需另行解决。

## 七、真实 Torch、Colab 与 CI 执行

旧 renewal 更新的交叉积分在两个衰减率相差较大、时间间隔很长时，可能先算出溢出的指数，再与趋零的指数相乘。代数等价不保证浮点等价。本轮改用较慢衰减率缩放，配合 `expm1` 和相等率附近的 Taylor 分支；还处理了 Torch 会同时计算未选分支导致的溢出污染。修复保持原状态方程和参数布局。[数值修复][longfix]

完成的是一个实际运行结束、完整收取输出的 Torch CPU 适配包：Python 3.12.3、NumPy 2.3.5、Torch 2.9.1+cpu，单线程，49/49 项通过。适配包使用冻结的本地参考数组，远端没有导入 SciPy；不能把它写成原先四个 SciPy unittest 原样执行。[实际执行包][torch]

该包的验证对象是既有 Torch renewal 内核的长时修复。前述 HX、theta memory 和 HX readout 三项 NumPy/SciPy 资格运行保持各自的独立记录，并非这 49 项中的附带执行。

| 检查范围 | 实际结果 |
|---|---|
| 各 15 组 F32/F64 系数与方形角点 | 最大绝对系数误差分别约 4.69×10⁻⁸、1.72×10⁻¹⁵ |
| 7 组 F64 Jacobian 对独立矩阵指数 | 最大差约 2.94×10⁻¹⁵ |
| 7 组 F64 二阶 Hessian 对照 | 最大差约 1.20×10⁻¹¹ |
| 两项有限差分一阶、二阶检查 | 均通过 |
| 两项极长时间间隔检查 | F32/F64 的值及所检导数有限 |
| 一项刻意扰动控制 | 0.01 系数错误被拒绝 |

二阶对照的对象是五个更新系数的固定加权标量，变量是驱动和时间预激活；这不等于检查了全网络全部参数的 Hessian。参考时长覆盖 0.05、1、100、1,000、10,000，并检查相等衰减率附近。极端时长只支持相应有限性结论，不能扩展为整个无限区间的统一相对精度。

该 Torch 适配执行体约 1.522 秒含导入，不含排队和传输。初次尝试时 Colab 运行位忙碌、Kaggle 就绪访问不可用；随后取得的 Colab CPU 回执单独记录。本轮没有 GPU 训练结果。

此后取得固定 Torch 2.7.1+cpu 的真实 CI 回执：**原四个 unittest 全部通过**，HX renewal 与 HX readout 同样通过。Theta 在 NumPy 2.2.6／SciPy 1.15.3 上为 39/42，失败恰为三个舍入负控制：原夹具在该后端的实际保留漂移为零，测试错误地假定所有后端都会产生非零漂移。生产函数在零漂移时不拒绝符合其原有条件。[CI 失败与修复审阅][ciportability]

已先归档 R4 源码，再将三个夹具换成对分别舍入及单次融合舍入均有非零漂移的二进制比例样例；原更新范数控制独立保留。生产 `memory.py`、门限、旧结果及 selection 数据均未改变。R5 本地实际 42/42 通过，另存新结果；随后 Colab 的 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3 也通过 R5 42 项与相反极性 360 项。[原 Colab 三项回执][cloudthree] 后续三个 CI run 现已全部 completed/success。这与 49 项适配运行、四个原始 Torch 测试分别记录，不把旧失败 run 改写为整体成功。

已核验完成的六模块 run 52483398639 固定于 `707912548aa705b49e1f7451bd194346991e4b6e`，六模块原件已下载校验：原 Torch 4 项、theta R5 的 42 项、解析 R2 的 41 项，以及 HX renewal、HX readout、相反极性均通过。环境为 NumPy 2.2.6、SciPy 1.15.3、Torch 2.7.1+cpu；数值资格总计约 7.18835 秒，18 个执行输入身份全部匹配。该六模块不包含后续随机 renewal lift 或 entropic count-risk。[后续 CI 成功回执][cisuccess] 后续八模块 run 52490923799 在本科学快照核对时仍为 queued，未计作通过；新模块的本地资格与已经完成的六模块 CI 分别记录。

## 八、与 SNN、Transformer 和现代状态空间模型的比较

HCSN 的优势应落实在精确更新、明确状态和可编辑部分上。解析结构可减少某些时间离散误差，使不规则时间间隔的更新与导数直接可算；有界状态和显式恢复率有助于组合分析。代价是金融特征含正态分布函数、指数、边界及导数，正记忆又增加模式数。连续消息也可能需要每步更新，不能沿用稀疏脉冲硬件的节能数字。

| 模型 | 本轮方案相对于它的潜在价值 | 必须通过比较验证的代价 |
|---|---|---|
| 传统硬阈值 SNN | 避开阶跃普通导数；在连续状态和期望事件流上优化；精确区间更新 | 连续通信是否失去事件稀疏优势；是否仍保留任务所需的时间编码 |
| GRU/RNN | 状态有不变域、恢复解释和解析步进；部分读出可直接求解 | 表示容量、非线性计算、内核效率与质量差距 |
| Transformer | 固定维递归状态可限制随序列增长的历史存储 | 内容寻址、长程检索、并行训练及复杂推理质量 |
| S4/Mamba/Mamba-2 | 首达及恢复机制提供另一组结构先验；可加入可控正记忆 | 与选择性状态更新、扫描内核、混合架构的实测差异 |

连续状态空间、线性时间序列计算和精确离散化已有成熟研究。S4 使用结构化状态空间；Mamba 使部分状态更新参数依赖输入；Mamba-2 进一步建立状态空间与部分注意力机制的共同矩阵结构。它们应进入下一阶段对照，不能只和旧式 LIF 或小型 Transformer 比较后宣称新架构普遍领先。[S4][s4]、[Mamba][mamba]、[Mamba-2][mamba2]

固定通道区间内，本轮状态更新是仿射映射，理论上可通过仿射复合组织扫描；若通道依赖更新后的本层状态，跨区间的独立预计算条件就改变。固定状态大小同样不保证总运行时间更短，特征生成、模式更新、布局和读出都要计入。

### 8.1 现有 HAR 结果给出的实际约束

仓库保存的历史 HAR 任务使用 9 通道、128 时间步、6 类活动与按受试者划分的数据。七个方法各三次记录，共 21 次拟合；以下引用原结果，**本轮没有重跑这些训练**。[历史 HAR 记录][har]

| 历史方法 | 准确率（%） | 整次拟合时间中位数（秒） |
|---|---:|---:|
| HCSN 全参数 BP | 87.6485 | 112.9600 |
| GRU | 87.7616 | 39.6110 |
| Transformer | 86.5400 | 36.8572 |
| LIF 替代梯度 | 84.3117 | 54.5885 |
| 固定 HCSN + ridge 读出 | 84.3909 | 6.6309 |
| 固定 HCSN + AdamW 读出 | 73.5098 | 8.6859 |
| 输入统计量 + ridge | 75.3648 | 2.4697 |

这些记录支持“固定 HCSN 特征在该任务具有可用信息，直接读出拟合可以很快”。它们没有支持同质量训练速度优势：全参数 HCSN 较慢，固定特征 ridge 较快但准确率下降；同一确定性 ridge 的重复运行也不等于独立学习到了三套表示。现有数据不含现代 SSM 对照或实测能耗。

训练全模态模型还要解决原始模态编码、跨模态对齐、序列目标和解码、表示容量与可扩展执行。0.1B、0.5B、1B 参数分配、DCT 初始化和几个四维合成探针，能检查资源和接口，不能作为语言、视觉或推理能力的证据。当前最合理的产品形态是先把 HCSN 作为可替换的连续状态模块，逐项测量它在哪些任务中值得使用。

### 8.2 最新真实字节文本试验

固定 `26686f18…` 已有真实文本训练、前缀计算图及独立重新加载解码回执。本轮读取源码和保存结果，没有再次训练。数据为 Alice 原文，训练 I–VIII 章、验证 IX–X 章、测试 XI–XII 章，属于同书跨章划分。单 seed 2911、宽度 32、两层、batch 8、窗口 64 字节，各神经臂 100 次 AdamW/BP 更新、51,200 个目标更新，按验证平均 NLL 选模型。[实际文本试验][textpilot]

| 方法 | 参数数 | 测试 NLL，nats/byte | 臂内墙钟秒 |
|---|---:|---:|---:|
| HCSN mean | 25,088 | 2.43876 | 8.5086 |
| HCSN entropic | 25,088 | 2.47702 | 9.9532 |
| GRU mean | 29,312 | 3.04494 | 6.3168 |
| 训练数据 bigram | 256×256 计数 | **2.28940** | 未单独计时 |

HCSN mean 在该小预算下优于该 GRU，仍差于 bigram；entropic 的平均 NLL 和 chunk 风险都差于 mean。bigram 统计完整训练章，神经臂各处理 51,200 个目标更新，不能视为相同数据遍历或训练成本。各臂墙钟含验证、测试、保存与生成，不是纯训练耗时。评估每个非重叠窗口重置状态；单 seed、同书数据和不同参数数，不支持普遍架构优势或长上下文结论。

真实前缀的四个状态张量获得非零梯度，完整与分段执行的参数梯度最大差约 5.96×10⁻⁸；独立进程重新加载后实际生成 64 字节，验证了输入、状态和解码接线。它采用源 SHA `3e9df1af…` 的既有 affine HCSN，并非本轮 HX/theta/opposed 组合网络，也不证明生成语义质量或全模态能力。entropic 训练是 minibatch 的 logmeanexp 目标，不能等同动态递归 NDU 的全局训练。

### 8.3 后续时长配置与真实前缀记忆

固定 `f49b329c…` 的后续记录比较 default、只放宽时长范围的 range_only，以及同时初始化慢时间尺度的 duration_spectrum。三者都是两层、宽 32、25,088 参数，seed 2931，各进行 400 次 AdamW 更新、204,800 个目标字节更新；优化平均 NLL，beta 2 的分块风险仅作评估。验证选中的模型均为第 400 步。本轮核对保存结果和九份冻结科学源码，没有重训。[三配置记忆增量审阅][memoryprobe]

| 配置 | 测试 NLL，nats/byte | lag 256 状态最大差 | lag 256 logit 最大差 |
|---|---:|---:|---:|
| default | 2.07901 | 0 | 0 |
| range_only | 2.07787 | 0 | 0 |
| duration_spectrum | 2.15035 | 0.001807 | 0.004061 |

探针把训练章中的两个真实 64 字节前缀接到相同未来字节，并对真实前缀中间嵌入及前缀末四个状态求导。default 和 range_only 在 lag 64、128、256 的 F32 前向状态、logit 差已经为零；极小非零自动微分结果不能代替可区分的前缀效应。duration_spectrum 在 lag 256 保留实际差异，前缀嵌入梯度平方范数约 1.329×10⁻⁷，但测试 NLL 比 default 高约 3.43%。因此，改变时长初始化确实可以保留这个固定前缀的影响，是否保留有助预测的信息仍须单独检验。

这三臂的测试 NLL 都低于同书 bigram 的 2.28940，不能与先前 100 步、另一 seed 的结果混为同预算比较；本次也没有 400 步 GRU 对照。预测评估仍按最多 64 个目标重置状态，记忆探针只有一个训练内前缀对，不能据此宣称一般长上下文质量优势。它仍使用既有 affine HCSN，未将本轮 HX、相反极性和正谱模块接入训练。成功科学阶段约 103.16 秒，属于保存执行记录的范围。

## 九、parameter field theory 与现代编辑方法的实际位置

PFT 可以给学习过程提供状态、反馈和闭合条件的语言。仓库当前 NDU/FBSDE 规范所指向的完整学习状态包含参数、优化器记忆和数据上下文；推理时间 t 与学习时间 s 必须区分。指定系数、终端条件和单调性等假设下的解唯一性，不等于仅凭知识描述就能唯一确定整个神经网络的权重。[PFT 审计][pft]

如果省略优化器或数据历史后，残差仍能由这些被省略的信息预测，那么所声明的参数状态尚未闭合。条件协方差约束 ZΣ=B 也不能在任意 Σ 下写成 B/dt。Jacobians、HVP、协方差估计、Riccati 求解和实际观测获取，都是方法成本；把学习写成随机控制形式不会使它们自动消失。

本轮最可用的 PFT 接口，是对固定表示规定观察量、prior、可达子空间和误差准则，再用可复演的解构造候选。对依赖表示变化的编辑，先检查旧约束是否仍在同一坐标，再决定重求解或拒绝。前文 HX 集成的列交换与波动率变化实验，正是这一条件的直接检查。

现代编辑研究可帮助组织这个接口。AlphaEdit 将更新限制到所构造保留 key 的零空间；EMMET 把等式约束扩展到批量编辑；RLEdit 用知识编辑序列训练超网络产生更新；AlphaEdit+ 为冲突知识放松约束并调整历史要求。这些机制分别提供保留、批量求解、编辑器学习和冲突处理，均需要模型状态、目标和明确的保持范围。[AlphaEdit][alphaedit]、[EMMET][emmet]、[RLEdit][rledit]、[AlphaEdit+][alphaeditplus]

### 9.1 R17 语言读出实验的明确未通过项

已审阅的 R17 进展记录报告：12 项构造检查通过，8/8 个目标 greedy 输出满足要求；但 64 篇留出文章的平均 ΔNLL 约 +0.0110，尾部 CVaR 增量约 +0.0717，未满足不退化要求，最终策略为 `DENY_ALL`。KL 项约 0.00354，低于 0.01，并不能替代另外两个失败条件。[最新 PFT/HIA 增量][pftdelta]

该记录还包含 119 次手工梯度更新和 120 次评价。没有调用 autograd/backward，不等于没有梯度下降；另一成本对照中自动微分更快。完整固定特征读出逆解和可合并 QR 摘要则是另一类能力，应分开评价。

原生 F32 logits 的严格观察一致性检查也有失败：最大中心化残差约 1.01×10⁻⁵，首 128 行权重重构误差约 1.29×10⁻⁴，超过当时 10⁻⁴ 门限。这是观察、逆问题和浮点一致性层的结果，不应据此推断 HIA 的 F32 算术后端整体错误。以上 R17 数值属于该提交已有执行记录，本次审计核对了来源与含义，没有重跑语言模型编辑。

因此，直接权重构造已有可执行的局部成功，也保留了实际语言任务的泛化失败。下一步应分别优化可达性、正则选择、目标与保留样本质量，而不是把局部线性求解扩大为全模型免训练结论。

### 9.2 新增有限非线性 NDU 控制的准确范围

固定 `cd7b07de…` 增量已超出给定解析 U、Z 的示范：在一维周期状态、有限时间网格和三个动作上，求解未知价值 U、噪声系数 Z 与反馈表。方法采用受区间保护的隐式求根及向后动态规划；概率、真实条件协方差、根唯一性和单调门同时成立时，给出该有限模型的反馈最优性与根残差传播界。[最新 NDU 增量审阅][ndudelta]

保存的作者回执包含 256 个独立根对照、432 个导数对照，以及 8 状态、3 步、3 动作完整树的独立比较；本轮只读核对，没有再次执行。它可以为限定的 HCSN 控制问题提供监督目标和数值参照。该固定版本尚未接入真实 HCSN 状态、模态质量效用、资源动作与高维转移；将表格压缩成神经网络也需另计近似误差。这个进展没有把未知全模型权重转成解析直接解。

固定 `26686f18…` 随后已增加实际 HCSN 桥接。非 entropic 版本调用 SHA 绑定的 affine_coefficients 与 renewal_scan，生成五组 (K,B) 的输出表，再求未知 U、Z 和有限反馈策略，训练参数为 0。独立小动作树验证有限枚举；真实 Colab 输出表与解析参照的最大差约 1.67×10⁻¹⁵，全动作价值差约 1.44×10⁻¹⁵。这是已有的可执行有限控制接口，不能再概括为“尚无 HCSN–NDU 接通”。[最新有限桥接审阅][ndubridge]

另一 entropic 动态模型实际训练五个早期分配 logits：每次 300 步 Adam，再做最多 80 次 LBFGS，12/12 次通过预定比较，最大 oracle 价值差约 1.37×10⁻¹⁴。它明确使用 BP，单元物理参数、事件 law、初态和 readout 保持固定。两条桥接均使用既有 Erlang 特化的四个固定 renewal 过程，尚未集成本轮 HX/opposed/positive151，也不能把归一服务预算解释成物理算力或能耗优势。

该增量还补齐真正非正交创新基检查：Ξ′=ΞA 时，Σ′=ΔAᵀA、Z′=ZA⁻ᵀ；保持原风险效用须使用 ‖Z′Aᵀ‖。128 例中修正度量后的价值差约 1.11×10⁻¹⁶，直接沿用 ‖Z′‖ 则可改变价值约 0.110685。这说明参数场接口的坐标、协方差和风险度量必须一起绑定。有限反馈与五参数分配的成功，不等于一般高维随机网络或全模型权重已得到直接解。

### 9.3 条件矩 NDU 的新简化及计数限制

固定 `33b3ab1a…` 又给出特定完整创新 driver 的双矩表示。完整性使 Var(Y)=ZΣZᵀ；令 m=E[Y]、v=Var(Y)，H(u)=(1+Δρ)u+Δλ log cosh u；此处 ρ、λ、β 是 NDU 参数。声明的单步值为

\[
\mathcal T(Y)=H^{-1}\!\left[m+\Delta r-\beta\Delta\left(\sqrt{1+v/\Delta}-1\right)\right].
\]

在 Δ>0、ρ≥λ≥0、β≥0 下，H 严增，可直接求该值，无须为了这一标量结果建立完整创新坐标及协方差逆。但不完整基还有未投影的余项方差，把它直接换成全方差会改变原目标。已有 ROG CPU 的 128 例与反例记录，零训练，矩表示与独立求根最大差约 5.77×10⁻¹⁵；本轮只读核对。[条件矩增量审阅][momentndu]

可计算、凹性和单调性必须分别判断。该包给出全域和 osc(Y)≤D 域上的必要充分单调条件；保留 β=0.45 时全域条件失败、D=4 条件通过的反例。随机发放计数虽然有全部有限阶矩，其支持仍无界，不能令 M=T 或套用旧服务模型的 D=4。当 h>0、T>0 且 β>0 时，足够高的正计数尾部会使该特定矩效用的方向导数为负；不能仅凭两个矩可算就继承单调 Bellman 或有界 Hoeffding 结论。

### 9.4 对完整计数分布的 entropic 读出

对前述二态重复发放，有一个可以直接解析计算的非线性目标：Cη=log E[exp(η𝒩(T))]/η，η>0，η=0 取期望计数。常率 h、恢复率 ρᵣ=1/2、初始就绪概率 a₀ 下，令 δ=expm1(η)、s=h+ρᵣ、D=√(s²+4hρᵣδ)，则

\[
\lambda=\frac{2h\rho_r\delta}{D+s},\qquad
q=\frac{h\delta a_0-\lambda}{D},\qquad
\log M_T=\lambda T+\log\!\left[1+q(1-e^{-DT})\right].
\]

η≥0 时 q>−1/2，实数对数有定义。Jensen 与 Poisson 支配给 E[𝒩(T)]≤Cη≤T·expm1(η)/η；该结果包含所有可能的计数，没有截去高计数尾部，也没有用 exp(ηE[𝒩(T)]) 替代指数期望。η→0 时 Cη=E[𝒩(T)]+ηVar(𝒩(T))/2+O(η²)。[计数风险推导][countentropic]

分段常输入使用同一 η 时，应传播指数加权后的就绪概率 aη=E[exp(η𝒩)1ready]/E[exp(η𝒩)] 及累计 logMGF。普通就绪均值没有保留所需相关性，不能把各段独立的风险直接相加。这个接口覆盖固定外生输入的完整计数分布；随机反馈、连续读出 ℬ 与计数的联合非线性目标，以及一般动态 NDU 仍需各自定义。

该分段接口随后已实际实现并完成独立资格。每段以入段 tilted-ready 代入上式 a₀，输出 logMGF 和新的 tilted-ready，后者按

$$
a_\eta^{\rm next}=\frac{a_\eta e^{-DT}+(\rho_r+\lambda a_\eta)(1-e^{-DT})/D}{1+q(1-e^{-DT})}
$$

传到下一段，同时累积初始 ready、共同 η、每段 h 与 T 的全部一阶导数。当前声明域为 h、初始 ready∈[0,1]，每段 T∈[0,1000]、η∈[0,8]、ρᵣ=0.5。风险值在 η=0 取计数均值；接口返回 logMGF／tilted-ready 的 Jacobian，风险标量本身没有额外 Jacobian。特别是风险对 η 在 0 处的右导数应为计数方差的一半。[分段风险源码与资格][countrisk]

1,550 项检查全部通过，对应 432 个主网格输入、72 个 80 位高精度子集输入和 5 个分段序列。值与局部 Jacobian 的最大逐分量缩放误差分别约 1.40×10⁻¹³、5.58×10⁻¹³，全序列 Jacobian 约 5.39×10⁻¹⁴。小时间正增量支路保留了最小约 2.5×10⁻³⁶ 的正 logMGF，高精度子集的非零量最大相对误差约 4.52×10⁻¹⁶；这补足了仅用绝对误差门无法识别的近零抵消问题。

错误地用普通 ready 串联，固定反例得到 logMGF 3.606102476；正确倾斜串联为 3.227187168，差 0.378915308。这直接表明，跨段必须传递风险倾斜后的状态，不能只累计各段均值或把普通概率当作新的风险初值。

早期 1,546/1,550 的失败记录保留。独立 80 位诊断定位到长段 F64 矩阵参考的精度及零时间参考的伪零问题；V2 对所有输入统一细分矩阵并以微分平方传播导数，零时间用生成元精确偏导，生产模型、冻结网格与原容差不变。最终本地资格约 3.66 秒，四份源码身份和 39 个旧材料均核对未变。它闭合了外生分段发放计数的一个完整非线性风险目标，尚不包含有限网络随机反馈、随机读出 B 与计数的联合效用或任意 NDU。[独立风险审阅][countriskreview]

## 十、HIA 与 Hepta Cell 分别承担什么

### 10.1 HIA：执行与复演条件

HIA 最直接的作用，是把连续数学模型落成具有明确数值类型、缓冲区所有权、输入范围、状态版本、故障恢复和成本记录的执行路径。它可以约束哪个候选真正进入运行，保证复演使用同一特征、参数和状态语义；目标标签、知识真伪和权重可识别性仍由上层问题决定。[HIA 接入要求][hia]

已连接的 `hepta.hia.program.direct-linux-x86_64.v1` 主要覆盖整数、布尔、缓冲区与所有权 ABI，该 profile 没有直接覆盖原 HX 的 exp/log/erf、SVD 和自动微分。另有后续独立浮点 profile，因此不能概括成“HIA 没有浮点能力”。已有 Q24 renewal 路径用预先生成的五个系数更新两个状态，具备局部不变域检查；但旧时间范围为 [0.05,1]，严格收缩约束不接纳 dt=0 的恒等映射或很慢的记忆模式。

接通本轮模型至少需要：主机 F64 生成真实 HX 特征与稳定系数；原生核支持恒等和近恒等更新；期望事件数具有独立的单位、累积范围与溢出处理；两种记忆端口分开声明；特征代际、时钟法则、参数、模式表和检查点一起绑定。旧表中的 Call/Risk 名称不能替代真实 HX 字段身份。

量化误差应按 eₖ₊₁≤qₖeₖ+εₖ 累积。若 qₖ=1，旧严格收缩下的稳态误差公式不能直接使用；Q24 阶梯映射也不具有 F64 原方程的普通导数。若采用直通估计，需要把它作为另一个近似训练规则评价。

还有一个直接关系到正谱权重的接口条件：positive151 的最小权重约 2.72094×10⁻⁸，而 Q24 的一步为 2⁻²⁴≈5.96046×10⁻⁸。若直接最近舍入编码这些权重，最小项会变成 0，原严格正性声明不能原样继承。这是条件算术推算，没有声称现有 HIA 已这样量化。接入时应保留 F64 或更高分辨率，或者重新分析量化后的非负性、总质量、核误差和两个锚点；Temporal 状态改用 Q61 不等于权重库已经获得同一资格。[正权重构造][analytic]

本轮随后给出独立的 Q48 参考修复：以最终 151 个 F64 正权重的精确有理数值为输入，先归一化，再按最大余数法分配整数质量。精度 p=48 由 151·2⁻ᵖ<10⁻¹² 预先决定，没有搜索精度。输出整数权重之和严格等于 2⁴⁸，最小整数为 7,658,771；相对原 F64 权重的精确 L1 扰动为 1.278×10⁻¹³，上界为 5.367×10⁻¹³。率保持不变时，这个 L1 界同时控制全部 t≥0 的核绝对扰动。[Q48 算术参考与结果][q48]

195 项实际检查全部通过，两个旧锚点的 F64 最大漂移约 2.33×10⁻¹⁵，Q24 最近舍入对照确有两项正权重变成零。Q61 状态在 |Xⱼ|≤2⁶⁴ 范围内的整数加权和满足绝对值≤2¹¹²，171 个聚合案例与独立 Fraction 点积及舍入一致，覆盖该上界。该结果完成固定权重表示和聚合算术的参考闭合；指数率、指数函数、连续动态和 HIA native 执行仍须分别处理。末端 Q24 投影按实际规则另计误差：最近舍入至多半步，向零截断小于一步。

最新 R17 记录报告一组软件 F64 GEMM 从 247.189 秒降到 195.965 秒，201,216 个输出逐字节一致；独立 SSE2 profile 有 7,696 个正向比较、199 个拒绝样例以及 ABI 检查。其范围是有限 F32 值精确提升为 F64、K≤128、指定非融合乘加次序。该结果说明特定执行层有进展，尚不能推出通用原生 F32 全模型训练加速或完整词表硬件优势。[最新 HIA 记录核对][pftdelta]

后续固定 `26686f18…` 已把 Temporal V2 的完整 limb 核落实为一函数、7 基本块、421 条静态 Core 指令和 102 轮除法，并通过 Core admission。服务经 hia-direct 构建了 30,112 字节 shared ELF，机器代码 17,227 字节，frame 4,128 字节；未调用 C/Rust/LLVM codegen，实际使用链接器。这已超出早期设计文稿。[完整 limb 执行记录][hialimbs]

完成范围仍需按实际 gate 区分：行为等价回执仅为同一 canonical Core 的自反性；encoding 检查来自同一实现重派生字节。独立 lowering refinement 对 borrowed-byte 入口返回 unsupported，evaluate 因缺少该 required claim 拒绝。512 条向量是已准备数据，实际 native 执行和比较通过均为 0。数值源码、构建与资格执行是不同完成条件；后续需要补齐对应入口、循环和机器语义的独立验证，不能删除门限来冒充接通。

另一个固定 `f037cdc0…` 的四项 u32 预算守卫已完成真实 native 功能资格及声明标量无环 profile 的条件精化。283 个唯一案例中，同一 13,720 字节 ELF 的两侧各通过 51 个正常返回和 232 个预期 abort，共 566 次调用。结果为 unchanged、未 adopt，没有优化净收益；原预算超时及减法改写的等价性 unknown 均保留。[预算守卫独立审阅][hiabudget]

该守卫只检查四项开销总和是否超出一个 u32 预算，不记录跨调用余额，也不证明逻辑量子等于耗时、能耗或显存。调用者仍须正确结转预算并执行 HCSN 参数域、NDU 单调门等模型约束。它的原生成功不能替代 Temporal borrowed 核或浮点 HX/记忆计算图各自的资格。

### 10.2 Cell：类型化持久状态与“干细胞”能力的距离

较早固定 `caa24109…` 的 25 个 neuron 文件把 `CellKernelV1`、`CellCheckpointV1` 及 `K::Checkpoint` 贯穿 owner 请求、状态、准入、候选与复演。默认 Sparse 核继续存在，该版本新增 TemporalTraceV1 和冻结分区的混合分发；7 个 family、11 个 role、17 个允许绑定中，Communication 已明确列出。[该版本 Cell 核对][cell]

提交校验比较完整检查点，恢复不重跑模型，类型错误和已有分区的非法换核会被拒绝；CJ03 的队列、预留、CAS、poison、丢失确认恢复和尾部修复约束继续保留。该提交已有回执为 348 通过、0 失败、0 跳过，相关宿主目标编译通过；本轮核对这些回执，未再执行整套 Cell 测试。17 个绑定是类型与调度许可，不能解释为 17 种已经学会的能力。

TemporalTraceV1 的量化反例需要与最新修复分开。V1 用整数更新 x′=trunc₀[(τx+Δt·d)/(τ+Δt)]；当 τ=86,400,000,000 微秒、Δt=1 微秒、x=0、d=2²⁴ 时，每次更新仍为零。后续固定 `613d138b…` 已实际引入 TemporalTrace V2：权威状态改用 Q61，比 Q24 增加 37 位，不再将 Q24 投影作为下一步状态，并用 i128 商余数分解避免乘积溢出。这闭合了原大驱动停滞和过快衰减的具体数值问题。[最新 V2 核对][cellv2]

在声明整数范围内，对同初始化、输入和时间步的未量化隐式 Euler，文稿给出内部误差≤0.628643 个 Q24 LSB、读出误差<1.629 LSB；连续时间离散化和闭环输入误差另计。已有作者回执包含 Colab CPU 的 53,822 个 Python 任意精度参考案例，以及有理序列和长程检查；Rust 的 361 项是七个二进制程序的总测试，包含既有测试，不能写成 361 个新 V2 测试。通过测试的冻结源码与后续格式等修改的最终源码身份分开记录，后者没有据此冒领一次重跑。

V1 数值身份保留，Temporal 仍默认 V1，V2 需显式选择，旧检查点不自动迁移。极小驱动下仍有多个固定点，不能说所有量化死区、严格收缩或唯一吸引子已闭合。该版本的 HIA 设计随后已有上一节所述完整核构建，原生资格仍未完成。

再后的 typed-history 增量新增两项真实持久历史回归，整套 neuron 测试达到 363 通过、0 跳过，三个直接消费者检查通过；这不是 363 项全新的 V2 测试。fix/fmt 仅改变新测试文件排版，之后未再次测试，测试源码与最终源码身份继续分别记录。[持久历史执行记录][typedhistory]

固定 `f49b329c…` 又把不可变更新提案入口泛化到 typed kernel，使 V2、role-bound 和 mixed owner 可以复用既有身份、代数、预算、可训练 mask 与候选准入检查。新增三类测试源码比较提案前后及 reopen 后的持久镜像，特别保护 Q61 小数状态；测试 learner 返回预设合成候选，不是实际训练器。本轮核对三份源码及 Git 身份，未取得新增测试的独立执行回执，故不增加上述 363 项通过计数。该入口仍只返回候选，不安装或自动采用权重。[typed 更新源码增量][typedupdate]

专用 MEM owner、split/CJ04、decision-input 与 Agentd typed policy 的完整连接仍有缺口；typed Cell 普通宿主端到端的自然语言、图像和行动编解码集成，以及全宽 HCSN stem provider，也未由这些回执证明。最近端到端目标应是一个真实 PRED+MEM 场景：带时间戳的输入、跨长间隔记忆、来源绑定、状态恢复、冲突更新和独立任务评价。这比扩大类型数量更能判断 Cell 是否已获得可用的持续能力。

## 十一、距原目标尚需闭合的具体问题

本轮完成了可实施的组成部分和若干原先缺失的条件，但原目标包含新的神经动力学、训练方法、基础能力和运行系统，必须分别满足各自的完成标准。

| 尚未闭合的问题 | 当前已有基础 | 可判定的闭合条件 |
|---|---|---|
| 原 HX 更大的参数域 | 两条全局充分条件、28 个准入 profiles | 为 13 个域外或数值未决样例逐一给出其他证明或反例；不能只放宽准入阈值 |
| 金融首达/reset 与生理验证 | 原极性与相反极性、非爆炸随机发放、精确线性均值解释 | 完成所选动边界与膜电位 reset 的方程及事件导数；接入采样执行，并以数据验证兴奋/恢复行为 |
| 跨层闭环 | 外生输入收缩、显式小增益条件和随机过程的矩接口 | 验证确定网络反馈增益；处理有限随机互联的相关项与非线性目标，检查稳定条件是否限制表示能力 |
| 当前模型与 NDU 集成 | 旧 affine HCSN 的有限 U/Z/反馈求解、五参数 BP 分配，以及外生分段计数熵风险 | 接入本轮 HX/opposed/正谱模块与真实效用，扩展多期高维控制；单独计入近似与训练成本 |
| 自适应长记忆与量化实现 | 正谱常值更新、Q48 权重与 V2 状态；单一前缀探针有 lag 256 影响 | 持续输入下的自适应压缩、慢模式量化误差、检查点复演和总成本共同成立 |
| 语义直接编辑 | 固定 H 的可达逆解、保留与实际候选检查 | 原始数据上获得目标与特征；独立留出不退化；上游变化后重验；完整计入观察、求解与保留成本 |
| 同质量计算优势 | 局部 CPU 构造、历史 HAR 与单 seed 字节试跑 | 同数据、容量、质量门限、设备和预算，比较 SNN、GRU、Transformer、现代 SSM；计入训练与推理能耗 |
| HIA/Cell 端到端 | 类型化持久回归、V2 Core/ELF 构建及部分浮点执行 | 真实 HX 字段身份、内存/时钟/模式绑定、MEM owner、调度、故障恢复和任务质量贯通 |

优先实验应保持问题有限、结果可判定。先在不规则时间输入和长延迟记忆任务上固定 HX 特征，比较全参数训练、固定骨干直接读出与同规模 SSM；验证集决定正则与模式数，新的测试集只用于最终比较。随后把通过的模型接入 PRED+MEM 垂直场景，测量完整成本、恢复一致性和任务质量。语言或多模态扩展应从已训练编码器上的受控读出开始，再用实验证明是否值得放开上游参数。

若选择真正的自由边界神经元路线，则应另立方程与数据身份。金融收益函数可提供结构先验；兴奋、恢复、适应和 reset 的生理含义来自新模型定义，不能由术语类比直接获得。对不可达目标、保留空间耗尽或留出退化，拒绝候选是模型的一部分；它使下一次改进能定位到可改变的条件。

## 十二、交付与复现入口

本轮源码、证明、原始结果、失败控制、独立审阅和图表来源已纳入固定远端。[科学快照][science]为 `67d1d8a964d60d55c5470eb892e291830b723748`，对应本轮 32 个成功发布阶段、181 个唯一交付文件，全部 Git blob 已从远端读回匹配；其中包含已接受的联合外生性修正。该计数冻结于最终索引和本报告副本发布之前，避免把文稿自身纳入其引用的快照。后续入口和发布记录分别见 [HCSN Rollover/theta 审计目录][entry]与[远端交付记录][delivery]。

交付包含三幅科学图。第一幅展示真实 HX 通道、原同向 renewal 状态、正谱记忆和原未正则编辑失败；第二幅展示固定验证选择的结果，训练、验证和新留出统一使用 MSE。第三幅展示新解析编译在固定 2,002 点上的绝对误差，以及同一率库上的全部 151 个正权重和两个质量转移节点；实数界、F64 残差及长尾限制分别标注。三图均来自封存源码或数组，新结果没有替换旧失败事实。相反极性变体另有独立目录与结果。[图表与来源][figures]

当前成果可以作为下一轮可复现研究和工程接入的起点。尚未满足的条件在上表保留；执行时长、参数规模和调用次数均不代替数学、任务质量与实际成本证据。

## 主要一手文献与固定来源

金融建模依据为 He 与 Xiong（2012），*Rollover Risk and Credit Risk*，*Journal of Finance* 67(2):391–430，[作者正式版][hxpaper]，[DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)。事件梯度采用 Wunderlich 与 Pehle（2021）的 [EventProp][eventprop] 作为已存在方法的参照。状态空间对照依据 [S4][s4]、[Mamba][mamba] 与 [Mamba-2][mamba2] 的作者论文；编辑方法依据 [AlphaEdit][alphaedit]、[EMMET][emmet]、[RLEdit][rledit] 与 [AlphaEdit+][alphaeditplus] 的正式会议来源。本文只借用这些文献的机制和适用条件，没有把其作者的性能数字作为 HCSN 结果。

代码、推导和本轮结果均在正文就近链接至固定提交。历史结果保留历史提交；最新增量的审阅文件记录它们各自的源码身份及未复跑范围。科学图是方法与审计结果说明，不能替代任务性能基准。

[entry]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229
[hx]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/hx_renewal_20261229
[memory]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/theta_memory_20261229
[hxreadout]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/hx_readout_20261229
[selection]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/theta_edit_selection_20261229
[math]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md
[census]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/coverage/CURRENT_CENSUS_SUMMARY.md
[hxpaper]: https://www.princeton.edu/~wxiong/papers/rollover.pdf
[hxkernel]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py
[eventprop]: https://www.nature.com/articles/s41598-021-91786-z
[hxresults]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/hx_renewal_20261229/RESULTS.local.json
[thetadelta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/THETA_MAIN_DELTA_ZH.md
[editor]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/sequential_preserved_edit_20261227
[inverse]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1301606207b80cc445290ab14850603a9cb3af2a/tools/parameter_field/observable_readout.py
[hxreadoutresults]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/hx_readout_20261229/RESULTS.local.json
[memoryresults]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/theta_memory_20261229/RESULTS.local.json
[selectionreview]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/SELECTION_INDEPENDENT_REVIEW_20261229.md
[longfix]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1466940fc26191200410096cf40a2a9f9c02e963
[torch]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/torch_qualification
[s4]: https://openreview.net/pdf?id=uYLFoz1vlAC
[mamba]: https://proceedings.colm.cc/paper_files/paper/2024/hash/12564fe3900e4e2cefb52d4b4ad40625-Abstract-Conference.html
[mamba2]: https://proceedings.mlr.press/v235/dao24a.html
[har]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_rollover_review_20261228/HAR_RESULT_ZH.md
[pft]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/THETA_PFT_AUDIT_ZH.md
[pftdelta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_PFT_HIA_ADDENDUM_ZH.md
[alphaedit]: https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html
[emmet]: https://aclanthology.org/2024.findings-emnlp.903/
[rledit]: https://proceedings.mlr.press/v267/li25an.html
[alphaeditplus]: https://aclanthology.org/2026.findings-acl.728/
[hia]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/HIA_INTEGRATION_REQUIREMENTS.md
[cell]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_CELL_DELTA_ZH.md
[delivery]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/GIT_DELIVERY.json
[figures]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/figures

[analytic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/analytic_target_20261229/README.md
[analyticproof]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/ANALYTIC_TARGET_POSITIVITY_ZH.md
[opposed]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/hx_opposed_20261229/README.md
[ciportability]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/research/hcsn_rollover_theta_20261229/ci_qualification/CI_PORTABILITY_REVIEW_ZH.md
[ndudelta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_NDU_DELTA_ZH.md
[cellv2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_CELL_V2_DELTA_ZH.md
[stochmemory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/STOCHASTIC_MEMORY_BOUND_ZH.md
[spikelift]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md
[textpilot]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/ndu_portfolio_continuation_20261229/natural_inputs/README_ZH.md
[hialimbs]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/cell_system_review_20261229/temporal_v2/hia/EXECUTION.md
[typedhistory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/cell_system_review_20261229/typed_history/VALIDATION_RESULT.json
[ndubridge]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_NDU_BRIDGE_DELTA_ZH.md
[cloudthree]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/cloud_three_qualification/README.md
[momentndu]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_MOMENT_NDU_DELTA_ZH.md
[hiabudget]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md
[countentropic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md
[cisuccess]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/ci_qualification/SUCCESS_CI_REVIEW_ZH.md
[analyticcloud]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/README.md

[memoryprobe]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_MEMORY_PROBE_DELTA_ZH.md
[q48]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/positive_weight_q48_20261229/README.md

[typedupdate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/LATEST_TYPED_UPDATE_DELTA_ZH.md

[countrisk]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/tools/hcsn/renewal_risk_20261229/README.md
[countriskreview]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/INDEPENDENT_RENEWAL_RISK_REVIEW_ZH.md

[science]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229
