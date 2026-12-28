# 训练态稳定性预算与精确 latent 目标：V3 后续推导

日期：2026-12-19。本文是新纯数学推导及离线前训练态诊断说明，不是新的训练面板，不修改 V1/V2/V3 源码、协议或结果，没有选择新的 λ、ρ 或 β。

## 1. 证据来源

V3 冻结源提交为 79af262537970ff3c26a420b2960033e640f34e8。唯一正式执行的 15/15 gate 通过只说明有限样本训练/保护可行性；9 个正例的 heldout CE 全部恶化，不能称泛化成功。

环境离线前，diagnose_weight_stability.py 对 9 个正例各读取 V2 arrays.npz、V3 data.npz、final_state.npz，共 27 个文件；SHA-256 前后不变。仅加载 A_initial、A_final、X、labels、Q、B_initial、b_initial，未加载 heldout 数组，未求 LP、更新权重或选参数。诊断保存于 WEIGHT_STABILITY_TRAINING_ONLY.json，包含 27 次训练态前向重建，内部时间约 0.180225 秒。

本文训练态数字来自该次离线前读数；没有离线后重跑，也没有凭摘要重造原始数组。新全局导数界由独立 JavaScript 计算，代码附后。原 JSON 的粗界 18.517906 保留原记录。

## 2. 最坏坐标改善，总体扰动反而扩大

表中范数是相对初始 A 的 Frobenius 范数；能量比使用第三节已知新输入分布的恒等式，不使用 heldout 估计。

| Seed / case | V2 的 ΔA 范数 | V3 的 ΔA 范数 | V3/V2 新输入 latent 扰动能量比 |
|---|---:|---:|---:|
| 20261218/full_rank | 3.395096 | 13.139309 | 14.9776 |
| 20261218/protected_rank8 | 5.109550 | 19.677388 | 14.8310 |
| 20261218/normalized_overcomplete | 3.920706 | 16.032992 | 16.7225 |
| 20261219/full_rank | 3.672480 | 8.186109 | 4.9686 |
| 20261219/protected_rank8 | 4.798671 | 11.282284 | 5.5278 |
| 20261219/normalized_overcomplete | 4.491580 | 15.923490 | 12.5683 |
| 20261220/full_rank | 2.848661 | 10.049759 | 12.4460 |
| 20261220/protected_rank8 | 3.375610 | 11.422708 | 11.4507 |
| 20261220/normalized_overcomplete | 2.960857 | 12.954748 | 19.1436 |

V3 的 ΔA 范数是 V2 的 2.23–4.38 倍；训练 latent RMS 从约 1.02–1.28 增至 2.97–4.88。原停滞例最大绝对训练 latent 从 16.6503 降至 5.9147，RMS 却从 1.2808 升至 4.8758。

20261218/full_rank 中，归一化两侧 slack 小于 0.01 的坐标占比从 0.52% 增至 77.08%；三个 overcomplete V3 例约为 58.85%、65.10%、60.42%。0.01 只是描述统计阈值，不是拟选训练参数。并非每例都如此：2019/2020 三类 V3 的最小 slack 大于 0.01，但总体权重扰动仍更大。

消除最坏机器精度边界瓶颈，不等于控制总状态幅度、总权重扰动或泛化。当前最大 margin 目标没有约束整体 ΔA 范数。

## 3. 新输入扰动的精确二阶矩公式

训练后固定 ΔA，新输入 x 独立于训练数据，令二阶矩 Sigma=E[xx^T]。则

\[
\mathbb E\|\Delta A x\|_2^2
=\mathbb E\,\operatorname{tr}(\Delta Axx^T\Delta A^T)
=\operatorname{tr}(\Delta A\Sigma\Delta A^T).
\]

Sigma 只有在零均值时才等于协方差；非零均值不能漏掉均值项。本冻结生成器的新输入为 N(0,I_32)，故条件于训练后的 ΔA，

\[
\mathbb E\|\Delta A x\|_2^2=\|\Delta A\|_F^2.
\]

V3 的这项期望为 V2 的 4.97–19.14 倍。它度量 latent 变化，不假设新标签、不证明风险改善。

## 4. 12 个输入不能识别全部 32 维仿射作用

无保护时 rank(X)=12，存在 20 维未由训练输入固定的方向；加 8 维 Q 后实际 rank([X,Q])=20，仍有 12 维未由训练/保护共同固定的方向。

