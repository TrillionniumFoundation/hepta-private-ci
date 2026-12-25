# 固定表示 BVLS 到实际 Q24 Reader 的误差界及尺度诊断

状态：静态推导与待执行诊断。这里没有再次调用 Reader、native、solver，也没有读取 V1 标签或 E。原单代 fit、cold check、paired validation 均保持原件。本文没有采纳权限。

## 1. 当前实际结论

根执行的原候选 `5d78e54b…` 经 270 次实际 Reader 配对预测和一次 V1 标签读取后，原数值门输出 NUMERIC_REJECT。原 metrics 文件 3913 bytes，SHA256：

`2dcffa41a1290e3859110f5c68e8216ab1286dcc6d79aee5badda46cf9d3de64`

- Parent macro Brier：约 0.25000388071936747。
- Candidate macro Brier：约 0.24937363315770023。
- 原精确分数的 Brier gain：467162309982400933 / 741236203669841510400，约 0.0006302475616672422。
- 原 strict gate：gain > 1/512；没有通过。
- Balanced accuracy：约 0.4724096225412015 → 0.7466330599225336。
- 原 accuracy gate 没有阻断；没有执行 selected_next_use；亲本保留。
- 指标来自原 metrics，不是重新读取标签或重算实验。

数学界能够解释 solver gap、整数误差与端到端收益之间的区别。它不能改变上述实际选择结果。

## 2. 源码身份与适用域

实际 A2 source manifest：44996 bytes，SHA256
`636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1`，含 178 个成员。

本包 references 是该闭包的实际 Reader/adapter/shape 源码，以及已冻结的 exact affine / native wire 解码源码。完整路径和 digest 见 SOURCE_BINDINGS.json。它们提供以下事实：

- Q=2^24，16 rows，12 input coordinates，136 causal pairs。
- 每个整数输入 coordinate 满足 |X|≤floor(Q/48)，故 row L1≤Q/4。
- Q/K 参数固定为 ±Q/2；value/local 参数在 [-Q,Q]；bias 在 [Q/4,3Q/4]。
- mask 全 1；每个坐标的 x=y=0，time=t×160000μs；modality Multimodal。
- causal distance 为 1+floor(8(t−s)/5)，最大为 25。
- dot、Q/K product、weighted relation、final mean 使用对称 nearest-even。
- (relation+local)/2 使用 Rust 整数向零截断；不是 nearest-even。
- 实际 BVLS 用原 native W 构成的 Fraction φ；不是拿 native φhat/Q 当整数 Reader 的精确导数。

本包的 T1 诊断会核对所有 256 个原件的 Q/K row 和 W 与该 Rust 公式一致，再检查 φ 与原 BASELINE_INPUTS 的有理数逐项一致。核对通过仅建立这些有限输入的权重身份，不等于 HIA ELF 在全部输入上的形式化等价证明。

## 3. 固定 W 下的 affine surrogate

令 x_s=X_s/Q，a_ts=W_ts/Σ_s W_ts，n=16，θ=(v,l,b)。定义

\[
f(\theta)=b+\frac1{2n}\sum_t\left(\sum_{s\le t}a_{ts}v^\top x_s+l^\top x_t\right)=\phi^\top\theta.
\]

Q/K、mask、geometry 固定时，W 与 25 个 plastic 参数无关。前 24 个 φ 坐标的绝对值各 ≤floor(Q/48)/(2Q)，其 L1 和 ≤1/4，bias 列为 1，所以 ||φ||1≤5/4。

输入与参数范围保证所有 ±8Q saturation 都不激活。value/local dot 在 [-Q/4,Q/4]，非负权重的 relation 的 RNE 仍在这个区间。half mixed 加 bias 后位于 [0,Q]；final mean 也位于 [0,Q]。因此 affine f 与实际 S/Q 都在 [0,1]。

## 4. 源码级整数误差界

下面误差先用整数 score 单位表示。

1. 每个 value/local dot 的 RNE 误差 ≤1/2。
2. normalized positive-weight 平均传播 value-dot 误差 ≤1/2；relation RNE 再加 ≤1/2。relation 相对未舍入 affine value 的误差 ≤1。
3. relation 与 local 相加再除 2，已传播误差 ≤(1+1/2)/2=3/4。
4. 对一个整数除 2 向零截断，误差 ≤1/2。因此每个 mixed 的总误差 ≤5/4。
5. 16 行取均值不放大这个界；最后 mean 的 RNE 再加 ≤1/2。

