# 原平方根风险 NDU 的受控扩散极限与直接策略残差强化

状态：SOURCE_ONLY／纸面推导。没有采样、模型 forward/backward、求根、控制求解、编译或 H 进程。本稿独立于历史 R348 的 23 式和 R349 的 12 式；不覆盖、改写其正文或旧实际结果。历史式子的保守界仍有效，以下给出适用条件明确的强化。

## 0. 主要结论与对象身份

本稿的主对象是原 scaled-sqrt 风险，而非把风险改成二次型。对固定公开状态、合法动作 u 和确定物理步长 h，定义
\[
 H_h^u(y)=(1+h\rho^u)y+h\lambda^u\log\cosh y,
\]
\[
 C_h^u W(t,x)=(H_h^u)^{-1}\!\left[
 \mathbb E_{t,x}^u W(t+h,X_h)-h c^u
 -h\beta^u\left\{\sqrt{1+\operatorname{Var}_{t,x}^u(W(t+h,X_h))/h}-1\right\}\right].
 \tag{D1}
\]
这里 c 是每单位物理时间的效用费用率，hc 才是阶段总费用；R349 原稿的 c_j 是阶段总费用，接合时应令 c_j=hc，不能直接把两个 c 混同。效用和时钟的单位事前固定，不能随 h 改 β 来制造极限。

令
\[
 \mathcal L^u\phi=b^u\cdot D\phi+
 \tfrac12\operatorname{tr}(\sigma^u\sigma^{u\top}D^2\phi),\qquad
 A_\phi^u=\|\sigma^{u\top}D\phi\|^2.
\]
严格单步极限为
\[
 \frac{C_h^u\phi-\phi}{h}\longrightarrow
 \phi_t+\mathcal L^u\phi-c^u-\rho^u\phi-\lambda^u\log\cosh\phi
 -\beta^u\{\sqrt{1+A_\phi^u}-1\}.                     \tag{D2}
\]
当 A_\phi^u 不趋零时，用 βA_\phi^u/2 替代最后一项会改变极限 PDE；h→0 本身不能补正这个改变。

另一个独立强化是：若真实最优算子 T 和固定策略算子 T_π 的收缩率分别为 q_*、q_π<1，且冻结 critic W 的真实残差是 ε、r_π，则
\[
 \|V^*-V^\pi\|_\infty
 \le \frac{\epsilon}{1-q_*}+\frac{r_\pi}{1-q_\pi}.     \tag{D3}
\]
共同 q、真实 greedy 误差 δ 下，r_π≤ε+δ，故上界为 (2ε+δ)/(1-q)。这是对已存在固定策略残差的直接使用，不需要再次经 V* 分解引入第二个 1/(1-q)。

## 1. 本稿的充分条件

以下是可核验的充分条件，不声称必要，也不从现有模拟器自动取得它们。

1. 工作在固定有限终时 T 的状态域内部，或无空间边界的紧周期域。边界、预算耗尽和完整 STOP 在后文另列。动作集 U 非空紧，动作在一个步长内保持不变。先证明共同动作集；状态依赖可行集还须有足够的连续图性质和相应的边界一致性。
2. 固定动作 u 的条件状态满足
   \[
   dX_s=b^u(t+s,X_s)\,ds+\sigma^u(t+s,X_s)\,dB_s,\quad X_0=x.
   \]
   b、σ 有界，关于状态统一 Lipschitz，关于时间、状态和动作连续。有限维 B 是共同 Brownian 噪声；允许所有跨状态、跨模态协方差。所用 law 是公开历史条件下的真实共同转移律。
3. c、ρ、λ、β 有界连续，c,λ,β≥0，且
   \[
   \rho^u(t,x)-\lambda^u(t,x)\ge\kappa>0.
   \]
   这些系数取本步初始公开状态的值。若实际使用步内积分费用，须另证其与 hc 的差为 o(h)；固定起步费、随机完成费和执行后才揭示的时钟不能无条件这样替换。
