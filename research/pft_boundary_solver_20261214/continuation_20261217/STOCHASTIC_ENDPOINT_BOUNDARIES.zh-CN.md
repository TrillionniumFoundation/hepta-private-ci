# 随机端点约束、有限能量与高斯软边界：PFT/FBSDE 的条件补充

日期：2026-12-17。本文件是独立证明与审计补充，不改写已冻结实现。

审阅对象：INVERSE_FIELD_DERIVATION.zh-CN.md，Git blob 0df4b76bb775d33ce03fa584fd945ed3c4999c8b。该文件已经正确区分参数态、utility、噪声系数与 costate，但没有展开“随机状态精确固定终点”与“终端函数、均值、分布”的区别。下面补齐这个边界；标准 Girsanov、熵分解、Doob 变换与高斯公式不作新颖性声明。项目已有 Doob 边界势和路径 KL 工作，本稿不把它们重新计为新发现。

## 1. 首先明确到底固定了什么

| 陈述 | 精确数学对象 | 与其他陈述的区别 |
| --- | --- | --- |
| 看到一条运行轨迹及其答案 | 一个已实现的样本或有限观测数据 | 不要求所有未来运行都有同一连续状态终点 |
| 固定终端均值 | \(\mathbb E X_T=y\) | 允许非零终端方差 |
| 固定终端分布 | \(\operatorname{Law}(X_T)=\mu\) | 只给边缘分布，不给与噪声或其他变量的联合耦合 |
| 固定确定性终点 | \(X_T=y\) 几乎处处，即 \(\mu=\delta_y\) | 是上一行的奇异特例 |
| 固定随机路径目标 | \(X_T=\xi\) 几乎处处 | 必须声明 \(\xi\) 与噪声的耦合、可用信息和适应性；不等于确定性 Dirac |
| FBSDE 的终端函数 | \(Y_T=g(X_T)\) | 约束 backward utility，不自动约束 \(X_T\) 的取值或分布 |
| 固定答案类别、token 或容差区间 | \(X_T\in A\)，或 \(\operatorname{decoder}(X_T)=a\) | 目标通常是状态集合，是否有零参考概率需要单独判断 |

连续随机变量的一次实际观测可以有一个具体数值，即使每个事先指定的单点概率都是零；这不构成逻辑矛盾。另一方面，把一个已观测的答案当作未来所有噪声样本都必须达到的连续状态终点，改变了问题。

例如在 \(F\equiv0,\ g\equiv0\) 的 BSDE 中，\(Y=Z=0\) 满足 backward 方程，而 forward 的 \(X\) 仍可自由按布朗扩散运行。因此“给定终端 utility”本身并不固定 forward 端点。

## 2. 一般路径测度的严格障碍

设路径空间为 \(C([0,T],\mathbb R^d)\)，\(T>0\)，参考路径概率测度为 \(\mathsf R\)，候选路径测度为 \(\mathsf P\)。记终端边缘为 \(\mathsf R_T,\mathsf P_T\)，相对熵为
\[
D(\mathsf P\Vert\mathsf R)=
\begin{cases}
\mathbb E_{\mathsf P}\log(d\mathsf P/d\mathsf R),&
\mathsf P\ll\mathsf R,\\
+\infty,&\text{否则}.
\end{cases}
\]

**命题 1（零参考概率终点）。** 如果 \(\mathsf R_T(\{y\})=0\)，而 \(\mathsf P_T=\delta_y\)，则
\[
D(\mathsf P\Vert\mathsf R)=+\infty.
\]

**证明。** 终端投影 \(X\mapsto X_T\) 下，相对熵满足
\[
D(\mathsf P\Vert\mathsf R)
\ge D(\mathsf P_T\Vert\mathsf R_T).
\]
右侧因 \(\delta_y\not\ll\mathsf R_T\) 而为无穷。更直接地，事件 \(\{X_T=y\}\) 的参考概率为零、候选概率为一，所以 \(\mathsf P\not\ll\mathsf R\)。证毕。

