# 逐样本权重编辑的数学作用域

本文区分理想实数线性模型、实际 F32 因子、分类风险与 NDU 价值。下列等式为理想模型的数学结论；数值实验记录残差与物理前向误差，没有宣称进行了有向舍入的形式化验证。

## 1. 样本内中心化与可编辑子空间

设训练状态 $i=1,\ldots,n$ 有 $K=7$ 个选项隐藏向量 $h_{ij}\in\mathbb R^d$。最终共享读出行变化为 $\delta\in\mathbb R^d$。定义

$$
x_{ij}=h_{ij}-\frac1K\sum_{a=1}^K h_{ia},\qquad
t_{ij}=m\left(\mathbf1[y_i=j]-\frac1K\right)
-\left(z^0_{ij}-\frac1K\sum_a z^0_{ia}\right).
$$

softmax 对每个样本的共同 logit 平移不变。理想实数前向中，中心化 logit 的变化恰为 $x_{ij}^{\mathsf T}\delta$。将其堆叠为 $X\in\mathbb R^{nK\times d}$ 与 $t\in\mathbb R^{nK}$，冻结平方目标为

$$
\min_{\|\delta\|_2\le r_-}\frac12\|X\delta-t\|_2^2,\qquad
r_-=r(1-10^{-5}).
$$

这里的余量用于实际 F32 因子量化后仍满足名义半径 $r$。它不是性能正则的事后选择。主实现对原始 F32 logit 进行中心化，存在极小的共同模式舍入残差；独立诊断把其 SSE 单列，约为 $3.63\times10^{-11}$，没有将它当作有意义的表示缺失。

## 2. 类均值拟合丢失的精确项

固定类别 $j$，令 $\bar x_j=n^{-1}\sum_i x_{ij}$，$\bar t_j=n^{-1}\sum_i t_{ij}$。对任意 $\delta$：

$$
\begin{aligned}
\sum_{i,j}(x_{ij}^{\mathsf T}\delta-t_{ij})^2
={}&n\sum_j(\bar x_j^{\mathsf T}\delta-\bar t_j)^2\\
&+\sum_{i,j}
\left((x_{ij}-\bar x_j)^{\mathsf T}\delta-(t_{ij}-\bar t_j)\right)^2.
\end{aligned}
$$

证明只需把每个残差分成其类别均值和零均值偏差。交叉项包含
$\sum_i(x_{ij}-\bar x_j)=0$ 以及 $\sum_i(t_{ij}-\bar t_j)=0$，因而严格为零。

只保留七个类别均值，相当于只优化第一项。第二项依赖状态变化与目标的共同变化，通常无法从第一项恢复。

一个严格的二状态、二类别例子令基线 logit 为零，$d=1$：

$$
(x_{11},x_{12})=(1,-1),\qquad
(x_{21},x_{22})=(-1,1),\qquad
y_1=1,\quad y_2=2.
$$

两类平均对比向量和平均目标均为零，均值目标的最小范数解是 $\delta=0$。完整目标在 $\delta=m/2$ 达到零误差，两个状态都得到正确最大值。这个例子证明平均操作可能抹去可利用的状态关联；它不证明真实归档中的状态信息能够跨时间迁移。

## 3. SVD 下界与范数约束解

先设 $X=U\Sigma V^{\mathsf T}$ 是保留所有非零奇异值的精确 SVD。任意 $\delta$ 都满足

$$
\|X\delta-t\|_2^2
=\|\Sigma V^{\mathsf T}\delta-U^{\mathsf T}t\|_2^2
+\|(I-UU^{\mathsf T})t\|_2^2.
$$

所以固定表示的无约束最小平方误差为

$$
L_{\rm irr}=\|(I-UU^{\mathsf T})t\|_2^2.
$$

任何半径约束都会使最小误差不低于该值。实验代码的秩则按冻结的浮点阈值截断为 669；重新分解得到的保留奇异谱与主运行逐位相同。因此实际报告的 $L_{\rm irr}$ 对应截断模型 $X_r=U_r\Sigma_r V_r^{\mathsf T}$，或限制在 $\operatorname{span}(V_r)$ 的理想精确 SVD 搜索空间。它不能无条件作为原始全矩阵在无限大权重预算下的绝对下界。

令 $X=X_r+E$，$P_\perp=I-U_rU_r^{\mathsf T}$。当 $\|\delta\|_2\le r$ 时，投影与反三角不等式给出更一般的界：

$$
\|X\delta-t\|_2^2
\ge\left[\max\left(0,\|P_\perp t\|_2-r\|E\|_2\right)\right]^2.
$$

这也覆盖 F32 量化使参数轻微离开保留子空间的情况，但需要相应的余项范数界。当前聚合只给出保留秩目标的数值下界，没有通过有向舍入证明原矩阵的 $\|E\|_2$。上述结论都不构成 CE、分类准确率、分布外风险或 NDU 的误差下界。

