# 两阶段递归 reference：规范时序与证据范围复核

这是对未执行候选的数学/源码复核，不是新门或实际数值结果。不修改 core abaa899a0e42b568e3c0e8c27669eb43ce17fae5、verifier dd0176f4c01bcfa42ea6a0451959406af169eb00、协议48f9ab65bfaf7b5313f1cf905e03428b09765c78或固定五组。

## 1. 与实际原文的对应

实际原文身份：TrillionniumFoundation/NDU @ f44cdee08c20f5883f1bd8588245f11301326dd5，Neural_foundations__ECTA_/source/ECTA.tex blob b2a81d10ac2039d082c551361aca3b33cdc4995f。本次重新逐段核 main 539–562、600–619、1562–1575：条件效用定义含一般 y-dependent driver；离散Bellman的条件期望作用在 U_next+Δg(...,U_next) 上；连续normalized adjoint含g_y p和D=exp(∫g_y)。

hepta-private-ci main 8e49e8b6d8ce994d898e19e336b2aa9c6884374c 的 NDU_FBSDE_SPEC（d7ecc62df03eb1cf9456787b5cc7d916c414b258）53–88、145–162同样区分该Euler算子、条件信息、U/Z与参数梯度。recursive.rs e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d 仍是零噪声Q32线性折扣实现；本reference不声称执行或取代该Rust路径。

本门用给定随机策略的平均替代原文的max，是有限策略评价与局部参数更新合同，不是在门中求解原文全控制类最优值。

## 2. 明确的信息时序

H0是A抽样前信息；A抽样后，先观察A和c0(A)，再通过K转移到S。H1包含A、已实现c0和S，处于B抽样前；B随后抽样，c1(S,B)已知，再通过L得到T与固定G(S,T)。本模型未来law/fee/G仅依赖S，故H1上的未来条件值可以写成v_S；这是一项由固定有限模型直接给出的Markov充分性，不能借此证明现实encoder充分。

Q0a、Qsb是已知当前action后的条件值。v_s和J是action抽样前的平均。可把action揭示写成额外零时长、零driver的决策节点；每个带费用/状态转移的physical节点才应用Δ=1 Euler更新。这样不会把尚未采样的随机action冒称当前filtration已知的确定控制，也不需要把独立policy随机化宣称为NF常数可逆Brownian实现。

具体顺序为
\[
Q_{sb}=-c_{1,sb}+E[F(G)\mid s,b],\quad
v_s=E[Q_{sB}\mid s],\quad
Q_{0a}=-c_{0a}+E[F(v_S)\mid a],\quad J=E[Q_{0A}].
\]
这里F(v_S)是先完成给定S的后续条件评价再聚合。没有F(E G)替代E F(G)，没有把16条路径的静态现金均值当J，也没有给policy未来T/G特征。完整枚举未来输出仅用于离线已知有限law的评价。

## 3. 哪些是一般有限递推的代数链式法则

