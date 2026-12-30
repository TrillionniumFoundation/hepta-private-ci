# 非自治首达—更新读出的连续残差后验控制

## 0. 本稿的增量与使用条件

本稿给出固定仿射时间漂移模型的**条件性实数后验误差界**：从已定义在整个连续域上的候选首达密度、候选切向、候选更新流及其连续残差，控制真实连续对象的误差。更新误差只使用真实连续首达核的概率质量与有限事件次数，不使用离散矩阵绝对范数的巨大有限幂界。

这是一项结构性的改进，**没有计算任何现有实验的连续残差上界，也没有据此获得当前网格的实用精度保证**。有限格点采样、矩阵方程的格点残差、保存的矩阵摘要或跨网格收敛诊断，都不能单独代替本稿要求的连续域控制。

范围仍为

\[
T=2,\qquad r=1/4,\qquad
x\in[1/4,1],\quad \sigma\in[1/2,1],\quad
a,b\in[-1/4,1/4],\qquad \mu(t)=a+bt/T.
\tag{1}
\]

四个参数偏导逐个取 \(\theta\in\{x,\sigma,a,b\}\)；\(T,r,N\) 固定。有限窗内最多 \(\kappa=\lceil T/r\rceil=8\) 次事件。首次 spike 前没有不应期，每次 spike 后等待 \(r\) 再从 \(x\) 释放。

连续首达、reset 及参数正则性引用 [NONAUTONOMOUS_RENEWAL.zh.md](NONAUTONOMOUS_RENEWAL.zh.md)。核的显式范数与真密度的有限界见冻结稿 [NONAUTONOMOUS_LINEAR_ERROR_BOUND.zh.md](NONAUTONOMOUS_LINEAR_ERROR_BOUND.zh.md)，SHA-256 为 b214992ed5bd5b42afc42079dfd15d16c963d7c2b314e0be1196092824e05878。本文不修改该稿、旧算子、协议或数值结果，不执行科学计算。

所有关系均在实数算术中讨论。若输入是存储的 F64 值，可以把这些值定义为精确二进制有理数来形成候选函数，但计算其积分、残差、范数及最终界时的舍入仍需另行控制。本文没有实现这部分包含界。

## 1. 函数空间、代表元与连续对象

令闭三角域为
\(\Delta=\{(s,t):0\le s\le t\le T\}\)。
候选函数 \(\widetilde f,\widetilde f_\theta\) 是 \(\Delta\) 上的有界 Borel 函数，候选 \(\widetilde J,\widetilde J_\theta\) 是 \([0,T]\) 上的有界 Borel 函数。它们都是**指定点值的代表元**，包含 \(s=0\) 的边界迹以及 \(t=T\) 的终点值。三角域外按零延拓；不要求候选非负、归一化或满足正确对角值。错误的对角值会进入相应残差。

用

\[
\|u\|_{\rm sup}=\sup_{t\in[0,T]}|u(t)|,\qquad
\|k\|_{\triangle}=\sup_{(s,t)\in\Delta}|k(s,t)|
\tag{2}
\]

表示逐点上确界，**不是本质上确界**。另用
\(\|u\|_1=\int_0^T|u(t)|\,dt\)。
所有积分均为 Lebesgue 积分。对指定 Borel 核与有界 Borel 候选，参数积分是可测的，以下算子定义无歧义。

必须区分这些范数。若只把 \(\widetilde J(T)\) 改成 \(J(T)+100\)，而在其余点与 \(J\) 相同，所有 \(L^1\) 量及本质上确界残差都可以不变，但终点读出误差为 100。类似地，只在释放边 \(s=0\) 上修改 \(\widetilde f(0,t)\)，二维本质上确界可以看不见这一修改，而首达 CDF 读出却会改变。若选择连续候选，连续性可连接这些范数与边界迹；对一般有界候选则不能默许这一性质。

真首达密度满足

\[
f=g+Vf,\qquad
(Vk)(s,t)=\int_s^t L(v,t)k(s,v)\,dv,
\tag{3}
\]

其中 \(g,L\) 为仿射漂移的 Fortet 消项式：

