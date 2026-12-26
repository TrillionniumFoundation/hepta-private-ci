# 有限格点 probability flow 与 refractory queue：修正反射顶点的 V2 规格

V2 在实施前修正顶点扩散率；旧静态稿 Git blob 1dae080a92c536ad041f079fa13db0c5f7c49d6a 保留为发现记录。未执行过旧规则的科学资格，不存在需要重跑或替换的旧结果。

## 1. 模型身份与生成矩阵

以下结论针对**有限状态、离散时间的 population 概率模型**，不等同于连续 Fokker–Planck 或原 SDE 的精确解。固定 \(s_i=ih,\ i=1,\ldots,M\)，0 吸收，上端采用禁止向上跳出的离散反射截断 \(u_M=0\)。固定 \(h,M,\Delta t,\sigma,\delta,M_{\rm drift},R\)，其中 \(0<\delta<M_{\rm drift}\)、\(\sigma>0\)、整数 \(R\ge1\)。

外生 \(I_n\) 给定，当前仅训练 \(w_C,w_P\)。令 \(\kappa=M_{\rm drift}-\delta\)、\(\ell(z)=(1+e^{-z})^{-1}\)，固定格点特征 \(C_i,P_i\)，定义

\[
z_{i,n}=I_n+w_PP_i-w_CC_i,\quad
m_{i,n}=-\delta-\kappa\ell(z_{i,n})\in[-M_{\rm drift},-\delta].
\]

C/P 在此是固定设计特征，未证明仍是新状态依赖漂移过程的最优 value 或真实风险；P 可取已资格化的 smooth risk。令

\[
D=\frac{\sigma^2}{2},\quad
d_{i,n}=\frac{D}{h^2}+\frac{-m_{i,n}}h\ (i<M),\quad
d_{M,n}=\frac{2D}{h^2}+\frac{-m_{M,n}}h,
\qquad u_i=\frac{D}{h^2}\ (i<M),\quad u_M=0.
\]

以列向量 \(p_n\) 表示 active **质量**，不是密度采样值。Q 的列 i 表示从 i 出发：

\[
Q_{ii}=-(d_i+u_i),\quad Q_{i-1,i}=d_i\ (i\ge2),\quad
Q_{i+1,i}=u_i\ (i<M).
\]

首格向 0 的流从 active 状态退出：

\[
\mathbf1^\top Q_n=-d_{1,n}e_1^\top,\quad
A_n=I+\Delta tQ_n,\quad c_n=\Delta t\,d_{1,n}e_1,\quad e_n=c_n^\top p_n.
\]

e_n 是该步的吸收概率质量；若报告格点平均发放率，应明确使用 \(e_n/\Delta t\)。这不是逐个体的 0/1 仿真事件。

## 2. 正性、质量守恒和准确时间戳

统一的、与训练权重无关的 CFL 条件为

\[
\Delta t\le(\sigma^2/h^2+M_{\rm drift}/h)^{-1}.
\]

内部和修正后的顶点都满足 \(d_i+u_i\le2D/h^2+M_{\rm drift}/h\)，因此原统一 CFL 无需收紧。它保证 \(A_n\ge0\)，且 \(\mathbf1^\top A_n=\mathbf1^\top-c_n^\top\)。固定 reset 分布 \(v\ge0,\ \mathbf1^\top v=1\)，支持只在 active 格点。队列长 R：

\[
p_{n+1}=A_np_n+v q_{n,0},\qquad
q_{n+1,k}=q_{n,k+1}\ (0\le k<R-1),\qquad
q_{n+1,R-1}=e_n.
\]

所有系数非负，因此初始非负即逐步非负。两块质量变化分别为 \(-e_n+q_{n,0}\) 与 \(e_n-q_{n,0}\)，相加严格为零；允许非零的初始 refractory 质量。

完整转移为

\[
T_n=\begin{pmatrix}A_n&v e_{\rm first}^\top\\
e_{\rm last}c_n^\top&S_R\end{pmatrix},
\]

S_R 是队列左移矩阵。T_n 非负且列和为 1，所以

\[
\|T_n\|_1=1,\qquad\|T_nx-T_ny\|_1\le\|x-y\|_1.
\]

该证明适用于相同外生输入下的两种初始分布；不自动延伸为内生反馈状态 Jacobian 的界。

**时间戳必须固定如下：**

- \(t_n=n\Delta t\)；p_n 是 t_n 已完成释放后的 active 质量。
- 第 n 步的 e_n 记为在 **\(t_{n+1}\)** 发生的事件。
- \(q_{n,k}\) 是将在 \(t_{n+k+1}\) 释放的质量。

