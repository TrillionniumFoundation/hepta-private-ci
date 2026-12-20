# 随机 NDU 一步余项与反例：完整证明附录

## A. 记号、共同条件与证明范围

本附录补全 THEORY_ZH.md 的 (11)–(12)、单调性边界及条件时间误差界。所有论证是静态数学；没有新的科学执行、R/模型/LP 调用或随机案例结果。此前确定性20例不作为本附录假设的实验证据。

在固定当前条件信息下，期待均为同一条件核的期待。有限空间维数 d 和有限事件数 m 固定；\(0<h\le1\)，\(h\bar\Lambda\le1\)。\(u\) 可改变核，但以下常数对考察的 \(t,x,u,h\) 统一。共同值域 \(I=[L,U]\) 包含全部测试 continuation、event marks 和终端值，记 \(M_0=\max(|L|,|U|)\)。\(\alpha,\beta,\eta\ge0\)，\(2\alpha(U-L)\le1\)，不变域条件按主文核验。

张量范数取任一预先固定的欧氏诱导范数；涉及维数的等价常数吸收到下列常数。对无事件增量 \(\xi_h\)，
\[
\|\mathbb E\xi_h-bh\|\le C_1h^2,\quad
\|\operatorname{Cov}\xi_h-ah\|\le C_2h^2,\quad
\|b\|\le B,\quad \|a\|\le A.
\tag{A1}
\]
因 \(\mathbb E\xi_h=O(h)\)，原始二阶矩满足
\[
\mathbb E(\xi_h\xi_h^\top)=ah+O(h^2),\qquad
\mathbb E\|\xi_h\|^2\le C_\xi h,\qquad
\mathbb E\|\xi_h\|\le\sqrt{C_\xi h}.
\tag{A2}
\]
(A2) 由 covariance 加 mean outer product 及 Cauchy–Schwarz 得到；不是额外假设。\(a\) 仅是无事件扩散协方差率，不含分开的有限幅 jumps。

下文 \(\psi\) 分别取 \(\varphi\) 和 \(\varphi^2\)。假定所需空间/时间导数在 Taylor 经过的线段及时间段上统一有界；有边界时必须给合法 extension 或单独的边界方案，不能默认越界 Taylor 合法。测试函数/平方的值域与导数要求是理论条件，不从有限目录或学习网络自动推出。


## B. 无事件弱 Taylor 估计

### B.1 一般三阶矩条件给 \(p=3/2\)

若 \(\mathbb E\|\xi_h\|^3\le C_3h^{3/2}\)，空间 Taylor 给
\[
\psi(t,x+\xi_h)=\psi+D_x\psi\cdot\xi_h+
\tfrac12D_x^2\psi:\xi_h^{\otimes2}+R_x,\quad
\mathbb E|R_x|\le \tfrac16\|D_x^3\psi\|_\infty C_3h^{3/2}.
\]
将时间展开于 \((t,x+\xi_h)\)：
\[
\psi(t+h,x+\xi_h)=\psi(t,x+\xi_h)+h\psi_t(t,x+\xi_h)+R_t,
\quad |R_t|\le\tfrac12\|\psi_{tt}\|_\infty h^2.
\]
再用
\[
h|\mathbb E\psi_t(t,x+\xi_h)-\psi_t(t,x)|
\le h\|D_x\psi_t\|_\infty\mathbb E\|\xi_h\|
\le\|D_x\psi_t\|_\infty\sqrt{C_\xi}\,h^{3/2}.
\]
结合 (A1)–(A2)，一、二阶 moment 的误差为 \(O(h^2)\)。因此
\[
\left|\mathbb E\psi(t+h,x+\xi_h)-\psi
-h\left(\psi_t+b\cdot D\psi+\tfrac12a:D^2\psi\right)\right|
\le C_{\psi,D}h^{3/2}.
\tag{B1}
\]
这里使用 \(h^2\le h^{3/2}\)，没有把绝对三阶矩误写成 \(O(h^2)\)。

### B.2 有符号三阶 cancellation 给 \(p=2\)

