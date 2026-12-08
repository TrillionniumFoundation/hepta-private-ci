# 正值 reciprocal payoff 的常数 core-score baseline

本附录只提出下一轮方差候选的数学依据。当前已审的 D 模块保持 baseline=0，
本附录不修改该模块、其资格人口或执行 profile，也不声称实际全图训练方差已经下降。

## 1. 条件与最优相对残差常数

给定固定 public prefix、参数与 schedule，令 C 为完整 text-RB reciprocal 回报，
`0<a<=C<=b<∞`；S 为整个轨迹的 global-H score 向量。假设理想 law 下

\[
\mathbb E[S]=0,\qquad \mathbb E\|S\|^2<\infty.
\]

条件期望版本逐 prefix 相同。C 可以依赖整条轨迹及未来 emission，不要求它在
每个 draw 前可测；这里减去的 baseline 是事先固定的确定常数。

在所有常数 c 中，以下选择最小化区间上的最大相对残差：

\[
c_* = \frac{2ab}{a+b},\qquad
r_* = \frac{b-a}{b+a},\qquad
\sup_{x\in[a,b]}\frac{|x-c_*|}{x}=r_*.
\]

证明：对于 c>0，`1-c/x` 随 x 单调增加，所以绝对值最大值必在端点；
`c∈[a,b]` 时两端分别为 `c/a-1` 与 `1-c/b`。一个随 c 增、一个随 c 减，
令它们相等即得上述唯一最优值（a=b 时退化为 c=a、r=0）。c 在区间外不能
改善两端最大误差。因此逐点有 `|C-c_*|<=r_* C`。

## 2. 严格的矩阵 covariance 界

记 A=CS、B=(C-c*)S，`mu=E[A]=E[B]`。因为两个向量逐点与同一个 S 平行，

\[
BB^\top=(C-c_*)^2SS^\top
\preceq r_*^2 C^2SS^\top=r_*^2AA^\top.
\]

取期望并减去同一个 `mu mu^T`，得到

\[
\boxed{\operatorname{Cov}(B)
\preceq r_*^2\operatorname{Cov}(A)
-(1-r_*^2)\mu\mu^\top
\preceq r_*^2\operatorname{Cov}(A).}
\]

这里的 `preceq` 为 Loewner 正半定次序，故任意参数方向及 trace 总方差都满足
相应界。无须假设 C 与 S 独立。相同均值使用了 `E[S]=0`；若机器估计的 score
有非零均值偏差，则 baseline 造成的均值变化为 `-c E[S]`，不能仍引用无偏结论。

对本候选 `C∈[1/2,1]`，理想常数为 `c*=2/3`、`r*=1/3`，因此 core score
分量 covariance 至多为原来的 1/9，且还有上式更强的均值扣减项。
这不是“完整 D 方差必定减少九倍”的结论。

## 3. binary64 常数必须按实际 bit 值解释

Python binary64 的 `2/3` 精确代表

\[
c_{64}=\frac{6004799503160661}{9007199254740992}<\frac23.
\]

若把这个已表示常数作为实数理论中的 c，则需使用

\[
r_{64}=\max(2c_{64}-1,1-c_{64})
=\frac{3002399751580331}{9007199254740992}>\frac13.
\]

不能用浮点打印显示的“2/3”声称精确的 1/9 常数。更保守且可精确表示的方案
是 c=3/4，对应 r=1/2，从而给 core 分量 covariance 的 1/4 上界。
这些仅是给定所表示实数的解析界；没有证明所有后续乘法、score 计算或有限 PRNG
具有严格机器 covariance/无偏证书。

若未来将该常数放入 autograd surrogate，应对 score 系数 detach；任何依赖
当前 draw 的 baseline 仍须独立审查 filtration，不能由本常数定理得到许可。
对整条 score 和使用一个共同常数的证明，也不能自动替代逐步不同 baseline 的证明。

## 4. 总 D 方差可以反而上升：明确反例

取 S=±1，各概率 1/2；当 S=1 时 C=1，当 S=-1 时 C=1/2。则

\[
\mu=\mathbb E[CS]=\frac14,\qquad
\operatorname{Var}(CS)=\frac9{16}.
\]

用 c=2/3 后，core 分量取值为 1/3 和 1/6，因此

\[
\operatorname{Var}((C-2/3)S)=\frac1{144}
=\frac19\frac9{16}-\frac89\left(\frac14\right)^2.
\]

这个例子恰好达到上面更强的 covariance 界。再令其余梯度分量为
`P=mu-CS`，它具有零均值。原总梯度 `D=P+CS=mu` 是常数、方差为 0；
只替换 core baseline 后

\[
D_{\mathrm{new}}=P+(C-2/3)S=\mu-\frac23 S,
\qquad\operatorname{Var}(D_{\mathrm{new}})=\frac49.
\]

因此降低 core 分量方差可能破坏它与 path/Gaussian-CV 分量之间已有的 covariance
抵消，导致完整 D 方差增加。这个抽象反例并不声称真实 Hepta 必然如此；它只说明
没有额外联合结构或实际比较，就不能从分量定理推出全图方差结论。

实际下一轮候选应比较完整参数方向/范数的 D 与成本，并保留所有 draw/失败。
本附录没有触发该实验，也没有改变当前 baseline=0 的封存资格。
