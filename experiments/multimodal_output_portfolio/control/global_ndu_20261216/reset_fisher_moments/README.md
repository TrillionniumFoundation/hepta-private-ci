# 半无界状态下的 reset Fisher 与有限轨迹矩界

本补遗将旧 Fisher 接口的紧状态域推广到 voltage 负方向无界的情形：保持原始瞬时 reset law，允许初始状态在负方向无界，得到状态依赖的四次 Fisher 包络，以及有限轨迹上的显式矩界。全局常数仍需要非退化物理参数、每个 active 区间的合法 gap、完整神经 Jacobian 和 payoff 偏导的矩条件。

## 1. 原证明与本次新增结果

固定来源为 commit `0258ddd19087b9b55c33b6df80abd253eb3ccf2c` 下的 [COMPACT_FISHER_ENVELOPE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0258ddd19087b9b55c33b6df80abd253eb3ccf2c/experiments/multimodal_output_portfolio/control/neural/gap_law_fisher/COMPACT_FISHER_ENVELOPE_ZH.md)，Git blob `80374c311746618651f51b800f58ff17ec0b8046`。原 law 为 `reset_gap_law.py`，blob `1025ab7e0a86d3debfec16744fbcaca5a9070d0f`。Fisher 始终使用共同观测坐标 \(N,U=b-V\)，五个物理坐标顺序为 \(v,\mu,\sigma,b,t\)。

旧证明已经给出真实路径上的四个二次 score 包络，并直接控制五个坐标二阶矩之和。其数值 \(136216256131/777924\) 已经是 trace 上界，不再乘维数 5。本次新增的是逐状态使用该包络、沿未截断 reset 轨迹控制状态矩，以及将所得加权 Fisher 界接到已有 \(K_2\) 定理。Brownian 反射原理、Minkowski 不等式与 score 鞅差正交均为已有数学工具。

## 2. 逐状态四次 Fisher 包络

假设每个 active 区间内部冻结物理参数，并有固定常数

\[
|\mu|\le M_*,\quad 0<s_*\le\sigma\le S_*,\quad
0<\ell\le t\le T,\quad 0<b_*\le b\le b^*,\quad b-v\ge\delta>0.
\tag{1}
\]

这里对 \(v\) 没有下界；它的上界由 \(v\le b^*-\delta\) 给出。取任意 \(A\ge S_*\sqrt T\)、\(q_*=s_*^2\ell\)。固定当前 \(v\) 后，在旧证明中代入

\[
V_*=r:=|v|,\quad D(r)=r+M_*T,\quad Y=D(r)+AB,
\qquad B=\sup_{0\le u\le1}|W_u|.
\]

旧证明使用 \(V_*\) 的地方只有 \(|v|\le V_*\) 及以上非负系数运算；所有分母下界来自式 (1)，与 voltage 的负尾无关。故对每个合法 \(v\)，其原 score 包络仍逐路径成立。记原表的四行多项式为

\[
P_i(B;r)=\alpha_i(r)+\beta_i(r)B+\gamma_iB^2,
\qquad i\in\{v,\sigma,b,t\}.
\]

\(\alpha_i\) 对 \(r\) 至多二次、\(\beta_i\) 至多一次、\(\gamma_i\) 常数，且系数均非负。继续使用旧 Brownian 矩上界

\[
(m_0,m_1,m_2,m_3,m_4)=(1,8/5,2,16/5,6),
\]

定义

\[
\mathcal B(r)=\frac{T}{s_*^2}+
\sum_i\sum_{a,b=0}^2 p_{i,a}(r)p_{i,b}(r)m_{a+b}
=\sum_{j=0}^4 c_jr^j,\qquad c_j\ge0,
\tag{2}
\]

其中 \(p_{i,0}=\alpha_i,p_{i,1}=\beta_i,p_{i,2}=\gamma_i\)。精确 drift 项为 \(I_{\mu\mu}=t/\sigma^2\)。于是

\[
\boxed{\operatorname{tr}I(v,\mu,\sigma,b,t)
=\mathbb E\|S\|^2\le\mathcal B(|v|).}
\tag{3}
\]

最高次系数为

\[
c_4=\frac{256}{q_*^2s_*^2}
+\frac{16}{b_*^2q_*^2}+\frac{64}{q_*^2\ell^2}>0.
\]

