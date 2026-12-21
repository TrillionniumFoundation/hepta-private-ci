# 固定时间核下，共享 drive 学习的稳定界

这是下一项原生学习切片的数学设计，不是该学习循环已经执行或通过的声明。它复用已验证的二维 backward-Euler forward/VJP，冻结衰减、旋转和时间间隔，只更新两维共享 drive。

## 1. 有限轨迹与灵敏度

设 J 的转置为 −J，J²=−I，λ>0，ω 为固定实数，δ_t≥0。令
\[
D=\lambda I-\omega J,\quad B_t=(I+\delta_tD)^{-1},\quad
z_t=B_t(z_{t-1}+\delta_t v),\quad z_0=0.
\]
对于固定的有限时间序列，z_T=S_Tv，其中
\[
S_t=B_tS_{t-1}+\delta_tB_t,\qquad S_0=0.
\]
二维旋转结构给出
\[
\|B_t\|_2=
[(1+\lambda\delta_t)^2+(\omega\delta_t)^2]^{-1/2}
\le r_t=(1+\lambda\delta_t)^{-1}.
\]
由 \(\delta_t r_t=(1-r_t)/\lambda\) 和归纳法，
\[
\|S_T\|_2\le \frac{1-\prod_{t=1}^{T}r_t}{\lambda}
\le \lambda^{-1}.
\]
该界允许不规则间隔和零间隔，不需要把时间序列当成等间隔。

对固定终端目标 y，
\[
F(v)=\tfrac12\|S_Tv-y\|_2^2,\quad
g(v)=S_T^\top(S_Tv-y),\quad
\nabla^2F=S_T^\top S_T.
\]
因此梯度 Lipschitz 常数可取 L=λ⁻²。固定 λ=1 时，η=1/2 满足 η≤1/L；这为有限数值切片给出无需调参搜索的步长。

若至少一个 δ_t>0，则所有 B_t 都是同一个 D 的有理函数，彼此可交换，
\[
S_T=(I-P_T)D^{-1},\quad P_T=B_T\cdots B_1.
\]
此时 \(\|P_T\|_2<1\)，故 S_T 可逆；这是当前二维有限线性任务的性质。若所有 δ_t=0，则 S_T=0，不应声称 drive 可从终端目标学到信息。

## 2. 真实参数梯度与局部 VJP

令终端 adjoint 为 a_T=z_T−y。反向递推为
\[
a_{t-1}=B_t^\top a_t,\qquad
g(v)=\sum_{t=1}^{T}\delta_t B_t^\top a_t.
\]
每个时间步的 drive VJP 已有局部核；完整共享参数更新还需要累加全部时间步，不能只使用最后一步的局部项。

整数核对平滑模型在量化状态处作近似。整数舍入映射本身没有这里使用的普通导数。应单列前向量化、终端 adjoint 量化、反向递推量化和共享梯度累加。

## 3. 可用的保守误差递推

假设参数和时间为合同中精确的二进制有理数；每个二维前向输出使用最近舍入，Q24=2²⁴，每个二维 adjoint/VJP 输出使用最近舍入，Q16=2¹⁶。既有 forward 的 drive 输入为 i16 Q12，Q12=2¹²。每次二维舍入的二范数误差不超过 1/Q，采用此略松的有理上界可避免平方根向下舍入。

令 E^z_0=0，则
\[
E^z_t\le r_t E^z_{t-1}+1/Q24.
\]
若 y 在合同中精确表示，终端量化 adjoint 的误差可界为
\[
E^a_T\le E^z_T+1/Q16.
\]
对反向各步，
\[
E^a_{t-1}\le r_t E^a_t+1/Q16,\qquad
E^{g_t}\le \delta_t r_t E^a_t+(\delta_t+1)/Q16.
\]
若共享梯度以足够宽的整数精确累加，且无饱和、溢出或截断，则
\[
\|\widehat g-g\|_2\le\epsilon_g:=\sum_t E^{g_t}.
\]
如果实现额外量化、截断或改变 rounding rule，应加入对应误差；上述界不能直接覆盖该变体。既有 drive VJP 先舍入 β=Bᵀa，再舍入 δβ，因此上式已包含两次舍入；δ=0 时实际 drive 项精确为零，可取该步误差为零。

实际复用的 forward 接受 Q12 drive，不能把参数当作 Q24 无损更新。若 U=Q12·v，η=1/2，则新 kernel 应计算
\[
U^+=\operatorname{round}_{\mathrm{ties}+\infty}
\left(U-\frac{\sum_t\widehat g_{t,Q16}}{32}\right).
\]
参数向量舍入误差 q 的二范数不超过 1/Q12。实际更新为
\[
v^+=v-\eta(g+e_g)+q=v-\eta(g+e_{\rm eff}),\qquad
\|e_{\rm eff}\|_2\le\epsilon_{\rm eff}:=\epsilon_g+2/Q12.
\]
全部输入、累加器和候选必须在已检查的范围内。域外候选明确返回不可执行结果；此处不分析静默裁剪后的轨迹。

## 4. 条件下降与实际观察量

对实际 Q12 更新 v⁺=v−η(g+e_eff)，若 η≤1/L、无投影/裁剪，且 ‖e_eff‖₂≤ε_eff，
\[
F(v^+)\le F(v)-\frac{\eta}{2}\|g\|_2^2
+\frac{\eta}{2}\epsilon_{\rm eff}^2.
\]
因此当 \(\|g\|_2>\epsilon_{\rm eff}\) 时可保证该平滑训练目标下降。接近量化极限时，界可能不再支持严格下降；应保留该状态。

还需要区分实际 native forward 的平方损失 \(\widehat F\) 和平滑目标 F。若前向状态误差为 E，
\[
|\widehat F-F|
\le \|S_Tv-y\|_2 E+\tfrac12E^2.
\]
通过比较更新前后的损失区间，可以说明实测有限精度损失下降是否被上述误差界支持。

以上只论证固定、有限、二维线性时间核上的共享 drive 学习。真实任务泛化、学习 λ/ω、非线性或状态依赖 drive、在线 eligibility、完整优化器恢复与 RSI，需要各自的实现和证据。
