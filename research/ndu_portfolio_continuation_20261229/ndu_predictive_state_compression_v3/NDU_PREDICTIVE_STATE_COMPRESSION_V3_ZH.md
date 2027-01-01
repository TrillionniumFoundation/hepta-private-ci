# NDU 预测状态压缩：encoder、HCSN 状态与可迁移策略误差界 V3

状态：ANALYTIC_DERIVATION_PENDING_INDEPENDENT_REVIEW。日期：2027-01-01（用户时区 America/New_York）。
本文给出本轮新推导；未把它标记为既有论文结论，也未执行新的模型实验。

## 1. 研究对象与接口

目标是把原始文字、声音、图片、视频及后续交互历史压缩为可用于 NDU 控制的状态，而不丢失影响动作选择的信息。精细状态 \(x\) 可取完整可观测历史、相应的条件信念及 owner/资源状态；抽象状态 \(z=\psi_k(x)\) 可以由 encoder、Hepta cell、HCSN 和显式预算字段组成。这里的时间下标 \(k\) 是决策序号。

本文的“可压缩”是受控预测规律及费用的条件，不由 embedding 重构误差、下一 token 平均损失、某一个边缘概率或两两协方差单独推出。状态抽象与转移规律、最优值的关系有经典研究背景 [1,2]；下述常数与 NDU 误差传播是本文针对当前聚合器的独立推导。

先固定版本、有限决策长度 \(N\)、每步有限非空动作集合、已给定的转移核及费用。在线权重修改若属于动作，必须将权重版本和修改后的转移规律纳入状态。对固定权重的控制优化不等于对全部神经网络参数的全局优化。

