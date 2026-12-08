# 完整政策组合的条件联合校准：从独立原始样本到同时置信证书

状态：数学接口与可执行有限例证。本文没有运行新的神经网络，没有得到真实 Hepta 模型的总体校准证书，也没有改变任何已封存实验。它补齐 `FINITE_POLICY_CALIBRATION_CONVEX_CERTIFICATE.zh-CN.md` 第 6 节所假设的统一系数误差如何取得。证明的范围是独立训练后冻结的有限个完整政策，其根部混合；持续更新生成器参数、在审计数据上增选新政策，以及一般嵌套 NDU，均不自动继承这个结论。

## 1. 先固定总体、完整政策和信息顺序

条件于一份独立训练历史 \(\mathcal F_0\)，固定 \(J\) 个完整政策 \(R_1,\ldots,R_J\)。每个政策可以包含依赖输入的反馈控制、生成器、停止和交付选择；这些规则全部已经冻结。输入 \(X\sim\mu\)，外部目标 \(Y\mid X=x\sim q_x\)。完整执行路径 \(\xi_j\) 最终实际交付 \(Z_j\mid X=x\sim p_{j,x}\)。若收益依赖外部目标，目标是完整评价路径的一部分，但不能通过执行接口泄露给政策。

权重 \(w\in\Delta_J\) 在未来部署输入和未来随机性之前确定，然后只在根部抽一次政策索引。它可以使用下面的独立审计样本选择；这里的“之前”不指选择阶段已经观察到的审计输入 \(X_i\)。完整条件交付律因此为

\[
p_{w,x}=\sum_{j=1}^J w_jp_{j,x}.
\]

允许政策内部根据 \(X\) 改变动作；不允许把同一 \(w\) 的定义偷换为看过 \(X\) 后另外选择 \(w(X)\)。后一种问题须重新指定有限政策目录或函数类和统计复杂度。

