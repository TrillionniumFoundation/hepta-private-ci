# 共享 softmax 参数场：任务级稳定性、求解误差与表示漂移

日期：2026-12-22（America/New_York）。本文为既有凸优化、算法稳定性与扰动论的项目化推导，给出本轮可以核对的精确常数和实现合同，不声明这些一般方法为首次提出。稳定性背景为 Bousquet–Elisseeff（JMLR 2002）。本构造不同于逐目标孤立支撑：所有任务共同更新同一个有限维矩阵，因而能影响未见输入；这种共享同时引入可测的泛化误差和表示偏差。

## 1. 冻结对象与任务单位

在历史信息集 H 下，先固定父 logits z₀(x)∈R^m、特征 φ(x)∈R^d、μ>0、γ≥0 和保护集合。要求所有待讨论输入均有 ‖φ(x)‖₂≤R。更新矩阵 B∈R^{m×d} 使用 Frobenius 范数，输出为 z_B(x)=z₀(x)+Bφ(x)。正则中心为0。其他固定中心可通过增量坐标吸收到 z₀，但原保护目标概率必须原样保留；若保护目标不等于该中心的预测，下文的保护梯度归零及范数界(2)不能原封不动沿用。

一个任务 Z 可以含任意相关的 token，定义其损失为任务内平均交叉熵 g(B,Z)。n 个任务 Z₁,…,Zₙ 在 H 下 IID，任务之间的独立性不能由同一轨迹的 token 行数替代。可变长度任务必须先各自归一化，单 token 全局权重为 1/(n·该任务长度)。特征若在这些任务上再次学习，下面关于固定 φ 的稳定性结论不能直接套用。

任务中的前缀、标签和序列权重在优化 B 时固定。自由生成使后续前缀随 B 改变，其端到端 rollout 损失不自动属于本篇固定输入的凸目标；teacher-forced NLL 与自由生成质量分别验收。

固定保护项为

\[
P(B)=\frac1{N_p}\sum_j\mathrm{KL}\big(p_{0,j}\Vert p_{B,j}\big),
\qquad p_{0,j}=\operatorname{softmax}(z_{0,j}),
\]

其中保护数据与 p₀ 均在任务抽样前冻结，P(0)=0、∇P(0)=0。求解

\[
F_S(B)=\frac\mu2\|B\|_F^2+\frac1n\sum_i g(B,Z_i)+\gamma P(B).
\tag{1}
\]

该目标学习共享有限维函数。它没有承诺所有训练边界都精确插值，也没有把低风险等同于迁移收益。不同任务族上的迁移效果需要单独的任务级评估。

## 2. 全局可解性和可部署残差

对于任意目标概率 q∈Δ_m，交叉熵梯度和 Hessian 为

\[
\nabla_B\ell=(p-q)\phi^\top,\qquad
\nabla_z^2\ell=\operatorname{diag}(p)-pp^\top.
\]

概率单纯形的 Euclidean 直径为 √2，所以 ‖∇_Bℓ‖_F≤L:=√2R。对任意 v，vᵀ∇²ℓv=Var_p(v_i)≤(max v−min v)²/4≤‖v‖²/2。因此损失凸，参数 Hessian 算子范数≤R²/2。保护 KL 仅比同一 soft-target 交叉熵多一个 B 无关常数，具有同样导数。

由此 F_S 是 μ 强凸且不超过 L_F=μ+(1+γ)R²/2 光滑，存在唯一有限最小点 B_S。softmax 常数平移方向由正则项确定，不需把损失本身误说成严格凸。强单调性在0与 B_S 之间给

\[
\|B_S\|_F\le D:=L/\mu,
\tag{2}
\]

因为 ‖∇F_S(0)‖≤L 且保护项在0的梯度为零。

对任何实际候选 B̂，若真正梯度残差 ‖∇F_S(B̂)‖_F≤r，则

\[
\|\widehat B-B_S\|_F\le r/\mu,\qquad
0\le F_S(\widehat B)-F_S(B_S)\le r^2/(2\mu).
\tag{3}
\]

证明第一式使用强单调性和 Cauchy–Schwarz；第二式在强凸下界中对 B−B̂ 完成平方。任意任务损失变化因此≤Lr/μ。这些是实数结论；普通 F64 梯度计算的小范数是数值诊断，若要把它作为严格上界 r，需要包含其计算误差。优化器返回 success 并不能替代对梯度的实际读取。

## 3. 替换一个任务的稳定性

令 S,S′ 仅有一个任务不同。对 B_{S′}，两目标梯度之差仅来自该任务，范数≤2L/n。再次使用 μ 强单调性，得到

