# 完整 JVP 的局部数值误差：由独立 root / tangent residual 控制

本短补充针对 unscaled_full_jvp 的同一固定有限律，不增加求根或模型调用。它给出以后接入真实 interval backend 时可用的误差公式；本轮 binary64 residual 仍只是点值诊断，不能据本定理自行改称已认证梯度。

写

\[
z_*=\frac{N(u_*)}{D(u_*)},\qquad
D(u)=1+h(\rho+\lambda\tanh u),\quad
m=1+h(\rho-\lambda)>0,
\]
\[
N(u)=d\mu-\frac{\beta}{2s}dv-(s-1)d\beta-h\,dc
-hu\,d\rho-h\log\cosh(u)d\lambda
-(\rho u+\lambda\log\cosh(u)+c)\,dh.
\]

这里 \(\mu,v,d\mu,dv,h,\rho,\lambda,\beta,c\) 及方向均为固定的真实输入；只考察根近似引起的 JVP 误差。输入量化、条件律误差和它们的梯度误差不包含在内，必须另行计入。

假设有独立严格根界 \(|\hat u-u_*|\le\varepsilon_u\)，以及任意候选 tangent \(\hat z\) 的严格 residual 上界

\[
R_z\ge |N(\hat u)-\hat zD(\hat u)|.
\]

令

\[
L_N=h(|d\rho|+|d\lambda|)+(\rho+\lambda)|dh|.
\]

因为

\[
N'(u)=-h\,d\rho-h\tanh(u)\,d\lambda
-(\rho+\lambda\tanh u)\,dh,
\quad |N'|\le L_N,
\]
\[
D'(u)=h\lambda\operatorname{sech}^2u,\quad |D'|\le h\lambda,
\]

有严格界

\[
\boxed{\;
|z_*-\hat z|
\le\frac{R_z+(L_N+|\hat z|h\lambda)\varepsilon_u}{m}.
\;} \tag{1}
\]

证明直接使用
\(D(u_*)(z_*-\hat z)=N(u_*)-\hat zD(u_*)\)，在 \(\hat u\) 加减后分别以 residual 和 Lipschitz 常数控制，再除以 \(D(u_*)\ge m\)。

若另外有原 scalar equation 的严格 residual
\(R_u\ge|H_h(\hat u)-RHS|\)，则
\(\varepsilon_u\le R_u/m\)，从而

\[
|z_*-\hat z|
\le R_z/m+(L_N+|\hat z|h\lambda)R_u/m^2. \tag{2}
\]

若实现先得到 \(\widehat N,\widehat D\)，并有已验证的
\(|\widehat N-N(\hat u)|\le\varepsilon_N\)、
\(|\widehat D-D(\hat u)|\le\varepsilon_D\)，则可取

\[
|N(\hat u)-\hat zD(\hat u)|
\le \varepsilon_N+|\hat z|\varepsilon_D
+|\widehat N-\hat z\widehat D|
=:R_z.
\]

最后一项也须按真实算术误差控制，不能假定一次 F64 除法使它为实数零。直接 interval 计算 \(N(\hat u)-\hat zD(\hat u)\) 可以避免这个假定。

当 h/rho/lambda 的方向全为零时，\(L_N=0\)，但只要 lambda>0，分母仍随 root 变化，仍保留 \(|\hat z|h\lambda\varepsilon_u/m\)；不能据“profile 固定”把 root 误差对输入梯度的影响全部删掉。

## 接口意义与限制

1. 现 unscaled_jvp.py 返回的 value/JVP 可以作为独立检验的候选值；验证器不必信任其迭代路径。
2. 若以后用 native enclosure 或另一个严格 backend 给出同一目标/同一正规化 law 的 root 界，再严格评价 tangent residual，即可得到式 (1) 的方向误差界。
3. 旧 scaled-native 与 unscaled 目标的映射、F64 mass/算术和 profile 映射误差必须先按各自合同处理，不能把不同目标的 interval 混入这里。
4. 多时期需要逐层把下一层的 value 与 tangent 区间共同传入，重新包围 \(\mu,v,d\mu,dv\)。仅有 value 的统一 sup 误差，不足以声称模型参数梯度也有相同误差界。
5. 这不是对 argmax 切换、不可微 floor、条件概率估计偏差或真实未知后继 law 的自动控制。它只关闭固定光滑标量节点中“root 精度怎样影响完整 JVP”的局部数学环节。