4. 一致性测试函数 \(\phi\in C_b^{1,2}\)，其相关导数有界且统一连续。采用更强的 C_b^{1,4} 也足够；本证明不需要把实际值函数预先假定为经典光滑解。对无界系数／payoff，必须另给局部化、矩界和一致可积性，不能直接沿用下述统一 o(h)。
5. 单调和残差定理另外使用共同负值盒 \([-M,0]\)、真实可行策略类及固定完整终值 G。充分盒条件是 βM≤1、0≤c≤κM、G∈[-M,0]。一致性引理自身不依赖 βM≤1；收缩、全格式和策略误差应用依赖它或另一份真实单调性证明。
6. 参数、critic、行动菜单、外部 assessor、物理时钟和样本关系均事前声明。隐含目标／未来噪声不进入公开状态。若 encoder 不是足够的公共 Markov 状态，以下证明针对的是另一个声明模型；还欠状态抽象误差，不能称已证明真实任务。

## 2. 统一 Itô 引理：均值与完整条件方差

记 D_\phi^u=\phi_t+\mathcal L^u\phi。Itô 公式给出
\[
 \phi(t+h,X_h)-\phi(t,x)=A_h+N_h,
\]
\[
 A_h=\int_0^h D_\phi^u(t+s,X_s)\,ds,\qquad
 N_h=\int_0^h D\phi(t+s,X_s)^\top\sigma^u(t+s,X_s)\,dB_s.
\]
由有界系数，存在统一常数使
\[
 \mathbb E|X_s-x|^2\le C(s+s^2).
\]
统一连续性和该矩界因此给出
\[
 \mathbb EA_h=hD_\phi^u(t,x)+o(h),\quad
 \mathbb EN_h=0,\quad
 \mathbb EA_h^2=O(h^2),
\]
\[
 \mathbb EN_h^2
 =\int_0^h\mathbb E\|\sigma^{u\top}D\phi(t+s,X_s)\|^2ds
 =hA_\phi^u(t,x)+o(h).
\]
所有余项在所声明的时间／状态紧集及全部 u 上一致。尤其
\[
 |\operatorname{Cov}(A_h,N_h)|
 \le\sqrt{\operatorname{Var}(A_h)\operatorname{Var}(N_h)}
 =O(h^{3/2}).
\]
故
\[
 \mathbb E\phi(t+h,X_h)
 =\phi+h(\phi_t+\mathcal L^u\phi)+o(h),\qquad
 \operatorname{Var}(\phi(t+h,X_h))
 =hA_\phi^u+o(h).                                    \tag{D4}
\]
这不是把后继目标先按模态拆成独立随机变量：协方差已经在同一随机积分中。

## 3. 隐式根与严格一阶一致性

对任意实数 y，
\[
 (H_h^u)'(y)=1+h\{\rho^u+\lambda^u\tanh y\}
 \ge 1+h\kappa=:d_h>0.
\]
因此 H_h^u 是从实数到实数的递增双射，逆映射至多 1/d_h-Lipschitz。令 y_h=C_h^u\phi。由 (D4) 及
\[
 |\sqrt{1+a}-\sqrt{1+b}|\le |a-b|/2 \quad(a,b\ge0)
\]
可将 (D1) 的右端写成
\[
 \phi+h[\phi_t+\mathcal L^u\phi-c^u
 -\beta^u(\sqrt{1+A_\phi^u}-1)]+o(h).
\]
它与 H_h^u(\phi) 的差为 O(h)，逆斜率界先给出
\(|y_h-\phi|=O(h)\)。再从原方程相减并除 h，
\[
 \frac{y_h-\phi}{h}
 =\phi_t+\mathcal L^u\phi-c^u
 -\beta^u(\sqrt{1+A_\phi^u}-1)
 -\rho^u y_h-\lambda^u\log\cosh y_h+o(1),
\]
利用 y_h→φ 得到 (D2)。这里先证明根的接近性，再取极限；没有预设根或反函数导数可交换极限。