这里真正使用的条件是“参考终端分布在目标点没有原子”。有光滑密度的非退化扩散满足这一条件；不应仅凭“FBSDE”“随机训练”这些名称就假设它成立。确定性分量、退化噪声、吸收状态、离散状态机或有限格点需要分别分析。

熵的数据处理不等式也可从条件路径分解得到：
\[
D(\mathsf P\Vert\mathsf R)
=
D(\mathsf P_T\Vert\mathsf R_T)
+\int D\!\left(
\mathsf P(\cdot\mid X_T=z)
\Vert
\mathsf R(\cdot\mid X_T=z)
\right)\mathsf P_T(dz).
\]
这是标准概率空间上的熵链式分解；原始文献 [2] 附录 (A.8)–(A.10) 给出一般形式。此命题是关于路径概率与参考概率的结论，尚未把它与任意一种所谓“训练能量”混同。

## 3. 何时路径 KL 等于控制能量

以下闭式例子统一采用同一个明确模型：
\[
dX_t=\sigma\alpha_t\,dt+\sigma\,dW_t,\qquad
X_0=x_0,\quad \sigma>0,\quad d\ge1,
\]
其中 \(\sigma\) 是常数标量，\(W\) 在控制使用的过滤下为标准 \(d\) 维布朗运动，\(\alpha\) 是渐进可测控制。参考过程取 \(\alpha=0\)，所以
\[
\mathsf R_T=\mathcal N(x_0,cI),\qquad c=\sigma^2T.
\]
定义噪声归一化能量
\[
J(\alpha)=\frac12\mathbb E\int_0^T\|\alpha_t\|^2\,dt.
\]
物理漂移为 \(v_t=\sigma\alpha_t\)，其未归一化能量是
\[
J_{\rm phys}=\frac12\mathbb E\int_0^T\|v_t\|^2dt
=\sigma^2J.
\]
这两个目标不能在改变扩散系数后继续混用。这里的 Girsanov 比较保持同一扩散系数，只通过控制改变漂移；若参数场还改变扩散或噪声律，必须重新核验绝对连续性，不能直接复用下式。

一种足够明确的 Girsanov 可容许情形是：在 canonical reference 空间上，
\[
L_t=\exp\left\{\int_0^t\alpha_s^\top dW_s^{\mathsf R}
-\frac12\int_0^t\|\alpha_s\|^2ds\right\}
\]
确实构成真鞅、\(\mathbb E_{\mathsf R}L_T=1\)，并定义
\(d\mathsf P=L_T\,d\mathsf R\)，且 \(J<\infty\)。这时
\(W^{\mathsf P}=W^{\mathsf R}-\int\alpha\,dt\) 是受控测度下的布朗运动，并且
\[
\log L_T
=\int_0^T\alpha_t^\top dW_t^{\mathsf P}
+\frac12\int_0^T\|\alpha_t\|^2dt.
\]
第一项在 \(\mathsf P\) 下平方可积、均值为零，于是
\[
\boxed{D(\mathsf P\Vert\mathsf R)=J(\alpha).}
\]
因此，在这类控制中，命题 1 排除有限能量的确定性终点固定。

必须保留真鞅、过滤与期望所用测度等条件。Novikov 是检验真鞅的一种充分条件，不是必要条件；没有验证 Novikov，不能直接推出控制不可能。仅知道某个形式积分逐路径有限，也不能不经证明地替代完整的绝对连续性论证。若有额外随机化或投影，观测到的路径 KL 与所付出的全部控制能量也不能先验写成等号。

有限熵版本的 Girsanov 理论在原始文献 [1] 中有更一般的处理：在参考 martingale problem 的适当唯一性条件下，规范漂移能量与路径熵相等。布朗参考过程满足相应唯一性条件。下文高斯构造可以直接核验，其可行性不依赖于未经检查的形式密度。

## 4. 固定均值是有限成本问题

