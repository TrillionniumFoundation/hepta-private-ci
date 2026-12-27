# 原固定吸收 Poisson 无 Stop 方程的严格解析上端

本包新增一条证明和两个固定保存行的精确有理数代入。它不修改、不重新运行有限时域 N4 实验；不调用 risk、sqrt、exp、QP、Euler、ODE、模型、codec、native、H 或 Git。首次代入只能由 root 执行。`SOURCE_MANIFEST.json` 冻结本证明、单文件入口、协议及实际输入 pins。

## 1. 原模型、law、现金坐标

固定实际 scientific job `1a2b99cb4d3-49c7-177c`、source MF `a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614`。原完整 ZIP 是 24453995 字节，SHA256 `8c5337b0d313dea41551225c316483dadcee2659194f60945bd398db73674062`，53 成员。这里只复用其中已经保存的两个 development rows：P18_08、P31_06。

全部原 atom 权重先作为保存的精确二进制有理数，再除同一原总质量；不替换成 native 后续归一浮点词，也不把它们换成 Gaussian law。原 `jump_model.py` 定义

\[
S=G^{gross}_{stop15},\qquad
C=\mathrm{static}_{15}+\mathrm{critic},
\]
\[
c_m=\mathrm{dynamic}_{root}+\mathrm{current}_m+\mathrm{terminal}_m-\mathrm{static}_{15},
\qquad Y_{mj}=G^{gross}_{mj}-c_m.
\]

保存的完整外部净收益恒等于 `S−C` 和每个 `Y_mj−C`。系数 \(\rho,\kappa,A\) 来自同一 root 的公开实际 F64 词的精确有理重解释，law、payoff、系数、费用、预算不随机会时间变化。

定义

\[
a_m(u)=\sum_{j=1}^{2}w_{mj}(Y_{mj}-u),\quad
v_m(u)=\sum_{j=1}^{2}w_{mj}(Y_{mj}-u)^2,
\quad w_{mj}>0,\quad \sum_jw_{mj}=1,
\]
\[
\mathcal C=\{r\in[0,1]^4:\ \sum_mr_m\le1\},\qquad
g(s)=-A\tanh^2\sqrt{s}\quad(s\ge0),
\]
\[
h_r(u)=\sum_mr_ma_m(u)-\frac12\sum_mr_m^2
+g\!\left(\sum_mr_mv_m(u)\right)-\rho u-\kappa u^3,
\qquad H(u)=\max_{r\in\mathcal C}h_r(u).
\]

原 no-Stop 最优方程是

\[
U'(s)=H(U(s)),\qquad U(0)=S,\qquad 0\le s\le T=\frac14.
\]

这里的机会时间不声称是物理秒。零 rates 是等待：当 u>0 时仍有耗散。原方程不含立即 Stop 的障碍；本包也不将 Stop 加入原实验。

## 2. 完整统一条件

本命题只在原固定 domain 下使用：

\[
I=[-1/4,1],\quad S\in I,\quad Y_{mj}\in I,\quad S\ge0,
\]
\[
0\le\rho\le1/8,\qquad 0\le\kappa\le1/16,\qquad 0\le A\le1/4.
\]

控制集含 0 且紧；其 nonnegative rates、rate quadratic cost 和总强度门使用上述实际固定定义，不从单点最优 rates 反推整个控制集合。实际 source `fh_profile.py` 对 `k=cap=d=1,B=1,Λ=1` 及系数范围都有显式准入；下述脚本还从保存 exact words 独立核这些关系。

g 在零处连续可微。令 r=\(\sqrt{s}\)，s>0 时

\[
g'(s)=-A\frac{\tanh r}{r}\operatorname{sech}^2r,
\qquad g'(0)=-A.
\]

