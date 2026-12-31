# NDU 全局目标：单调性、权重空间凸性与原生求解误差

本文固定评价分布和外部结果定义，给出可直接用于 Hepta 权重编辑器的数学条件。推导不依赖本轮测试集结果，也不修改已冻结的 `beta = binary64(0.1)` 实验。“全局目标”指样本群共同的风险目标；满足下面的条件后，才能进一步称权重优化问题为全局凸问题。

## 1. 固定对象

令 `p_i > 0`、`sum p_i = 1`，`epsilon > 0`，`beta >= 0`。对外部结果向量 y 定义

\[
 m=\sum_i p_i y_i,\quad v=\sum_i p_i(y_i-m)^2,\quad F(y)=m-\beta\sqrt{\epsilon+v}.
\]

本轮分类实验使用 `y_i = log softmax(s_i)_{label_i}`，标签来自固定数据，s 来自完整候选 checkpoint 的实际输出。可编辑 critic 对自身的打分不能替代这个对象。概率、样本集合、成本和终值定义必须绑定到候选以外的评价记录。

## 2. 单调性的精确阈值

\[
 \partial_i F=p_i\left(1-\beta\frac{y_i-m}{\sqrt{\epsilon+v}}\right).
\]

记 `d_i=y_i-m`。由 `sum p_j d_j=0` 和加权 Cauchy–Schwarz，

\[
 p_i^2d_i^2=\left(\sum_{j\ne i}p_jd_j\right)^2
 \le(1-p_i)\sum_{j\ne i}p_jd_j^2,
 \qquad d_i^2\le\frac{1-p_i}{p_i}v.
\]

因此，样本数至少为二时，对所有实向量 y 坐标单调的充要条件是

\[
 \boxed{\beta\le\min_i\sqrt{\frac{p_i}{1-p_i}}.}
\]

单样本方差恒为零，任意 beta 均单调。充分性由上式得到，且 epsilon 正时每个有限输入的偏导严格为正。必要性取某个坐标 `y_i=0`，其余 `y_j=-M`。M 趋于无穷时，该坐标标准化偏差趋于 `sqrt((1-p_i)/p_i)`；超过阈值必然出现负偏导。此构造完全位于非正 log-score 值域，不能用“log-score 不大于零”排除。

均匀 n 个样本时阈值是 `1/sqrt(n-1)`。`beta=1/64` 对 `n<=4097` 成立；beta 0.1 对 1000 或 3498 个样本不具有无条件单调性。实际轨迹的系数都为正，是轨迹上的观测，不能替代全域证明。

有界值域也提供充分条件：若固定结果必在 `[a,b]` 内，`beta(b-a)<=sqrt(epsilon)` 足以使所有偏导非负。值域必须由独立结果契约保证，不能看到结果后修改评分规则。

## 3. 完全明确的非单调反例

均匀 1000 个样本、epsilon 1、beta 为实际 binary64 的 0.1。先让第一个结果为 -1，其余为 -100；再仅把第一个结果提高到 0。两个向量逐坐标有序，但 NDU 下降。

附带程序用有理数精确保存 binary64 beta、均值和方差。设均值增加 d>0，平方根内的值由 B 增至 A。要证明 `beta(sqrt(A)-sqrt(B))>d`，可精确检验

\[
 C=\frac{\beta^2(A-B)^2}{d^2}-A-B>0,\qquad C^2>4AB.
\]

这两个纯有理数不等式足以证明严格下降；小数输出仅帮助阅读。

## 4. NDU 权重编辑的全局凸优化条件

本轮实际 PenDigits 每类由多个 affine detector 取最大值。对同类每个 detector 加相同 affine 增量，精确实数意义下

\[
 \max_{j\in c}(a_j^\top\phi+b_j+\Delta_c^\top\phi+e_c)
 =s_c^0(\phi)+\Delta_c^\top\phi+e_c.
\]

冻结特征和原 detector 后，候选 class logits 对编辑参数 theta 是 affine；实际参数材料化的浮点误差须另行核对。令

\[
 \ell_i(\theta)=\operatorname{logsumexp}(s_i^0+x_i^\top\theta)
 -(s_i^0+x_i^\top\theta)_{label_i}.
\]

每个 CE 损失对 theta 凸。写

\[
 R(\ell)=\sum_i p_i\ell_i+
 \beta\left\|\left(\sqrt\epsilon,(\sqrt{p_i}(\ell_i-\bar\ell))_i\right)\right\|_2.
\]

R 是 affine 加 norm，对损失向量凸。若同时满足第 2 节单调阈值，凸函数的坐标单调复合给出

