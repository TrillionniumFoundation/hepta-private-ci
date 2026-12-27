# 独立后续路线：只验证正则化 H 的曲率与有预算整数商

状态：理论与算法设计，未实现、未运行 qualification。本文不属于首版 PSD-G 入口，也不为原 HeadStatistics 或 HeadSddMoments 增加隐含语义。首版使用 THEORY 的 Gram PSD 证明与原误差界即可，不需要这里的新曲率公式。

## A. 适用问题与曲率

沿主文相同有限域，令

\[
H=G+\delta I,\quad\delta=n\ell Q,\quad h=Qb+\delta p_0.
\]

这里允许 G 只满足对称和有限幅度等声明条件，尚未证明 G PSD。若一个可逆下三角整数 C 使

\[
B=CHC^\mathsf T,\qquad
\beta=\min_i\left(B_{ii}-\sum_{j\ne i}|B_{ij}|\right)>0,
\tag{A1}
\]

则主文的平方和恒等式给 B≽beta I。任意 x，取 y=C^−T x，得

\[
x^\mathsf THx=y^\mathsf TBy
\ge\beta\|C^{-T}x\|_2^2
\ge{\beta\over\|C\|_2^2}\|x\|_2^2
\ge{\beta\over F^2}\|x\|_2^2,
\quad F^2=\sum_{ij}C_{ij}^2.
\tag{A2}
\]

中间不等式来自 ||x||2=||CᵀC^−T x||2≤||C||2||C^−T x||2。因此 H 正定，声明二次目标有唯一最优点 p*=H^−1h。对实际候选 p 与 R=max|Hp−h|，

\[
\|p-p^*\|_2
\le{F^2\sqrt d\,R\over\beta}
\le{\alpha R\over\beta},\qquad
\alpha=dF^2.
\tag{A3}
\]

相应向上整数界为 E_H=ceil(alpha R/beta)。这里不能沿用原 delta 曲率，除非另有 G PSD 证明。beta 与 H 绑定，也就与 n、ell 绑定；修改 lambda 后必须重新核验。

F²>0 由 C 可逆保证；beta 为严格正整数，不允许零。对角预算逐减法适用，但在最后或任何即将使剩余变成零时须拒绝；可以在内层用 magnitude≥remaining 立即拒绝，只在 off-diagonal 项存在时使用，并在每行开头拒绝 remaining≤0。

## B. 有限整数范围

原正则范围 1≤ell≤2^32−1 与 n≤2^16 给 delta<2^72。令 L=nM²≤2^70、K=2^20、d≤65。利用 H=G+delta I 的结构，

\[
|(CH)_{ij}|,\ \text{其任意绝对部分和}
\le K(dL+\delta)
<69\,2^{90}<2^{97}.
\tag{A4}
\]

第二次乘法满足

\[
|B_{ij}|,\ \text{其任意绝对部分和}
\le dK^2(dL+\delta)
<4485\,2^{110}<2^{123}.
\tag{A5}
\]

所以矩阵乘加仍适合 i128，beta<2^123。完整拒绝行的 offsum 仍不应直接相加；用正剩余对角预算判断即可。

下三角非零系数最多 d(d+1)/2 个，所以

\[
F^2\le2145\,2^{40}<2^{52},
\quad
\alpha=dF^2\le139425\,2^{40}<2^{58}.
\tag{A6}
\]

原坐标 residual 的一般界与主文一致 R<2^104，即使 G 尚未 PSD 也成立。因此

\[
\alpha R<2^{162}.
\tag{A7}
\]

直接 u128 相乘不普遍安全。这个问题只出现在新的 H-only 误差公式；首版 PSD-G 用 dR<2^111 的原公式不受影响。

## C. 无需 U256 的有预算精确 ceil-mul-div

要求计算 ceil(alpha R/beta)，但只需接受不超过现有 u64 预算 Bmax 的结果。alpha<2^58、R<2^104、0<beta<2^123、0≤Bmax≤2^64−1。

先进行一次 u128 精确整除：

\[
R=\beta q_R+t,\quad0\le t<\beta.
\]

从最高位到最低位读取 alpha 的二进制位。对已读 prefix，维护

\[
\text{prefix}\cdot R=\beta q+s,\quad0\le s<\beta.
\tag{A8}
\]

初值 q=s=0。读取下一位 b∈{0,1} 时：

\[
u=2s+bt,\quad
q_{\rm new}=2q+bq_R+\lfloor u/\beta\rfloor,\quad
s_{\rm new}=u\bmod\beta.
\tag{A9}
\]