式 (3) 是整个半无界参数域上的逐点界；它不宣称存在与所有负 \(v\) 无关的常数上界，也不改变固定 terminal-voltage 坐标下 barrier score 的奇异性。

## 3. 原始 reset law 的状态四阶矩

在第 \(k\) 步开始时，状态和控制对已有历史 \(\mathcal F_k\) 可测。条件于该历史，使用新的标准 Brownian 区间，原 law 为

\[
X_s=v_k+\mu_ks+\sigma_kW_s,\quad
M_t=\sup_{s\le t}X_s,\quad
N_k=\max(0,\lfloor M_t/b_k\rfloor),\quad
v_{k+1}=X_{t_k}-b_kN_k.
\tag{4}
\]

记 \(x^+=\max(x,0),x^-=\max(-x,0)\)。Brownian scaling 后令该区间的 \(B_k=\sup_{0\le u\le1}|W^{(k)}_u|\)。逐路径有

\[
b_kN_k\le M_{t_k}^+\le v_k^++M_*T+AB_k,
\qquad X_{t_k}\ge v_k-M_*T-AB_k.
\]

相减即得

\[
v_{k+1}\ge-v_k^--2M_*T-2AB_k,
\qquad v_{k+1}<b_k\le b^*.
\tag{5}
\]

后一不等式来自 running maximum 与整数 floor；当最大值为负时 \(N_k=0\)，仍然成立。因此

\[
v_k^-\le v_0^-+2kM_*T+2A\sum_{j<k}B_j.
\tag{6}
\]

反射原理给每侧 Brownian 最大值与 \(|Z|\) 相同的边际分布，\(Z\sim N(0,1)\)。两侧最大值无需独立，仍有

\[
\mathbb E B^4\le2\mathbb E|Z|^4=6.
\]

这是反射原理的界；没有把 Doob 的 \(L^4\) 常数当成 6。假设 \(v_0^+\le b^*\) 几乎处处且 \(v_0^-\in L^4\)。由 Minkowski 不等式及 \(6^{1/4}\le8/5\)，

\[
\boxed{\|v_k\|_{L^4}\le C_k
:=b^*+\|v_0^-\|_{L^4}
+2k\left(M_*T+\frac85A\right).}
\tag{7}
\]

该推导允许根据过去历史选择下一步控制。区间内连续改变 drift、sigma 或 barrier 的另一种模型需要另行建立其 law 与 score。若 STOP 后保持状态不变，式 (6)–(7) 继续成立；可在未使用的区间补入与输出无关的 Brownian 变量作统一比较。这个矩结论本身不解决 STOP 选择器的微分问题。

利用 \(\mathbb E|v_k|^j\le\|v_k\|_4^j\)（\(0\le j\le4\)）及式 (2) 的非负系数，得到

\[
\boxed{\mathbb E[a_k\operatorname{tr}I_k]\le\mathcal B(C_k).}
\tag{8}
\]

这里 active 指示为 \(a_k\)，停止后的信息贡献约定为零。这一步使用各阶矩比较，不能把 Jensen 不等式的方向倒过来。

## 4. 完整神经 Jacobian、轨迹 score 与 K₂

设 \(J_k=\partial_\theta(v_k,\mu_k,\sigma_k,b_k,t_k)\) 是固定整个既有共同观测坐标下的完整 Jacobian，包含 recurrent-state 与控制 map 的链式依赖。以 \(a_k\) 表示 active 指示，令 \(\xi_k=a_kJ_k^\mathsf TS_k\)。在共同支持上的合法条件微分与积分交换成立时，transition 项满足

\[
\mathbb E[\xi_k\mid\mathcal F_k]=0.
\]

平方可积的不同步 score 增量正交。因而一般正确的界是

\[
\mathcal I_H^{\rm reset}:=\mathbb E\left\|\sum_{k=0}^{H-1}\xi_k\right\|^2
\le\sum_{k=0}^{H-1}
\mathbb E\left[a_k\|J_k\|_{\rm op}^2\mathcal B(|v_k|)\right].
\tag{9}
\]

历史相关的 Jacobian 与状态不可擅自拆成两个期望。若完整 \(\|J_k\|_{\rm op}\le L_J\) 几乎处处，则

\[
\boxed{\mathcal I_H^{\rm reset}\le L_J^2\sum_{k=0}^{H-1}\mathcal B(C_k)
=O(H^5).}
\tag{10}
\]

