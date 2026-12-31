# 连续权重编辑的非 IID 校准、任意停止与下一轮保持风险

## 结论和本稿对象

固定父模型、主体、特征坐标与可编辑输出行以后，可以把保持风险的校准从固定样本数、独立同分布条件推进到相关和自适应数据流。下面给出一个对全部观察时刻、全部自适应编辑同时有效的矩阵上包络。它允许在查看结果后决定继续收集、提交编辑或停止，但控制的对象是历史条件分布的加权平均。下一轮输入分布需要额外的漂移约束，不能由任意停止保证自动获得。

本稿完整推导一个标量混合超鞅加有限球面覆盖的版本。它的维数常数较保守；已有 fixed-N IID 单边算子界继续保留，二者适用条件不同。没有新增模型调用、数组解码、随机模拟或数值求解，没有把现有 32 个拟合点或新 32 个比较点重新标成总体校准数据。

当前新 KL 实际结果在固定目标与拟合保护上通过，而新 32 个比较点的严格保持仍为 0/32。这个事实说明拟合保护、总体保持和未来分布保持需要各自的依据。本稿不改变那次实验的候选、阈值或数据用途；它补齐连续编辑下一步需要的统计合同。

## 1. 可预测采样和真正受控的矩阵

给定滤过 \((\mathcal F_i)_{i\ge0}\)，维数 \(d\ge1\)，以及 \(\mathcal F_i\)-可测特征 \(h_i\in\mathbb R^d\)。同一校准阶段使用固定的特征函数、父主体和物理坐标，假设已知

\[
\|h_i\|_2\le B\quad\text{几乎处处，对全部 }i.
\]

\(B\) 必须来自事先有效的支持或结构界。观测样本的最大值不能替代它。令 \(L=B^2\)。本节先假设 \(B>0\)；\(B=0\) 时所有矩阵及固定头编辑的特征作用均为零，另行直接处理。

取非负、可预测权重 \(a_i\in[0,1]\)，即 \(a_i\) 在观察第 \(i\) 项之前已经由 \(\mathcal F_{i-1}\) 确定。定义

\[
X_i=h_ih_i^\top,\qquad
\Sigma_i=\mathbb E[X_i\mid\mathcal F_{i-1}],
\]
\[
A_n=\sum_{i=1}^n a_i,\quad
V_n=\frac{L^2}{4}\sum_{i=1}^n a_i^2,
\]
\[
\widehat\Sigma_n=\frac{\sum_{i=1}^n a_iX_i}{A_n},\qquad
\overline\Sigma_n=\frac{\sum_{i=1}^n a_i\Sigma_i}{A_n},
\quad A_n>0.
\tag{1}
\]

\(\Sigma_i\) 可以随机、随过去变化，也不要求不同 \(\Sigma_i\) 交换；不要求 \(h_i\) 独立或同分布。它们满足 \(0\preceq X_i,\Sigma_i\preceq LI\)。

\(\overline\Sigma_n\) 是沿实际历史得到的条件分布混合矩阵。它一般不是一个固定总体的二阶矩，也一般不等于 \(\Sigma_{n+1}\)。权重 \(a_i\) 可用于在观察前选择任务或采样比例；看完 \(h_i\)、编辑成败或成本后删样本、改权重，不满足本稿的可预测条件。

## 2. 时间统一、编辑统一的 PSD 上包络

固定 \(\delta\in(0,1)\) 和 \(\rho>0\)，均在本校准阶段观察之前确定。定义

\[
b_n=
\sqrt{(V_n+\rho)
\left(2\log\frac{9^d}{\delta}
+\log\left(1+\frac{V_n}{\rho}\right)\right)},
\]
\[
\varepsilon_n=
\min\left\{L,\frac{2b_n}{A_n}\right\},
\qquad C_n=\widehat\Sigma_n+\varepsilon_nI .
\tag{2}
\]

