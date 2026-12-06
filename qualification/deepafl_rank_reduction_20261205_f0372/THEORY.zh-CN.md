# DeepAFL 残差更新的精确降维：证明、数值边界与公平比较

本文研究一个固定目标的代数优化：在相同输入特征、读出矩阵、残差和正则化系数下，直接构造完整最优更新的因式表示。本文没有实验测量结果，不主张方法优先权、相对于 BP 的普遍优势或 foundation model 能力提升。

## 1. 问题与结论

令

\[
\Phi\in\mathbb R^{n\times d},\quad
W\in\mathbb R^{d\times c},\quad
Y\in\mathbb R^{n\times c},\quad
F\in\mathbb R^{n\times r},\quad
R=Y-\Phi W.
\]

本次求解期间 \(F,W,R\) 固定，变量为 \(\Omega\in\mathbb R^{r\times d}\)，目标为

\[
J(\Omega)=\|R-F\Omega W\|_F^2+\gamma\|\Omega\|_F^2,
\qquad \gamma>0.
\tag{1}
\]

式 (1) 中的范数为 Frobenius 范数；变量没有坐标 mask、量化限制、box bounds 或额外约束。\(\gamma\) 是式 (1) 中**总平方误差**所配的系数。若原目标为平均误差加 \(\lambda\|\Omega\|_F^2\)，则这里应使用 \(\gamma=n\lambda\)。改变样本数却混用这两种 convention，会改变目标本身。

记 \(k=\operatorname{rank}(W)\)。取保留全部非零奇异值的薄 SVD

\[
W=U\Sigma V^\top,\qquad
U\in\mathbb R^{d\times k},\quad
V\in\mathbb R^{c\times k},\quad
\Sigma=\operatorname{diag}(\sigma_1,\ldots,\sigma_k),\ \sigma_j>0.
\]

再令

\[
A=F^\top F=Q\operatorname{diag}(a_1,\ldots,a_r)Q^\top,
\qquad a_i\ge0.
\]

**定理。** 式 (1) 有唯一全局最优解，且

\[
\boxed{
\Omega^*=LU^\top,\qquad
L=QX,\qquad
X_{ij}=\frac{(Q^\top F^\top RV)_{ij}\,\sigma_j}
{a_i\sigma_j^2+\gamma}.
}
\tag{2}
\]

分母是按 \((i,j)\) 的逐元素除法。精确算术下，

\[
\operatorname{rank}(\Omega^*)\le
\min\{\operatorname{rank}(F),\operatorname{rank}(W)\}.
\tag{3}
\]

这里的 rank 上界由原目标自动产生，没有增加低秩惩罚，也没有截掉仍有作用的非零方向。

## 2. 为什么正交分量的唯一最优值为零

对任意 \(\Omega\)，定义

\[
L=\Omega U,\qquad Z=\Omega(I-UU^\top).
\]

由于 \(U^\top U=I\)，有

\[
\Omega=LU^\top+Z,\quad ZU=0,\quad
\|\Omega\|_F^2=\|L\|_F^2+\|Z\|_F^2,
\quad F\Omega W=FL\Sigma V^\top.
\]

再按 \(V\) 的列空间分解输出残差：

\[
\boxed{
J(\Omega)=
\|RV-FL\Sigma\|_F^2
+\|R(I-VV^\top)\|_F^2
+\gamma\|L\|_F^2
+\gamma\|Z\|_F^2.
}
\tag{4}
\]

第一项与 \(Z\) 无关，第二项与整个更新无关。因为 \(\gamma>0\)，任意非零 \(Z\) 都严格增加目标，故最优点必须满足 \(Z=0\)。这一步不要求 \(F\) 满秩，也不要求 \(W\) 满行或满列秩。

剩余问题按 \(L\) 的每一列独立：

\[
\min_{\ell_j}\ \|Rv_j-\sigma_jF\ell_j\|_2^2
+\gamma\|\ell_j\|_2^2.
\]

其唯一驻点满足

\[
(\sigma_j^2A+\gamma I)\ell_j=\sigma_jF^\top Rv_j.
\tag{5}
\]

代入 \(A\) 的正交特征分解即得式 (2)。每个分母至少为 \(\gamma\)，所以该系统严格正定。当 \(a_i=0\) 时，\(\|Fq_i\|_2^2=0\)，于是 \(q_i^\top F^\top RV=0\)，相应 \(X\) 行为零，得到式 (3) 中的 \(\operatorname{rank}(F)\) 上界。

完整参数空间的一阶条件也给出独立核对：

\[
A\Omega WW^\top+\gamma\Omega=F^\top RW^\top.
\tag{6}
\]

