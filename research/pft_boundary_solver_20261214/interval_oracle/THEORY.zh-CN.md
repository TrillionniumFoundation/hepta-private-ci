# 固定 binary64 输入的 reward/JVP 向外区间参考

日期：2026-12-14。这个独立小规模参考程序补的是**机器输出到精确矩阵作用之间的总误差上界**。它没有修改前两轮冻结 worker，没有把高精度比较余量当作严格舍入界，也没有把参考程序当成高效生产核。

## 1. 问题与固定域

输入为有限的 binary64 矩阵 $Q,R,E,D$ 和行向量 $p,v$。每个输入数都按其实际二进制位所代表的精确有理数解释；这里不把十进制书写的 `0.1` 当作精确的 $1/10$。

目标是

\[
 x=p e^{tQ},\qquad C=\int_0^t p e^{uQ}R\,du,
\]

以及在固定 $t,\lambda,N,m$ 下，对 $(Q,R,p)$ 沿 $(E,D,v)$ 的方向导数。令

\[
 A=\begin{pmatrix}Q&R\\0&0\end{pmatrix},\qquad
 \dot A=\begin{pmatrix}E&D\\0&0\end{pmatrix}.
\]

当前实现限于：状态数 $1\le n\le12$、reward 通道 $1\le s\le2$，矩阵元素绝对值不超过 64，初态及其方向元素绝对值不超过 16；$1/4\le\lambda\le64$、$0\le t\le4$、$0\le N\le80$、$1\le m\le8$。再要求

\[
 z=\lambda t/m\le16,\qquad
 c=\max(1,\|I+Q/\lambda\|_\infty)\le2,
 \qquad (c-1)\lambda t\le128.
\]

所有这些检查都用精确有理数完成。超出域时拒绝；中间浮点结果溢出或非有限时也拒绝，不把其转成有效输出。

本文覆盖原始重复整块增广的有限多项式，不覆盖 `preserve_accumulated_rewards=True`。$Q,R,E,D$ 在该固定调用内不变。这里的 $t/m$ 是精确有理除法；被测浮点核在计算 $h,z$ 时产生的舍入差也被最终总误差包含。

## 2. 算术假设与执行守卫

区间四则依赖 IEEE binary64 的基本运算：每次有限实数四则运算的机器结果须处于精确结果的相邻可表示舍入位置之内，并且 `math.nextafter` 返回指定方向的相邻可表示值。通常的 IEEE 正确舍入满足此要求。该假设适用于 oracle 本身；被比较的核只需给出有限 binary64 输出，其内部是否使用 BLAS、FMA 或其他求和次序不影响后面的距离证明。

`check_binary64()` 检查 radix=2、mantissa=53、max exponent=1024，并在每次独立 `enclose()` 入口执行两个有理等式守卫：

\[
 \operatorname{Fraction}(\texttt{normal\_min}*0.5)
 =\operatorname{Fraction}(\texttt{normal\_min})/2,
\]

\[
 \operatorname{Fraction}(\texttt{smallest\_subnormal}*2)
 =2\operatorname{Fraction}(\texttt{smallest\_subnormal}).
\]

还要求最小次正规数恰为 $2^{-1074}$。这会拒绝所检查的 FTZ/DAZ 行为。仅核对存储位数不足以支持单步 `nextafter` 外包围：若 `normal_min*0.5` 被清成零，一个最小次正规 ULP 不能覆盖这个差距。

这些守卫和定向算术检查不是对 Python/CPU 的形式验证，也不声称穷尽所有硬件错误模式。保证的适用条件是上述明确算术语义；代码把易遗漏的 gradual-underflow 条件纳入了独立入口。

