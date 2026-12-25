# 常系数 affine NDU 的有界整数系数参考核

本块把已发布的时长桥接推导中的数值方案具体化为可执行整数算法。输入定义一个模型时钟区间和精确 Q32 参数，输出包含真值的系数区间、Q32 近似值及绝对误差。它没有读取设备时钟、Observer 或 Ledger，没有产生训练样本，也没有执行 Rust/HIA。原宿主时长、当前终局来源、费用 profile、Decision 前缀和反馈尾段仍由各自 producer 负责。

## 1. 输入域与目标

设整数输入为 n、d、c，满足

\[
0\le n\le600\times10^9,\quad 0\le d\le8\,2^{32},\quad |c|\le8\,2^{32}.
\]

模型定义 t=n/10^9、δ=d/2^32、a=c/2^32；不是先有未说明的实数再忽略其量化误差。算法计算

\[
D=e^{-\delta t},\qquad H=\int_0^t e^{-\delta s}ds,\qquad B=aH.
\]

δ=0 时 H=t。采用明确上界是为了证明该参考实现的循环和字宽；范围外返回错误，不截断输入。其他参数域可以另外推导实现。当前接口用普通整数，没有提供模型训练、Ledger 写入或 activation 权限。

## 2. 缩放与初始包围

取最小非负 k，使 r=δt/2^k≤1/2。最大 δt 为4800，因此 k≤14。令 s=t/2^k，S=2^56。对任何非负有理数 q，整数 floor(Sq)、ceil(Sq) 构成向外舍入的 Q56 区间。

代码直接对整数分子作除法：

\[
Sr=\frac{dn\,2^{24}}{10^9 2^k},\qquad Ss=\frac{n\,2^{56}}{10^9 2^k}.
\]

不存在先调用浮点 exp 或先把极小时长四舍五入为零的步骤。对项 v_j=r^j/j!，从 v_0=1 起，用非负区间乘法与除法归纳构造 v_j 的下上界。由于分母为正，floor/ceil 保持包含关系。再除以 j+1，得到 r^j/(j+1)! 的包围；加项取同侧边界，减项交换上下边界。

定义

\[
P_m(r)=\sum_{j=0}^m\frac{(-r)^j}{j!},\qquad
Q_m(r)=\sum_{j=0}^m\frac{(-r)^j}{(j+1)!}.
\]

Taylor 的积分余项给出：偶数阶 P_16≥exp(-r)，奇数阶 P_17≤exp(-r)。将同一带符号余项对 v∈[0,1] 积分，得到

\[
Q_{17}(r)\le\int_0^1e^{-rv}dv\le Q_{16}(r).
\]

因此 P_17 的计算下界与 P_16 的计算上界包围 D(s)；Q_17 的下界与 Q_16 的上界乘以 s 的正区间包围 H(s)。代码与已知函数范围 D∈[0,1]、H/s∈[0,1] 求交。每个原区间与这个已知范围都包含真值，所以求交保持包含。n=0 时 s=0，H区间精确为零；δ=0 时 r=0，D区间精确为一。

这里没有把用高精度算得接近真值当作误差证明。包含关系来自 Taylor 余项符号及逐操作向外舍入；独立 Decimal 检查用于发现代码错误。

## 3. 倍增保持包围

常系数段满足半群关系

\[
D(2s)=D(s)^2,\qquad H(2s)=H(s)(1+D(s)).
\]

两个表达式在 D,H≥0 时对每个变量单调。若旧 Q56 区间为 [L_D,U_D]、[L_H,U_H]，新的边界为

\[
L_D'=\lfloor L_D^2/S\rfloor,\quad U_D'=\lceil U_D^2/S\rceil,
\]
\[
L_H'=\lfloor L_H(S+L_D)/S\rfloor,\quad
U_H'=\lceil U_H(S+U_D)/S\rceil.
\]

代码先计算全部新边界，再赋值，避免用新 D 与旧 H 混算。每阶段与 D≤1、H≤当前累计时间的已知范围求交。归纳 k 次后，即得到完整 t 的真值包围。D、H 的误差可能相关；区间运算只要求包含关系，不要求它们统计独立。

