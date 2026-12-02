# 固定 Q24 候选的整数 ridge 残差证书

本 stage 是解析证明和短 Fraction oracle；没有修改原生 fitter。它直接核验最终 Q24 参数的**实数 affine SUM-ridge 目标**，不要求信任产生参数的 FP64 solver、BP 或权重编辑器。它不证明泛化、来源授权、真实行动效果或 PoUW 奖励资格。

运行：

```sh
OPENBLAS_NUM_THREADS=1 python qualification/cell_ridge_certificate_17dd/exact_residual_check.py
```

本次约0.026秒。8个随机Q24数据集均用 Fraction 精确正规方程解验证 gap；54个极值案例验证有界整数算法及阈值比较。所有证书不等式和 truncation 桥接断言均使用精确有理数。JSON中的float字段仅便于阅读，不参与判定。

## 1. 适用范围与整数残差

令 `Q=2^24`，含bias的特征整数为 zi，目标整数为yi；bias特征恒等于Q。数据矩为

\[
S=\sum_i z_i z_i^T,\quad T=\sum_i y_i z_i^T.
\]

S/T为Q48整数矩。候选参数整数矩为 W，parent整数矩为 Wp，均包括bias。只接受显式正整数L，`1≤L≤10^6 Q`，证书定义的ridge为 `λ=L/Q`。这一范围覆盖当前edge objective的Q24系数，不覆盖所有fitter允许的任意f64系数。比如f64的0.1不能精确表达为整数L/Q；不得通过四舍五入把它悄悄替换成相邻Q24计划。

精确实数正规方程的矩为

\[
H=S/Q^2+(L/Q)I,\quad B=T/Q^2+(L/Q)(W_p/Q).
\]

直接对最终 `Wq=W/Q` 计算残差：

\[
R=W_qH-B=r/Q^3,
\quad\boxed{r=WS+Q\bigl(L(W-W_p)-T\bigr)}.
\]

这一步完全用整数完成。它认证指定lambda下的候选目标误差，不声明该lambda一定等于某个未提供的f64 fit plan。

由于S确实来自有效样本外积之和，`H≽λI≻0`。实数唯一最优为W*。令E=Wq−W*，则R=EH，配方得到

\[
J(W_q)-J(W_*)=\operatorname{tr}(EHE^T)
=\operatorname{tr}(RH^{-1}R^T)
\le\|R\|_F^2/\lambda.
\]

故一个无需FP64残差或条件估计的证书为

\[
\boxed{0\le J(W_q)-J_*\le
\frac{\sum_{a,b}r_{ab}^2}{LQ^5}}.
\]

**PSD前提不可省略。** 矩尺寸和entry范围正确，并不证明S是合法Gram。当前stats的字段私有、无反序列化，构造与merge来自已验证行，可以保持此不变量。若未来接收外部任意矩，还必须证明该不变量与来源/内容绑定，不能靠此残差式替代数据验证。

## 2. i128中间值与乘法顺序

现有界为 `n≤256,p≤65,k≤17`，每个feature/target/参数绝对值至多 `M=8Q`。包括bias在内：

\[
|S_{ij}|,|T_{aj}|\le nM^2\le2^{62}.
\]

对每个残差entry，用如下顺序逐项checked计算：先累加 `W_aj*S_ji`，再计算 `delta=W_ai−Wp_ai`，`prior=L*delta`，`offset=Q*(prior−T_ai)`，最后相加。每个中间值的绝对值都由下式各项的非负和控制：

\[
|r_{ai}|\le npM^3+Q(2LM+nM^2)
\le(512\cdot256\cdot65+16\cdot10^6+64\cdot256)Q^3
=24{,}536{,}064Q^3<2^{97}.
\]

因此经范围验证的数据在signed i128中安全；代码仍应对乘法/加减使用checked运算，失败返回错误。不能把这一界误用于任意外部矩、任意权重或无界维度。

平方和最多有 `kp≤1105` 项。即使每个r可放进i128，平方和可超过128位；本次stress实际达到204位，直接平方或累加到u128会溢出。

## 3. 无新BigInt依赖的向上舍入界

令 `b=bit_length(max|r|)`，选 `s=max(0,b−58)`。逐项计算

\[
a_i=\lceil |r_i|/2^s\rceil,\quad N=\sum_i a_i^2.
\]

