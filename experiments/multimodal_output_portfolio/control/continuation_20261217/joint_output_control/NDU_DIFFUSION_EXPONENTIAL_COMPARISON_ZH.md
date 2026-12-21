# 扩散型连续 NDU：指数变换、条件比较与精确熵效用子类

## 已得到的结果

对已推导的扩散型方程，在常数 \(0<\alpha\le1/2,\ \beta,\gamma\ge0\)、价值范围 \([0,1]\) 以及下述系数和边界条件下，可以消去二次梯度项，并证明相应变换方程的比较，从而得到这一连续控制子问题的至多一个有界连续粘性解。这里补的是连续方程的条件唯一性接口；当前固定两次修订、真实 codec、Q32 和共享参数实验仍按其原合同运行。

该推导还给出两个具体联系：第一，\(\beta=\gamma=0\) 时，连续扩散问题对应一个精确的指数确定性等价值控制问题；第二，有限步均值减方差与熵确定性等价在平滑扩散小步下有同一首阶生成元，但在有限强度大幅跳变下通常不同。

本文是静态数学推导，未执行模型、数值实例、求解器、HIA 或新的恢复作业。它不修改任何已冻结的 NDU profile、质量门、原点参数半径或未知执行状态。

## 1. 明确研究的连续方程

令
\[
 \mathcal L^a V=b^a(t,x)\cdot D V+
 \tfrac12\operatorname{tr}(\sigma^a(t,x)(\sigma^a(t,x))^\top D^2V).
\]
考虑
\[
 V_t+\sup_{a\in A}
 \{\mathcal L^aV-\alpha\|(\sigma^a)^\top D V\|^2
            -\beta V-\gamma V^3\}=0,\qquad 0\le V\le1.       \tag{1}
\]
其中 \(A\) 非空紧，\(\alpha,\beta,\gamma\) 为常数。风险的扩散矩阵必须与 \(\mathcal L^a\) 中的同一 \(\sigma^a\) 一致；若另用一个不匹配的风险矩阵，下面的消项不再成立。

比较部分取有限时限和有界开域 \(\Omega\)。假设 \(b,\sigma\) 关于 \((t,x,a)\) 连续，关于 x 一致 Lipschitz，并在闭域上一致有界。初值/终端和侧边界采用同一强 Dirichlet 意义，比较函数在相应抛物边界有序。这里不把状态约束、退化退出边界、反射或 reset 边界等同为强 Dirichlet；那些问题须另行核对。

(1) 来自前一份离散局部一致性证明：
\[
 F_h(u)=(1+\beta h)u+\gamma h u^3,\qquad
 F_h(R_h)=\mathbb E[X_h]-\alpha\operatorname{Var}(X_h).
\]
原固定 \(F(u)=9u/8+u^3/64\) 只是 h=1、beta=1/8、gamma=1/64 的一个参数对应，不是已经实现的 h 细化族。

## 2. 精确指数变换

记号约定：本稿 \(Z\) 仅为指数状态 \(Z_{\exp}\) 的局部简写，不表示 canonical HJB/BSDE 接口中的创新变量 \(Z^{\rm BSDE}\)。跨稿合并时指数状态统一改记 \(W\)，BSDE 创新仍用原 \(Z\)，公开分区保持 \(\mathcal P_\eta\)。

记 \(k=2\alpha\in(0,1]\)，令
\[
 Z=e^{-kV},\qquad \ell=e^{-k},\qquad \ell\le Z\le1.
\]
对光滑函数逐项计算：
\[
 V_t=-\frac{Z_t}{kZ},\qquad
 D V=-\frac{D Z}{kZ},\qquad
 D^2V=-\frac{D^2Z}{kZ}+\frac{D Z(D Z)^\top}{kZ^2}.
\]
于是
\[
 \mathcal L^a V-\alpha\|(\sigma^a)^\top D V\|^2
 =-\frac{\mathcal L^a Z}{kZ}.                              \tag{2}
\]
Hessian 项中的系数 \(1/(2k)\) 与风险项中的 \(\alpha/k^2=1/(2k)\) 正好抵消。

