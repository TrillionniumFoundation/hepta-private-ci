# 历史维数、读出维数与联合零空间扰动：独立审阅

审阅对象为 `DERIVATION.zh-CN.md`，11,539 字节，SHA-256 `28a8eba05bd7a793dfd901f33bc8e242137811118bc52818f0b4b01ff44ea81d`。源方程按 Git ref `60f4d38498221be8083edd5e7ab19b8c7fcc8de8` 的 `scripts/hepta_pred1/models.py` 与 `scripts/hepta_cells/cfc.py` 核对。没有修改该推导、产品、已冻结的CD包或原始结果，没有导入模型、计算新forward/BPTT/Adam或提交远端任务。

## 结论与必要澄清

**主要代数成立。** diagonal两步历史的Jacobian满秩命题、固定action查询的rank≤5限制、联合CD/JE函数保持、交叉梯度项、共同/反对称坐标下的矩阵分块及1/4+L/12异号余量，均与原源码的行向量方程一致。

需要在主文写明确三点，前两点会影响结论的适用条件：

1. 式(8)不能只由“B是J的任意右逆”推出。应明确C/J为每列恰一个1且每行至少一个1的复制矩阵，A=Cᵀ(CCᵀ)⁻¹，Q=JJᵀ，B=JᵀQ⁻¹。式(11)进一步用到了二复制下A=B=Cᵀ/2。
2. 即时多action的rank≤5结论要求action集合固定或外生；若查询策略只依赖此前head输出，同一sU′的状态也不能被该策略区分。但若查询者直接读取完整s并构造a(s)，action本身可以携带原来不可见的state分量，此时不能无条件写成Φ(sU′)。应把外部附加信息排除在这个head-readout命题之外。
3. Kᵢ使用“输出坐标为行、输入坐标为列”的Jacobian约定时，z=xW的坐标Jacobian是Wᵀ；其行向量微分写法为dz=dxW。式(5)中的det(W)²正确，不受这一转置澄清影响。

以下给出独立复核细节。

## 1. diagonal两步历史：可逆块证明

源diagonal recurrence为s⁺=αs+(1−α)tanh(xW+b)，没有其它时间门或隐藏的input混合。共同零初态下，两步展开恰为主文式(1)。按每个旧坐标的两个clone排列output，再按对应两个投影z₁ᵢ/z₂ᵢ排列input，cross-coordinate导数为0，因此Jacobian确实分成四个2×2块。

令r₊(z)=sech²(z+b₊)、r₋同理；对有限实数，它们严格为正。因为

\[
(\log(r_+/r_-))'=2[\tanh(z+b_-)-\tanh(z+b_+)],
\]

当b₊≠b₋时，此导数的符号在全实轴严格不变。因此z₁≠z₂意味着r₊(z₁)/r₋(z₁)≠r₊(z₂)/r₋(z₂)，主文式(4)的交叉乘积非零。α∈(0,1)保证前面的α(1−α)²不为0。没有把数值“不同”偷换为矩阵独立性；独立性来自这个严格比值判据。

从x到z的两个Wᵀ块均可逆，故组合8×8 Jacobian的绝对行列式为det(W)²乘四个块的绝对行列式。函数实解析，反函数定理适用，得到每个满足条件点附近的局部可微逆。

“四维可微bottleneck无法精确重现完整八维state函数”也成立：若d∘e精确重现该函数，链式法则给rank≤4，与已证rank8矛盾。它只排除声明的可微四维因子分解，不排除显式历史、外部记忆、更宽普通系统、有限集拟合或有误差的近似。

原源码接受的数值feature域与真实任务中可达feature域仍需区分：这个定理在R⁸输入历史的开放邻域上成立；若真实encoder只产生某个更低维或离散集合，不应直接给该数据流计8个可用连续自由方向。

## 2. 满秩与数值稳定性

2×2矩阵的奇异值乘积等于绝对行列式，因此σ_min=|det|/σ_max≥|det|/||K||F正确。右端可以极小；rank8并不提供一个固定可用精度。

主文关于bias差的描述还可写成显式上界。因|(sech²)'|≤2，第i块两行之差满足

\[
\|\mathrm{row}_+(K_i)-\mathrm{row}_-(K_i)\|_2
\le2(1-\alpha_i)|b_{i,+}-b_{i,-}|\sqrt{1+\alpha_i^2}.
\]

用单位左向量(1,−1)/√2即可得

\[
\sigma_{\min}(K_i)
\le\sqrt2(1-\alpha_i)|b_{i,+}-b_{i,-}|\sqrt{1+\alpha_i^2}.
\]

这说明bias分化很小时新方向可任意脆弱；它不是声称达到该上界或保证某个浮点分辨率。源码一次冷步的bias-gap最多约为2η，只能与具体W、投影分离、饱和程度和噪声尺度一起判断稳定性。不存在从“理论det非零”直接跳到“任务已可靠使用8维记忆”的依据。

## 3. rank-one D的即时读出限制