只要求 \(\mathbb E X_T=y\) 时，
\[
y-x_0=\sigma\,\mathbb E\int_0^T\alpha_tdt.
\]
Cauchy–Schwarz 和 Jensen 不等式给出
\[
\|y-x_0\|^2
\le \sigma^2T\,\mathbb E\int_0^T\|\alpha_t\|^2dt.
\]
取常控制
\[
\alpha_t^*=\frac{y-x_0}{\sigma T}
\]
即可取等号，故
\[
\boxed{J_{\rm mean}^*=\frac{\|y-x_0\|^2}{2\sigma^2T}.}
\]
其终端分布为 \(\mathcal N(y,cI)\)，方差仍为 \(cI\)。这个解没有实现 \(X_T=y\) 几乎处处，也没有试图抵消每个未来噪声样本。上述下界只需有限期望能量和 \(W\) 的布朗性质，不依赖额外的全路径似然假设。

## 5. 固定正定高斯分布也有精确解

先作一个一般的终端倾斜构造。若 \(\mu\ll\mathsf R_T\) 且 \(D(\mu\Vert\mathsf R_T)<\infty\)，令
\[
f=\frac{d\mu}{d\mathsf R_T},\qquad
\frac{d\mathsf P^*}{d\mathsf R}=f(X_T).
\]
因为初值 \(x_0\) 确定，此操作保持初值且满足
\(\mathsf P_T^*=\mu\)。代入定义有
\[
D(\mathsf P^*\Vert\mathsf R)
=\int\log f(z)\,\mu(dz)
=D(\mu\Vert\mathsf R_T).
\]
结合命题 1 所用的数据处理不等式，
\[
\boxed{\inf_{\mathsf P:\,\mathsf P_T=\mu}
D(\mathsf P\Vert\mathsf R)
=D(\mu\Vert\mathsf R_T).}
\]
最优过程沿用参考过程给定终点后的条件路径分布。若初始分布本身不是固定点而且需要保持指定分布，单独乘 \(f(X_T)\) 通常会改变初始边缘；这时需要真正的双边缘 Schrödinger 系统，不能套用这一单边缘简式。

在布朗模型中，定义
\[
h(t,x)=\mathbb E_{\mathsf R}\!\left[f(X_T)\mid X_t=x\right].
\]
在 \(h\) 正、光滑且相关可积性成立时，Doob 变换给出
\[
\alpha_t^*=\sigma\nabla\log h(t,X_t),\qquad
v_t^*=\sigma^2\nabla\log h(t,X_t).
\]
这是通过已声明参考动力学与目标分布选择一个控制场。

对于
\[
\mu=\mathcal N(m,S),\qquad S\succ0,
\]
直接对两高斯密度的对数比取 \(\mu\) 期望，得
\[
\boxed{
J_{\rm law}^*
=\frac12\left[
\frac{\|m-x_0\|^2}{c}
+\frac{\operatorname{tr}S}{c}
-d+\log\frac{c^d}{\det S}
\right].
}
\]
此处最优熵确实由有限能量控制实现。一个显式可核验的控制为
\[
\Lambda=S^{-1}-c^{-1}I,\qquad
\ell=S^{-1}m-c^{-1}x_0,\qquad
s=\sigma^2(T-t),
\]
\[
\boxed{
\alpha^*(t,x)=
\sigma(I+s\Lambda)^{-1}(\ell-\Lambda x).
}
\]
因为
\[
I+s\Lambda=(1-s/c)I+sS^{-1}\succ0,\qquad 0\le s\le c,
\]
其线性系数在整个有限区间连续有界。高斯积分给出
\(\nabla\log h=(I+s\Lambda)^{-1}(\ell-\Lambda x)\)；密度过程又是
\(\mathbb E_{\mathsf R}[f(X_T)\mid\mathcal F_t]\)，因而是真鞅。线性 SDE 有有限二阶矩，漂移能量有限，第三节的熵与能量等式适用。

