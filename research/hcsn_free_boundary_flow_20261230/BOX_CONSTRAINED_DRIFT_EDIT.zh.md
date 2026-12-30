# 二维实际参数盒中的漂移编辑：可达性与最小能量

2026-12-30。本文为纯数学推导；科学求值、oracle 调用、拟合、训练和实际参数写入均为 **0**。不修改现有八目标冻结程序、目标列表、拒绝规则或已保存结果，也不引用尚未观察到的接受数量。

本文解决一个有限二维问题：给定当前真实梯度、指定线性响应和实际参数盒，先判断是否存在任何可行增量，再给出唯一的最小漂移能量解。**某条无约束提案越界，不等于整个盒内不存在该线性响应；线性响应可达，也不等于真实非线性目标能够被精确实现。**

有限响应控制沿用 [CONTINUOUS_DRIFT_WEIGHT_PROGRAMMING.zh.md](CONTINUOUS_DRIFT_WEIGHT_PROGRAMMING.zh.md)（SHA256 `21def88c383830035b2de60189816d855fa1e78bef62a69d1bd1e1d2e81ba364`）及 [NDU_CONTINUOUS_DRIFT_EDIT.zh.md](NDU_CONTINUOUS_DRIFT_EDIT.zh.md)（SHA256 `9b50e8d9e5d7b4f08542dd9927d1aeccf649e4cfd481bde650a2735c5458154a`）的固定 canonical payoff、确定漂移特征与严格误差前提。本文不补全未知真实 checkpoint 到该模型的映射。

## 1. 问题与能量

固定 T>0、确定特征 \((1,t/T)\)，当前参数 \(\theta=(a,b)^T\) 满足

\[
\theta\in C=[-1/4,1/4]^2.
\]

定义实际允许的增量矩形

\[
L_j=-1/4-\theta_j,\qquad
U_j=1/4-\theta_j,\qquad
\mathcal B_\theta=[L_1,U_1]\times[L_2,U_2].
\tag{1}
\]

每个区间包含零，宽度均为 1/2。若当前点本就不在 C 内，本文的“从合法父点编辑”合同不成立，应先报告该输入问题。

给定 \(g=(g_a,g_b)^T\in\mathbb R^2\)、d∈R，考虑

\[
\min_{\delta\in\mathbb R^2}\ \mathcal E(\delta)=\delta^TG\delta,
\quad g^T\delta=d,\quad \delta\in\mathcal B_\theta,
\]

\[
G=T\begin{pmatrix}1&1/2\\1/2&1/3\end{pmatrix},\qquad
G^{-1}=\frac1T\begin{pmatrix}4&-6\\-6&12\end{pmatrix}.
\tag{2}
\]

\[
\mathcal E(\delta)
=T\left[\left(\delta a+\frac{\delta b}{2}\right)^2
+\frac{\delta b^2}{12}\right].
\tag{3}
\]

因此 G 正定，非零增量的能量严格为正。这是完整日历的漂移 L2 能量，不是训练算力或设备能耗。g 可以是当前 count、NDU F 或 NDU U 的梯度，但一次问题中必须使用同一个明确目标。

## 2. 整个盒内的严格线性可行范围

令

\[
d_-=\sum_{j=1}^2\min(g_jL_j,g_jU_j),\qquad
d_+=\sum_{j=1}^2\max(g_jL_j,g_jU_j).
\tag{4}
\]

也可利用盒的对称中心写成

\[
\boxed{
d_-=-g^T\theta-\frac{|g_a|+|g_b|}{4},\qquad
d_+=-g^T\theta+\frac{|g_a|+|g_b|}{4}.}
\tag{5}
\]

精确可行性判据为

\[
\boxed{\exists\delta\in\mathcal B_\theta:\ g^T\delta=d
\quad\Longleftrightarrow\quad d\in[d_-,d_+].}
\tag{6}
\]