\[
\begin{aligned}
g(s,t)&=\left(\frac{x}{u}-\frac{bu}{4}\right)
 \frac{\phi((x+(a+b(t+s)/4)u)/(\sigma\sqrt u))}
      {\sigma\sqrt u},\qquad u=t-s>0,\\
L(v,t)&=\frac{b\sqrt{t-v}}{4\sigma}
 \phi\!\left[\left(a+b\frac{t+v}{4}\right)
             \frac{\sqrt{t-v}}{\sigma}\right].
\end{aligned}
\tag{4}
\]

\(g\) 在对角处平坦延拓为零，\(L(t,t)=0\)。对 Borel 三角函数的逐点范数，

\[
\|V\|\le q_0=\frac1{6\sqrt\pi}<1,\qquad
\|V_\theta\|\le q_\theta=\frac4{3\sqrt\pi},\qquad
z_0=(1-q_0)^{-1}.
\tag{5}
\]

真实一阶切向满足

\[
f_\theta=g_\theta+V_\theta f+Vf_\theta.
\tag{6}
\]

候选 \(\widetilde f_\theta,\widetilde J_\theta\) 可以是对真切向的独立近似，不必预先假定它们来自某个候选参数族的求导。后验式控制的是它们与真实 \(f_\theta,J_\theta\) 的差。若要把候选称为某个离散程序或插值族的导数，还须另行绑定这一身份；本稿不会从一个小残差自动推出该身份。

## 2. 首达残差及误差

定义连续首达残差

\[
r_f=\widetilde f-g-V\widetilde f,
\]

\[
r_{f\theta}=\widetilde f_\theta-g_\theta
           -V_\theta\widetilde f-V\widetilde f_\theta.
\tag{7}
\]

假设已经有严格的逐点全域上界

\[
\|r_f\|_\triangle\le\rho_f,\qquad
\|r_{f\theta}\|_\triangle\le\rho_{f\theta}.
\tag{8}
\]

这些是定理的输入条件，不是本文已经从旧实验中算出的数。

统一约定误差方向为“真实值减候选值”：

\[
e_f=f-\widetilde f,\qquad
e_{f\theta}=f_\theta-\widetilde f_\theta.
\]

由 (3)、(6)、(7)，

\[
(I-V)e_f=-r_f,\qquad
(I-V)e_{f\theta}=V_\theta e_f-r_{f\theta}.
\tag{9}
\]

因此定义

\[
\varepsilon_f=z_0\rho_f,\qquad
\varepsilon_{f\theta}
=z_0(\rho_{f\theta}+q_\theta\varepsilon_f),
\tag{10}
\]

就有

\[
\boxed{\quad
 \|e_f\|_\triangle\le\varepsilon_f,\qquad
 \|e_{f\theta}\|_\triangle\le\varepsilon_{f\theta}.
 \quad}
\tag{11}
\]

若有经严格控制的候选范数
\(\|\widetilde f\|_\triangle\le\widetilde B_0\)、
\(\|\widetilde f_\theta\|_\triangle\le\widetilde B_\theta\)，则可取

\[
B_0=\widetilde B_0+\varepsilon_f,\qquad
B_\theta=\widetilde B_\theta+\varepsilon_{f\theta}
\tag{12}
\]

作为真实 \(\|f\|_\triangle,\|f_\theta\|_\triangle\) 的上界。
也可以取先前先验稿给出的界，或两个有效界的较小者。(12) 提供了避开粗 Gaussian 先验常数的可能，但其有效性仍依赖 (8) 的全域控制。

## 3. 真实连续更新算子的三个范数性质

对任意有界 Borel 三角核 \(k\)，定义

\[
(\mathcal R_k u)(t)=
\begin{cases}
\displaystyle\int_0^{t-r} k(s+r,t)u(s)\,ds,&t>r,\\
0,&t\le r.
\end{cases}
\tag{13}
\]

记 \(\mathcal R=\mathcal R_f\)。真实首达核非负，而且对每个释放时刻 \(s+r\)，有限窗命中概率不超过 1。因此由 Tonelli/Fubini，

\[
\begin{aligned}
\|\mathcal R u\|_1
&\le\int_0^{T-r}|u(s)|
      \left(\int_{s+r}^T f(s+r,t)\,dt\right)ds
\le\|u\|_1,\\
\|\mathcal R u\|_{\rm sup}&\le B_0\|u\|_1.
\end{aligned}
\tag{14}
\]

