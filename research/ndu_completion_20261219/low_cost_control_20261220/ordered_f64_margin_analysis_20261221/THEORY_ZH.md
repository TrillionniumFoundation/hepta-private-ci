# Ordered binary64：舍入误差、动作稳定性与策略值界

## 结论与范围

题设的逐列误差界成立：令

\[
A_j=\sum_{i=1}^{96}|x_iw_{ij}|+|b_j|,\quad
u=2^{-53},\quad\eta=2^{-1075},\quad
\gamma_{98}=\frac{98u}{1-98u},
\]

则

\[
|q_j-z_j|\le E_j:=\gamma_{98}A_j+
\frac{193\eta}{1-98u},\qquad
z_j=\sum_{i=1}^{96}x_iw_{ij}+b_j.
\]

这里98/193是有效的保守计数。固定共同合法菜单上，严格有理数margin判据可以保证ordered输出与exact-real affine的唯一argmax一致。对于两组logits的**精确实数softmax**，总变差满足 \(\mathrm{TV}\le\tanh(\operatorname{span}(q-z)/4)\)，从而得到不需要计算指数的Fraction上界。

这些结论不自动证明旧浮点softmax/clip/BLAS链的动作一致性，不把60个保存输入升级为所有历史保证，也不建立critic梯度、随机估计器无偏性或完整资源闭合。本次只有数学推导；没有读取新权重、历史数值或运行actor。

## 1. 算术前提与单步舍入模型

各输入x、w、b是有限binary64值，按其实际位模式解释为精确dyadic实数。对一个固定列，实际算术严格为

\[
p_i=\operatorname{RN}_{64}(x_iw_i),\quad
s_0=+0,\quad s_i=\operatorname{RN}_{64}(s_{i-1}+p_i),\quad
q=\operatorname{RN}_{64}(s_{96}+b).
\]

RN64指IEEE round-to-nearest ties-to-even，包含gradual underflow；不能启用把subnormal输入当0的DAZ，或把subnormal结果冲成0的FTZ。无FMA、重排、额外中间精度或不同舍入点。所有乘积、累加与最终输出的实际舍入结果有限。若运行契约只观察到status=0，仍须另由实现合同证明这些算术前提；“finite”本身不证明舍入模式或指令序列。

在这些条件下，对每个实际单步的精确实数输入y，有

\[
|\operatorname{RN}_{64}(y)-y|\le u|y|+\eta.
\]

证明：normal binade中相邻格点间距为 \(2^{e-52}\)，舍入距离至多其一半 \(2^{e-53}\le u|y|\)。subnormal区间间距为 \(2^{-1074}\)，所以舍入距离至多η。在最大有限数附近，假设舍入结果有限，排除了产生无穷大的溢出分支，剩余末尾半格仍满足同一估计。正负号对称，数值意义下的±0没有特殊误差。

因此每一步都可写成

\[
\operatorname{RN}_{64}(y)=y(1+\delta)+\epsilon,
\quad |\delta|\le u,\quad |\epsilon|\le\eta.
\]

这只是存在性的误差分解，不要求δ、ε本身能用binary64表示，也不声称它们是独立随机变量。normal步可取ε=0，subnormal步可取δ=0。

## 2. 98个相对因子与193个绝对扰动

记 \(a_i=x_iw_i\)，分别引入乘法、累加和末尾bias舍入误差：

\[
p_i=a_i(1+\alpha_i)+\epsilon_i,\quad
s_i=(s_{i-1}+p_i)(1+\beta_i)+\zeta_i,\quad
q=(s_{96}+b)(1+\theta)+\xi.
\]

全部相对误差的绝对值至多u，全部绝对误差的绝对值至多η。定义

\[
T_i=(1+\theta)\prod_{k=i}^{96}(1+\beta_k),\qquad
U_i=(1+\theta)\prod_{k=i+1}^{96}(1+\beta_k).
\]

直接展开而不重新安排实际执行顺序，得到数学恒等式

\[
q=\sum_i a_i(1+\alpha_i)T_i+b(1+\theta)
+\sum_i\epsilon_iT_i+\sum_i\zeta_iU_i+\xi.
\]

| 贡献 | 相对因子数上界 |
|---|---:|
| 原始乘积a_i的系数(1+α_i)T_i | 99−i，最多98 |
| 原始bias b的系数 | 1 |
| 乘法绝对扰动ε_i后续传播T_i | 98−i，最多97 |
| 加法绝对扰动ζ_i后续传播U_i | 97−i，最多96 |
| 最后绝对扰动ξ | 0 |

绝对扰动共有96个ε_i、96个ζ_i和1个ξ，合计193。没有把乘法绝对扰动再乘一次自身的α_i；ε_i在乘法舍入之后加入。

定义 \(\gamma_m=mu/(1-mu)\)。若 \(|\delta_k|\le u\) 且 \(mu<1\)，则

\[
\left|\prod_{k=1}^m(1+\delta_k)-1\right|\le\gamma_m.
\]

上侧用 \((1+u)^m\le(1-mu)^{-1}\)，下侧用Bernoulli不等式 \((1-u)^m\ge1-mu\) 即可。前一个上界也可逐项将有限二项式系数界为m的幂，再与几何级数比较。

于是每个a_i系数的偏离至多γ98，bias项的相对偏离至多u≤γ98。绝对扰动的放大因子至多 \((1+u)^{97}\le(1-98u)^{-1}\)。三角不等式给出题设E界。第一次加法RN(+0+p1)在数值意义上精确，因此计数略松。这不使98/193成为错误；为保持已声明合同，无须将界收紧。

**可计算性条件。** A、η、γ和margin必须用精确Fraction，或证明向外包住真值的算术计算。η=2^-1075不能先转为普通binary64常量，否则会成为0。A中的乘积是精确x_iw_i，不能无证明地用已经舍入的p_i替换。对有限q做q_a−q_j也须精确或保守处理；普通浮点减法及阈值向内舍入不能直接承担严格判据。

## 3. 唯一argmax稳定性

令S为两种计算共有的非空合法动作集合。若a∈S满足

\[
q_a-q_j>E_a+E_j\quad\text{对全部 }j\in S\setminus\{a\},
\]

则

\[
z_a-z_j\ge q_a-q_j-|q_a-z_a|-|q_j-z_j|>0.
\]

因此a同时是q与z在S上的唯一argmax。单动作菜单时结论平凡。等号不能替代严格大于；未通过判据只是结论不足，不是已经证明动作错误。

这个证明只比较同一x、w、b及同一菜单上的ordered affine与exact-real affine。另一条BLAS、温度、裁剪、概率舍入或argmax实现链，需要自己的误差和并列规则分析。signed zero的位模式相等也不由实数误差界推出。

### 可实现的96维消去反例

取全部x_i=1，列A的前三个权重为 \((1,2^{-53},-1)\)，其余为0，bias为0；列B全部权重为0、bias为 \(2^{-54}\)；列C全部权重为0、bias为−1。所有值均是精确F64 dyadic，所有中间结果有限。

RNE把 \(1+2^{-53}\) 这个中点舍入为1，随后减1得到0，所以

\[
q=(0,2^{-54},-1),\qquad z=(2^{-53},2^{-54},-1).
\]

ordered唯一赢家为B，exact-real唯一赢家为A。给定margin判据会拒绝这项过小的间隔。因此finite成功状态和固定顺序并不意味着无需误差间隔就自动保持赢家。此反例是符号推导，未运行actor。

## 4. Exact-real softmax的最紧span界

在同一非空有限合法菜单S上，令

\[
P_i=\frac{e^{z_i}}{\sum_{j\in S}e^{z_j}},\quad
Q_i=\frac{e^{q_i}}{\sum_{j\in S}e^{q_j}},\quad
d_i=q_i-z_i,\quad R=\max_i d_i-\min_i d_i.
\]

所有指数、归一化和概率在本节均为精确实数运算，约定 \(\mathrm{TV}(P,Q)=\tfrac12\sum_i|P_i-Q_i|\)。令m=min d、M=max d、C=E_P[e^d]。似然比L_i=Q_i/P_i=e^{d_i}/C满足

\[
\ell\le L_i\le h,\quad E_P L=1,\quad h/\ell=e^{M-m}=K=e^R.
\]

因此ℓ≤1≤h。对于R>0，正部函数的端点弦线给出

\[
\mathrm{TV}(P,Q)=E_P[(L-1)_+]
\le\frac{(1-\ell)(h-1)}{h-\ell}.
\]

代入h=Kℓ，并用 \(K\ell+1/\ell\ge2\sqrt K\)，得

\[
\mathrm{TV}(P,Q)\le
\frac{K+1-K\ell-1/\ell}{K-1}
\le\frac{\sqrt K-1}{\sqrt K+1}
=\tanh(R/4).
\]

R=0时d为共同常数，P=Q，结论仍成立。这也说明共同logit平移不应算作策略变化。

该界对实数softmax是紧的。取两动作z=(R/4,−R/4)、q=(−R/4,R/4)。令t=e^(R/2)，则P=(t,1)/(t+1)、Q=(1,t)/(t+1)，其TV恰为(t−1)/(t+1)=tanh(R/4)。不需要把局部似然比上界直接当成TV。

利用tanh(t)≤min(1,t)，得到纯有理数安全上界

\[
\mathrm{TV}(P,Q)\le\min(1,R/4)
\le\min(1,E_{\max}/2),\quad E_{\max}=\max_{i\in S}E_i,
\]

其中R≤2Emax。若用正温度τ的精确softmax，则相应界是 \(\tanh(R/(4\tau))\) 及 \(\min(1,E_{\max}/(2\tau))\)。不可以省略温度缩放；若还存在clip，必须分析实际送入softmax的两组logits，不能直接套用裁剪前的span。

### Exact-real softmax界不等于浮点softmax动作界

