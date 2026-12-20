# Q16 两分支 NDU 的精确整数比较与单调下界

## 0. 准确范围

本稿只提供静态数学/整数范围证明和固定14例菜单，不运行 H、编译、AST/import、原生函数或科学代码。ROOT 已明确独立 native 全域 profile 仅覆盖不超过64 ops 的范围；完整核超出该限制。因此不能把本数学证明、有限 native 测试或 encoding 成功称为工具已证明全域 lowering_refinement。实际 HIA 源码/IR、ABI、编译器与 native 输出仍需单独绑定验收。

固定 \(Q=65536=2^{16}\)，输入整数 \(0\le p,a,b\le Q\)。精确概率为 p/Q、1−p/Q，payoff 为 a/Q、b/Q。固定 \(\alpha=1/4\)，
\[
F(u)=9u/8+u^3/32.
\]
eta=1/32，非原 implicit 的1/64；本稿也不定义时间细分族 F_h。所有误差相对于这些精确量化输入的真实 U，不包含把原始实值输入编码到 p,a,b 的误差。

令 \(d=\max(a,b)-\min(a,b)\)，
\[
S=pa+(Q-p)b,\quad N=p(Q-p)d^2,\quad
\mu=S/Q^2,\quad v=N/Q^4,\quad C=\mu-v/4.
\]
由 [0,1] 支持，\(v\le\mu(1-\mu)\)，所以 \(0\le C\le1\)。F 严格增加，唯一真实根满足
\[
F(U)=C,\qquad 0\le U\le8C/9\le8/9<1. \tag{1}
\]

## 1. CE·Q 的精确 quotient/remainder

设 \(D=4Q^3=2^{50}\)。作两次 Euclidean division：
\[
S=mQ+r,\quad 0\le r<Q;\qquad
N=qD+n,\quad 0\le n<D.
\]
定义 \(t=4Q^2r<D\)，\(\delta=1[t<n]\)，
\[
C_{\rm floor}=m-q-\delta,\qquad
C_{\rm rem}=
\begin{cases}t-n,&t\ge n,\\D-(n-t),&t<n.\end{cases} \tag{2}
\]
因为
\[
QC=S/Q-N/D=(m-q)+(t-n)/D,
\]
(2) 恰为 canonical representation：
\[
QC=C_{\rm floor}+C_{\rm rem}/D,\quad
C_{\rm floor}=\lfloor QC\rfloor,\quad0\le C_{\rm rem}<D. \tag{3}
\]

无符号减法安全性并非默认：若 m<q，(m−q)+(t−n)/D<0，违背 C≥0；若 m=q 且 t<n，同样矛盾。因此 \(m\ge q+\delta\)，先减 q 再减 δ 都安全。

若 select 会先计算两个候选，不能先写出负的 t−n 或 n−t。可先用
\(e=\max(t,n)-\min(t,n)\)，再取
\(\mathrm{select}(t\ge n,e,D-e)\)；所有候选都在 u64 范围。t=n 必须选 e=0，不能误选 D。


## 2. polynomial trial 的同分母精确比较

对整数 trial \(0\le k<Q\)，令
\[
T(k)=36Q^2k+k^3,\qquad D_U=32Q^2=2^{37}.
\]
则 \(QF(k/Q)=T(k)/D_U\)。取
\[
F_{\rm floor}=T(k)//D_U,\quad
F_{\rm rem}=(T(k)\bmod D_U)\,8192,
\]
因为 \(D/D_U=2^{13}=8192\)，恰有
\[
QF(k/Q)=F_{\rm floor}+F_{\rm rem}/D,\quad0\le F_{\rm rem}<D.
\]
因此
\[
F(k/Q)\le C
\iff
[F_{\rm floor}<C_{\rm floor}]
\ \lor\
[F_{\rm floor}=C_{\rm floor}\ \land\ F_{\rm rem}\le C_{\rm rem}].
\tag{4}
\]
这是完全精确的整数比较，未分别截断 mean 与 risk。equality 分支必须允许“≤”，否则恰落 Q 网格的真实根会低一格，失去严格 <1/Q 误差。

