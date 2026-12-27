# 两个输入共享文本头时的必要间隔条件

原只读诊断已取得 Direct before/after 的四份真实 TextTape，并确认八个输出字符未变化。逐输入的 box±4 乐观界均非负，尚不能判断同一参数能否同时满足两个输入。本增量固定四份原件，对全部四个共享 slot 计算必要条件，不重跑模型、codec、目标或训练。

## 1. 共享盒的必要条件

每个 slot 的相同 weight/bias 被两行共用。对行 j∈{0,1}、ASCII 类 c，理想实数输出为

\[
L_{jc}=H_{jc}+\beta(w_c^Tf_j+b_c),\qquad |w_{ck}|,|b_c|\le4.
\]

H 是保存的原始 head，f 是保存的16维特征，beta 是原公共正系数。不同 slot 有不同参数；本条件仅耦合同一 slot 的两行。保存 F64 字先精确解释为有理数。两行该 slot 的目标为不同类 a、b，定义

\[
d_0=H_{0a}-H_{0b},\quad d_1=H_{1b}-H_{1a},\quad
U=d_0+d_1+8\beta\|f_0-f_1\|_1.
\]

两行对另一个目标类的 margin 之和满足

\[
(L_{0a}-L_{0b})+(L_{1b}-L_{1a})
=d_0+d_1+\beta(w_a-w_b)^T(f_0-f_1)\le U.
\]

共享 bias 抵消，逐词权重差绝对值至多8。first-maximum 使用最小 ASCII 破平局；两个不同标签中必有一个较大。因此两行都正确要求两个 margin 中一个严格为正、另一个非负，和必须严格大于零。故 **U≤0 时，任何共享实数参数盒内的文本头都不能同时选中这两个目标**。均匀双行正 margin 的乐观上界为 U/2；U>0 仅表示未被本条件排除，不证明对其余92类或所有 slot 的可行性。

此结论只针对实际固定 feature/head/beta 与原 box。它不证明输入信息不可逆丢失，也不证明改变特征条件化、上游参数、有效权重范围或结构后仍不可能。

## 2. 原逐次 binary64 模型的舍入包围

假设原合约中的每次乘加分别按 binary64 nearest-even 舍入且不发生溢出。取 u=2^-53、a=2^-1075，则

\[
|RN(x)-x|\le u|x|+a.
\]

绝对项包含 subnormal。第 k 个乘积真实绝对值至多 B_k=4|f_k|，误差 e_k≤uB_k+a。按原16乘、15加传播：已有真实绝对值界 M、误差 E 时，添加下一乘积可取

\[
M'=M+B_k,\quad E'=E+e_k+u(M'+E+e_k)+a.
\]

加原 bias 时 B=4，bias 本身是精确给定 F64 字，e=0；随后乘正 beta，误差为 beta E+u beta(M+E)+a。最后加原 head 字 H，误差为 E_s+u(|H|+beta M+E_s)+a。所有界以 Fraction 求值，不对未知参数向量运行 forward。

四个有关输出误差记作 E_0a、E_0b、E_1a、E_1b，实际机器 margin 之和至多

\[
U_{64}=U+E_{0a}+E_{0b}+E_{1a}+E_{1b}.
\]

所以 U64≤0 时，共享 box±4 参数也不能使两个实际 first-maximum 输出同时正确。程序明确拒绝超出有限无溢出准入域的输入，不能省略误差项继续作不可达声明。这是上述局部逐次 binary64 合约的结论，不扩为整个网络的浮点证明。

## 3. 预声明的一次保存值分析

输入固定为实际只读 ZIP 917b11e746709cf70eca599cd89436eb818908fb9b78f983ff31f62018dda976 中四份 RAW；核完整长度/SHA及 before/after 公共 features/head/beta、label/position。四个 slot 全部返回 d0、d1、feature-distance、U、U64、当前是否同时正确与必要条件判断，保留所有未排除的 slot。没有新超越函数、优化器、候选参数、模型、codec或目标访问。

本稿先于这四个共享几何界的计算保存，实际结果另列。