即使完整训练 latent 已知，对 16 行 A，满足 EX=EQ=0 的自由度仍为

\[
16(32-\operatorname{rank}[X,Q]),
\]

分别是 320 与 192。A 与 A+E 具有同一训练/protected latent，但在其他输入可不同。分类标签监督不会自动消除此不确定性。这不意味着任何学习都不能泛化，只说明有限约束不足以唯一确定新输入函数。

## 5. 现有伪逆已最小化固定目标下的扰动

令 P=I-QQ^T、S=PX。row-space 条件可行时，已有

\[
\Delta A_*=\Delta ZS^\dagger
\]

是满足 ΔAX=ΔZ、ΔAQ=0 的最小 Frobenius 范数解。任意其他精确解为 ΔA_*+N，NX=NQ=0，并满足

\[
\|\Delta A_*+N\|_F^2
=\|\Delta A_*\|_F^2+\|N\|_F^2.
\]

因此当前 Sigma=I 时，这个解也已最小化相同 latent 目标的新输入期望扰动。目标本身更激进，不能归因于伪逆没有选最小解。要降低扰动，应在目标构造阶段加入约束或改变学习条件；最后随意加 ridge 会改变精确目标，不能宣称原 gate 未变。

## 6. raw、logit、CE 稳定预算

设 G(z)=F(l+D sigmoid(z))、f_A(x)=B G(Ax)+b，B/b 固定。若 G 有全局 Euclidean Lipschitz 上界 L_G，则

\[
\mathbb E\|f_{A+\Delta A}(x)-f_A(x)\|_2^2
\le \|B\|_{\rm op}^2 L_G^2
\operatorname{tr}(\Delta A\Sigma\Delta A^T).
\]

分类 CE 对 logits 的梯度为 p-e_y，二范数不超过 sqrt(2)。由点态 Lipschitz 界及 Jensen，

\[
\mathbb E|\mathrm{CE}_{A+\Delta A}-\mathrm{CE}_A|
\le\sqrt2\,\|B\|_{\rm op}L_G
\sqrt{\operatorname{tr}(\Delta A\Sigma\Delta A^T)}.
\]

这是输出/损失变化预算，不是泛化误差上界，不保证变化方向正确。若参考模型已预训练，限制偏移有保留行为的含义；本面板初始 A 为随机值，保持随机模型本身不保证正确率改善。

## 7. 当前 two-event 算子的显式全局上界

本推导只针对 V3 固定盒：T=0.5、x_r=0.17，x∈[0.08,0.35]、sigma∈[0.45,0.75]、r∈[0.26,0.35]、kappa∈[0.3,1.5]，不是任意 renewal 模型。

记 s=T-r、w=x/(sigma sqrt(T))、v=(x+x_r)/(sigma sqrt(s))，四通道为

\[
F=(\kappa x^2,\,
2(1-w^2)\Phi(-w)+2w\phi(w),\,
2\Phi(-w)+2\Phi(-v),\,
w\phi(w)/T+v\phi(v)/s).
\]

定义 c0=phi(0)、c1=phi(1)，以及

\[
h_1=\sup_{t\ge0}|t(1-t^2)\phi(t)|,\quad
h_3=\sup_{t\ge0}|t(3-t^2)\phi(t)|.
\]

直接求导给出 h1 的候选极值 t²=2±sqrt(3)，h3 的候选极值 t²=3±sqrt(6)，端点极限为零。所得

\[
h_1=0.3258127497905991,\qquad
h_3=0.5505878395008195.
\]

另有 sup phi=c0、sup t phi(t)=c1、sup |(1-t²)phi(t)|=c0。对 w>0，由

\[
\int_w^\infty\phi(t)\,dt
\le \int_w^\infty (t/w)\phi(t)\,dt=\phi(w)/w
\]

得到所需 Mills 上界。

设 sigma_-=0.45、s_-=0.15、x_+=0.35、kappa_+=1.5。代入解析 Jacobian 可得逐项绝对值界

\[
|D_\theta F|\le U=
\begin{pmatrix}
2\kappa_+x_+&0&0&x_+^2\\
4c_0/(\sigma_-\sqrt T)&4c_1/\sigma_-&0&0\\
2c_0(T^{-1/2}+s_-^{-1/2})/\sigma_-&
4c_1/\sigma_-&c_1/s_-&0\\
c_0(T^{-3/2}+s_-^{-3/2})/\sigma_-&
h_1(T^{-1}+s_-^{-1})/\sigma_-&
h_3/(2s_-^2)&0
\end{pmatrix}.
\]