因此 e_n 进入 \(q_{n+1,R-1}\)，在 \(t_{n+R+1}\) 释放，恰相隔 \(R\Delta t=r\)。R=1 时事件在 \(t_{n+1}\)、释放在 \(t_{n+2}\)，没有额外不应期。若把 e_n 错标成 t_n，就会误读成 \((R+1)\Delta t\)。

释放进入 \(p_{n+1}\) 后不参加刚结束的那一步，而从下一步开始跳转。正格点 reset 的下一次离散事件至少再隔一格；这是离散步进身份，不是连续首达时间的真实下界。r 不能静默取整；R 固定，未定义对 R 的梯度。R=0 需另一个即时重置模型。

## 3. 精确离散伴随：吸收必须回传到队列

对

\[
J=\Phi(p_N,q_N)+\sum_{n=0}^{N-1}\ell_n(p_n,q_n,e_n;\theta),
\quad\theta=(w_C,w_P),
\]

令 \(g_n=\partial\ell_n/\partial e_n\)，其余 \(\ell_{p,n},\ell_{q,n},\ell_{\theta,n}\) 指保持 e 独立时的直接偏导。终端伴随为 \(\Phi_p,\Phi_q\)。定义合并事件伴随

\[
\zeta_n=\lambda^q_{n+1,R-1}+g_n.
\]

精确 reverse sweep 为

\[
\lambda_n^p=A_n^\top\lambda_{n+1}^p+c_n\zeta_n+\ell_{p,n},
\]

\[
\lambda^q_{n,0}=v^\top\lambda^p_{n+1}+\ell_{q,n,0},\qquad
\lambda^q_{n,k}=\lambda^q_{n+1,k-1}+\ell_{q,n,k}\quad(1\le k<R).
\]

不能省略 \(c_n\lambda^q_{n+1,R-1}\)：吸收质量进入队列，并影响后续释放与损失。

令

\[
b_{i,n}=\begin{cases}\zeta_n,&i=1,\\
\lambda^p_{n+1,i-1},&i\ge2,\end{cases}
\quad
\Delta\lambda_{i,n}=b_{i,n}-\lambda^p_{n+1,i}.
\]

由于每个 downward rate 的变化同时减少本格并增加左邻或吸收流，

\[
J_\theta=\sum_n\left[
\Delta t\sum_i p_{n,i}(\partial_\theta d_{i,n})
\Delta\lambda_{i,n}+\ell_{\theta,n}\right].
\]

代入

\[
\partial_{w_P}d_i=\frac{\kappa}h\ell'(z_i)P_i,\qquad
\partial_{w_C}d_i=-\frac{\kappa}h\ell'(z_i)C_i
\]

即可实现两个权重 VJP。上端 i=M 同样适用，u_M=0 是固定截断条件。初始分布和 v 当前均与参数无关；若放开，必须增加其导数。

**强制负对照：**若损失仅为最终 active 加 refractory 总质量，初始质量固定，则完整伴随为全 1、所有 \(\Delta\lambda_{i,n}=0\)，两个权重梯度均应为零。漏掉 absorption→queue 项会破坏此检查。

无中间损失时，\(T_n^\top\) 为行随机矩阵，因此 \(\|\lambda_n\|_\infty\le\|\lambda_{n+1}\|_\infty\)。有中间损失时加上相应源项界。这只是离散状态梯度性质，不证明参数梯度随 h 收敛或训练容易。

## 4. 连续模型差异：必须保留的未闭合项

内部光滑测试函数满足

\[
(Q_n^\top f)_i
=m_{i,n}f'(s_i)+
\left(\frac{\sigma^2}{2}+\frac{|m_{i,n}|h}{2}\right)f''(s_i)+O(h^2).
\]

因此有 drift upwind 带来的 \(|m|h/2\) 人工扩散。时间 Euler、事件统一记在步末也都改变首达分布。对连续密度与吸收通量的比较还需规定质量到密度的嵌入、格点权重及边界近似；reset v 是离散测度。

u_M=0 严格阻止有限链从上端流出，但改变了半直线过程。不能无证据声称 \(L=Mh\) 已足够大。

