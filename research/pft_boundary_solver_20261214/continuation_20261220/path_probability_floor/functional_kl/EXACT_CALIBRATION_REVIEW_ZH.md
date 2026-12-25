# 精确校准、惩罚极限与条件转移：独立数学审阅

审阅对象：EXACT_CALIBRATION_AND_TRANSFER_ZH.md。审阅时源文件 SHA256 为
9d5c15d0d5798def1e0a1fa061c74464b77c6aae846b8cfd014b4492c8507d09。

审阅范围为逻辑与解析公式。新增模型运行、数值实验及实际四个 κ 协议改动均为 0；本文件不更改科学源或实验参数。

## 1. 结论：核心推导通过，一句必要性表述须修正

以下结论均通过独立复核：

- 固定有限校准面板上，完整分布 \(K(U)=0\iff RU=0\)；
- 硬保留可行时，\(U_\kappa\to U_\infty\)、\(\kappa K(U_\kappa)\to0\)；
- 受约束极小点的 Q 强凸距离界；
- \(Q=LL^\top\) 下的白化零空间参数化和最小能量解；
- KL 对校准位移的显式下界；
- 新特征在精确保留空间之外的 NLL/KL 上界。

第 5 节“只有 \(a=p^0\) 时，期望交叉熵差才恰好等于 KL”中的“只有”不成立。前一行精确恒等式本身正确，给出的真正充要条件是

\[
\operatorname{CE}(a,p^U)-\operatorname{CE}(a,p^0)
=D_{\rm KL}(p^0\Vert p^U)
\quad\Longleftrightarrow\quad
\langle a-p^0,\delta\rangle=0.
\]

最小必要替换为：

> 当 \(a=p^0\) 时，期望交叉熵差必然等于 KL；一般情况下，等式成立的充要条件是 \(\langle a-p^0,\delta\rangle=0\)。函数保留、真实标签性能与 NDU 不能互相替代。

非退化反例：取三个 token、\(S=\{1\}\)、\(p^0=(1/3,1/3,1/3)\)、\(a=(1/3,1/2,1/6)\)，以及 \(\delta=(h,0,0)\)、\(h\ne0\)。这里 \(a\ne p^0\)，但偏差内积仍为零。

若要求等式对任意完整词表位移成立，则 \(a=p^0\) 才是必要且充分。若只要求对所有 S-supported 位移成立，则条件仅为 \(a_S=p_S^0\)；被冻结 token 内部的真实概率仍可重新分配。若允许的位移进一步受限于某个子空间，则条件是 \(a-p^0\) 与该可达位移空间正交。

另建议把 \(m\ge1\)、\(\kappa\ge0\) 和
\(\operatorname{TV}(a,p^0)=\frac12\|a-p^0\|_1\) 明写。这些是定义和适用范围的澄清，不改变上述核心结论。

## 2. KL 零集与白化公式复核

父 logits 有限且词表有限，保证完整父分布每个概率严格为正。每行 KL 为零等价于两行完整 softmax 相同；相同 softmax 的 logits 只能相差共同常数。因为 S 是真子集，至少一个冻结坐标的位移为零，这个共同常数只能为零。因此每个可写位移均为零，逐行即 \(RU=0\)。

如果 S 是整个词表，KL 零集还包含每行共同平移，原来的等价关系就不成立。非空真子集假设确实必要。

对 \(Q=LL^\top\)，令 \(V=L^\top U\)，则

\[
E(U)=\tfrac12\|V\|_F^2,\qquad
[P;R]U=0\iff [P;R]L^{-\top}V=0.
\]

若 N 为该白化约束矩阵的零空间正交基，则 \(V=NX\)，
\(E(U)=\frac12\|X\|_F^2\)。满行秩
\(A=HL^{-\top}N\) 下，\(AX=D\) 的唯一最小范数解是
\(X=A^\top(AA^\top)^{-1}D\)，所以源文件的 U 公式方向、转置和度量都正确。

“任意固定 \(\rho<1\) 的整段路径概率严格可行”还依赖路径有限、每个目标 token 在 S、固定 logits/特征有限；这些条件在该有限固定特征模型中成立。维数比较不能替代实际满行秩验证。

## 3. 惩罚极限与强凸界复核

假设 C 非空闭凸，\(Q\succ0\)，且 \(C\cap\ker R\ne\varnothing\)。E 的强制性与强凸性保证相关极小点存在且唯一。K 是固定父分布到候选 softmax 的 KL，因此作为 U 的函数凸且连续、可微。

比较硬解可得

\[
E(U_\kappa)+\kappa K(U_\kappa)\le E_\infty.
\]

Q 正定给出有限维紧性；任意 \(\kappa_n\to\infty\) 的聚点都属于
\(C\cap\ker R\)，且能量不超过 \(E_\infty\)，由唯一性只能是
\(U_\infty\)。因此全族收敛，能量也收敛，并由

\[
0\le\kappa K(U_\kappa)
\le E_\infty-E(U_\kappa)\to0
\]

得到所声称的结论。这里确实不需要提前假设有限 KKT 乘子或 Slater 条件。

令 \(F_\kappa=E+\kappa K\)。在凸集 C 上的极小点满足

