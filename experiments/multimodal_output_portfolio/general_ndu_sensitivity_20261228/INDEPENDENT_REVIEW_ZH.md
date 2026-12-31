# T1 一般仿射 BSDE 敏感度：独立审阅

## 绑定范围与结论

独立审阅对象为 `experiments/multimodal_output_portfolio/general_ndu_sensitivity_20261228/` 的两个冻结候选：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| affine_bsde.py | 6772 | 788f93e65ae57b3a29063b829303003da8b682d14f770a5350a7079da14dc34e |
| qualify.py | 6270 | 349f20a42b0f136d4eb9caadb7180e01e6ba61f212c4d1f44c618cd84750f202 |

结论：在代码声明的有限时域、固定原始输入 law、固定 Brownian 参考测度和适度参数数值域内，闭式 U/Z、七坐标总导数、adjoint 符号及现有资格逻辑一致。审阅者没有改动两源；隔离复制前后原始源哈希相同。本审阅不把该仿射族的资格扩展为任意非线性 NDU、神经 BSDE 求解器或自然全模态模型的资格。

## 数学核验

令 τ=T−t，F(α,τ)=∫₀^τ exp(αv)dv。采用源码的 BSDE 约定

\[
dU_t=-[r+\alpha U_t+\beta Z_t]dt+Z_t\,dW_t,
\quad dS_t=b\,dt+\sigma\,dW_t,\quad S_0=wx,
\quad U_T=g\cos S_T.
\]

对应 PDE 为

\[
u_t+b u_s+\tfrac12\sigma^2u_{ss}+r+\alpha u+\beta\sigma u_s=0.
\]

直接代入可验证

\[
u(t,s)=g e^{(\alpha-\sigma^2/2)\tau}
\cos[s+(b+\sigma\beta)\tau]+rF(\alpha,\tau),
\qquad Z(t,s)=\sigma u_s(t,s).
\]

漂移位移是 **b+σβ**；负号版本不能满足该 BSDE 约定。τ=0 时 u(T,s)=g cos s，Z(T,s)=−gσ sin s；F(α,0)=0。源码使用同一终端边界。

记 D=exp[(α−σ²/2)T]、φ=wx+(b+σβ)T。七坐标梯度依序为

\[
\left(
-gDx\sin\phi,
-gDT\sin\phi,
-gDT(\sigma\cos\phi+\beta\sin\phi),
gDT\cos\phi+rF_\alpha,
-gD\sigma T\sin\phi,
F,
D\cos\phi
\right).
\]

其中 σ 总导数同时包含方差项 −gDσT cos φ 与位移项 −gDβT sin φ。代码没有把固定 Brownian 参考下的 `∂σS_T=W_T` 错换为零，或遗漏后一个项。

对任意参数方向 h，前向 tangent 为

\[
X_t=xh_w+t h_b+W_t h_\sigma,
\quad K=h_g\cos S_T-g\sin S_T X_T.
\]

线性 tangent BSDE 的直接 driver 扰动是
h_r+h_αU+h_βZ。乘子满足

\[
d\Lambda_t=\alpha\Lambda_tdt+\beta\Lambda_tdW_t,
\quad\Lambda_t=e^{(\alpha-\beta^2/2)t+\beta W_t},
\]

故条件于原始输入 x，

\[
V_0=\mathbb E\left[
\Lambda_TK+\int_0^T\Lambda_t(h_r+h_\alpha U_t+h_\beta Z_t)dt
\mid x\right].
\]

乘积公式中的交叉变差取消了 tangent driver 的 βQ 项；源码乘子符号正确。数值积分需要各时点 W_t 的 Gaussian 边际，因为每个被积项只依赖 t 与 W_t；此处不需要把不同 quadrature 时点组织成一条采样路径。它仍然使用已知解析 U/Z，不构成独立的后向方程数值求解。

固定输入概率 (.3,.7) 下，外层目标是线性平均 E_μ U₀，梯度同样线性平均。源码明确没有改为 entropic root 聚合，也没有引入当前输入 law 的参数导数。

## α 连续极限和积分实现

\[
F(\alpha,T)=T\sum_{k\ge0}\frac{(\alpha T)^k}{(k+1)!},
\qquad
F_\alpha(\alpha,T)=T^2\sum_{k\ge0}
\frac{(k+1)(\alpha T)^k}{(k+2)!}.
\]

因此 F(0,T)=T，F_α(0,T)=T²/2。源码的小参数递推正是上述两级数；`abs(alpha*T)<=.25` 分支避免 0/0 和小数相消，其余分支采用 expm1。有限项近似和 Gaussian/time quadrature 仍是 F64 数值实现；本审阅没有赋予它们全域有向舍入误差保证。

## 实际独立资格

将两源复制到隔离目录后，运行原有 `qualify` 入口一次，未扩大原实验规模。实际 exit 0；资格内部耗时 1.682969358 秒，隔离调用总耗时 2.105883528 秒。结果包括：

- 54 个参数配置、两个固定输入，共 108 个输入参数组合；每组核验七个坐标。
- 全部闭式/adjoint 误差中的最大值为 6.661338147750939e−16。
- 五点有限差分误差最大值为 1.3041789870271714e−12，发生在 σ 坐标。
- 固定 μ 线性聚合误差最大值为 5.551115123125783e−16。
- α=0、±1e−12 配置通过；α=0 的 F 与 F_α 数组精确匹配对应延拓表达式。
- 故意删除乘子中随机 f_Z 因子的消融最大误差为 .41311251809610283；β=0 时两个实现结果相同。
- 非有限或时域外 evaluation time 均按现有资格拒绝。

隔离收据、日志及原始结果位于工作区 `t1_independent_review_788f93e6/`。这些数字对应上述两源的本地独立执行，不能重标成随后 Colab 的执行结果。

## 独立性与适用边界

闭式梯度、闭式 root 值的五点有限差分，以及 tangent-adjoint 的 Gaussian/time quadrature 提供三种相互校验的计算表达。有限差分仍基于同一闭式 root 值；adjoint 积分仍调用解析 U/Z。因此实际数值资格检验的是敏感度公式的相互一致性，PDE/终端条件则由上面的直接数学代入另行核验。它没有验证神经 BSDE 训练收敛、离散化稳定性或未知模型估计误差。

该有限参数族在局部参数邻域内具有所需平滑性、Brownian 指数矩及积分可积性。向一般系统推广时，需要固定参考测度和有效的 Brownian martingale representation、系数与参数导数的局部统一可积包络、微分与条件期望可交换，以及乘积局部鞅成为真鞅的条件。状态跳跃、硬阈值、reset、参数相关离散 law、优化策略包络和移动支持均没有被这个例子自动覆盖。

本审阅没有声称训练了 BSDE solver，也没有对自然 encoder/decoder 的质量、速度或全模态效果作推断。