第二条是 \(L^1\to\) 逐点 supremum 的界，不多乘一个 \(T\)。

每次应用 \(\mathcal R\) 都至少把有效时间向后推移 \(r\)，并要求一个正的活动等待。八次迭代要求总不应期达到 \(8r=T\)；在 \(t\le T\) 内没有正测度的积分域。因此对所有有界候选输入，

\[
\mathcal R^8=0,\qquad
(I-\mathcal R)^{-1}=\sum_{\ell=0}^{7}\mathcal R^\ell.
\tag{15}
\]

这不是用恒漂移卷积或 IID 距离相加推得的结论；仅使用日历时间更新和固定不应期。

于是若 \(e=d+\mathcal R e\)，则

\[
\|e\|_1\le8\|d\|_1,
\]

\[
|e(t)|\le |d(t)|+7B_0\|d\|_1
\quad(0\le t\le T).
\tag{16}
\]

后一式来自 \(\ell=1,\ldots,7\) 的每项
\(\|\mathcal R^\ell d\|_{\rm sup}
\le B_0\|\mathcal R^{\ell-1}d\|_1\le B_0\|d\|_1\)。
故统一 supremum 界为
\(\|d\|_{\rm sup}+7B_0\|d\|_1\)。
若只用 \(e=d+\mathcal R e\) 与第一条，也可得到较松的系数 8；有限和明确把该系数收紧为 7。

一般带符号核只有以下绝对值估计：

\[
\|\mathcal R_k u\|_{\rm sup}
 \le\|k\|_\triangle\|u\|_1,\qquad
\|\mathcal R_k u\|_1
 \le T\|k\|_\triangle\|u\|_1.
\tag{17}
\]

本文对候选核、误差核及参数切向核使用 (17)，不会赋予它们未经证明的正性或概率归一化。

## 4. 由候选更新残差得到前向误差

真实更新流满足

\[
J=f(0,\cdot)+\mathcal R_fJ.
\tag{18}
\]

定义候选的连续更新残差

\[
r_J=\widetilde J-\widetilde f(0,\cdot)
               -\mathcal R_{\widetilde f}\widetilde J.
\tag{19}
\]

设已经给出上界

\[
\|\widetilde J\|_1\le A_J,\qquad
\|r_J\|_1\le\rho_{J,1},\qquad
\|r_J\|_{\rm sup}\le\rho_{J,\infty}.
\tag{20}
\]

令 \(e_J=J-\widetilde J\)。与 (19) 的符号约定一致，精确关系是

\[
(I-\mathcal R)e_J=d_J,\qquad
d_J=e_f(0,\cdot)+\mathcal R_{e_f}\widetilde J-r_J.
\tag{21}
\]

因此可以取

\[
\delta_\infty
=\varepsilon_f(1+A_J)+\rho_{J,\infty},
\qquad
\delta_1
=T\varepsilon_f(1+A_J)+\rho_{J,1},
\tag{22}
\]

分别控制 \(\|d_J\|_{\rm sup},\|d_J\|_1\)。由 (16) 得

\[
\boxed{\quad
E_{J,1}=8\delta_1,\qquad
E_{J,\infty}=\delta_\infty+7B_0\delta_1,
\quad}
\]

\[
\boxed{\quad
\|J-\widetilde J\|_1\le E_{J,1},\qquad
\|J-\widetilde J\|_{\rm sup}\le E_{J,\infty}.
\quad}
\tag{23}
\]

若对 \(d_J(T)\) 有更紧的逐点上界，则终点可直接使用
\(|e_J(T)|\le|d_J(T)|+7B_0\delta_1\)，不必采用全时间 supremum。
但必须真正在 \(T\) 定义并控制该代表元，不能用几乎处处的信息替代。

(23) 的逆常数是由真实概率核与八次有限更新得到的。即使候选 \(\widetilde f\) 或 \(\widetilde J\) 带负号，这一推导仍成立；其符号或误差不会被 clamp 或归一化隐藏。

## 5. 完整切向残差与后验误差

真实切向满足

\[
J_\theta=f_\theta(0,\cdot)
 +\mathcal R_{f_\theta}J+\mathcal R_fJ_\theta.
\tag{24}
\]

