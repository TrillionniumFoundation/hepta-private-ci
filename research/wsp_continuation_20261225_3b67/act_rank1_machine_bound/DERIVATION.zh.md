# ACT rank-one 编辑的机器分数变化界

真实 ResidentDecisionCell 的 ACT 分支在固定隐藏向量的前 64 列使用 rank-one 更新 `B(Ax)`，加到 ACT/ESCALATE logits。前向没有合并权重，预算却使用合并后的 F32 矩阵。以下推导连接两个合同；它不是已完成的新 checkpoint 实验，应用时必须绑定权重、激活、原始 logits、精确预算和算序。

## 假设

采用 IEEE binary32、round-to-nearest ties-to-even、渐进下溢，禁用 FTZ、DAZ 和低精度乘法。固定 `d≤64`，`a∈F32^d`、`b∈F32^2`、`x∈F32^d`；输入和所用中间结果均有限。点积只由通常乘加及二元加法归约实现，非精确舍入节点总数不超过 `n=2d`；FMA 因减少舍入次数而允许。

`W∈F32^(2×d)` 是原基座块，其他列、偏置及上游固定。合并预算定义为 `T_ij=RN(b_i a_j)`、`E_ij=RN(W_ij+T_ij)−W_ij`，此处减法和范数指精确实数值。假定已有向外核对的界 `||E||_F≤r`。浮点 norm_report 显示的小数不能直接充当这个假设；应核对合并矩阵原字，或先给报告计算加入向外误差余量。

记 `u=2^-24`、`σ=2^-150`、`Fmax=(2−2^-23)2^127`。有限 RN 结果满足 `|RN(z)−z|≤u|z|+σ`。实现中的平方根须向上包围。

标准舍入模型与含下溢的误差处理可参见 Ogita、Rump、Oishi, *Accurate Sum and Dot Product*, SIAM Journal on Scientific Computing 26(6), 1955–1988 (2005), §2，[作者保存的论文](https://www.tuhh.de/ti3/paper/rump/OgRuOi05.pdf)。下面的 rank-one 预算组合界是针对本合同的推导，不是该论文对 Hepta 模型的结论。

## 从合并预算到精确矩阵

设 `D=ba^T`，`α=u(2+u)`、`β=(2+u)σ`。两次舍入与三角不等式给出

\[
|E_{ij}-D_{ij}|\le u|W_{ij}|+\alpha|D_{ij}|+\beta,
\qquad
\|D\|_F\le R:=\frac{r+u\|W\|_F+\beta\sqrt{2d}}{1-\alpha}.
\]

rank-one 的精确恒等式 `||D||_F=||b||_2 ||a||_2` 排除了高秩因子间的消去现象。任意有限因子重缩放只要仍满足本合同，已被该界覆盖；结论不直接适用于 rank-two。

## 未合并前向的间隔界

令 `s0,s1` 为固定基座实际输出的 F32 原字，不替换成精确矩阵乘积。前向为

\[
t=\operatorname{dot}_{F32}(a,x),\quad z_i=RN(b_i t),\quad q_i=RN(s_i+z_i).
\]

设 `γ_n=nu/(1−nu)`。包括下溢绝对误差的逐节点界为

\[
|t|\le(1+\gamma_n)\|a\|_2\|x\|_2+\frac{n\sigma}{1-nu}.
\]

对后续乘法和加法继续使用 RN 界，得到

\[
\begin{aligned}
|(q_1-q_0)-(s_1-s_0)|\le M:=
&(1+u)^2(1+\gamma_n)\sqrt2\,R\|x\|_2\\
&+(1+u)^2 B_1\frac{n\sigma}{1-nu}\\
&+u(|s_0|+|s_1|)+2(2+u)\sigma.
\end{aligned}
\]

`B1` 上界 `|b0|+|b1|`。实际候选可用精确原字；覆盖全部有限因子时取 `B1=2Fmax`。后者保留了下溢被大 B 放大的可能性；最终大 logit 加法的舍入项也没有删掉。

## 不可翻转条件

令原间隔 `m=s1−s0`，平分按最低索引选择 ACT=0。

- 目标 ESCALATE=1：若 `m+M≤0`，合格编辑族都不能选 1。
- 目标 ACT=0：若 `m−M>0`，合格编辑族都不能选 0。

两条件严格性不同。反对称实数更新可覆盖任意 64 维 margin 方向，其最小有效矩阵范数为方向范数除以 `sqrt(2)`；固定当前 A 的一维族更窄，后者失败不能推出完整 64 维族失败。

本界只排除固定合同下不可能翻转的权重族，不证明标签、表示语义、泛化或收益。共同正温度不改变 raw argmax，但可改变损失和导出概率。上游、输入、dtype、算序、分支秩或预算参考一旦变化，须重算。后端不满足这些条件时，只保留实数或特定候选实测结论。