**定理 1。** 在第 1 节条件下，以至少 \(1-\delta\) 的概率，对每一个 \(n\ge1\) 且 \(A_n>0\)，同时有

\[
-\varepsilon_nI\preceq
\overline\Sigma_n-\widehat\Sigma_n
\preceq\varepsilon_nI .
\tag{3}
\]

因而 \(\overline\Sigma_n\preceq C_n\)，且对于任意行数 \(k\)、任意矩阵 \(W\in\mathbb R^{k\times d}\)，同一事件同时给出

\[
\operatorname{tr}(W\overline\Sigma_nW^\top)
\le
\operatorname{tr}(WC_nW^\top).
\tag{4}
\]

特别地，可以使用任意 \(\mathcal F_n\)-可测编辑 \(W_n\)，并在任意几乎处处有限的停止时刻 \(\tau\)、\(A_\tau>0\) 时使用同一结论。无需为每次查看数据或更换 \(W_n\) 重新分配 \(\delta\)。

这不是对未知无限模型族逐一作并集。单个事件已经覆盖全部时刻的矩阵偏差，矩阵不等式随后逐路径蕴含所有 \(W\) 的二次型界。若停在 \(A_n=0\)，本稿不定义除法后的统计量。

### 2.1 条件有界变量的指数不等式

固定单位向量 \(u\)，令 \(U_i=(u^\top h_i)^2\in[0,L]\)。条件于 \(\mathcal F_{i-1}\)，其条件均值记作 \(m_i\)。对有界随机变量 \(U\in[0,L]\)，条件对数矩母函数

\[
\psi(t)=\log\mathbb E[e^{t(U-\mathbb E U)}]
\]

在零点的值及一阶导数为零；二阶导数为指数倾斜概率下的方差。减去区间中点的二阶矩至多 \(L^2/4\)，所以方差也至多 \(L^2/4\)。两次积分对全部实数 \(t\) 给出 \(\psi(t)\le t^2L^2/8\)。条件分布下应用完全相同的论证。

因此，对每个固定 \(\lambda\in\mathbb R\)，

\[
\mathbb E\!\left[
\exp\!\left(\lambda a_i(m_i-U_i)\right)
\mid\mathcal F_{i-1}\right]
\le \exp(\lambda^2a_i^2L^2/8).
\tag{5}
\]

这里使用了 \(a_i\) 的可预测性。令

\[
S_n(u)=\sum_{i=1}^n a_i(m_i-U_i)
=u^\top\left(\sum_{i=1}^n a_i(\Sigma_i-X_i)\right)u .
\]

由式 (5)，

\[
M_n^\lambda(u)=\exp\bigl(\lambda S_n(u)-\lambda^2V_n/2\bigr)
\]

是从 1 开始的非负超鞅。\(V_n\) 允许随机，因为其每一个新增项在相应一步前可测；这里没有把随机方差当成固定 \(n\) 后任意优化的常数。

### 2.2 高斯混合与任意时刻控制

以固定的 \(N(0,1/\rho)\) 概率密度混合 \(\lambda\)。非负积分与条件期望可交换，故混合后仍是非负超鞅，且直接配方积分得到

\[
M_n(u)
=
\sqrt{\frac{\rho}{\rho+V_n}}\,
\exp\left(\frac{S_n(u)^2}{2(\rho+V_n)}\right).
\tag{6}
\]

其初值为 1。对任何 \(\alpha\in(0,1)\)，令 \(T\) 是第一次 \(M_n(u)\ge1/\alpha\) 的时刻。对任意固定整数 \(N\)，有界停止的超鞅性质给
\(\mathbb E M_{T\wedge N}(u)\le1\)，而在 \(T\le N\) 上该随机变量至少 \(1/\alpha\)。因此
\(\Pr(T\le N)\le\alpha\)，再令 \(N\to\infty\) 得