证明：线性函数在矩形上的最小／最大值分别由各坐标端点取得；矩形是凸集，两个极值点的连段产生整个闭区间。因此没有遗漏区间内部的值。等价地，新参数 z=θ+δ 属于 C，\(g^T\delta=g^Tz-g^T\theta\)，而 \(g^TC=[-\|g\|_1/4,\|g\|_1/4]\)。

当前 θ 合法使 \(d_-\le0\le d_+\)。当 g≠0 时，区间宽度为 \((|g_a|+|g_b|)/2>0\)。全部退化情形是：

| 情况 | 可行性与最优解 |
|---|---|
| g=0、d≠0 | 不可行。 |
| g=0、d=0 | 全增量矩形可行，唯一最小能量解为 δ=0。 |
| g≠0、d=0 | δ=0 可行且唯一达到零能量，故仍为唯一最优解。 |
| g≠0、d 在区间外 | 整个盒内的该线性响应不可行。 |
| g≠0、d 在闭区间内 | 可行集为一个闭线段或单点；下节给唯一最优解。 |

这里判断的是给定 g 的**线性化响应**。不能把式(6)改读成 \(Q(\theta+\delta)=Q(\theta)+d\) 的非线性反解定理。

## 3. 唯一最优解：直线与盒交段上的投影

以下取 g≠0。定义

\[
D=g^TG^{-1}g
=\frac{(2g_a-3g_b)^2+3g_b^2}{T}>0,
\]

\[
\delta_0=\frac{dG^{-1}g}{D},\qquad
z=(-g_b,g_a)^T.
\tag{7}
\]

所有满足等式的增量恰为

\[
\delta(t)=\delta_0+t z,\qquad t\in\mathbb R.
\tag{8}
\]

因为 \(g^Tz=0\)，且

\[
\delta_0^TGz=\frac dD g^Tz=0,
\qquad
H=z^TGz
=T\left[\left(g_b-\frac{g_a}{2}\right)^2+\frac{g_a^2}{12}\right]>0,
\]

\[
\boxed{\mathcal E(\delta(t))=d^2/D+H t^2.}
\tag{9}
\]

每个坐标的盒条件给出一个 t 区间：

\[
I_j=\begin{cases}
[(L_j-\delta_{0,j})/z_j,(U_j-\delta_{0,j})/z_j],&z_j>0,\\
[(U_j-\delta_{0,j})/z_j,(L_j-\delta_{0,j})/z_j],&z_j<0,\\
\mathbb R,&z_j=0\ \text{且}\ L_j\le\delta_{0,j}\le U_j,\\
\varnothing,&z_j=0\ \text{且上述条件不成立}.
\end{cases}
\tag{10}
\]

若任意 Ij 为空，问题不可行。否则令

\[
I_1\cap I_2=[t_-,t_+],\quad
t_-=\max_j\inf I_j,\quad t_+=\min_j\sup I_j.
\tag{11}
\]

非零 z 至少有一坐标非零，所以非空交段的两端有限。若 \(t_->t_+\) 则不可行；该判据与式(6)等价。

定义标量投影

\[
t_* = \operatorname{proj}_{[t_-,t_+]}(0)
=\begin{cases}
t_-,&t_->0,\\
t_+,&t_+<0,\\
0,&t_-\le0\le t_+.
\end{cases}
\]

\[
\boxed{\delta_{\rm box}=\delta_0+t_*z,\qquad
\mathcal E_{\rm box}=d^2/D+H t_*^2.}
\tag{12}
\]

式(9)说明它是唯一最优解；交段退化为单点时亦然。若无约束解 δ0 已在盒内，t*=0，恢复原最小能量解。否则最优解落在交段最近于零的端点，至少有一个盒面活动。

这里投影的是**等式直线上的一个标量参数**。它不是把 δ0 的两个坐标分别裁剪到盒内；一般的逐坐标裁剪会破坏 \(g^T\delta=d\)。

## 4. 等价的有限活动集构造