全局能量下界也可独立核验。令 \(\psi=\log h\)，则
\[
\partial_t\psi+\frac{\sigma^2}{2}\Delta\psi
+\frac{\sigma^2}{2}\|\nabla\psi\|^2=0,\qquad
\psi(0,x_0)=0,\quad \psi(T,x)=\log f(x).
\]
对任何有限期望能量且 \(\operatorname{Law}(X_T)=\mu\) 的适应控制，用 Itô 公式配方：
\[
J(\alpha)
=D(\mu\Vert\mathsf R_T)
+\frac12\mathbb E\int_0^T
\|\alpha_t-\sigma\nabla\psi(t,X_t)\|^2dt.
\]
高斯情形中 \(\nabla\psi\) 的线性增长及有限二阶矩保证上述期望合法。这也排除了利用额外随机化降低该已声明模型最优能量的可能，不需要先对每个候选控制建立全路径密度。

特别地，若 \(S=\varepsilon cI,\ \varepsilon>0\)，则
\[
J_{\rm law}^*
=\frac{\|m-x_0\|^2}{2c}
+\frac d2(\varepsilon-1-\log\varepsilon).
\]
固定非零 \(\sigma,T\)，当 \(\varepsilon\downarrow0\) 时，成本以
\((d/2)\log(1/\varepsilon)\) 发散。若 \(S\) 已经奇异，目标高斯分布集中于参考高斯的零测集，相对熵直接为无穷。终端方差变小与终端方差严格为零不是同一验收条件。

## 6. 二次软终端成本：值函数、控制场与成本拆分

现在不硬指定 \(\mu\)，而给定一个终端误差代价
\[
\Phi_\eta(x)=\frac{\|x-y\|^2}{2\eta},\qquad \eta>0,
\]
并求
\[
\inf_\alpha
\left\{
J(\alpha)+\mathbb E\Phi_\eta(X_T)
\right\}.
\]
\(\eta\) 是已声明的终端惩罚尺度；答案 \(y\) 本身不决定它。

在路径测度形式下，令
\[
Z_\eta=\mathbb E_{\mathsf R}e^{-\Phi_\eta(X_T)},\qquad
\frac{d\mathsf P_\eta^*}{d\mathsf R}
=Z_\eta^{-1}e^{-\Phi_\eta(X_T)}.
\]
对任意具有有限目标值的 \(\mathsf P\)，直接展开对数密度得
\[
D(\mathsf P\Vert\mathsf R)+\mathbb E_{\mathsf P}\Phi_\eta
=D(\mathsf P\Vert\mathsf P_\eta^*)-\log Z_\eta.
\]
因此最优总成本等于 \(-\log Z_\eta\)。计算高斯积分：
\[
Z_\eta
=\left(\frac{\eta}{\eta+c}\right)^{d/2}
\exp\!\left(-\frac{\|x_0-y\|^2}{2(\eta+c)}\right),
\]
\[
\boxed{
V_\eta(0,x_0)=
\frac{\|x_0-y\|^2}{2(\eta+c)}
+\frac d2\log(1+c/\eta).
}
\]
更一般地，
\[
V_\eta(t,x)=
\frac{\|x-y\|^2}{2[\eta+\sigma^2(T-t)]}
+\frac d2\log\left(1+\frac{\sigma^2(T-t)}{\eta}\right),
\]
\[
\boxed{
\alpha_\eta^*(t,x)
=\frac{\sigma(y-x)}{\eta+\sigma^2(T-t)}.
}
\]
它对应的实际漂移是
\(\sigma^2(y-x)/[\eta+\sigma^2(T-t)]\)，不能漏掉一个 \(\sigma\)。

最优终端分布为
\[
\boxed{
m_\eta=\frac{\eta x_0+cy}{\eta+c},\qquad
S_\eta=\frac{\eta c}{\eta+c}I.
}
\]
有限 \(\eta\) 时，均值一般还不等于 \(y\)，协方差严格正定。总成本由以下两项组成：
\[
J_\eta^*
=
\frac{c\|x_0-y\|^2}{2(\eta+c)^2}
+\frac d2\left[
\log(1+c/\eta)-\frac c{\eta+c}
\right],
\]
\[
\mathbb E\Phi_\eta(X_T)
=
\frac{\eta\|x_0-y\|^2}{2(\eta+c)^2}
+\frac{dc}{2(\eta+c)}.
\]
二者相加才是 \(V_\eta(0,x_0)\)。不能把上述值函数误记成纯控制能量。

