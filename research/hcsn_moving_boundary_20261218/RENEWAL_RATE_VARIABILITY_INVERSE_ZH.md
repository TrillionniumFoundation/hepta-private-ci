# 固定漂移再生神经元的发放率与变异性直接校准

这是标准漂移扩散首达矩在当前 HCSN 参数化中的局部逆解，不作原创优先权
声明。本文只有推导和独立代数审阅，没有新增实验或生产实现。

## 模型与周期矩

释放后安全距离为 \(X_t=x_r-kt+\sigma W_t\)，其中 \(k,x_r,\sigma>0\)。
触碰零时发放，休眠固定 \(r>0\)，从同一 \(x_r\) 重置。常系数和强 Markov
性使后续完整脉冲间隔 \(L=r+\tau_{x_r}\) 独立同分布。其 Laplace 变换是

\[
\phi(q)=\exp\!\left[-rq-\frac{x_r}{\sigma^2}
\left(\sqrt{k^2+2\sigma^2q}-k\right)\right].
\]

在零处对 \(\log\phi\) 求一、二阶导数可得

\[
m=\mathbb E L=r+\frac{x_r}{k},\qquad
v=\operatorname{Var}(L)=\frac{x_r\sigma^2}{k^3}.
\]

不应期增加均值，不增加方差；计算完整间隔的变异系数时必须保留它。

## 唯一逆解与导数

设长期发放率 \(\lambda=1/m\)、完整间隔变异系数平方 \(c=v/m^2\)。则

\[
c=\frac{\sigma^2(1-r\lambda)^3}{x_r^2\lambda}.
\]

已知 \(x_r,r\) 后，在 \(0<\lambda<1/r,\ c>0\) 内有唯一解

\[
\boxed{a=-k=-\frac{x_r\lambda}{1-r\lambda}},\qquad
\boxed{\sigma^2=\frac{c\,x_r^2\lambda}{(1-r\lambda)^3}}.
\]

其 Jacobian 为

\[
a_\lambda=-\frac{x_r}{(1-r\lambda)^2},\quad a_c=0,\qquad
\sigma_\lambda=\frac{\sigma(1+2r\lambda)}{2\lambda(1-r\lambda)},\quad
\sigma_c=\frac{\sigma}{2c},
\]

\[
\det\frac{\partial(a,\sigma)}{\partial(\lambda,c)}
=-\frac{x_r\sigma}{2c(1-r\lambda)^2}\ne0.
\]

因此可以直接校准局部平均发放率和变异性，并在内部点对这次校准继续求导。
只给发放率时，扩散仍不可识别。接近 \(1/r\) 的目标需要发散的漂移幅值；
接近这一边界或 \(c=0,\lambda=0\) 时没有统一条件数保证。

## 与长期计数的关系

独立周期的更新定理给 \(N_T/T\to1/m\) 和
\[
(N_T-T/m)/\sqrt T\Rightarrow \mathcal N(0,v/m^3).
\]
计数反演来自 \(\{N_T\ge n\}=\{L_1+\cdots+L_n\le T\}\)。
标准结果见 [Gallager 的 MIT 更新过程讲义](https://ocw.mit.edu/courses/6-262-discrete-stochastic-processes-spring-2011/931ffa0940899c27f34b71ad64fd2bb0_MIT6_262S11_chap04.pdf)。
本首达时间在 \(0<t<k^2/(2\sigma^2)\) 有有限 MGF：在上述式中代入 \(q=-t\)
即可验证。指数尾和正不应期满足计数矩渐近所需控制，因此
\[
\operatorname{Var}(N_T)/T\to v/m^3,\qquad
\operatorname{Var}(N_T)/\mathbb E[N_T]\to v/m^2=c.
\]
这里使用了矩控制，不是仅凭分布收敛推断方差。有限窗口的 Fano 因子不必等于
\(c\)。发放率、ISI 变异系数及 Fano 因子的定义分别见
[Neuronal Dynamics 7.2](https://neuronaldynamics.epfl.ch/online/Ch7.S2.html)、
[7.3](https://neuronaldynamics.epfl.ch/online/Ch7.S3.html)。

## 适用边界与训练含义

- \(a=0\) 时几乎必然命中，但平均首达时间无限；\(a>0\) 时最终发放总数几乎
  必然有限。两者的长期率均为零，本正率逆解要求常负漂移。
- 只识别相对漂移 \(a=\mu-v_b\)。未知重置距离仍有长度缩放冗余。
- 不同初始 margin 产生初始瞬态；有限矩的初始延迟不改长期系数，但有限窗口
  必须保留它。从固定窗口只挑完整间隔还需处理删失和选择效应。
- 时变输入、适应和相关周期不满足上述 IID 假设。适用条件见
  [Neuronal Dynamics 7.5](https://neuronaldynamics.epfl.ch/online/Ch7.S5.html)。
  \(\mathrm{CV}>1\) 单独不证明成簇发放、周期相关或稳定确定性振荡。
- \((\lambda,c)\) 要由真实观测、指定目标、教师或外层训练提供。原始语义标签
  没有免费提供每个隐藏神经元的完整间隔矩；目标估计也是成本。

这项闭式更新可用于恒定工作点初始化或局部编辑，之后可接冻结特征的保护投影。
它不代表当前有限窗口 renewal 算子的瞬时率恒等式，也没有提供全网络免 BP、
有限样本误差或训练速度结论。独立复核确认上述矩、逆解和 Jacobian，未新增测试。
