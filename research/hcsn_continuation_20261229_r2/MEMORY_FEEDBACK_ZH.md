# 有限正记忆库下的真实随机反馈 PDMP

本节研究联合状态 $(R,q)$，不以均值替代随机 ready 状态，不假定 ready 与记忆独立。新文件位于 `tools/hcsn/memory_feedback_20261229_r2/`。冻结协议已先于科学执行落盘；实际资格结果在执行后单列。

## 1. 对象与存在性

有限 $n$ 个细胞、有限 $K$ 个模式，$R_i\in\{0,1\}$。恢复率 $\rho_i>0$ 固定，ready→inactive 发放率 $h_i(y)\in[\ell_i,H_i]$。令 $\lambda_k>0,w_k>0,\sum_kw_k=1$，

$$q_{ik}'=\lambda_k(R_i-q_{ik}),\qquad y_i=\sum_kw_kq_{ik}.$$

初始 $q_{ik}\in[0,1]$，该盒子保持不变。假设 $|h_i(y)-h_i(\widetilde y)|\le\sum_jL_{ij}|y_j-\widetilde y_j|$，$L\ge0$。这里允许 $L_{ii}>0$：细胞可以依赖自身连续记忆。

用独立率 $\rho_i$ 恢复提议、率 $H_i$ 发放提议及均匀标记构造过程，提议间按线性 ODE 演化，只有 ready 且标记被接受才发放。有限时间提议总数有 Poisson 上界，因此非爆炸；ODE 与跳规则给路径唯一性。连续 hazard 和线性流给 Feller 性，紧致状态空间保证至少一个不变 law。以下收缩条件给唯一性和定量混合。

对各连续坐标可微的测试函数，真实联合生成元是

$$\mathcal Af=\sum_{i,k}\lambda_k(r_i-q_{ik})\partial_{q_{ik}}f
+\sum_i\rho_i(1-r_i)[f(r^{i\leftarrow1},q)-f(r,q)]
+\sum_i r_i h_i(y)[f(r^{i\leftarrow0},q)-f(r,q)].$$

它给出闭合的联合 Markov 过程。下面的有限矩阵只控制耦合距离上界，不声称有限个物理矩已经闭合，也不声称已求出连续状态转移核的解析式。

## 2. 联合耦合比较，不作独立闭合

两份过程共用恢复提议、发放提议和标记。定义

$$z_i=\mathbb E|R_i-\widetilde R_i|,\qquad
d_{ik}=\mathbb E|q_{ik}-\widetilde q_{ik}|,\qquad D_i=\rho_i+\ell_i.$$

ready 不同时恢复和 ready 侧发放消除分歧；同时 ready 时未匹配发放率为两个实际 hazard 之差。逐样本使用 Lipschitz 界后再取期望，得到

$$z_i'\le-D_iz_i+\sum_jL_{ij}\sum_kw_kd_{jk}.$$

线性记忆差的绝对值满足右 Dini 导数界

$$d_{ik}'\le\lambda_k(z_i-d_{ik}).$$

这些是联合过程的比较不等式，没有出现 $\mathbb E[R_i h_i(y)]=\mathbb ER_i\,\mathbb Eh_i(y)$ 一类错误分解。把所有 $z,d$ 排列成向量，其比较矩阵为 Metzler 块矩阵

$$B=\begin{pmatrix}
-D&L\otimes w^T\\
I_n\otimes\lambda&-I_n\otimes\operatorname{diag}(\lambda)
\end{pmatrix}.$$

矩阵行是被影响分量，列是引起影响的分量。

## 3. 显式全状态 Wasserstein 充分门

选 ready 权重 $\alpha_i>0$ 和 $0<\gamma<\lambda_{\min}$，记

$$C_j=\sum_i\alpha_iL_{ij},\qquad
G(\gamma)=\sum_k\frac{w_k\lambda_k}{\lambda_k-\gamma}.$$

若对所有 $j$ 都有严格余量

$$s_j=(D_j-\gamma)\alpha_j-G(\gamma)C_j>0,$$

令 $e_j=s_j/[2G(\gamma)]>0$，并构造

$$\beta_{jk}=\frac{w_k(C_j+e_j)}{\lambda_k-\gamma}>0.$$

给联合状态定义真正的度量

$$\mathfrak d((r,q),(\widetilde r,\widetilde q))
=\sum_i\alpha_i|r_i-\widetilde r_i|
+\sum_{i,k}\beta_{ik}|q_{ik}-\widetilde q_{ik}|.$$

附加的 $e_j$ 不能任意删去：当某列 $C_j=0$ 时，只取 $\beta=wC/(\lambda-\gamma)$ 会使部分记忆权重为零，无法声称收缩了完整联合状态。

逐列计算得到

$$(D_j-\gamma)\alpha_j-\sum_k\lambda_k\beta_{jk}=s_j/2>0,$$
$$(\lambda_k-\gamma)\beta_{jk}-w_kC_j=w_ke_j>0.$$

因此 $b^TB\le-\gamma b^T$，其中 $b=(\alpha,\beta)$。共同耦合给