取两合法动作，全部权重为0，bias为(0,2^-54)，故ordered和real logits完全相同，且上一节严格margin判据通过。采用稳定softmax减最大值后，exp的两个输入是(−2^-54,0)。即便exp正确舍入为F64，exp(−2^-54)也因更靠近1而舍入为1；exp(0)=1。随后得到相同的F64概率(1/2,1/2)。若first-argmax取第一个，动作与exact-real softmax的第二个唯一赢家不同。

这是允许正确舍入exp的数学反例，不声称已运行当前库或观察到它必然这样返回。它证明“exact affine唯一赢家已保留”不足以推出“另一浮点概率管线的并列结果已保留”。

此外，任意小logit扰动也可能翻转deterministic greedy。前述消去反例中R=2^-53，精确softmax的TV很小，但两个greedy Dirac分布的TV为1。必须把随机softmax策略与greedy部署分开。

## 5. 从统一单步界到完整轨迹

设比较的两个过程有相同初始分布、相同生成/环境转移核与收益定义，仅动作策略不同。历史h包含决定下一菜单和转移所需的公共信息；在相同历史上必须使用相同合法动作空间。有限最大决策数为H，较早STOP的过程用相同吸收符号补齐。对每个k和所有可能在两过程同历史耦合中出现的h，预先有统一常数

\[
\mathrm{TV}(\pi_k(\cdot\mid h),\widetilde\pi_k(\cdot\mid h))\le\varepsilon_k\in[0,1].
\]

在历史仍相同时，对动作做最大耦合，使条件相同概率至少1−ε_k；动作相同时，使用共同转移核耦合出相同后继。逐步归纳得到全路径相同概率至少Π_k(1−ε_k)。由耦合不等式，

\[
\mathrm{TV}(P_{\mathrm{traj}},Q_{\mathrm{traj}})
\le1-\prod_{k=1}^{H}(1-\varepsilon_k)
\le\min\left(1,\sum_{k=1}^{H}\varepsilon_k\right).
\]

这是一个耦合存在性证明，不声称简单使用同一个随机seed就实现最大耦合。路径空间也不能无说明地包含“本来就不同的内部logit位模式”或方法特有运行时间；本节比较的是有共同转移含义的动作/生成轨迹。

统一性不可由60个保存输入推出。例如共同前缀以概率r>0进入一个未覆盖历史；在那里两策略给第二个动作的概率分别1/4和3/4，在全部已保存历史则完全相同。保存历史给出的TV全为0，完整轨迹TV仍是r/2。有限实数logits可实现这两个条件概率。经验上没有差异并不提供未覆盖历史的零误差界。

若生成器、菜单、实际预算扣费或状态形成方式也发生变化，它们造成的转移差异必须另行建模；仅比较相同输入上的actor logits不满足上面的共同核前提。

## 6. 有界收益、完整费用与未闭合事项

对两条轨迹律上的同一个有界可测J∈[L,U]，中心化后使用L1/TV关系即得

\[
|E_PJ-E_QJ|\le(U-L)\,\mathrm{TV}(P,Q).
\]

这没有额外的2倍因子。轨迹差的耦合界代入右侧即可。

若新旧实现费用不同，收益实际上是可积的J_P和J_Q两个函数，则必须保留额外项：

\[
E_QJ_Q-E_PJ_P=(E_QJ_P-E_PJ_P)+E_Q(J_Q-J_P).
\]

因此绝对差至多range(J_P)·TV+E_Q|J_Q−J_P|。例如 \(J_P=G-\lambda C_P\)、\(J_Q=G-\lambda C_Q\)，第二项就是新旧费用差的期望贡献。kernel自身、转换、guard、fallback、控制器、编译冷费和墙钟范围不能因生成轨迹相同而消失。若费用变化反过来改变合法菜单，共同转移/策略前提也须重核。

这些界约束指定目标的值，不自动约束导数。逻辑上，函数扰动ε·sin(θ/ε²)的幅度不超过ε，而其导数可达1/ε。值界不推出critic梯度误差、score项完整性、随机估计器可积性或无偏性；此处没有完成这些额外证明或实验。

## 7. 不可省略的舍入前提反例

1. **删除η会失败。** x=2^-1074、w=1/2，精确乘积η=2^-1075；RNE到+0，误差η，大于uη。
2. **FTZ会破坏同一界。** x=2^-1022、w=1/2，精确结果2^-1023可渐进表示；若冲成0，误差远大于u|xw|+η，输出仍有限。
3. **DAZ同样会失败。** x=2^-1023、w=2^1023，精确乘积1；若将subnormal输入当0，输出0，误差1，仍不能由finite状态排除。
4. **有界误差未通过margin不保证赢家。** 第3节的96维F64消去案例给出明确动作翻转；第4节另给出浮点softmax概率平局的反例。

以上均为符号证明或反例，不是新执行结果。后继源码审阅应保持这些前提和范围，不将此次文稿表述为真实actor全域或完整NDU系统已经通过资格。