\[
\Pr\{\exists n: M_n(u)\ge1/\alpha\}\le\alpha.
\]

取对数并整理，便得到以至少 \(1-\alpha\) 的概率，对全部 \(n\) 同时成立

\[
|S_n(u)|<
\sqrt{(V_n+\rho)
\left(2\log\frac1\alpha+
\log\left(1+\frac{V_n}{\rho}\right)\right)}.
\tag{7}
\]

可以把严格小于放宽为小于等于。式 (6) 本身已含正负两侧，式 (7) 不再额外收取一个没有使用的两尾因子。

### 2.3 从有限球面覆盖到全部参数方向

在单位球面固定一个 \(1/4\)-net \(\mathcal N\)，满足 \(|\mathcal N|\le9^d\)。其存在性可由极大 \(1/4\)-分离集合证明：以各中心作半径 \(1/8\) 的不交球，均包含在半径 \(9/8\) 球内；体积比较给个数至多 \(9^d\)，极大性给覆盖。

对每个 \(u\in\mathcal N\)，将式 (7) 的失败概率取为 \(\alpha=\delta/9^d\)，有限并集即得同一事件上对全部 net 方向、全部时刻有 \(|S_n(u)|\le b_n\)。

任意实对称矩阵 \(E\) 取单位向量 \(v\) 使
\(|v^\top Ev|=\|E\|_{\rm op}\)，再选 \(\|u-v\|\le1/4\)。因为

\[
|v^\top Ev-u^\top Eu|
\le
\|(v-u)^\top E v\|+
\|u^\top E(v-u)\|
\le \tfrac12\|E\|_{\rm op},
\]

所以

\[
\|E\|_{\rm op}\le2\max_{u\in\mathcal N}|u^\top Eu|.
\tag{8}
\]

将 \(E=\sum_i a_i(\Sigma_i-X_i)\) 代入并除以 \(A_n\)，得到 \(2b_n/A_n\) 的双边谱界。同时，式 (1) 两个加权平均都介于 \(0\) 和 \(LI\) 之间，确定性地有
\(\|\overline\Sigma_n-\widehat\Sigma_n\|_{\rm op}\le L\)，故可取式 (2) 的最小值。对称矩阵谱界等价于式 (3)。式 (4) 由正半定次序及迹的非负性得到。证毕。

\(\mathcal N\) 仅用于证明；实现式 (2) 不需要枚举 \(9^d\) 个方向。但对数中的 \(d\log9\) 仍是真实的统计保守性，不能因为不枚举而从界中删去。

## 3. 固定主体的保持风险及自适应 \(W\) 的语义

设第 \(i\) 次采样的合法前缀条件分布为概率核 \(\mu_i(\cdot\mid\mathcal F_{i-1})\)，\(h_i=h(x_i)\)，其中 \(h\) 固定。父 logits 为固定函数 \(\ell(x)\)，温度 \(\tau>0\) 固定，只允许修改 \(k\) 个 untied head 行，且至少一个真实词表行保持不变。权重增量为 \(W\)，在完整词表中的 logit 增量是 \(\operatorname{pad}(Wh(x))\)。

把全部未编辑行合并为一个位移为零的 outside 组。令

\[
Q_k=I_k-\frac{\mathbf1\mathbf1^\top}{k+1}\succ0 .
\tag{9}
\]

对 \(d_x=Wh(x)\)，完整 logit 增量的振幅等于 \((d_x,0)\) 的振幅。减去这 \(k+1\) 个数的共同均值不改变振幅，中心化平方范数为 \(d_x^\top Q_kd_x\)。任意两个中心化坐标的差平方至多两倍总平方和。利用对数配分函数的二阶积分式可得

\[
D_{\rm KL}\!\left(
\operatorname{softmax}(\ell/\tau)
\big\|
\operatorname{softmax}((\ell+\operatorname{pad}d_x)/\tau)
\right)
\le
\frac{\operatorname{osc}(d_x,0)^2}{8\tau^2}
\le
\frac{d_x^\top Q_kd_x}{4\tau^2}.
\tag{10}
\]