## 4. 符号、Q32 与误差接口

a 可以为负。计算 cL_H、cU_H 的最小值和最大值，再分别向下/向上除以2^32，得到 B 的 Q56 区间 [L_B,U_B]。负数除法按数学 floor/ceil 处理，不能改为向零截断。

对 Q56 区间 [L,U]，Q32 近似使用

\[
q=\operatorname{RN}_{\rm even}\left(\frac{L+U}{2\,2^{24}}\right),\qquad
E=\max(|q2^{24}-L|,|q2^{24}-U|).
\]

若真值 z∈[L/S,U/S]，则 |q/2^32-z|≤E/S。这给出接口里的 discount_error_q56、instant_error_q56；不再额外重复添加一次输出舍入误差。代码同时保留区间，便于后续使用更细的有向界。

若真实 continuation ξ 本身就是精确 Q32 值、|ξ|≤M，原 Q32 最近偶数乘法成功，则单步未投影目标误差不超过

\[
\epsilon_B+M\epsilon_D+2^{-33}.
\]

若实际输入另为真实 continuation ξ 的近似 ξ̂，且 |ξ̂−ξ|≤εξ，则上述误差另加 D̂·εξ，其中 D̂ 是实际传入的非负 Q32 discount。多步传播、投影偏移和最终 Q24 转换继续使用既有桥接文档的公式。参考核允许 B 最大绝对值4800；这并不表示旧 [-8,8] terminal 或任意原递归 bounds 接受该值。实际 adapter 仍必须核原 instant/terminal 域，并分别处理投影和错误；不把超域值装进旧标签。

## 5. 字宽与终止

所有下列界适用于整个声明输入域，测试向量没有代替这些界：

| 中间量 | 绝对值界（最后的2次幂为严格上界） |
|---|---|
| dn | 2^75 |
| dn·2^24 | 2^99 |
| n·S | 2^96 |
| n·S·2^stage，stage≤14 | 2^110 |
| Taylor 正项乘 r 的 Q56 分子 | S²=2^112 |
| 18项部分和 | 18S<2^61 |
| 初始 H 的乘积分子 | 600S²<2^122 |
| 倍增 H 的乘积分子 | 1200S²<2^123 |
| c·H_Q56 | 4800·2^88<2^101 |
| 输出中点分子 | 9600S<2^70 |

Taylor 项的上界归纳不超过 S；H 的每阶段上界由时间包围限制为不超过600S，D不超过S，所以表中乘积界在每次计算前成立。除法的分母为正；ceil 用 quotient 加非零 remainder 指示，不构造可能更大的 numerator+denominator。所有数均能在有符号128位中表达。代码检查主要乘积与有符号部分和不超过2^127-1；范围选择循环至多14次、Taylor恰17次、倍增至多14次。

该结果给 Rust i128/u128 移植一个具体范围契约。当前 HIA advertised scalar 最大为u64，仍需实际的多字乘除、符号处理、循环/操作数上限和生成码验证；本结果没有声称已在 HIA执行，也不把128位表达式直接缩成64位。

## 6. 验证计划和来源

独立 reader 固定200位 Decimal 精度，覆盖零/极小/最大输入、缩放边界及相邻纳秒、正负 intercept、非法域和有符号 half-to-even。它比较三个包围区间、显式误差以及每例四个 continuation 的单步误差。数学 fixture 是确定性数值输入，不是实测执行时长或新训练样本。代码与文档先固定，再执行并保留完整向量和摘要。

既有接口来源：[固定 L1 recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-ndu/src/recursive.rs) 与 [fixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-ndu/src/fixed.rs)。前者要求来源由上游核验、discount∈[0,1]、instant在给定bounds中；后者使用 checked 输出转换和Q32最近偶数乘法。此前完整时长/目标分析见 [6b06a04b 固定桥接推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b06a04b7be50031d50cb8033383c3c60bbc2399/experiments/multimodal_output_portfolio/audit_20261218_1786/duration_affine_target_error_bridge_zh.md)。
