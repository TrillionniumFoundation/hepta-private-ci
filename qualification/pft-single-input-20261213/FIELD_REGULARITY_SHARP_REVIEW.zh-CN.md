# Sharp 正则性证明：独立解析审阅

日期：2026-12-14 UTC。对象 FIELD_REGULARITY_SHARP.zh-CN.md，源 SHA256：f710eb3bd978850adedbd9d9dabd09a821e290dd8201d624f5bffd0f7a91fbc9。

## 结论

主定理通过。L/(sqrt(2) epsilon)、d=1 的 3sqrt(3)L/(8epsilon)、范数/残差界和该构造族的 uniform 可行条件均正确，未发现阻塞性数学错误。本次仅作解析审阅，没有另开模型实验。

另有一个可加强第4.2节的结果：m=1、d>=2 时，取 eta=0 的单一非光滑函数，D_epsilon 的全局 Lipschitz 半范数也恰为 L/(sqrt(2)epsilon)。原文 eta>0 的逼近论证本身有效，并不构成错误。

## 任意线段与导数

在有限线段 h(t)=h0+t v 上，s∘h 是 Lipschitz，因而绝对连续；沿该线段几乎处处导数 a 存在且 ||a||<=L。h/(||h||²+epsilon²) 光滑、有界，逐坐标乘积规则使 D_epsilon∘h 绝对连续。这里没有将全空间 Rademacher 零测集错误地限制到一条特殊直线。

对非退化线段，h=0 至多出现一次，不妨碍沿线积分；退化线段结论显然。还可由 ||D_epsilon(h)||<=L||h||²/epsilon² 直接看出 D_epsilon 在原点 Fréchet 导数为零，但原证明无需该补充也完整。

令 A=r²+epsilon²，u=h/r，c=<u,v>，q=(epsilon²-r²)/A，w=v_perp+q c u，则直接微分确得

D'=(a h^T+s w^T)/A。

Frobenius 交叉项为 <a,s><h,w>，且 <h,w>=rqc。结合 ||a||<=L、||s||<=Lr，得到原文的平方导数上界，维数与范数类型均一致。

## 关键平方配方

b=(1-q²)|c| 时，关键等式两边展开都等于

2-2q²-b²+2b|q|，

所以确实等于 2-q²-(b-|q|)²<=2。再代入 r²/A²=(1-q²)/(4epsilon²)，得到 L²/(2epsilon²)，开方无缺失系数。

代数等号条件 q=0、b=0 对应 r=epsilon、c=0，d>=2 时可行。m>=2 的线性投影例子给出两个 Frobenius 正交的外积，每项系数 L/(2epsilon)，因此精确达到上界。输入和输出基向量属于不同空间，但原文已标明。

## 标量输出：原逼近例子与更强的单函数例子

标量 min/max 保留共同 Lipschitz 上界，故 s_eta 的全局 L-Lipschitz 性与 s_eta(0)=0 正确。指定点附近仿射和正分支严格选中，导数表达式成立。建议将“故沿e2有 s_eta=...”明确为“在该点，函数值为...，沿e2导数为...”，避免将点值误读成整个邻域恒值。

还可以令

s0(h)=L max{0,min(||h||,epsilon+h2)}。

这个固定函数仍全局 L-Lipschitz 且零点锚定。取 h_t=epsilon e1-t e2，0<t<epsilon，则

s0(h_t)=L(epsilon-t)，

D_epsilon(h_t)=L(epsilon-t)(epsilon e1^T-t e2^T)/(2epsilon²+t²)，

D_epsilon(h_0)=L e1^T/2。

于是

[D_epsilon(h_t)-D_epsilon(h_0)]/t
→ -L(e1^T+e2^T)/(2epsilon)。

||h_t-h_0||=t，故差商范数趋于 L/(sqrt(2)epsilon)。结合全局上界，单个 s0 的 D_epsilon 已有恰等于该常数的 Lipschitz 半范数。该论证直接使用一侧差商，不要求 s0 在 h_0 全可微，也不声称某一对互异点的差商必须精确取到上确界。

因此可以增强结论为：d>=2、任意 m>=1 的常数均 sharp；m>=2 有线性达到例子，m=1 有固定非光滑达到例子，以及原 eta>0 的局部严格分支逼近族。

## d=1 的常数

|c|=1 后因子是 (1-z)(1+z)^3。导数 2(1+z)^2(1-2z) 正确，最大值在 z=1/2 为27/16，因此平方界是27L²/(64epsilon²)，开方为3sqrt(3)L/(8epsilon)。

线性 s(h)=L h a 在 |h|=epsilon/sqrt(3)，即 q=+1/2，满足等号条件。虽然代数最大值也允许 q=-1/2，sharpness 证明只需一个可行例子，不需要声称两个分支都能同时饱和。

## 残差和 uniform 条件的量词

残差恒等式正确，L epsilon/2 由线性 s 在 r=epsilon 达到。范数界L一般在r趋于无穷时取上确界，原文没有误称有限点必定达到。

若同一个epsilon必须对整个零点锚定L-Lipschitz函数类及所有h同时保证误差<=delta和Lip<=K，则残差sharp性迫使epsilon<=2delta/L，正则性sharp性迫使epsilon>=L/(sqrt(2)K)。两者同时可行当且仅当delta K>=L²/(2sqrt(2))。d=1同理得到delta K>=3sqrt(3)L²/16。原文正参数假设和L=0处理正确；两个最坏例子不同也不影响全类一致保证的必要性。

这些必要条件限定于当前构造、全空间域和统一量词，不能直接移植到其他编辑算法、某个固定s、有限数据点、更小的状态域或改变epsilon选择量词的问题。例如线性s(h)=Ah可另取D(h)=A，同时零误差和零Lipschitz常数，说明该构造族条件不是一般算法不可能性定理。

## 实验含义

Euclidean向量常数与逐坐标/输出ℓ∞常数的区分正确，sqrt(m)一般不能省略。硬门控在非零h0上的非零跳量，经正分母外积仍非零，分母正则化不会补出连续性。本文没有把精确实数界当作FP32/FP64区间证书，也没有把点态拟合、连续性或条件数当成完整LLM端点可识别性与泛化保证。

## 可采用的审阅状态

独立解析审阅通过：任意线段的绝对连续性、平方配方、两类维度的sharp常数、限定于此构造族的uniform可行条件均已核对。标量输出可用eta=0再增强为单一非光滑函数达到全局Lipschitz半范数。原有逼近证明仍然有效。
