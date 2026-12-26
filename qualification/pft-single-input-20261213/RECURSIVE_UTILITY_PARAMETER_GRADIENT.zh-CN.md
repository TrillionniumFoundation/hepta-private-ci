# 递归效用到权重梯度：一个可证明、可实现的受限接口

本节独立推导局部可微子模型的参数敏感度，把“计算出 NDU 的 U、Z”与“知道怎样改权重”之间缺少的步骤写明。不宣称新的通用随机最大值原理或已部署随机 Hepta 训练器。

递归效用的伴随方法已有成熟研究。[Hu 2017](https://doi.org/10.1186/s41546-017-0014-7) 研究包含 Z、一般控制域的随机最大值原理。[Ji–Xu](https://doi.org/10.1137/21M1418204) 的相关算法仍是有条件的逐次逼近。下面的固定参数一阶变分不是它们更一般结论的替代；这里直接给出自己的乘积恒等式推导。

## 1. 声明模型与假设

固定参数向量 \(\theta\in\mathbb R^p\)、输入 x 和外部目标 y，考虑

\[
dH_t=b(t,H_t,\theta)dt+
\sum_{j=1}^{d}\sigma^j(t,H_t,\theta)dB_t^j,
\qquad H_0=h_0(\theta,x),
\]

\[
dU_t=-f(t,H_t,\theta,U_t,Z_t)dt+Z_t^\top dB_t,
\qquad U_T=g(H_T,\theta;y).
\]

这里 \(H_t\in\mathbb R^n\)、\(U_t\in\mathbb R\)、\(Z_t\in\mathbb R^d\)。多维 NDU 必须先给固定的标量化，或另行推导向量伴随，不能默默求和。

前向系数不直接依赖同时求解的 U、Z；theta 在整条轨迹中固定。时间 t 是声明的状态/效用递归时间，不能与参数优化时间混用。全耦合前向、结构跳跃与离散工具不在此式的无条件范围内。

假定初始 sigma-field 平凡，系数、h0、g 在研究区域可微，前后向解及一阶变分存在，以下乘积的局部鞅可取零期望，且导数可以交换期望。足够的导数界、矩和适当正则性可保障这些步骤；数值残差小不证明这些假设。外部目标 y 不随 theta 改写。

## 2. 固定参数变分

令 \(v=D_\theta H\,\delta\theta\)，\(w=D_\theta U\,\delta\theta\)，
\(\zeta=D_\theta Z\,\delta\theta\)，全部偏导沿同一个参考解求值。则

\[
dv=(b_Hv+b_\theta\delta\theta)dt+
\sum_j(\sigma_H^jv+\sigma_\theta^j\delta\theta)dB^j,
\quad v_0=h_{0,\theta}\delta\theta,
\]

\[
dw=-(f_H^\top v+f_\theta^\top\delta\theta+
f_Uw+f_Z^\top\zeta)dt+\zeta^\top dB,
\quad w_T=g_H^\top v_T+g_\theta^\top\delta\theta.
\]

若输入经过可训练 encoder，知道 x 不等于知道与 theta 无关的初始隐藏状态，h0 的导数不能省略。终端 decoder 或代价直接依赖 theta 时，g 的显式参数导数也不能省略。

## 3. 消去效用变分的前向权重

定义

\[
d\lambda_t=\lambda_t f_Udt+\lambda_t f_Z^\top dB_t,
\qquad\lambda_0=1.
\]

Itô 交叉变差抵消 \(-\lambda f_Z^\top\zeta\)，所以

\[
d(\lambda w)=-\lambda(f_H^\top v+
f_\theta^\top\delta\theta)dt+dM.
\]

取期望得

\[
w_0=\mathbb E\!\left[
\lambda_T(g_H^\top v_T+g_\theta^\top\delta\theta)
+\int_0^T\lambda(f_H^\top v+f_\theta^\top\delta\theta)dt
\right].
\]

f 依赖 Z 时，不能仅保留 lambda 的漂移项。lambda 是递归效用的敏感度权重，不是已归一化的概率或网络权重。

## 4. 消去状态变分的反向伴随

定义 \(P_t\in\mathbb R^n\)、\(Q_t^j\in\mathbb R^n\)：

\[
dP=-\left[b_H^\top P+\sum_j(\sigma_H^j)^\top Q^j+
\lambda f_H\right]dt+\sum_jQ^j dB^j,
\qquad P_T=\lambda_Tg_H.
\]

Itô 乘积给出

\[
d(P^\top v)=
\left[-\lambda f_H^\top v+
P^\top b_\theta\delta\theta+
\sum_j(Q^j)^\top\sigma_\theta^j\delta\theta\right]dt+dN.
\]

代回上一式，得到

\[
\boxed{\nabla_\theta U_0=
h_{0,\theta}^\top P_0+
\mathbb E[\lambda_Tg_\theta]+
\mathbb E\int_0^T
\left[b_\theta^\top P+
\sum_j(\sigma_\theta^j)^\top Q^j+\lambda f_\theta\right]dt.}
\]

这是所声明子模型的梯度恒等式，不是 theta 的闭式值。它需要状态解、效用解、局部导数与伴随解；也没有由内部效用提高识别历史权重。

共享静态 theta 的内点驻点条件是这个完整积分/期望为零。不能强迫每一时刻、每个节点的 Hamiltonian 参数偏导各自为零，再拼接不同权重；那改变了可行控制集合。对一般非凸随机控制的充分最优性，也不能仅靠这条一阶必要条件宣称成立。

## 5. 两个解析对照

这是纸面计算，不是另一次 Hepta 或 LLM 实验。

### Z 为零，但参数梯度非零

取 \(dH=\theta dt\)、H0=x、\(f=rU+a\theta+cH\)、g(H)=H。直接解得

\[
U_0=e^{rT}(x+\theta T)+
\int_0^Te^{rt}[a\theta+c(x+\theta t)]dt,
\]

\[
\partial_\theta U_0=e^{rT}T+
a\frac{e^{rT}-1}{r}+
c\frac{e^{rT}(rT-1)+1}{r^2}.
\]

r=0 的连续极限是 \(T+aT+cT^2/2\)。这里 Z 恒为零，
\(\lambda_t=e^{rt}\)，
\(P_t=e^{rT}+\int_t^Tce^{rs}ds\)；
积分 \(P_t+a\lambda_t\) 给出相同结果。

### 参数改变扩散时，缺少 Q 项会算错

取 \(dH=\theta dB\)、H0=0、\(f=\kappa Z\)、g(H)=H。验算可得

\[
U_t=\theta[B_t+\kappa(T-t)],\quad Z_t=\theta,\quad
\partial_\theta U_0=\kappa T.
\]

此时
\(\lambda_t=\exp(\kappa B_t-\kappa^2t/2)\)，
\(P_t=\lambda_t\)，\(Q_t=\kappa\lambda_t\)。
梯度式只剩 \(\mathbb E\int_0^TQ_tdt=\kappa T\)；
漏掉扩散参数项会错误地得到零。kappa=0 时 Z 仍可非零，而梯度为零。U、Z 与权重梯度不应互换。

## 6. Hepta Neuron 与 HIA 的实现位置

解析 neuron 算子可提供 b、sigma 的局部 JVP/VJP，以及平滑区域内的状态/价值导数，减少通用计算图求导开销。冻结参数时可以缓存兼容解析因子。HIA 可实现这些小核、伴随累积、数值界和固定布局；这样仍然使用梯度信息。

有限体积 remap、QVI active set、first-passage/reset 或状态事件需要另查。先区分物理分支与求解器迭代路径；跨 knot 或跳跃可能需要方向导数、广义导数、事件敏感度或一致离散化。一个参考点的 FD/AD 通过不能证明大邻域适用。当前 endpoint-only 半径诊断需要按此区别解释，不能仅凭 branch flag 就宣布输出不连续。

若更新局限于固定特征凸读出空间，可以进一步消为直接线性解，见 BOUNDARY_CONTROL.zh-CN.md。表示本身不足时，精确头部求解不会制造丢失的信息；上述伴随显示了仍须处理的信用路径。

## 7. 分布式聚合的准确条件

若固定外部目标为
\(J(\theta)=\sum_k a_kU_{0,k}(\theta)\)，a_k 与 theta 无关，
各节点使用共同模型/目标/参数点和完整敏感度，则梯度可以加权求和。
若 a_k 依赖 theta，还要加 \(\sum_kU_{0,k}\nabla a_k\)。

若全局目标是非线性
\(J(\theta)=\Psi(U_{0,1}(\theta),\ldots,U_{0,K}(\theta))\)，
系数应为同一全局状态下的 \(\partial_k\Psi\)。
简单平均各节点独立最大化的 NDU，不自动等于全局最优。
轨迹相互影响时必须包含耦合导数，不能假装路径独立。

通信协议须绑定参数点、外部目标与标量化、数据/路径、局部算子和伴随版本、数值尺度、时间/停时约定。消息哈希不证明梯度正确；仅交换局部 U、Z 也不足以恢复上式。

该接口说明怎样实现结构化求导和分布式敏感度。计算递归效用、传递全局信用、求出有用新参数与恢复历史权重依然是不同结论。