把 (1) 乘以负数 \(-kZ\)，sup 必须变成 inf。所得方程为
\[
 Z_t+\inf_{a\in A}\mathcal L^a Z+q(Z)=0,                    \tag{3}
\]
其中
\[
 q(z)=-\beta z\log z-\frac{\gamma}{k^2}z(\log z)^3.
                                                               \tag{4}
\]
这里 q 不依赖动作，因此在 inf 内外放置等价。若 beta/gamma 随动作变化，需要保留对应动作反应项，不能沿用下文的动作无关记号。

这是一个精确代数变换，没有抛掉三次项。将(1)的左侧记为 \(H[V]\)；终端型方程的粘性约定使用退化椭圆形式 \(-H[V]=0\)：上接触时 \(-H\le0\)，下接触时 \(-H\ge0\)；对(3)同样使用其负号形式，等价于第4节的正向时间 proper 方程。不能对正扩散符号的 \(H=0\) 直接使用“上接触时 \(H\le0\)”的相反约定。它也适用于连续粘性解：在正下界 \(\ell>0\) 的邻域，指数及其逆函数光滑且严格单调，利用接触测试函数作同样复合即可；递减变换交换上下接触，方程乘负数同时交换 sub/super 不等号。因而在指定范围内，两方程的连续粘性解一一对应。

## 3. 风险域恰好给出有利的反应单调性

在 \(z\in[\ell,1]\) 上设 \(s=-\log z\in[0,k]\)。定义 \(r=-q\)。有
\[
 r'(z)=\beta(1-s)+\frac{\gamma}{k^2}s^2(3-s).                \tag{5}
\]
因为 \(k\le1\)，两个加项均非负，且
\[
 0\le r'(z)\le \beta+\gamma(3-k)\le\beta+3\gamma.            \tag{6}
\]
最后一个上界使用 \(s^2(3-s)\) 在 [0,k] 上单调增加。由此 r 在整个允许区间单调不减且 Lipschitz。q 则单调不增，且 q(z)≥0、q(1)=0。

为在比较论证中定义任意实数测试值上的 PDE，可把 r 在区间左、右分别延伸为常数 r(ell)、r(1)。记该连续、单调不减且全局 Lipschitz 的延拓为 \(\widehat r\)。这只是在允许值域之外定义一个数学反应函数；允许值域内的方程完全相同。它不是对输入、输出、收益、NDU 值或实际实验作 clip，也没有给离散均值减方差算子补上尚未证明的全域单调性。

## 4. 条件比较与至多一个连续解

令 \(\tau=T-t,\ z(\tau,x)=Z(T-\tau,x)\)。以 t=T−tau 的系数计算，
\[
 z_\tau+\mathcal F(\tau,x,z,Dz,D^2z)=0,
\]
\[
 \mathcal F(\tau,x,\zeta,p,X)
 =\sup_{a\in A}
 \{-b^a\cdot p-\tfrac12\operatorname{tr}(\sigma^a(\sigma^a)^\top X)\}
   +\widehat r(\zeta).                                     \tag{7}
\]
\(\mathcal F\) 连续、关于 \(\zeta\) 单调不减、关于 X 退化椭圆。其空间结构条件也可直接核对。令比较引理中的 Hessian 对满足
\[
 \begin{pmatrix}X&0\\0&-Y\end{pmatrix}
 \le 3n\begin{pmatrix}I&-I\\-I&I\end{pmatrix},\quad
 p=n(x-y).
\]
对每个同一动作 a，
\[
 (b^a(x)-b^a(y))\cdot p\le L_b n|x-y|^2,
\]
\[
 \tfrac12\operatorname{tr}
   [\sigma^a(x)(\sigma^a(x))^\top X-
    \sigma^a(y)(\sigma^a(y))^\top Y]
 \le\tfrac32 n\|\sigma^a(x)-\sigma^a(y)\|_F^2.
\]
因此相同 \(\zeta\) 的算子差被
\(C n|x-y|^2\) 控制，常数对时间与动作一致；r 的相同值抵消。取 sup 后保留该界。