sigmoid'≤1/4。对 D=diag(0.27,0.30,0.09,1.20)，

\[
\|D_zG\|_{\rm op}
\le\|UD/4\|_{\rm op}
\le\|UD/4\|_F\approx1.4624347853080535.
\]

缩放矩阵约为

\[
UD/4=
\begin{pmatrix}
0.070875&0&0&0.036750\\
0.338514&0.161314&0&0\\
0.478276&0.161314&0.036296&0\\
1.199321&0.470618&0.275294&0
\end{pmatrix}.
\]

这个全局界来自解析不等式，不是把训练样本上的最大导数当全局界。多 population 的 Jacobian 为 block diagonal，Euclidean operator bound 取各块最大值，无额外 sqrt(populations) 因子。三类 B 的 operator norm 为 20，故 logit 界约为 29.2486957062。

数学不等式针对实数连续算子，不保证极端输入下浮点 sigmoid 永不触及舍入/域检查边界。初始诊断的较粗 18.517906 上界仍然有效；本文件没有改写那份原始 JSON。

## 8. 更强方案：精确 latent 盒与累计权重预算的 SOCP

本节为新推导，未实现、未求解、未选择 ρ。用 R=ΔZ 表示 latent 目标增量，避免与上一节导数上界矩阵 U 混淆。令 z_i=A x_i、p_i=sigmoid(z_i)，P=I-QQ^T、S=PX、K=S^dagger。M 是预先规定的 PSD 预算度量；只有 M=Sigma 或 Sigma≼M 时，它才直接给出第六节对应的输入分布预算。

### 精确半 slack 盒

要求新物理归一化状态落在 [p_i/2,(1+p_i)/2]，等价于逐坐标线性盒

\[
\log\frac{1-p_i}{2-p_i}
\ \le R_i\le\
\log\frac{1+p_i}{p_i}.
\]

这是逆 sigmoid 代数给出的精确有限增量条件，不是物理线性化近似。盒内包含零；因此 alpha*R_i 在 alpha∈[0,1] 时也在同一盒内，真实 sigmoid 后的两侧物理 slack 均至少保留一半。

### 联合凸子问题

记 J_G,i=D_zG(z_i)。给定参考模型 A_ref 和总预算 rho，求

\[
\begin{aligned}
\max_{R,\gamma}\quad&\gamma\\
\mathrm{s.t.}\quad&
(B_{y_i}-B_j)J_{G,i}R_i\ge\gamma
\quad \forall i,\ j\ne y_i,\\
&\log((1-p_i)/(2-p_i))\le R_i
\le\log((1+p_i)/p_i),\\
&R=RKS,\qquad \gamma\ge0,\\
&\|[(A-A_{\rm ref})+RK]M^{1/2}\|_F\le\rho.
\end{aligned}
\]

所有盒、row-space、margin 约束线性，最后一项是 affine map 的 Euclidean norm（向量化 Frobenius norm），因此这是 SOCP。有限盒使目标有界；当前模型满足预算时，R=0、gamma=0 总是可行。它是优化计算，不是一条免费闭式公式。

### 权重、保护与整个回溯路径

取

\[
A_{\rm trial}(\alpha)=A+\alpha RK,\qquad0\le\alpha\le1.
\]

因 KQ=0 且 KX=KS，row-space 约束给出

\[
(A_{\rm trial}-A)Q=0,\qquad
(A_{\rm trial}-A)X=\alpha R.
\]

真实训练 latent 正是 z+alpha R，故上面的半 slack 盒在整条路径精确成立。

还需假定当前模型也满足预算：

\[
\|(A-A_{\rm ref})M^{1/2}\|_F\le\rho.
\]

当前点和 alpha=1 端点都在凸范数球内，于是每个 alpha∈[0,1] 的实际累计权重预算也成立。这不是线性化权重速度预算，也不需要对它再作二阶近似。

### 仍需真实 margin 与 CE 回溯

F/G 非线性，线性化 margin 约束不能当有限步真实 margin。若 gamma>0，

\[
\left.\frac{d\,\mathrm{CE}_i}{d\alpha}\right|_0
=-\sum_{j\ne y_i}\pi_{ij}
(B_{y_i}-B_j)J_{G,i}R_i
\le-(1-\pi_{iy_i})\gamma<0.
\]