也可不显式构造 t 区间，而枚举至多五个候选：

1. 若 δ0 在盒内，保留 δ0。
2. 若 \(g_b\ne0\)，对 \(\delta a=L_1,U_1\)，计算 \(\delta b=(d-g_a\delta a)/g_b\)，只保留另一坐标合法的点。
3. 若 \(g_a\ne0\)，对 \(\delta b=L_2,U_2\)，计算 \(\delta a=(d-g_b\delta b)/g_a\)，只保留另一坐标合法的点。

删除重复点后，取能量最小者。可行集的端点一定出现在这些盒面交点中；若最优点在交段内部，则必为 δ0。因此该构造和式(12)等价。若约束直线与某一盒面重合，其两个端点仍由另一对盒面取得，不应因某个分母为零而错误报告不可行。

单个梯度分量为零时，还可直接写出：

\[
g_b=0,\ g_a\ne0:\quad
\delta a=d/g_a\in[L_1,U_1],\qquad
\delta b=\operatorname{proj}_{[L_2,U_2]}(-3\delta a/2),
\]

\[
g_a=0,\ g_b\ne0:\quad
\delta b=d/g_b\in[L_2,U_2],\qquad
\delta a=\operatorname{proj}_{[L_1,U_1]}(-\delta b/2).
\tag{13}
\]

这里裁剪的是不进入响应等式的自由坐标，是已推导的受约束最优解，与一般情形的错误逐坐标裁剪不同。若固定坐标不合法，则问题不可行。

## 5. 下边界 a=-1/4 与仅修改 b 的候选

当 a=-1/4 时，允许 \(0\le\delta a\le1/2\)。若另要求精确保留 a，即 \(\delta a=0\)，且 \(g_b\ne0\)，则唯一指定响应候选为

\[
\boxed{\delta a=0,\qquad \delta b=d/g_b,\qquad
-1/4-b\le d/g_b\le1/4-b,\qquad
\mathcal E_b=\frac T3\frac{d^2}{g_b^2}.}
\tag{14}
\]

区间条件是这个受保护子问题的精确可行条件。它是固定 a 条件下的最小能量解，不自动等于整个二维盒中的最优解。若 gb=0、d≠0，则仅 b 方向不可达，但整个二维盒仍可能通过正的 δa 达到响应。若 gb=d=0，受保护子问题的唯一最小能量解仍为零。

当 b 在盒内部且 gb≠0 时，正负两种足够小的 d 均满足式(14)。在 b 的某一端点则须核所需方向，不能只根据 gb 非零断言两种响应都可行。

特别在 \(\theta=(-1/4,0)\)，式(5)化为

\[
d_- =\frac{\min(g_a,0)}2-\frac{|g_b|}4,
\qquad
d_+ =\frac{\max(g_a,0)}2+\frac{|g_b|}4.
\tag{15}
\]

所以即使 ga<0 导致某些正响应提案向 a 的盒外移动，只要 gb≠0，整个盒仍存在正线性响应。

一个**纯代数例子，不是观测到的模型梯度或接受结果**：取 \(g=(-2,-1)\)、\(\theta=(-1/4,0)\)、\(0<d\le1/4\)。无约束解为

\[
\delta_0=(-d/2,0),
\]

沿该方向任何正步都会违反 a 的下界。但式(12)的盒内唯一最优解是

\[
\boxed{\delta_{\rm box}=(0,-d),\qquad
\mathcal E_{\rm box}=Td^2/3.}
\tag{16}
\]

该点保持 \(g^T\delta=d\)。这直接反驳“无约束提案越界，所以目标线性响应在盒内不可达”的推断。

对任意盒内父点，存在正线性响应当且仅当 d+>0。等价的坐标条件是：至少存在 j，使得 \(g_j>0\) 且 \(\theta_j<1/4\)，或者 \(g_j<0\) 且 \(\theta_j>-1/4\)。若 d+=0，只能排除当前梯度的正线性响应；在未证明目标凹性的情况下，不能据此排除更高阶或较大幅度的非线性增益。