定义
\[
I=[-L,0],\quad L>0,\quad \beta,\lambda,\rho\ge0,\quad \beta L\le1,
\]
\[
\Phi_P(v)=E_Pv-\beta\{\sqrt{1+\operatorname{Var}_P(v)}-1\},\qquad
H_h(u)=(1+h\rho)u+h\lambda\log\cosh u.
\]
所有被比较的继续值及其线性插值都在 \(I\)。每个 \(h_k>0\)，且
\[
m_k=1+h_k\rho-h_k\lambda\tanh L>0.
\]
于是 \(H'_{h_k}(u)\ge m_k\) 在整个 \(I\) 成立，\(H_{h_k}^{-1}\) 在 \(H_{h_k}(I)\) 上是 \(1/m_k\)-Lipschitz。所有参与逆映射的右端必须属于这一域；计算时不能用截断数值代替域证明。

费用 \(\kappa_k(x,a)\) 是每次决策的总费用；连续时间一致的普通运行费用应取 \(h_kc_k(x,a)\)。固定设置费、失败费、STOP 的真实计算费不能自动写成趋于零的 \(h_kc\)。

## 2. 聚合器的三条确定性界

### 引理 1：有界域上的单调性与无穷范数稳定性

对共同概率律 \(P\)，若 \(v,w\in I\)，则
\[
|\Phi_P(v)-\Phi_P(w)|\le\|v-w\|_\infty .
\]
并且 \(v\le w\) 蕴含 \(\Phi_P(v)\le\Phi_P(w)\)。

证明：置 \(v_\theta=v+\theta(w-v)\)、\(\mu_\theta=E_Pv_\theta\)、\(s_\theta=\sqrt{1+\operatorname{Var}_P(v_\theta)}\)。由有界性可逐项或在积分下求导：
\[
\frac{d}{d\theta}\Phi_P(v_\theta)
 =E_P\!\left[\left(1-\beta\frac{v_\theta-\mu_\theta}{s_\theta}\right)(w-v)\right].
\]
括号内权重非负，因为 \(|v_\theta-\mu_\theta|\le L\)、\(s_\theta\ge1\)、\(\beta L\le1\)；其期望等于 1。积分得两项结论。证毕。

这不是对无界对数分数或任意风险系数的声明。若生成头没有正概率下界，\(\log q\) 可离开 \(I\)，本引理不能直接使用。

### 引理 2：概率律的总变差误差

令 \(\mathrm{TV}(P,Q)=\sup_A|P(A)-Q(A)|=\frac12\|P-Q\|_1\)，离散与一般测度采用同一约定。对同一个 \(v:\mathcal Z\to I\)，若 \(\mathrm{TV}(P,Q)\le\delta\)，则
\[
|\Phi_P(v)-\Phi_Q(v)|\le C_{L,\beta}\delta,\qquad
C_{L,\beta}=L+\frac{\beta L^2}{2}.
\tag{1}
\]

证明：均值差至多 \(L\delta\)。又有
\[
\operatorname{Var}_P(v)=\inf_{a\in[-L,0]}E_P(v-a)^2.
\]
每个 \((v-a)^2\) 的取值均在 \([0,L^2]\)，因此两个下确界之差的绝对值至多 \(L^2\delta\)。最后，\(r\mapsto\sqrt{1+r}\) 在 \(r\ge0\) 上导数至多 \(1/2\)。代入定义即得 (1)。证毕。

这里不需要把方差差粗略拆成二阶矩差及均值平方差，因而不产生额外的三倍常数。

### 引理 3：连续状态下的 Wasserstein 替代界

设 \(\mathcal Z\) 带度量 \(d\)，\(v\) 的 Lipschitz 常数至多 \(K_v\)，且 \(P,Q\) 有有限一阶矩。则
\[
|\Phi_P(v)-\Phi_Q(v)|
 \le (1+\beta L)K_v\,W_1(P,Q).
\tag{2}
\]
证明：任意耦合下均值差至多 \(K_vE\,d(Z,\bar Z)\)；函数 \((v-a)^2\) 的 Lipschitz 常数至多 \(2LK_v\)。沿引理 2 的下确界证明，方差差至多 \(2LK_vW_1\)，再用平方根的 \(1/2\) 系数即可。证毕。

对于两个位置略有差异的确定性 F32/F64 下一状态，原始状态律的 TV 可以等于 1，尽管状态距离很小。此时 (2) 比 (1) 更合适，但必须另有实际有效的 \(K_v\) 界；有限样本损失不能代替这一界。

## 3. 受控预测状态压缩定理

精细状态 \(x\) 的动作集合为 \(A_k(x)\)，抽象状态 \(z=\psi_k(x)\) 的动作集合为 \(\bar A_k(z)\)。给定可测、可执行的双射
\[
\iota_{k,x}:\bar A_k(\psi_k(x))\longrightarrow A_k(x).
\]
相同动作标签的情形取恒等映射。双射保持实际可行性；预算、owner 状态和动作可用性需要一起保留。真系统转移为 \(K_k(dx'|x,\iota_{k,x}(\bar a))\)，抽象转移为 \(\bar K_k(dz'|\psi_k(x),\bar a)\)。假设对所有相关状态与所有 \(\bar a\in\bar A_k(\psi_k(x))\) 都有
\[
\mathrm{TV}\!\left((\psi_{k+1})_\#K_k(\cdot|x,\iota_{k,x}(\bar a)),
                 \bar K_k(\cdot|\psi_k(x),\bar a)\right)\le\delta_k,
\]
\[
|\kappa_k(x,\iota_{k,x}(\bar a))-\bar\kappa_k(\psi_k(x),\bar a)|\le\epsilon^\kappa_k,\qquad
|g(x)-\bar g(\psi_N(x))|\le\epsilon_g .
\tag{3}
\]
\((\psi_{k+1})_\#K_k\) 表示真正的下一状态经过相同编码后的分布。这不是连续隐藏参数后验与有限原子近似之间的 TV。

两系统的 Bellman 递推为
\[
V_k(x)=H_{h_k}^{-1}\!\left[
 \max_{\bar a\in\bar A_k(\psi_k(x))}
 \{\Phi_{K_k(\cdot|x,\iota_{k,x}(\bar a))}(V_{k+1})
     -\kappa_k(x,\iota_{k,x}(\bar a))\}\right],
\quad V_N=g,
\tag{4}
\]
抽象系统使用带横线的相应对象。所有逆映射、值函数及被比较的混合表达式满足第 1 节的域条件。

令
\[
d_k=C_{L,\beta}\delta_k+\epsilon^\kappa_k,\qquad
E_N=\epsilon_g,\qquad E_k=\frac{E_{k+1}+d_k}{m_k}.
\tag{5}
\]
则
\[
\sup_x|V_k^*(x)-\bar V_k^*(\psi_k(x))|\le E_k.
\tag{6}
\]
对每个固定抽象 Markov 策略 \(\bar\pi\)，提升为 \(\pi_k(x)=\iota_{k,x}(\bar\pi_k(\psi_k(x)))\) 后，同样有
\[
\sup_x|V_k^\pi(x)-\bar V_k^{\bar\pi}(\psi_k(x))|\le E_k.
\tag{7}
\]

证明：终端由 (3) 成立。假设下一时刻误差至多 \(E_{k+1}\)。先在同一个精细转移核下用引理 1 替换继续值，误差至多 \(E_{k+1}\)；再把提升后的抽象继续值视为抽象状态上的同一函数，用引理 2 替换预测核，误差至多 \(C_{L,\beta}\delta_k\)；最后替换费用，误差至多 \(\epsilon^\kappa_k\)。双射保证抽象动作索引覆盖精细状态的全部可行动作；对动作取最大不会扩大共同误差界，再用 \(H^{-1}\) 的 \(1/m_k\) 界，得 (5)。固定策略时去掉最大号，证明完全相同。倒推即得 (6),(7)。证毕。

如果使用 (2)，且抽象最优继续值以及所评估策略的抽象继续值都具有同一已证明的 Lipschitz 上界 \(K_{k+1}\)，则可把 \(d_k\) 替换为
\[
d_k=(1+\beta L)K_{k+1}w_k+\epsilon^\kappa_k,
\]
其中 \(w_k\) 是对应预测核的统一 \(W_1\) 上界。只证明最优值的 Lipschitz 性而未证明固定策略继续值的相应性质，不能直接把这个替换用于策略损失 (7)。

### 推论：原系统策略损失的组合界

若抽象求解器为给定初态返回一个完整可执行策略，且有
\[
0\le\bar V_0^*(z_0)-\bar V_0^{\bar\pi}(z_0)\le G_0,
\]
则真实系统中的提升策略满足
\[
0\le V_0^*(x_0)-V_0^\pi(x_0)\le 2E_0+G_0,\qquad z_0=\psi_0(x_0).
\tag{8}
\]
证明：在两边分别插入抽象最优值和抽象策略值，使用 (6),(7) 及求解器给出的 \(G_0\)。非负性由真实最优值的定义成立。证毕。

特别地，\(\delta_k=\epsilon^\kappa_k=\epsilon_g=G_0=0\) 时，抽象模型上的最优策略提升后就是原系统的最优策略。这给出了 encoder 作为初值及持续状态接口所需的一组充分条件。

数值区间只能贡献 \(G_0\) 或另外明确传播的算子误差。不能把 \(G_0\) 很小改写成 \(\delta_k=0\)，也不能把测试集上的平均误差替换成 (3) 的所有可行动作一致界。

## 4. 时间步长、域不变性与成本

展开 (5) 得
\[
E_0=\epsilon_g\prod_{j=0}^{N-1}m_j^{-1}
 +\sum_{i=0}^{N-1}d_i\prod_{j=0}^{i}m_j^{-1}.
\tag{9}
\]
若步长统一为 \(h=T/N\)，且 \(m_h=1+O(h)>0\)，这些乘积在固定 \(T\) 下有常数上界。此时 (9) 对预测律误差项给出 \(O(\delta_h/h)\) 的统一最坏上界。使这一上界随 \(h\to0\) 消失的充分条件是 \(\delta_h=o(h)\)；使其与一阶时间离散化误差同阶的充分条件是 \(\delta_h=O(h^2)\)。存在额外误差抵消结构时，这些局部阶数不一定必要。仅减小数值求解器容差而固定模型单步误差，不能从 (9) 得到消失的模型误差保证。

一个可直接核对的充分域条件是
\[
0\le\kappa_k(x,a)\le h_k\{\rho L-\lambda\log\cosh L\}.
\tag{10}
\]
在右端非负、引理 1 成立时，任何 \(v\in I\) 都满足 \(-L\le\Phi_P(v)\le0\)。由 (10)，\(\Phi_P(v)-\kappa_k\in[H_{h_k}(-L),H_{h_k}(0)]\)，所以逆映射仍在 \(I\)。这为整盒域不变性提供了简单充分条件；它不是必要条件。若实际固定设置费不满足 (10)，应证明可达状态上的更精确域条件，或重新定义值域及风险参数，不能静默删除费用。

对本文控制目标，成功规划后已经支付的规划费与规划前的选择是两个不同状态。若规划可能超时或失败，必须将成功、失败、已付费用、剩余预算、回退动作及相应转移律纳入 (3),(4)，才可对规划前策略使用 (8)。仅有成功返回后的 \(G_0\)，不能推出包含失败分支和真实规划成本的全局最优性。

## 5. 对当前 Hepta 实现的具体含义

- encoder 输出应携带可更新的预测状态，而不是只提供一次性的无语义向量。后续观察、生成前缀、同步时钟、剩余预算和状态版本必须进入状态转移。
- Hepta neuron/cell/HCSN 可承担受控转移和条件信念更新；有了 (3) 或相应 Wasserstein 界后，求解器给出的数值最优界才能按 (8) 转移到原系统。
- 最新联合状态反例显示：相同的两两边缘分布仍可能对应不同的下一动作收益。保留所有 cell 状态、并按查询计算读出，是当前实施路径；不能据此声称一般有限维压缩已经解决。
- HIA 可以实现原始状态 ABI、预算记账、算子计算及其数值误差界。若 HIA 改变预测核或费用，这部分误差也进入 \(d_k\)；只有计算字相同不意味着自然数据规律已验证。
- 当前 Gamma95 已完成的固定已知规律实验有 \(G_0<1043/10^{16}\)。这给出该有限模型的实际数值界；自然输入场景尚没有可代入 (3) 的统一 \(\delta_k,\epsilon^\kappa_k,\epsilon_g\) 原始证据。
- 自然输入 NDU head、ClockOrgan 资源控制器及权重编辑的实际实验必须各自报告适用状态、动作集、冻结版本、费用和保留结果。本定理不把有限集合的数值最优性升级为所有多模态模型参数的全局最优性。

## 6. 依据与可复核来源

[1] Ferns, Panangaden, Precup, “Metrics for Finite Markov Decision Processes,” UAI 2004，作者原始论文：
https://www.cs.mcgill.ca/~prakash/Pubs/Ferns_MetricsForMDPs.pdf

[2] Li, Walsh, Littman, “Towards a Unified Theory of State Abstraction for MDPs,” ISAIM 2006，作者机构保存版本：
https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/camera-ready-9.pdf

[1,2] 仅用于状态抽象的背景定位；本文引理 1–3、针对当前 \(H_h,\Phi\) 的 (5)–(10) 及 Hepta 接线条件在正文中独立给出证明。

当前时间尺度推导：Git blob a25088ae20c3ccf94296eee13ee3fadc3acfc1ce（独立审阅待完成）。
最新联合状态充分性反例：Git blob 635bd049c1ef68baaeb0d9903e39f9c94f8b3a1f。
Gamma95 ROOT 实际结果核验：Git blob 766f20b2eb5021a29308b77367449f19be5a8d3e。

版本说明：V2 仅将非恒等动作对应显写为可测、可执行双射，并同步替换预测核、费用、Bellman 最大号和策略提升公式。V1 的共同动作标签情形及全部常数保持；原 V1 blob 84d738edbb092149e402f429b7898d74ccfdf610 保留。

版本说明：V3 仅澄清第 4 节时间缩放条件是由 (9) 提供的统一最坏上界的充分条件；不主张它们排除额外误差抵消。V2 blob ab893b6f5ac64bfe514dcbd59ed9dac84c29b17a 保留。
