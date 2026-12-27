# 未修正再生求积的精确聚合与伴随

## 1. 固定有限算子

本模块优化旧 renewal_transport 的 J 与梯形计数。时间 t_n=nh，不应期 r=dh，
d 为正整数；使用相同的空间节点 y、正权重 w、吸收核 K_n 和首达密度 f_n，
共同漂移 a_n=mu-(b_(n+1)-b_n)/h。f 是末时密度，不是格内吸收概率。

p_n 排除恰在 t_n 释放的原子，p0=J0=0。令
e_n=h*J_(n-d)（n>=d，否则0）、m_n=p_n*w，并用 k_n^x、f_n^x
表示从距离 x 出发的核行与首达密度。则

\[
J_{n+1}=m_n^\mathsf T f_n+e_n f_n^{x_r}
+\mathbf1_{\{n=0\}}f_n^{x_0},
\]
\[
p_{n+1}^\mathsf T=m_n^\mathsf T K_n+
e_n(k_n^{x_r})^\mathsf T+\mathbf1_{\{n=0\}}(k_n^{x_0})^\mathsf T.
\]

初始原子只加入一次。因为 J0=0，最早可能非零的重置反馈在 J_(d+2)。

## 2. 等价性证明

把旧初始 cohort 密度记为 c0_n，在 t_u 释放的单位重置密度记为 c_(u,n)。
对 n>=1 归纳：

\[
p_n=c0_n+h\sum_{j\ge0,\ j+d<n}J_j c_{j+d,n}.
\]

对各项施加相同的有限求积通量或核矩阵是线性操作；j+d=n 的原子由 e_n
单独补入。因此 J_(n+1) 恰好包含旧 Volterra 的全部 0<=j<n+1-d 项。
密度更新同时给出 n+1 的归纳式，n=0 的初始原子提供起点。
故在实数有限运算意义下所有 J 及相同梯形计数 M_h=c^T J 一致。
c0=cN=h/2，内部 ci=h。

浮点实现仍有重组舍入差；拒绝语义不完全相同，只比较共有接受域。
新 p_N 是聚合网格密度，不能冒充旧 active_mass：旧末步未传播 p_N，
且旧质量诊断还使用解析 survival 和时间端点半权。

cusp 权重 W_ji=h+beta_j*E_(i-d-j) 依赖年龄，不属于上述固定出生系数。
即使某平直路径 beta=0，也不能借值一致来省掉 cusp 的边界梯度。

## 3. 完整离散伴随

对 L=u^T J+eta*M_h，初始化 lambda=u+eta*c、bar_p_N=0。
按 n=N-1,...,0 逆序，记 s=lambda_(n+1)、v=bar_p_(n+1)：

\[
\bar m_n=s f_n+K_n v,\quad
\bar e_n=s f_n^{x_r}+(k_n^{x_r})^\mathsf T v,\quad
\bar p_n=w\odot\bar m_n.
\]

若 n>=d，在处理更早步骤前累加 lambda_(n-d)+=h*bar_e_n；
lambda0 最终不用，因为 J0 固定为零。对 theta=a_n 或 sigma，

\[
\begin{aligned}
g_\theta^{(n)}={}&
s[m_n^\mathsf T\partial_\theta f_n+e_n\partial_\theta f_n^{x_r}
+\mathbf1_{n=0}\partial_\theta f_n^{x_0}]\\
&+m_n^\mathsf T(\partial_\theta K_n)v+
e_n(\partial_\theta k_n^{x_r})^\mathsf T v+
\mathbf1_{n=0}(\partial_\theta k_n^{x_0})^\mathsf T v.
\end{aligned}
\]

sigma 在各步共享，累加全部局部贡献。e 的间接参数依赖已经经 lambda 传播，
这里求局部偏导时固定 e，避免重复计算。距离导数为

\[
g_{x_r}\mathrel{+}=e_n[s\partial_{x_r}f_n^{x_r}
+(\partial_{x_r}k_n^{x_r})^\mathsf T v],
\]
\[
g_{x_0}=s\partial_{x_0}f_0^{x_0}
+(\partial_{x_0}k_0^{x_0})^\mathsf T v\quad(n=0).
\]

最终 g_mu=sum(g_a)，每步把 g_a/h 加到 g_b[n]、减到 g_b[n+1]。
x0 是相对初始 margin，与 b 独立；若调用方使用绝对 A0，须在外层显式
令 x0=A0-b0 并保留额外链。这里输出仅为 J/count，不包含最终密度的上游目标。

## 4. 复杂度与验收范围

| 项目 | 旧 cohort 路径 | 聚合路径 |
|---|---|---|
| 前向当前 cohort 密度 | O(NM) | 当前 tape 保存全部 p_n，为 O(NM) |
| reset flux/CDF 表 | O(N²) | 不构建 |
| VJP 保存的全部 cohort 历史 | O(N²M) | O(NM) |
| 核及偏导工作区 | O(M²) | O(M²) |
| 密集前向/反向主算术 | O(N²M²) | O(NM²) |

旧 forward 本身不是 O(N²M) 内存；该量级属于旧 manual VJP 的磁带。
显式命名数组预算不是进程 RSS 硬上限；复杂度差异也不是实测时间比。
当前仍为固定窗口，并未实现跨窗 checkpoint 或无限历史释放队列。

需要分别资格化：共有域的值/梯度对照、完整坐标差分、无 reset 时 xr 梯度0、
平移与漂移补偿不变性、总态检查与预算拒绝，以及相同工作的配对性能。
这些推导本身不构成实验结果。连续模型误差、修正映射守恒、可训练r、
二阶导数、GPU 和全网优势均不由本等价定理推出。

