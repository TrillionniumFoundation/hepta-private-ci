# 累计物理预算协议与绕过固定特征 head 半径阻碍的条件

本稿给出累计物理预算协议、绕过固定特征 head 障碍的必要条件与 rank-1 局部可达性，并用公开合成图检验 body 编辑机制。第 6、7 节补充真实 Laya 固定材料的数值诊断和精确必要比较；实际候选与原生回放按独立冻结协议记录。

## 1. 内层应求累计坐标，而不是不断重置步长球

沿用 `GELU_LOWRANK_THEORY_ZH.md` 的物理坐标 \(u=(\operatorname{vec}C,c)\)，原点固定为同一原模型。当前点 u 的输出与解析 Jacobian 为 F(u)、J(u)，组规范与质量均冻结。局部内解变量是累计新点 v：
\[
\min_{v\in K}\ \tfrac12\|Jv-[y-F(u)+Ju]\|^2+\tfrac\lambda2\|v\|^2,\qquad\lambda>0.\tag{1}
\]
这里 F,y,J 已按同一候选组居中，并乘入每候选质量平方根。K 是声明的累计 body、head、joint 物理预算集合。

`solve_shared_scorer` 可把每组 J 当作候选特征、把 \(y-F(u)+Ju\) 当作绝对目标、prior=0，再使用同一组质量和 lambda。该模块的 `group_weights` 是每组质量 \(a_g\)，不是每候选质量 \(q_g=a_g/7\)。若限制 body-only/head-only 的坐标切片，且 inactive 坐标始终为 0，上式直接成立；若固定 inactive 坐标非零，只加 \(J_{active}u_{active}\)，不能重复加固定部分。

单一 radius 内解只约束相应欧氏/物理联合球。若协议还声明独立 body cap 和 head cap，需要分别保证候选满足；不能从一个 joint cap 推导两个更小的单层 cap。完整 QR 的数值正交误差仍需物理重验。

### 固定有限回溯与全局正则

令 d=v−u，候选 \(u_\tau=u+\tau d\)，\(\tau\in\{1,1/2,1/4,\ldots\}\) 的最大回溯次数预先固定。若 u、v 都在 K 中，而 K 是这些凸范数球的交集，则整条理想线段保持可行。

令 \(r=y-F(u)\)，局部全局目标的预测下降是
\[
D(\tau)=\tau(r^TJd-\lambda u^Td)
-\tfrac{\tau^2}{2}(\|Jd\|^2+\lambda\|d\|^2).\tag{2}
\]
省略 \(-\lambda u^Td\) 会把累计正则误作每步 ridge。若 `remainder_bounds(u,d)` 按组质量聚合为 E(d)，其齐次二次结构给出 E(τd)=τ²E(d)，从而真实累计目标下降至少
\[
D(\tau)-\tau^2\|r-\tau Jd\|E(d)-\tfrac{\tau^4}{2}E(d)^2.\tag{3}
\]
可用完整非线性目标实算下降作为接受门，并报告 (3) 是否给出正的保守下界。二者含义不同；本次 finite graph 的实算下降不等于未见质量通过。

若局部凸二次模型严格改善，则 \(\nabla\mathcal J(u)^Td<0\)；对精确连续模型，充分小正 τ 会下降。证明：模型与真实目标在 u 处有相同一阶导数，且模型凸，所以从严格模型改善得到负方向导数；Taylor 余项为二阶。F32 存储是离散映射，小 τ 可能全部回到旧参数，因此不能承诺无限回退总能找到非零可接受存储更新。有限回溯失败应报告拒绝或未判定。

### 实际旧球心

存储后的增量若按 \(B_s(A_{new,s}-A_{old,s})\) 计算，是相对 cast 后旧基线。以原模型为球心时，需要额外加上 \(W_{old,s}-W_{old}\)，head 同理，优先直接计算原球心到新存储参数的物理差。已知漂移范数上界 e 时，\(\|\Delta W_{cast}\|+e\le\rho\) 是保守充分验门。联合预算也要使用两层漂移的联合范数。对本来就是同种 F32 的基线，cast 漂移为零，但仍应验证绑定而不是猜测。