### 不依赖 Novikov 检验的直接验证

在本节固定常数 \(\sigma>0\) 的模型中，还能直接验证任意渐进可测、有限期望能量的控制，不必先假设其全路径密度已存在。

上述 \(V_\eta\) 满足
\[
\partial_tV_\eta+\frac{\sigma^2}{2}\Delta V_\eta
-\frac{\sigma^2}{2}\|\nabla V_\eta\|^2=0,\qquad
V_\eta(T,x)=\Phi_\eta(x).
\]
有限 \(J\) 保证 \(X\) 有足够的二阶矩；固定 \(\eta>0\) 时
\(\nabla V_\eta\) 至多线性增长，Itô 公式中的随机积分可以取零期望。对任意这类控制配方得精确恒等式
\[
\boxed{
J(\alpha)+\mathbb E\Phi_\eta(X_T)
=
V_\eta(0,x_0)
+\frac12\mathbb E\int_0^T
\|\alpha_t+\sigma\nabla V_\eta(t,X_t)\|^2dt.
}
\]
这证明了全局最优性与给出的最优控制。

它还给出更强的特定模型结论：若某个这样的控制满足 \(X_T=y\) 几乎处处，则对每个 \(\eta>0\) 都有
\[
J(\alpha)\ge V_\eta(0,x_0).
\]
右侧随 \(\eta\downarrow0\) 发散，矛盾。因此在这个固定非零常数扩散、固定时刻、确定性初终值、适应且有限期望归一化能量的模型中，硬终点不可达；这个证明不靠“Novikov 未通过”作为理由。它也没有对不同噪声模型、其他代价或随机命中时刻作出无条件断言。

## 7. 硬 Brownian bridge 的期望能量为何发散

把软控制的分母形式推到硬边界，会得到 \(t<T\) 上的桥方程
\[
dX_t=\frac{y-X_t}{T-t}\,dt+\sigma\,dW_t.
\]
它的均值与协方差为
\[
\mathbb E X_t=x_0+\frac tT(y-x_0),\qquad
\operatorname{Cov}(X_t)=\sigma^2\frac{t(T-t)}{T}I.
\]
对应归一化控制为
\(\alpha_t=(y-X_t)/[\sigma(T-t)]\)，所以
\[
\mathbb E\|\alpha_t\|^2
=\frac{\|y-x_0\|^2}{\sigma^2T^2}
+\frac{d\,t}{T(T-t)}.
\]
在 \(0<s<T\) 上积分：
\[
\boxed{
J_{[0,s]}
=
\frac{\|y-x_0\|^2s}{2\sigma^2T^2}
+\frac d2\left(\log\frac T{T-s}-\frac sT\right).
}
\]
当 \(s\uparrow T\)，期望能量发散。桥过程在任何严格短于 \(T\) 的区间上可以相对于参考过程绝对连续；固定完整终点后，完整区间的路径测度是奇异的。局部可定义的适应桥过程与全区间有限能量控制因此并不矛盾。本稿只需要且只声称上述期望能量发散，没有把它换成未经另外证明的任意逐路径结论。

## 8. 不能省去的条件与具体反例

### 8.1 随机命中时刻和随机终端变量

零控制的一维布朗运动已经能以正概率在固定期限 \(T\) 之前命中一个给定水平；例如从水平下方出发，事件 \(X_T>y\) 有正概率，连续性保证此前经过 \(y\)。这不意味着它在预先指定的时刻 \(T\) 恰等于 \(y\)。

若随机目标是 \(\xi=x_0+\sigma W_T\)，零控制直接满足 \(X_T=\xi\)。因此“有限能量适应控制绝不可能命中目标”是过强且错误的说法。命题 1 与第六节讨论的是明确的参考律和固定时刻确定性目标。

### 8.2 把未来噪声当成现在已知信息会得到伪解