在共同紧动作集上余项统一，故
\[
 \frac{\sup_u C_h^u\phi-\phi}{h}
 \longrightarrow \sup_u\{\phi_t+\mathcal L^u\phi-c^u
 -\rho^u\phi-\lambda^u\log\cosh\phi
 -\beta^u(\sqrt{1+A_\phi^u}-1)\}.                      \tag{D5}
\]
动作／步长／参数依赖 h 而失去统一性时，不能只凭逐动作极限使用本式。

## 4. 二次风险是另一个 profile；小噪声近似有显式余量

若改用
\[
 (H_h^u)^{-1}\{\mathbb E\phi-hc^u-(\beta^u/2)\operatorname{Var}(\phi)\},
\]
才得到连续风险 \(-\beta^u A_\phi^u/2\)。这个改写不是 (D1) 的等价形式。

对任意 a≥0 有恒等式
\[
 0\le \frac a2-(\sqrt{1+a}-1)
 =\frac{(\sqrt{1+a}-1)^2}{2}
 =\frac{a^2}{2(1+\sqrt{1+a})^2}
 \le\frac{a^2}{8}.                                   \tag{D6}
\]
因此二次 profile 比原 profile 多扣风险。若一组同一问题的测试函数／真实解另有统一 \(A_\phi^u\le A\)，两个连续 driver 的差至多 βA²/8；在有限步将 a 换为 Var/h，两个单步值的差至多 \(h\beta A^2/(8d_h)\)。该界仍需要 A 的真实上界。

反例：在一点取 \(A_\phi^u=3\)，原惩罚为 β，二次惩罚为 3β/2，归一化 driver 差为 β/2，不随 h 消失。它可由有界测试函数
\(\phi(x)=-M/2+\varepsilon\tanh(\sqrt3\,x/\varepsilon)\)、σ=1、x=0 实现，其中 0<ε<M/2；该点的梯度平方为 3，Hessian 为 0。无需数值试验。

只有另一个明确极限 A→0，或把 βA²/8 作为实际模型误差加入全局界，才能使用二次近似。不能用“时间足够短”代替“小梯度噪声强度”。即使选二次 profile，也没有自动得到 Merton：财富动力学、效用、可行域、齐次性及完整成本仍是额外建模前件。

还可给一个条件性全局模型差界：若二次 profile 的同终值 continuation 问题已有经典解 V_Q，所有动作在该解上满足 \(\|\sigma^{u\top}DV_Q\|^2\le A\)，β≤β̄，且两问题均有所需比较，则令 E=β̄A²/8，有
\[
 0\le V_{\sqrt{\ }}(t,x)-V_Q(t,x)\le E A_\kappa(T-t).
\]
因为原 driver 在 V_Q 上的最优 PDE residual 属于 [0,E]，V_Q 是原问题 subsolution，而 \(V_Q+EA_\kappa(T-t)\) 是 supersolution；终值相同，比较即得。它额外要求真实的全动作梯度噪声上界，不是由已有 C0 误差自动产生。

## 5. 完整协方差与错误对角化的动作反转

写 \(\mathsf a^u=\sigma^u\sigma^{u\top}\)。两个不同位置都需要它的全部项：
\[
 \mathcal L^u\phi=b^u\cdot D\phi+
 \tfrac12\sum_{i,j}\mathsf a^u_{ij}\phi_{x_ix_j},\qquad
 A_\phi^u=\sum_{i,j}\phi_{x_i}\mathsf a^u_{ij}\phi_{x_j}. \tag{D7}
\]
若 \(\sigma^u=\sum_k u_k\sigma_k\)，还包含全部 \(u_ku_\ell\sigma_k\sigma_\ell^\top\)。跨模态共享随机性不能先独立打散再计算“总风险”。

