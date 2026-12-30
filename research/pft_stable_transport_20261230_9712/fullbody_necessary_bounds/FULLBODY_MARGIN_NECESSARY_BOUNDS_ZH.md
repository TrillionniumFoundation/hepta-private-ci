# 固定 head 下任意 full-body 编辑的必要半径

## 1. 问题与范围

已有单行构造在历史捕获点上成功，不等于其约 4,000–6,400 的更新范数是所有编辑方案的最小值；该构造只对所选 gauge 和正支 preactivation 目标给出线性最小范数解。本稿不生成新候选，改为推导任意 full-body 权重编辑都必须满足的必要半径下界。

固定捕获特征 h、body bias b、共享 head w 及 head bias c。已知实数 scorer 为

\[
 f_W(h)=w^T\phi(Wh+b)+c,\qquad W=W_0+\Delta W,
 \quad\|\Delta W\|_F\le R.
\]

φ 为逐坐标 exact GELU。W₀ 包含原基座和原前四行 LoRA 的精确实数合并；w 包含原 head 基座和 LoRA 的精确实数合并。本稿允许 ΔW 修改完整 768×768 body，未限制秩、行或 LoRA 因子，但不允许同时改变 head、bias 或捕获特征。

对一个 target/competitor pair，记 d=h_i−h_j，D(W)=f_W(h_i)−f_W(h_j)。以下界只涉及 margin，组公共 logit shift/gauge 无法改变它们。真实输入使用绑定的既有捕获数组，没有新 encoder/native forward。

## 2. 正确的概率阈值

七候选组中，p_i≥0.9 等价于 `Σ_{j≠i} exp(−D_ij)≤1/9`。因此每个 competitor 都必须有 D_ij≥log9。这是必要条件，不是充分条件；六个 margin 都等于 log9 时 target 概率只有 0.6。

若要求精确分布为 target 0.9、其余六项各 0.1/6，则每个 margin 必须等于 log54。所有 margin 至少 log54 也足以保证 target 概率至少 0.9，但这不是一般 0.9 置信度的必要条件。例如概率为 `(0.9,0.09,0.002,0.002,0.002,0.002,0.002)` 时，最大 competitor 对应 margin 为 log10<log54，仍满足 target=0.9。

## 3. 全局 GELU 常数

\[
 \phi'(x)=\Phi(x)+x\varphi(x),\qquad
 \phi''(x)=(2-x^2)\varphi(x).
\]

由 φ″ 的符号，φ′ 的最大值在 √2 处；又 φ′(−x)=1−φ′(x)，所以 sup|φ′|=φ′(√2)。复用已审阅的纯有理 GELU 区间，在 √2 的 dyadic 下端点计算 φ′，再用 sup|φ″|<1 扩张根区间宽度，严格核实

\[
 \sup|\phi'|<L:=113/100=1.13,\qquad\sup|\phi''|<1.
\]

采用 1.13 而非浮点近似最大值，使后续界具有简单有理常数。全局二阶界来自 `(2−x²)varphi(x)` 的显式最大值 sqrt(2/π)<1；未把 GELU 近似为固定线性模式。

## 4. 绝对 margin 的必要半径

由逐坐标 Lipschitz 性和 Cauchy–Schwarz，

\[
 |D(W)|\le L\|w\|_2\|Wd\|_2
 \le L\|w\|_2(\|W_0d\|_2+R\|d\|_2).
\]

因此要实现正 margin m，必须满足更紧的方向界

\[
 \boxed{R\ge
 {\big[m/(L\|w\|_2)-\|W_0d\|_2\big]_+
  \over\|d\|_2}.}
\]

再用 ||W₀d||≤||W₀||₂||d||，得到较粗的全局式

\[
 R\ge\left[{m\over L\|w\|_2\|d\|_2}-\|W_0\|_2\right]_+.
\]

若没有严格 spectral norm 上界，可以再用 ||W₀||₂≤||W₀||F，界仍正确但可能很弱或为零。不能把普通数值 SVD 的近似最大奇异值不加包围地放进严格下界。如果 d=0 或 w=0，该固定图上的 pair margin 始终为零，正 margin 不可行；本次选中的 pair 两者均非零。

## 5. baseline contrast 变化的全局界

令 W_s=W₀+sΔW，z_i(s)=W_s h_i+b，Jφ(z)=diag(φ′(z))。沿 s∈[0,1] 求导：

\[
 {dD(W_s)\over ds}
 =w^T[J_\phi(z_i)\Delta W h_i-J_\phi(z_j)\Delta W h_j].
\]

把括号拆成

\[
 J_\phi(z_i)\Delta W d
 +[J_\phi(z_i)-J_\phi(z_j)]\Delta W h_j.
\]

第一项范数不超过 L R||d||。第二项利用 sup|φ″|<1、对角矩阵算子范数和相同 bias 抵消，得到上界

\[
 R\|h_j\|\,\|W_s d\|
 \le R\|h_j\|(\|W_0d\|+sR\|d\|).
\]

交换 i,j 可取 β=min(||h_i||,||h_j||)。积分即得

\[
 \boxed{|D(W_0+\Delta W)-D(W_0)|
 \le\|w\|R\left[L\|d\|+
 \beta\left(\|W_0d\|+{R\|d\|\over2}\right)\right].}
\]

用 ||W₀d||≤||W₀||₂||d|| 得到所要求的全局式

\[
 |\Delta D|\le\|w\|R\|d\|
 [L+\beta(\|W_0\|_2+R/2)].
\]

它们是任意 R 的全局上界，不要求 GELU 的激活模式固定或目标函数凸。R/2 来自对 sR 的积分，不能被当成无推导的局部二阶拟合。