形式上取
\[
\alpha_t=\frac{y-x_0-\sigma W_T}{\sigma T},\qquad 0\le t\le T,
\]
代入积分式确实得到 \(X_T=y\)，且形式期望能量为
\[
\frac{\|y-x_0\|^2}{2\sigma^2T}+\frac d2<\infty.
\]
但它依赖未来的 \(W_T\)，不是布朗过滤下的适应控制。把过滤预先扩大到知道 \(W_T\) 后，原来的 \(W\) 也不再是该过滤下的布朗运动。将同一桥的分布改用合法的 Brownian innovation 表示，便回到第七节的奇异漂移与发散能量。事后拥有一个已实现的 output，不能被当作事前免费获知未来噪声。

### 8.3 扩散在末端退化时，有限“物理能量”不排除精确固定终点

考虑一维、时间变化扩散 \(\sigma(t)=T-t\)，并直接构造
\[
X_t=(1-t/T)x_0+(T-t)W_t.
\]
Itô 微分给出
\[
dX_t=(-x_0/T-W_t)\,dt+(T-t)\,dW_t,\qquad X_T=0.
\]
漂移适应，而且
\[
\frac12\mathbb E\int_0^T|-x_0/T-W_t|^2dt
=\frac{x_0^2}{2T}+\frac{T^2}{4}<\infty.
\]
零漂移参考过程的终端分布仍是
\(\mathcal N(x_0,T^3/3)\)，所以精确固定终点后的路径 KL 仍为无穷。没有矛盾，因为噪声归一化能量为
\[
\frac12\int_0^T
\frac{x_0^2/T^2+t}{(T-t)^2}\,dt=+\infty.
\]
扩散在每个 \(t<T\) 都非零，却没有统一正下界。这个反例明确说明：未归一化漂移平方与噪声归一化能量必须分开。对于标量扩散，若另外有 \(\sigma(t)^2\ge\lambda>0\)，则归一化能量不超过物理能量的 \(1/\lambda\) 倍；该附加条件才消除了这里的反例机制。

### 8.4 有正参考概率的答案事件可以具有有限熵成本

若终端目标是集合 \(A\)，且
\[
p=\mathsf R_T(A)>0,
\]
则
\[
\frac{d\mathsf P_A^*}{d\mathsf R}
=\frac{\mathbf1_{\{X_T\in A\}}}{p}
\]
满足 \(\mathsf P_A^*(X_T\in A)=1\)，且
\[
\boxed{D(\mathsf P_A^*\Vert\mathsf R)=-\log p<\infty.}
\]
它也是该事件约束下的最小熵解：对任意支撑于该事件的候选路径律，展开条件参考密度可得
\[
D(\mathsf P\Vert\mathsf R)
=D(\mathsf P\Vert\mathsf P_A^*)-\log p.
\]
在 canonical Brownian 的有限熵控制表述中，[1] 的规范漂移结果给出相同的有限归一化能量；这里无需把终端可能为零的密度硬塞进一个处处正的 Novikov 充分条件。

因此，有限精度区间、离散 token、答案类别或原生 Q24 状态不能一概用连续 Dirac 障碍否定。必须检查“成功答案”在所选参考模型中对应什么事件、概率是否为零。即使数学上存在上述条件控制，求出高维条件势、完成真实前向验收和付清通信成本仍是另一项工作。

### 8.5 参考动力学与控制通道不能暗中更换

固定非零噪声下把终端方差压至零，与先把噪声设为零，是不同极限。此前已经证明的确定性最小能量端点场使用 \(\Sigma=0\)，不会被本稿否定。另一方面，若真实控制只能作用在噪声子空间之外，或不能作用于所有需要改变的方向，单纯的 Girsanov 漂移替换与这里的闭式公式并不自动适用；必须核验具体通道、参考支持和可达性。

## 9. 对 PFT、Hepta Cell 与 HIA 的具体含义

