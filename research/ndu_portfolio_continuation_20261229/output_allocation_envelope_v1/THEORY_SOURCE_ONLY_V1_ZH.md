# 最优输出配置与 HCSN 参数学习的包络梯度

状态：SOURCE ONLY。接续 output_allocation_semantics_source_v1、output_allocation_error_source_v1 与既有内容 NDU 梯度资格；未执行模型、求根、训练或质量实验。本文补充最优配置层的参数梯度、参数依赖硬约束及近似配置的梯度误差。

## 1. 固定可行集下的精确包络

θ 表示 encoder、HCSN 状态演化、decoder 或已声明转移律参数；a 是可实际执行的输出配置。固定共同 profile Δ>0、ρ>λ≥0、β≥0：
\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\quad
g=H^{-1},\quad C=[1+\Delta(\rho-\lambda)]^{-1}.
\]
由 H 的导数下界与两端极限，g 在实数上存在、严格递增且 C-Lipschitz。因此，对同一个、与 a 无关的 g，
\[
U_\theta^*=\max_{a\in A}g(F_\theta(a))=g(F_\theta^*),\qquad
F_\theta^*=\max_{a\in A}F_\theta(a).
\]
动作依赖的步长/profile不能未经证明使用这种预像最大化等价。

假设 A 为与 θ 无关的非空紧集；θ 在开域中；F 连续，参数偏导 \(\partial_\theta F\) 存在且联合连续。若 θ0 处全局最优配置唯一，记为 a*，则
\[
\nabla_\theta U_\theta^*|_{\theta_0}
=\frac{\partial_\theta F_{\theta_0}(a^*)}
 {1+\Delta\rho+\Delta\lambda\tanh U_{\theta_0}^*}. \tag{1}
\]
此结论不要求 A 凸，也不要求最优配置随 θ 可微；但要求使用全局最优配置，而非任意局部驻点。

证明：对 h→0，取 θ0+h 的最优配置 ah。任意收敛子列的极限由紧性和连续性在 θ0 达到最优，唯一性给 ah→a*。最优性给
\[
F_{\theta_0+h}(a^*)-F_{\theta_0}(a^*)
\le F_{\theta_0+h}^*-F_{\theta_0}^*
\le F_{\theta_0+h}(a_h)-F_{\theta_0}(a_h).
\]
联合连续参数偏导在紧邻域上给对 a 一致的一阶展开；两端均为
\(\partial_\theta F_{\theta_0}(a^*)^\top h+o(\|h\|)\)。
再对 g 求导即得(1)。约束边界最优点无需满足 \(\nabla_aF=0\)。

因此，外层目标恰为同一个最优 NDU 值时，可以在参数反传中固定最优 a*，同时保留 F 的全部内容、概率、费用和状态路径。固定 a* 不等于 detach encoder、初态、内部context、HCSN或decoder。若外层是另一种内容损失、动作函数或用户行为损失，需要重新求其总导数。

### 多个最优点

记 \(A^*(\theta_0)\) 为最优集。同样假设下，对方向 d，
\[
D_d^+U_{\theta_0}^*
=\frac{\max_{a\in A^*(\theta_0)}
 \partial_\theta F_{\theta_0}(a)^\top d}
 {1+\Delta\rho+\Delta\lambda\tanh U_{\theta_0}^*}. \tag{2}
\]
证明沿 θ0+td、t↓0 使用上述夹逼：下界对所有旧最优点取最大；新最优点的极限属于旧最优集，给相同上界。全部最优点参数梯度相同时最优值仍可微；否则不能把任意 tie-break 分支宣称为唯一梯度。加入熵或平滑最大化另定义了目标。

包络及参数化约束的一般背景见 Milgrom and Segal (2002, Econometrica)。上述紧集版本给出了直接证明，NDU分母来自本项目的H。

## 2. 共同场景中的内容与概率导数