这些条件满足 Crandall–Ishii–Lions 的抛物比较结构。具体地，对定义在 \([0,T)\times\overline\Omega\) 上的有界上半连续 subsolution u、有界下半连续 supersolution w，在初始面及侧边界按这些半连续代表或相应极限具有强次序时，标准抛物比较给出 \([0,T)\times\overline\Omega\) 上 u≤w。所用已发表结果及本次核对位置列在文末；非零有序边界使用同一比较论证的边界次序，未假设边界为零。[CIL]

为把应用范围说清，比较的关键步骤可表述为：先用随时间严格下降的小扰动使 subsolution 严格；在正的最大差处作空间双变量比较。边界次序排除边界最大值。反应单调性允许把 u 值换成较小的 w 值，剩余算子差由上面的 \(C n|x-y|^2\) 控制，随双变量极限消失，与严格不等式矛盾。这里依赖已有抛物半喷射比较引理，不声称重新证明该通用引理。

对两个相同边界、在闭柱上连续的解，先在 \([0,T)\) 双向比较，再由连续性令 \(\tau\uparrow T\)，得到闭柱上相等；不对仅半连续函数无条件增加 \(\tau=T\) 的结论。通过第2节变换，(1) 在 [0,1] 中至多有一个有界连续粘性解。此处未证明解存在、强边界可达，或实际离散方案收敛。

常数 ell 是 (7) 的 subsolution，因为 \(\widehat r(\ell)=-q(\ell)\le0\)；常数1是 supersolution，因为 r(1)=0。在初始和侧边界处于 [ell,1] 时，比较还保证任何已存在解始终处于 [ell,1]。因此延拓不会在该解上改变原反应项。

alpha=0 时不使用含1/k的式子。直接时间反转得到
\[
 u_\tau-\sup_a\mathcal L^a u+\beta u+\gamma u^3=0.
\]
同一系数条件下，反应对 u 单调不减，亦可按相同结构作比较。

## 5. STOP 的变换与比较

若原问题允许立即 STOP，且停止收益 \(G_s\in[0,1]\)，原障碍为
\[
 \max\{G_s-V,\ H[V]\}=0.
\]
令 \(S=e^{-kG_s}\)。变换后的等价零集合是
\[
 \min\{S-Z,\ Z_t+\inf_a\mathcal L^aZ+q(Z)\}=0.              \tag{8}
\]
在继续区 V>G_s、Z<S，第二项为零；在停止区 Z=S，第二项非负。不能漏掉递减变换对 max/min 和符号的改变。

时间反转后，(8) 写成上障碍形式
\[
 \max\{z-S,\ z_\tau+\mathcal F(\tau,x,z,Dz,D^2z)\}=0.        \tag{9}
\]
这里的反转时间障碍为 \(S(\tau,x)=e^{-kG_s(T-\tau,x)}\)。假设 \(S\in C([0,T]\times\overline\Omega)\)、边界/终端兼容且停止在整个所讨论域合法，可把上述比较论证延伸到此障碍：subsolution 必有 u≤S；若 u−w 在比较点为正，则 supersolution w 在那里严格低于 S，故其 PDE 分支提供相应 supersolution 不等式。双变量极限中依 S 的一致连续性保持这一严格分离，之后使用同一结构估计。

因此该明确上障碍问题同样至多一个连续解。若 STOP 只在部分状态合法，则应使用原合法停止集和其边界条件；本段不把它自动扩成全域停止。费用、预算耗尽、输出完整性与 reset 资格仍须在各自真实状态中保持。

## 6. 与精确熵效用控制的关系

