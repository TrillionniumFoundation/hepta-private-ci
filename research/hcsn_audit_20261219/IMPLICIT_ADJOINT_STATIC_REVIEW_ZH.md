# 隐式 renewal / boundary-velocity adjoint：独立静态复核

审核对象：`c4234b690741e7baf9726ba9ed412e0e28f38fd6`。父求解器：`50293bb0f14a134bb961617a7bedf84ccbce6df7`。本文件记录源码与解析公式复核；没有执行该资格面板、数值求解或训练。

## 结论

在源码明确固定时间节点、delay、drift、diffusion、初始距离、reset gap、初始边界，仅对 input_offset、boundary_weight、flux_weight 求导的范围内，解析 history Jacobian、controller 参数导数、初始条件处理、全局隐式系统、loss 梯度和 adjoint 符号一致。

发布前须处理一个实质性的资格设计局限：两个当前基准工作点的 input_offset 都为零。制造 forcing 在反馈 gain 改变时一同改变，因此连续制造解对 gain 不变；其连续 loss 的两个 gain 梯度严格为零。零 offset 下可能观察到的非零离散 gain 梯度主要刻画离散误差，不能单独作为一般非平凡反馈学习的证据。建议加入预先固定的非零 offset 工作点，且仅在 offset=0 的两个工作点调用不含 offset 的父求解器做 parity。

## 1. Integrated hat basis

令速度插值为 \(w_h(t)=\sum_iw_i\phi_i(t)\)，边界为
\(b_h(t)=b_0+\int_0^t w_h(s)ds\)。
在区间 \([t_i,t_{i+1}]\)、宽度 \(h_i\)，令
\(q=\min(\max(t-t_i,0),h_i)\)。
该区间给第 \(i\)、\(i+1\) 个节点的积分权重分别为
\[
q-\frac{q^2}{2h_i},\qquad \frac{q^2}{2h_i}.
\]
源码 `boundary_matrix` 精确实现这个公式，故 \(B(t)=\partial b_h(t)/\partial w\)。
调用点都处在已定义时间区间内，且 \(B(0)=0\)。该实现不应被理解为区间外外插的导数；父 `boundary_at` 的区间外外插规则不同，但本面板没有使用区间外点。

\(J_h(s)\) 对节点值的导数是线性插值权重。源码 `interpolation_adjoint` 对这些权重做 scatter-add；固定 knots 且 \(s\in[0,t_n]\) 时正确。

## 2. 三个 Gaussian 导数

写 \(c=(\sigma\sqrt{2\pi})^{-1}\)。
对初始项，距离为
\(d_0=x_0-b_h(t)+b_0+\mu t\)，
\[
g_0=c\,d_0t^{-3/2}e^{-d_0^2/(2\sigma^2t)}.
\]
因 \(\partial_wd_0=-B(t)\)，
\[
\partial_wg_0=
-c\,t^{-3/2}e^{-d_0^2/(2\sigma^2t)}
\left(1-\frac{d_0^2}{\sigma^2t}\right)B(t),
\]
与源码负号一致。

对 shared absorption 项，使用父求积的 \(a=u^2\)、\(s=t-u^2\)，
\(d=b_h(t)-b_h(s)-\mu a\)。
变换后 integrand 为
\[
2c\,\frac d a e^{-d^2/(2\sigma^2a)}J_h(s).
\]
其 flux 节点导数为 Gaussian 系数乘线性插值权重；速度节点导数为
\[
2c\,a^{-1}e^{-d^2/(2\sigma^2a)}
\left(1-\frac{d^2}{\sigma^2a}\right)
J_h(s)[B(t)-B(s)].
\]
源码先做 \(B(t)-B(s)\) 再求和，方向与号均正确。

对 reset 项，\(s=t-r-u^2\)，出生边界在 \(s+r\)，
\(d_r=x_r-b_h(t)+b_h(s+r)+\mu u^2\)，
因此 \(\partial_wd_r=B(s+r)-B(t)\)。
源码的正系数乘 \(B(s+r)-B(t)\) 正确，没有误用 \(B(s)\)。
因为 delay、时间 knots、Gauss 点和权重固定，无需移动求积节点或对 support 指示函数求导；该结论不延伸到 delay 梯度。

