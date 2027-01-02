# 固定预算反馈的动作幅度约束

日期：2027-01-01，America/New_York。保持同一终点、信息滤过、首达/reset/确定不应期物理、费用与固定乘子。本补件没有新增科学运行或设备资格。

## 模型与条件

active 坐标满足
\[
dX_i=(-\beta_i+u_i)dt+\sqrt{2D_i}\,dW_i,\qquad
r(u)=\sum_{i\in I(S)}\frac{\lambda}{4D_i}u_i^2,\quad \lambda,D_i>0.
\]
refractory 坐标保留原年龄输运，无此控制或 Brownian 运动。K(t,S) 是非空闭凸动作集，假定投影存在且可测；有限幅度盒是其一个例子。

定义惩罚策略目标 \(C_\delta(u)=J_{\rm orig}(u)+\delta Q_u(A)\)，其中原目标含终端、命中和控制费用。原 API 的 \(J_\delta=V_\delta-\delta q_\delta\) 表示原业务 continuation，不与 Cδ 混用。记 \(V_\delta^\infty=\inf_u C_\delta(u)\)、\(V_\delta^K=\inf_{u\in K}C_\delta(u)\)。

以下验证要求各相位所需正则性、原终点与 reset 拼接、可接受弱律、有限目标，以及局部化后鞅项可取期望。局部代数不额外证明任意 K 的全局强解、正则性或唯一性。

## 完成平方与正确投影

令 \(p_i=\partial_{x_i}V\)、\(a_i(p)=-2D_ip_i/\lambda\)。逐项完成平方：
\[
v\cdot p+r(v)=-\sum_i\frac{D_i}{\lambda}p_i^2
+\sum_i\frac{\lambda}{4D_i}(v_i-a_i(p))^2.
\]
于是
\[
\min_{v\in K}\{v\cdot p+r(v)\}
=-\sum_i\frac{D_i}{\lambda}p_i^2+\rho_K(p),\qquad
\rho_K(p)=\min_{v\in K}\sum_i\frac{\lambda}{4D_i}(v_i-a_i(p))^2\ge0.
\]
受限最优动作是
\[
u_K=\operatorname{Proj}^{D^{-1}}_K
\left(-\frac{2D}{\lambda}\nabla V_\delta^K\right).
\]
这里必须用受限值函数的梯度。盒约束投影是逐坐标裁剪，但直接裁剪自由值函数的动作通常只给候选策略，不能据此认定受限最优。

## Cole–Hopf 的剩余项

令 L 含原被动活动扩散和确定年龄输运。在无命中的相位内部，
\[
\partial_tV_\delta^K+LV_\delta^K
-\sum_i\frac{D_i}{\lambda}(\partial_{x_i}V_\delta^K)^2
+\rho_K(\nabla V_\delta^K)=0.
\]
代入 \(H=e^{-V_\delta^K/\lambda}\)：
\[
\partial_tH+LH-\frac{H}{\lambda}
\rho_K(-\lambda\nabla\log H)=0.
\]
剩余项依赖未知梯度，因此幅度约束通常留下非线性。原线性期望或有限计数求值器不自动成为受限问题的精确求解器；首达费用的乘法拼接及年龄输运仍保留。

若原自由最优动作在相关所有状态和时刻均属于 K，且原验证条件仍成立，则 ρK 为零、原策略受限可行且最优，两个值相等。这是一个充分复用条件；有限测试点未越限不足以证明全相关可达域满足条件。

## 沿实际策略律的精确费用差

对任意可接受策略 û，对自由最优值使用分相位 Itô 公式、reset 费用拼接、完成平方与期望：
\[
C_\delta(\hat u)-V_\delta^\infty(S_0)
=E_{\hat u}\int_0^T\sum_i\frac{\lambda}{4D_i}
(\hat u_i-u_{\delta,i}^\infty(t,S_t))^2dt.
\]
状态沿实际 û 的受控律积分，不能用自由策略律下的平方差代替。

若 û 是自由反馈在 K 上的投影且可接受，
\[
V_\delta^\infty\le V_\delta^K\le C_\delta(\hat u),\qquad
C_\delta(\hat u)-V_\delta^\infty
=E_{\hat u}\int_0^T\rho_{K(t,S_t)}
(\nabla V_\delta^\infty(t,S_t))dt.
\]
右端也是裁剪候选相对未知受限最优的惩罚目标差的上界，不是裁剪自动最优的证明。

回到原业务目标：
\[
J_{\rm orig}(\hat u)-J_{\rm orig}(u_\delta^\infty)
=E_{\hat u}\int_0^T\sum_i\frac{\lambda}{4D_i}
(\hat u_i-u_{\delta,i}^\infty)^2dt
-\delta\{Q_{\hat u}(A)-Q_{u_\delta^\infty}(A)\}.
\]
费用下降可能伴随风险上升。若 δ≥0 且原乘子活跃、\(Q_{u_\delta^\infty}(A)=\varepsilon\)，候选也满足 \(Q_{\hat u}(A)\le\varepsilon\)，则右端非负。仅增加动作限制不会优于同一信息、模型与目标下的原自由可行最优值；更好信息、表征或原实现近似误差属于另外的改进来源。

## 受限 FBSDE 与实现含义

在受限值函数及策略满足验证条件时，沿最优受控律令
\[
Y_t=V_\delta^K(t,S_t),\quad Z_i=\sqrt{2D_i}\partial_{x_i}V_\delta^K.
\]
则 active 区域有
\[
u_K=\operatorname{Proj}^{D^{-1}}_K
\left(-\frac{\sqrt{2D}}{\lambda}Z\right),\qquad
dY_t=-r(u_K)dt+Z_t\cdot dW_t^K-dF(n_t).
\]
命中使用原势差，释放不新增费用。投影与相位状态保留；通常不能继续套用原自由二次 driver 的闭式求解器。Z 是 Brownian 方向的值过程系数，不是任意神经权重的梯度。

现有 API 继续返回自由动作，本补件未修改其语义或向 owner 写入裁剪动作。新增受限 profile 应声明动作单位、幅度、状态依赖、采样和延时，保留原终点、固定 δ、历史计数与共同费用。资格分别报告原动作、实际动作、实际律下的积分差、原风险和原业务目标；离散化、近似状态、事件边界及求值/等待/失败/回滚成本另计。

本稿按已完成独立审阅后的符号澄清重新保存，惩罚目标统一为 Cδ，原业务 continuation 保持 Jδ。受限求解器、全域误差、HIA/设备执行和真实采用仍需各自验收；未用重跑生成历史科学原件。
