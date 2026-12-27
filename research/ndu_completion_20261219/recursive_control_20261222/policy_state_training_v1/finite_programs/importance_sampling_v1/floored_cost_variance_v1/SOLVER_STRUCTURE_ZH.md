# 带探索下限的成本—方差优化：求根结构与误差界

原始完整推导：Git blob `96826026bfd81c7d664fd7893b38643d04d3d945`，SHA256 `1d8bd1e9b70e8b253140d41d5d1d63bd343c4e63e35f15679a507e685544c765`。本文按数学主题拆分，保留原节号和公式编号。

前件与全局最优证明见 [THEOREM_ZH.md](THEOREM_ZH.md)。

## 5. 归一化内层与正确的外层区间

定义

\[
F(\alpha,\beta)
 =\sum_i\max\left\{l_i,\sqrt{\frac{A_i}{\alpha+\beta c_i}}\right\}.
\]

在所有分母为正的区域，该函数连续。对固定 \(\beta\)，只要
\(F(\alpha,\beta)>L\)，就至少有一个平方根项严格超过其下界，因此
\(F\) 对 \(\alpha\) 严格递减，且 \(\alpha\to\infty\) 时 \(F\to L<1\)。

当 \(M>0\) 时，

\[
F(M,0)\ge\sum_i\sqrt{A_i/M}\ge1.
\]

当 \(M=0\) 时，将 \(F(0,0)\) 定义为沿非负分母域的扩展值 \(+\infty\)：至少有一个正 \(A_i\) 的项发散；零 \(A_i\) 项始终按 \(l_i\) 处理，而不是计算 \(0/0\)。

函数 \(\beta\mapsto F(M,\beta)\) 在其值不小于 1 的区域严格递减，最终趋于 \(L<1\)。因此存在唯一 \(\beta_{\max}\ge0\) 使

\[
F(M,\beta_{\max})=1. \tag{9}
\]

若 \(F(M,0)=1\)，取 \(\beta_{\max}=0\)。若 \(M=0\)，则
\(\beta_{\max}>0\)。一个显式有限上括号为

\[
B=\sum_i\sqrt{A_i/c_i}>0,\qquad
\beta_{\rm hi}=\left(\frac{B}{1-L}\right)^2.
\]

事实上 \(\beta_{\rm hi}>0\)，且
\(F(M,\beta_{\rm hi})<L+B/\sqrt{\beta_{\rm hi}}=1\)；
严格性来自至少一个 \(A_i>0\) 及其 \(l_i>0\)，因为对该项
\(\max(l_i,x)<l_i+x\)。因而边界根也可用有界区间定位。

对每个 \(\beta\in[0,\beta_{\max}]\)，存在唯一
\(\alpha(\beta)\ge M\) 使

\[
F(\alpha(\beta),\beta)=1. \tag{10}
\]

若 \(\beta=0=M\)，这里的解仍满足 \(\alpha(0)>0\)。在所有实际内层解处，各分母均严格为正。反之，当 \(\beta>\beta_{\max}\) 时，已有 \(F(M,\beta)<1\)，所以不存在满足 (10) 的 \(\alpha\ge M\)。这就是内层定义域必须有上界的原因。

定义

\[
r_i(\beta)=\max\left\{l_i,
       \sqrt{\frac{A_i}{\alpha(\beta)+\beta c_i}}\right\},
\qquad
H(\beta)=S(r(\beta))-M-\beta C(r(\beta)). \tag{11}
\]

归一化分布 \(r(\beta)\) 总是满足探索下界与概率和，但在 \(H=0\) 之前不能将它称为最优解。

由 Cauchy–Schwarz，\(H(0)\ge0\)。在右端点
\(\alpha(\beta_{\max})=M\)，按 (4) 定义非负 \(\gamma_i\)。同样的求和恒等式给出

\[
H(\beta_{\max})
=\alpha(\beta_{\max})-M-\sum_i\gamma_i l_i
=-\sum_i\gamma_i l_i\le0. \tag{12}
\]

第 6 节证明 \(H\) 在非退化区间严格递减，因此它有唯一零点
\(\beta_*\)。取 \(\alpha_*=\alpha(\beta_*)\) 和 \(r=r(\beta_*)\)，
便有 \(\beta_*=(S(r)-M)/C(r)\)；再由 (4) 和求和关系恢复全部 KKT 条件。第 4 节遂保证这个构造给出唯一全局最优分布。

## 6. 活动集导数及切换处的正则性

先考虑活动集固定的开区间。记

\[
\mathcal I=\{i:r_i(\beta)>l_i\},\quad
\mathcal A=\{i:r_i(\beta)=l_i\},\quad
d_i=\alpha(\beta)+\beta c_i,
\]
\[
w_i=\frac{r_i}{d_i}\quad(i\in\mathcal I),\qquad
\bar c=\frac{\sum_{\mathcal I}w_ic_i}{\sum_{\mathcal I}w_i},
\]
\[
W_{\rm free}=\sum_{\mathcal I}r_i,\quad
C_{\rm free}=\sum_{\mathcal I}c_ir_i,\quad
C_{\rm active}=\sum_{\mathcal A}c_il_i.
\]

由于 \(L<1\)，自由集 \(\mathcal I\) 非空；其成员都有 \(A_i>0\)。
对归一化等式求导得到