## 3. 16个 greedy bits 与真实 floor 等价

初始化 k=0；按 j=15,14,…,0 固定16步，trial=k+2^j；若 (4) 成立则 k=trial，否则保留 k。没有数据依赖循环次数。

令 \(K=\lfloor QU\rfloor\)。由 (1)，\(0\le K<Q\)。第 j 步之前保持
\[
k\le K\le k+2^{j+1}-1.
\]
F 严格增加，trial 可行当且仅当 trial≤K。接受或拒绝后相应高位已定，余下范围为 \([k,k+2^j-1]\)。j=0 结束即 k=K。每个 trial≤Q−1，故16个 bits 足够，不需要第17位或 sentinel=Q 的可行比较。

所以最终
\[
k/Q\le U<(k+1)/Q,\qquad 0\le U-k/Q<1/Q. \tag{5}
\]
这比旧“独立 floor(mean)/ceil(risk)”界更强，但它是新算法；旧设计与反例单独保留。

## 4. 全部 u64 中间界

以下均在已声明的输入域成立，所有计算操作数须为 u64；不能先以 u32 算乘积再扩宽。

| 中间量 | 严格范围或上界 |
|---|---|
| Q−p、max(a,b)−min(a,b) | [0,Q]，减法顺序安全 |
| pa、(Q−p)b、S | 各≤Q²；S≤Q²=2³² |
| d² | ≤Q²=2³² |
| p(Q−p) | ≤Q²/4=2³⁰ |
| N=p(Q−p)d² | ≤Q⁴/4=2⁶² |
| m、r | m≤Q；r<Q |
| q=N//D、n | q≤Q/16=4096；n<D |
| t=4Q²r | ≤D−4Q²<D |
| e=abs(t−n)、D−e | e<D；D−e≤D |
| C_floor、C_rem | 0≤C_floor≤Q；0≤C_rem<D |
| trial | ≤Q−1 |
| 36Q²trial、trial³、T(trial) | T<37Q³<2⁵⁴ |
| T%D_U | <2³⁷ |
| F_rem=(T%D_U)·8192 | <2⁵⁰ |
| F_floor | <37Q/32=75776 |

逐乘形成 N 时，各前缀也不超过2⁶²；其他正乘积/和按表中的具体表达式逐步形成，均严格小于2⁶⁴。原始实数公式里的 Q⁴=2⁶⁴ **不可在 u64 运行时物化**。也不要把 (4) 改写为巨大交叉乘积再声称同样安全；quotient/remainder 分解正是避免该溢出。

输入域外不在本证明中。若 ABI 接受任意 u64，必须在调用前明确拒绝无效参数，或另定义有清楚错误输出的安全总函数包装。仅用会 eager-evaluate 的 select 包住 Q−p，不能证明越域输入安全。本稿不擅自把非法输入静默夹到合法值后当正常结果。

## 5. payoff 单调性与剩余范围

对固定概率 P=p/Q，真实 CE 对 payoff A,B 的导数为
\[
\partial_A C=P[1-\tfrac12(A-\mu)],\quad
\partial_B C=(1-P)[1-\tfrac12(B-\mu)].
\]
在 [0,1] 内非负。F inverse 与 floor 都单调，故新 k 对各 payoff 输入非减；允许量化平台，不能要求严格增加。

这是固定两分支算子的单调性。固定 profile、固定 Q 的核本身不证明连续时间一致性、边界比较或 HJB 收敛。完整多模态图、质量约束、共享参数全局最优、HIA 自举及训练均未闭合。整数 floor 输出也不是普通可微训练目标。

不能把两分支返回值反复折叠当作任意多分支 CE：非线性 risk/inverse 不具这种结合律。若原目标本来就是二元递归树，需按原树语义组合；本稿的14例只测单节点，不产生多分支等价或整图执行结论。