定义路径上的历史条件混合风险

\[
\overline{\mathcal R}_n(W;\omega)
=
\frac1{A_n(\omega)}
\sum_{i=1}^n a_i(\omega)
\int
D_{\rm KL}(p(\cdot\mid x)\|q_W(\cdot\mid x))
\,\mu_i(dx\mid\mathcal F_{i-1})(\omega).
\tag{11}
\]

这里先固定当前路径上的矩阵 \(W\)，再对已经指定的条件概率核积分。因此，可以在定理 1 的统一事件中代入观测后选出的 \(W_n(\omega)\)，得到

\[
\boxed{
\overline{\mathcal R}_n(W_n)
\le
\frac{\operatorname{tr}(Q_kW_nC_nW_n^\top)}
{4\tau^2}
\quad\text{对全部 }n\text{ 同时成立}.
}
\tag{12}
\]

**不可混淆的条件期望。** 式 (11) 代入 \(W_n\) 后，一般不等于
\(\sum_i a_i\mathbb E[\mathrm{KL}(p\|q_{W_n})\mid\mathcal F_{i-1}]/A_n\)。
后一个式子还对当时尚未确定的随机 \(W_n\) 积分，前一个式子评价的是最终选定矩阵在历史条件分布混合上的风险。本稿只声称前者，并由同时覆盖全部 \(W\) 的矩阵事件证明它。

式 (12) 使用累计编辑相对同一个父模型的 \(W_n\)。连续改变父主体、tokenizer、head tying 或特征坐标会改变对象，不能只更新一个版本字符串后复用旧矩阵。

## 4. 下一轮与未来序列：需要额外漂移条件

假设下一次要部署的前缀分布是 \(\mathcal F_n\)-可测概率核 \(\nu_n\)，其特征二阶矩为

\[
\Sigma_n^+=\int h(x)h(x)^\top\nu_n(dx).
\]

若另有一个可验证的 \(\mathcal F_n\)-可测矩阵 \(D_n\succeq0\)，满足

\[
\Sigma_n^+\preceq\overline\Sigma_n+D_n
\quad\text{对所有待采用时刻成立},
\tag{13}
\]

则在定理 1 的同一事件上

\[
\Sigma_n^+\preceq C_n+D_n,\qquad
\mathcal R_{\nu_n}(W_n)
\le
\frac{\operatorname{tr}\{Q_kW_n(C_n+D_n)W_n^\top\}}
{4\tau^2}.
\tag{14}
\]

在这种部署顺序下 \(W_n,\nu_n\) 已由 \(\mathcal F_n\) 确定，式 (14) 才可解释为下一步条件风险的上界。式 (13) 是额外实质性前提，不是本稿校准界推导出来的事实。若它另以失败概率 \(\delta_D\) 成立，则与本稿事件取交后总失败概率至多 \(\delta+\delta_D\)，无需事件独立。

另一个可用的充分条件是：若部署核 \(\nu_n\) 相对混合核
\(\overline\mu_n=A_n^{-1}\sum_i a_i\mu_i\) 的密度比有已知上界
\(d\nu_n/d\overline\mu_n\le\kappa_n\)，则逐方向积分给
\(\Sigma_n^+\preceq\kappa_n\overline\Sigma_n\preceq\kappa_n C_n\)。
这同样需要实际来源条件；本稿没有为现有前缀提供密度比。

### 4.1 没有漂移条件就无法保证下一轮：精确反例

取 \(d=2,B=1\)，前 \(n\) 次特征确定为 \(e_1\)，下一步特征确定为 \(e_2\)。于是
\(\widehat\Sigma_n=\overline\Sigma_n=e_1e_1^\top\)，即使其估计误差精确为零，也不能推出下一步二阶矩 \(e_2e_2^\top\) 的上界为它。