\[
\alpha'(\beta)=-\bar c,\qquad
r_i'=-\frac{w_i}{2}(c_i-\bar c)\quad(i\in\mathcal I),
\qquad r_i'=0\quad(i\in\mathcal A).
\]

因此

\[
C'=-\frac12\sum_{\mathcal I}w_i(c_i-\bar c)^2\le0.
\]

利用自由坐标 \(A_i/r_i^2=\alpha+\beta c_i\) 及
\(\sum_i r_i'=0\)，可得 \(S'=-\beta C'\)，所以

\[
H'=-C-2\beta C'
   =-C+\beta\sum_{\mathcal I}w_i(c_i-\bar c)^2.
\]

另由 \(r_i=w_i(\alpha+\beta c_i)\)，

\[
C_{\rm free}-W_{\rm free}\bar c
=\beta\sum_{\mathcal I}w_i(c_i-\bar c)^2.
\]

故

\[
\boxed{
H'(\beta)=-C_{\rm active}-W_{\rm free}\bar c
\in[-c_{\max},-c_{\min}].
} \tag{13}
\]

区间边界使用
\(\sum_{\mathcal A}l_i+W_{\rm free}=1\)，而不是把
\(W_{\rm free}\) 错当作 1。式 (13) 对 \(\beta=0\) 的相应单侧导数也成立，无需除以 \(\beta\)。

还需解释活动集变化为何不破坏结论。取任意
\(0\le\beta_1<\beta_2\le\beta_{\max}\)。比较两个实际内层解的分母：
若
\(\alpha(\beta_2)>\alpha(\beta_1)-c_{\min}(\beta_2-\beta_1)\)，
则全部分母严格增大，至少一个超过下界的项严格减小，违反两端均归一化为 1。相反方向同理。因此

\[
-c_{\max}(\beta_2-\beta_1)
\le \alpha(\beta_2)-\alpha(\beta_1)
\le-c_{\min}(\beta_2-\beta_1). \tag{14}
\]

这直接证明 \(\alpha\) 全局 Lipschitz 连续。闭区间上的实际分母连续且严格为正，因而具有正下界；平方根与取最大值遂给出 \(r,S,C,H\) 的 Lipschitz 连续性。

Lipschitz 函数几乎处处可微。在某个坐标保持在下界的集合上，其导数几乎处处为零；在严格自由集合上采用上面的平方根导数。接触下界且随参数转换的点可以没有通常导数，但不妨碍几乎处处链式法则。每一可微点的严格自由集合仍非空，故 (13) 几乎处处成立。绝对连续性允许积分，得到全区间的严格双边增量界

\[
\boxed{
-c_{\max}(\beta_2-\beta_1)
\le H(\beta_2)-H(\beta_1)
\le-c_{\min}(\beta_2-\beta_1).
} \tag{15}
\]

因此活动集切换、非严格互补以及零 \(A_i\) 不会制造额外根。
证明不要求预先猜测所有活动集，也不要求每次切换点具有二阶光滑性。

## 7. 零方差及可核求根误差

若 \(\beta_*=0\)，则 \(S(r)=M\)。Cauchy–Schwarz 取等迫使

\[
M=A_\Sigma>0,\qquad
r_i=\frac{\sqrt{A_i}}{\sum_j\sqrt{A_j}}.
\]

严格正下限意味着此时所有 \(A_i>0\)，且上述分布必须满足
\(r_i\ge l_i\)。反过来，这些条件成立时，\(\Gamma(r)=0\)，
\(\alpha=M,\beta=0,\gamma_i=0\) 满足 KKT；即使某些 \(r_i=l_i\)，
该坐标的乘子仍为零。这时 \(F(M,0)=1\)，所以
\(\beta_{\max}=0\)，外层只是一个单点，不应要求一个不存在的正长度二分区间。

若存在零 \(A_i\)，正探索下限使零方差不可能；若 \(M=0\)，由于
\(S>0\)，也有 \(\beta_*>0\)。

对于非退化区间，式 (15) 给出

\[
|\beta-\beta_*|\le \frac{|H(\beta)|}{c_{\min}},\qquad
|\alpha(\beta)-\alpha_*|
 \le\frac{c_{\max}}{c_{\min}}|H(\beta)|. \tag{16}
\]

因此带严格符号判断的二分法有确定的根区间缩减率。实际浮点或区间实现还必须计入内层归一化误差及平方根误差；不能把近似 \(H\) 的符号当作真实符号。一个可审接口应返回：

1. 输入参数和探索下限的原始身份；
2. \(\beta_{\max}\)、\(\beta_*\)、\(\alpha_*\) 的包围区间或明确未决状态；
3. 实际导出的 \(q\) 的非负性、下限、概率和检查；
4. 同一个实际 \(q\) 的 \(C,S,V,\Gamma\) 包围，而非另一理想分布的值；
5. 工作上限、已完成迭代数，以及未完成时保留的有效区间。

本文证明了求根结构和误差关系，没有执行新的求根程序，也不以两个解析例子替代一般实现验证。量化或概率归一化可能改变下限可行性，部署时仍须对最终 \(q\) 重新检查。固定活动集内的隐函数导数不能未经处理穿过活动集切换点用于二阶训练。


后续：[例子与统计应用](APPLICATIONS_ZH.md)。