## 3. 制造 forcing 与初始速度

定义 \(a_b=\tanh(b/s_b)\)、\(a_j=j/(1+j)\)，制造参考量 \(e_b,e_j\) 与这三个待求导参数无关。
drive 写成
\[
\operatorname{atanh}(v_*/v_{\max})
+\beta_b(a_b-e_b)+\beta_j(a_j-e_j)+\eta.
\]
令 \(c_v=v_{\max}(1-\tanh^2(\mathrm{drive}))\)，则
\[
C_b=c_v\beta_b(1-a_b^2)/s_b,\quad
C_j=c_v\beta_j/(1+j)^2,\quad
C_\theta=c_v(1,a_b-e_b,a_j-e_j).
\]
代码包括了 forcing 对 gain 的 \(-e_b,-e_j\) 导数；如果后续要研究固定外部 forcing 的 gain 灵敏度，必须改变参数化定义，不能沿用此导数。

初始约束为 \(J_0=0\)、\(w_0=C(0,b_0,J_0;\theta)\)。源码将二者作为全残差的第一个二元块，故自动包含
\(\partial_\eta w_0=v_{\max}[1-(v_*/v_{\max})^2]\)
在零 offset 工作点的贡献。把 \(w_0\) 误当固定值会漏项，本源码没有这个错误。虽然初始 controller 对独立坐标 \(J_0\) 的偏导非零，第一条约束强制 \(dJ_0=0\)，所以该项不造成伪灵敏度。

## 4. 隐式系统与 loss

对节点 \(n\)，
\[
F_{J,n}=J_n-H_n(J,w),\qquad
F_{w,n}=w_n-C(t_n,b_0+B_nw,J_n;\theta).
\]
源码矩阵行为
\((I-H_J,-H_w)\) 和
\((-C_j e_n^T,I-C_bB_n)\)，参数行为 \(0,-C_\theta\)，与残差一致。
时间因果性使全矩阵为二元 block 下三角，当前块的可逆性仍需条件或数值验证；小残差本身不能证明可逆性。

梯形权重为 \(q_i\)，loss 为
\[
L=\tfrac12\sum_iq_iJ_i^2+0.1\sum_iq_iw_i^2+
\tfrac12(b_0+B_Tw)^2.
\]
因此 \(L_J=q\odot J\)，
\(L_w=0.2q\odot w+b(T)B_T\)，源码正确。
若 \(M=F_z\) 可逆，\(S=-M^{-1}F_\theta\)，
\(M^T\lambda=L_z\)，
\(\nabla_\theta L=-F_\theta^T\lambda\)。
这里 loss 没有待求导参数的显式项；若扩大参数范围则必须重新检查。

## 5. 发布前的资格建议

1. 添加一个固定非零 input_offset 工作点，使两个 feedback gain 的梯度拥有非平凡轨迹含义。零 offset 两例保留作父 solver parity；非零 offset 不能错误要求与不含该输入的父 controller 相同。
2. 当前 state Jacobian 的 finite difference 只验证一个固定 sin 方向，并非每一列。可保留为经济的 JVP 检查，但字段和报告应准确表述；不要把它写成逐元素 full-Jacobian FD。
3. 除 forward/reverse dot agreement，增加并保存 \(MS+F_\theta\) 与 \(M^T\lambda-L_z\) 的归一化残差。前后两种计算共享同一个矩阵，dot agreement 不是独立的线性系统正确性证明。
4. 保存直接参数 FD 的整列 raw 数组及对应解析列，不仅最大误差标量。最好在 FD 求解循环前保存基准残差、矩阵、loss 梯度与解出的 sensitivities/adjoint，使后续某一扰动 solve 失败时既有产物不丢失。
5. 结论限于本固定 Gauss collocation 映射的导数。连续 PDE 梯度收敛还需一致的导数离散误差、uniform inverse bound 和适用函数空间；现有 primal 收敛与一次资格面板不自动补足这些条件。该 adjoint 原理属于一般隐式微分，不是 HCSN 独有的加速定理。