其中 π 是当前 softmax 类别概率，与物理归一化状态 p 区分。光滑性保证足够小正 alpha 的局部真实改善。仍应核验实际全部 margin、CE/Armijo、数值残差和保护，保持所有拒绝记录。数学存在性不保证固定浮点候选网格一定成功，不能因此放宽 gate。

### 正 gamma 的条件性存在

充分条件是：每例 J_G,i 可逆，真类行可被某个向量严格分离，S 满列秩，且当前模型严格在预算球内。取每例分离向量 v_i，使 (B_yi-B_j)v_i>0，令 R_i=c J_G,i^-1 v_i。有限样本下可选共同足够小 c>0，使全部线性 margin 正、盒条件与严格预算均满足。S 满列秩时 KS=I，row-space 条件不额外限制 R。

当前固定读出等范数且互异，可取 v_i=B_yi^T，因为 (B_yi-B_j)B_yi^T>0。一般 exposed 行不能一律取自身行方向，须使用其对应的严格分离向量。例如一维 B_y=1、B_j=2，y 行可分离，但 B_y 的正方向不提高 y 对 j 的 margin。

若当前模型在总预算边界，或 projected row-space 不足，正 gamma 可能不存在。真实停滞应保留。这里不保证全局最优、不保证还能完成 8 步，也不保证统计泛化。精确算术证明与未来实现的容差误差必须另行区分。

## 9. 为什么替换早先的物理一阶范数方案

先前思路在物理方向 u_i 上解 LP，再用 H_i=diag(1/[p_i(1-p_i)])、V=[H_i u_i]、VK 估计一阶权重速度，加范数约束。该约束只是速度近似，逆 sigmoid 的有限步二阶项仍可能超预算。

上节直接令 R 为 latent 增量，采用精确 logit 半 slack 盒、row-space 和真实 RK 的累计范数，消除了这项近似。非线性只保留在真实 margin/CE 回溯中。这是数学方案改进，未改动已有 V3，也未运行新训练。

每步小变化仍会累积，故约束必须针对 A_new-A_ref，不能只逐步限制 ΔA。预算、惩罚权重和停止标准须由新的预先冻结训练/validation 流程指定，不得用已经看过的 heldout 挑出更好看的版本。当前没有选任何新 ρ、λ 或 β。

## 10. 结论边界

训练态证据支持：V3 改善最坏坐标瓶颈，却增加总体状态/权重幅度；在目标阶段加入输入分布下的累计扰动预算有数学动机。精确 latent SOCP 能把半 slack、保护、row-space 与真实累计范数放在同一凸子问题中。

它不证明预算必然改善泛化、SOCP 比 BP 快、当前 encoder 可以替代全模态大模型，或 HIA 自动补出统计保证。HIA 可承担算子、布局、可恢复更新和成本记录；目标选择与泛化评估仍须独立完成。

本文是在环境离线后的新纯数学工作；27 文件训练诊断来自离线前的既有读取，不能表述成离线后复现了那些原始文件。

## 11. 数值常数的可复算 JavaScript

以下仅计算解析不等式中的常数，没有读取数据、拟合、搜索或外部依赖。

```javascript
function hcsnGlobalRawBound() {
  const phi = t => Math.exp(-t*t/2) / Math.sqrt(2*Math.PI);
  const c0 = phi(0), c1 = phi(1);
  const r1 = [Math.sqrt(2-Math.sqrt(3)), Math.sqrt(2+Math.sqrt(3))];
  const r3 = [Math.sqrt(3-Math.sqrt(6)), Math.sqrt(3+Math.sqrt(6))];
  const h1 = Math.max(...r1.map(t => Math.abs(t*(1-t*t)*phi(t))));
  const h3 = Math.max(...r3.map(t => Math.abs(t*(3-t*t)*phi(t))));
  const sigmaMin = 0.45, T = 0.5, durationMin = 0.15;
  const xMax = 0.35, kappaMax = 1.5;
  const U = [
    [2*kappaMax*xMax, 0, 0, xMax*xMax],
    [4*c0/(sigmaMin*Math.sqrt(T)), 4*c1/sigmaMin, 0, 0],
    [2*c0/sigmaMin*(1/Math.sqrt(T)+1/Math.sqrt(durationMin)),
     4*c1/sigmaMin, c1/durationMin, 0],
    [c0/sigmaMin*(Math.pow(T,-1.5)+Math.pow(durationMin,-1.5)),
     h1/sigmaMin*(1/T+1/durationMin), h3/(2*durationMin*durationMin), 0]
  ];
  const widths = [0.27, 0.30, 0.09, 1.20];
  const scaled = U.map(row => row.map((value,j) => value*widths[j]/4));
  const rawBound = Math.sqrt(scaled.flat().reduce((sum,x) => sum+x*x,0));
  return { c0, c1, h1, h3, U, scaled,
    rawFrobeniusBound: rawBound, threeClassLogitBound: 20*rawBound };
}
const result = hcsnGlobalRawBound();
// Print JSON.stringify(result, null, 2) in a standard JavaScript environment.
```