列优先 vectorization 下，其 Hessian 为
\(2[(WW^\top)\otimes A+\gamma I]\)，严格正定。因此式 (2) 不只是某个低维局部解，而是原问题的唯一全局解。

## 3. 退化情形与实际数值秩

若 \(W=0\)，则 \(k=0\)，唯一解为 \(\Omega^*=0\)，目标值为 \(\|R\|_F^2\)。若 \(F=0\) 或 \(R=0\)，同样得到零更新。实现应正确处理空因子／零奇异值，而不是除以 \(\sigma_j\)。式 (2) 本身没有除以奇异值的操作。

若 \(\gamma=0\)，正交分量不再被严格惩罚，唯一性和“所有最优解都具有此 rank 上界”的结论不成立；某些分母也可能为零。本文要求有限、严格正的 \(\gamma\) 及有限输入。若浮点运算使正则项下溢成零，不能仍按本定理的数值实现报告成功。

**精确秩与数值秩必须分开。** 实数意义的非零奇异值即使很小，也属于式 (2) 的目标。拟采用的实现不应使用隐藏的 `rcond`／相对阈值来丢弃这些方向。一个直接方案是保留 economy SVD 产生的全部 \(m=\min(d,c)\) 项；若其中有精确零奇异值，对应系数自然为零。此时实际存储与操作数按 \(m\) 而非宣称的数值 \(k\) 计算。常见 \(d\gg c\) 场景仍可由 \(d\) 降到 \(c\)，无需近似 rank 截断。

浮点 SVD、Gram 和乘法本身仍有舍入误差；“没有显式阈值截断”不等于机器运算在任意动态范围下等同精确实数。通过浮点随机正交旋转构造的所谓低秩矩阵可能带有小的非零扰动。用于证明 exact-rank 行为的受控矩阵宜采用可精确表示的对角／坐标嵌入与零列；随机旋转版本应明确作为数值秩案例。

## 4. 截断损失的精确表达与上界

以下用于分析被明确声明的近似截断，不是拟采用的无截断 solver 的默认行为。

取 \(F=P\operatorname{diag}(s_i)T^\top\) 的薄 SVD，令

\[
t_{ij}=(P^\top RV)_{ij},\qquad p_{ij}=s_i\sigma_j.
\]

在这一基底中，每个可学习坐标的问题为
\((t_{ij}-p_{ij}x)^2+\gamma x^2\)，最优值对应
\(x=p_{ij}t_{ij}/(p_{ij}^2+\gamma)\)。若在求解更新时省略 \(W\) 的非零奇异方向集合 \(D\)，但保持原始 \(R,F,W,\gamma\) 以及其余方向不变，则

\[
\boxed{
J^*_{\rm trunc}-J^*=
\sum_{j\in D}\sum_i
\frac{p_{ij}^2}{p_{ij}^2+\gamma}\,t_{ij}^2.
}
\tag{7}
\]

这是真实原目标在受限解处的增加量。相应训练集预测差与参数差为

\[
\|F(\Omega^*-\Omega_{\rm trunc}^*)W\|_F^2
=\sum_{j\in D}\sum_i
\left(\frac{p_{ij}^2}{p_{ij}^2+\gamma}\right)^2t_{ij}^2,
\tag{8}
\]

\[
\|\Omega^*-\Omega_{\rm trunc}^*\|_F^2
=\sum_{j\in D}\sum_i
\left(\frac{p_{ij}}{p_{ij}^2+\gamma}\right)^2t_{ij}^2.
\tag{9}
\]

若所有被删奇异值都不超过 \(\tau\)，以 \(\|F\|_2\) 表示谱范数，定义

\[
\rho=\frac{\|F\|_2^2\tau^2}{\|F\|_2^2\tau^2+\gamma}.
\]

由正交投影可得

\[
J^*_{\rm trunc}-J^*\le\rho\|RV_D\|_F^2,
\qquad
\|F(\Omega^*-\Omega_{\rm trunc}^*)W\|_F
\le\rho\|RV_D\|_F.
\tag{10}
\]

相关强度是 \(s_i^2\sigma_j^2/\gamma\)，还取决于残差方向。单凭 \(\sigma_j\) 小，不能证明目标或预测损失小。这些训练矩阵上的等式也不提供未见环境／用户的泛化保证；换用新的 \(F_{\rm test}\) 需要另行评估。

### 会击中常见浮点数值秩阈值的反例

取

\[
W=\operatorname{diag}(1,10^{-18}),\quad
F=[10^{20}],\quad R=[0,1],\quad \gamma=1.
\]

