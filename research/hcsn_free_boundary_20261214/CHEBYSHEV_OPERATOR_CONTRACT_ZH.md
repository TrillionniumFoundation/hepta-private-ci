# 一维 Chebyshev 系数场的结构合同与验收准则

本文件先规定验收条件；只有系数表、解释该表的源码、参数映射和有效域全部冻结并记录 SHA 后，才能出具数值证书。以下严格区分三个对象：保存系数定义的精确实数近似算子、真实金融算子、有限精度执行。第一项的结构证明不自动证明后两项。

## 1. 表和坐标的身份

设流动性参数为 \(\ell\)，其余七个物理参数固定为已记录的 binary64 CENTER。令
\[
t=(\ell-\mu)/H,\qquad u=x/L,\qquad H>0,\ L>0.
\]
每个系数场是 \(\sum_{j=0}^{6}c_jT_j(t)\)。当前设计为 7 个 Gauss–Chebyshev 节点、64 个输出列：第 0 列直接保存 \(b=\log(B/B_0)\) 的近似，第 1 列为 \(\rho=s/M_\infty\)，第 2–32 列为 \(P\) 的 31 个 \(u\) 幂系数，第 33–63 列为 \(Q\) 的 31 个系数。最终证书必须核对实际表，不能只引用这项设计。

所有存储的 binary64 数均用 `Fraction.from_float` 恢复为精确有理数。必须按实际保存的 \(\mu,H,L\) 与接收域端点计算 \(t,u\) 的精确范围。即使理论上用对称节点，也不能默认舍入后的端点恰好为 \(\pm1\)。若实际 \(|t|>1\)，下面的 Chebyshev 粗界不能直接使用；应在真实区间转为 Bernstein 形式，不能通过静默裁剪改变函数。

## 2. 联合 C1 接触由构造保证

规定近似通道为
\[
\widehat A(\ell,x)=\begin{cases}x^2P(\ell,x/L),&x>0,\\0,&x\le0,\end{cases}
\]
\[
\widehat R(\ell,x)=\begin{cases}
1-\rho(\ell)-\rho(\ell)x+x^2Q(\ell,x/L),&x>0,\\
1-\rho(\ell)e^x,&x\le0.
\end{cases}
\]
在 \(x=0\)，两侧都满足
\[
A=A_x=A_\ell=0,\qquad R=1-\rho,\quad R_x=-\rho,\quad R_\ell=-\rho_\ell.
\]
因此平滑的 \(P,Q,\rho\) 给出关于 \((\ell,x)\) 的联合 C1 函数。实现必须真正共用同一个 \(\rho\) 表达式；分别拟合或舍入正负侧的常数、一次项不构成代数恒等式。若正侧按 \(u\) 展开，其一次项必须是 \(-L\rho u\)，不能误写为 \(-\rho u\)。这通常不是 C2：例如 \(A_{xx}(0+)=2P(\ell,0)\)，而左侧为 0。

## 3. 风险比例和边界单调性的充分证书

当实际 \(t\) 区间包含于 \([-1,1]\)，令 \(\rho(t)=\sum_{j=0}^6r_jT_j(t)\)，则
\[
r_0-\sum_{j=1}^6|r_j|\le\rho\le r_0+\sum_{j=1}^6|r_j|.
\]
两个严格界落在 \((0,1)\) 内即证明 \(0<\rho<1\)。它同时保证所有 \(x\le0\) 上 \(0<\widehat R<1\)，但不保证正侧风险范围。