若另有
\[
\|\mathbb E\xi_h^{\otimes3}\|\le C_{3s}h^2,\qquad
\mathbb E\|\xi_h\|^4\le C_4h^2,
\tag{B2}
\]
则空间 Taylor 保留三阶项；其期待有界于
\(\|D^3\psi\|_\infty C_{3s}h^2/6\)，四阶余项有界于
\(\|D^4\psi\|_\infty C_4h^2/24\)。

时间一阶项须多展开一次：
\[
\mathbb E\psi_t(t,x+\xi_h)=\psi_t+
D_x\psi_t\cdot\mathbb E\xi_h+\widetilde R,\quad
|\widetilde R|\le\tfrac12\|D_x^2\psi_t\|_\infty
\mathbb E\|\xi_h\|^2.
\]
乘 h 后后二项均为 \(O(h^2)\)，加时间二阶余项，得到 (B1) 的 \(C_{\psi,D}h^2\) 版本。每一步都用带符号三阶 tensor 的 cancellation；只知道 \(\mathbb E\|\xi_h\|^3=O(h^{3/2})\) 不能替代它。


## C. 混合核的一、二阶矩与完整 jump 方差

固定 \(p\in\{3/2,2\}\)。令
\[
m_D=v+h\mathcal A\varphi+e_{D,1},\quad
s_D=v^2+h\mathcal A(\varphi^2)+e_{D,2},\quad
|e_{D,q}|\le C_{D,q}h^p.
\]
记 \(j_q=\mathbb E J_j^q\)，\(|\mathbb E J_{j,h}^q-j_q|\le C_{J,q}h^{p-1}\)，q=1,2。概率先取精确 \(p_0=1-h\Lambda,\ p_j=h\lambda_j\)。直接分组相乘：
\[
\mu_h=\mathbb EY_h=v+hM+e_1,\quad
M=\mathcal A\varphi+\sum_j\lambda_j(j_1-v),
\tag{C1}
\]
\[
s_h=\mathbb EY_h^2=v^2+hN+e_2,\quad
N=\mathcal A(\varphi^2)+\sum_j\lambda_j(j_2-v^2).
\tag{C2}
\]
因为 \(h^2\le h^p\)、\(\Lambda\le\bar\Lambda\)、\(|J_{j,h}|\le M_0\)，存在可直接由上述界相加取得的 \(C_m,C_s\)，使
\(|e_1|\le C_mh^p,\ |e_2|\le C_sh^p\)。

若 \(p_j=h\lambda_j+\epsilon_{j,h}\)、\(|\epsilon_{j,h}|\le C_P h^2\)，且 \(p_0=1-\sum_jp_j\)，一阶 moment 的额外项为
\(\sum_j\epsilon_{j,h}(\mathbb EJ_{j,h}-m_D)\)，绝对值不超过
\(2m C_P M_0h^2\)；二阶项不超过 \(2m C_P M_0^2h^2\)。概率须真实非负，O 符号不能代替该检查。增大 \(C_m,C_s\) 即覆盖此情形。

平方的导数恒等式为
\[
\mathcal A(\varphi^2)-2v\mathcal A\varphi
=(D\varphi)^\top aD\varphi.
\]
故
\[
N-2vM=\Gamma=(D\varphi)^\top aD\varphi+
\sum_j\lambda_j\mathbb E(J_j-v)^2.
\tag{C3}
\]
时间、漂移项恰好抵消；jump 部分是完整的相对当前值平方。


把 (C1) 的平方完整减掉，得到精确恒等式
\[
\operatorname{Var}Y_h=h\Gamma+e_2-2ve_1
-h^2M^2-2hMe_1-e_1^2. \tag{C4}
\]
若 \(|M|\le C_M\)，则 \(h\le1,\ 1<p\le2\) 给
\[
|\operatorname{Var}Y_h-h\Gamma|
\le C_Vh^p,\quad
C_V=C_s+2M_0C_m+C_M^2+2C_MC_m+C_m^2.
\tag{C5}
\]
这是一个保守且可审的常数；并未要求真实 variance 余项为正。