**旧规则的静态发现：**若沿用 \(d_M=D/h^2+|m_M|/h\)，并把 s_M=L 直接作为反射边界节点，则对 \(f'(L)=0\) 有 \((Q^\top f)_M=(D/2)f''(L)+O(h)\)，二阶项少一半。旧稿明确记录了这个缺口，没有对应科学结果。

**V2 默认修正：**将 Neumann ghost 关系 \(f(L+h)=f(L-h)\) 用于扩散项，使顶点 downward 扩散率为 \(2D/h^2\)，漂移仍为 \(|m_M|/h\)。对光滑 f、\(f'(L)=0\)，有

\[
(Q^\top f)_M
=\left(\frac{2D}{h^2}+\frac{|m_M|}{h}\right)[f(L-h)-f(L)]
=Df''(L)+h\left(\frac{|m_M|}{2}f''(L)-\frac{D}{3}f'''(L)\right)+O(h^2).
\]

因此恢复了正确的 \(D f''\) 主项，边界整体误差为 O(h)，包括一般情况下的单边扩散三阶项；不应只把误差归于 drift。由于顶点总率恰与内部上界同型，正性、列随机性和原 CFL 都保持。该改动不改变 rate 对两训练权重的导数，离散 VJP 公式也保持。

这只补上了明确几何解释下的反射节点点态一致性。连续密度嵌入、边界质量权重、上端截断误差、reset 奇异源、联合空间时间收敛及其梯度收敛仍需要独立证明。不得从这个修正直接宣布 continuum gradient 已收敛。

离散 VJP 是固定 h、Δt、R、M 目标的精确链式导数。连续梯度收敛仍需 forward、导数、吸收/reset/延迟边界的一致逼近及稳定性，不能用“正性和 FD 通过”替代。

## 5. 可附带证明的一次 excursion 吸收界

去掉 reset，令 \(\tau_h\) 为一次 active excursion 的步末吸收时间。位置函数 f(s)=s 在内部满足 \(Q_n^\top f=m_{i,n}\le-\delta\)，顶点满足

\[
(Q_n^\top f)_M=-h d_{M,n}
=-\sigma^2/h-|m_{M,n}|\le-\delta.
\]

停止后的离散超鞅求和得到

\[
\mathbb E[\tau_h\mid s_0=s_i]\le s_i/\delta.
\]

该界对给定、随时间变化的外生 I 序列仍成立，故每次 excursion 几乎必然吸收且期望有限。只有时间齐次固定核、固定 reset 分布及同一再生规则时，才进一步有

\[
\nu_h=[R\Delta t+\mathbb E_v\tau_h]^{-1}.
\]

不能对任意时变输入或未定义的反馈直接套常数长期率。首版无需增加 ν API。

## 6. 首版实现与资格规格建议

1. 固定所有格点、σ、δ、\(M_{\rm drift}\)、Δt、R、one-hot reset v、初始 p/q、有限外生 I 序列、C/P 数组；仅求两权重梯度。reset 支持仅为正格点，未覆盖 reset 在 action 区的立即循环模型。
2. 预先固定严格 CFL 裕量 \(\Delta t=\eta/(\sigma^2/h^2+M_{\rm drift}/h)\)，\(0<\eta<1\)。不用随权重取 max 的自适应步长，也不在参数 FD 时重选网格。
3. 用非负 stay/down/up 系数的 stencil，而非先形成容易相消的 \(p+\Delta tQp\)。事件直接取同一 downward flow 的首项；释放与队列按上述时间定义。稳定 sigmoid；非法有限性或 CFL 显式拒绝，不用 abs、clip、归一化掩盖失败。
4. 保存每步 I、z、m、d/u、stay/down/up、p/q、e、释放量、质量误差，以及伴随和两权重逐步梯度贡献。ring buffer 须保存逻辑时间与槽位映射。精确算术守恒不等于逐位浮点守恒，后者必须作为观测误差报告。
5. 预定非平凡事件损失、终端 active 损失、两权重方向 FD、VJP 内积检查和“最终总质量梯度为零”负对照。所有扰动固定原输入、初始状态、dt/R 与拓扑。
6. R=1 和 R>1 分别核验 queue transport 的事件/释放时间差 RΔt；含初始 refractory 质量、首格吸收质量和顶端质量的固定案例。独立队列子核检查不能替代完整流模型资格。
7. 先冻结源码/协议/数值域与容差，再唯一运行，保存完整失败与成本。基本转移 O(M)/步；队列可 ring-buffer，reverse sweep 仍需时间反传与必要的保存/重计算，未证明训练速度优势。

## 7. 反馈与移动边界不在当前证明内

若 \(I_n=I_n(x_n)\)，实际 forward 的非负和质量仍可逐次验证，但状态 Jacobian 还含 \((\partial T/\partial I)x\,(\partial I/\partial x)\)，不再仅为 T；上述线性伴随不增大界不能原样套用。

若加入有界边界 filter b，必须明确 margin 漂移 \(d(V-b)\)、b 的更新、reset 相对位置、上端截断、可能的格点重映射与所有额外 VJP。当前没有这些状态，也不声称全耦合问题已经证明。

本稿为纯数学与实现协议建议；0 新科学运行、0 原作业重放、0 Git ref 修改。