所以，对任意符合上述 box 的同一固定 head：

\[
|S_Q(\theta)/Q-f(\theta)|\le\varepsilon=\frac7{4Q}
\approx 1.0430812835693359\times10^{-7}.
\]

这里不把 bias 移到 RNE 外。nearest-even 在恰好半整数时不对任意奇整数平移保持等变；上述证明始终将 bias 留在实际总和内，因而没有使用该错误捷径。

对 y∈{0,1}，区间 [0,1] 上 squared error 是 2-Lipschitz。因此在**同一批输入、同一组非负且和为 1 的评分权重**上：

\[
|B_R(\theta)-B_A(\theta)|\le2\varepsilon=\frac7{2Q}.
\]

两个 head 的 gain 的差：

\[
|G_R-G_A|\le4\varepsilon=\frac7Q
\approx4.172325134277344\times10^{-7}.
\]

这个界适用于 micro 或 subject/class macro，但两侧必须使用同一权重；它不把 T1 micro 自动变成 V1 macro。当前 gain 距离 1/512 的缺口超过这个舍入界的 3000 倍，舍入无法解释或修复当前数值门的拒绝。

若 raw binary64 参数 x 在 box 内，q 为逐坐标 Q24 最近偶数投影，则 ||q−x||∞≤1/(2Q)，所以

\[
|f(q)-f(x)|\le \frac5{8Q},\qquad
|S_Q(q)/Q-f(x)|\le\frac{19}{8Q}.
\]

这个界以原 Fraction φ 为准；原 cold 数值文件另行区分了 Fraction design 与一次 binary64 design 转换，不应把 float residual 当作精确零梯度。

### 如果 native W 与 Reader W 不一致

设 a、ã 为两套 normalized causal weights，则

\[
\beta \le \frac1{8n}\sum_t\|a_t-\tilde a_t\|_1,\quad
|S/Q-f_{\tilde a}|\le\varepsilon+\beta.
\]

最坏 β 可达 1/4。这是结构性不同，不是 solver tolerance。X、Q/K、mask、coordinates、normalizer 或 profile 身份不同也不属于舍入误差；诊断应失败，而不是用小误差界掩盖。

## 5. 约 1e−17 的优化 gap 实际说明什么

原 J 为

\[
J_A(\theta)=\frac12\,B_{A,T1,\mathrm{micro}}(\theta)
+\frac\lambda2\|\theta-p\|_2^2,\quad \lambda=1/1024.
\]

原 cold 输出是固定 25 参数、固定表示、固定 parent、固定目标与 box 下的强凸最优性界。它没有直接优化 V1 macro Brier，也没有优化 balanced accuracy，更没有学习新的表示或细胞组织。

如果 q 的这个 J gap≤δ，亲本 p 可行，则

\[
B_{A,T1}(p)-B_{A,T1}(q)\ge\lambda\|q-p\|_2^2-2\delta.
\]

结合本节前提下的舍入界，可以推出**T1 同权重源程序的分析界**：

\[
G_{R,T1}\ge\lambda\|q-p\|_2^2-2\delta-\frac7Q.
\]

这是数学下界，不是新的实际 T1 Reader 观测；本次 training Reader 本来就是 0。直接用已保留 φ/targets 得到的 affine T1 gain±7/Q 通常更紧。两者都不能推出新的 V1 泛化收益，也不能授予 selected_next_use。

对同一 T1、同一表示下的任意 Q24 网格头，若上述域与 W 身份均成立，则 J_R= B_R/2+相同 ridge 与 J_A 的差不超过 ε。因此还可推出：

\[
J_R(q)-\min_{\theta\in\mathrm{Q24\ grid}}J_R(\theta)\le\delta+2\varepsilon=\delta+\frac7{2Q}.
\]

它只给原 T1 整数目标的近似网格最优性界；不声称精确网格最优，不保证 V1 或 balanced accuracy 收益，也不需要新 Reader 调用。诊断输出对此作明确标记。