令父两个 token 的 logits 均为零，只编辑第一行 \(w=(0,t)\)。过去每个前缀的 logits 与分布都不变。下一步父分布为 \((1/2,1/2)\)，编辑增量为 \((t,0)\)，直接计算

\[
D_{\rm KL}(p\|q)
=\log\frac{1+e^t}{2}-\frac t2
=\log\cosh(t/2)>0\quad(t\ne0).
\tag{15}
\]

它随 \(|t|\) 可以任意增大。该反例不否定带 \(LI\) 范数惩罚的保守界；它否定的是从历史零损失或无限精确的历史校准自动推出未来零损失。

任意停止、更多过去数据和去中心化合并都不能增加未观察方向的信息。需要实际的覆盖、漂移、支持或结构条件。

### 4.2 有限序列的分布仍需固定

若要给长度上限 \(T\) 的父/编辑随机序列风险，须在父模型实际前缀分布上逐时刻应用 KL 链式法则。可另对这些时间边际二阶矩的和给出有效上包络，再代入式 (10)。历史条件混合核 \(\overline\mu_n\) 并不因为写成“online”就自动成为这些时间边际。

EOS 后共同吸收、temperature 和支持需保持原合同。小 softmax KL 不保证 greedy 字符串或任务收益保持；后者仍须实际 margin、停止和任务成本验收。

## 5. 可预测权重、停止与多版本连续编辑

### 5.1 允许改变什么

同一个统一事件允许在当前观察历史后任意选择累计 \(W_n\)、目标矩阵、线性保护约束或停止时刻；仍然固定本阶段的 \(h,B,d,\rho,\delta\) 和概率语义。权重 \(a_i\) 可以随过去自适应改变，但必须在第 \(i\) 项观测之前确定。

若 \(\rho\) 从数据中任意选择，式 (6) 不再是该预先固定混合。一个合法替代是观察前列出可数候选 \(\rho_j\) 和正权重 \(\pi_j\)、\(\sum_j\pi_j\le1\)，为第 \(j\) 个界用失败预算 \(\delta\pi_j\)。联合事件成立后才能选择其中任意一个界。这会付出相应对数项，不能免费调优。

### 5.2 主体变更和重新开始的置信预算

若确需更换主体或特征函数，可使用预先分配的阶段预算
\(\delta_e=\delta/[e(e+1)]\)，\(e=1,2,\ldots\)。第 \(e\) 阶段开始时固定其新的对象与支持界，条件于阶段开始之前的全部历史，对其后序列重新证明第 1 节条件。条件失败概率至多 \(\delta_e\)，再取并集给整个过程总失败概率至多 \(\delta\)。

阶段何时开始可以自适应；成立的关键是每个阶段条件于起点历史后仍满足其采样、可预测性和支持条件。不能反复重启并让每个阶段都无成本享有完整 \(\delta\)。已经完全曝光的历史特征也不能通过重命名阶段获得新的未见样本身份；如果它们在阶段开始时已经已知，其条件概率核就反映这一事实。

固定主体、仅头累计编辑且参考父模型未变时，可以继续使用原阶段对全部 \(W\) 的统一事件，无需为了每次改头重新收取置信预算。不过采样分布受先前编辑影响时，\(\Sigma_i\) 随之变化，结论仍是式 (1) 的条件平均，未来部署仍需式 (13) 或其他有效桥接。

### 5.3 并发到达和样本保留

多 owner 数据可以有相关性，本定理没有要求 owner 独立。但必须明确全局观察顺序和滤过。按完成速度筛选作业、忽略超时、丢弃失败输入或只保留对当前编辑有利的结果，可能改变条件核并破坏事先声明的权重规则。

完整的顺序合同应在观察前写明：样本/任务身份、选择与权重、特征父版本、完成/失败/缺失处理，以及什么信息在 \(\mathcal F_{i-1}\) 中可见。一个 job 的哈希或正常终态只证明计算来源和完成，不证明其统计采样条件。

