# 完整首层与读出联合扰动的严格全局必要上界

## 精确作用域

延续已审 R3 的 captured-feature-anchored 连续实数定义。uⱼ、hⱼ、zⱼ 是同一真实父 checkpoint 的 v3 捕获输入、post-GELU特征和price logit。w 是完整768项读出行的实数解释：基础F32 weight加原F32 B₃与A₃的精确实数乘积。原biased encoder与所有bias固定。

给定任意有限基点 aⱼ，令

\[
e_j(D)=g(a_j+Du_j)-g(a_j),\qquad
\bar z_j(D,v)=z_j+(w+v)^Te_j(D)+v^Th_j.
\]

D∈R⁷⁶⁸ˣ⁷⁶⁸为完整首层物理矩阵变化，v∈R⁷⁶⁸为读出行变化。基点a无需由数值SVD或额外模型forward取得；下面的全局界对所有a成立。D=v=0时回到原捕获z，因此本式不是自动等同于未经anchoring的理想网络或FP32程序。

此完整矩阵空间包含所有满足相同物理预算的首层rank-two子族（以及任意两组rank-two factors之差）。若连这个放松集合也不可能满足一个必要margin，子族也被排除。它不覆盖更大的预算、其他改变u的port、不同质量目标或整个模型的所有可能编辑。

## 联合项与交叉项

对正确选项y及竞争项k，设 ||D||F≤R₁、||v||₂≤R₃，g的逐元素全局Lipschitz常数为L。由均值定理、Euclidean范数、算子范数≤Frobenius范数及Cauchy–Schwarz，

\[
\begin{aligned}
\Delta\bar m
&=(w+v)^T(e_y-e_k)+v^T(h_y-h_k)\\
&\le (\|w\|_2+R_3)(\|e_y\|_2+\|e_k\|_2)
  +R_3\|h_y-h_k\|_2\\
&\le L R_1(\|w\|_2+R_3)
  (\|u_y\|_2+\|u_k\|_2)+R_3\|h_y-h_k\|_2.
\end{aligned}
\]

程序分别保留首层项 LR₁||w||₂S、读出项 R₃d、交叉项 LR₁R₃S，并用精确Fraction验证它们与合并公式相同，没有丢掉交叉项。

原profile给出每层系数cₗ=.005和全局系数cɡ=.0025。它们采用与原R3相同的binary64常数的精确实数解释，N₁、N₃、Nact来自原父保存的F64 norm_reference，逐项与head bundle一致。设G²=cɡ²(N₁+N₃+Nact)，则实际原球内必有

\[
\|D\|_F^2\le\min(c_\ell^2N_1,G^2),\qquad
\|v\|_2^2\le\min(c_\ell^2N_3,G^2).
\]

分别向外包围这两个半径得到R₁/R₃。矩形包围原联合球，可能松于联合二次约束，但有效用于排除。向外舍入是证明中的上包络，不修改原profile的接受预算。

忽略保护、action及其他额外质量约束只扩大允许集合；这里不使用保护标签，也不声称已执行保护/action复核。

## L=113/100的解析证明与有限有理核验

精确GELU为g(x)=xΦ(x)，有g′(x)=Φ(x)+xφ(x)，g″(x)=(2−x²)φ(x)。g′最大值位于√2；由g′(−x)=1−g′(x)，全局绝对导数最大值也取该正最大值。

令Mills ratio R(x)=(1−Φ(x))/φ(x)。它满足R′=xR−1。取

\[
P=x^5+14x^3+33x,\quad Q=x^6+15x^4+45x^2+15,\quad r=P/Q.
\]

精确多项式恒等式为

\[
xPQ-Q^2-P'Q+PQ'=-720.
\]

故E=R−r满足(Ee^(−x²/2))′=−720e^(−x²/2)/Q²<0。x>0时用尾积分中的t/x≥1可得R≤1/x，r∼1/x，所以无穷远的积分因子边界为0。向无穷远积分可得E(x)>0。程序用有理多项式算术核对上述−720恒等式。

在x=√2，P=65√2、Q=173，从而

\[
g'(\sqrt2)<1+\frac{108}{173e\sqrt\pi}.
\]