## 6. 消去 bias 后的 ridge 尺度

将非 bias 特征记为 z，A=E[zzᵀ]、μ=E[z]。以原 parent 为惩罚中心，令 r=y−zᵀw_p−b_p，c=E[zr]、d=E[r]。δw=w−w_p，δb=b−b_p。若 box 没有活跃约束，精确最优解的正规方程为如下形式。原 retained solve 的 box 位置与 active mask 已被 cold 核验，但 binary64 解只近似满足这些方程；本诊断另报其精确有理数残差，不将它当作零：

\[
(A+\lambda I)\delta w+\mu\delta b=c,\qquad
\mu^\top\delta w+(1+\lambda)\delta b=d.
\]

消去 bias：

\[
S_\lambda=A-\frac{\mu\mu^\top}{1+\lambda},\quad
h_\lambda=c-\frac{\mu d}{1+\lambda},\quad
(S_\lambda+\lambda I)\delta w=h_\lambda.
\]

由于 A−μμᵀ 为 covariance：

\[
0\preceq S_\lambda=(A-\mu\mu^\top)+
\frac{\lambda}{1+\lambda}\mu\mu^\top\preceq A.
\]

若 s_j 是 Sλ 的正本征值，则相对于**保留相同 bias penalty、只移除非 bias ridge**的无约束解，该本征方向的更新缩小为 s_j/(s_j+λ)。这不是原始每个坐标相对普通 OLS 的保留率；Sλ 本身依赖 bias λ。零本征方向的 h 分量为零，ridge 将其更新置零。

原 Hessian 最大本征值的上界 L=λ+E||φ||²≈1.0010759693310023；这是 λmax(H) 的 trace-based 上界，不是 tr(H)。对于 H=E[φφᵀ]+λI₂₅，真实 tr(H)=1+tr(A)+25λ。bias 列贡献恰好 1，因此

\[
\operatorname{tr}(A)=L-1-\lambda\approx9.94068310023\times10^{-5}.
\]

于是每个上述本征方向的保留率均满足

\[
\frac{s_j}{s_j+\lambda}\le
\frac{\operatorname{tr}(A)}{\operatorname{tr}(A)+\lambda}\approx 9.24\%.
\]

这说明以原始 parameter units 对全部 25 维使用相同 λ，会对小尺度非 bias 特征施加强收缩；L 接近 1 主要是 bias 列，并不说明其余特征具有同样的尺度。更紧的上界使用 tr(Sλ)，本包诊断将计算它而不运行新的优化。

它**足以识别强收缩机制，不能单独证明这是 V1 gate 拒绝的唯一原因**。还需检查实际 T1 特征 rank、均值/方差、原 q 的 margin 幅度、box、标签相关性，以及不同 subjects 的转移。原本征向量公式在 box 活跃时不再直接成立；后续方法仍必须按 box KKT 检查。

## 7. 准确率大升而 Brier 仅小升可以同时发生

写 p=1/2+m，t=2y−1，则

\[
(p-y)^2=\tfrac14-tm+m^2.
\]

改变很多 near-zero margins 的符号，可以显著改变 accuracy；若 |m| 很小，Brier 的改进仍很小。正向整体缩放 m 在不穿过 0 时不改变 hard classifications，却改变概率置信幅度和 Brier。这个代数关系与当前两个指标相容。

仅凭两个 aggregate 指标，还不能断言所有实际输出集中在某个窄区间。需要读取已经存在的 prediction records 或本包 T1 affine margin 诊断，不能为解释结果编造实际 margin 分布。对 affine interval [f−ε,f+ε]（截到 [0,1]），只有跨过 1/2 的行才可能因整数舍入改变分类；weighted ambiguity mass 是 accuracy 差的界。

## 8. 可执行的最小诊断及固定预算

`reader_affine_diagnostics.py` 将只读已实际完成的 cold V2 result、原 durable terminal、原 solver/native 原件，以及本包冻结 source。

它执行：