式 (A9) 展开即为新的 prefix 值 2·prefix+b 的商余数，因此是不含近似的归纳恒等式。任何一步 q_new>Bmax 时可以立即拒绝；因 R≥0，后续 prefix 只增加，最终商不会下降。若继续，始终 q≤Bmax。

全过程的无符号界为

\[
u<3\beta<2^{125},
\qquad
q_{\rm new}<2^{65}+2^{104}+2<2^{105}.
\tag{A10}
\]

故只需 u128 加、乘以二、比较、除法、取模；不形成 alpha R，不调用宽整数乘法。处理最多 58 个有效位。最终

\[
E_H=q+\mathbf1_{\{s>0\}}
\]

再与预算比较。若 q=Bmax 而 s>0，必须拒绝，不能截断成预算。R=0 时得到零；预算为零时也仅能接受 R=0。beta≤0 已在矩阵门拒绝；不能将除零路径留给此函数。

这里的操作数量是保守上界，不是已测速度。实现应保持前置类型/范围检查并继续用 checked 运算，不把理论域外输入静默截短。

### C.1 另一种固定 limb 方案

若实现偏好宽乘法，可用三 u64 limb 的 192-bit 非负数：R·alpha<2^162，beta·Bmax<2^187，都装入 192 位。先比较两者判断预算，再二分寻找最小 e 使 beta e≥alpha R，最多 64 级，不需要通用长除法。128×64→192 的乘法、进位与比较即可。

所以 U256 并非数学上必需；加入 U256 依赖只是另一工程选择。首版不应为未使用的 H-only 公式引入这种依赖或额外攻击面。

## D. 一个直接 u128 乘法确实溢出而预算本可接受的例子

取 d=2、n=2^16、ell=2^32−1，

\[
G=\operatorname{diag}(0,nQ^2),\quad b=0,\quad
\delta=(2^{32}-1)2^{40},\quad C=K I.
\]

G 可由所有 feature=0、bias=Q、目标=0 的真实行产生。令 prior=(-M,-M)、候选 p=(M,M)，两者都在参数域内。则

\[
R=2\delta M+nQ^2M
=(2^{32}-1)2^{68}+2^{91},
\]

\[
\alpha=2^{42},\quad
\beta=\delta K^2=(2^{32}-1)2^{80}.
\]

alpha R>2^141，不能放入 u128，但精确商

\[
\left\lceil{\alpha R\over\beta}\right\rceil
=\left\lceil2^{30}+{2^{53}\over2^{32}-1}\right\rceil
=2^{30}+2^{21}+1<2^{31}.
\tag{A11}
\]

因此预算 2^31 与 trust budget 2^57 可接受。直接 checked_mul 因超界而拒绝会是保守但不必要的数值拒绝；算法 (A9) 可以避免它。这是手推边界例，尚未作为执行结果。

## E. 给定工作例中，新曲率界反而更松

主文秩一 G、n=1、ell=Q/16 时，选择

\[
C_H=\begin{pmatrix}1&0\\-2&4\end{pmatrix}.
\]

直接展开：

\[
C_HHC_H^\mathsf T/Q^2
=\begin{pmatrix}65/16&-1/8\\-1/8&5/4\end{pmatrix},
\quad\beta=9Q^2/8,\quad F^2=21.
\]

式 (A2) 给 curvature≥3Q²/56，比实际原 PSD 界 delta=Q²/16 更弱。对于主文指定候选，R=13Q²/16，

\[
E_H=\left\lceil42\,{13/16\over9/8}\right\rceil
=31,
\]

而原 PSD-G 路线 E=26。二者不是不同最优点；差别只是可证明误差界的松紧。因此在能直接证明 G PSD 时，优先保留原公式更简单，也可能更紧。

## F. 独立类型和限制

若未来实现，只能由另一个不透明的声明正则化二次型类型进入专门编译路径。类型至少绑定完整 contract、n、原 G/RHS、ell、C、beta、F² 和摘要，明确只承诺 H 的正定性。

不能把该对象伪装成行构造 statistics、PSD Gram 或当前私有 RidgeMoments 的第三种无差别来源。特别地，主文第 10 节的 G 不定但 H 严格 SDD 例，会被本路线作为声明二次型接受；这与“有真实均方样本目标”是不同语义。

自动 C 提案仍可以失败，首版 PSD-G 的 incomplete 见证论证不能被 H-only 路线事后替换来更改原验收。任何 H-only 实现需独立协议与首跑记录。目前此附录只有证明与静态算法。