## 6. 与 Hepta Cell 共同恢复的关系

对于固定时刻的风险度量 \(C_n\) 或 \(C_n+D_n\)，已有保护 Gramian 与最小加权范数恢复公式仍可使用。条件是该时刻所有 owner 使用同一个父版本、物理坐标、样本顺序、权重、置信参数和漂移对象。矩阵界不会把全局耦合目标变成独立的局部最优权重。

特别地，

\[
\widehat\Sigma_n=A_n^{-1}\sum_i a_i h_ih_i^\top
\]

包含不同物理块之间的交叉项。若 \(h_i\) 按 owner 分块，直接丢掉交叉项一般不再是同一风险。可以使用现有低秩共同求解，或使用已经证明为上包络的 block diagonal 替代并承担保守性。异步到达不授权混合不同版本的局部统计。

若全部有正权重的校准特征同时进入硬保护且 \(Wh_i=0\)，则

\[
\operatorname{tr}(Q_kW\widehat\Sigma_nW^\top)=0,
\]
\[
\operatorname{tr}(Q_kWC_nW^\top)
=\varepsilon_n\operatorname{tr}(Q_kWW^\top).
\tag{16}
\]

因此时间统一保证本身不产生一个新的经验最优编辑方向。若端点已固定、所有行具有共同的保护和目标约束，改变一个固定正定行度量 \(Q_k\) 也不改变同一列度量下的最小恢复方向。新增方向必须来自未被全部硬保护湮灭的校准几何、漂移代价、不同目标或不同可编辑族；不能通过再次运行同一个退化求解声称升级。

实现式 (2) 不需要枚举球面 net，但获取特征、更新二阶统计、矩阵求解、跨 owner 传输、版本绑定和误差包围仍有真实成本。该定理没有证明分布式路径比单机快，也没有证明 HIA 原生后端比强 Python/BLAS 基线快。

## 7. 有限精度如何进入结论

本稿的统计对象首先是精确实数或按协议明确解释的实际存储特征。若实际存储特征本身满足一个已证明的支持界，可直接把这些存储值的数学实数解释作为 \(h_i\)。不能将精确 LayerNorm 的范围界直接赋给未分析的浮点实现。

若实现得到对称矩阵 \(\widetilde\Sigma_n\)，并有同时有效的误差包围

\[
\|\widetilde\Sigma_n-\widehat\Sigma_n\|_{\rm op}\le\zeta_n,
\]

则将 \(C_n\) 替换成
\(\widetilde\Sigma_n+(\varepsilon_n+\zeta_n)I\) 即仍有效。计算对数、平方根与除法时，输出的 \(\varepsilon_n\) 必须向外不小于数学公式；需要 cap 时必须保证另一个确定上界 \(L\) 也有效。

实际存储 \(W_n\) 可以代入统一矩阵界，但存储后的端点、硬保护和最优性仍须分别验证。若原生完整 logit 增量为
\(\operatorname{pad}(W_nh)+e\)，且相应风险分布下有有效
\(\{\mathbb E[\operatorname{osc}(e)^2]\}^{1/2}\le\eta_n\)，则三角不等式和二次均值给

\[
\mathcal R_{\rm native}(W_n)
\le
\frac{\left(\sqrt{2\,\operatorname{tr}(Q_kW_nCW_n^\top)}
+\eta_n\right)^2}{8\tau^2},
\tag{17}
\]

其中 \(C\) 是覆盖该分布二阶矩的有效上包络。这里的概率仍是对原生有限 logits 应用数学 softmax 后的分布；原生 softmax/log 数值的误差需要另计。误差条件要覆盖采用后的实际 \(W_n\)，或者已经对整个候选族统一成立。样本上的最大残差不能冒充该条件。