## 6. 接到真实有限响应与 NDU 增益

设目标 Q 在相关编辑线段上满足统一 Hessian 界

\[
|\delta^T\nabla^2Q(\vartheta)\delta|
\le2c_Q\delta^TG\delta,
\qquad c_Q\ge0,
\tag{17}
\]

且 g 是当前真实梯度。则对式(12)的可行最优解，

\[
\boxed{|Q(\theta+\delta_{\rm box})-Q(\theta)-d|
\le c_Q\mathcal E_{\rm box}.}
\tag{18}
\]

可用的受限对象及常数如下；其 payoff、噪声、reset、特征与目标身份必须满足相应前稿条件。

| Q | 统一余项系数 cQ |
|---|---|
| 固定 canonical 计数的期望 M | \(K\varphi(1)/\sigma^2\) |
| 固定有界 payoff 的 NDU 评分 F | \(B_F/(2\sigma^2)\) |
| 同一 NDU 的隐式效用 U | \(B_U/(2\sigma^2)\) |

这里 \(B_F=\varphi(1)(2R+\lambda R^2)+\lambda R^4/32\)，BU 的定义及假设见上述 NDU 推导。一般瞬时密度、任意模型读出或未识别的真实 checkpoint 不能自动使用这些常数。

若 d≠0、\(0<\eta<1\)，且

\[
c_Q\mathcal E_{\rm box}\le\eta|d|,
\tag{19}
\]

则真实响应与 d 同号，且偏离目标相对变化的误差不超过 η|d|。对 Q=F 且 d>0，由 \(\kappa U+\varepsilon\log\cosh U=F\)、\(\kappa>\varepsilon\ge0\)，

\[
\boxed{\Delta U\ge
\frac{d-c_F\mathcal E_{\rm box}}{\kappa+\varepsilon}
\ge\frac{(1-\eta)d}{\kappa+\varepsilon}>0.}
\tag{20}
\]

盒限制后的能量一般大于 d²/D，必须用式(12)的真实能量，不能继续套无约束提案的较小余项。在同一个线性响应和盒内，式(12)同时最小化 cQ 乘能量这个统一二阶误差上界；它不证明真实非线性误差在所有候选中最小。

对仅 b 的受保护候选，式(18)具体为

\[
|\Delta Q-d|\le \frac{c_QT}{3}\frac{d^2}{g_b^2}.
\tag{21}
\]

给定固定非零 gb，在盒有相应余量时，可以选择足够小的非零 d 使该界严格小于 |d|。

更一般地，只要 d+>0，取任意可行 v 使 \(d_0=g^Tv>0\)。盒凸性保证 \(\alpha v\) 对 \(0\le\alpha\le1\) 可行；对响应 \(d=\alpha d_0\) 的盒最优解，有

\[
\mathcal E_{\rm box}(\alpha d_0)\le\alpha^2\mathcal E(v),
\qquad
\Delta Q\ge\alpha d_0-c_Q\alpha^2\mathcal E(v)>0
\tag{22}
\]

只要 α>0 足够小。该非空改善结论针对连续实参数；固定 Q32 网格可能将过小提案舍为零，不能从式(22)推出任意指定存储精度下都存在被接受的非零编辑。

## 7. 真实梯度、区间梯度与可行性判断的区别

式(5)—(16)是**给定精确 g** 的完整结论。如果工程中只有严格包含区间 \(g_j\in I_j\)，使用某个精确有理中点 \(\widehat g\) 代入求解，可得到对名义约束 \(\widehat g^T\delta=d\) 的唯一最小能量解，但不能把它称为对未知真 g 的最优解，也不能据此把名义不可行等同于真实不可行。

这种名义求解仍可用来构造候选；下一节的真实梯度包含门决定它是否具有实际增益保证。它不需要假装中点就是真梯度。

如果只想在区间信息下排除可行性，一个简单保守外界为