原总说明把 PFT 训练状态写为 \(X=(U,M,C)\)，其中包含参数、优化器记忆和上下文。本稿的 \(X\) 是一个明确声明的随机控制状态，并未把 prompt 重新解释成整个训练状态初值，也未把 answer 解释成全部最终参数。

在第六节特定的噪声对齐、二次能量、零 discount 模型中，成本值函数为 \(V_\eta\)，采用 PFT 的 utility 符号就是
\[
Y=-V_\eta,\qquad g=-\Phi_\eta,\qquad
r=\tfrac12\|\alpha\|^2,\qquad F=-r.
\]
沿最优受控 forward 过程，
\[
Z^{\rm cost}=\sigma\nabla V_\eta,\qquad
Z^{\rm utility}=-\sigma\nabla V_\eta=\alpha_\eta^*.
\]
这个最后的等式只在已经声明的控制通道和代价归一化下成立；它说明如何从该值函数生成控制，不等于恢复任意 LLM 历史权重，也不把 utility 的噪声系数普遍等同于参数梯度或 PMP costate。

实际建模时至少要固定以下数学输入：参考动力学与噪声、初始完整状态、允许的控制通道、终端是均值/分布/事件还是损失函数、代价权重，以及运行时可用的信息。改变 \(\eta\)、参考方差、prior 或保留任务，通常会改变所选控制场；只有目标答案并不足以唯一决定这些选择。

Hepta 的分片统计、共享控制与确定性准入可以帮助协调和验证一个已经定义好的子问题；HIA 的算子、量化与执行合同可以承接该问题的离散实现。它们不把正概率事件与连续单点变成同一个对象，也不能免费消除随机终态的不确定性。本稿没有新增原生或 HIA 执行记录、真实 LLM 质量收益、同质量总成本优势或跨节点采用证据。以上成本为所声明连续模型的解析结果，现有开放实验义务继续按原回执与 blocker 记录保留。

## 10. 证据、原始文献与审阅范围

本稿逐式自证了 Dirac 障碍、常数均值控制、高斯终端控制、二次软边界的值函数与配方恒等式、桥的截断能量，以及扩散退化和非适应控制反例。未新增数值实验；共享 executor 离线不影响上述数学推导和原始文献核验。保存为新增 Git blob，未改旧文档、实现或分支引用。

1. Christian Léonard (2012), **Girsanov Theory Under a Finite Entropy Condition**, in *Séminaire de Probabilités XLIV*, Lecture Notes in Mathematics 2046, pp. 429–465. [出版方与 DOI](https://link.springer.com/chapter/10.1007/978-3-642-27461-9_20)；[作者全文](https://leonard.perso.math.cnrs.fr/papers/2012-Leonard-Girsanov%20theory%20under%20a%20finite%20entropy%20condition.pdf)；[arXiv 1101.3958](https://arxiv.org/abs/1101.3958)。核读作者全文第 2 节，尤其 Theorem 2.4：等式所需参考唯一性条件和有限熵假设保留；作者当前 PDF 注明的修订日期不改写正式出版年份。
2. Christian Léonard (2014), **A survey of the Schrödinger problem and some of its connections with optimal transport**, *Discrete and Continuous Dynamical Systems* 34(4), 1533–1574, DOI 10.3934/dcds.2014.34.1533. [正式期刊页](https://www.aimsciences.org/article/doi/10.3934/dcds.2014.34.1533)；[作者 arXiv 全文](https://arxiv.org/pdf/1308.0215)。核读 Proposition 2.3 以及附录 (A.8)–(A.10)。该文期刊为 DCDS，不能误记为 Probability Surveys。
3. 项目基线：INVERSE_FIELD_DERIVATION.zh-CN.md，blob 0df4b76bb775d33ce03fa584fd945ed3c4999c8b；[PFT 修订源](https://github.com/TrillionniumFoundation/hepta-papers/blob/eb75772c05bad353a55996588692651ffc946d01/papers/LLM_theory/source/JMLR.tex)。本稿保留其 \(g=-\Phi,\ F=-r-\delta Y,\ V=-Y\) 的 utility/cost 区分。
