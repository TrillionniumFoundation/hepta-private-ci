# 仿射边界下的完整再生闭式算子

令安全距离 X_t=x+a t+sigma W_t，在首次到达零时产生事件；每次事件后等待
固定不应期 r>0，再从正距离 x_r 重新开始。初次距离为 x_0>0，sigma>0。
仿射边界 b(t)=b_0+v t 已吸收到相对漂移 a=mu-v 中。等待期间不运行扩散，
释放时相对当时边界重置到 x_r。以下是这一明确模型的结果。

## 1. 首达卷积可以精确合并

记 tau_x 为距离 x 的首次到达时间，允许 tau_x=无穷。对 s>0，

\[
 L_x(s)=\mathbb E[e^{-s\tau_x};\tau_x<\infty]
 =\exp\!\left[-\frac{a+\sqrt{a^2+2\sigma^2s}}{\sigma^2}x\right].
\]

同系数独立首达时间的 Laplace 变换相乘，有 L_x(s)L_y(s)=L_{x+y}(s)。
有限正测度的 Laplace 变换唯一性给出 tau_x+tau_y 与 tau_{x+y} 同分布。
向远离边界方向漂移 a>0 时分布是亏损分布；无穷事件也被这一变换处理，
无需假设最终必然触发。

第 n 次事件时间因此满足

\[
 T_n\overset d=\tau_{x_0+(n-1)x_r}+(n-1)r.
\]

强 Markov 性保证每次释放后的 Brownian 增量独立，固定的不应期仅增加时长。
这个等价只比较每个 T_n 的边缘分布，并不声称同一个 tau 路径能同时耦合全部 n。

## 2. 计数分布、均值、强度和方差

设 F_x(t)=Pr(tau_x<=t)，并在 t<=0 延拓为零。解析式为

\[
 F_x(t)=\Phi\!\left(-\frac{x+at}{\sigma\sqrt t}\right)
 +e^{-2ax/\sigma^2}\Phi\!\left(-\frac{x-at}{\sigma\sqrt t}\right),\quad t>0.
\]

以 k=n-1 表示事件序号偏移，q_k=F_{x_0+kx_r}(T-kr)。这些尾概率决定

\[
 \mathbb E N_T=\sum_{k\ge0}q_k,\qquad
 \mathbb E N_T^2=\sum_{k\ge0}(2k+1)q_k,\qquad
 j(T)=\sum_{k\ge0}f_{x_0+kx_r}(T-kr).
\]

Pr(N_T=0)=1-q_0，Pr(N_T=n)=q_{n-1}-q_n，末尾 q_n=0。
当 kr>=T 时相应项为零，因此 r>0 时每次求值只需有限项，且不需要时间或空间网格。

## 3. 连续不应期可微，没有整数步替代梯度

对正 x、sigma，F_x(t) 以及 f_x(t) 在 t趋于0正侧时快于任意多项式趋零。
把它们在 t<=0 设为零得到 C∞ 延拓。在任意 r>0 的局部邻域，只有有限项可能
非零，故上述有限和关于 r 光滑，包括 T/r 穿过整数的位置。数学上项数变化
不会产生额外 Dirac 项，因为新项及其全部导数在出现时均为零。

因此

\[
 \partial_r\mathbb E N_T=-\sum_{k\ge0} k f_{x_0+kx_r}(T-kr)\le0,
 \qquad\partial_T\mathbb E N_T=j(T).
\]

对 x_0、x_r、a、sigma 的梯度也可逐项计算。令
z=(x+at)/(sigma sqrt(t))、R=exp(-2ax/sigma²) Phi(-(x-at)/(sigma sqrt(t)))，则

\[
 F_x'=-\frac{2\phi(z)}{\sigma\sqrt t}-\frac{2aR}{\sigma^2},\quad
 F_a'=-\frac{2xR}{\sigma^2},\quad
 F_\sigma'=\frac{2x\phi(z)}{\sigma^2\sqrt t}+\frac{4axR}{\sigma^3}.
\]

实现保存了均值、强度和方差对六个连续变量的解析梯度。项数预算属于数值接口
的资源限制；梯度结论只用于接受域内部。sigma=0、非正重置距离或 r=0 的极限
需要另行分析。

## 4. 与当前网络的关系

这个算子给出仿射边界群体的精确输出，也给流式离散再生算子提供独立的连续模型
参照。它建立了固定系数情形的连续不应期梯度，不能把全程变化的漂移替换成平均
漂移后继续声称精确。任意输入反馈下的当前密度不能压缩成一个均值后无损恢复。
在输入分段变化的循环网络中，完整状态传递仍使用流式密度与延迟队列。

金融原文提供的是价值函数、吸收边界及变换求解技术；这里的重置、不应期和重复
事件是另行定义的神经元机制。首达变换的卷积合并是本模型的推导，不作为单独的
文献首创性声明。金融出处：[He 与 Xiong, Journal of Finance, 2012](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。