给定可测的、对称半正定的固定 kernel \(k_x\)，满足 \(0\le k_x(z,z')\le1\)。被比较的对象应当是实际完整联合交付，例如四个经过 codec 写入、读回的媒体。把四个边缘 kernel 相加通常不能识别跨模态依赖；如果每个 \(k_x\) 在有关分布类上具有可辨识性，零条件距离才意味着 \(p_{w,x}=q_x\) 对 \(\mu\)-几乎处处输入成立。非零平均界不等于所有输入的统一界。

定义平均条件校准误差

\[
h(w)=\mathbb E_X\operatorname{MMD}_{k_X}^2(p_{w,X},q_X)
=w^\top Aw-2b^\top w+c,
\tag{1}
\]

其中

\[
\begin{aligned}
A_{jk}&=\mathbb E_X\mathbb E[k_X(Z_j,Z'_k)\mid X],\\
b_j&=\mathbb E_X\mathbb E[k_X(Z_j,Y)\mid X],\\
c&=\mathbb E_X\mathbb E[k_X(Y,Y')\mid X].
\end{aligned}
\tag{2}
\]

式中的每一对条件样本均独立。对任意实向量 \(v\)，逐输入的 RKHS 均值嵌入给出

\[
v^\top Av=\mathbb E_X\left\|\sum_j v_j\mu_{j,X}\right\|^2\ge0,
\]

所以真实 \(A\) 半正定。这里使用的是标准 kernel 均值距离展开 [1]；后面的完整政策、条件采样、统一组合误差与最优性连接是本研究的推导。

同一总体上还要固定正收益和实际费用：

\[
0<g_-\le G(\xi_j)\le g_+<\infty,
\quad a_\ell\le C_\ell(\xi_j)\le b_\ell.
\tag{3}
\]

令 \(m_j=\mathbb E[1/G(\xi_j)]\)、\(C_{\ell j}=\mathbb E[C_\ell(\xi_j)]\)。此处 \(C_\ell(\xi)\) 是路径费用，\(C\) 是其期望矩阵。收益和费用的界必须由真实执行契约给出；有限样本中“没有超出”不证明总体有界。若采用截断费用，证书只适用于该截断费用。超时、失败、缺失交付须事先具有明确的可观察结果与有界评分，不能从样本中删除失败项再声称原总体证书。

## 2. 一个可以逐条审计的采样契约

抽取 \(n\) 个独立输入簇。第 \(i\) 簇包含 \(X_i\)、每个政策的两次完整独立生成执行 \(\eta_{ij}^{(1)},\eta_{ij}^{(2)}\)，以及两个条件独立目标 \(Y_i^{(1)},Y_i^{(2)}\)。条件于 \(X_i\)，各生成执行与目标相互独立；不同簇也独立。共享同一输入造成的簇内相关性是允许的。

若收益使用外部目标，第 \(r\) 次执行可用第 \(r\) 个目标评价，将完整评价路径记为 \(\xi_{ij}^{(r)}=(\eta_{ij}^{(r)},Y_i^{(r)})\)；若收益不需外部目标，令 \(\xi=\eta\)。不同政策可以共享该评价目标。此时费用、收益和 kernel 系数之间会相关，但下文不要求这些系数相互独立，只要求整个簇在不同 \(i\) 之间独立。独立性要求针对生成执行 \(\eta\)，不是声称附上目标之后的 \(\xi\) 仍独立于自己的评价目标。

记完整交付为 \(Z_{ij}^{(r)}\)。定义每簇统计量

\[
\begin{aligned}
\widehat A_{i,jk}
&=\tfrac12\{k_{X_i}(Z_{ij}^{(1)},Z_{ik}^{(2)})
+k_{X_i}(Z_{ij}^{(2)},Z_{ik}^{(1)})\},\\
\widehat b_{i,j}
&=\tfrac12\{k_{X_i}(Z_{ij}^{(1)},Y_i^{(2)})
+k_{X_i}(Z_{ij}^{(2)},Y_i^{(1)})\},\\
\widehat c_i&=k_{X_i}(Y_i^{(1)},Y_i^{(2)}),\\
\widehat m_{i,j}&=\tfrac12\{1/G(\xi_{ij}^{(1)})+1/G(\xi_{ij}^{(2)})\},\\
\widehat C_{i,\ell j}
&=\tfrac12\{C_\ell(\xi_{ij}^{(1)})+C_\ell(\xi_{ij}^{(2)})\}.
\end{aligned}
\tag{4}
\]

每个总体估计量都是相应簇统计量的 \(n\) 项平均。\(\widehat A_i\) 对称，包括对角线 \(k(Z_{ij}^{(1)},Z_{ij}^{(2)})\)。条件独立性直接证明所有系数无偏。不能把同一粒子和自身的 kernel 值替代这个对角线；不能用共同随机数耦合的两个输出替代所需的乘积律，除非另有正确的校正证明。

上述完全独立契约是一个容易检查的充分条件。一个明确的放宽是：条件于输入，两组完整生成执行 \((\eta_{i1}^{(1)},\ldots,\eta_{iJ}^{(1)})\) 与 \((\eta_{i1}^{(2)},\ldots,\eta_{iJ}^{(2)})\) 独立，两个 target 也彼此独立并独立于这两组生成执行；同一组内部的不同政策可以使用共同随机数。式 (4) 的每个 kernel 配对都跨两组或跨生成/target，因此期望不变。若收益依赖 target，可在生成完成后按前述规则附上对应目标；费用/收益坐标之间不要求独立。任何跨组共流若使被配对的条件输出不独立，均不在此放宽之内。

簇内 \(2J\) 次生成不是 \(2J\) 个独立输入；四个文件也不是四个独立交付。完整路径数是 \(2Jn\)，每簇的 \(O(J^2)\) 次 kernel 比较不增加独立生成样本数。目标若由另一个模型生成，其 \(2n\) 次完整生成和费用必须另行计入。

## 3. 同时覆盖所有组合权重，而不仅是一个固定权重

有 \(L\) 个费用约束。需要同时覆盖的独立坐标数上界为

\[
M=J(J+1)/2+J+1+J+LJ.
\]

这只是 union bound 中的坐标数量；不假设这些坐标在概率意义上独立。预先固定 \(0<\alpha<1\)，令

\[
t_n=\sqrt{\frac{\log(2M/\alpha)}{2n}},\quad
R_m=1/g_- -1/g_+,\quad R_{C,\ell}=b_\ell-a_\ell.
\tag{5}
\]

**定理 1。** 条件于独立训练历史，以至少 \(1-\alpha\) 的概率，同时有

\[
\begin{aligned}
\max_{jk}|\widehat A_{jk}-A_{jk}|&\le t_n,&
\max_j|\widehat b_j-b_j|&\le t_n,&
|\widehat c-c|&\le t_n,\\
\max_j|\widehat m_j-m_j|&\le R_mt_n,&
\max_j|\widehat C_{\ell j}-C_{\ell j}|&\le R_{C,\ell}t_n.
\end{aligned}
\tag{6}
\]

**证明。** 前三类簇统计量都位于 \([0,1]\)；后两类的区间宽度分别是 \(R_m\)、\(R_{C,\ell}\)。对每一坐标应用独立有界变量均值的双侧 Hoeffding 界 [2]，失败概率不超过 \(2e^{-2nt_n^2}=\alpha/M\)，再对最多 \(M\) 个坐标求并集界。区间宽度为零的坐标直接无误差，无须除以零。条件概率结论对独立训练历史积分后同样成立。证毕。

在这个单一事件上，对每个 \(w\in\Delta_J\) 同时成立

\[
|w^\top(\widehat A-A)w|\le t_n\sum_{jk}w_jw_k=t_n,
\quad |(\widehat b-b)^\top w|\le t_n,
\]

因而

\[
|\widehat h(w)-h(w)|\le4t_n,\quad
|\widehat m^\top w-m^\top w|\le R_mt_n,\quad
|(\widehat C_\ell-C_\ell)w|\le R_{C,\ell}t_n.
\tag{7}
\]

\(\widehat h\) 此时尚未保证凸。概率结论已经覆盖整个连续 simplex，因此权重、可行性修复和非负对偶乘子可以在看到这些系数之后选择，毋须再为每个实数权重求 union bound。它不覆盖审计后继续训练 \(\theta\)、挑选一个未预注册的 kernel/bandwidth、增加新端点或变更总体。若要做这些选择，必须使用新的独立审计集、预注册有限并集，或另行证明相应的统一函数类界。

## 4. 无偏并不意味着有限样本矩阵半正定

取离散 delta kernel，两个政策都独立交付公平 Bernoulli。某个单簇实际结果可能为

\[
(Z_{1}^{(1)},Z_{1}^{(2)})=(0,1),\quad
(Z_{2}^{(1)},Z_{2}^{(2)})=(1,0).
\]

这时

\[
\widehat A=\begin{pmatrix}0&1\\1&0\end{pmatrix},
\qquad A=\begin{pmatrix}1/2&1/2\\1/2&1/2\end{pmatrix}.
\]

\(\widehat A\) 的特征值是 \(1,-1\)，在 simplex 的方向 \((1,-1)\) 上也有负曲率。因此直接用它的切平面作凸下界是错误的。无偏 MMD 估计也可以为负，这一有限样本现象与真实距离非负并不矛盾 [1]。

设实际计算得到对称矩阵 \(A^0\)、向量 \(b^0,m^0\)、常数 \(c^0\) 和矩阵 \(C^0\)。它们与数学上的精确样本平均之间有已经认证的逐坐标数值误差界 \(\delta_A,\delta_b,\delta_c,\delta_m,\delta_{C,\ell}\)。选取一个有可核验证据的半正定矩阵 \(\widetilde A\)，记录

\[
\rho_A\ge\max_{jk}|\widetilde A_{jk}-A^0_{jk}|.
\tag{8}
\]

然后使用凸函数

\[
\widetilde h(w)=w^\top\widetilde A w-2(b^0)^\top w+c^0.
\]

由三角不等式，统一误差可以取

\[
\boxed{e_h=4t_n+\delta_A+2\delta_b+\delta_c+\rho_A},\quad
e_m=R_mt_n+\delta_m,\quad
e_{C,\ell}=R_{C,\ell}t_n+\delta_{C,\ell}.
\tag{9}
\]

若实际 kernel 每次评价的绝对误差不超过 \(\delta_k\)，且平均运算精确，则前三个数值项之和可取 \(4\delta_k\)。浮点求和等误差仍须另外覆盖。理论上的 characteristic kernel 不等于有限精度实现已经有 \(\delta_k\) 证书。

例如可用经验证的谱下界 \(\underline\lambda\le\lambda_{\min}(A^0)\)，取 \(\widetilde A=A^0+\max(0,-\underline\lambda)I\)。一个纯精确算术的保守选择是

\[
\eta=\max\{0,\max_j(\sum_{k\ne j}|A^0_{jk}|-A^0_{jj})\},\quad
\widetilde A=A^0+\eta I.
\]

对称对角占优直接保证它半正定，\(\rho_A=\eta\)。但一般半正定矩阵未必对角占优，所以此选择在样本无限时也可能留有不必要的修复。经认证的最小谱位移或 PSD 谱投影可以避免这种特定的不一致性：精确样本下 \(\|\widehat A-A\|_{op}\le Jt_n\)，故必要的负谱修复幅度不超过 \(Jt_n\)，并随 \(n\) 增大趋于零。实际谱求解的认证误差也要计入。

不能将浮点 eigensolver 输出“没有显著负值”直接当作严格 PSD 证明；也不能只修复矩阵、不报告 \(\rho_A\)，然后继续沿用修复前的置信区间。

## 5. 连接到真实可行性、组合最优性和 NDU 的值

考虑已冻结完整政策凸包中的问题

\[
m_*=\min_{w\in\Delta_J}\ m^\top w
\quad\text{s.t.}\quad h(w)\le\varepsilon,\ Cw\le d,
\qquad U_*=1/m_*.
\tag{10}
\]

若算出的 \(\widehat w\) 确实在 simplex，且

\[
\widetilde h(\widehat w)+e_h\le\varepsilon,\qquad
C^0\widehat w+e_C\le d,
\tag{11}
\]

则在同一个概率至少 \(1-\alpha\) 的事件上，它对真实问题可行。这是充分条件；样本不足时收紧后的可行集可以为空，不能静默放宽 \(\varepsilon\) 或删掉失败样本使它通过。

对任意非负 \(\lambda,\gamma\)，仍使用原 cap \(\varepsilon,d\)，定义

\[
\begin{aligned}
\widetilde L(w)&=(m^0)^\top w+\lambda(\widetilde h(w)-\varepsilon)
+\gamma^\top(C^0w-d),\\
v&=m^0+2\lambda(\widetilde A\widehat w-b^0)+(C^0)^\top\gamma,\\
\rho&=v^\top\widehat w-\min_jv_j,\qquad
\widetilde\ell=\widetilde L(\widehat w)-\rho.
\end{aligned}
\tag{12}
\]

凸切平面给出 \(\widetilde\ell\le\widetilde L(z)\) 对所有 simplex \(z\)。对任意真实可行点，式 (9) 又给出

\[
\widetilde L(z)\le m^\top z+e_m+\lambda e_h+\gamma^\top e_C.
\]

所以

\[
\boxed{m_*\ge\widetilde\ell-e_m-\lambda e_h-\gamma^\top e_C},
\tag{13}
\]

以及

\[
\boxed{
m^\top\widehat w-m_*
\le\rho+\lambda(\varepsilon-\widetilde h(\widehat w))
+\gamma^\top(d-C^0\widehat w)
+2e_m+\lambda e_h+\gamma^\top e_C.}
\tag{14}
\]

整个式子对从同一系数中选择的权重和乘子仍成立；大乘子使误差放大是实际敏感度，不能省略。求解器的舍入、simplex 违约和残差计算误差须由实现验证，不包含在一个未经检查的“solver success”标志中。

利用总体 \(G\le g_+\)，取

\[
\ell_+=\max\{1/g_+,\widetilde\ell-e_m-\lambda e_h-\gamma^\top e_C\},
\quad u_+=(m^0)^\top\widehat w+e_m.
\]

在候选真实可行的同一事件上，\(0<\ell_+\le m_*\le m^\top\widehat w\le u_+\)，因此

\[
0\le U_*-U(\widehat w)\le1/\ell_+-1/u_+.
\tag{15}
\]

这是真实总体上的有限完整政策证书。其 NDU 范围是根 coin、输入和完整路径一起进入的单层 harmonic inverse expectation；不是任意 recursive NDU，也不是所有可能神经参数的全局最优性证明。

## 6. 只有一个 target 时：可保留相对风险，不能伪造常数项

若每个输入簇只有一个独立目标 \(Y_i\)，仍可用

\[
\widehat b_{i,j}=\tfrac12\{k(Z_{ij}^{(1)},Y_i)+k(Z_{ij}^{(2)},Y_i)\}
\]

估计 \(b_j\)。但直接用 \(k(Y_i,Y_i)\) 得到的不是 \(c\)；使用不同输入的两个目标得到的也不是式 (2) 的同输入条件常数。别的结构假设、已知目标律或独立条件目标生成器可能提供 \(c\)，本文不把它们假装已经存在。

对一个固定、已独立认证的基线 \(w^0\)，常数可以在相对风险中消去：

\[
r(w)=h(w)-h(w^0)
=w^\top Aw-(w^0)^\top Aw^0-2b^\top(w-w^0).
\]

若 \(e_A\) 覆盖修复后的矩阵与真实 \(A\) 的最大逐元素误差，\(e_b\) 覆盖向量误差，则

\[
|\widetilde r(w)-r(w)|\le2e_A+4e_b
\tag{16}
\]

对所有 \(w,w^0\in\Delta_J\) 同时成立。使用两者间距可以进一步收紧，但不能未经计算消掉这些项。若已有独立证据 \(h(w^0)\le\varepsilon_0\)，并认证 \(r(w)\le\varepsilon\)，才能推出 \(h(w)\le\varepsilon_0+\varepsilon\)。基线认证失败概率若为 \(\alpha_0\)，合并保证至少 \(1-\alpha-\alpha_0\)，不要求两个事件独立。

若目标本来就是小型已知有限机制，可精确求和计算其条件均值或 \(c\)，再对真正随机的系数分配误差预算。这通常比为不存在的不确定性安排更多模型调用更有效。已知机制的精确结论不能自动推广到未知的自然数据条件律。

## 7. 为什么输入和独立单位不能被省略

一个简单反例：\(X\) 为公平 Bernoulli，真实 \(Y=X\)，模型始终交付 \(Z=1-X\)。\(Y\) 和 \(Z\) 的无条件输出分布完全相同，因此只比较无条件输出的 MMD 等于零；但对每个输入，delta kernel 的条件 MMD 平方等于 2。式 (1) 给出 \(h=2\)，准确保留这种条件错误。

对预先固定的有限输入层 \(x\) 以及已知总体权重 \(\mu_x\)，也可以在每层独立收集 \(n_x\) 个条件执行簇，以 \(\sum_x\mu_x\overline T_x\) 估计系数。要求各 \(n_x\) 预先固定或独立于本次结果，且 \(\mu_x>0\) 的层都有 \(n_x\ge1\)；根据观察结果自适应停止后得到的样本数不能直接代入下面的固定样本界。Hoeffding 的加权形式给出

\[
t_{\rm strat}
=\sqrt{\tfrac12\log(2M/\alpha)\sum_x\mu_x^2/n_x},
\qquad n_{\rm eff}=\left(\sum_x\mu_x^2/n_x\right)^{-1}.
\tag{17}
\]

证明只需对每个独立簇使用权重 \(\mu_x/n_x\)，各区间宽度平方之和就是 \(\sum_x\mu_x^2/n_x\)。这覆盖的是已声明有限输入总体及其条件随机执行。它不把固定的 16 个 source ID 加上许多动作、四媒体文件、bootstrap 重抽样或反事实树节点变成数千个新独立自然输入。若同一随机流被重复使用，独立性仍须按实际谱系检查。

如果一个独立基准配置同时产生 15 个相关 mask，先在每簇内按已声明权重平均式 (4) 的各 mask 统计量，簇平均仍有相同区间宽度。定理 1 可以用于这些独立基准簇，但样本数仍是基准簇数；不是 15 倍。所认证的总体随之成为该基准配置分布与 mask 权重共同定义的条件任务人口。

## 8. 最坏情况界的实际样本代价

以 \(J=4,L=1,\alpha=0.05\) 为例，\(M=23\)，\(\log(2M/\alpha)=\log920\)。只看采样误差、暂把数值误差和矩阵修复设为零，式 (9) 给出：

| 独立输入簇 \(n\) | \(t_n\) 约值 | \(4t_n\) 约值 | 完整政策执行数 \(2Jn\) |
|---:|---:|---:|---:|
| 16 | 0.461803 | 1.847211 | 128 |
| 256 | 0.115451 | 0.461803 | 2,048 |
| 10,000 | 0.018472 | 0.073888 | 80,000 |

若希望仅这一保守采样项 \(4t_n\le0.01\)，充分条件为

\[
n\ge\left\lceil8\log920/0.01^2\right\rceil=545{,}950.
\]

这不是信息论必要下界，不是要求训练一定跑这么多样本，更不是提前批准约 437 万次完整政策执行。它说明小资格实验无法凭借此最坏情况界宣称 1% 总体校准。已知有限机制的精确求和、预注册的方差敏感界、成对相对风险和结构信息可能降低所需样本，但每一种收紧都需要单独推导及正确的独立单位。任何实际 PSD 修复和数值误差只会进一步占用当前误差预算。

数值表以 60 位 Decimal 计算，用作规模说明；概率定理本身使用式 (5) 的精确表达。可执行检查器验证有限完整条件律下式 (4) 的期望、非 PSD 反例、修复误差、单标签反例以及条件/边缘区别；这些有限例证不冒充概率定理的证明，也不冒充真实模型评估。

## 9. 与后续实现的边界

一个合格实现须同时绑定：冻结政策目录及参数、完整生成/停止/交付规则、输入总体、外部目标机制、固定 kernel、收益/费用范围、独立簇与随机流谱系、全部原始交付、数值误差、PSD 证据、原 cap 以及候选/对偶残差。只有完整原始数据真的满足这个契约，才能把条件定理变成该次实验的证书。

对当前 Hepta 工作，优先选择小规模可精确核对的有限条件机制完成新目标与 codec/梯度/恢复资格，再独立决定正式统计预算。单次 qualification 的成功、当前 16 个 source 的均值、训练 loss 下降、离散权重网格上的最好结果，都没有独自关闭上述总体证书问题。

## 参考文献

[1] Arthur Gretton, Karsten M. Borgwardt, Malte J. Rasch, Bernhard Schölkopf, Alexander Smola. *A Kernel Two-Sample Test*. JMLR 13 (2012), 723–773. 使用其 kernel 均值距离的乘积期望展开以及无偏统计量可为负的基础事实。https://www.jmlr.org/papers/v13/gretton12a.html

[2] Wassily Hoeffding. *Probability Inequalities for Sums of Bounded Random Variables*. JASA 58(301) (1963), 13–30, Theorem 2. https://doi.org/10.1080/01621459.1963.10500830 。原论文公开副本：https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf
