# 原StreamingRidge目标的精确后验误差界

本节对应实际 `backend.py` 的平方损失总和以及不惩罚bias的ridge，源SHA256为 `da220cea8c907d041c86c001e56f4404a74d8121e089685661e7db8167735940`。目标和主报告中另一种平均损失、全参数λI的公式不同；不能直接用后者的λ最小特征值界验证本producer。

## 1. 正定性与中心化

设实际观测到N>0个冻结特征x_i∈R^d及目标y_i∈R^m，z_i=(x_i,1)，参数Θ的前d行是feature权重、最后一行是bias。λ>0，P=diag(I_d,0)，声明的目标为

\[
J(\Theta)=\sum_{i=1}^N\|z_i^\top\Theta-y_i^\top\|_2^2
+\lambda\|P\Theta\|_F^2.
\]

令G=Σz_i z_i^T、B=Σz_i y_i^T、A=G+λP。对任何(v,b)≠0，

\[
(v,b)^\top A(v,b)=\sum_i(x_i^\top v+b)^2+\lambda\|v\|_2^2>0.
\]

因为若右侧为零，则λ>0先强迫v=0，再由N>0强迫b=0。因此不要求feature满列秩，A在精确实数算术中仍正定，Θ*=A⁻¹B唯一。无样本时bias方向不受约束，不能沿用结论。

设μ=N⁻¹Σx_i，并定义

\[
C=\sum_i(x_i-\mu)(x_i-\mu)^\top+\lambda I_d\succeq\lambda I_d.
\]

令T=[[I_d,0],[μ^T,1]]，则直接相乘得到

\[
A=T^\top\operatorname{diag}(C,N)T.
\]

这个分解解释了为何A的最小特征值未必≥λ：bias没有正则化，且未中心化的feature均值可放大feature/bias之间的耦合。

## 2. 从实际候选残差到目标差距

把候选误差残差记为E=AΘ_hat−B=[E_w;E_b]，E_b是1×m行向量。完成平方及上式分解给出精确恒等式

\[
J(\widehat\Theta)-J(\Theta^*)
=\operatorname{tr}(E^\top A^{-1}E)
=\operatorname{tr}((E_w-\mu E_b)^\top C^{-1}(E_w-\mu E_b))
+\frac{\|E_b\|_2^2}{N}.
\]

因此

\[
0\le J(\widehat\Theta)-J(\Theta^*)
\le\frac{\|E_w-\mu E_b\|_F^2}{\lambda}
+\frac{\|E_b\|_2^2}{N}.
\]

这里E是正规方程残差，目标梯度为2E。若直接拿梯度代入，必须除去相应的4倍因子。该界只评价所声明训练目标的求解误差，不评价任务泛化、保留动作或数据授权。

## 3. FP64状态与实际观测数据分别核验

原producer通过FP64批矩乘和顺序累加保存G_hat、B_hat；不同分区可能改变舍入。Rust prepare目前接受的是这些存储矩阵上的相对残差门。这个门不能单独证明矩阵等于实际观测rows的精确原始矩。

本次可复用的独立验证方法，是保存原backend `observe`实际返回的每个feature、实际target以及candidate权重/bias的IEEE64位模式，把这些有限数逐一解释成精确二进有理数；然后从完整rows重算G、B、A和以上恒等式。这样可以分别报告：

1. 真实producer在各合法分区下产生的features是否一致；
2. 其FP64统计的分区/顺序舍入差异；
3. 每个实际candidate相对同一完整有限观测数据目标的精确差距及后验上界。

这是对已观测有限FP64 feature数据的精确目标分析，不把实际BatchedFlow浮点输出当成其连续实数模型的精确解。对任意未保存、未认证的外部rows，这个数学分析也不会赋予来源真实性。源事件唯一性、授权、费用、epoch和生产采用另由owner合同保证。

## 4. 独立实现边界

`exact_ridge_review.py`只读取完整保存的FP64 bits，用Python Fraction在有界小矩阵上重建目标、精确求解、验证中心化恒等式与上界。它不调用Torch、solver库、encoder、teacher、native Circuit或生产owner，不制造新训练样本。检查完整feature/target行与candidate的identity之后，重用同一组rows分别评估各候选；不能在查看结果后删去不利样本。

一个可手算的固定控制为x=(-1,1)、y=(-1,1)、λ=2。最优参数(w,b)=(1/2,0)，J*=1；候选(3/4,1/4)有J=11/8，真实目标差距3/8，中心化恒等式也给3/8，后验上界为5/8。另一个控制取常数feature x=(1,1)及y=(2,2)，所有feature斜率最优为0，未惩罚bias精确拟合为2；这直接覆盖非满秩feature仍唯一可解的情形。