所有参数常数以及完整 Jacobian 上界 \(L_J\) 均须统一于 \(H\)。若只能证明每个有限 \(H\) 上有 \(L_{J,H}\)，结论是 \(L_{J,H}^2\) 乘以该 \(H\) 的多项式界；不能隐藏 recurrent Jacobian 自身的指数增长。这里消除的是 naive 指数递推，不证明实际网络的完整 Jacobian 已有统一上界。随机 action 或 STOP 的额外 score 需要它自己的二阶矩控制；共享输出头只使用一次真实 joint-law score。

**多项式 Jacobian 增长。** 一个不要求 Jacobian 一致有界的充分条件是，完整历史 Jacobian 满足 \(\|J_k\|_{\rm op}^2\le L^2(1+|v_k|^{2q})\)，其中整数 \(q\ge1\) 和 \(L\) 统一于 \(k,H\)。若 \(v_0^-\in L^p\)、\(p=4+2q\)，同一反射原理与 Minkowski 证明给出

\[
\|v_k\|_p\le C_{k,p}:=b^*+\|v_0^-\|_p+2k(M_*T+A\kappa_p),
\qquad \kappa_p=(2\mathbb E|Z_0|^p)^{1/p},\quad Z_0\sim N(0,1).
\]

从而

\[
\mathcal I_H^{\rm reset}\le L^2\sum_{k<H}(1+C_{k,p}^{2q})\mathcal B(C_{k,p})
=O(H^{5+2q}).
\tag{10a}
\]

这来自非负系数展开中每一项的阶数不超过 \(p\)，没有假设 \(J_k\) 与状态独立。对于偶数 \(p\)，\(\mathbb E B^p\le2(p-1)!!\)；oracle 另外核对 \(p=6,8\) 时可用 \(\kappa_p\le2\)。局部单层 Jacobian 的增长控制不自动等于完整 recurrent Jacobian 的同一控制；若常数为 \(L_H\)，式 (10a) 必须保留它。

对于固定 \(\eta>0\) 和整体 reward 域 \([L,U]\)，沿用 controlled CE 变换 \(Z\in[-r,r]\)，其中 \(r=\tanh(\eta(U-L)/2)<1\)。令 \(P_{2,H}=\|\partial_\theta R\|_{L^2}\)，偏导固定同一完整 gap/count 观测，包含 \(V=b-U\) 的直接 payoff 导数。假设完整 joint law 有有效的 \(L^2\) score \(S_H^{\rm joint}\)，相关微分与积分交换成立，并记 \(\mathcal I_H^{\rm joint}=\mathbb E\|S_H^{\rm joint}\|^2\)。式 (9)–(10a) 只控制其 reset 部分；若存在随机 policy，需要加入该部分。下式写没有额外硬切换边界项的情形，baseline 为零的正确 law/path 估计量是

\[
G=\partial_\theta Z+ZS_H^{\rm joint},
\]

有

\[
K_{2,H}\le\eta(1+r)P_{2,H}+r\sqrt{\mathcal I_H^{\rm joint}}.
\tag{11}
\]

因此式 (9)–(10a) 在补齐联合 score 的其余项后可进入既有有限二阶矩方差定理；\(P_{2,H}\) 的增长也独立保留，不能据 reset 项就声称整个训练梯度按同一阶增长。额外切换边界项需另做正确表示与矩分析，不能默认它是普通 score。所需 \(M\) 个样本仍是给定外层分支下独立的完整轨迹副本。一个轨迹的不同时间步、四个模态以及共享 latent 的多头不能充当这些 IID 副本。更深的递归 NDU 仍须满足相应的条件分支与上游 cotangent 合同。

## 5. Active gap 与硬 STOP 的明确边界

**下一步 gap 不会自动合法。** 例如旧参数满足 \(v_0=0,b=1,\mu=0,\sigma=4/5,t=81/100\)。原 law 的 \(N=0\) 分支在 \(v_1=18/25\) 附近有正密度；此时即使新 barrier 取最大值 1，也只有 gap \(7/25<1/2\)。因而在 \(b\le1\)、所需 gap 为 \(1/2\) 的配置中，这些历史不能继续使用同一个 active-domain Fisher 界。控制器必须按既定模型选择合法 action 或 STOP；不能丢弃这些路径后仍称原 law。