\[
\langle\nabla F_\kappa(U_\kappa),V-U_\kappa\rangle\ge0
\qquad(V\in C).
\]

Fκ 的 Q 强凸性遂给出

\[
F_\kappa(U_\infty)-F_\kappa(U_\kappa)
\ge\tfrac12\|U_\infty-U_\kappa\|_Q^2.
\]

因为 \(K(U_\infty)=0\)，这恰好是源文件的距离界。该不等式不要求
\(RU_\kappa=0\)。如果硬保留集合为空，则比较对象与这一推理都不能使用，源文件对此的限制正确。

两个非负 κ 参数处的最优性不等式相加，得到 K 单调不增；再代入其中一个不等式，得到 E 单调不减。没有推出标签 NLL 单调性的依据。

## 4. 校准位移界与标签误差界复核

对可写坐标 v，

\[
(\sum_Sp_sv_s)^2
\le(\sum_Sp_s)\sum_Sp_sv_s^2
=(1-p_F)\sum_Sp_sv_s^2,
\]

所以 Hessian 下界 \(v^\top Hv\ge p_F\sum_Sp_sv_s^2\) 正确。

能量球内每个可写位移与整个零点线段的位移都满足
\(|(RU)_{is}|\le b_i\)。完整配分函数比值位于
\([e^{-b_i},e^{b_i}]\)，故

\[
p_{i,F}\ge p_{i,F}^0e^{-b_i},\qquad
p_{i,s}\ge p_{i,s}^0e^{-2b_i}.
\]

沿线段积分 Hessian 的权重积分为
\(\int_0^1(1-t)dt=1/2\)，因此
\(K(U)\ge c\|RU\|_F^2/(2m)\) 及相应的 κ 条件界均无缺失系数。
由于更强结论 \(\kappa K(U_\kappa)\to0\) 已成立，在同一固定 c 下还可得到
\(\|RU_\kappa\|_F=o(\kappa^{-1/2})\)，但这不是实用数值常数或无需实验的速度保证。

二元 KL 的积分表示、\(d(p\Vert q)\ge2(p-q)^2\)、标签 NLL 条件上界、
逐行 KL 至多 mK 的转换均正确。TV 振幅界也正确；第 1 节指出的“只有”错误不影响这些公式。

## 5. 一般 Q 的投影及新特征转移界

记 \(B=[P;R]\)，\(M=BL^{-\top}\)，\(t=r_\star L^{-\top}\)。最小加权残差满足

\[
eL^{-\top}=t(I-M^\dagger M).
\]

等价地，定义 \(G=BQ^{-1}B^\top\)，则可取

\[
\theta=r_\star Q^{-1}B^\top G^\dagger,\qquad
e=r_\star-\theta B.
\tag{R1}
\]

即使 B 行相关，G 的 Moore–Penrose 逆仍给出唯一的投影残差；系数表示可能不唯一。若 N 是 M 的零空间正交基，则还有

\[
\|eL^{-\top}\|_2=\|r_\star L^{-\top}N\|_2.
\tag{R2}
\]

这说明源文件采用 \(Q^{-1}\) 行度量的投影方向正确；把它无条件换成原坐标 Euclidean 投影会改变界。

当 \(BU=0\) 时，\(\delta_{\star,S}=r_\star U=eU\)，且实际上有更强的向量界

\[
\|\delta_{\star,S}\|_2
\le\|eL^{-\top}\|_2\|L^\top U\|_F
=\beta.
\]

源文件仅使用每个坐标绝对值不超过 β，从而得到完整振幅不超过 2β，这是正确的保守界。完整 log-partition 位移位于最小、最大完整 logit 位移之间，故任意标签 NLL 变化绝对值不超过振幅。

令 \(g(s)=\log\mathbb E_{p_\star^0}e^{s\delta_\star}\)。则

\[
D_{\rm KL}(p_\star^0\Vert p_\star^U)
=g(1)-g(0)-g'(0)
=\int_0^1(1-s)\operatorname{Var}_{p_s}(\delta_\star)ds
\le \operatorname{osc}(\delta_\star)^2/8.
\]

因此源文件的 \(\beta^2/2\) 上界成立。无需额外正下界假设或小位移近似。

### 有限 κ 应保留的限定

第 6 节的残差 e 单独控制误差，前提是 \(PU=RU=0\)。这点不能在有限 κ 的实际结果中省略。若只知 \(PU=0\)，对 (R1) 的系数分块写 \(\theta=(a,b)\)，则

\[
r_\star U=b(RU)+eU,
\]

\[
\|\delta_{\star,S}\|_2
\le \|b\|_2\|RU\|_F
+\|eL^{-\top}\|_2\sqrt{2E(U)}.
\tag{R3}
\]

用 (R3) 的右侧替换 β 后，同样的 NLL/KL 上界仍成立。若使用第 4 节的 c，则可进一步代入
\(\|RU\|_F\le\sqrt{2mK(U)/c}\)。系数 \(\|b\|\) 也可能很大，所以该条件转移界不自动成为普遍质量保证。

(R1)–(R3) 是解析说明，不改变已冻结的四个 κ 实际协议，也不读取任何新面板的模型结果。