\[
 J(\theta)=R(\ell(\theta))+\frac\lambda2\|\theta\|_F^2
 \quad\text{是 lambda 强凸函数，lambda > 0。}
\]

它具有唯一全局最小点，且精确导数满足

\[
 J(\theta)-J(\theta_*)\le\frac{\|\nabla J(\theta)\|_F^2}{2\lambda}.
\]

这是可验证的全局优化途径，不把使用导数的算法改称“无梯度”。有限精度梯度若用于误差界，仍须加入导数计算误差。

### 4.1 正则项不自动保证凸性

取 1000 个均匀样本，第一条损失为 `ell_0(theta)=log(1+exp(-theta))`，其余 999 条损失恒为 100。这是合法的冻结 affine 二分类 logits 家族。取 epsilon 1、beta 0.1、lambda `2^-12`。

令 `p=1/1000`、`q=1-p`、`u=ell_0-100`、`sigma=sqrt(1+pq u^2)`。在 theta 0，`ell_0=log 2`、`ell_0'=-1/2`、`ell_0''=1/4`，于是

\[
 J''(0)=\lambda+\frac14\left[p\left(1+\frac{\beta q u}{\sigma}\right)
 +\frac{\beta pq}{\sigma^3}\right]<0.
\]

附带程序使用 log 2 的有理数级数余项和有理平方根区间给出负的上界；浮点近似约为 `-0.00025805`。“当前 beta 加 L2 正则保证整个编辑问题强凸”因此是错误命题。反例是独立数学构造，不表示实际 checkpoint 已处于负曲率区域。

### 4.2 防止 epigraph 松弛偷换结果

自然的凸模型使用 `z_i>=ell_i(theta)`，再最小化 R(z)。只有 R 坐标单调时，它才与真实 `R(ell(theta))` 等价。非单调时，优化器可能人为抬高某些很好的样本的 z 来降低风险项，得到没有绑定实际输出的更低目标。这与可编辑 critic 自我认证是同类对象错配。

固定 beta 0.1 的现有实验继续按实际 terminal words 验证；新的全局凸路线必须预先声明合法 beta 和样本权重，不能回头替换实验目标。

## 5. 从原生 ridge 残差传递到评价误差

F 对加权 L2 范数的 Lipschitz 常数不超过 `sqrt(1+beta^2)`。把梯度写为 `p_i g_i`，有

\[
 \sum_i p_i g_i^2=1+\beta^2\frac{v}{\epsilon+v}\le1+\beta^2.
\]

沿线段积分并用对偶范数即得结论，不要求单调性。

log-softmax 单样本梯度的欧氏范数不超过 sqrt(2)。对于两套 affine 编辑参数，

\[
 |F(y(\theta))-F(y(\theta_*))|
 \le\sqrt{2(1+\beta^2)\sum_i p_i\|x_i\|_2^2}
 \,\|\theta-\theta_*\|_F.
\]

如果某样本参考 logits 最大值与次大值的间隔严格大于 `2||x_i||_2 ||theta-theta*||_F`，分类结果也保持不变。这是逐样本可核验的充分条件，不能用平均分掩盖不满足条件的尾部。

本轮原生 Q28 LDLT 对训练设计矩阵的精确 dyadic Gram 给出了正定下界和实际残差。设归一化矩阵最小特征值至少 mu，精确残差为 r，每个 RHS 有

\[
 \|\theta-\theta_*\|_2\le\frac{\|r\|_2}{\mu},\qquad
 J_{ridge}(\theta)-J_{ridge}(\theta_*)\le\frac{\|r\|_2^2}{\mu}.
\]

固定 2 的幂 S 缩放 RHS 时，参数误差乘 S，平方误差和目标差乘 S²。多个 RHS 的平方误差相加后，才能代入完整参数 Frobenius 界。当前实跑为 65 维、4 RHS 的训练主子问题；不能由此宣布 161 维、10 类完整编辑或端到端质量已有原生求解保证。

## 6. 六类待定位问题的对象要求

状态表示缺陷需要信息不足或干预的证据。First-Passage/Reset、Call/Put 需要对应的执行路径、边界及方向对照。Belief 需要观察滤过、后验和动作的外部绑定。Continuation Q 需要 continuation/terminal 时间语义及 Bellman 关系。NDU 需要固定结果、样本权重、风险参数和实际执行成本。

先确认对象存在并进入当前推理路径，再干预权重。不能用文件名或另一模型的实验替代权重级归因。本轮提供实际 checkpoint 的读出案例、全域 NDU 判据，以及原生数值误差到评价误差的条件性连接；其他对象仍需各自的 checkpoint 与轨迹证据。