[NumPy 官方 `matrix_rank` 文档](https://numpy.org/doc/stable/reference/generated/numpy.linalg.matrix_rank.html) 给出的默认阈值为 `S.max() * max(M, N) * eps`。第二个奇异值低于这一 float64 数值秩阈值，但有效设计强度为 \(10^{20}10^{-18}=100\)。数值秩诊断本身不是本优化问题的截断准则；反例针对将诊断结果直接用于删改更新方向。唯一完整解为

\[
\Omega^*=[0,100/10001],\qquad
F\Omega^*W=[0,10000/10001],\qquad
J^*=1/10001.
\]

删掉该方向后，最优预测为零、目标为 \(1\)，目标值相差 \(10001\) 倍。这是代数反例的数值表达，不是已运行实验的测量结果。即便限制 \(F\) 尺度，也可通过足够小的正 \(\gamma\) 构造同类反例。

## 5. 坐标约束会使原降维失效

取 \(F=R=[1]\)、\(W=[1,1]^\top\)、\(\gamma=1\)，但只准第一个坐标更新，即 \(\Omega=[\theta,0]\)。受限目标为

\[
(1-\theta)^2+\theta^2,
\]

最优解是 \([1/2,0]\)。原始 \(U=[1,1]^\top/\sqrt2\)，任何 \(LU^\top\) 的两个坐标相同；同时满足第二个坐标为零，就只能得到零更新。受限最优解因而具有原 \(U\) 子空间之外的必要分量。

逐行不同的 mask 还可直接破坏 rank 上界：取 \(F=I_2\)、\(R=(1,1)^\top\)、\(W=(1,1)^\top\)、\(\gamma=1\)，并要求 \(\Omega\) 为对角矩阵。两个标量问题各自在 \(1/2\) 处最优，故唯一受限解为 \(\Omega^*=I_2/2\)，其 rank 为 2，而 \(\operatorname{rank}(W)=1\)。

这不是式 (1) 的反例，而是其适用范围。若 mask 为全体行统一选择一组允许的 hidden 坐标，可以针对相应 \(W\) 子矩阵重新推导并嵌入；逐元素不同 mask、量化、裁剪、其他 retention／算子约束需要重新定义问题。先算无约束解再裁剪，不能仍称受限目标的精确最优。若 \(F\) 本身随 \(\Omega\) 改变，式 (1) 也不再是本次固定特征的二次目标。

## 6. 本层读出与重拟合后的最终读出

在第 \(\ell\) 层，若更新按当前 \(W_\ell\) 求得，则

\[
\Omega_\ell=L_\ell U_\ell^\top,\qquad
\Phi_{\ell+1}=\Phi_\ell+(F_\ell L_\ell)U_\ell^\top.
\tag{11}
\]

随后重拟合得到的 \(W_{\ell+1}\) 一般不同于 \(W_\ell\)。公式
\(\Omega_\ell W_\ell=L_\ell\Sigma_\ell V_\ell^\top\)
只适用于求解时那个读出。若冻结最终读出 \(W_{\rm final}\)，正确折叠为

\[
\boxed{B_{\rm final}=\Omega_\ell W_{\rm final}
=L_\ell(U_\ell^\top W_{\rm final}).}
\tag{12}
\]

不能把式 (12) 无条件替换成 \(L_\ell\Sigma_\ell V_\ell^\top\)。

若下层的非线性特征或读出重拟合需要 \(\Phi_{\ell+1}\)，仍必须得到 \(n\times d\) 的特征状态。因式表示减少更新参数及部分乘法，不会自动把该状态压缩成 \(n\times k\)。多层更新使用不同子空间，其累积 rank 也可能增长；单层 rank 上界不等于整个深层模型始终只有 \(k\) 维。

## 7. 可以节省什么，怎样比较才公平

以下是算术量与存储表达式，不是速度测量。对无截断 economy 实现，将下表的 \(k\) 换成实际保留的 \(m\)；只有真正保留精确 rank 因子时才按 \(k\) 计算。

| 环节 | 完整表示或常见完整求解 | 直接因式求解／表示 |
|---|---|---|
| 本层更新参数 | \(rd\) 个数存储 \(\Omega\) | \(rk+dk\) 个数存储 \(L,U\)；持久化的其他因子和缓存也应计入 |
| 必需的 hidden 特征增量 | \(O(nrd)\) 乘法量 | \(O(nrk+nkd)\)，最终仍产生 \(n\times d\) 状态 |
| 读出侧分解，\(d\ge c\) | 显式形成 \(WW^\top\) 约 \(O(d^2c)\)，再做 \(d\) 维 eig 约 \(O(d^3)\) | 完整 economy SVD 的典型量级为 \(O(dc^2)\)，不能凭小的数值 rank 就写成零成本 |
| 共同特征侧工作 | \(F^\top F\) 约 \(O(nr^2)\)，其 eig 约 \(O(r^3)\) | 相同；读出降维不会消除这部分 |
| 降维右端与旋转 | 取决于完整基线的乘法顺序 | \(RV\)：\(O(nck)\)；\(F^\top(RV)\)：\(O(nrk)\)；特征基旋转／还原：\(O(r^2k)\) |

含 \(U\) 的参数表示只有在 \(k(r+d)<rd\) 时才严格少于完整 \(\Omega\)。当 \(k=d\) 或 \(k\) 接近相关尺寸时，不存在这种保证。若 \(r\gg n\)，特征侧也可使用 \(F\) 的薄 SVD 或 \(FF^\top\) 的 dual 求解；\(r\times r\) eig 并非数学上必需的基线。合理比较必须包含实际最相关的结构化求解，而不是只对比庞大 Kronecker 系统。

另一个等价结构化基线是在 \(B=\Omega W\) 的输出空间求解：要求 \(B=BVV^\top\)，并使用各向异性正则 \(\gamma\|BV\Sigma^{-1}\|_F^2\)。这是给定 \(B\) 时对应最小范数 \(\Omega=BV\Sigma^{-1}U^\top\) 所得到的同一问题；不能把正则误改成 \(\gamma\|B\|_F^2\)。该等价关系也不要求实际数值实现显式形成 \(\Sigma^{-1}\)。

若仅需要某个冻结读出的最终 logits，任意完整 \(\Omega\) 都可预先折叠为 \(B=\Omega W_{\rm final}\in\mathbb R^{r\times c}\)，预测为

\[
\Phi W_{\rm final}+FB.
\]

因此公平的 frozen-final-head inference 比较必须包括这个 folded-dense 基线，并把一次性 folding 与多次推理分开计时。尤其 \(k=c\) 时，保留两段因式乘法未必优于 \(FB\)。完整求解得到的 \(\Omega^*\) 也可事后精确因式化；低秩存储不是该求解器独有的性质。直接因式求解的机会在于避免先构造、变换和存储完整 \(\Omega\)，以及更便宜地产生确实需要的 hidden 特征增量。

重算 \(R\)、生成 \(F\)、建立 Gram／SVD、更新完整特征状态、重拟合读出和写出模型都属于完整 analytic training 的成本。仅残差 solver 变快不自动推出全程同倍数加速。跨层 \(W\) 或 \(F\) 改变时，也不能把旧分解缓存视为仍然有效。

## 8. 数值实现与验证边界

式 (2) 提供精确算术结论；有限精度研究应独立检查以下事项，不改变原始 \(\gamma\)、模型、特征或样本来追求更好的结果：

1. **全空间一致性。** 比较重建 \(LU^\top\)、原目标值、式 (6) 的驻点残差、训练／验证预测，以及后续实际使用的完整 hidden 特征。只比较准确率不足以证明目标相同。
2. **真正零与近零。** 覆盖零 \(W\)、零 \(F\)、零残差、明确 rank 缺失及上述非零小奇异值反例。任何主动截断应单独标为近似实验，并核验式 (7)–(10)。
3. **重复谱。** 重复奇异值／特征值允许不同合法基底；应比较 \(\Omega\)、预测和目标，不应要求 \(U,Q,L\) 的逐元素符号或基底相同。
4. **病态特征。** 形成 \(F^\top F\) 会平方其谱条件数。对极小 \(\gamma\)、高动态范围或出现负小特征值的浮点 Gram，应检查 SVD／更高精度参考。不能静默裁剪任意负特征值而把问题改变隐藏起来。
5. **可解释的误差。** 同时报告绝对和相对误差、目标及弱方向的表现；整体归一化驻点残差可能掩盖病态矩阵的小方向。极端案例的参考解自身也必须避免不受控 rank 截断。
6. **多层一致性。** 区分求解时的 \(W_\ell\) 与随后 refit 的读出；检验误差如何传播到下一层。相同实数解不保证所有有限精度路径逐 bit 相同。
7. **成本口径。** 分别记录共同 setup、残差 solve、必需 hidden propagation、全程训练、一次性 final folding 和重复推理。计入所有实际保留因子、缓存与特征状态。

## 9. 该结论推进到哪里

该证明支持一项具体、可证伪的优化假设：在同一固定二次目标中，用 \(W\) 的完整有效子空间直接求解，可以消除无效参数方向，并在合适尺寸下减少计算和更新参数存储，同时保持精确算术下的相同最优解。

它不证明任意神经训练都可由此替代 BP。若一个大输出读出具有满行秩 \(k=d\)，本次读出侧降维可能没有收益；有参数约束、可学习特征或不同目标时也须重新分析。用户数增加、真实有用性、跨用户泛化、撤回后的参数 unlearning、可训练 Neural Circuit 和 foundation model 的形成，都不是式 (1) 的代数等价可以独立证明的结果。
