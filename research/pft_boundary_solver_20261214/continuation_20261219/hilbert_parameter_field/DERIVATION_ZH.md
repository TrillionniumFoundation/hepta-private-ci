# 连续参数场：Hilbert 最小能量逆动作与局部非线性截面

本笔记把参数场明确置于实 Hilbert 空间，给出可核验的条件与证明。线性部分属于标准加权最小范数／广义逆结构，非线性部分使用 Banach 收缩原理；不宣称新的全局 PFT 定理、原权重恢复或分布式训练加速。这里的函数、积分及 owner 都是本地解析例子，不是大模型或云端实验。

## 1. 有限维观测下的 Hilbert 最小能量解

设 \(H\) 为实 Hilbert 空间，\(Q:H\to H\) 有界、自伴，且

\[
0<q_-I\le Q\le q_+I<\infty.
\]

因此 \(Q^{1/2},Q^{-1/2},Q^{-1}\) 均为有界算子，\(\langle u,v\rangle_Q=\langle Qu,v\rangle_H\) 定义与原范数等价的 Hilbert 内积。设 \(J:H\to\mathbb R^m\) 有界、\(m<\infty\)，以 \(J^*\) 表示 Hilbert 伴随，定义

\[
K=JQ^{-1}J^*:\mathbb R^m\to\mathbb R^m.
\]

**命题。** \(\operatorname{Range}K=\operatorname{Range}J\)。硬约束 \(J\delta=r\) 可行当且仅当 \(r\in\operatorname{Range}J\)。可行时

\[
\nu=K^\dagger r,\qquad
\delta_*=Q^{-1}J^*\nu
\]

是 \(\min\{\tfrac12\|\delta\|_Q^2:J\delta=r\}\) 的唯一解。

**证明。** 对任意 \(v\in\mathbb R^m\)，

\[
\langle Kv,v\rangle=\|Q^{-1/2}J^*v\|_H^2.
\]

所以 \(K\) 对称半正定，\(\ker K=\ker J^*\)。有限维性给出

\[
\operatorname{Range}K=(\ker K)^\perp
=(\ker J^*)^\perp
=\overline{\operatorname{Range}J}
=\operatorname{Range}J.
\]

若 \(r\) 属于该空间，\(KK^\dagger r=r\)，故 \(J\delta_*=r\)。所有其他可行解都写为 \(\delta_*+h\)，\(h\in\ker J\)，且

\[
\langle Q\delta_*,h\rangle_H
=\langle J^*\nu,h\rangle_H
=\langle\nu,Jh\rangle=0.
\]

因此

\[
\tfrac12\|\delta_*+h\|_Q^2
=\tfrac12\|\delta_*\|_Q^2+\tfrac12\|h\|_Q^2,
\]

由 coercivity，最后一项只在 \(h=0\) 时为零。唯一性来自所选能量，不来自观测对历史参数的可识别性。乘子可以加上 \(\ker K=\ker J^*\) 中的任意元素而不改变参数解。

若 \(r\notin\operatorname{Range}J\)，同一公式只产生 \(J\delta_*=P_{\operatorname{Range}J}r\)，是投影目标的最小能量解，不能称作原硬约束的解。

### 无限维输出的边界

若把输出改为无限维 Hilbert 空间，\(\operatorname{Range}J\) 不再自动闭合。要直接延用有界广义逆及上述范围等式，应另设 closed range 等条件。例：在 \(\ell^2\) 上取 \(Q=I\)、\((Jx)_n=x_n/n\)，则 \((Kx)_n=x_n/n^2\)。向量 \(r_n=1/n^2\) 属于 \(\operatorname{Range}J\)，但不属于 \(\operatorname{Range}K\)：后者要求乘子恒为 1，不在 \(\ell^2\)。

这不否定可行硬约束的 Hilbert 最小能量投影本身：有界 \(J\) 的非空仿射纤维仍闭合，coercive 能量仍有唯一最小点。失去的是自动存在于输出 Hilbert 空间内的上述乘子表示及其稳定有界性。有限 \(m\) 的证明不能越过这一区别。

## 2. L² 参数场与参数域 owner

取 \(H=L^2(\Omega,\mu;\mathbb R)\)，\(q\) 可测且 \(0<q_-\le q(s)\le q_+<\infty\) 几乎处处，\((Qu)(s)=q(s)u(s)\)。给定 \(k_i\in L^2\)，

\[
(Ju)_i=\int_\Omega k_i(s)u(s)\,d\mu(s),\qquad
(J^*\nu)(s)=\sum_i\nu_i k_i(s).
\]

Cauchy–Schwarz 保证 \(J\) 有界。由上一节，

\[
K_{i\ell}=\int_\Omega\frac{k_i(s)k_\ell(s)}{q(s)}\,d\mu(s),
\qquad
\delta_*(s)=\frac1{q(s)}\sum_i\nu_i k_i(s).
\]

