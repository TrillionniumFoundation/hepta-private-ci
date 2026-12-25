# 可训练边界的正性参数化与受约束直接编辑

这是一项数学构造，尚未接入已冻结的算子或两层实验。目的在于把
[正性与求和条件数](POSITIVITY_AND_CONDITIONING_ZH.md) 的余量转成可训练参数，
使普通 BP 可以保持当前 fixed-grid cusp 权重的合法性。

## 1. 可行域是显式线性不等式

宏节点为 t_{s_0},…,t_{s_{K+1}}，端点高度 theta_0,…,theta_{K+1}；
Delta_l=(s_{l+1}−s_l)h>0，段斜率 v_l=(theta_{l+1}−theta_l)/Delta_l。
在内部宏节点 j=s_l，令 gamma=2*sqrt(2/pi)，则

\[
\beta_j=\frac{\gamma}{\sigma}(v_l-v_{l-1}),
\qquad
L_l\theta=
\frac{\theta_{l+1}-\theta_l}{\Delta_l}
-\frac{\theta_l-\theta_{l-1}}{\Delta_{l-1}}.
\]

取固定余量 0<delta_0<1。要求 c_j≥delta_0*h 等价于

\[
\gamma E_{N-s_l} L_l\theta
+(1-\delta_0)h\sigma\ge0,\quad l=1,\ldots,K.
\]

固定 sigma>0 时，这是 theta 的凸多面体。允许 sigma 一起变化时，以上条件在
(theta,sigma) 中仍是线性不等式；再与 sigma>0、正绝对初始 margin 等线性域相交。
窗口内不可达的晚节点必须包含在这些约束中。均值漂移 mu 在 beta 中抵消。

严格内部 c_j>delta_0*h 是开凸集；实际软件若采用闭余量约束，应另计数值误差。
这项凸性只针对权重正性，不表示原任务损失或首达算子是凸的。

## 2. 覆盖整个严格内部的平滑坐标

独立选 theta_0、初始斜率 v_0，以及每个内部宏节点的实数 u_l。定义

\[
\beta_{s_l}=\frac{h}{E_{N-s_l}}
\{\operatorname{softplus}(u_l)-(1-\delta_0)\},
\]

\[
v_l=v_{l-1}+\frac{\sigma}{\gamma}\beta_{s_l},
\qquad
\theta_{l+1}=\theta_l+\Delta_l v_l.
\]

首先用 theta_1=theta_0+Delta_0*v_0，随后按 l=1,…,K 递推。
此时每个内部宏节点恰有

\[
\frac{c_{s_l}}h=\delta_0+\operatorname{softplus}(u_l)>\delta_0.
\]

因此计数权重及所有可达重注入权重均为正，前向带符号求和条件数上界为
(2−delta_0)/delta_0。其他内部细节点 beta=0、c/h=1；端点 c=h/2。
这个界针对实数数学坐标，有限精度还须检查实际余量。

对任意满足严格余量的 theta，恢复 v_0 后，设

\[
r_l=\frac{c_{s_l}}h-\delta_0>0,
\qquad u_l=\log(\exp(r_l)-1),
\]

即可反解。实际实现应使用稳定的 softplus 及逆函数分支，避免大 r 的 exp 上溢。
因此此坐标覆盖相应严格内部，除了约定的正性余量外没有额外删除边界形状。
每个对角链
`d theta_(l+1)/d u_l = Delta_l*sigma*h/(gamma*E_(N-s_l))*sigmoid(u_l)`
严格为正，连同 theta_0 和 v_0 构成局部非退化的三角坐标变换。
K=0 时仅留下两个仿射边界坐标，不需要 beta 或 softplus。

平直 beta=0 对应 softplus(u_l)=1−delta_0，是有限 u_l；其坐标导数仍非零。
所以该参数化不允许按当前 beta=0 删除单位 cohort 或反向路径。

## 3. 与真实物理参数的完整链

sigma 改变时，上述递推的 v_l 和 theta 也随 sigma 改变；训练必须让这条链留在
计算图内。不能只把新 theta 传给算子，再使用固定 theta 条件下的 sigma 梯度。
若使用绝对初始状态 V_0，还必须显式传入 x_0=V_0−theta_0。
可选 theta_0=V_0−softplus(z) 来保证 x_0>0，但同样要保留两处 theta_0/x_0 的链。

这些约束不保证局部空间求积已经解析、cutoff 足够、漂移不极端，或所有浮点值有限。
已有质量门与物理参数门仍需要执行。softplus 在极负输入处的导数可能很小；可行性
和求和条件数有界不等于优化条件数良好，也没有训练速度结论。

参数化依赖 h、E 和固定窗口。精化网格时，应保留物理边界 theta，再按新 E 反解 u；
直接保持相同 u 会改变 theta，不能拿这样的两次运行当成同一模型的网格精化。
反编码前须确认新网格仍满足所选严格余量；若不满足，该余量下不存在有限 u。

## 4. BP 步长和直接编辑的可行性约束

若直接优化物理坐标 theta，记上述线性不等式为 A z≥0，z=(theta,sigma)。
在严格可行点 z 与搜索方向 d_z，所有线性约束允许的正步长上界为

\[
\alpha_{\max}=\min_{i:(Ad_z)_i<0}\frac{(Az)_i}{-(Ad_z)_i},
\]

空集时为正无穷；sigma 下界、初始 margin 等约束需一并加入矩阵与仿射常数。
对写成 A*z+c≥0 的仿射约束，分子应使用完整剩余量 A*z+c，分母仍为 −A*d_z。
取严格小于有限 alpha_max 的步长可保持该严格域。公式没有处理非线性局部质量门，
也不是无需损失评价的下降保证。

对冻结特征上的局部权重编辑，可以在最小改动目标中加入相同线性约束：

\[
\min_{\Delta z}\tfrac12\Delta z^T Q\Delta z,
\qquad A(z+\Delta z)\ge0,\quad B\Delta z=b.
\]

Q 正定时是凸二次规划；若有可行解，最优解唯一。B 可表示实际已知的线性保护
要求与校准目标。目标相互冲突或超出可行域时可以无解，不能跳过可行性判断。
一般输出损失和隐藏表示不是线性的，不能凭此将完整网络训练变成一次 QP。

## 5. 本项闭合的内容

本节把数值正性余量写成可审查的凸约束、显式平滑坐标及受约束局部编辑问题。
它为保持连续 BP 和控制局部取消提供了构造。这里没有新实验，没有更改既有
冻结协议，没有宣称可训练不应期、可训练宏节点时钟、二阶算子或未知表示的直接逆解。