为任意已定义的候选切向，定义

\[
r_{J\theta}
=\widetilde J_\theta-\widetilde f_\theta(0,\cdot)
 -\mathcal R_{\widetilde f_\theta}\widetilde J
 -\mathcal R_{\widetilde f}\widetilde J_\theta.
\tag{25}
\]

若候选字段确实是同一参数化近似族的导数，且其求导与积分交换条件成立，(25) 就是 (19) 的参数导数；对独立给出的切向近似，(25) 仍是合法的定义，但不自动具备前述导数身份。

令 \(e_{J\theta}=J_\theta-\widetilde J_\theta\)。直接相减，得到

\[
\begin{aligned}
(I-\mathcal R)e_{J\theta}=d_{J\theta}
={}&e_{f\theta}(0,\cdot)
 +\mathcal R_{f_\theta}e_J
 +\mathcal R_{e_{f\theta}}\widetilde J\\
 &+\mathcal R_{e_f}\widetilde J_\theta
 -r_{J\theta}.
\end{aligned}
\tag{26}
\]

这里误差方向始终为真实减候选，而残差定义为候选减方程右端，所以残差项带负号。该符号不影响范数上界，却应在实现时保持一致。

式 (26) 同时保留：

- 真切向核作用于前向更新误差的 \(\mathcal R_{f_\theta}e_J\)；
- 切向核误差作用于候选流的 \(\mathcal R_{e_{f\theta}}\widetilde J\)；
- 前向核误差作用于候选切向的 \(\mathcal R_{e_f}\widetilde J_\theta\)。

它不是对 (23) 的前向误差上界求导。

假设已经控制

\[
\|\widetilde J_\theta\|_1\le A_{J\theta},\qquad
\|r_{J\theta}\|_1\le\rho_{J\theta,1},\qquad
\|r_{J\theta}\|_{\rm sup}\le\rho_{J\theta,\infty}.
\tag{27}
\]

利用 \(\|f_\theta\|_\triangle\le B_\theta\)、(11)、(17)、(23)，定义

\[
\delta_{\theta,\infty}
=\varepsilon_{f\theta}(1+A_J)
 +B_\theta E_{J,1}
 +\varepsilon_f A_{J\theta}
 +\rho_{J\theta,\infty},
\]

\[
\delta_{\theta,1}
=T\left[
 \varepsilon_{f\theta}(1+A_J)
 +B_\theta E_{J,1}
 +\varepsilon_f A_{J\theta}
 \right]+\rho_{J\theta,1}.
\tag{28}
\]

这些分别控制 \(\|d_{J\theta}\|_{\rm sup},\|d_{J\theta}\|_1\)。
再次使用同一个真实 \((I-\mathcal R)^{-1}\)，得到

\[
\boxed{\quad
 E_{J\theta,1}=8\delta_{\theta,1},\qquad
 E_{J\theta,\infty}
 =\delta_{\theta,\infty}+7B_0\delta_{\theta,1},
\quad}
\]

\[
\boxed{\quad
 \|J_\theta-\widetilde J_\theta\|_1\le E_{J\theta,1},
 \qquad
 \|J_\theta-\widetilde J_\theta\|_{\rm sup}
 \le E_{J\theta,\infty}.
 \quad}
\tag{29}
\]

(28) 中的 \(B_\theta\) 可以用 (12) 从候选切向范数及首达切向残差取得有效界，不必固定采用先前最粗的先验常数。四个参数可分别使用各自更紧的残差和候选范数；统一常数只是其中一种选择。

## 6. M、F1、JT 及其切向读出

把候选读出定义为它们的精确连续积分或指定终点：

\[
\begin{aligned}
\widetilde M&=\int_0^T\widetilde J(t)\,dt,&
\widetilde{\mathcal F}_1&=\int_0^T\widetilde f(0,t)\,dt,&
\widetilde{\mathcal J}_T&=\widetilde J(T),\\
\widetilde M_\theta&=\int_0^T\widetilde J_\theta(t)\,dt,&
\widetilde{\mathcal F}_{1\theta}&=\int_0^T\widetilde f_\theta(0,t)\,dt,&
\widetilde{\mathcal J}_{T\theta}&=\widetilde J_\theta(T).
\end{aligned}
\tag{30}
\]