**状态矩与参数微分是不同合同。** 吸收 STOP 保持上述状态界，但参数相关的硬切换可能产生边界项。仅凭样本导数几乎处处存在不能证明梯度正确，例如 \(R_\theta(X)=1_{X<\theta}\)、\(X\sim U[0,1]\) 的样本偏导几乎处处为零，期望导数却为 1。合法模式概率、边界项或适用的包络论证需要对实际控制器建立。

同样，bounded reward 不保证其完整偏导在 \(L^2\)；神经参数的经验梯度最大值不替代式 (9) 的加权矩证明。此处保持真实 Brownian 负尾，没有 clipping、删尾、拒绝采样或重归一化。

## 6. 精确代数验证范围

`derive_reset_fisher_moments.py` 使用标准库 `Fraction`，固定原参数盒的其余常数，但移除 voltage 下界。它构造四次多项式，回代 \(|v|=3/10\) 精确重现旧四个坐标界及 trace；对预声明的 7 个半径与独立标量公式逐项比较；检查 1,200 条有理分段线性路径代表的式 (5)；核对 8 个预声明时域的四次幂和闭式与 \(H^5\) 上界；并保存下一步 gap 不自动合法的精确 witness。

路径代表用于验证确定性代数。它们不是 Brownian 抽样，也不估计事件概率。该脚本不调用密度、score、quadrature、encoder、decoder 或 optimizer。概率不等式的依据是上述证明。

对数值时域实例固定初始状态 \(v_0=-3/10\)，故 \(\|v_0^-\|_p=3/10\) 同时对 \(p=4,6,8\) 成立；高阶实例不从一个孤立的四阶矩条件推断六阶或八阶矩。取 \(b^*=1,M_*=1,T=9/10,A=4/5\)，式 (7) 给出 \(C_k=13/10+(109/25)k\)。脚本保存 \(\mathcal B\) 的所有精确有理系数、\(\mathcal B(C_k)\) 的展开、各时域的求和及最高 \(H^5\) 系数，也核对 \(q=1,2\) 的式 (10a) 上界。显示的小数不参与任何验收。

本次具体闭合了原紧域论证的负 voltage 支持缺口；active gap、联合 law 的微分、完整 Jacobian/payoff 矩、实际数值执行误差和多模态语义质量仍各有明确接口。


## 7. 本次实际执行与精确结果

最终源码在运行前冻结为 Git blob `c6ca360c03093bcc4bb1a61ff7ed2e99b740537f`，11,313 字节，SHA256 为 `745331146aa40be333d78ece212ffe2dd71e9f79930bc3979984a842d9827286`。独立静审先检查了概率论推导、四次系数和确定性 oracle，并补齐高阶时域实例的初始矩条件，然后执行了一次。

实际环境为 Python 3.12.16，标准库、单 CPU affinity、256 MiB 地址空间限制、9 秒 CPU 上限及 10 秒外部超时。6 组全部通过；oracle 约 0.0412 秒，含启动的外层约 0.0864 秒，child peak RSS 为 12,544 KiB。工作盘空间不足时使用独立 `/tmp` 目录保留完整原件；没有删除其他任务文件，没有重跑已完成实验。

指定其余物理常数下得到

\[
\begin{aligned}
\mathcal B(r)={}&\frac{34502517653}{388962}
+\frac{14042477000}{64827}r
+\frac{40724837500}{194481}r^2\\
&+\frac{53093375000}{583443}r^3
+\frac{23889062500}{1750329}r^4.
\end{aligned}
\]

精确回代 \(r=3/10\) 为旧值 \(136216256131/777924\)。在本数值时域实例中，\(\sum_{k<H}\mathcal B(C_k)\) 的最高次 \(H^5\) 系数为 \(8632668494116/8751645\)。这些是保守概率论上界，并非真实网络经验 Fisher 或实际所需样本数。

完整 `verification.json` 为 30,947 字节，SHA256 `1db66aeb52731f8ad3c464ed4ea99bcf2b1763cb38439a2af3dd57bd45b8ae90`；`engineering_run_receipt.json` 保存完整命令、资源约束、源码与输出身份、退出码和原始 stdout/stderr 的哈希。新随机样本、law/score 调用、模型 forward、训练更新均为零。