当 beta=gamma=0 时，(3) 简化为
\[
 Z_t+\inf_a\mathcal L^a Z=0.                               \tag{10}
\]
在一个另行满足受控扩散存在性、合法信息适应性、条件化和策略拼接的 Markov 控制模型中，终端收益 G∈[0,1]，对应的精确性能函数为
\[
 V_{\rm ent}(t,x)=
 \sup_\pi\left\{-\frac1k\log
          \mathbb E_{t,x}^{\pi}[e^{-kG(X_T)}]\right\},
\]
\[
 Z_{\rm ent}(t,x)=
 \inf_\pi\mathbb E_{t,x}^{\pi}[e^{-kG(X_T)}].                \tag{11}
\]
式(11)的 \(G(X_T)\) 对应无退出或时限内不变域的终端问题。若要与前述有界域强 Dirichlet 问题识别，应令 \(\rho=T\wedge\tau_\Omega\)，并把收益替成
\[
 Y=\begin{cases}
 g_b(\tau_\Omega,X_{\tau_\Omega}),&\tau_\Omega<T,\\
 G(X_T),&\tau_\Omega\ge T,
 \end{cases}
\]
其中 \(g_b\) 是同一侧边界收益，角点数据兼容，变换后的侧边界值为 \(e^{-kg_b}\)；随后对同一个 Y 使用式(11)。仅给 \(G(X_T)\) 不能代表任意侧边界。

在该控制问题实际满足 DPP、局部生成元识别以及所需连续终端/边界兼容性时，(10) 是相应 Bellman 方程；把性能函数识别为本稿的连续粘性解还须满足这些条件，不由抽象 DPP 字样单独推出。递减的负对数将 inf 变为 sup；式(11)不要求最优策略一定达到，可按下确界/上确界理解。

固定合法策略下，条件熵确定性等价的组合满足塔式恒等式，因为把下一阶段的负对数重新指数化，恢复的是同一条件期望。控制的逐状态继续选择还需要上述策略拼接与可测性；共享固定神经theta的策略子类不能因此自动获得该闭包。

这是 beta=gamma=0 子类的精确关系。当前 beta=1/8、gamma=1/64 的连续参数对应带有(4)反应项，不能删除该反应后声称它也等于(11)。风险敏感扩散控制与指数变换属于已有研究脉络，本文的贡献范围是把本项目已推导的符号、三次反应和值域条件接到这一明确接口，而非声称新发现指数效用。[F]

## 7. 同一首阶极限不等于同一有限步目标

设 \(X_h=v+\delta_h\in[0,1]\)，且
\[
 |\delta_h|\le C\sqrt h,\quad
 \mathbb E\delta_h=O(h),\quad
 \mathbb E\delta_h^2=O(h)
\]
一致成立。定义
\[
 C_k(X)=-k^{-1}\log\mathbb E[e^{-kX}].
\]
对指数和对数在有界邻域展开，三阶绝对余项为
\(O(\mathbb E|\delta_h|^3)=O(h^{3/2})\)，而
\((\mathbb E\delta_h)^2=O(h^2)\)，所以
\[
 C_k(X_h)=\mathbb E X_h-\frac{k}{2}\operatorname{Var}(X_h)
                     +O(h^{3/2}).                         \tag{12}
\]
这里 k 固定。代 k=2alpha，并用 \(F_h^{-1}\) 的Lipschitz因子至多1，得到
\[
 F_h^{-1}(C_k(X_h))-
 F_h^{-1}(\mathbb E X_h-\alpha\operatorname{Var}(X_h))
 =O(h^{3/2}).                                              \tag{13}
\]
因而二者在此平滑扩散 stencil 下有同一首阶局部生成元。

熵型单步算子对任意有界实值 X 都有定义、单调，并具有同律sup范数非扩张性；接上全实轴严格递增的 \(F_h^{-1}\) 后仍然成立。它可以作为另一个数值方案的候选。选择它会改变有限h目标，必须明确另立协议；(13)不允许偷偷替换当前固定递归NDU。