在共同有限support上，假设K和g固定、策略可微且正，projection未激活。记
\[
W_k(h,a,h')=V_{k+1}(h')+\Delta_k g(h,a,V_{k+1}(h')),
\quad Q_k(h,a)=E_{K_a}[W_k],
\quad V_k(h)=E_{\pi_\theta}[Q_k].
\]
直接微分有限和，无换积分极限问题：
\[
\nabla_\theta V_k
=E\!\left[
Q_k(h,A)\nabla_\theta\log\pi_\theta(A|h)
+\bigl(1+\Delta_k g_y(h,A,V_{k+1})\bigr)
 \nabla_\theta V_{k+1}
\,\middle|\,h\right].
\]
第二项是总导数；不能把critic/value冻结后仍称完整trajectory梯度。逐层展开产生前面各节点的Jacobian乘积；这就是有限反向adjoint。乘子在当前参数处取值，求一阶导数时不再额外对乘子求一次导，额外项属于二阶导。

若K、driver或终端也依赖θ，必须另加对应law score、driver显式偏导、terminal/path敏感度；若状态表示本身变化，还要声明合法pathwise或共同law导数。本门没有自动覆盖这些项。若p=p(ω)仅通过固定状态特征输出三个概率，则额外应用Jacobian转置 \(\nabla_\omega J=(D_\omega p)^\top\nabla_pJ\)。本门实际候选直接在p坐标，不执行neural encoder或网络权重更新。

当前两阶段模型因此有
\[
\mu_s=\sum_a\pi_0(a)K_{as},\quad
\lambda_s=\mu_sF'(v_s),\quad
\nabla_pJ=(Q_{01}-Q_{00},\,\lambda_0d_0,\,\lambda_1d_1).
\]
以完整law重组第一步score×Q0A和第二步score×F'(v_s)Qsb，是同一个导数，不是另一个期望目标。可减去仅依赖该action之前信息的baseline；不能用action相关未来结果任意充当无偏baseline。

连续 \(D=\exp(\int g_y)\) 与离散 \(1+\Delta g_y\) 因子有关，但在固定Δ=1绝不相等。当前不证明网格极限、连续variational equation或其梯度收敛。

## 4. 哪些结论仅属于这一个固定模型

q的C¹延拓与全局Lip2、g的y-Lip1/2、F'∈[1/2,3/4]是该具体driver的解析性质。两行Q、v范围、root严格在(0,1)、d0=9/64和d1=−23/128都由冻结G/K/L/fees精确推出。

漏g_y对照的定义是把整个F'改为1，包括遗漏线性折扣和非线性部分。它没有改变forward。两个下游误差严格非零，root直接策略项不变。即便另一个实现只保留常数β而遗漏−v_s/4，也会不等于这里的完整adjoint；本门没有新增那个第三候选。

初始p=(1/2,1/3,2/3)时，手工解析导数为
\[
\nabla_pJ=\left(
-\frac{593401}{37748736},
\frac{3123}{65536},
-\frac{94139}{1572864}
\right).
\]
遗漏g_y的两个下游坐标是9/128和−23/256。以上是解析推导的预期量，不是已取得的运行输出；verifier实际采用独立多项式系数微分而不硬编码这些答案。

正确的1/64步候选有严格上升下界。令下游概率坐标为s+1，则
\[
H_{00}=0,\qquad
H_{0,s+1}=H_{s+1,0}=(K_{1s}-K_{0s})F'(v_s)d_s,\qquad
H_{s+1,s+1}=\mu_sF''(v_s)d_s^2,\qquad H_{12}=H_{21}=0.
\]
全概率盒内 \(|K_{1s}-K_{0s}|=1/2,\ |F'|\le3/4,\ |d_s|<1/4,\ \mu_s\le1,\ |F''|=1/4\)。所以根行绝对行和≤3/16，两下游行各≤3/32+1/64=7/64；H对称，故其二范数≤最大绝对行和≤3/16<1。这给出所用的保守梯度Lipschitz常数1，无须仅凭数值Hessian估计。初始各坐标距边界≥1/12，而正确及故意错误梯度各坐标绝对值<1，1/64步及整段仍在盒内。于是精确Taylor积分余项给
\[
J(p+h\nabla J)-J(p)\ge h(1-h/2)\|\nabla J\|_2^2>0,\qquad h=1/64.
\]
此结论不表示一般NDU单步SGD必然改善，也不表示故意错误梯度的候选一定下降。程序既不选择两个候选中较好者，也不部署任何候选。

静态cash R与J的恒等式 ER−J=βαEG²+αEv_S²仅针对该构造；结合这一个域的质量/范围界与Hoeffding得到
\[
CE_1(R)-J\ge10029/524288>0.
\]
它证明固定η=1的明确对照目标不同；不声称任意静态表示都不可能、所有η均严格分离或任意driver都有同一个常数。

## 5. 验证输出应如何表述

| 输出 | 准确范围 |
|---|---|
| 精确Fraction相等/不等式 | 该有限模型、固定域与声明算术中的代数事实；源码的实际符合性仍待唯一门 |
| 7变量系数oracle/28导数、64history | 对四policy的独立实现核对；未宣称遍历整个连续概率盒 |
| Richardson精确相等 | 每坐标次数≤4且固定内点的代数性质；不是通用数值FD误差定理 |
| Decimal80/120、12logitFD、CE比较 | 固定阈值的工程一致性检查；没有区间证明或统计置信含义 |
| 正确/错误各一次候选 | 有限三概率的纯算术proposal，不是随机训练、策略选优或自然质量收益 |
| 完整五组通过（将来若取得） | 只通过声明的stdlib finite-recursion工程合同，不升级为Rust/HIA/连续BSDE/encoder/媒体或泛化证据 |

新门不估计Z或协方差；g没有z依赖，有限条件和已知，故无需把Z回归冒当参数梯度。连续嵌入仍需要合适filtration/martingale表示、可积性、前向近似、时间尺度、条件期望一致性、稳定比较、网格收敛及导数的一致可积控制；jump解释与Brownian光滑定理须分别准入。