\[
\|B_S-B_{S'}\|_F\le\frac{2L}{\mu n},\qquad
\sup_Z|g(B_S,Z)-g(B_{S'},Z)|\le
\beta:=\frac{2L^2}{\mu n}=\frac{4R^2}{\mu n}.
\tag{4}
\]

固定保护项出现在两个目标中并抵消；它不扩大此处的单任务替换常数。若每个 owner 使用不同保护集、不同 basis 或不同 prior，则不再是同一个目标。

写 R(B)=E[g(B,Z)|H]、R̂_S(B)=n⁻¹Σ_i g(B,Z_i)。将 Z_i 与独立副本交换，交换前后训练集的分布相同，再应用式(4)，可得

\[
\left|\mathbb E_S[R(B_S)-\widehat R_S(B_S)\mid H]\right|\le\beta.
\tag{5}
\]

这控制平均泛化差，不保证性能优于父模型。若 φ 或 μ 在同一 S 上选择，须把完整选择程序纳入稳定性分析，或使用独立选择集；不能仅条件于一个数据依赖选择就继续声称剩余任务仍 IID。

### 一个自包含的高概率上界

再假设父 logits 在全任务域上的振幅 max z₀−min z₀≤O。由式(2)，各任务损失在[0,M]内，其中

\[
M=\log m+O+\sqrt2RD.
\]

替换任务后，R(B_S)的变化≤β；R̂_S(B_S)的变化≤(1−1/n)β+M/n。因此泛化差的 bounded-difference 常数不超过2β+M/n。McDiarmid 不等式和式(5)给出：条件于 H，以至少1−δ的概率，

\[
R(\widehat B)\le\widehat R_S(\widehat B)+\beta
+(2n\beta+M)\sqrt{\frac{\log(1/\delta)}{2n}}
+\frac{2Lr}{\mu}.
\tag{6}
\]

最后一项来自 B̂ 与 B_S 的人口和经验损失各差至多 Lr/μ，因此不必把求解误差再乘 √n。给定样本上实际读出的 r 可逐点代入，但前提仍是它包含真实梯度误差。该界可能很松；数值通过不等式不构成已获得有信息量的泛化界。对预留的不同分布任务族，式(6)也不是自动成立的迁移保证。

对任意预先固定的比较矩阵 B，由经验最优性和式(5)还有

\[
\mathbb E R(B_S)\le R(B)+\tfrac\mu2\|B\|_F^2+\gamma P(B)+\beta.
\tag{7}
\]

它明确显示共享函数的逼近偏差、正则化与稳定性之间的权衡。

## 4. 表示和父 logits 漂移

在同一行上，设更新后的 φ′、z₀′、目标概率 q′满足

\[
\|\phi'-\phi\|\le d_\phi,\quad
\|z'_0-z_0\|\le d_z,\quad
\|q'-q\|\le d_q,\quad
\|\phi\|,\|\phi'\|\le R.
\]

softmax 的 Euclidean Lipschitz 常数≤1/2。将梯度差分成特征变化和概率变化，得到对任意固定 B

\[
e(B):=\|\nabla\ell'(B)-\nabla\ell(B)\|_F
\le\sqrt2d_\phi+
\frac R2\big(d_z+\|B\|_F d_\phi\big)+Rd_q.
\tag{8}
\]

目标标签保持时 d_q=0。保护目标若重新生成，必须计入其 d_q；只更新保护输入而保持原 p₀ 时则不需要这一项。对训练和保护行按式(1)的原权重累加，记 E_drift(B)=Σ_i w_i e_i(B)，总行权重为1+γ。

新旧目标使用同一 μ 和正则中心时，旧候选 B̂ 与新目标唯一最优点 B′_* 满足

\[
\|\widehat B-B'_*\|_F\le
\frac{r+E_{\rm drift}(\widehat B)}\mu.
\tag{9}
\]

证明只需 ‖∇F′(B̂)‖≤r+E_drift(B̂) 和新目标强凸性。这一表达式可直接使用保存的 B̂，不依赖未知 B_*。同一 B 下实际测试损失的变化另有

\[
|\ell'(B)-\ell(B)|\le
\sqrt2\big(d_z+\|B\|_F d_\phi\big)
\tag{10}
\]

（该式要求测试标签不变）。参数最优点变化与部署损失变化是两项不同检查，不能只比 checkpoint 字节。若语义标签或任务分布改变，须另外定义比较目标；小表示差不自动涵盖数据分布差。

## 5. 多 owner 合并和实际实验要求

每个 owner 只求本地行的损失和梯度，使用全局任务归一化权重。中央或一致归约器在所有贡献合并后，仅加入一次 μB 与 μ‖B‖²/2。保护先验、重复事件和重传不得重复计权。按此合同，分片改变计算位置而不改变式(1)；按各 owner 本地样本数独立平均再直接相加则通常改变目标。

本轮数值验证脚本检查一个有限任务总体上的全部相邻训练组成、精确平均泛化差、残差转换和漂移界，并保存违反表示版本合同的反例。它检验公式与实现，不充当大模型迁移实验。实际 Pythia 评估应另报告任务级划分、共享 basis 的冻结来源、μ/γ 的选择时序、真实收益、保护损失、完整计算和通信成本。

## 来源

- Bousquet, O. and Elisseeff, A. (2002), [Stability and Generalization, JMLR 2, 499–526](https://www.jmlr.org/papers/v2/bousquet02a.html)。本文仅借用稳定性背景，式(1)–(10)给出当前合同下的自包含推导。
- [PFT 当前正文的优化器与观察场定义](https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/sections/02_framework.tex)。本地共享 B 是另外明确指定的函数类，不与论文观察场自动等同。