\[
\underline d_{\rm outer}=\sum_j
\min\{L_j\inf I_j,L_j\sup I_j,U_j\inf I_j,U_j\sup I_j\},
\]

\[
\overline d_{\rm outer}=\sum_j
\max\{L_j\inf I_j,L_j\sup I_j,U_j\inf I_j,U_j\sup I_j\}.
\tag{23}
\]

若 d 在此外区间之外，则任何所包含梯度都不能在盒内产生该线性响应；在此外区间之内则不能据此断言真梯度的可行性，更不能断言同一个 δ 对所有梯度都精确满足等式。

## 8. Q32 或其他实际存储后的残差与曲率门

本文求解的是连续盒约束问题，不是整数格上的最优问题。将新参数存储或量化后，应从实际读回值定义

\[
\delta_{\rm app}=\theta_{\rm stored,new}-\theta_{\rm stored,parent},
\]

重新核对父输入身份、\(\theta_{\rm stored,new}\in C\) 和声称的保护等式。量化通常会破坏 \(g^T\delta=d\)，不能继续把式(18)的 d 当成精确线性响应，也不能继承连续解的最优性。

给定真梯度的严格分量包含 Ij，使用向外运算构造

\[
I_{\rm lin}\supseteq\sum_j\delta_{{\rm app},j}I_j,
\quad
\overline r_{\rm lin}=\max|I_{\rm lin}-d|,
\quad
\overline E\ge\delta_{\rm app}^TG\delta_{\rm app}\ge0,
\quad \overline c_Q\ge c_Q.
\]

\[
\boxed{|\Delta Q-d|\le
\overline r_{\rm lin}+\overline c_Q\overline E
=:\mathcal B_{\rm app}.}
\tag{24}
\]

当 \(\mathcal B_{\rm app}\le\eta|d|\)、d≠0、η<1，才得到真实响应的同号及相对误差保证。Q=F 且 d>0 时，

\[
\boxed{\Delta U\ge
\frac{d-\mathcal B_{\rm app}}{\kappa+\varepsilon}>0.}
\tag{25}
\]

若只要求正增益而没有预设 d，也可直接使用

\[
\inf I_{\rm lin}-\overline c_F\overline E>0
\tag{26}
\]

及相同的 NDU 单调转换。实际零增量不满足严格正增益门。拒绝或无变化须保留父参数，不把它们记为成功非零编辑。

上述门对同一个真实基点的相对响应无需额外基值误差；若目标是一个独立给定的绝对读出或绝对 U 值，则仍须加入基值、隐式根和实际标量计算的包含误差，不能把近似基值直接消去。读出的物理范围也需独立核对，例如计数目标不得被误写成已可达的负数或大于 K 的值。

本问题的 G 有精确解析形式；若 T 及存储增量是精确有理输入，能量可用 Fraction 计算。一般浮点求值、近似梯度、矩阵求逆或 quad 报告的误差不能自动充当上述包含界。额外的实现漂移误差、payoff 身份变化或参数不属于确定仿射漂移时，也不能只靠这个二维几何解补足合同。

## 9. 对当前冻结实验的含义与边界

本文证明了一个比“只试无约束方向”更完整的数学候选生成规则，并严格区分三个层次：

- 某条候选或射线不可行；
- 整个盒内指定线性响应不可行；
- 某个真实非线性目标不可达。

这三个命题不等价。已有冻结程序若拒绝某条无约束提案，应保留该真实拒绝结果及原方法范围；不能追加本文的候选后回写原接受记录，也不能把原拒绝扩大成整个模型的不可达性结论。

若后续实现式(12)或活动集构造，应单独冻结源码、梯度来源、量化方法和实际响应门，再记录真实 oracle／算术／写入成本。本文没有额外调用 oracle，没有执行新候选或改变八个冻结目标，也没有证明真实多模态 checkpoint 的原任务收益已被识别为这些 canonical count/NDU 读出。