约束问题的最小范数解为

$$
\delta_\lambda
=V\operatorname{diag}\left(\frac{s_k}{s_k^2+\lambda}\right)U^{\mathsf T}t.
$$

若 $\lambda=0$ 已可行，采用无约束最小范数解；否则选择唯一使
$\|\delta_\lambda\|_2=r_-$ 的 $\lambda>0$。各坐标范数随 $\lambda$ 单调下降，可用冻结的二分规则求解。

连续解的 KKT 条件为

$$
X^{\mathsf T}(X\delta-t)+\lambda\delta=0,\quad
\lambda\ge0,\quad
\|\delta\|_2\le r_-,\quad
\lambda(\|\delta\|_2^2-r_-^2)=0.
$$

## 4. 充分收敛迭代核对

固定同一个 $\lambda>0$，令 $G=X^{\mathsf T}X+\lambda I$、$b=X^{\mathsf T}t$。零初值 PCG 在原始坐标求解 $G\delta=b$，只使用 $G$ 的对角作为预条件器，没有把解析解作为初值。

设实际计算的正规方程残差为 $e=G\hat\delta-b$。理想实数算术中，$G\succeq\lambda I$ 给出

$$
\|\hat\delta-\delta_\lambda\|_2\le\frac{\|e\|_2}{\lambda},
\qquad
f_\lambda(\hat\delta)-f_\lambda(\delta_\lambda)
\le\frac{\|e\|_2^2}{2\lambda},
$$

其中 $f_\lambda(\delta)=\tfrac12\|X\delta-t\|_2^2+\tfrac\lambda2\|\delta\|_2^2$。数值报告同时给出绝对残差、相对残差、上述公式值和与解析解的实际距离。

这项核对共享解析候选的 dual multiplier，因而不是从零独立搜索整个训练方案。它回答的具体问题是：同一个凸目标在充分收敛后，是否仍存在直接求解独有的质量提升。实际结果中，三个核对候选的 935 行 argmax 全部一致；m4_r128 的 F NLL 差约为 $1.49\times10^{-6}$。

## 5. 真正写入的 F32 因子

若最后层原始因子为 $(A_0,B)$，实现写入

$$
A_{32}=\operatorname{float32}(A_0+\delta/B).
$$

实际有效变化必须重新计算：

$$
\delta_{32}=B(A_{32}-A_0).
$$

浮点舍入一般不保证 $\delta_{32}=\delta$。所以报告分别记录连续目标、$\delta_{32}$ 的线性目标、实际 F32 前向质量，以及
$\|\delta_{32}\|_2\le r$ 的直接检查。恢复使用原始 A/B 字节复制；通过减去同一个浮点增量恢复不具有一般可逆性。

原始有效行范数使用 $W_{32}+B_{32}A_{32}$ 的 F64 数学乘加来定义范数。真实前向仍执行未合并的两个 F32 分支，不能用先合并、再舍入的单一 W 来悄悄替换计算图。

## 6. CE 白化坐标、投影和凸 gap

令 $c=\Sigma V^{\mathsf T}\delta$，则 B 的理想中心化 logit 为 $z^0+Uc$，范数球变成

$$
\sum_k\frac{c_k^2}{s_k^2}\le r_-^2.
$$

欧氏投影的 KKT 方程给出

$$
c_k=\frac{v_k s_k^2}{s_k^2+\mu},\qquad \mu\ge0.
$$

对 $n$ 个样本的平均 multiclass CE，softmax Hessian 的谱范数至多 $1/2$；由于 $U$ 的列正交，坐标梯度的全局 Lipschitz 上界可取 $1/(2n)$。

椭球上的线性最小化值为 $-r_-\|s\odot g\|_2$，所以凸 Frank-Wolfe gap 为

$$
\operatorname{gap}(c)=g^{\mathsf T}c+r_-\|s\odot g\|_2.
$$

它上界同一保留秩、同一连续椭球上的 CE 次优性。该 gap 没有包含实际 F32 前向误差，也没有包含未来数据的泛化误差。

## 7. 原生数值误差与观测决策

对同一行，把两组 logits 都减去各自均值，令最大逐坐标差为 $\epsilon$。若参考模型的第一与第二大 logit 差为 $\gamma>2\epsilon$，任一竞争类别与第一名的差最多改变 $2\epsilon$，因此 argmax 不变。

这个条件仅依赖该输入的实际误差与 margin。两个大半径候选在预定 32 例上都满足它，但不能推出其他输入、连续评分分桶、First-Passage 状态、Continuation 或 NDU 决策在所有情况下保持一致。分类概率校准、缺价风险和收益目标需要单独验收。

