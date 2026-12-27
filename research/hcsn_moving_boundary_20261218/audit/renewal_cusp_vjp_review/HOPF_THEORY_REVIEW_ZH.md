# 两状态解析风险反馈模型的 Hopf 独立核对

这是对 root 提供的候选 ODE 的独立数学核对，没有运行 ODE 数值积分、分岔追踪、重置实验或网络训练。它与 cusp renewal VJP 的有限求积资格分别成立，不能互相替代。

## 1. 模型及局部光滑性

给定 ell>0、g>0、tau>0，对 x>0 令 z=x/ell，

\[
P(x)=2[(1-z^2)\Phi(-z)+z\phi(z)],
\]

并在 x<=0 延拓为 1。考虑

\[
\dot x=I-gx-\kappa P(x)+\eta w,\qquad
\tau\dot w=P(x)-w.
\]

直接微分得到

\[
P_z'=-4z\Phi(-z),\quad
P_z''=4[z\phi(z)-\Phi(-z)],\quad
P_z'''=4(2-z^2)\phi(z).
\]

对 x 的 k 阶导数必须再除以 ell^k。P 在 x>0 光滑；延拓在 x=0 为 C1，但不是 C2。本证明固定 x*>0 并限制在正侧邻域，不使用跨零的三阶展开。

## 2. 平衡分支与横截性

取固定 x*>0，w*=P(x*)，沿

\[
I(\kappa)=gx^*-(\eta-\kappa)P(x^*)
\]

保持同一平衡点。令 s=-P'(x*)>0，其线性化矩阵为

\[
A=\begin{pmatrix}-g+\kappa s&\eta\\-s/\tau&-1/\tau\end{pmatrix}.
\]

因此 trace=κs-g-1/tau，det=[g+(eta-κ)s]/tau。设

\[
\kappa_H=\frac{g+1/\tau}{s},\qquad \eta>\kappa_H,
\]

则临界点有一对纯虚特征值 ±iω，

\[
\omega^2=\frac{g+(\eta-\kappa_H)s}{\tau}>0,\qquad
\left.\frac{d\operatorname{Re}\lambda}{d\kappa}\right|_H=\frac{s}{2}>0.
\]

横截性沿上述补偿 I(κ) 分支。若固定 I 改变 κ，平衡位置一般变化，不能直接套用 s/2。

## 3. 二阶形式与三阶径向系数

消去 w（eta>0 保证变换非退化），得到

\[
\ddot x+[g+1/\tau+\kappa P'(x)]\dot x
 +[gx-I-(\eta-\kappa)P(x)]/\tau=0.
\]

记阻尼 A(x)=g+1/tau+κP'(x)，回复项 B(x)=[gx-I-(eta-κ)P(x)]/tau。在临界点

\[
A_1=A'(x^*)=\kappa_H P'',\quad A_2=A''(x^*)=\kappa_H P''',\quad
B'(x^*)=\omega^2,\quad B_2=B''(x^*)=-\frac{\eta-\kappa_H}{\tau}P''.
\]

取 u=x-x*、v=-dot x/ω，使用原物理时间；线性部分为 dot u=-ωv、dot v=ωu。按此半径和时间约定，三阶径向系数为

\[
\ell_1=-\frac{A_2}{16}+\frac{A_1B_2}{16\omega^2}
 =-\frac{\kappa_H}{16}\left[P'''
 +\frac{(\eta-\kappa_H)(P'')^2}{\tau\omega^2}\right].
\]

符号、交叉项和 1/16 因子均与独立推导一致。不同时间或特征向量归一化会改变被称作“第一 Lyapunov 系数”的数值；例如改用时间 ωt，上式系数除以 ω。局部分岔方向和稳定性不受正缩放影响。

### 独立多尺度核对

在临界点写

\[
u=R\cos\theta+R^2(U_0+U_2\cos2\theta+V_2\sin2\theta)+O(R^3).
\]

二阶常数项与二次谐波给出

\[
U_0=-\frac{B_2}{4\omega^2},\qquad
U_2=\frac{B_2}{12\omega^2},\qquad
V_2=-\frac{A_1}{6\omega}.
\]

三阶右端的 sinθ 系数为 ω(A2-A1*B2/ω²)R³/8，左端慢幅项为 -2ω dot R sinθ。因此 dot R=(-A2+A1*B2/ω²)R³/16，独立复现上式。B 的三阶保守项改变频率，不额外贡献这一阶径向系数。

## 4. 超临界稳定小周期及有效范围

若 0<z*=x*/ell<sqrt(2)，则 P'''(x*)>0。由于 κH>0、eta-κH>0，得到严格 ell1<0。径向正规形为

\[
\dot\rho=\frac{s}{2}(\kappa-\kappa_H)\rho+\ell_1\rho^3+\text{高阶项}.
\]

因而沿补偿平衡分支，κ 略小于 κH 时平衡局部稳定；κ 略大于 κH 时平衡失稳，出现局部稳定的小振幅周期。其首阶振幅满足

\[
\rho\sim\sqrt{\frac{s(\kappa-\kappa_H)}{-2\ell_1}}.
\]

稳定性是周期轨道的轨道渐近稳定性，时间相位方向仍为中性。“略大于”由局部邻域限制，不能外推至任意 κ、证明全局唯一周期或保证大振幅行为。取参数足够接近临界点，周期就留在 x>0，故不触及 C1 拼接点。

一个正输入例为 ell=x*=g=tau=1，eta=κH+1。此时 s=4Φ(-1)，P*=2φ(1)，

\[
I_H=1-2\phi(1)>0,\qquad \omega^2=1+s.
\]

因此正输入与超临界条件可同时满足，不需借用其他四状态模型的分岔结果。

## 5. 结论边界

给定解析响应 P 可以进入一个拥有可证明局部超临界 Hopf 分岔的两状态反馈 ODE，提供平滑相变及稳定振荡的明确构造。这是新增的 ODE 子模型。

它尚不是具有内生非线性反馈的原始 first-passage SDE 的精确解，也不是 He–Xiong equity/put 合约的直接动态等同。小周期留在正安全距离，不自动产生跨零、重置或二元事件；如何把连续周期转成可测事件、如何与 renewal reset 模块一致耦合，仍需另行定义及验证。本推导没有给出全网训练可扩展性、全模态质量或训练速度优势。
