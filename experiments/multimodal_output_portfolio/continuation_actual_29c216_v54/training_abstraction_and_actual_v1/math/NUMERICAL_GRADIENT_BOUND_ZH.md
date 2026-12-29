# 有限重置层 NDU 训练的伴随数值误差界

## 1. 与训练定理的接口

本文沿用 `THEORY_ZH.md` 的有限状态、固定策略、固定效用和固定 reset 目的地条件。它把该文步长定理中的梯度误差量转化为可由值区间、矩阵区间和线性残差组成的上界。本文是数学推导；没有把尚未执行的训练记为实际结果。

记每层的精确方程为

\[
M_kW_k=B_k+R_kW_{k-1},\qquad M_k=I-A_k.
\]

其中 \(A_k\ge0\)，flow 行和不超过 \(\gamma<1\)；Stop/reset 行的 \(A_k\) 全为零。\(R_k\) 仅在 reset 行向合法低层目的地放一个 1，其他行全零。特别地，

\[
A_k\mathbf1+R_k\mathbf1\le\mathbf1.
\tag{1}
\]

这里 \(R_k\) 可为长方形；不同 rank 的状态数可以不同。目的地是离散的已核实状态标识，本文不以连续小误差替代目的地一致性。

## 2. Reset 传播不使伴随质量指数膨胀

由非负 Neumann 级数，\(M_k^{-1}\ge0\)，且

\[
\|M_k^{-1}\|_\infty\le\frac1{1-\gamma}.
\]

将 (1) 改写为 \(R_k\mathbf1\le M_k\mathbf1\)，左乘非负的 \(M_k^{-1}\)，得

\[
M_k^{-1}R_k\mathbf1\le\mathbf1,
\qquad
\|M_k^{-1}R_k\|_\infty\le1.
\tag{2}
\]

转置后得到

\[
\|R_k^\top M_k^{-\top}\|_1\le1.
\tag{3}
\]

这是利用 Stop/flow/reset 的真实行结构得到的界；给 reset 人为乘折扣因子没有必要，也不符合原值方程。

当初始分布 \(\nu\ge0\)、\(\|\nu\|_1=1\) 时，精确伴随满足

\[
M_K^\top z_K=\nu,\qquad
M_k^\top z_k=R_{k+1}^\top z_{k+1}.
\]

按 (3) 从上向下传播，驱动向量的 1-范数均不超过 1。因此

\[
z_k\ge0,\qquad
\|z_k\|_1\le\frac1{1-\gamma},\qquad
\sum_{k=0}^{K}\|z_k\|_1\le\frac{K+1}{1-\gamma}.
\tag{4}
\]

该界随有限 rank 数线性增长，而非每经过一次 reset 都再乘 \((1-\gamma)^{-1}\)。

## 3. 已知精确矩阵时的残差界

对任意计算结果 \(\widehat z_k\)，不要求其数值分量严格非负，保存残差

\[
d_K=M_K^\top\widehat z_K-\nu,
\qquad
d_k=M_k^\top\widehat z_k-R_{k+1}^\top\widehat z_{k+1},
\quad r_k=\|d_k\|_1.
\]

则

\[
\boxed{\;
\|\widehat z_k-z_k\|_1
\le \frac{\sum_{j=k}^{K}r_j}{1-\gamma}.
\;}
\tag{5}
\]

**证明。** 令 \(e_k=\widehat z_k-z_k\)，则
\(M_k^\top e_k=R_{k+1}^\top e_{k+1}+d_k\)。对于最高层，先用 \(\|M_K^{-\top}\|_1\le(1-\gamma)^{-1}\)。对于向下传播的质量，用 (3) 得

\[
\|R_k^\top e_k\|_1
\le\|R_{k+1}^\top e_{k+1}\|_1+r_k.
\]

反向归纳得到向 rank \(k\) 输入的误差质量不超过 \(\sum_{j>k}r_j\)，再作用一次 \(M_k^{-\top}\) 即得 (5)。证毕。

## 4. 矩阵、初态也有误差时

实际保存的矩阵为 \(\widehat A_k\)，并已有有效误差界

\[
\|\widehat A_k-A_k\|_\infty\le\delta_{A,k},
\qquad\|\widehat\nu-\nu\|_1\le\delta_\nu.
\]

计算残差使用保存矩阵：

\[
\widehat d_K=(I-\widehat A_K^\top)\widehat z_K-\widehat\nu,
\quad
\widehat d_k=(I-\widehat A_k^\top)\widehat z_k-R_{k+1}^\top\widehat z_{k+1}.
\]

若 \(\overline r_k\) 是 \(\|\widehat d_k\|_1\) 的有效上界，包含残差计算自身的舍入误差，令

\[
\eta_k=\overline r_k+\delta_{A,k}\|\widehat z_k\|_1
+\mathbf1_{\{k=K\}}\delta_\nu.
\tag{6}
\]