使用 `(r>>s)+has_nonzero_low_bits` 实现ceil，避免 `r+2^s−1` 溢出。此时 `a_i≤2^58`，故

\[
N\le1105\cdot2^{116}<2^{127},\quad
\sum_i r_i^2\le N2^{2s}.
\]

再令 `D=N/L + (N%L != 0)`，得到精确向上界

\[
\boxed{J(W_q)-J_*\le D\,2^{2s-120}}.
\]

所有平方、累加、ceil除法均可checked-u128完成。输出表示为 `(mantissa:u128,binary_exponent:i32)`；非零mantissa移除尾零并把移除位数加入exponent，零规范化为 `(0,0)`。不经过f64，不使用不受控截断，也不在overflow后继续返回证书。

s=0时整数平方和精确，最后ceil除法的绝对放大量小于 `2^-120`。s>0时先向上舍入每个残差，仍严格保守；不能为了更紧的数字改成向最近值舍入。

### 精确阈值比较

比较 `m1*2^e1≤m2*2^e2`：先处理零；再计算 `t=bit_length(m)+e`，**使用i64**相加，接受任意i32的threshold exponent。t不同时直接比较t。t相同时，指数差恰等于两个mantissa位数之差，绝对值≤127；只把较短的mantissa左移到较长者的位数，结果位数仍≤128，因此不会溢出。最后比较u128。不能先盲目shift，也不能把bound转float比较。

## 4. 实数affine目标与实际Q24推理目标

上面的证书直接覆盖 `J(Wq)`，其中预测是实数 `g=Wq zq`。现有Cell kernel将完整整数仿射累加和除Q，并向零截断一次。记实际预测为q、`δ=q−g`，则每个输出 `|δ|<1/Q`。

两个目标的parameter drift完全相同，只有task loss不同：

\[
J_{native}(W_q)-J_{real}(W_q)
=\sum_i\bigl(2(g_i-y_i)\delta_i+\delta_i^2\bigr).
\]

利用实际观测误差 `e_native=q−y` 可得

\[
\boxed{|J_{native}-J_{real}|
\le\sum_i(2|e_{native,i}|/Q+1/Q^2)}.
\]

对通过native输出范围gate的候选，q与target都在±8内，故还可用统一界

\[
\tau_{max}=nk(32/Q+1/Q^2).
\]

例如第0个Fraction fixture的真实affine gap为 `6.85e-15`，严格残差上界为 `4.72e-13`；但native objective减real objective为 `−4.21e-8`，逐行truncation桥接界为 `1.02e-6`。这说明二者不能互换，native task loss甚至可以因截断而低于实数最优目标。当前stats没有逐行feature/target，不能仅由Gram/RHS恢复这类非线性截断误差；需要实际评估行，或使用上述统一保守界。

若要比较native可行集中的最优值，设ε为残差证书上界，τcandidate为候选桥接界，τmax对所有通过范围gate的可行head都成立，则

\[
J_{native}(W_q)-\min_{\text{native feasible }V}J_{native}(V)
\le\varepsilon+\tau_{candidate}+\tau_{max}.
\]

这是额外的保守桥接定理，前提和误差项都不可省略。即使成立，它仍只界这个固定有限数据目标，不界真实任务或泛化。

## 5. 独立fixture与实现边界

`fraction_fixture.json`保存原始Q24 features、targets、非零parent、候选系数，以及canonical bound。第一个fixture的ridge为Q/8，可被f64精确表达；后续原生stage可让真实fitter生成artifact，再比较此独立Fraction结果。

第二个fixture有64非bias特征、17个训练输出、1条全零输入。parent所有训练参数−8，candidate所有训练参数+8，uncertainty全零且冻结，目标−8，ridge=10^6。候选实际输出+8，仍在合法范围；原始残差平方和达202位。其精确affine gap为282880004352，期望canonical上界为 `2488238870683430985895265 * 2^-43`，可测试宽整数路径，不能偷偷降精度。

证书stage还需绑定同cell、feature ABI、维度、原parent、相邻generation及冻结uncertainty/abstain语义。输出的source/candidate/lambda承诺只绑定内容，不赋予权威。计算成本应另记：残差有 `kp(p+2)` 个整数乘积，bound有kp次平方；hash、分配和其余操作还应计入certificate自身elapsed，不能说它是fit外的免费端到端加速。
