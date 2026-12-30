# 混合 NDU 生成元的矩接口与显式有限步误差界

本补充不修改已冻结的12028 B正文，正文SHA256为 `ed9a1282e341fcaadd7d5957e334fdcf282deccb752673b9dcf5f9188c313822`。它接纳独立同行报告 `ndu_theory/hybrid_jump_ndu_generator_peer_v1/REVIEW_ZH.md` 的两项应用澄清，并展开报告给出的有限步误差界。同行报告14742 B，SHA256 `c336be9111f464c243630beab307127a1f2c80bb19fb42a1932e85980fda6561`。以下仍是条件推导，未执行新的数值函数。

## 1. 有限原子与扩散向量的连接

正文中的 z_k 是有限原子上的标量，满足 Σπ_k z_k=0；它不是直接将向量 σᵀ∇V 的每个坐标取来当作原子。设有限噪声 ξ_k∈R^d 满足

\[
\sum_k\pi_k\xi_k=0,\qquad
\sum_k\pi_k\xi_k\xi_k^\top=I_d.
\]

令 \(b_\sigma=\sigma^\top\nabla V\)，并定义 \(z_k=b_\sigma\cdot\xi_k\)。则 Σπz=0，κ=Σπz²=||b_σ||²。对真实状态漂移 b_a，主体步 s+h b_a+√h σ_a ξ_k 的二阶测试函数展开给

\[
a_k=V_t+b_a\cdot\nabla V+
\tfrac12\xi_k^\top\sigma_a^\top D^2V\sigma_a\xi_k,
\quad
\bar a=V_t+b_a\cdot\nabla V+
\tfrac12\operatorname{tr}(\sigma_a\sigma_a^\top D^2V).
\]

接口应分别命名状态漂移 b_a 与扩散投影 b_σ。jump目的差仍是 \(r_j=V(t,\Gamma_j(s))-V(t,s)\)，一般为O(1)，不能用局部梯度代替。

原子坐标的微分是 \(d_zF=\sum_k\pi_k\eta_k^*dz_k\)。因此原坐标的欧氏梯度代表为 \(-\tau\pi_kz_k\)，加权L²(π)梯度为 \(-\tau z_k\)。在新欧氏坐标 Z_k=√π_k z_k 中才有 \(\nabla_ZF=-\tau Z\)。这些形式在中心化切空间上表达同一个微分；实现必须明确所用坐标和等式约束，不能丢掉概率权重。

## 2. 精确散度修正的统一上界

沿用正文，m=Σμ，Λ=Σλ，\(E_\eta=\sum\pi\eta^2\)，\(J_\mu=\sum(\mu-\lambda)^2/\lambda\)，N=E_η+J_μ。有限概率的精确变换是

\[
D_h=\frac{d(q\Vert p^h)}h
=\frac{E_\eta+h(\Lambda-m)^2}{1-h\Lambda}+J_\mu.
\]

Cauchy–Schwarz给 \((\Lambda-m)^2\le\Lambda J_\mu\)，故

\[
0\le D_h-N
=\frac{h[\Lambda E_\eta+(\Lambda-m)^2]}{1-h\Lambda}
\le\frac{h\Lambda N}{1-h\Lambda}
\le2h\Lambda\beta^2
\quad(h\Lambda\le1/2).
\tag{A1}
\]

没有jump时Λ=0，差值精确为零，不需要除以Λ。

同时 \(0\le m\le B_\mu:=\Lambda+\beta\sqrt\Lambda\)，且 \(|\eta_k|\le\beta/\sqrt{\pi_{\min}}\)。因此

\[
1-hB_\mu-\sqrt h\,\beta/\sqrt{\pi_{\min}}>0
\tag{A2}
\]

是固定紧域内所有bulk概率严格为正的充分条件。它是给定参数下可核的“小h”条件，不是任意步长的全支持断言。

## 3. 值的一步误差夹逼

令主体余项满足 \(|\rho_k^h|\le h\epsilon_b(h)\)，jump余项满足 \(|\rho_j^h|\le\epsilon_j(h)\)。记

\[
E_h=hB_\mu|\bar a|+
\sqrt h\,\beta\|a-\bar a\|_{L^2(\pi)}+
\epsilon_b(h)+B_\mu\epsilon_j(h).
\]

归一化线性目标相对于 \(\bar a+\sum\pi\eta z+\sum\mu r\) 的误差绝对值≤E_h。下界由 D_h≥N 和真实可行域包含于固定N球直接给出。

β>0时，极限唯一最优点具有 \(\tau^*=\sqrt{\beta^2-N^*}>0\)。若(A2)以及 \(2h\Lambda\beta^2\le(\tau^*)^2/2\) 成立，该点对有限问题可行。将它代入有限目标，并用

\[
0\le\tau^*-\sqrt{(\tau^*)^2-\Delta}
=\frac\Delta{\tau^*+\sqrt{(\tau^*)^2-\Delta}}
\le\frac\Delta{\tau^*},
\]

得到

\[
-E_h\le
\frac{G_h^+-V}{h}-\bar a-\mathcal F_\beta
\le E_h+\frac{2h\Lambda\beta^2}{\tau^*}.
\tag{A3}
\]

β=0直接用名义概率计算，不能把τ*=0代入(A3)。若ε_b和ε_j均为O(√h)，未归一化局部误差为O(h^(3/2))。常数依赖固定模型参数和τ*；将动作取sup移到极限外，或者对λ、β求导后取极限，都需要额外的统一条件。

## 4. 零最优强度与后续全局问题

严格概率约束允许μ_j*=0，即相对强度倾斜 μ_j*/λ_j−1=−1。当前有限定理与局部一致性不能直接提供要求倾斜严格大于−1的跳跃BSDE比较条件。本项目须选择允许该边界的完整全局框架，或提出独立且真实的严格正约束后重新推导风险步；不能在实现中加epsilon却继续使用原定理。

同样，确定性Reset及每步token选择不自动成为稀有Poisson事件。它们仍应按实际动作、费用、fuel和时间结构进入离散或冲击控制。当前新增有限实验将分别保留有限步支持与极限强度支持，以允许“每个有限h全支持而极限μ为零”的真实边界情形。
