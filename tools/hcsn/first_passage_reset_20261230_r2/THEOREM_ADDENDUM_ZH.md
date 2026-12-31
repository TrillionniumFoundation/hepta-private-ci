# 时钟正则性、群体极限与尺度方向

这是冻结执行源b634da05655277cb6166a93105dbd8bb132edf4c的说明补充。
不修改模型、预先冻结的数值面板或原结果；以下说明不是新增实验。

## 时钟参数导数的充分条件

主定理第9节对电流j_phys=A_t*j(A)作参数微分时，必须显式要求
partial_theta A_t存在且连续。A仅对(t,theta)联合C1并不自动给出此混合导数。

采用的充分条件是：在相关紧域上A关于t为C1、A_t>0，
A和A_t均关于theta为C1，这些导数连续有界，且A(t)落入有效操作时间窗。于是
\[
\partial_\theta m_{phys}
=m_xx_\theta+m_\mu\mu_\theta+m_\sigma\sigma_\theta+j(A)A_\theta,
\]
\[
\partial_\theta j_{phys}
=(A_t)_\theta j(A)+A_t[j_xx_\theta+j_\mu\mu_\theta
+j_\sigma\sigma_\theta+j_t(A)A_\theta].
\]
实际验证的A=t+k t^2为多项式，满足这些条件。
状态反馈、随机依赖时钟与每次reset重开时钟仍不包括在此结论中。

## 群体连续电流的含义

单轨道计数测度dN=sum_n delta_(S_n)仍是离散spike。
本单位证明E[dN](dt)=j(t)dt。

对相同参数、独立Brownian噪声的群体拷贝，有限时间Gaussian尾给N(T)的有限矩。
因此对每个固定有界连续测试函数g，强大数定律给
\[
K^{-1}\sum_{i=1}^K\int_0^T g(t)dN_i(t)
\longrightarrow \int_0^T g(t)j(t)dt \quad\text{几乎处处}.
\]
这是测试函数或时间窗意义的群体极限，不是有限群体实际spike列处处平滑。
共同噪声或相互耦合不能直接使用独立拷贝结论。

## 可微不等于可辨识

对任意c>0，把(x,mu,sigma)同时乘c，相当于把距离轨道及reset距离乘c；
命中时刻逐路径不变。因此
\[
m(cx,c\mu,c\sigma;t)=m(x,\mu,\sigma;t),\qquad
j(cx,c\mu,c\sigma;t)=j(x,\mu,\sigma;t).
\]
只要参数点都适用，有限时间C1性给
\[
x m_x+\mu m_\mu+\sigma m_\sigma=0,\qquad
x j_x+\mu j_\mu+\sigma j_\sigma=0.
\]
自由三参数至少有一个精确空间尺度方向；未证明任意有限观察面板的其他方向都可辨识。
若x由固定物理V和内生b(theta)给定，须联合外部约束分析，
不能把此自由模型的尺度归一化当作金融合同的任意编辑。

## 长期Riemann和细节

mu=-v<0时，令h=x/(sigma sqrt(t))、b=v sqrt(t)/sigma、u_n=nh-b，精确有
\[
j(t)=\frac{v}{x\sqrt{2\pi}}\left[h\sum_{n\ge1}e^{-u_n^2/2}\right]
+\frac{\sigma}{x\sqrt{2\pi t}}
 \left[h\sum_{n\ge1}u_n e^{-u_n^2/2}\right].
\]
Gaussian及u乘Gaussian具有有限总变差，平移格点Riemann和误差受h乘总变差控制。
h趋0、积分下端趋负无穷时，第一括号趋sqrt(2pi)，第二括号保持有界，
故j趋v/x，Cesaro积分给m(t)/t趋v/x。

mu=0时分别应用
h*sum 2Phi(-nh)趋sqrt(2/pi)与
h*sum (nh)exp(-(nh)^2/2)趋1，
得到主定理的两个极限；没有对渐近等价式直接求导。