具体纸面反例：令
\(\phi(x_1,x_2)=-M/2+\varepsilon\tanh(x_1+x_2)\)，0<ε<M/2。在原点，动作 A 使用一个共同 Brownian 源 \(\sigma^A=(1,-1)^\top\)，费用率 0；动作 B 没有扩散，费用率
\[
 c^B=\tfrac12\beta(\sqrt{1+2\varepsilon^2}-1)>0.
\]
两动作漂移为零、其余系数相同。真实 A 使 x_1+x_2 恒定，A_\phi^A=0；B 仅有正费用。因此真实目标偏好 A。若删掉 A 的负交叉协方差，错误地得到 \(A_{\rm diag}^A=2\varepsilon^2\)，其错误惩罚为 2c^B，就会偏好 B。原点 Hessian 为零，所以此处反转不是二阶均值漂移造成。选取足够小 ε 可同时满足费用盒条件。这保留原风险形式，没有拿二次替代模型作反例。

## 6. 连续 PDE、完整 STOP 与预算状态

候选 continuation PDE 是
\[
 \boxed{\quad
 V_t+\sup_{u\in U(t,x)}
 \left[\mathcal L^uV-c^u-\rho^uV-\lambda^u\log\cosh V
 -\beta^u\{\sqrt{1+\|\sigma^{u\top}DV\|^2}-1\}\right]=0 .
 \quad}                                               \tag{D8}
\]
ρ、λ、β 若因动作而异，应留在 sup 内。式中负号逐一来自 (D1)，没有把负效用改成正损失后漏改符号。

合法即时 STOP 的值记为 G(t,x)。它必须已经包含真正完整 Emit、外部终端评价及属于该动作的全部剩余费用；并非任意免费退出。随机完成时间／随机输出／随机费用尚未实现时，STOP 可能本身是一个有条件律的阶段，不能直接填为已知 G。若确实有固定 G，obstacle 是
\[
 \max\{G-V,\ V_t+\sup_u[\mathcal L^uV-c^u-\rho^uV
 -\lambda^u\log\cosh V-\beta^u(\sqrt{1+\|\sigma^{u\top}DV\|^2}-1)]\}=0,
 \quad V(T,x)=G(T,x).                                 \tag{D9}
\]
在 continuation 区 V>G，PDE 等号成立；在停止区 V=G，continuation 项不大于零。

对应离散零点方程可写为
\[
 S_h(t,x,r,W)=
 \min\left\{r-G(t,x),\ \frac{r-\sup_u C_h^u W(t,x)}{h}\right\}=0.
 \tag{D10}
\]
这与 r=max(G,sup C_h W) 有相同零点，且测试函数一致性直接给出 proper 的 min-obstacle 形式。不能把终端行写成另一个折扣 continuation 再称同一终值。

若真实剩余预算 B 满足 \(dB=-k^u dt\)，扩展状态的生成元包含 \(-k^u\partial_BV\)。若预算与输出噪声共同随机，还须加入它们的扩散和交叉协方差。B=0 的合法菜单／终止值、不得穿越 B<0 的可行性以及状态约束边界是证明的一部分。瞬时固定费用、离散支付标记、跳跃生成和随机等待一般需要 impulse、jump 或半 Markov 项，不属于本稿纯扩散近似的自动结论。

收缩不保证实际有限停止：若免费等待合法，负终值可以被无限推迟。真实 horizon／预算／完成义务仍须限制可行策略。把这些约束删除会换掉原任务。

## 7. 单调性、共同负盒与收缩率