$$\mathbb E\mathfrak d(X_t,\widetilde X_t)
\le e^{-\gamma t}\mathbb E\mathfrak d(X_0,\widetilde X_0),$$

对初始最优耦合取下确界即得 $W_{1,\mathfrak d}$ 收缩。结合存在性，得到唯一不变 law $\pi$ 及 $W_{1,\mathfrak d}(\mu P_t,\pi)\le e^{-\gamma t}W_{1,\mathfrak d}(\mu,\pi)$。

因为 $G(0)=1$，固定正 $\alpha$ 下，存在足够小的正 $\gamma$ 的条件恰为 $D_j\alpha_j>C_j$。存在某个正 $\alpha$ 等价于 $D-L$ 为非奇异 M 矩阵。低通模式的数量和速率不改变这个零速率准入门，却会改变可证明的收缩率。

## 4. 编辑扰动界

假设两模型的恢复、模式速率和权重相同，且 $\sup_y|h_i(y)-\widetilde h_i(y)|\le\epsilon_i$。同一标记耦合给 $z'\le-Dz+L\bar d+\epsilon$，记忆差式不变。失配与同时 ready 两种情形互斥，epsilon 不需要加倍。因此

$$W_{1,\mathfrak d}(\mu P_t,\nu\widetilde P_t)
\le e^{-\gamma t}W_{1,\mathfrak d}(\mu,\nu)
+\frac{\alpha^T\epsilon}{\gamma}(1-e^{-\gamma t}).$$

对编辑后任意不变 law $\widetilde\pi$，得到 $W_{1,\mathfrak d}(\pi,\widetilde\pi)\le\alpha^T\epsilon/\gamma$。这不是任务语义保持界；修改恢复、模式或 readout 权重还需要相应的新扰动项。原门也不能直接授予编辑后相同的定量收缩率。

## 5. 记忆慢模态与 raw 驱动必须分开

$G(\gamma)$ 随 $\gamma$ 增长，且只要最慢模式有正权重，当 $\gamma\uparrow\lambda_{\min}$ 时发散。正权重全状态度量不能忽略这些慢模式。即使 $L=0$，一个初始记忆差也可按 $e^{-\lambda_{\min}t}$ 保留，说明不能把无记忆 ready 的速率直接称为完整记忆状态的收缩率。

raw 变体是 $q_{ik}'=R_i-\lambda_kq_{ik}$，不变盒为 $[0,1/\lambda_k]$。其比较矩阵的左下块改为 $I_n\otimes\mathbf1$，于是同一逐列证明必须改用

$$G_{\rm raw}(\gamma)=\sum_k\frac{w_k}{\lambda_k-\gamma}.$$

记忆权重 $\beta$ 的形式仍相同，但 ready 列贡献变成 $\sum_k\beta_{jk}$，不能保留低通中的 $\sum_k\lambda_k\beta_{jk}$。raw readout 的最大值和 DC gain 都是 $G_{\rm raw}(0)$，通常并不等于 1；hazard 的 Lipschitz 界也必须在实际扩大的 $y$ 盒子上成立。

当前 Colab `integrated_operator` 使用 raw convolution $q'=-\lambda q+z$，并不是这里的 $q'=\lambda(R-q)$。已只读核对其 `memory` 中 ZOH 增益为 $(1-e^{-\lambda\,dt})/\lambda$，且模式库取 `from_tolerance(1e-5)`；本节下方按任务指定诊断的是 `from_tolerance(1e-6)` 的 151 模式库，两者不能混记。此外该训练实现的驱动 $z$ 与本定理的二元 $R$ 也需按实际模型核对。本节的低通准入不能直接用于它。raw 附注只处理已声明的驱动差比较，不把现有训练模型自动划入新的 PDMP 定理。

对原无限谱 $r(t)=\operatorname{erfcx}(\sqrt t)$，谱支持接近零，不能取正的 $\gamma<\inf\lambda$。原始卷积还有 $\int_0^\infty r(t)dt=\infty$，所以 raw 无限谱的 DC gain 发散。有限 bank 的紧致性、指数门和有限 raw 增益，均不能不加论证传到真正 fractional history。

## 6. HX 固定特征接线

root 的独立 `hx_feedback_admission_20261229_r2` 阶段给固定 HX 参数、声明距离域上的严格导数界。采用其已声明接线，$L_{ij}=(2189/1600)|W_{ij}|$、$\rho_i=1/2$、$\ell_i=0$、$\alpha_i=1$。本节的显式准入变为

$$\max_j\sum_i|W_{ij}|<\frac{1600(1/2-\gamma)}{2189G(\gamma)}.$$

低通零速率门为 $800/2189$；raw 必须把分母替换成自己的 $G_{\rm raw}$。这是固定自由边界特征到神经时间率的声明映射，不是实际移动边界扩散，也没有证明跨 $x=0$ 的平滑。

## 7. 冻结资格与结果状态