精确矩阵下的残差满足 \(\|d_k\|_1\le\eta_k\)，所以 (5) 变为

\[
E_{z,k}=\frac{\sum_{j=k}^{K}\eta_j}{1-\gamma},
\qquad\|\widehat z_k-z_k\|_1\le E_{z,k}.
\tag{7}
\]

这里使用恒等式
\(d_k=\widehat d_k+(\widehat A_k-A_k)^\top\widehat z_k\)，最高层还加 \(\widehat\nu-\nu\)。三角不等式和诱导范数对偶性给 (6)。特别是，单独报告线性求解器的机器残差不足以给出 (7)。

## 5. 从伴随误差得到参数梯度误差

记 \(N=\partial\nu/\partial\theta\)，其行对应初始状态，列对应参数。已有

\[
\|\widehat V_K-V_K\|_\infty\le E_V,
\quad\|V_K\|_\infty\le M_K,
\quad\sum_s\|(\widehat N-N)_{s,:}\|_2\le\delta_N.
\]

令 \(C_{\widehat N}=\sum_s\|\widehat N_{s,:}\|_2\)。初态项误差不超过

\[
E_{\rm init}=C_{\widehat N}E_V+M_K\delta_N.
\tag{8}
\]

对每层设

\[
\max_s\|\widehat B_{k,s,:}-B_{k,s,:}\|_2\le\delta_{B,k},
\qquad C_{B,k}\ge\max_s\|B_{k,s,:}\|_2.
\]

用保存量计算

\[
\widehat g=\widehat N^\top\widehat V_K+
\sum_{k=0}^{K}\widehat B_k^\top\widehat z_k.
\]

若该最后求和与乘法的舍入误差 2-范数不超过 \(\epsilon_{\rm sum}\)，则

\[
\boxed{\;
\|\widehat g-\nabla J_\pi\|_2\le
\epsilon_g:=E_{\rm init}+\epsilon_{\rm sum}
+\sum_{k=0}^{K}
\left(\delta_{B,k}\|\widehat z_k\|_1+C_{B,k}E_{z,k}\right).
\;}
\tag{9}
\]

**证明。** 初态项分解为
\(\widehat N^\top(\widehat V_K-V_K)+(\widehat N-N)^\top V_K\)，按行三角不等式得到 (8)。各 rank 项分解为

\[
\widehat B_k^\top\widehat z_k-B_k^\top z_k
=(\widehat B_k-B_k)^\top\widehat z_k+B_k^\top(\widehat z_k-z_k).
\]

逐行使用 2-范数上界，合并 (7)–(8) 及最后求和误差即得 (9)。证毕。

## 6. 与实际参数步的连接

对实际实施的参数改变量 \(\delta\)，包括投影或表示舍入后的改变量，若整条线段可行且目标梯度具有已核实的 Lipschitz 上界 \(L\)，则

\[
J_\pi(\theta+\delta)-J_\pi(\theta)
\ge \widehat g^\top\delta-\epsilon_g\|\delta\|_2
-\frac L2\|\delta\|_2^2.
\tag{10}
\]

右侧为正即可保证该固定参考目标的固定策略值严格改善。式 (10) 不假设投影后的步仍等于标量乘梯度。若 \(L\)、矩阵区间或参数 Jacobian 误差不能核实，仍可使用主文的独立值区间门 \(L_{\rm new}>U_{\rm old}\)。

要把 (9) 变成程序中的有效数字，必须提供每个量的来源：值固定点区间、完整生成概率与其参数 Jacobian、真实 Stop/flow/reset 行、\(q\) 与 law 梯度的局部区间、最终求和舍入界。可用有理或向外舍入区间覆盖主动集切换；不能把一个浮点支持掩码当成所有参数邻域内支持不变的证明。

均匀 TV **值误差**并不控制参数 Jacobian。比如真 law 为常量 \((1/2,1/2)\)，近似 law 为 \((1/2+\varepsilon\sin(\theta/\varepsilon^2),1/2-\varepsilon\sin(\theta/\varepsilon^2))\)。统一 TV 不超过 \(\varepsilon\)，但零点的参数导数误差为 \(1/\varepsilon\)。因此从已证明的值误差界直接填写 (9) 的 Jacobian 误差会失效。

## 7. 实现必须区分的两个局部导数

continuation 导数为 \(D_vG^+=q^*\)，law 导数为主文的切向梯度 \(g\)。二者不能共用同一支持删除规则。一个固定纸面例子是 \(h=1,\beta=20,v=(-1,0),p=(1/2,1/2)\)：最优 \(q^*=(1,0)\)，但高值分支的 softmax logit 导数为

\[
\frac{1}{2\sqrt{399}}>0.
\]

该分支的 continuation 贡献为零，law 参数贡献却严格非零。后续训练实验需保留这一负控制，并分别保存两种局部导数及跨 rank 的真实下传关系。