尤其，(12)的条件不是任意有界函数都满足。还未证明真实数值值函数族的均匀小尺度振幅、空间插值误差、边界方案或动作近似，因此不能仅凭(13)宣布原均值减方差网格族与熵族整体收敛或两者数值等价。

## 8. 大幅罕见跳变会破坏上述熵等价

取无事件时值v，概率h的事件给值v+d，其余概率1−h，其中两值均在[0,1]。均值减方差的首阶增量为
\[
 h(d-\alpha d^2)+O(h^2).
\]
熵确定性等价的首阶增量则为
\[
 h\,\frac{1-e^{-kd}}k+O(h^2).
\]
一般不相等。例如 alpha=1/4、d=1/2、v=1/4 时，前者系数是7/16，后者是 \(2(1-e^{-1/4})\)。这是精确纸面例子，不是新运行的数据。

因此，第2节能消去扩散的二次梯度，并不把原有限跳变风险项自动变成线性跳变生成元。若J是跳后continuation，令 \(R=Z_{\rm after}/Z\)，原NDU跳项变换后涉及
\[
 Z\{\log R+\tfrac12(\log R)^2\},
\]
而精确熵控制的线性跳生成项是 \(Z(R-1)\)。二者仅在小幅跳变近似下可能进一步接近。本文的比较命题不包含这一非局部问题，也不包含边界强制重置。

## 9. 对原任务的实质作用与下一步

现在可把“连续方程完全没有唯一性接口”收窄为一个可核的条件结果：扩散型、固定常数风险和反应、合法正域、Lipschitz系数、紧动作、强有序边界下，指数变换后的反应具有正确单调性，并满足比较结构。该子问题的连续粘性解至多一个。

实际多模态生成仍要提供其真实状态/信息、受控小步动力学和边界；原始encoder输出是否充分不能靠命名决定。预算状态及累计费用保留前一稿的 \(-k^aV_B+c^aV_C\) 语义。三分配律的96个质量约束、共享theta、Hamilton、Q32及变化公共分组也不能从比较定理中省略。

本稿没有闭合基础模型端到端训练、真实可行thetaF、全局非凸最优、完整过程弱收敛、HIA数值加载或20小时持续执行等实验性命题。它提供的增量是具体可复核的方程变换和条件比较，不是扩大旧实验的结论。

## 来源与本次阅读

- 项目局部一致性证明：Git 1aa12bfae93200ee7fdb48719951c8238eed9705，已完整阅读491行；前一ROOT审阅c5fd426ee0c46bf356c156b49969fddc16766ecc。
- [CIL] M. G. Crandall, H. Ishii, P.-L. Lions (1992), User's guide to viscosity solutions of second order partial differential equations, Bulletin of the American Mathematical Society 27(1), 1–67, DOI 10.1090/S0273-0979-1992-00266-5。本次核对已发表原文的式(3.14)、Example3.6、Theorem8.2及其边界/半连续约定。原文副本：https://www.math.stonybrook.edu/~blaine/UsersGuide.pdf 。本文按(2)–(7)逐项核对自己的算子；未照抄该论文证明，也未把一条通用定理当作当前离散模型已收敛的证据。
- [F] W. H. Fleming, Risk sensitive stochastic control and differential games, Communications in Information and Systems 6(3) (2006), DOI 10.4310/CIS.2006.V6.N3.A1。仅用于指明风险敏感扩散控制的已有研究背景；论文与作者主页所列尾页略有差别，因此此处不据搜索摘要确定尾页。作者出版列表：https://www.dam.brown.edu/people/fleming.html 。本文所有具体变换、反应导数与罕见跳变算例均已在正文重新推导。

状态：ROOT静态数学定稿；独立全文审阅已完成，DEL 444eca061e552bc0964403d25eb392920d6b5e05，审阅正文7577442810c4953ab688b0d2e4db0f531bcdb02b。已采纳最小约定修订，原草稿和独立候选后像保留。没有新的科学执行。