## 12. 更精确的条件期望表述与更紧 CE 界

令 𝒟 包含所有用于训练和选择的信息以及已实现的算法随机性。条件于 𝒟，B、参考模型和 ΔA 视为固定，定义

\[
\Sigma_{\mathcal D}=\mathbb E[xx^T\mid\mathcal D].
\]

准确的二阶矩恒等式是

\[
\mathbb E[\|\Delta A x\|_2^2\mid\mathcal D]
=\operatorname{tr}(\Delta A\Sigma_{\mathcal D}\Delta A^T).
\]

只有当 fresh x 独立于全部 𝒟 且其分布固定时，才能令 Sigma_D=Sigma。本文件数值表所对应的是新的、独立标准正态输入，所以 Sigma_D=I；它不是把已经看过的旧 heldout 当作重新独立抽样。若未来查询分布随训练/选择信息改变，或使用训练样本经验二阶矩代替真实分布，这一替换必须另有依据。

还可直接利用读出行的直径，定义

\[
\beta_B=\max_{y,j}\|B_j-B_y\|_2.
\]

以 raw 特征 g 为变量，固定标签 y 时

\[
\nabla_g\mathrm{CE}
=\sum_j\pi_j B_j-B_y
=\sum_j\pi_j(B_j-B_y).
\]

因此该梯度范数对任意标签和特征都不超过 beta_B。无需先分别使用 sqrt(2) 和 B 的 operator norm，可得到更紧上界

\[
\mathbb E[|\Delta\mathrm{CE}|\mid\mathcal D]
\le\beta_B L_G
\sqrt{\operatorname{tr}(\Delta A\Sigma_{\mathcal D}\Delta A^T)}.
\]

因为 B_j-B_y=B^T(e_j-e_y)，总有 beta_B≤sqrt(2)||B||op。当前等范数 20 的读出还满足 beta_B≤40；可使用实际最大行差，或这两个上界的较小值。三类正交读出的实际 beta_B=20sqrt(2)，与原 operator-norm 界一致；过完备读出则可能得到更紧的界。这里没有为了新训练选择任何预算值。

标签不必独立于 x，因为 Lipschitz 不等式对每个标签一致成立。若 B 或 b 也更新，须另加它们的输出变化项，不能直接沿用固定读出公式。该加强界仍然是损失变化上界，不是泛化改善保证。

## 13. 算法适用性与 HCSN 归因必须分开

精确 latent 的 row-space、保护、累计范数和局部 margin 框架可用于一般光滑映射 G；正方向构造可在其 Jacobian 局部可逆、读出行可分离等条件下成立。它不依赖 Gaussian CDF 或金融启发动力学。半 slack 的具体 logit 公式对应本模型采用的 sigmoid 坐标映射；其他模型应有相应的域约束，不能把这条公式无条件附加为其物理含义。

因此，本面板支持特定解析算子的编辑实现与可行性，不能单独证明 HCSN 物理先验具有独特学习优势。未来归因至少要区分：

- 保持目标算法、范数预算、数据/划分、输入/输出尺寸、初始化与读出尺度一致，比较 HCSN G 和匹配的光滑/可逆特征对照，评价神经算子的贡献。
- 在同一表示、相同可训练参数和可比较复杂度/质量目标下，将该编辑方案与合理的 BP 基线比较，评价目标算法的贡献。
- 将目标构造、优化器、全部回溯/失败、验证选择、工具和 I/O 都计入总成本；不能用已有 12<32 的插值面板代替大规模表征和泛化评估。

这些只是新的冻结研究应满足的归因条件，没有启动新的实验。9 例原数值、旧结果文件和冻结源均未由本文修改。本文也不冒充离线前报告的逐字恢复。