- 256×136 个原 native W 与 frozen Rust Q/K/geometry 算术逐项比较。
- 每行 exact φ 与原 BASELINE_INPUTS 对照，Q/K 与 parent/candidate 不变性对照。
- 原 T1 affine Brier、原两个 head 的输出范围、margin 近零计数、源程序舍入收益区间。
- 原 T1 A/μ 的 trace、centered trace、Schur trace、trace-based ridge shrink 上界；不求矩阵逆、不求 eigen、不跑 optimizer。
- 原 retained q 的 λ||q−p||²−2δ 下界与直接 affine gain 的区别。
- 所有派生数字使用 Fraction；float 只标作展示近似。
- 与旧实验成本分列的新进程 wall/CPU/read inventory。

上限：CPU 120 seconds、address space 2 GiB、单输出 8 MiB。外层必须实装 wall 180 seconds 与无自动重试，并保留实际 stdout/stderr、exit/witness。脚本自己的 before-result-write 时间从 stdlib 导入之后开始，截止于序列化/写入/fsync 之前；不含 Python startup、最终落盘或 exit，必须与原外层成本并列，不是全成本。Reader/native/solver/V1标签/E 全为 0。输出只落全新独立目录；不 chmod/chown/utime 旧原件。Python audit hook 约束本核验进程并拒绝子进程/网络/ctypes/外部写入，不冒充 OS 沙箱。所有旧原件内容、权限与 metadata 保持不变。

若 W identity 失败，停止使用 7/(4Q) 的有限数据结论，输出不得写“通过”。脚本不是旧八首行重放，不重建缺失历史链，也不是新的正式 study generation。

## 9. 下一方法候选：T1 moment-scaled ridge

见 METHOD_CONTRACT.json。这是读过本轮 V1 后提出的**探索性新方法**，不能伪装成预先注册的方法，也不能把再次使用相同 V1 称为新的独立泛化证据。

建议先运行上述 0-model-call 诊断，再决定是否启用单次新 fit。合同明确由 T1 X 和原 bias λ 决定 η=tr(Sλ)/24；保留原 bias ridge λ_b=1/1024，将非 bias ridge 改为 λ_w=η/1024。η 是消去 bias 并保留 bias ridge 后的 Schur RMS 尺度，并非原始 RMS=tr(A)/24 或纯 centered variance。这等价于同时把 w 和 parent_w 乘 sqrt(η) 表达非 bias 系数，再施加同一 dimensionless ridge；它**改变目标函数**，不是一个保持原解不变的数值预条件。

η=0 时必须返回原亲本的 no-op，不调用 solver；这是明示方法决策，不证明 bias 已最优。η>0 时使用一次有界 BVLS，原 value/local/bias box 不变，Q/K/feature preprocessing 不变，无 λ grid、无看 V1 选择 η 倍率。它没有在源代码中得到执行授权，也没有生成候选。

风险是较弱非 bias ridge 可能触发 box、放大弱特征/共线性和跨 subject 过拟合。新的强凸常数为 min(λ_w,λ_b)，需要按新对角 ridge 重新计算最优性界；不能沿用原 λ 下的 1e−17 数字。若一次新 fit 仍不改善，不能继续试倍率后将同一 V1 的最优一次称为独立验证。

可以保持原 gain>1/512、BA 下降≤1/50 门槛作探索性工程筛选。任何新一轮实际调用需要独立 narrow GO、完整 source/parent/profile/retained-input pins、独立成本和 lease admission；不得改名或续期旧 lease，亦不调用旧 StudyChain.close_generation 来冒充正式 112-generation 闭合。确认性泛化需要事先冻结的新、未用于方法选择的合法评估集与 authority；本包不请求读取 E。


## v2 勘误与静态范围

v1 原件保持不变。v2 只将错误的 Hessian trace 指标名改成最大本征值上界，并明确真实 trace 公式和外层计费窗口。原数值表达式、参数、方法与门槛均未改变。Fraction 用 hex 编码；24 个均值、24 个二阶对角量、24 个 h 分量以及聚合量的实际字节数取决于原件分母，静态不能断言超出 8 MiB，超过硬限额即失败。没有为估算大小执行诊断。

读取范围为冻结源、已完成的 cold receipt/terminal、原 integration/start/config/source manifests、原 head/fit/solver/numerical bounds 与 256 组 input/output 原件。curator 路径只用于输出目录隔离，不打开 curator 数据；诊断不打开 V1/V2/E payload，也不读取新的标签。