由于 \(0\le\tanh r\le r\) 和 \(0<\operatorname{sech}^2r\le1\)，在整个 s≥0 上有 \(-A\le g'\le0\)，且 g≤0、g(0)=0。这里是符号证明；代入脚本不会数值求 tanh 或 exp。

### 2.1 I 的不变性

下端 l=−1/4 时，选择 r=0 给 \(H(l)\ge-\rho l-\kappa l^3\ge0\)。上端 b_I=1 时，所有 Y≤1，所以每个 \(a_m(1)\le0\)；事件均值、负二次费用、风险和耗散对任意可行 r 都非正，因此 H(1)≤0。

各 h_r 对 u 局部 Lipschitz，且在紧控制集上一致；H 同样局部 Lipschitz。标量 ODE 存在唯一，边界向内保证从 S 出发的 U 始终在 I。此论证只为最优 H 提供 I；原任意固定策略的较大盒 J 不被改成 I。

### 2.2 K 是全 I 的统一界

在 I 上，D_I=5/4、M_I=1，\(a_m'(u)=-1\)，\(v_m'(u)=-2a_m(u)\)，而 \(|a_m(u)|\le D_I\)。所以对所有可行 r 和所有 u∈I，

\[
|h_r'(u)|\le
\sum_mr_m(1+2AD_I)+\rho+3\kappa M_I^2
\le1+2A\frac54+\rho+3\kappa
\le\frac{31}{16}=:K.
\]

相同控制集合的 supremum 保留此 Lipschitz 常数，即 \(|H(u)-H(v)|\le K|u-v|\) 对整个 I 成立。这个 K 由固定系数域和控制集推导，不是从两行、20 个 oracle 或已保存轨迹点估计。实际保存的较紧 `contract.optimal.K` 也核为同一公式且≤31/16；最终证明仍统一使用31/16，不做数据驱动选常数。

## 3. Stop-anchor 的耗散与严格差距

另外核每个模态在同一 S 处的原保存均值

\[
a_m(S)\le0\quad(m=0,1,2,3).
\]

对任意可行 r，\(r\cdot a(S)\le0\)、负二次费用≤0、g≤0；r=0 使这三项之和恰为0。因此

\[
H(S)=-\rho S-\kappa S^3=-b,\qquad b:=\rho S+\kappa S^3.
\]

**严格结论另需 b>0。** 非负系数本身不足以给出严格差距，脚本必须在保存完整推得返回之后检查该严格门。a≤0 只要求同 law 的模态均值；不要求每个吸收 Y 都逐点≤S。

因为 H(S)≤0，常数 S 是上解，标量比较给 \(U(s)\le S\)。也可直接对 \((U-S)_+\) 用 \(H(U)\le H(S)+K(U-S)\le K(U-S)\) 和 Gronwall 得出。于是 \(D(s)=S-U(s)\ge0\)。U、S 都在 I，故

\[
H(S-D)\le H(S)+KD=-b+KD,
\qquad D'(s)\ge b-KD(s),\quad D(0)=0.
\]

乘积分因子 \(e^{Ks}\) 并积分：

\[
D(T)\ge\frac bK(1-e^{-KT}).
\]

对 x≥0，\(e^x\ge1+x\)，因此 \(1-e^{-x}\ge x/(1+x)\)。不进行数值 exp 求值，就可得到

\[
D(T)\ge\frac{bT}{1+KT}.
\]

在固定 T=1/4、K=31/16 下，\(1+KT=95/64\)，于是精确有理数形式为

\[
\boxed{U(T)\le S-\frac{16b}{95}}.
\]

同一个 C 最后只扣一次：

\[
\boxed{U(T)-C\le S-C-\frac{16b}{95}<S-C\quad\text{当 }b>0.}
\]

这严格低于的是**同现金坐标、同费用决策位置的 Static15**。若另允许支付 critic 前直接输出，参考应写为 S−static15，属于另一个菜单位置；本包不改变任何原收费或在非线性耗散内平移 common fee。

## 4. 与原 N4 区间的合法交集

设先前已验证的原 exact enclosure 为 \(U(T)\in[L,B]\)，同费用净区间为 \([L-C,B-C]\)。新证明只给新的解析上端 \(B_*:=S-16b/95\)，所以

\[
U(T)\in[L,\min(B,B_*)],\qquad
U(T)-C\in[L-C,\min(B-C,B_*-C)].
\]

脚本将完整保存旧区间、新上端和新交集，**之后**检查两个交集非空、收费对应和严格低于 Static15。空交说明来源/条件/原证明之间存在不一致；必须失败并保留原字，不能扩大区间、删除负结果或修改原有限时域结果。

原 N4 两区间包含对应 Static15 是历史真实读回结论，保持不改。加入全域结构证明后能够收紧，并不意味着原 solver 曾给出同样严格上端，也不意味着另求了一次最优策略或策略 ODE。原 held-policy W≤U 的既有关系可以继续使用，但本次两个命名代入只返回最优 U 的新上端/交集，不新增另一组 held-policy 求解。

## 5. 实际读取与有限声明

入口完整流读原 ZIP 的53成员，检查整档 SHA、命名空间、每成员大小/SHA/CRC/EOF、原 FILE_MANIFEST、所有40原 source members、SOURCE_BEFORE/AFTER、原 scientific normal4 和 receipt/两流绑定。其独立读回范围不冒充重新执行4767次边界或重新证明所有原 N4 数值 primitive。

`FULL_RETURN.json` 的 `rows.$tuple` 是两行完整保存值。每行 `original_anchor_model_return` 与 `new_expanded_contract_return` 给出 `TRACE.jsonl` 的 offset/bytes/SHA；脚本先保存完整原 JSONL 返回，再核完整行边界和 case/role/sequence。`record.value` 保持原 typed JSON；只把所需 `$fraction` 解码为 Python Fraction，保留 `$tuple` 语义，整数不经过 JavaScript Number。

每行核 S/C/系数/全 I/K/T、四个原 a、归一 law、原 gross→Y→完整 net 的费用关系。已保存均值恒等式只作有理数一致性核对，不成为新 moment oracle。仅有两个新命名代入 `SG01_P18_08`、`SG02_P31_06`：推得 b、gap、upper、intersection 后完整落盘，再检查资格。失败保留完整已完成前缀及异常；不自动重试、不换数据、不改门槛。

这是一条固定新吸收 Poisson 实数模型上的证明，使用原 F64 词的精确有理重解释。它不证明整个 IEEE 图、原 B2/C0 或 N7 action CE 的相同严格结论，不证明新的 learned generator/encoder、未见数据泛化、真实硬件成本或更长时域。整个脚本仍不得调用科学或候选模块。