## 2. 任意旧 head 分离见证给出的必要 body 半径

将所有 target−competitor 差分写成矩阵 T，原 raw 分数为 f0。对非负约束权重 \(\alpha\ge0\)，定义签名样本权重 \(s=T^T\alpha\)，每组权重之和为 0。设要求间隔 m，
\[
N=\alpha^T(m\mathbf1-Tf_0)>0,\qquad
v=\sum_i s_i u_i.
\]
固定特征时，head 半径 \(\rho_h\) 至多贡献 \(\rho_h\|v\|\)。若 \(N>\rho_h\|v\|\)，该见证排除 head-only。

body 编辑 C 的四通道累计变化记作
\[
d_s(C)=\sum_i s_i[\phi(z_i+Q_bCa_i)-\phi(z_i)].
\]
全部间隔约束若同时满足，则必有
\[
N\le v^T\Delta w+(w_{0,4}+\Delta w_4)^Td_s(C).\tag{4}
\]
定义 \(K_s=\sum_i|s_i|\|a_i\|\)。由 GELU 的全局一阶常数 g，任意 \(\|C\|_F\le\rho_b\)、\(\|\Delta w\|\le\rho_h\) 满足
\[
N\le \rho_h\|v\|+gK_s(\|w_{0,4}\|+\rho_h)\rho_b.\tag{5}
\]
因此正分母时，
\[
\rho_b\ge
\frac{[N-\rho_h\|v\|]_+}{gK_s(\|w_{0,4}\|+\rho_h)}.\tag{6}
\]
若分母为 0 而分子为正，在此声明的图与预算下无法绕过见证。该下界是必要条件，不是可行性充分条件。

### 导数给出的更强局部结构与全步幅必要界