若真实 baseline margin 为 D₀，需要新增 gain 至少 g=[m−D₀]_+。写上界为 aR²+bR，其中

\[
 a=\|w\|\beta\|d\|/2,
 \quad b=\|w\|(L\|d\|+\beta\|W_0d\|).
\]

当 g>0 时得到稳定写法的必要半径

\[
 R\ge {2g\over b+\sqrt{b^2+4ag}}.
\]

a=0 时退化为 g/b，g=0 时该式只给零下界。实施严格下界时，使用 m 的有理下界、D₀ 的有理上界、a,b 的有理上界以及根号的有理上界；每个方向都保持保守。

## 6. exact-real、anchored 和 native 的区别

本次实际数值针对完整已知 scorer 的**原 stored 系数实数等效图**：原数组值先验证为精确提升的 F32，然后用整数/Fraction 精确计算 W₀h+b、head 合并及所需范数。GELU 由有理区间包围；没有直接把 SciPy 或 native baseline score 当作实数真值。

绝对 margin 界依赖同一个共享函数 `wᵀφ(Wh+b)+c`。若 arbitrary anchored 模型为每个样本再加不同常数 offset，该界一般失效：两个相同特征的锚定常数可以不同，尽管 d=0，基线 margin 仍可非零。

contrast-change 界可以用于带固定样本 offset 的差值图，但其 preactivation anchor 必须满足 `z_i−z_j=W₀(h_i−h_j)`。若采用分别舍入的 z_ref，应额外界定锚点差误差；不能自动沿用此处的无误差式。

native 浮点 logits 若与实数 logits 的误差为 ε_i，则 native margin≥m 最多只推出 real margin≥m−|ε_i−ε_j|。未包围该 native 运算误差前，本结果不能直接宣称对任意 native 程序也具有相同必要半径。它也不限制同时编辑 head 或 encoder 的方案。

## 7. 绑定数据上的严格数值

输入为既有 `LAYA_GELU_INPUTS.private.npz`，SHA `e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592`。程序以 Fraction 比较全部 36 个历史 target/competitor 的特征距离平方，选择最小者，固定词典序消解并列；不是根据新候选成败选择权重或重试优化。

选中 pair 的数值包围为：

| 量 | 向下显示 | 向上显示 |
|---|---:|---:|
| head norm | 0.4164939674080408 | 0.41649396740804084 |
| 原 full-body Frobenius norm | 19.57854017297725 | 19.578540172977252 |
| feature difference norm | 0.1252617608314303 | 0.12526176083143034 |
| 原 body 作用后的差向量 norm | 0.40316352133231703 | 0.4031635213323171 |
| 完整实数 baseline margin | 0.025908481106589453 | 0.025908481106589457 |

对该 pair 做 1,536 个 scalar GELU 有理区间求值，计算的是既有捕获特征上的基线数学包围；不是新 encoder/native forward，也没有生成新候选。运行 wall time 为 57.93704622399673 秒，峰值 RSS 53,824 KiB。

全部下界如下，弱界原样保留：

| 必要半径公式 | target 概率至少 0.9：m=log9 | 精确 0.9 / 六个 0.1/6：m=log54 |
|---|---:|---:|
| 绝对 margin，原 body Frobenius 上界 | 17.6922651669018 | 48.085297851091156 |
| 绝对 margin，实际 W₀d 方向界 | **34.052237129945695** | **64.44526981413505** |
| contrast 变化，原 body Frobenius 上界 | 0.08028515333709281 | 0.1462905164452207 |
| contrast 变化，实际 W₀d 方向界 | 0.4525959079834428 | 0.7881602302965471 |

最强所列下界分别至少为原 full-body Frobenius norm 的 **1.739263337771494 倍**、**3.2916279377705537 倍**。所有表中下界均向下舍入显示，完整有理数在私有 witness 中。log9=2log3、log54=log2+3log3，由正项 arctanh 级数及显式几何尾界包围，未把库浮点 log 当作严格数值。

这说明在固定 head/bias/H1 的实数图中，高置信目标本身确实要求非小 full-body 更新，并非所有代价都能通过改 gauge 消失。但下界 34/64 仍远低于现有单行构造约 4,000–6,400 的范数；**本结果没有证明该构造接近最优，也没有证明剩余差距全部由 gauge 导致**。需要更好的上界构造或更紧必要界才能进一步区分。

仅要求正确 argmax 或极小正 margin 的排序研究不是 0.9 高置信目标；不能把本表的 log9/log54 下界套用到那种任务。

## 8. 负控、来源与回执

`fullbody_bound_negative_controls.py` 实际通过 9 项独立断言，包括：log54 不是一般 0.9 的必要条件、六个 log9 不足以保证 0.9、GELU 的全局 Lipschitz 常数不能错误地取 1、用独立 GELU 区间核验两种 gain 上界、方向界不弱于对应 Frobenius 界，以及 arbitrary sample anchors/改变 head 会越出本定理范围的反例。

本目录 `FULLBODY_BOUND_MANIFEST.json` 绑定源、结果、证明及原字节 helper；公开结果不披露所选 group/slot 标识。私有回执：

`/tmp/hepta_pft_stable_9712/fullbody_bounds.private/fullbody_margin_bounds.private.json`

SHA-256：`ff2aeaea248a7fdd30576efd758d1d82f6da72749cab97eb7a54d3e9d3dd1f80`。

回执保存全部候选 pair 的精确距离平方、所选约束、精确范数平方、逐通道真实 preactivation 和 GELU 贡献区间，以及所有必要半径的分子分母。它用于独立重算，由上层持久化流程保存，不放入公开 Git 文件。
