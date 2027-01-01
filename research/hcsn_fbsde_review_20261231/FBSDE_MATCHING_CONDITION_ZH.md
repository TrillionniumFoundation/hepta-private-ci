# 解析耦合 FBSDE 的匹配条件与 HCSN 接入边界

版本：2027-01-01 重新编排稿。本文件给出完整的代数推导；它与早先临时目录中 59 行补充稿讨论同一条件，但具有独立文件身份，不声称恢复原文件字节。

## 1. 连续控制的匹配条件

在活动域内，设
\[
dX_t=(b(t,X_t)+B(t,X_t)a_t)\,dt+\Sigma(t,X_t)dW_t,\qquad
A=\Sigma\Sigma^\top,\quad R=R^\top\succ0,
\]
费用为 \(\mathbb E[\int(\ell+\tfrac12a^\top Ra)\,dt+g(X_T)]\)，动作暂取整个欧氏空间。对足够光滑的价值函数，完成平方得到
\[
a^*=-R^{-1}B^\top D V,\qquad
V_t+b\cdot DV+\tfrac12 A:D^2V+\ell-\tfrac12DV^\top M DV=0,
\quad M=BR^{-1}B^\top.
\]
取一个空间、时间均为常数的 \(\lambda>0\)，令 \(V=-\lambda\log\Psi\)、\(\Psi>0\)。逐项代入并除以 \(-\lambda/\Psi\) 得到
\[
\Psi_t+b\cdot D\Psi+\tfrac12A:D^2\Psi-\frac{\ell}{\lambda}\Psi
-\frac{D\Psi^\top(A-\lambda M)D\Psi}{2\Psi}=0. \tag{1}
\]
因此
\[
\boxed{A=\lambda BR^{-1}B^\top} \tag{2}
\]
使这一变换对整个正函数类统一消除梯度二次项。反过来，若要求同一局部系数下对所有正测试函数统一消除该项，则任取一点和任意局部梯度 \(v\)，必有 \(v^\top(A-\lambda M)v=0\)。矩阵对称性推出 (2)。这是**统一线性化条件**；特定支付或低维不变子空间可能使某个特殊解的残差偶然为零，不能据此否定该限定下的必要性。

公式 (1) 是局部代数等式。由线性表示获得唯一价值、最优弱控制及边界正则性，还需所采用过程和支付满足对应的适定性、可积性及验证条件。它不宣称任意耦合 FBSDE 都有初等闭式。

## 2. HCSN 的费用系数与前后向耦合

对活动坐标
\[
dX_i=(-\beta_i+u_i)\,dt+\sqrt{2D_i}\,dW_i,\qquad
\text{运行控制费用}=\frac{\lambda}{4D_i}u_i^2,
\]
有 \(B_i=1,\ R_i=\lambda/(2D_i),\ A_i=2D_i\)，恰满足 (2)。于是
\[
u_i^*=2D_i\partial_{x_i}\log\Psi,\qquad
Y=V,\quad Z_i=\sqrt{2D_i}\,\partial_{x_i}V,\quad
u_i^*=-\frac{\sqrt{2D_i}}{\lambda}Z_i .
\]
沿最优活动过程且忽略本段之外单独记账的离散费用，Itô 公式和 HJB 给出
\[
dY_t=-\left(\ell_t+\frac{\|Z_t\|^2}{2\lambda}\right)dt+Z_t\,dW_t.
\]
前向漂移依赖 \(Z\)，而 \(Z\) 由当前联合状态和未来价值决定，因而形成真正的前后向耦合。若有逐次事件费用，需保留相应累计费用过程及 reset 匹配，不能只使用这段活动域方程。

不应期年龄按物理时间确定传播；在纯年龄方向上 \(B=\Sigma=0\)，没有可凭空施加的漂移控制或 Brownian \(Z\)。各节点可以有不同 \(D_i\)，但应由对应的 \(R_i=\lambda/(2D_i)\) 与同一全局温度配合。任意给每个节点独立的温度并加入一般跨节点费用，通常不能再使用单个常数温度的对数变换。

## 3. reset 和控制约束

固定 reset 映射 \(\mathcal R\) 与固定事件费用 \(c\) 满足
\[
V^-=c+V^+\circ\mathcal R
\quad\Longleftrightarrow\quad
\Psi^-=e^{-c/\lambda}\Psi^+\circ\mathcal R.
\]
故固定 reset 的非局部边界仍是线性的。若 reset 位置或时机可供优化，最小化价值一般变成对加权 \(\Psi\) 的最大化边界算子；不能沿用固定边界的线性结论。

对于非空闭凸动作集合 \(U\)，受约束 HJB 在无约束最优式上增加
\[
\frac12\operatorname{dist}_R^2(-R^{-1}B^\top DV,U).
\]
这一项通常重新引入非线性。有限共享能量、跨节点限流和真实执行约束应作为新控制问题处理；不能把无约束解析反馈截断以后仍称作原问题的精确解。

## 4. 与当前数值模块的关系

单 cell、有限联合计数和森林图控制模块利用同一被动首达/reset 过程及匹配费用结构。树形求和处理的是终端计数费用的图耦合；它不等于已经求解任意物理耦合漂移、相关噪声、部分观察或动态共享预算。

现有价值、控制、计数梯度及有限面板数值结果可以构成新的控制接口。原始状态传播、年龄、历史计数与观测接口仍须保持明确，并与真实 NDU 费用和任务轨迹绑定。引入这个接口的理由是其具体可解性和可验证的计算结构；全任务能力提升仍由同任务、同信息、同成本的比较决定。

## 一手来源与本稿范围

Kappen (2005), *Linear Theory for Control of Nonlinear Stochastic Systems*, Physical Review Letters 95, 200201，给出连续随机控制中噪声与控制费用匹配的线性理论。[DOI](https://doi.org/10.1103/PhysRevLett.95.200201)。

Todorov (2006), *Linearly-solvable Markov Decision Problems*, NIPS，讨论相关的离散时间 KL 控制结构。[正式会议论文](https://proceedings.neurips.cc/paper/2006/hash/d806ca13ca3449af72a1ea5aedbed26a-Abstract.html)。

上述连续一般 \(B,R,\Sigma\) 推导在本稿中逐项给出；不把离散时间论文当成该连续形式的直接出处。本稿不认领对数变换、Gibbs 变换或线性可解控制原理的原创性。