定义聚合 body 梯度与二阶系数
\[
G_s=\sum_i s_i Q_b^T[w_{0,4}\odot\phi'(z_i)]a_i^T,
\quad R_s=\tfrac12\kappa\|w_{0,4}\|_\infty\sum_i|s_i|\|a_i\|^2.
\]
逐样本联合余项相加得对任意有限预算都有效的必要条件
\[
N\le \rho_h\|v\|+
(\|G_s\|_F+gK_s\rho_h)\rho_b+R_s\rho_b^2.\tag{7}
\]
设 \(\Delta=N-\rho_h\|v\|>0\)、\(a=\|G_s\|_F+gK_s\rho_h\)。当 Rs>0 时，
\[
\rho_b\ge\frac{2\Delta}{a+\sqrt{a^2+4R_s\Delta}}.\tag{8}
\]
Rs=0、a>0 时为 Δ/a；两者均为 0 时不可行。这利用了导数方向信息，但仍不需要把完整问题误认成凸问题。

若 Gs 非零，一条单位 rank-1 方向 \(D=xy^T\) 就能取得正的一阶贡献；令 x,y 为 Gs 的最大奇异向量时，贡献为 \(\sigma_{max}(G_s)\)。不限制矩阵 rank 的最佳单位方向为 Gs/||Gs||F，贡献为 ||Gs||F。若 Gs=0，在当前固定 head 下没有 body 的一阶见证逃逸，必须依赖二阶曲率或联合 head/body 交叉，不能由“B 满秩”直接推断一阶可解。

对一个已选且可行的 head 更新，令新 head 为 w，尚需穿过的见证差为 \(\Delta=N-v^T\Delta w>0\)。使用该 w 重算 Gs，选单位方向 D，记 aD=<Gs,D>，
\[
R_D=\tfrac12\kappa\|w_4\|_\infty\sum_i|s_i|\|Da_i\|^2.
\]
若某个 \(0<t\le\rho_b\) 满足 \(a_Dt-R_Dt^2\ge\Delta\)，则此实际有限 body 步足以穿过**该聚合分离面**。它不保证每一个 target−competitor 约束同时成立。对全部约束的充分验门可逐对检查：当前 margin + 线性 margin 变化 − 两个样本余项之和至少为要求间隔，或直接计算固定图的全部实际 margin。

## 3. 一个 rank-1 body 家族即可局部控制相对 logits 的充分条件

这里给出比“增加 84 个 body 坐标”更具体的可行结构。假设 H1 满行秩 N，V 覆盖其行空间，因此 \(A_{obs}=H_1V\) 满行秩。固定 head，令
\[
q_i=Q_b^T[w_4\odot\phi'(z_i)]\in\mathbb R^k.
\]
先假设所有 qi 非零。有限个超平面 \(\{\xi:q_i^T\xi=0\}\) 不覆盖整个 \(\mathbb R^k\)，所以存在单位向量 ξ，使所有 \(\ell_i=q_i^T\xi\ne0\)。只允许
\[
C=\xi t^T,\qquad t\in\mathbb R^r,\qquad\|C\|_F=\|t\|.\tag{9}
\]
其物理层更新 \(Q_b\xi t^TV^T\) 的 rank 至多 1，但 raw score Jacobian 是
\[
J_\xi=\operatorname{diag}(\ell_i)A_{obs}.\tag{10}
\]
故 Jξ 满行秩 N。本次若严格满足这些条件，至多 42 个输入侧坐标即可局部控制全部 42 个 raw logits；组公共 gauge 去掉后为 36 个独立相对输出。这里是一个固定 ξ、可变 t 的 rank-1 家族，不是声称一条固定的一维射线能满足 36 个任意独立目标。

若部分 qi 为零，设组 g 内非零数量为 sg。只要选 ξ 不与其余 qi 正交，组居中 Jacobian 的秩为 \(\sum_g\min(s_g,6)\)。证明：H1 满行秩允许任意指定 active 行的 raw 线性变化；投影一个只支撑 sg 个坐标的子空间，sg<7 时无非零公共常量落在其中，故秩 sg；sg=7 时只丢掉公共一维。因此每组至多一个零 qi 仍足以控制全部相对输出。

**数值稳定性不可省略。** 所有 qi 非零时，raw Jacobian 最小奇异值至少
\(\min_i|\ell_i|\,\sigma_{min}(A_{obs})\)。即使数学上满秩，这两个量都可能任意小。仅有 H1 的数值 rank=42 和 B 的 rank=2，不足以证明真实图存在可用小预算方向。

### 定量局部可达性

取组内零和空间的正交 contrast 矩阵 P，令 \(F(t)=P f(\xi t^T)\)。设当前 t=0 的 J=DF(0) 满行秩，\(\sigma=\sigma_{min}(J)>0\)，区域内 Jacobian Lipschitz 常数为 L。若目标相对变化 d 满足
\[
\|d\|\le\sigma^2/(4L),\qquad
\rho_b\ge2\|d\|/\sigma,\tag{11}
\]
且相应球内区域条件成立，则存在 rank-1 body 编辑使 F(t)−F(0)=d 且 ||t||≤ρb。L=0 时恢复线性情形，直接用右逆即可。

**证明。** 令 K=J†，JK=I、||K||=1/σ，限制 t=Kx。写 \(F(Kx)-F(0)=x+R(x)\)，有 ||R(x)||≤L||x||²/(2σ²)。在 ||x||≤2||d|| 的闭球上，映射 x↦d−R(x) 把球送回球内，且 Lipschitz 常数至多 2L||d||/σ²≤1/2。Banach 不动点给出解，||t||≤||K||·2||d||。该解唯一性只在选定右逆 chart 的这个球内成立，不是全部参数或全局解唯一。证毕。

有限质量可通过正交 contrast 后的正权重缩放处理，但 σ、L、d 的范数必须使用同一缩放。若部分组质量为零，不可用相应加权 map 的满行秩推断那些组也受控制。

## 4. 同结构反例：10% head 球失败，rank-1 body 在预算内成功

这是公开构造，**不是 Laya 数据**。取 6 组七候选、d=768、N=42，h_i 为前 42 个标准基向量。这些 h 可由一套固定 LayerNorm 对相应标准基输入产生：beta=1/d，gamma 等于该输入方差加 epsilon 的平方根。B 的两列为四维中的前两个标准基，A0=0，head w0=e1。

每组目标槽位取 0。只让第一 pre-GELU 通道在目标处为 −ε，竞争者为 0；其他通道全为 0，ε=0.01。固定 base 第一行的对应输入坐标即可实现该图。

**head-only 必须至少移动 1。** 任意 head 更新范数小于 1，第一系数仍为正，所以目标分数负、竞争者分数 0；不能达到零间隔。半径 1 可将第一系数置零达到并列。因此 ρ=0.1，即 head prior 范数的 10%，严格不足。

**body-only 最小零间隔半径为 \(6\epsilon/\sqrt7\)。** 每组第一通道的变化取：目标 \(6\epsilon/7\)，六个竞争者各 \(-\epsilon/7\)。全部新值相同，六组总物理范数为 \(6\epsilon/\sqrt7\)。物理矩阵仅一行非零，rank=1。

最小性证明：任何更小候选均在 0.1 球内，各 pre-GELU 位于 [−0.11,0.1]；该区间 \(\phi'(x)\ge1/2-0.22/\sqrt{2\pi}>0\)，故 GELU 排序等于 pre-GELU 排序。每组必要条件为 dt−dj≥ε。相加全部 36 个约束，系数向量每组为 (6,−1,…,−1)，Cauchy–Schwarz 给出总范数至少 \(36\epsilon/\sqrt{6\cdot42}=6\epsilon/\sqrt7\)。上述构造达到等号。第二个 body 通道被固定 head 忽略，只增加范数。

将此 rank-1 更新放大 1.1 倍，每组 target 的 pre-GELU 严格大于竞争者 0.001，仍在单调区间；总 body 范数约 0.02495，小于同一 0.1 累计预算。head 不动，六组全部目标严格第一。这证明声明的 body 子空间确实可能绕过 head-only 半径阻碍，而不是把原 head 预算扩大。

该构造没有验证真实 Laya 的 qi、σ、L、body 所需预算或保护集，也没有获得目标 0.9 概率、未见泛化或 native F32 资格。

## 5. 独立检查与真实图仍需核对的信息

`body_escape_independent_checks.py` 只使用该公开构造，检查 head 必要半径、rank-1 body 的最小零间隔解与严格解、contrast Jacobian、见证必要界及右逆固定点的局部可达条件。结果在 `body_escape_independent_results.json`，不使用私有 alpha 或历史标签。

真实图的最低有用诊断是：z4 来源与 H3 绑定、每样本 qi、预先指定 ξ 的 ell_i、相对 Jacobian 的小奇异方向、同一物理预算的余项与存储误差。这些决定是否存在稳定 body 方向；满秩或有限训练下降本身不关闭未见质量与运行效率的阻塞。

公开构造的独立检查已 **20/20** 通过；没有读取私有输入、模型或已丢失见证。其 rank-1 局部反解使用右逆固定点迭代，结果记录在对应 JSON 中。

## 6. 恢复后真实材料的只读诊断

新 GELU 输入 SHA-256 为 `e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592`。`real_body_direction_diagnostics.py` 对其做代数诊断；不优化候选，不修改冻结协议或执行 native 前向。该脚本使用主代理重新运行得到的新 alpha，SHA-256 为 `a494c8b0394e97e7c676b15ae687800111d207a7f8c8fc90d1b467e018839001`，没有冒称恢复了旧 `2547…` 字节。分组及 target 映射与原输入重新对齐。

固定 ξ=(1,0)，没有按结果搜索方向。H1 的数值条件数约 22575.10，B 约 9.37；qi 投影最小绝对值约 0.00305367。36×42 的 rank-1 相对 Jacobian 数值 rank 为 36，最小奇异值约 \(2.56568\times10^{-5}\)，条件数约 2416.64。**这不是精确正秩证明或严格奇异值下界。**

全局导数界给 L≈8.92487，式 (11) 的普通浮点充分目标邻域仅约 \(1.84392\times10^{-11}\)。因此局部可控结构成立的数值迹象不能用来保证本轮大幅目标差可达；病态性与保守曲率界仍有实质影响。

冻结 GELU 协议使用归一化坐标 \(C=S_bu_b,c=S_hu_h\)，\(S_b=1.4272042766125614\)、\(S_h=0.4164939674080408\)，约束累计 ||u||≤R，没有额外更紧的独立 block cap。因此可以用外包矩形 \(\rho_b=S_bR,\rho_h=S_hR\) 作必要条件；矩形已不可能时，其内的联合球也不可能。这里的预算容差施加于归一化 R，不应与前一共享头实验的物理范数绝对容差混同。

## 7. 无需 alpha 的精确必要不等式：五个区域被排除

`exact_anchored_body_bound.py` 从 36 个 target−competitor 约束中选取一个，再用精确 Fraction 重新计算所需 margin 增益 N。选择过程可用浮点，证明不依赖其最优性；任何已选约束均可作必要条件。

令该对的基线特征差为 v，H1 为 ht、hc，基线 head 为 wref。计算精确有理数上界 \(U_v\ge\|v\|\)、\(K\ge\|h_t\|+\|h_c\|\)、\(U_w\ge\|w_{ref,4}\|\)。平方根上界使用 96 位二进制小数，且以整数平方再次核对，不依赖浮点 sqrt 的方向。

解析上 \(|\phi'|<5/4\)：\(\Phi\le1\)、\(\sup_x|x\varphi(x)|=1/\sqrt{2\pi e}<1/4\)，后者来自 \(\pi>3,e>8/3\)。于是任何允许的四行物理 body 更新（甚至不限制 B 列空间）及 head 更新都必须满足
\[
N\le \rho_h U_v+\tfrac54 K(U_w+\rho_h)\rho_b.\tag{12}
\]
原存储 LoRA 的实数有效 head 与 F64 合并 prior 的 L1 漂移 \(2.681020214319839\times10^{-16}\) 以精确有理数加入 head 半径。预算按冻结协议的 R+atol+rtol·R 数值逐项解释为 dyadic 数；严格比较无需开平方或求解 QP。

所选约束需增益 N≈0.19509266492093327。下表数值仅为精确比较的显示：

| 家族 | 归一化半径 | 允许增益上界 | 全部历史零间隔目标的结论 |
| --- | ---: | ---: | --- |
| head-only | 0.01 | 0.008486655472175033 | 精确必要不等式排除 |
| head-only | 0.1 | 0.08486655395794641 | 精确必要不等式排除 |
| body-only | 0.01 | 0.0057094729118253515 | 精确必要不等式排除 |
| body-only | 0.1 | 0.05709472860439604 | 精确必要不等式排除 |
| joint | 0.01 | 0.018114469520063736 | 精确必要不等式排除 |
| joint | 0.1 | 0.5337953891157178 | 本界不判定；不表示可行 |

结论与 eta 无关，所以每个被排除的 family×radius 对应冻结协议中两个 eta 配置。它只排除**同时满足全部目标**，不排除部分组改善、NLL 下降或某个新任务收益。

严格范围是：**以提供的 F64 H3 为锚、H1 固定、GELU 实数差分的图，及声明的理想归一化物理预算球。** 不自动覆盖 native 执行舍入、完整实数 base 图与锚定图的偏差、新 encoder，或把任意浮点预算检查当成精确球成员判定。此范围与合成正面例子并不矛盾；真实图的 head 在前四通道上较弱，最低所需 body 幅度由实际参数决定。

结果在 `exact_anchored_body_bound_results.json`；私有记录 `/tmp/hepta_pft_stable_9712/body_bound.private/anchored_body_bound.private.json` 的 SHA-256 为 `731755ed0d5b871f0f844483ea5e6ded6471590d32a0388a480aed085e235d67`。公开文件不包含原特征、权重、约束槽位或精确中间量。