## 8. 维数代价与现有小样本结果

取全部 \(a_i=1\)、\(\rho=L^2/4\)，则式 (2) 简化为

\[
\frac{\varepsilon_n}{L}
=
\min\left\{
1,\frac{\sqrt{(n+1)\{2d\log9+2\log(1/\delta)+\log(n+1)\}}}{n}
\right\}.
\tag{18}
\]

它随 \(n\to\infty\) 收缩，固定 \(d,\delta\) 下为
\(O(\sqrt{(d+\log n)/n})\)。这是所给公式的上界阶，不是最优样本复杂度或必要下界。

在 \(d=128,n=32,\delta=0.05\) 的符号代入中，因为 \(\log9>2\)，未 cap 部分已经大于 1，故此保守版本只给确定性 \(\varepsilon_n=L\)。这个结论可以由不等式直接判断，无需把一次公式评价包装成实验。

已有 fixed-N IID V2 的维数依赖更好，不能宣称本稿在那个适用域更紧。更精细的矩阵超鞅或内在时间拼接有望改善常数，但需要独立核对其非交换与随机条件矩阵假设；不在本稿中把未读定理或未完成推导当作结果。本稿完成的是完整的相关数据流、任意停止和自适应 \(W\) 合同，实际有效性与样本规模仍应据此评估。

## 9. 来源与当前完成度

本稿已完整阅读并按固定 Git 内容核对以下仓内文稿：

- population_pareto_hia_math_v1/POPULATION_RETENTION_RISK_AND_PROTECTED_GRAMIAN_V1_ZH.md，Git blob 50ecc2b635213e7e0a6c59a51e40dbb56363fec1：固定-N IID 包络、适应选择与共同恢复。
- unit_margin_and_population_math_v2/population_operator_bound_v2/POPULATION_OPERATOR_BOUND_V2_ZH.md，Git blob 3c616a115b7fc6459667261fcb57cc06309d73cf：固定-N IID 单边算子改进。
- outside_risk_refinement_v1/OUTSIDE_GROUP_CENTERED_RISK_REFINEMENT_V1_ZH.md，Git blob 92526b76f82107baa8be3b36498bbd040ac5d6a2：outside 组和三行中心化风险，本稿式 (9) 写出一般 \(k\)。
- layernorm_all_prefix_kl_v1/LAYERNORM_ALL_PREFIX_KL_INDEPENDENT_PROOF_V1_ZH.md，Git blob 5d14a956d08cbdda4401e9c11d6fa8fa652d373c：结构支持与原生误差范围。
- kl_actual_compare_v1/README_ZH.md、科学记录与独立审阅，固定提交 cd22ed74ebb6943f146a3e62225a9d8e825d9a96：新比较数据和严格保持失败的实际上下文。

这些文稿都位于 research/pft_stable_transport_20261230_9712/。本稿保留它们各自的条件和原实验用途。

高斯混合与时间统一置信序列属于已有顺序推断方法，不主张为新的概率基础定理。出版依据为 S. R. Howard、A. Ramdas、J. McAuliffe、J. Sekhon，Time-uniform, nonparametric, nonasymptotic confidence sequences，The Annals of Statistics 49(2), 1055–1080 (2021)，DOI [10.1214/20-AOS1991](https://doi.org/10.1214/20-AOS1991)。已核[作者出版页](https://www.stevehoward.org/)与出版元信息；本轮全文入口读取受阻，故本稿给出所用标量混合、最大不等式和球面覆盖的完整自含证明，没有声称逐页审读该论文。

当前状态：主推导完成，独立审阅另行记录；科学调用为零。下一实际阶段应冻结一个明确的校准采样与部署分布合同、支持界和漂移来源，再决定是否运行。已曝光的比较集继续保留原身份。现有全模型逆问题、真实未见任务质量、跨 owner 效率与 HIA 完整性能 blocker 不因本文发布而自动关闭。