对固定条件律，令
\[
 F_h(X)=\mathbb EX-h\beta(\sqrt{1+\operatorname{Var}(X)/h}-1).
\]
沿有界方向 Z 的导数是
\[
 DF_h(X)[Z]=
 \mathbb E\!\left[\left(1-\frac{\beta(X-\mathbb EX)}
 {\sqrt{1+\operatorname{Var}(X)/h}}\right)Z\right].       \tag{D11}
\]
当 X∈[-M,0] 且 βM≤1，括号非负，其期望恰为 1。对盒内连接线积分，F_h 单调并且在 supnorm 下 1-Lipschitz。再用 H^{-1} 得
\[
 \|C_h^u W-C_h^u Z\|_\infty\le q_h\|W-Z\|_\infty,
 \qquad q_h=(1+h\kappa)^{-1}<1.                        \tag{D12}
\]
取动作最大、固定策略或加入固定 STOP 行都保留该界；STOP／终端行对后继值的 Lipschitz 常数是零。

若 0≤c≤κM，则 H_h(-M)≤-M-hκM≤-M-hc，H_h(0)=0。用常数端点及单调性可知 C_h 把盒映回自身；G∈盒时动作最大也保持。κ 可由更紧的真实最小斜率替代，但不能使用未经保证的机器近似下界。

βM≤1 是充分而非必要条件。没有该条件或其他真实单调门时，单步一致性仍可能成立，但不能引用本节收缩或单调格式收敛。例：h=1、M=1、β=3、两点(-1,0)各半时，对高值原子的偏导为 \(\tfrac12(1-3/\sqrt5)<0\)；把高值略向负移动仍在盒内，却可提高 F_h。所有原子和条件律保持不变即可发生失单调。

## 8. 四个不同层级：不能从一致性直接宣称整格式或神经类收敛

本稿已证明的是 (D2)–(D5) 的单步测试函数一致性。它不等于：

- 原 PDE 在所选空间域、预算边界和 STOP 规则下已有解和比较原理；
- 空间离散、时间离散、抽样、近似求根及动作优化组成的完整格式收敛；
- 同一个共享神经参数族能实现逐状态的最优选择；
- 值的收敛同时给出控制／参数梯度收敛。

原平方根风险在梯度变量上较二次风险温和：
\[
 \psi(z)=\sqrt{1+\|z\|^2}-1,\qquad
 \|D\psi(z)\|=\frac{\|z\|}{\sqrt{1+\|z\|^2}}\le1.
\]
反应项 \(r^u(v)=\rho^u v+\lambda^u\log\cosh v\) 又满足 \(r_v^u\ge\kappa\)。这些是证明 properness／比较的有用结构，仍不能代替具体边界和系数假设。尤其退化扩散、无界状态、随机退出和自由停止需单独处理。

Barles–Souganidis [BS91, §2, Theorem 2.1] 给的是有条件的收敛定理：完整格式须单调、存在统一有界的离散解并满足相应一致性，极限问题还须有强比较。其一致性包括测试函数常数微扰与边界的上下半连续包络。该文并不为本 NDU 模型代证这些条件。

因此可审的接合顺序是：

1. 先确定含终端／obstacle／预算边界的同一 PDE，并证明该问题的比较；存在性另证或通过已满足其余条件的格式极限获得。
2. 对实际空间表示证明非负权重／单调插值和边界一致性。任意神经回归投影、负权重插值或改变法定菜单并不自动单调。
3. 证明真正计算的离散解存在且统一有界。本文的共同盒给出一种稳定性来源；若使用盒外测试延拓，还必须验证其单调性和边界一致性，不能只把训练输出 clip 后宣布已满足整套定理。
4. 将求根、求积、动作优化及统计误差纳入归一化 scheme residual。要保持一致性，其单步误差应为 o(h)，或者明确证明对应扰动格式的极限。只有 O(h) 的误差一般给非零 PDE 残差，不是精确收敛。
5. 最后才应用 [BS91] 的条件性结论。值函数局部一致收敛不直接给 DV、D²V 或策略参数梯度。

本节对 [BS91] 只使用上述条件性结论；其余 NDU 特定判断与证明均为本稿推导。没有复刻论文原文或声称该论文研究了本仓库的模型。