再使用精确Machin恒等式π=16atan(1/5)−4atan(1/239)和交错级数界，得到

\[
\pi>16(1/5-1/375)-4/239>(177/100)^2.
\]

Machin恒等式可直接由tan(4atan(1/5))=120/119及减角公式得到tan(4atan(1/5)−atan(1/239))=1；角在主分支内。另有正项级数e>Σₙ₌₀⁵1/n!=163/60。因此

\[
1+\frac{108}{173e\sqrt\pi}
<1+\frac{108}{173(163/60)(177/100)}
<113/100.
\]

程序用Fraction检查π下界、平方根下界和最后一个严格有理不等式，不计算erf、Gaussian尾积分或其他超越函数数值。

## 精确输入、向外范数与选pair规则

三个原NPZ和原terminal全字节SHA绑定；parent的feature binding、head binding和terminal baseline必须完全一致，并验证candidate/adapter、base/source/data、原extractor与admission receipt、profile及原norm_reference。F32/F64数值从NPY原字节解析，经Fraction.from_float无损转成有理数。没有NumPy、Torch、SVD或优化器参与。

对有理q≥0，以D₀=2⁴⁰和整数平方根求最小整数m，使m²≥qD₀²，返回m/D₀。程序再以整数/有理数验证上界平方≥q，且前一个网格值的平方<q。所有输入范数、物理半径及读出范数都向外包围；后续求和与乘法全部Fraction精确完成。

protocol在计算前冻结：每父遍历32个construction×6个竞争项，选择精确required gap最大的pair；相同gap保留最早字典序。目标margin采用原R3中binary64(.01−1e−5)的精确值。选择后重新从该pair的原F32 u/h和完整768项实数w构造上界，最终只比较有理gap分子的正号。没有用SVD秩或先前Jacobian结果作为证明前提。

严格正gap排除的是要求该pair满足目标margin的原球内anchored连续编辑集合。所有32样本margin都要通过的目标自然包含此必要条件。

## 尚未建立的外推

若要换成未经anchoring的理想实数后缀，固定输入u时令εⱼ=wᵀg(aⱼ)+b₃−zⱼ，qⱼ=g(aⱼ)−hⱼ，则理想后缀与anchored定义之差为εⱼ+vᵀqⱼ。因此至少还需严格包围

\[
|\varepsilon_y-\varepsilon_k|+R_3\|q_y-q_k\|_2.
\]

该误差小于严格gap时，才能把结论转移到这个固定输入的理想后缀。先前Jacobian中观测到的F64基点小误差不是有向包围，此处不拿来代替。若连encoder的理想输入也改变，还须另计输入差。

FP32整个程序另需原矩阵乘法、GELU实现、LoRA分支、相加/读出及候选factor实现的舍入界。只限制有效物理矩阵范数不自动约束各factor的中间数值或抵消误差；本报告不会排除所有FP32 factorization。扩大预算、改变其他port、改变目标也不在此排除范围。

## 执行、复用来源与维护限定

单次只读数学任务：CPU≤30s、wall≤60s、AS≤512MiB、一核/一线程，输入约5.01MB，结果≤1MiB。正常云资格尚未闭合时，主协调器明确允许此小型本地fallback；不启动模型或重跑98次encoder/Jacobian。源码、协议、SHA检查和本文均在执行前冻结；原始结果和stdout/stderr在同一个OS调用内归档。

有理读取、record与isqrt向外范数路线沿用已审R3 exact_joint_obstruction.py，原源码SHA215a50a8d4ffa18e82b1c7e2da762905a0c9668d43e41c005c9599c108603508；本版扩展为完整768维w、包含联合交叉项，并改为标准库读取NPY/NPZ。比较不依赖此前的任何SVD结果。

root对已执行Jacobian V2指出一项未来复用限定：旧PP参考谱的protection_would_reject只记录，未显式raise；联合Gram门与PP局部门并不相同。本次六个PP全正，故不影响已发生的V2结果。未来重用solver应单独恢复PP fail-closed门。本目录的严格有理比较不调用该solver；旧V2源码/hash和历史执行保持不变。