真实读出同样由 \(f,J\) 定义。于是

\[
\boxed{
\begin{aligned}
|M-\widetilde M|&\le E_{J,1},\\
|\mathcal F_1-\widetilde{\mathcal F}_1|&\le T\varepsilon_f,\\
|\mathcal J_T-\widetilde{\mathcal J}_T|&\le E_{J,\infty},
\end{aligned}}
\]

\[
\boxed{
\begin{aligned}
|M_\theta-\widetilde M_\theta|&\le E_{J\theta,1},\\
|\mathcal F_{1\theta}-\widetilde{\mathcal F}_{1\theta}|
 &\le T\varepsilon_{f\theta},\\
|\mathcal J_{T\theta}-\widetilde{\mathcal J}_{T\theta}|
 &\le E_{J\theta,\infty}.
\end{aligned}}
\tag{31}
\]

如果实际报告的标量不是 (30) 的精确值，还应逐项加上报告标量与 (30) 之间的误差。例如

\[
|M-M_{\rm reported}|
\le E_{J,1}+
 \left|M_{\rm reported}-\int_0^T\widetilde J(t)\,dt\right|.
\tag{32}
\]

这部分可能来自数值积分、累加舍入或读出定义不一致，不能凭残差定理自动省略。候选切向读出若来自某个自动微分程序，同样必须绑定程序所表达的实数函数，并另计其计算误差。

## 7. 与已冻结网格格式的一个精确实数连接

以下只是给完整网格数组定义连续候选的一种方式，不运行新求解，也不改变旧算子。它说明某些后验输入可以由有限数据明确表示，同时保留首达连续残差这一尚待控制的部分。

### 7.1 左阶梯重建

设 \(N\in\{32,64,128,256\}\)、\(h=T/N\)、\(R=r/h=N/8\)。
给定完整实数数组：

- 严格下三角矩阵 \(F,F_\theta\)，大小 \((N+1)\times(N+1)\)；
- 向量 \(u,u_\theta\)，长度 \(N+1\)。

此处 \(F_\theta,u_\theta\) 仍可以只是候选切向数组。若它们确实是对应 \(F,u\) 的参数导数，固定网格重建也保持该导数身份。

令

\[
\iota(t)=\lfloor t/h\rfloor\quad(0\le t<T),\qquad
\iota(T)=N,
\]

\[
\widetilde f(s,t)=F_{\iota(t),\iota(s)},\quad
\widetilde f_\theta(s,t)=F_{\theta,\iota(t),\iota(s)}
\quad ((s,t)\in\Delta),
\]

\[
\widetilde J(t)=u_{\iota(t)},\qquad
\widetilde J_\theta(t)=u_{\theta,\iota(t)}.
\tag{33}
\]

这是有界 Borel 代表元，指定了所有格点及最后时刻。严格下三角结构使同一个 cell 内的首达值为零。定义

\[
(A_F)_{ik}=
\begin{cases}hF_{i,k+R},&k+R\le N,\\0,&k+R>N,\end{cases}
\]

并用 \(F_\theta\) 定义 \(A_{F\theta}\)。由于 \(r/h\) 是整数，当
\(t\in[t_i,t_{i+1})\) 时，所有完整积分 cell 给出
\(hF_{i,k+R}u_k\)；最后可能不足一个 cell 的部分对应 \(F_{ii}=0\)，不贡献积分。因此对所有 \(0\le t\le T\)，包括 \(T\)，

\[
(\mathcal R_{\widetilde f}\widetilde J)(t)
=(A_Fu)_{\iota(t)}.
\tag{34}
\]

相同结论适用于
\(\mathcal R_{\widetilde f_\theta}\widetilde J\) 和
\(\mathcal R_{\widetilde f}\widetilde J_\theta\)。
这一等式不要求数组已经解过任何方程。

### 7.2 续发残差可以精确降为矩阵残差

令

\[
d=u-F_{\cdot0}-A_Fu,
\]

\[
d_\theta=u_\theta-F_{\theta,\cdot0}
          -A_{F\theta}u-A_Fu_\theta .
\tag{35}
\]

由 (19)、(25)、(33)、(34)，整个连续时间区间上的更新残差恰好为

