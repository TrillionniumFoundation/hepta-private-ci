# Hepta 解析算子前向敏感度：独立数学复核

## 范围与结论

复核对象是 `ANALYTIC_TANGENT_ROUTE.zh-CN.md`，7197 字节，SHA256 `cd886095ddcbffec5da36c607d73c7668e06245975fc1ce7707ae6a8db1ef8ee`。本复核只检查文中数学等式、范数与结论范围；没有运行模型、生成 teacher、调用 optimizer 或查看新增 heldout。

QVI 的四个偏导、隐式切向、边界灵敏度界、非交换矩阵指数 Fréchet 表达式、resolvent 切向、固定 uniformization 的导数尾界均正确。建议补一处定义条件：uniformization 参数须显式要求 **lambda > 0**，再要求 lambda >= max_i(-Q_ii)。仅后一个不等式在 Q=0 时容许 lambda=0，P=I+Q/lambda 未定义。这不改变当前非零扩散生成元的实验，但应补齐一般表述。

## 1. QVI 符号和界

保持文中其他物理参数固定，r=sqrt(mu^2+2 rho sigma^2)，k=(mu+r)/sigma^2。直接微分得到 k_mu=k/r，A_mu=-A/r，E_mu=-k(a-b)E/r。因此

\[
R_\mu=(1-\eta)G/\rho^2-A(1-\eta E)/r+\eta S(a-b)E/r.
\]

同时 E_b=kE、E_a=-kE，故

\[
R_b=S(1-\eta E),\quad R_a=-\eta S(1-E),\quad R_c=1.
\]

由 R=0 的变分，dot(b)=-(R_mu dot(mu)+dot(c)+R_a dot(a))/R_b。符号一致，没有漏掉 a 对 E 的影响。

在 b<a、k>0、0<eta<1 下，0<E<1，R_b>S(1-eta)>0。于是 b_c=-1/R_b<0，|b_c|<1/[S(1-eta)]。又

\[
b_a=\frac{\eta(1-E)}{1-\eta E},\qquad
0<b_a<\eta,
\]

后一严格不等式来自 1-E < 1-eta E。根的存在仍须合法括区；R_b 的正性证明该区域内单调与至多一个根，不单独证明有根，也不证明网络参数可识别。文中已作这一区分。近似二分根上的隐式导数与逐位浮点算法导数的区别也已保留。

## 2. 矩阵算子

块上三角矩阵指数的右上块为

\[
\int_0^1 e^{(1-u)A}E e^{uA}\,du=D\exp(A)[E].
\]

由块 ODE 或幂级数可直接验证；一般不可替换为 E exp(A)。行向量 p 的切向是 dot(p) exp(A)+p Dexp(A)[dot(A)]。若 A=tQ 且 t 固定，方向必须是 dot(A)=t dot(Q)；若 t 也是未知量，还须加 Q dot(t)。该项是实现约定，并非文中公式错误。

从 (rho I-Q)v=r 求导得到

\[
(\rho I-Q)\dot v=\dot r+\dot Qv-v\dot\rho.
\]

固定 rho 时最后一项消失。对真正有限状态保守 Markov 行生成元，积分表示 (rho I-Q)^(-1)=integral_0^infinity exp(-rho t) exp(tQ) dt 给出无穷范数 1/rho；文中使用上界 <=1/rho 是正确且较弱的陈述。非保守 reward 增广算子不能直接沿用此行随机矩阵界。

## 3. Uniformization 尾项和范数

取与参数无关的 lambda>0，且在声明区域 P=I+Q/lambda 始终行随机。对 E_Q=dot(Q)，

\[
D(P^k)[E_Q]=\sum_{j=0}^{k-1}P^j(E_Q/\lambda)P^{k-1-j}.
\]

每个 P 的无穷范数为 1，因此此导数范数 <= k ||E_Q||_infinity/lambda。截断包含 k=0,...,N，遗漏的是 k>N。若 K~Poisson(lambda t)，则

\[
\mathbb E[K\mathbf 1_{K>N}]=(\lambda t)\Pr(K\ge N).
\]

因此文中导数尾界中的 **Pr(K>=N)** 正确，没有差一项错误。初态变化部分则用 Pr(K>N)。对行向量使用 ||vA||_1 <= ||v||_1 ||A||_infinity，便得到文中两项的行 l1 界；这里没有把列向量 l1 诱导矩阵范数误用到行向量。

该推导只含精确算术截断误差。固定 lambda、固定截断阶数和分段数、保守 Markov 生成元的条件都不可移除。文中明确排除了浮点舍入、参数相关 lambda 和非保守 reward 增广矩阵，范围正确。

## 4. 完整网络与分布式解释

递归敏感度必须包含旧状态和旧消息的导数，dot(W m)=dot(W)m+W dot(m)。局部 QVI 导数不能替代全网络链式法则。精确 ramp knot 上中点斜率只是一项选定的数值约定，不能据此宣布经典可微性。

同一点、同坐标、同归一化下，H=sum J_k^T J_k+lambda I 与 g=sum J_k^T r_k 是准确的可加恒等式。六维对称矩阵上三角 21 项，加六维梯度共 27 个数值；阻尼项只在全局加一次。线搜索所需真实候选目标仍要汇总，模型版本、有效域、完整性与误差元数据另计。正规方程平方条件数，采用稳定 QR/SVD 或 square-root 汇总的提醒合理。

24 行 VJP 与 6 列 JVP 的数量差不能直接转换成速度倍数。实现资格、完整成本、数值质量和跨宿主聚合实验均尚待完成；这不改变正在冻结的 joint GN / L-BFGS-B 协议，也不构成全参数无反向训练、全局唯一逆解或隐私证明。