对直接插值的 \(b(t)=\sum_{j=0}^6b_jT_j(t)\)，由 \(T_j'=jU_{j-1}\) 和 \(|U_{j-1}(t)|\le j\)，有
\[
b_\ell\ge\frac{b_1-\sum_{j=2}^6j^2|b_j|}{H}.
\]
右侧为严格正数即是完整参数区间的单调性证书。如果实际解释器改为先插值 \(B\) 再取对数，则必须另证 \(B>0,B_\ell>0\)，再用 \(b_\ell=B_\ell/B\)，不可沿用上式的列含义。

粗界不够强只表示该充分判据无法决定。可以把精确有理多项式在真实区间转为 Bernstein 基，用系数凸包界及有理 de Casteljau 细分继续证明；不能把判据失败写成函数反例。

## 4. Call 通道非负的充分证书

设 \(P(t,u)=\sum_{j=0}^6\sum_{k=0}^{30}p_{jk}T_j(t)u^k\)，其中 \(|t|\le1,0\le u\le1\)。一个可直接用有理数核验的下界为
\[
P\ge p_{00}+\sum_{k=1}^{30}\min(p_{0k},0)
       -\sum_{j=1}^6\sum_{k=0}^{30}|p_{jk}|.
\]
若该下界为正，则正侧 \(\widehat A>0\)，边界和负侧 \(\widehat A=0\)。分离 \(x^2\) 避免直接对有二重零点的 \(A\) 请求严格正下界。必要时可用二维 Bernstein 系数凸包与矩形细分证明 \(P\ge0\)。

也可先将平均行 \(p_0(u)=\sum_{k=0}^{30}p_{0k}u^k\) 转为 30 次 Bernstein 基，其系数为 \(\beta_i=\sum_{k=0}^i p_{0k}\binom{i}{k}/\binom{30}{k}\)。于是 \(P\ge\min_i\beta_i-\sum_{j\ge1,k\ge0}|p_{jk}|\)，上界类似。这保留平均行在整个 \(u\) 区间内的抵消，而其余 Chebyshev 行仍用绝对值界；全过程只需有理算术。

这项性质可保证 \(K(A)=1+cA/(1+A)\) 在 \(c\ge0\) 时具有 \(1\le K\le1+c\)、\(|dK/dA|\le c\)，因此相关分母不为零；它本身不是网络稳定性定理。

## 5. 从算子误差到流场误差：条件命题

设另有独立证明的统一误差 \(|\widehat b-b|\le\epsilon_b\)、\(|\widehat A-A|\le\epsilon_A\)、\(|\widehat R-R|\le\epsilon_R\)，后两项比较相同 \((\ell,x)\)。再设真实通道在包含所比较状态的管域中有状态 Lipschitz 常数 \(L_A,L_R\)。统一误差域必须同时包含 \(x=a-b\) 与 \(\widehat x=a-\widehat b\)，并为边缘偏移保留缓冲；只有真 \(x\) 留在原盒内并不充分。采样最大误差不能代替这些前提。

比较同一绝对状态 \((a,h,z)\)，有 \(x=a-b\)、\(\widehat x=a-\widehat b\)，故
\[
|\Delta A|\le\epsilon_A+L_A\epsilon_b,
\qquad |\Delta R|\le\epsilon_R+L_R\epsilon_b.
\]
对 \(F=-K(A)(x-b_{\rm rest})-gR+h+u\)，假定两套 \(A\ge0\)、\(|x-b_{\rm rest}|\le X_{\rm off}\)，则
\[
|\Delta F|\le(1+c)\epsilon_b+cX_{\rm off}(\epsilon_A+L_A\epsilon_b)
+g(\epsilon_R+L_R\epsilon_b)+|\Delta u|.
\]
若消息 \(u_2=wb_1/s_{\rm ref}\)，则 \(|\Delta u_2|\le|w|\epsilon_b/s_{\rm ref}\)。恢复式 \(\dot h=\varepsilon(gR-h)\) 的差至多为 \(\varepsilon g(\epsilon_R+L_R\epsilon_b)\)；\(\dot z=\eta(\chi x-z)\) 的差至多为 \(\eta|\chi|\epsilon_b\)。以上取 \(g,\varepsilon,\eta,s_{\rm ref}>0\)。

若由此得到某一固定范数下的向量场差界 \(\delta\)，真实向量场在两条解之间的连线都位于的管域内具有 Lipschitz 常数 \(L_f\)，且两条解在整个时段留在该域，则
\[
E(T)\le e^{L_fT}E(0)+\delta\frac{e^{L_fT}-1}{L_f};
\]
\(L_f=0\) 时取 \(E(0)+\delta T\)。这是带明确前提的有限时间命题；在未验证误差、管域和常数前，不是当前轨迹证书。长时间下此界可能很宽。

固定同一绝对初态时可取 \(E(0)=0\)；固定同一 \((x,h,z)\) 再编码 \(a=x+b(z)\) 时，两套绝对初态一般相差至多 \(\epsilon_b\)，应计入初值项，而不能混用两种政策。

相对坐标流另含 \(b_z\dot z\)，因此还需导数逼近误差；训练梯度的可靠性也不能从值误差直接推出，需要向量场 Jacobian 的统一误差与相应连续性控制。Chebyshev 节点采样合格不能独立提供这些统一界。

## 6. 冻结后应保存的验收证据

1. 系数表、表解释器和证明源码的 SHA；物理参数、\(\ell,x\) 域和归一化常数的精确身份。
2. 实际 \(t,u\) 区间，以及共用 \(\rho\) 的接触恒等式。
3. \(\rho\)、\(b_\ell\)、\(P\) 的有理数界和每项判据的结论；未决定项如实保留。
4. 明确证书证明的是保存系数定义的精确近似算子。真实金融逼近误差、浮点舍入、轨迹、GPU 和速度均需要各自证据。

本合同不改变生产核的 float64 接口，也不扩大其物理参数域。负侧近似的独立研究域不能自动继承生产核或旧周期证书的资格。