\[
r_J(t)=d_{\iota(t)},\qquad
r_{J\theta}(t)=d_{\theta,\iota(t)}.
\tag{36}
\]

所以

\[
\begin{aligned}
\|r_J\|_1&=h\sum_{i=0}^{N-1}|d_i|,&
\|r_J\|_{\rm sup}&=\max_{0\le i\le N}|d_i|,\\
\|r_{J\theta}\|_1&=h\sum_{i=0}^{N-1}|d_{\theta,i}|,&
\|r_{J\theta}\|_{\rm sup}&=\max_{0\le i\le N}|d_{\theta,i}|.
\end{aligned}
\tag{37}
\]

候选流的 \(L^1\) 范数同样是
\(h\sum_{i=0}^{N-1}|u_i|\) 和
\(h\sum_{i=0}^{N-1}|u_{\theta,i}|\)。
终点值没有被积分范数漏掉，因为 supremum 及 (36) 明确包含 \(i=N\)。

若数组在实数意义下精确满足旧格式的更新方程及切向方程，(35) 为零，从而这两个**连续更新残差**都恒等于零。若给定的是浮点求解后的存储数组，(35) 应按这些实际存储数重新定义并控制，不能自动假设为零。

这一性质不消除更新近似误差：误差仍通过候选首达核与真实核的差进入 (21)、(26)。它只说明，在这个明确的阶梯重建下，更新方程不再需要另加一个独立的左矩形残差项。

### 7.3 首达连续残差仍不能由格点方程替代

对 (33)，读出 (30) 在实数意义下恰好等于原网格的左矩形读出：

\[
\widetilde M=h\sum_{i=0}^{N-1}u_i,\qquad
\widetilde{\mathcal F}_1=h\sum_{i=0}^{N-1}F_{i0},\qquad
\widetilde{\mathcal J}_T=u_N,
\tag{38}
\]

切向同理。若实际报告值通过 F64 累加取得，仍需处理 (32) 中的读出计算误差。

但是 \(V\widetilde f\) 使用**真实连续核** \(L(v,t)\)，而旧矩阵 \(K\) 对规则 Gaussian 因子用了中点冻结。即使
\((I-K)F=G\) 在实数意义下恰好成立，也不能推出
\(r_f=\widetilde f-g-V\widetilde f=0\)。
在格点之间，释放与到达时间还会改变 \(g\) 及积分核。其参数残差也有相同问题。

因此，使用本稿给现有格式建立后验读出界，仍须严格控制 (8) 的整个三角域残差，包括格点边界两侧及指定边界迹。这可能通过解析 cell 包络或经验证的积分/区间方法实现，但本稿没有实现或执行这些步骤。现有 \(F\) 摘要或少量残差采样既不足以定义完整候选，也不足以给出 (8)。

## 8. 条件性结论与剩余工作

在指定参数点，只要给出完整候选函数、连续首达残差上界、连续更新残差的 \(L^1\) 与逐点上界，以及所需候选范数，式 (10)、(12)、(22)、(23)、(28)、(29)、(31) 就构成一条有限的实数后验误差计算链。

该链有三个明确的结构改善：

- 更新逆使用真实 \(\mathcal R\) 的 \(L^1\) 收缩与八次 nilpotency，常数为 8 和 \(7B_0\)，不再出现离散绝对范数 \(\sum_{\ell=0}^7D^\ell\)。
- \(B_0,B_\theta\) 可以通过候选全域范数加已控制的首达误差取得，不必总使用粗先验 Gaussian 包络。
- 对明确的对齐左阶梯重建，整个连续更新残差及三个候选读出都能与有限数组建立精确实数等式；未控制的核心仍是连续首达残差。

这些改善并不保证结果数值上很小。候选可能很差，连续残差可能很大，或者目前尚没有严格上界；在这些情况下，必须保留“未获得实用精度控制”的结论。特别是后验式出现的 \(\rho_f,\rho_{f\theta}\) 等输入不能以未知量、有限采样最大值或旧资格通过来冒充已验证的全域界。

本稿没有新增拟合、训练或科学运行，没有宣称实际 F64 包含、一般时间输入求解器、任意闭环稳定性或网络训练优势。