另一条无需 Taylor 的总方差恒等式，对任意精确混合概率成立：
\[
\operatorname{Var}Y_h=p_0\operatorname{Var}Y_D+
\sum_jp_j\mathbb E[(J_{j,h}-m_D)^2]
-\left[\sum_jp_j(\mathbb EJ_{j,h}-m_D)\right]^2.
\tag{C6}
\]
证明是分别以 \(m_D\) 为中心计算二阶矩，再减掉整个混合均值相对 \(m_D\) 的平方。无需假定不同分支随机量彼此独立；它们是条件混合核中的互斥分支。代入 \(p_j=O(h)\) 后，最后一项是 \(O(h^2)\)，但 jump mark 内方差与 mark 均值差平方都出现在 \(O(h)\) 主项。

特别地
\[
\mathbb E(J-v)^2=\operatorname{Var}J+(\mathbb EJ-v)^2.
\]
对随机 STOP mark 把 J 提前换为 \(\mathbb EJ\) 会丢内方差；只用 \(\operatorname{Var}J\) 又会丢 branch 均值差。若 a 已由包含这些 jumps 的总 covariance 估计，再加 (C3) 的 jump 项就会重复计量。


## D. 非线性 inverse 的局部误差

令 \(f(v)=\beta v+\eta v^3\)，
\[
K=r+M-\alpha\Gamma,\quad H=K-f(v),\quad
z_h=hr+\mu_h-\alpha\operatorname{Var}Y_h.
\]
由 (C1)、(C5)，
\[
z_h=v+hK+e_z,\qquad
|e_z|\le C_zh^p,\quad C_z=C_m+\alpha C_V.
\]
令 \(y_h=F_h^{-1}(z_h)\)。不变域假设保证 \(v,y_h\in I\)。对介于二者之间的 \(\zeta\)，
\[
(y_h-v)(1+hf'(\zeta))=hH+e_z.
\]
记 \(L_f=\beta+3\eta M_0^2\)，\(|H|\le C_H\)。因 \(f'\ge0\)，
\[
\left|y_h-v-hH\right|
=\left|\frac{e_z-h^2 f'(\zeta)H}{1+hf'(\zeta)}\right|
\le (C_z+L_fC_H)h^p.
\tag{D1}
\]
这里 \(h^2\le h^p\)。没有用未经控制的形式反函数级数，也没有把数值 inverse 结果当作真实 inverse。

若 \(C_z,L_f,C_H\) 对 u 统一，则
\[
\left|\sup_uT_h^u\varphi-v-h\sup_uH^u\right|
\le(C_z+L_fC_H)h^p.
\tag{D2}
\]
这是两个 supremum 的 elementary uniform bound；不要求最大值实际取到。需要的是相同真实允许控制集与统一常数。若 Ξ 或 jump 强度随 h 无界，这个前提可能失效。

当总奖励、跳转和参数随 h 变化时，必须把其误差纳入 \(e_z\)；不能只验证无事件 covariance 就沿用 (D1)。本推导的 r 是当前条件下确定且以 hr 精确入式的速率。随机累计即时收益必须并入同一联合 Y，再重核均值、二阶矩与协方差。


## E. 单调性条件为何必须检查全支持

对 \(I\) 值 X,Y 和 \(Z_s=X+s(Y-X)\)，variance 的方向导数是
\(2\mathbb E[(Z_s-\mathbb EZ_s)(Y-X)]\)。因此
\[
\frac{d}{ds}C_\alpha(Z_s)
=\mathbb E[w_s(Y-X)],\quad
w_s=1-2\alpha(Z_s-\mathbb EZ_s).
\]
有 \(Z_s-\mathbb EZ_s\le D\)，所以 \(2\alpha D\le1\) 时 \(w_s\ge0\)，且 \(\mathbb Ew_s=1\)。若 \(Y\ge X\)，导数非负；对任意 X,Y，导数绝对值不超过 \(\|Y-X\|_\infty\)。常数被保持，比较常数 L,U 给域内性。与 \(F_h^{-1}\) 的 Lipschitz 常数相乘即得主文 (7)。

此条件是覆盖所有概率 law 的充分条件，且在这个意义下接近锋利：若 \(2\alpha D>1\)，对低值 L、高值 U 的二点 law，令高值概率 p 足够小，则高值坐标的 CE 导数为
\[
p[1-2\alpha(1-p)D]<0.
\]
为使增加仍留在同一 I，可先选略小于 U 的高值，其跨度仍满足严格不等式，再作足够小的正增量。故不可能在该 I 上对全部 laws 保证单调。

一个完全有理的有限幅稀有分支反例为：\(\alpha=1/4\)，低值0概率 \(1-h\)；X 的高值 \(5/2\)，Y 的高值3，各概率 h。逐点 \(Y\ge X\)，但
\[
C_\alpha(Y)-C_\alpha(X)=\frac{h(11h-3)}{16}<0
\quad(0<h<3/11).
\tag{E1}
\]
共同支持 [0,3] 的 \(2\alpha D=3/2>1\)。尽管该分支概率仅为 O(h)，不单调性仍存在。对相同 hr 使用同一严格递增 \(F_h^{-1}\) 保留这一反序，不需要调用 inverse 的数值实现。

在极限 jump 算子中同样可见：
\(g(d)=d-\alpha d^2,\ g'(d)=1-2\alpha d\)。
缩小 h 不缩小 O(1) 的 jump 幅度 d；只核 diffusion 邻点 O(\sqrt h) 的价差不足以控制它。


## F. 一、二阶矩匹配的两种反例

### F.1 完全相同 covariance 仍可有不同生成元

令 \(\xi_h=\pm1\) 各概率 \(h/2\)，其余概率 \(1-h\) 取0。则
\(\mathbb E\xi_h=0,\ \operatorname{Var}\xi_h=h\) 完全精确。取在 [-1,1] 上等于 \(x^4\) 的光滑紧支撑测试函数 \(\varphi\)。在 x=0，
\[
\mathbb E\varphi(\xi_h)=h,\quad
\varphi(0)=\varphi'(0)=\varphi''(0)=0.
\]
如果只依据上述均值/covariance 认定 \(b=0,a=1\) 的扩散，则预测一阶生成元为0，实际 residual/h 为1，不趋零。这是 compound Poisson 型一阶结构，不是 Brownian 核。它违反 \(\mathbb E|\xi_h|^3=O(h^{3/2})\)，因为该矩等于 h。

同均值、同 covariance 的另一核 \(\widetilde\xi_h=\pm\sqrt h\) 各概率1/2，却给 \(\mathbb E\varphi(\widetilde\xi_h)=h^2\)。若想要显式全局 [0,1] 有界测试函数，也可用 \(\varphi(x)=x^4/(1+x^4)\)：两期待分别为 \(h/2\) 和 \(h^2/(1+h^2)\)，同样排除纯扩散一致性。多项式有限向量检查只验证对应有限值；其有界光滑 extension 的存在属于此处的分析论证。

### F.2 扩散级缩幅仍不能自动获得 \(O(h^2)\)

令 \(Z=2\) 概率1/3，\(Z=-1\) 概率2/3；\(\xi_h=\sqrt h\,Z\)。有
\[
\mathbb EZ=0,\quad \mathbb EZ^2=2,\quad \mathbb EZ^3=2.
\]
取在零附近等于 \(x^3\) 的光滑紧支撑测试函数。对足够小 h，
\[
\mathbb E\varphi(\xi_h)=2h^{3/2},
\quad \varphi(0)=\varphi'(0)=\varphi''(0)=0.
\tag{F1}
\]
该核符合绝对三阶 \(O(h^{3/2})\) 与四阶 \(O(h^2)\)，却不符合 signed 三阶 \(O(h^2)\)。所以 B.1 的误差阶不能一般提高。对比 \(Z=\pm2\) 各概率1/4、0概率1/2 的核，同均值0、方差2而三阶矩为0。

以上是可证明的局部反例，不声称项目的真实 learned kernel 已出现这些 laws；也不把有限 h 检查当作极限定理。


## G. 偏好、风险和事件强度的尺度

以 \(\alpha_h\) 表示代码中直接乘在一步 variance 前面的系数，假定 \(\operatorname{Var}Y_h=h\Gamma+O(h^p)\)。

- \(\alpha_h=\alpha_0\)：风险率
  \(\alpha_h\operatorname{Var}Y_h/h=\alpha_0\Gamma+O(h^{p-1})\)；
- \(\alpha_h=\alpha_0h\)：风险率趋0，得到不同的风险中性一阶极限；
- \(\alpha_h=\alpha_0/h\)：若 \(\Gamma>0\)，风险率主项为
  \(\alpha_0\Gamma/h\)，一般发散，一步值也不再是 \(v+O(h)\)。

第三种在固定非零幅度共同域上还通常违反 \(2\alpha_hD\le1\)。若另行让噪声、值域或奖励缩放，须推导新的模型，不能沿用本稿的有限 Γ 方程。若 \(\Gamma=0\)，需检查下一阶，不能仅根据上列主项判断。

偏好应采用 \(F_h(v)=v+h(\beta v+\eta v^3)\)。把固定原 \(9v/8+v^3/64\) 用于每个微步，相当于每单位时间不断增加偏好率，而不是该连续极限。质量的原 κ 是期望约束，不能为改善连续近似而同时改变。

有限活动事件采用 \(p_{j,h}=\lambda_jh+O(h^2)\)。固定正每步概率不是有界 λ 的另一写法；它可在长度 T 内产生 \(O(T/h)\) 次事件。随机挑单一 generator 的动作混合与共同噪声下同时加权 portfolio，也必须各自使用真实 covariance，不能因名称相似而合并。


## H. 已有光滑解时的条件全时间误差

记 \(S_h=\sup_uT_h^u\)，固定 θ 评价时去掉任意控制 sup。假定合法控制可按状态拼接、精确解 v 存在并有本附录所需的统一导数、相同终端和边界，以及
\[
\|S_h[v(t+h,\cdot)]-v(t,\cdot)\|_\infty\le Ch^p.
\]
这是由一致性加光滑 PDE 在所覆盖区域推出的一步 residual；资源/承诺边界、障碍接触等处须另外验证相同 residual，不能由内部 Taylor 代替。

对精确递推 \(V_n=S_h[V_{n+1}]\)，两个输入均保持在共同合法域时，
\[
e_n:=\|V_n-v(t_n,\cdot)\|_\infty
\le(1+h\beta)^{-1}e_{n+1}+Ch^p.
\]
N 步、\(Nh=T\) 后，
\[
e_0\le(1+h\beta)^{-N}e_N+
Ch^p\sum_{j=0}^{N-1}(1+h\beta)^{-j}
\le e_N+CT h^{p-1}. \tag{H1}
\]
若实际每步近似对域内输入另有统一误差 \(\varepsilon_h\)，并保持合法域，则加上 \(N\varepsilon_h=T\varepsilon_h/h\)。终端误差单独进入 \(e_N\)，不应重复乘 N。

(H1) 既未证明 PDE 存在，也未证明 viscosity 比较。一般非光滑解需要选择适当受限值域/非局部测试定义、半松弛极限、边界条件及比较定理。特别是本稿只在共同值域内证明 CE 单调，不能不加说明地宣称已满足任意全实值测试函数上的通用方案假设。

共享 θ 固定而跨 contexts 耦合时，(H1) 可作为固定 θ 的评价结论。要对外层 supθ 统一使用，还需常数、稳定域及同一 feasible set 均对 θ 统一。若质量近似使 feasible set 随 h 改变，另需 limsup 封闭与 feasible recovery；本附录未证明这两项。精确有理的有限反例菜单也不补足这些理论条件。

## I. 引用范围

本附录的 Taylor、混合二阶矩、inverse 估计、反例和 (H1) 都在文内推导。原始研究来源和读取范围见 THEORY_ZH.md 的 [1]–[5]。这些文献用于递归效用、Markov approximation 与 viscosity 框架定位；没有用其标题或摘要代替本项目的假设核验。