固定 a。场景 j=1,…,n 的支持在参数邻域固定，可微概率 \(p_j(\theta)>0\)、\(\sum_jp_j=1\)，可微继续效用 \(y_j(\theta,a)\)。令
\[
\mu=\sum_jp_jy_j,\quad v=\sum_jp_j(y_j-\mu)^2,\quad
s=\sqrt{1+v/\Delta},\quad
F=\mu+\Delta r_\theta(a)-c_\theta(a)-\beta\Delta(s-1).
\]
c使用预像效用单位，r不重复计入已含在c中的成本。直接微分得
\[
\begin{aligned}
\partial_\theta F={}&
\sum_jp_j\left[1-\frac{\beta(y_j-\mu)}s\right]\partial_\theta y_j\\
&+\sum_j\left[y_j-\frac{\beta(y_j-\mu)^2}{2s}\right]\partial_\theta p_j
+\Delta\partial_\theta r-\partial_\theta c. \tag{3}
\end{aligned}
\]
证明：均值按乘积法则微分；利用 \(\sum_jp_j(y_j-\mu)=0\) 和 \(\sum_j\partial_\theta p_j=0\)，有
\[
\partial_\theta v=
2\sum_jp_j(y_j-\mu)\partial_\theta y_j+
\sum_j(y_j-\mu)^2\partial_\theta p_j.
\]
再用风险惩罚对v的导数β/(2s)。固定概率时概率项为零；概率变化时省略它一般改变了导数。若每个y都有同一个确定基值q0(θ)，其导数只计一次，因为第一行系数之和为1。