Python 的 [Fraction 文档](https://docs.python.org/3/library/fractions.html) 说明从 float 构造时保留该数的精确数值；[math 文档](https://docs.python.org/3/library/math.html#math.nextafter) 给出相邻浮点步进语义。本报告使用这些基础语义，并完整给出具体外包围推导；不宣称发明区间算术。

## 3. 正指数的有理上下界

对 $0\le q\le128$，取整数 $M\ge96$ 且 $M\ge4\lceil q\rceil$，定义

\[
 L_M(q)=\sum_{k=0}^{M}\frac{q^k}{k!},\qquad
 r_M(q)=\frac{q^{M+1}}{(M+1)!}
             \frac1{1-q/(M+2)}.
\]

正项指数级数中，从第一项遗漏项往后，相邻项比值不超过 $q/(M+2)<1$，因此

\[
 L_M(q)\le e^q\le U_M(q):=L_M(q)+r_M(q).
 \tag{I1}
\]

左右两边均可用 `Fraction` 精确计算。取倒数得到

\[
 U_M(q)^{-1}\le e^{-q}\le L_M(q)^{-1}.
 \tag{I2}
\]

当 $q=0$ 时直接返回 $[1,1]$。oracle 不调用 `math.exp`、`math.log`、SciPy CDF 或 mpmath 来产生任何严格界。

## 4. 从有理 CDF 下界到有理截断尾上界

记 $\mu=cz$。对 $j\ge0$，利用 (I2) 定义

\[
 \underline F_j(\mu)
 =U_M(\mu)^{-1}\sum_{k=0}^{j}\frac{\mu^k}{k!}
 \le \Pr(\operatorname{Pois}(\mu)\le j).
\]

对 $j<0$ 取零。所有 $\underline F_j\in[0,1]$，这个范围也以有理数检查。于是全局尾的上界为

\[
 \overline T_0=1-\underline F_N^m,
 \qquad \overline T_1=1-\underline F_{N-1}\underline F_N^{m-1}.
\]

若 $m\ge2$，

\[
 \overline T_2=1-\left[
 \frac1m\underline F_{N-2}\underline F_N^{m-1}
 +\frac{m-1}{m}\underline F_{N-1}^2\underline F_N^{m-2}
 \right];
\]

若 $m=1$，取 $\overline T_2=1-\underline F_{N-2}$。乘积对每个非负 CDF 单调递增，故这些都是对应 $T_j$ 的上界。增长因子取

\[
 \overline a=U_M((c-1)\lambda t)\ge e^{(c-1)\lambda t}.
\]

将这些量代入已证明的全局增广尾式，得到四个**有理数** $b_x,b_{\dot x},b_C,b_{\dot C}$：

\[
 b_x=\|p\|_1\overline a\overline T_0,
\]

\[
 b_{\dot x}=\overline a(\|v\|_1\overline T_0+
                    \|p\|_1t\|E\|_\infty\overline T_1),
\]

\[
 b_C=\|p\|_1\overline a t|R|_{\max}\overline T_1,
\]

\[
 b_{\dot C}=\overline a\left[
 t(\|v\|_1|R|_{\max}+\|p\|_1|D|_{\max})\overline T_1
 +\tfrac12\|p\|_1t^2\|E\|_\infty|R|_{\max}\overline T_2
 \right].
 \tag{I3}
\]

范数也直接由精确输入有理数求得。即使真实尾非常小，`1-F` 的相减仍是有理精确运算，不会发生 binary64 下溢为零或相消。全局尾式的完整概率/幂乘积证明见相邻研究目录的 `GLOBAL_SUBSTEP_THEORY.zh-CN.md`；本节补的是其严格可计算评估。

## 5. 有限多项式和方向导数的向外计算

设区间 $I=[a,b]$、$J=[c,d]$ 的端点是 binary64。加法用

\[
 I+J\subseteq[\operatorname{down}(a+c),\operatorname{up}(b+d)],
\]

其中 down/up 是对已计算浮点结果各走一个 `nextafter`。乘法取四个端点乘积的定向包围的最小下端、最大上端；除法同理，并拒绝包含零的分母区间。减法由精确变号和加法构成。零乘积、加零与乘一可直接使用其代数恒等式，避免无意义扩大。

在第 2 节的算术假设下，这些区间包含所有真实端点极值，因而包含整个实数四则结果。其正确性对一般区间四角取极值，对加减法用单调性即可证明。

构造 $B=I+A/\lambda$、$\dot B=\dot A/\lambda$ 时先用 Fraction 得到精确有理项，再转为浮点区间。转换后**再次以 Fraction 比较端点与原有理数**，必要时继续用 `nextafter` 向外走，直到确实包围。严格尾、最终误差上界的输出转换也用这个方法；不假定 `float(Fraction)` 恰好向某个方向舍入。

有限动作采用原始完整增广递推。每个子步从当前行向量 $u$ 与方向 $\dot u$ 开始，$w_0\in[e^{-z}]$；随后

\[
 \dot u_k=\dot u_{k-1}B+u_{k-1}\dot B,
 \qquad u_k=u_{k-1}B,\qquad w_k=w_{k-1}z/k.
\]

对 $w_ku_k$ 与 $w_k\dot u_k$ 求和至 $N$，把结果作为下一子步的输入。每一行矩阵乘法、加法、权重更新都按上面的外向区间计算。因为初始输入和 $w_0$ 已被包围，逐操作和逐子步归纳表明最终区间 $I_N,\dot I_N$ 包含**精确算术的有限多项式**及其方向。

这里保留整个右下块，不把旧累计量的 $q_N$ 衰减换成恒等，因此它对应原始 raw augmented 算法。

## 6. 从有限多项式包围到真实机器输出误差

设实际 NumPy 核给出有限 binary64 数值 $\widehat y$。它可以采用不同求和次序或不同的 $h,z$ 浮点计算。令 $I_{N,i}=[l_i,u_i]$ 包围精确有限多项式的第 $i$ 个分量，定义有理数

\[
 d_i=\max(|\widehat y_i-l_i|,|\widehat y_i-u_i|).
\]

这些差都以端点与机器输出的精确 Fraction 计算。三角不等式给出

\[
 \boxed{\|\widehat x-x\|_1\le\sum_{i\in state}d_i+b_x,}
\]

\[
 \boxed{|\widehat C-C|_\infty\le\max_{i\in reward}d_i+b_C.}
\]

方向输出使用同一公式和 $\dot I_N,b_{\dot x},b_{\dot C}$。注意状态的 $\ell_1$ 截断尾只加**一次**，不误乘状态数。另输出逐分量的真实作用外包围，即把有限多项式区间在两侧各扩展相应范数尾。

最后把误差上界向上转换为 binary64，并以 Fraction 检查转换后的数不小于原界。JSON 同时保存十进制数和其 `float.hex()`，所以最终可读取数值本身仍是有效上界。没有额外加 `1e-60`、`1e-75` 或经验余量。

## 7. 七个固定问题和独立核验

输入位模式写在 `fixed_inputs.json`。被测核是前一轮完全冻结、逐字节复制的 `reward_uniformization.py`，SHA256 为 `bead835830ee22a4ec34f69315d0027ae3058ab1fae31616f0a8eec02373bcaa`。

| 问题 | 目的 |
|---|---|
| 10 状态 HCSN 源公式转写，带符号 mark，event/active 两列 reward | 实际结构、非概率初态及两种累计量；$\lambda=15,t=.25,N=32,m=1$ |
| $Q=0,p=R=E=1,t=1,N=32$ | 尖锐标量；该执行恰好舍入到精确目标 |
| 同一标量，$t=2,N=20,m=2$ | 原始多子步累计量衰减 |
| HCSN 输入、$t=0,N=0$ | 状态恒等、累计量为零，总界严格为零 |
| 标量 $N=0$ | 故意很粗的有限作用，不能伪称高精度 |
| $R=0,D=1$ | 零 reward 基点不意味着方向为零 |
| 标量 $t$ 为 binary64 `0.1`，$N=32$ | 真实目标 $t^2/2$ 不可由 binary64 精确表示，显式观察纯截断界遗漏舍入 |

HCSN 输入源于固定 `hepta-private-ci@97239878a7f239161a3e7ce0846456b9a621ef0e` 的 `model.py`/有限体积公式，使用 nominal reset=1.2。这里只冻结其 NumPy 转写形成的 10 状态矩阵，未重放各 neuron reset 偏移、原生状态、QVI/remap 或完整训练。

参考检查有三层：

1. 40 个定向四则检查与精确 Fraction 角点比较，包括 cancellation、次正规数和下溢；6 个有理指数界与独立更高阶有理式作包含比较。
2. 另写完整的 Fraction 增广多项式与方向递推，把 $e^{-\lambda t}$ 因子提到最后，用独立直接幂/阶乘表达给指数包围。七个参考包围全部落入 oracle 的有限多项式区间，无容差。
3. 140 位 mpmath doubled-block 指数作为额外数值诊断。它不参与 (I1)–(I3)、区间产生或总误差界的成立条件，也没有用其近似值替代严格参考。

初始六例已经给出有效总界，但额外预期“$t=1$ 标量必出现实际舍入差”没有发生：机器结果恰好为 $1,1,1,1/2$。首次结果、源与输入保存在 `exploratory/initial_six_*`。随后保留全部六例，增加确定不可表示的 $t=0.1$ 平方目标；没有降低精度门、改变 oracle 或删除不利结果。

## 8. 当前本地结果与成本

七例的所有最终门均通过。10 状态 HCSN 问题的真实核输出总误差上界为：

| 量 | 向上舍入后的严格上界 |
|---|---:|
| 状态 $\ell_1$ | $4.619151956334372\times10^{-15}$ |
| 状态方向 $\ell_1$ | $9.193260357158230\times10^{-16}$ |
| reward $\ell_\infty$ | $1.387903657147122\times10^{-15}$ |
| reward 方向 $\ell_\infty$ | $9.506203636700666\times10^{-17}$ |

表格将存储的上界再向上略作十进制显示；逐位精确端点以结果 JSON 的 hex 为准。

新增 $t=0.1$ 标量的状态误差精确为 $1/4503599627370496$。其 reward 方向真实目标为

\[
 \frac{12980742146337070512478121581609}
 {2596148429267413814265248164610048},
\]

在该机器执行中其方向误差精确为

\[
 \frac{1080863910568919}
 {2596148429267413814265248164610048}.
\]

这两个误差超过对应的纯级数截断界，却都被新总界包含。相反，$N=0$ 的粗算例 reward 总界是 1、reward 方向总界是 $1/2$；程序没有把有效但很宽的界报成高精度。

首次通过的本地执行中，HCSN outward oracle 约 0.0405 秒，单次 NumPy 核调用约 0.000888 秒，独立 Fraction 多项式约 0.0342 秒，140 位诊断约 0.442 秒。整套约 0.936 秒；后续增加入口 gradual-underflow 守卫后的运行时间单独保存在最终结果。这些是各单次内部计时，既非吞吐基准，也不支持该参考比原核更快。

## 9. 此处闭合与未覆盖的内容

在给定输入位模式、固定计划、有限数值域和第 2 节算术条件下，本参考给出了精确矩阵 action/JVP 的外包围，并以实际机器输出计算包括舍入与截断的总误差上界。它闭合了此前“只有精确算术尾界、不能用于实际浮点误差”的一个具体算子层缺口。

本结论不包含上游矩阵来自连续神经元模型时的空间离散误差、drift 冻结误差、输入测量误差、未覆盖的参数方向链、全网络训练或 inverse identifiability。有限验证没有建立所有 dtype/设备的资格；生产采用、性能预算和更大状态域需要另行处理。