有限个可测集合 \(\Omega_j\) 若模零集互不重叠且覆盖 \(\Omega\)，则支持在各域的 \(L^2\) 子空间正交，乘法算子 \(Q\) 保持这些子空间。于是

\[
K=\sum_jK_j,\qquad
(K_j)_{i\ell}=\int_{\Omega_j}\frac{k_i k_\ell}{q},
\qquad \delta_j=1_{\Omega_j}\delta_*.
\]

这是参数坐标／参数域的分块。所有 owner 使用同一观测定义、同一 \(q\)、同一父点和乘子；本地积分／导数误差仍须单列。若一般 \(Q\) 含跨域非局部耦合，就不能未经证明把 \(Q^{-1}\) 替成各域逆的直和。

**数据行分片不同。** 将观测指标分开时，\(K_{ab}=J^{(a)}Q^{-1}(J^{(b)})^*\) 的跨观测块仍存在。最小例 \(Jt=(t,t)\)、\(Q=1\)、\(r=(1,1)\)：正确全 1 Gram 给 \(\delta=1\)；丢掉交叉项得到单位阵，会给 \(\delta=2\)、残差 \(\sqrt2\)。

## 3. H→Rᵐ 的局部非线性右逆

固定父点 \(\theta_0\)，使用白化坐标 \(u=Q^{1/2}(\theta-\theta_0)\)，定义

\[
G(u)=F(\theta_0+Q^{-1/2}u)-F(\theta_0),\quad G(0)=0.
\]

假设 \(G:H\to\mathbb R^m\) 在包含闭球 \(B_R\) 的邻域 Fréchet 可微，且 \(DG\) 在球内为 \(L\)-Lipschitz。给定有界、满射的 \(\widehat A:H\to\mathbb R^m\)，设

\[
\sigma=\sqrt{\lambda_{\min}(\widehat A\widehat A^*)}>0,
\quad\|DG(0)-\widehat A\|\le\varepsilon<\sigma,
\quad P=\widehat A^*(\widehat A\widehat A^*)^{-1}.
\]

有 \(\widehat AP=I\)、\(\|P\|=1/\sigma\)。对非零目标增量 \(r\) 定义

\[
e_0=\varepsilon/\sigma,\quad
\rho=\frac{2\|r\|}{1-e_0},\quad
q_c=e_0+\frac{L\rho}{\sigma^2}.
\]

若 \(q_c<1\)、\(\rho/\sigma\le R\)，则

\[
T(z)=r-[G(Pz)-z]
\]

把 \(\overline B_\rho\subset\mathbb R^m\) 映入自身，并以 \(q_c\) 收缩。

**证明。** 对球内 \(z\)，由积分余项

\[
\|G(Pz)-z\|
\le e_0\|z\|+\frac{L}{2\sigma^2}\|z\|^2.
\]

因此边界上的统一估计为

\[
\|T(z)\|\le\|r\|+e_0\rho+\frac{L\rho^2}{2\sigma^2}
=\frac{1+q_c}{2}\rho<\rho.
\]

这里使用了二阶积分余项；仅用 \(\|T(z)\|\le\|r\|+q_c\rho\) 不足以推出同样的自映射结论。另一方面，

\[
DT(z)=(\widehat A-DG(Pz))P,\qquad
\|DT(z)\|\le e_0+\frac{L\|z\|}{\sigma^2}\le q_c.
\]

球凸且完备，故存在唯一固定点 \(z_*\)，令 \(u_*=Pz_*\)，便有 \(G(u_*)=r\)。对任意 \(\|z\|\le\rho\)，

\[
\|Pz-u_*\|_H
\le\frac{\|G(Pz)-r\|}{\sigma(1-q_c)}.
\]

这来自 \((1-q_c)\|z-z_*\|\le\|z-T(z)\|\)。原参数坐标中的同一界控制 \(\|\theta-\theta_*\|_Q\)，普通 \(H\) 范数还需乘 \(q_-^{-1/2}\)。若 \(r=0\)，父点已解目标，零半径情况单独解释即可。

结论只保证选择的有限维截面 \(\operatorname{Range}P\) 内、上述球中的唯一解；不保证所有参数中的唯一解，也不保证真正的非线性最小能量。真实模型应用还需建立 \(L,\varepsilon,\sigma\) 的有效边界，不能由少量实测残差替代。

## 4. 注册解析例：Ω=[0,1]

固定 \(q(s)=1+s\)、\(k_1=1,k_2=s\)、\(r=(0.01,0.02)^\top\)。令 \(\ell=\log2\)，则

\[
K=\begin{bmatrix}\ell&1-\ell\\1-\ell&\ell-\tfrac12\end{bmatrix},
\qquad \det K=\tfrac32\ell-1>0.
\]

所以 \(\nu=K^{-1}r\)、\(\delta_*(s)=(\nu_1+\nu_2s)/(1+s)\)。对任意子区间 \([a,b]\)，令 \(d=\log(1+b)-\log(1+a)\)，其核为