在共同域[-M,0]、βM≤1内，内容系数非负。除以(1)分母后的系数和为 \(g'(F)\le C\)。它们是场景继续值的梯度权重，不等同于可执行的多模态资源份额。

对HCSN，\(\partial_\theta y_j\) 包含真实encoder→初态、持久context、所有状态续接和decoder路径。局部initializer导数不能代替终端效用导数。已完成的旧内容资格使用固定.5初态并检验了实际内容图；它没有执行本稿的配置最优化。

## 3. 配置差距转化为最优参数梯度误差

额外假设 A 非空紧凸，当前θ的F在A仿射包的可行差方向为m-强凹，m>0，且可微。若真实可行ahat满足 \(F(a^*)-F(\widehat a)\le\eta\)，则
\[
\|\widehat a-a^*\|_2\le\sqrt{2\eta/m}. \tag{4}
\]
证明：约束一阶条件为 \(\nabla_aF(a^*)^\top(\widehat a-a^*)\le0\)，强凹不等式随即给目标差距至少为 \(m\|\widehat a-a^*\|_2^2/2\)。

记 \(J(a)=\partial_\theta F_\theta(a)\)，并有已建立的
\[
\|J(a)-J(b)\|_2\le L_{\theta a}\|a-b\|_2,\qquad
\sup_{a\in A}\|J(a)\|_2\le B_\theta.
\]
固定ahat的候选梯度为 \(G(\widehat a)=g'(F(\widehat a))J(\widehat a)\)。由
\[
|g'|\le C,\qquad
|g''|=\frac{\Delta\lambda\,\operatorname{sech}^2(g)}
 {H'(g)^3}\le\Delta\lambda C^3
\]
得到
\[
\|G(\widehat a)-\nabla_\theta U_\theta^*\|_2
\le C L_{\theta a}\sqrt{2\eta/m}
+\Delta\lambda C^3B_\theta\eta. \tag{5}
\]
证明把差拆成同一逆函数导数乘 \(J(\widehat a)-J(a^*)\)，及两个逆函数导数之差乘J(a*)；分别使用(4)和真实预像目标差距η。

若实际保存的uhat、Jhat还满足实数界
\[
|H(\widehat u)-F(\widehat a)|\le\tau,\qquad
\|\widehat J-J(\widehat a)\|_2\le\varepsilon_J,
\]
并使用精确的实数分母 \(\widehat G=\widehat J/H'(\widehat u)\)，则
\[
\|\widehat G-\nabla_\theta U_\theta^*\|_2
\le C\varepsilon_J+C L_{\theta a}\sqrt{2\eta/m}
+\Delta\lambda C^3B_\theta(\eta+\tau). \tag{6}
\]
额外根项由 \(|\widehat u-g(F(\widehat a))|\le C\tau\) 及 \(u\mapsto1/H'(u)\) 的 Lipschitz 常数ΔλC²给出；参数偏导误差项至多CεJ。这里τ是实数残差上界，含F、H评价误差；普通浮点残差准入并非自动满足该前提。

若实际分母Dhat有额外误差 \(|\widehat D-H'(\widehat u)|\le\varepsilon_D<1/C\)，且梯度改用Jhat/Dhat，则在(6)右端再加
\[
\frac{\varepsilon_D(B_\theta+\varepsilon_J)}
 {(1/C)(1/C-\varepsilon_D)}. \tag{7}
\]
这是同一Jhat除以两个正分母的直接差界。不得把局部有限差分一致自动当作εJ、εD的严格上界。

### 强凹常数的来源及退化情形

对联合份额预像
\[
F(a)=q_0+\mu^\top a+\Delta r_0-c(a)
-\beta\Delta\big(\sqrt{1+a^\top\Sigma a/\Delta}-1\big),
\]
若 c在可行差空间D上有强凸下界mc，且 \(\Sigma\) 在D上的最小Rayleigh商为σD≥0，则可取
\[
m=m_c+\frac{\beta\sigma_D}{s_{\max}^3},\qquad
s_{\max}=\sup_{a\in A}\sqrt{1+a^\top\Sigma a/\Delta}. \tag{8}
\]
这来自原稿的风险Hessian下界βΣ/s³，加上费用曲率。m>0才能使用(4)–(6)。协方差退化、β=0或无可行差方向时应分别处理；单点A的配置本来精确，无需引用正m。为了得到m而添加新正则项会改变目标，不能不计入版本与实际评价。

η必须是当前真实F的差距。若只掌握估计目标Fhat的求解差距ηhat与一致值误差ε，则可由前稿得到η≤2ε+ηhat，再代入(4)–(6)。但参数偏导误差εJ仍要单独建立。

值误差无法单独控制梯度误差。例如
\[
F_\theta(a)=-1-\tfrac m2a^2,\qquad
\widehat F_\theta(a)=F_\theta(a)+\varepsilon\sin(N\theta)
\]
在固定紧区间A上有统一值误差≤ε，θ=0时参数偏导误差却为εN，可任意大。取足够小的m、ε和有界A即可让相关值仍处于一个固定负值范围。故共同样本的目标值误差界，不自动成为学习梯度的泛化界；需要评价器/转移律导数的额外控制。

## 4. 参数依赖预算必须保留乘子项

若 \(A(\theta)=\{a:G(a,\theta)\le0,\ h(a,\theta)=0\}\)，将全部非负约束也纳入G。采用最大化的Lagrangian
\[
\mathcal L(a,\theta,\nu,\zeta)=F_\theta(a)-\nu^\top G(a,\theta)-\zeta^\top h(a,\theta),
\qquad \nu\ge0.
\]
在可微最优分支、KKT成立且活跃集合局部固定时，
\[
\nabla_\theta F_\theta^*
=\partial_\theta F(a^*,\theta)
-\nu^{*\top}\partial_\theta G(a^*,\theta)
-\zeta^{*\top}\partial_\theta h(a^*,\theta). \tag{9}
\]
证明：总导数中 \(\nabla_aF\, da^*/d\theta\) 由stationarity替换为约束导数项。对活跃约束和等式沿可行分支微分；非活跃乘子为零，得到(9)。然后除以H'(U*)得到NDU导数。这里不需要对乘子自身再加导数项。

一个可检查的光滑分支充分条件是：数据C²、活跃约束Jacobian满行秩、严格互补，以及Lagrangian Hessian在活跃约束切空间负定。对应KKT块矩阵
\[
\begin{pmatrix}\mathcal L_{aa}&-J^\top\\J&0\end{pmatrix}
\]
可逆：其零空间中的(v,w)满足Jv=0和 \(v^\top\mathcal L_{aa}v=0\)，故v=0；满行秩再给w=0。隐函数定理提供局部C¹ KKT分支；严格互补与原非活跃松弛保持其活跃集合。若F凹、G凸、h仿射，并且该分支满足全局最优条件，则它对应所需最优值。只有局部KKT分支时不能替代全局配置层。

缺少这些充分条件并不等于导数一定不存在；它意味着不能仅靠这条光滑分支论证断言存在。需要使用适当的方向导数或另行证明稳定性。

例如 \(F_\theta(a)=a-1\)、\(0\le a\le\theta\)、\(0<\theta<1/2\)，有 \(a^*=\theta\)、\(\partial_\theta F(a)=0\)，但 \(dF^*/d\theta=1\)。约束 \(G=a-\theta\le0\) 的乘子为1，(9)给 \(0-1(-1)=1\)。该例继续值均为负，可使用β=0的同一合法NDU profile。若对配置和预算一起stop-gradient，会漏掉真实学习信号。

## 5. 共同 profile 随参数变化时的扩展

若H也依赖θ，但对全部配置仍使用同一个严格递增 \(H_\theta\)，则仍先最大化F；在可微点，
\[
\nabla_\theta U_\theta^*
=\frac{\nabla_\theta F_\theta^*
-(\partial_\theta H_\theta)(U_\theta^*)}
 {(\partial_uH_\theta)(U_\theta^*)}. \tag{10}
\]
括号中的H参数导数保持u固定。对本profile，它等于
\[
u(\rho\,\partial_\theta\Delta+\Delta\,\partial_\theta\rho)
+\log\cosh u(\lambda\,\partial_\theta\Delta+\Delta\,\partial_\theta\lambda).
\]
β与Δ对风险项的影响还必须进入F的参数导数。第3节的定量误差式按固定profile证明；不能在profile变动后忽略额外导数而直接沿用。当前实际资格冻结效用profile，避免学习器通过改变评价尺度制造提升。

## 6. 从梯度界到一次真实学习更新

若同一外层最优值 \(V(\theta)=U_\theta^*\) 在更新线段上具有已建立的Lθ-Lipschitz梯度，且 \(\|\widehat G-\nabla V(\theta)\|_2\le e\)，则对正步长α、合法线段上的更新 \(\theta^+=\theta+\alpha\widehat G\)，
\[
V(\theta^+)-V(\theta)
\ge \alpha(1-L_\theta\alpha/2)\|\widehat G\|_2^2
-\alpha e\|\widehat G\|_2. \tag{11}
\]
证明使用光滑函数下界及
\(\nabla V(\theta)^\top\widehat G\ge\|\widehat G\|^2-e\|\widehat G\|\)。
当Lθ>0、0<α≤1/Lθ且 \(\|\widehat G\|>2e\)，右侧严格为正。Lθ=0时直接使用(11)。这是一次学习更新的条件性提升界，不是全局参数最优或无限自我改进定理。

本式要求真正建立Lθ、e及参数可行性；有限差分抽样或局部优化器停止量不能自动给这些常数。预算活跃集改变、rate/clip分支切换或未证明的转移律导数，均需纳入分析。也可以另以冻结任务与同一完整成本目标做实际候选比较，但不得把新目标、修改后的评价器或省略计算成本当成旧目标的提升。

可执行顺序如下：

1. 冻结共同任务、联合后继、质量单位、完整费用、资源可行集及模型generation；判断本状态是否满足可实现仿射配置假设。
2. 用实际求解器产生可行a及目标差距η；若只有估计目标，先使用统计/结构误差转为真实差距。离散执行舍入需另计误差。
3. 对真实内容图求(3)，保留初态、context、HCSN主体、decoder、概率与费用全部路径。固定A的精确全局配置使用(1)；参数依赖约束使用(9)或适当的非光滑分析。
4. 求解差距、根残差、Jacobian与分母误差分别记录。强凹及混合导数条件成立时用(6)–(7)；不成立时报告未取得该梯度界，不修改阈值掩盖。
5. 模型候选在新generation评价并采用。正在执行的owner episode继续绑定原模型与目标；参数更新不能静默改变已计费轨迹。训练和采用成本按既定合同另行计入。

HIA可承载精确owner/epoch/预算控制及其已支持的数值核；反传、线性子问题和误差计算需要逐算子资格。语言不代替联合数据、可实现动作或导数条件。当前内容梯度实测、初态资格和持久context原型各有各自范围，不因本稿成为已训练的全模态foundation model。

## 原始参考

Milgrom, P. and Segal, I. (2002). Envelope Theorems for Arbitrary Choice Sets. Econometrica 70(2), 583–601. DOI: 10.1111/1468-0262.00296. 作者原文：https://web.stanford.edu/~isegal/envelope.pdf 。本文使用标准包络背景，并给出所声明条件下的直接证明；(3)–(11)的具体NDU误差和学习接口以文中公式及假设为准。