协议固定 180 个小比较矩阵案例、每种驱动 576 对完整 PDMP 状态、实际 151-mode bank 的精确有理准入及独立高精度增益诊断。完整 marked-jump generator 与绝对值的右导数作为点态独立检验；不以纯模拟代替证明。错误行方向、忽略 $G(\gamma)$、把低通门移交 raw 都是预先声明的负对照。强反馈门失败仅是不适用，不得写成真实网络不稳定。

首次实际运行 **5040/5040 项通过**，耗时 **5.2098 秒**，没有失败、改门或重复科学运行。180 个小矩阵案例中 77 个获准、103 个未获该充分门；未获准不是实验失败，也不是实际系统不稳定。每种驱动穷举 24 个完整状态的 576 对，分别检验原模型与编辑模型的实际 marked-jump 漂移、绝对记忆差右导数和加权界。

实际 151 模式库的浮点速率跨度很大：$\lambda_{\min}=4.341746774693848\times10^{-14}$，$\lambda_{\max}=2.3032204591676438\times10^{13}$。本轮没有用这个巨大跨度矩阵的普通 F64 特征值充当准入依据，而是按已存 F64 常数的精确有理表示核对所有加权列。

固定原始权重经精确有理单位和归一化后才定义本节的理想 bank；归一化的权重 $\ell^1$ 差为 $6.956327562497396\times10^{-17}$，没有隐藏此差异。结果保存了全部原始权重和速率的 float.hex 身份。这也区分了精确数学模型和舍入后的实际数组。

| $\gamma/\lambda_{\min}$ | $G(\gamma)$：低通 | $G_{\rm raw}(\gamma)$ | HX 低通列绝对权重上限 | HX raw 上限 |
|---:|---:|---:|---:|---:|
| 0 | 1 | 3,379,308.8381 | 0.3654636820 | $1.0814746434\times10^{-7}$ |
| 1/4 | 1.0000000412 | 3,797,956.6889 | 0.3654636670 | $9.6226395396\times10^{-8}$ |
| 1/2 | 1.0000000976 | 4,497,265.8648 | 0.3654636464 | $8.1263526114\times10^{-8}$ |
| 9/10 | 1.0000004021 | 10,289,904.4712 | 0.3654635351 | $3.5516722538\times10^{-8}$ |

表中零速率行是静态准入，不表示速率为零时已经给出指数混合。其余行的列界都要求同一实际状态域上的 hazard Lipschitz 常数成立，不能据表自动放宽现有接口的输入域。

选择 $\gamma=\lambda_{\min}/2=2.170873387346924\times10^{-14}$ 时，证明率的倒数约为 $4.6064409183352875\times10^{13}$ 神经时间单位。低通反馈的静态允许域看起来宽，但完整记忆状态仍包含极慢模式；这个数是所选充分证明率，不是测得的混合时间或训练速度。真实输出的实用记忆尺度也不能只由完整隐藏状态最慢模式推断。

在这个 $\gamma$ 下，零反馈、弱自反馈、弱交叉反馈和加权星形均通过低通精确列门；同一组三种非零反馈在 raw 版本全部不适用。raw readout 的静态最大值为约 $3.3793\times10^6$，不是 1。这是不能把低通门授予 raw 实现的具体量化结果。

负对照也检测到真实方向错误：把影响矩阵行当列，产生的实际加权列正残差为 $0.3818871449925262$。另取 $D=1/2,L=2/5,\lambda=1/100,\gamma=1/200$，错误地令 $G=1$ 会得正余量 $0.095$；真实 $G=2$ 给余量 $-0.305$。它们否定错误准入推导，不将比较矩阵结论夸大为实际任务性能。

root 的 `MEMORY_REGENERATION_ZH.md` 已另外证明本有限有界 Lipschitz 记忆模型在强反馈下也有唯一不变 law；`MEMORY_REGENERATION_REVIEW_ZH.md` 独立核准了该证明。因而小增益失败没有留下这个有限类的定性唯一性空洞。本节门的作用是更直接的局部定量收缩与编辑偏移界；真正无限谱和实用混合速度仍须分别处理。

## 8. 来源与复现

| 文件 | SHA256 |
|---|---|
| `PROTOCOL.json` | `02eb3cfe4d63d9650b73ccbd8eb37bc105db6f44045439d0b1474e817797471c` |
| `admission.py` | `9bf28761f84546900aff5c05349c8b0825fed8ea263522639b8a653c4ae792ff` |
| `oracles.py` | `6ce3dd4b77b736ec89bc72955ac598f45eac783b0b73ba13c8ffafe87ed55524` |
| `qualify.py` | `785d5ed3468916ad6e14318a2df95ae62e76cfdba89a386e086d464086cbc64b` |
| `RESULTS.local.v1.json` | `a3bb1f1f5a29523e4deb3944bd4d1f9743943cb4667942f3000d75226a7ad75b` |

全部运行时源哈希与当前落盘文件匹配。复现入口是仓库根目录下 `python tools/hcsn/memory_feedback_20261229_r2/qualify.py`；入口使用新的 exclusive 版本结果，不覆盖首次记录。本轮只执行了上述一次科学资格。