\[
K_{[a,b]}=\begin{bmatrix}
d&(b-a)-d\\
(b-a)-d&\tfrac12(b^2-a^2)-(b-a)+d
\end{bmatrix}.
\]

owner 分界预定为 \(0,0.2,0.65,1\)。零空间函数 \(z(s)=6s^2-6s+1\) 满足 \(Jz=(0,0)\)，\(\|z\|_Q^2=3/10\)。因此对线性边界，\(\delta_*+cz\) 的能量比最小值增加 \(3c^2/20=0.15c^2\)。该零空间扰动并不保证保持后面的非线性约束。

### 非线性观测及解析积分

取 \(\theta_0=0\)，

\[
F_1(\theta)=\int\theta+0.05\int\theta^2,\qquad
F_2(\theta)=\int s\theta+0.025\int s\theta^2.
\]

白化 Hessian 的两个乘法权为 \(0.1/(1+s)\)、\(0.05s/(1+s)\)，各自算子范数为 0.1、0.025。故全局有效的导数 Lipschitz 常数为

\[
L=\sqrt{0.1^2+0.025^2}.
\]

取精确 \(\widehat A=DG(0)=JQ^{-1/2}\)，\(\varepsilon=0\)，于是 \(\widehat A\widehat A^*=K\)。对截面坐标 \(z\)，令 \(\nu=K^{-1}z\)、\(a=\nu_2,b=\nu_1-\nu_2\)，原参数函数为

\[
\theta(z;s)=a+\frac b{1+s},
\]

\[
\int\theta=a+b\ell,\quad \int s\theta=\tfrac a2+b(1-\ell),
\]

\[
\int\theta^2=a^2+2ab\ell+\tfrac12b^2,
\quad \int s\theta^2=\tfrac12a^2+2ab(1-\ell)+b^2(\ell-\tfrac12),
\]

\[
\|\theta\|_Q^2=\tfrac32a^2+2ab+b^2\ell=\nu^\top K\nu.
\]

这些公式给出解析积分路径；独立路径用 Gauss–Legendre 8、16、32、64 节点直接对原函数积分，不重用上述积分公式。

### 不依赖浮点运行的收缩条件检查

由 \(\log2=2\sum_{j\ge0}[(2j+1)3^{2j+1}]^{-1}\)，前三项加正项几何尾界可证 \(0.693<\ell<0.694\)。于是 \(\det K>0.0395\)、\(\operatorname{tr}K<0.888\)，且

\[
\sigma^2=\lambda_{\min}K\ge\det K/\operatorname{tr}K>0.044.
\]

又 \(\rho=2\|r\|<0.045\)、\(L<0.104\)，故 \(q_c<0.107<1\)、\(\rho/\sigma<0.215<1\)。预定 \(R=1\) 具有解析保证。程序从 \(z_0=0\) 开始，至多 50 次 map 更新，以残差≤\(10^{-13}\) 停止，保留所有实际状态。

数值文件里的 posterior bound 是理论表达式的 F64 评价，没有定向舍入包络。最终近似点不是精确固定点，所以中间点到最终近似点的距离只与两端 posterior bound 之和比较；不把终态近似冒充真解。

## 5. 一致 coercivity 不能由逐点正代替

取 \(q(s)=s^2\)、约束 \(\int_0^1u=1\)。权重几乎处处为正；若要求每点正，可单独把 \(q(0)\) 改成 1，不改变任何 L² 算子或积分。令

\[
u_n(s)=n\,1_{(0,1/n)}(s).
\]

则 \(\int u_n=1\)、\(\|u_n\|_2=\sqrt n\)，而

\[
\tfrac12\int_0^1s^2u_n(s)^2\,ds=\frac1{6n}\longrightarrow0.
\]

任何满足约束的 \(u\) 都非零；因 \(q>0\) 几乎处处，其能量严格大于零。因此下确界为 0，却没有最小点。这里 \(Q\) 虽有界、正且无零空间，逆算子并不有界，前述 coercive 定理不可用。有限序列的数值趋势只是这一解析证明的展示。

## 6. 复核范围和文献定位

协议、源码与本笔记在科学计算前冻结；数值记录写入新的 RESULTS.json。核验比较解析核、owner 核之和、函数积分、零空间能量及非线性迭代，并保存全部有限状态。它不读取模型、训练缓存、校准、test 或 final，不调用远程主机，也不证明物理去中心化效率。

广义逆与 Hilbert 算子的标准理论参见 Ben-Israel、Greville，*Generalized Inverses: Theory and Applications*，第二版，Springer，2003：[出版社原始书目信息](https://link.springer.com/book/10.1007/b97366)。本文所需范围等式、能量分解、局部收缩和反例均在上文完整推导；不把这些标准结构包装成新的全局理论。