AUJ的秩等于U的秩：C(AUJ)B=U给出一个方向，乘积秩不等式给出另一个方向。因此rank(AUJ+D)≤rank(U)+1≤5，主文较弱的≤关系无误。

对固定action a，源head为tanh(sU′+aV′+b′)W′+c。所有state依赖均通过sU′，任意有限个固定action输出堆叠仍可微地因子化为Φ(sU′)，Jacobian秩≤5。softmax不能增加其秩。若action仅依赖此前同一head的输出，则sU′相同的两state有相同的查询/回复轨迹，可用归纳证明；分支处未必有Jacobian，因此宜将该版本表述为不可区分性，而非无条件的导数秩声明。

这个限制不覆盖新observation后的动态可观测性、其它直接读state的模块、state-dependent外部action oracle或后续Wh训练。一次零输入冷步中Wh梯度确实为featuresᵀq′=0，因此当步后矩阵不变，当前CD最小机制包应继续限定为clone bias/state分化。

## 4. 联合CD/JE映射与交叉项

在上述特定one-hot复制及平均右逆条件下，初始embedded state sC产生相同head preactivation的复制，tanh逐坐标可交换，故v′=vJ。JE=0和JB=I直接给(vJ)(BW+E)=vW。结合原recurrent复制归纳，这一实数初始函数保持对相同完整合法history/action成立；不是有限精度逐位相等或更新后保真。

q′的平均项可从Bᵀ=Q⁻¹J及r的复制逐项推出；q_EJᵀ=0来自J E=0和复制分组内r相同。于是

\[
q'U'^T=qU^TA^T+(qQ^{-1}J)D^T+q_ED^T.
\]

q_E经AUJ的项为0；DJᵀ=0使第二项为0，交叉q_EDᵀ却未被这些约束强制为0。因此“两个各自无效的方向可通过联合项产生新recurrent credit”是一个明确的代数命题，不能由D≠0或E≠0单独替代。

这里的E、D职责不同：固定当前head activation时，E rank1使δ→q_E的线性映射秩至多1；D rank4能改善state→head矩阵的结构秩，不等于单个当前loss独立激发了四个normal信用方向。r随history/action变化时，这个局部方向也可变化，不能把固定activation的rank1限制推广为整个训练轨迹的累计信用秩上限。

## 5. 联合构造的矩阵与实际BPTT因子

二复制下AUJ=(1/2)[U U;U U]、ρKKᵀ=ρ[I −I;−I I]。使用主文的对称正交P左右变换，前者为diag(U,0)，后者为diag(0,2ρI)，故式(11)及detU′=detU(2ρ)⁴严格成立。U与history输入矩阵Wx是不同矩阵；若同时使用两个充分条件，需要分别证明它们可逆。

冷fixture的head activation为0，r=1，原Wy第三列κ而前两列0。源coarsened loss在label0、零logits下给δ=(−2/3,1/3,1/3)。于是

\[
q_{\rm base,j}=\kappa/6=1/48,
\quad q_E=(-\gamma\mathbf1_4,+\gamma\mathbf1_4),
\quad q_ED^T=(-2\gamma\rho\mathbf1_4,+2\gamma\rho\mathbf1_4).
\]

每个共同项的绝对值≤8L/48=L/6，因此γ=1/8、ρ=1+L给出的异号余量为ρ/4−L/6=1/4+L/12，方向与主文一致。此处所有L/rho都仍是理想实数；若未来落成binary64代码，要像当前CD包一样核rho−L的精确dyadic差与参数加法舍入。

原单零输入BPTT的recurrent参数因子为：

| kernel | 非零recurrent梯度 | 需保持的条件 |
| --- | --- | --- |
| GRU | g_bn=σ(−1)λ′ | 构造器bz=−1，零input/previous，n=0；不能误用1/2 |
| diagonal-SSM | g_bx=(1−α)λ′ | 同时保持Wx/decay不更新；α∈(0,1) |
| CfC | g_bf1=g_bf2=λ′/2 | 零input/previous、bf1=bf2=0、raw dt=0、gate=1/2；不是Timed owner重放许可 |

Wh、Wy梯度为0，但bh/by通常更新，因而之后的输出函数无需保持旧值。冷m/v/step条件下原Adam含非零epsilon仍保持上述梯度的异号更新；warm moments不能沿用该符号证明。新联合D/E构造的实际norm、clip、浮点gap和成本没有被旧rank-one CD或JE结果验证。

## 6. 尚未证明的部分

此报告不把U′满秩升级为logits/probability对state的完整可观测性。每个单次3类概率输出的局部维数至多2；多action是否提供足够不同的方向要另外检查。有效history Jacobian、可读出Jacobian、其最小奇异值和任务效用是不同对象。

当前d=3的冻结CD包没有变动；本轮审阅的新增模型调用、优化步骤、远端提交和独立科学样本均为0。必要文字澄清已交根代理；任何后续新实验都需另有输入、数值门、强普通基线和完整成本记录，不能复用旧确认结果补上未验证的命题。
