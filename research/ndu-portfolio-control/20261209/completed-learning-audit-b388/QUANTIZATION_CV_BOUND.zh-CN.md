# 媒体 CV 为什么可以大幅缩小 raw Gaussian score：一个限定二阶矩界

本界针对与已封存 `cv.py` 对应的理想连续 law、规范化文字概率和精确数学量化/核运算；它不是整个浮点实现的误差证书。它不依赖本次 16 个 replicate，也不把样本方差比当作普遍保证。它仅给出媒体 residual-score 项的统一上界；完整 CV 还包括 smooth transport、文字、core 和可能的 actor。

## 1. 原 codec 的量化半径

把 image/audio/video 拼成归一化媒体向量

\[
v(x)=\left(x_{\rm image}/\sqrt{768},\ x_{\rm audio}/\sqrt{1024},\ x_{\rm video}/\sqrt{3072}\right).
\]

这里 image/video 的物理范围是 [0,1]，audio 为 [−1,1]。PNG/APNG 使用 255，原 PCM 使用 32767；最近整数舍入使每个坐标的理想误差分别不超过1/510、1/65534、1/510。因此不论像素和音频数量如何，整个归一化向量有

\[
\|v(Qx)-v(x)\|_2\le\eta,
\quad \eta^2=\frac{2}{510^2}+\frac1{65534^2},
\quad\eta\approx0.00277301.
\]

这一无维数增长的半径来自原 kernel 对每种媒体取均方距离，不能随意换成未归一化的 sum distance。最终 raw Gaussian score 仍有 4,864 个坐标，所以该部分的二阶矩仍会出现维数。

## 2. 原三尺度 joint kernel 的 Lipschitz 常数

固定文字匹配模式 d_text∈{0,1,2}，核为

\[
k_h(v,w)=\exp\!\left[-\frac{\|v-w\|^2+d_{\rm text}}{2h^2}\right],
\quad h\in\{0.1,0.3,1\}.
\]

对任一端点的梯度范数最多是 `exp(−1/2)/h`，因为 `r exp(−r²/(2h²))/h²` 在 r=h 达到最大。三尺度平均的常数为

\[
L=\frac{e^{-1/2}}3\left(10+\frac{10}3+1\right)\approx2.89787.
\]

对两文字头的规范化概率混合保留同一个 L：混合权重非负、和为1。target 是原整数完整输出，smooth proxy也使用这个同一target值；只有学生端点去掉量化。

实际代码刻意使用literal返回head masses，并未静默归一化。若将这些非负返回数作为精确实数，学生i的两head总质量乘积为 \(M_i\)，pair总质量是 \(M_iM_j\)，student–target总质量是 \(M_i\)。此时下文的系数界应替换为

\[
|c_i-\widetilde c_i|\le
\frac{2L\eta M_i}{K}\left(\frac2{K-1}\sum_{j\ne i}M_j+1\right).
\]

父资格门允许每head总质量距1至多τ=2⁻⁴⁰，所以共同上界 \(M=(1+\tau)^2\) 给出 \(\epsilon_M=(2L\eta/K)M(2M+1)\)。M=1时还原原式。附带有理常数也保存这个更保守的literal-mass版本。这个补充是精确实数多项式的点态误差界；并不补齐整个浮点dot、exp、差分和codec缩放的roundoff证书，也不把不恰好为1的literal质量宣称成精确概率law。

于是每个 student–target 核的误差不超过 Lη，每个 student–student 核的误差不超过2Lη。第二个界同时覆盖两个被量化的学生端点，不能只算一个。

## 3. 四粒子 proper-risk 影响系数的统一界

K 个粒子时

\[
c_i=\frac{2}{K(K-1)}\sum_{j\ne i}k_{ij}-\frac2K E_Q k_{iQ}.
\]

让 `c̃_i` 是同一完整 joint/text-RB 形式的 smooth proxy 系数。利用完整目标权重和为1，得到

\[
|c_i-\widetilde c_i|
\le\frac{2}{K(K-1)}(K-1)2L\eta+\frac2K L\eta
=\frac{6L\eta}K.
\]

K=4 时，ε=1.5Lη≈0.01205。原 c_i 的平凡范围是 [−1/2,1/2]。这说明量化残差系数有一个远小于原全范围的统一界，但**不推出相对于任意 raw gradient 的方差下降比**：raw系数、均值、Jacobian与其交叉协方差都可能使原方差很小。

## 4. 媒体 residual score 的二阶矩

在给定全部前缀和其transport Jacobian后，raw媒体 `Z_i=μ_i+σ ε_i`、σ=0.035、ε_i∼N(0,I_D)，D=4,864。把各粒子的μ暂时视作不同坐标，媒体CV残差为

\[
G_i=(c_i-\widetilde c_i)\,\varepsilon_i/\sigma.
\]

即使系数残差依赖当前和其它Gaussian样本，也可以先用它的逐样本统一界，再取期望：

\[
E\|G_i\|^2\le\epsilon^2D/\sigma^2,
\qquad E\|(G_1,\ldots,G_K)\|^2\le K\epsilon^2D/\sigma^2.
\]

四粒子的右边约为2.31×10³，单粒子约5.77×10²；它只约束该残差项，不是完整59万参数梯度的二阶矩。附带的有理程序用严格上界 `exp(−1/2)<128/211` 计算保守值，因此不把普通float打印当作向外舍入证书。

此概率二阶矩结论仍以真正规范化的理想Gaussian/文字law为对象。literal-mass版本可替换其中的逐样本系数界，但不能凭一个质量容差推导实际浮点全程序的严格无偏性或理想law的实现一致性。

若回到共享神经参数θ，令 `J_i=D_θ μ_i`。不同粒子的系数互相耦合，不可直接把共享参数上的方差相加。总残差满足较保守的条件界

\[
E\left\|\sum_iJ_i^\top G_i\right\|^2
\le\frac{K\epsilon^2}{\sigma^2}\sum_i\|J_i\|_F^2.
\]

这里使用 `||Σv_i||²≤KΣ||v_i||²`，再用Gaussian二阶矩。要把它变成无条件完整网络界，仍需控制这些实际条件Jacobian的二阶矩。当前rare-event/conditional-transport核心并没有因此得到一个全参数、全状态的统一Jacobian界。

## 5. 与实际结果的关系

原固定参数资格在三个输入、各16次创新上的全参数样本covariance trace比约为2×10⁻⁷。严格同ROG v4/v5对照重现了这些数值。量化半径与上述系数界解释了为什么“raw Gaussian score乘完整风险影响系数”可以被“极小量化残差score加smooth transport”替代；很多实际输出的量化误差还远小于统一最坏界。

不过，上界没有给出raw方差的正下界，没有覆盖所有CV分量及交叉项，也没有覆盖clip/Adam或训练后的分布。需要八臂真实训练与独立新创新的完整终点评价，才能判断本次梯度修复是否转化成质量收益。动态actor加入之后也必须保留完整prefix score并另行资格；单凭这个媒体界不能证明策略优于强固定日程。
