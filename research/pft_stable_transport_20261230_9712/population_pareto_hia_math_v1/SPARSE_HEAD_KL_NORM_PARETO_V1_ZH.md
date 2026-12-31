# 稀疏输出头：KL 与补丁范数之间的可解权衡

状态：解析推导，等待独立审阅；未执行求解器、模型前向或原生 HIA 验证。

本文衔接已发布的稀疏头 KL 压缩、保护投影与分布式 Gramian 推导。它给出一个有限维凸编辑问题及其精确数学性质。这里的“精确”指实数模型中的等价式与最优化定理；不把浮点求解结果称为精确解。

前序材料：

- [KL、容量与保护恢复推导，提交 29a9c104](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/29a9c104c54375a288177268bcd91d1f3eb34709/research/pft_stable_transport_20261230_9712/kl_theory_and_ffcf_review_v1)
- [有理数稀疏头参考实现，提交 07dfb719](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07dfb719e1beec98b4258acb03eebd212c28a29f/research/pft_stable_transport_20261230_9712/sparse_head_rational_reference_v1)
- [原生 F32 编辑及独立数组验收，提交 5b6a1af6](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5b6a1af6c85b3fbe6b81befaae8d733a4dde0b58/research/pft_stable_transport_20261230_9712/pythia_greedy_v3)

## 1. 固定对象与可达条件

模型主体、输入前缀和输出头以外的参数固定。输出头为非共享的线性权重；只编辑词表的非空真子集 \(J\)，大小为 \(k\)。其余词表记作 \(O\)，因而 \(O\ne\varnothing\)。所有父模型 logits 有限，故每个父概率严格为正。

目标特征 \(H\in\mathbb R^{d\times n}\)、硬保护特征 \(K\in\mathbb R^{d\times m}\) 固定。定义

\[
P=I-KK^\dagger,\quad A=PH,\quad G=H^\top PH=A^\top A.
\]

本定理要求 \(G\succ0\)。编辑行上的补丁记为 \(\Delta\in\mathbb R^{k\times d}\)，目标 logit 改变量为 \(D=\Delta H\)。约束为 \(\Delta K=0\)。

对任意 \(D\in\mathbb R^{k\times n}\)，唯一最小 Frobenius 范数补丁是

\[
\Delta_D=DG^{-1}H^\top P,\qquad
N(D):=\|\Delta_D\|_F^2=\operatorname{tr}(DG^{-1}D^\top).
\]

证明：\(\Delta_DK=0\)、\(\Delta_DH=D\)。任意其他可行补丁可写为 \(\Delta_D+R\)，其中 \(RK=RH=0\)。于是 \(RP=R\)、\(RA=0\)，从而 \(\langle\Delta_D,R\rangle_F=0\)。勾股分解给出范数恒等式及唯一性。此处只使用固定特征上的线性代数；当 \(G\) 奇异时，不能沿用“任意 \(D\) 可达”的结论。

## 2. 原生 margin 条件的有限维形式

第 \(t\) 个目标前缀的指定 token 为 \(y_t\in J\)，要求 logit margin 至少为 \(\gamma_t\ge0\)。记父概率为 \(p_{it}\)，并令

\[
p_{Ot}=\sum_{i\in O}p_{it}>0,\qquad
b_{jt}=\gamma_t+\log p_{jt}-\log p_{y_t,t}\quad(j\in J\setminus\{y_t\}),
\]

\[
b_{Ot}=\gamma_t+\max_{i\in O}\log p_{it}-\log p_{y_t,t}.
\]

其中 \(p_{y_t,t}\) 表示第 \(t\) 列的目标 token 概率。令 \(\mathcal F\) 为下列所有线性不等式的交：

\[
d_{y_t,t}-d_{jt}\ge b_{jt}\quad(j\ne y_t),\qquad d_{y_t,t}\ge b_{Ot}.
\]

这与完整词表上的 margin 条件等价，因为 \(O\) 的所有 logits 保持不变；其最大竞争者可压缩为一个常数。\(\mathcal F\) 是非空闭凸集，并有严格可行点：令每列的非目标改变量为零，再把目标改变量提高到严格超过全部有限下界即可。该可行性利用了 \(G\succ0\)，并未施加额外的补丁范数上限。

## 3. KL 目标与唯一解

取固定正权重 \(\omega_t>0\)。父模型到编辑模型的目标 KL 总和为

\[
L(D)=\sum_{t=1}^n\omega_t\left[
\log\left(p_{Ot}+\sum_{j\in J}p_{jt}e^{d_{jt}}\right)
-\sum_{j\in J}p_{jt}d_{jt}\right].
\]

式中每一项等于完整词表上的 \(D_{\rm KL}(p_t\|q_t)\)。未编辑词表内部的条件分布不变，故不需要遍历 \(O\) 来重新计算这一目标；前提是父概率的压缩常数已经固定且正确。

考虑

\[
D_\lambda=\arg\min_{D\in\mathcal F}
\left\{F_\lambda(D):=L(D)+\frac\lambda2N(D)\right\},\qquad\lambda\ge0.
\]

**定理 1。** 对每个有限 \(\lambda\ge0\)，该问题都有唯一解。对 \(\lambda>0\)，目标在 Frobenius 范数下至少具有

\[
\mu_\lambda=\frac\lambda{\lambda_{\max}(G)}
\]

的强凸参数。

**证明。** 一列 KL 的 Hessian 为

\[
\operatorname{diag}(q_{Jt})-q_{Jt}q_{Jt}^\top.
\]

对任意非零向量 \(v\in\mathbb R^k\)，该二次型是取值 \(v_j\) 及额外取值零的随机变量方差；所有 \(q_j\) 与 \(q_O\) 严格为正，因此方差为零只可能在全部 \(v_j=0\)。故 \(L\) 严格凸。

同时，一列的压缩概率向量为 \(\bar p=(p_J,p_O)\)，扩展 logit 改变量为 \(x=(d,0)\)。记 \(p_{\min}=\min_i\bar p_i>0\)，则

\[
\log\sum_i\bar p_ie^{x_i}-\sum_i\bar p_ix_i
\ge p_{\min}(\max_i x_i-\min_i x_i)+\log p_{\min}
\ge p_{\min}\|d\|_\infty+\log p_{\min}.
\]

第一步使用最大项给 log-sum-exp 的下界，并在加权距离中保留最小 \(x_i\) 对应的一项；第二步使用扩展坐标中含有零。有限列、正权重因此保证 \(L\) 具有强制性（coercivity），即 \(\|D\|_F\to\infty\) 时 \(L(D)\to\infty\)。连续目标在非空闭集上取得最小值，严格凸性保证唯一性。最后，\(N/2\) 的 Hessian 为按行重复的 \(G^{-1}\)，给出所述强凸参数。证毕。

这里 \(\lambda=0\) 就是前序材料中的逐列 KL 最优分布投影，再以 \(\Delta_D\) 选择该端点的最小范数补丁。它并不等于所有满足 margin 的补丁中范数最小者。

## 4. 权衡单调性与两个极限

令 \(D_0\) 为纯 KL 最优解，令

\[
D_\infty=\arg\min_{D\in\mathcal F}N(D).
\]

由于 \(G\succ0\)，后一个二次规划也有唯一解。

**定理 2。** 若 \(0\le\lambda_1<\lambda_2\)，则

\[
N(D_{\lambda_2})\le N(D_{\lambda_1}),\qquad
L(D_{\lambda_2})\ge L(D_{\lambda_1}).
\]

此外，\(D_\lambda\to D_0\) 当 \(\lambda\downarrow0\)，而 \(D_\lambda\to D_\infty\) 当 \(\lambda\to\infty\)。允许局部相等，不宣称两条曲线处处严格单调。

**证明。** 分别以另一个解作为竞争点，得到

\[
L_1+\frac{\lambda_1}{2}N_1\le L_2+\frac{\lambda_1}{2}N_2,
\quad
L_2+\frac{\lambda_2}{2}N_2\le L_1+\frac{\lambda_2}{2}N_1.
\]

相加给出范数单调性，代回第一式给出 KL 单调性。与 \(D_0\) 比较还得到

\[
N(D_\lambda)\le N(D_0),\qquad
0\le L(D_\lambda)-L(D_0)\le\frac\lambda2N(D_0).
\]

故 \(\lambda\downarrow0\) 时解有界，任意聚点都是唯一的 \(D_0\)。与 \(D_\infty\) 比较并使用 \(L\ge0\)，得到

\[
0\le N(D_\lambda)-N(D_\infty)
\le\frac{2L(D_\infty)}\lambda.
\]

二次目标在凸约束最优点的一阶变分不等式进一步给出

\[
\|D_\lambda-D_\infty\|_F^2
\le\lambda_{\max}(G)\,[N(D_\lambda)-N(D_\infty)]
\le\frac{2\lambda_{\max}(G)L(D_\infty)}\lambda.
\]

从而得到另一端的收敛。证毕。

这说明“改动越小”与“目标前缀完整概率分布改变越小”是两个不同的优化目标。\(\lambda\) 提供可解释的选择轴，但不会自动保证独立保留集上的性能单调，也不能根据保留集结果回头挑选 \(\lambda\) 后再把该集合称为独立检验。

## 5. 不需要模型反向传播的有限维求解

压缩概率为

\[
q_{jt}=\frac{p_{jt}e^{d_{jt}}}{p_{Ot}+\sum_{i\in J}p_{it}e^{d_{it}}}.
\]

梯度可直接写成

\[
[\nabla F_\lambda(D)]_{jt}
=\omega_t(q_{jt}-p_{jt})+\lambda[DG^{-1}]_{jt}.
\]

这是对 \(kn\) 个端点变量的导数，不需要对模型主体或其参数运行反向传播。它仍然是使用导数的优化算法，不能据此称为“完全无梯度”。

对单位向量 \(v\)，扩展取值 \((v,0)\) 的取值区间长度至多 \(\sqrt2\)，因此其方差至多 \(1/2\)。由此 Hessian 的谱范数上界为

\[
L_\lambda^{\rm smooth}\le\frac{\max_t\omega_t}{2}+\frac\lambda{\lambda_{\min}(G)}.
\]

\(\lambda>0\) 时，可用步长不超过上述上界倒数的投影梯度法。标准强凸光滑复合问题的收敛界适用；这里不把一个条件数相关迭代界换算成未经测试的墙钟性能。\(G\) 接近奇异时，\(\lambda_{\min}(G)\) 会暴露可达系统的病态性，算法名称不能消除该风险。

### 单列投影的显式形式

令待投影列为 \(v\)，省略列下标。先固定 \(s=d_y\)。其余坐标的最优值为

\[
d_j=\min(v_j,s-b_j).
\]

令 \(c_j=v_j+b_j\)。不带下界的唯一标量根 \(s_0\) 满足

\[
s_0-v_y=\sum_{j\ne y}(c_j-s_0)_+.
\]

则完整投影是

\[
s=\max(b_O,s_0),\qquad d_y=s,\qquad d_j=\min(v_j,s-b_j).
\]

证明：消去其他坐标后，投影目标的一半为

\[
\frac12(s-v_y)^2+\frac12\sum_{j\ne y}(c_j-s)_+^2,
\]

它严格凸且可微，其导数为 \(s-v_y-\sum_j(c_j-s)_+\)。因此先求唯一零点，再截到半线 \([b_O,\infty)\) 即可。对候选活跃集 \(B=\{j:c_j>s_0\}\)，

\[
s_0=\frac{v_y+\sum_{j\in B}c_j}{1+|B|}.
\]

按 \(c_j\) 排序即可有限扫描确定自洽集合，等号处的零贡献不影响根。这个投影只有每列 \(k\) 个变量；对于原生 V3 的 \(k=3,n=12\)，端点优化维数为 36，margin 不等式也是 36 条。该计数不包含父模型前向、特征分解、分布式通信、浮点误差评估和独立原生验收。

## 6. 与范数预算、保留风险及多所有者的关系

若改用显式预算 \(N(D)\le\rho\)，则 \(\rho<N(D_\infty)\) 不可行，\(\rho=N(D_\infty)\) 只有 \(D_\infty\) 可行；\(\rho\ge N(D_0)\) 时 \(D_0\) 已是最优解。中间预算在严格可行条件下有非负拉格朗日乘子，并对应上述某个有限 \(\lambda>0\)。这是有限维凸对偶，不是从任意输入输出唯一恢复全模型权重的定理。

如果另有独立成立的隐藏特征二阶矩上界 \(\Sigma\preceq cI\)，则固定主体下的平均条件 KL 可由 \(c\|\Delta\|_F^2/4\) 控制。减小 \(N\) 因而减小这个上界；真正的总体 KL 或新前缀准确率不必逐点同步改善。各向异性风险度量需要相应的加权保护恢复公式，不能直接把其 Gramian 替换成本文的欧氏 \(G\)。

多所有者可以共享已验证的保护统计量和 \(G\)，仅更新端点变量，再各自恢复对应特征分块的补丁。统计量的可加性不证明通信会比本地编辑更快，也不证明贡献者身份、特征一致性或实际收益。真实去中心化实验仍须计入统计量生成、传输、验收和失败回收的完整成本。

## 7. 本文的执行边界

本文只新增解析结论。没有运行新的模型前向、云任务、浮点优化、补丁应用或 HIA 编译，也没有更改已冻结的 V3 结果和正在准备的纯 KL 候选协议。

下一次数值验证应先固定候选、阈值和独立保留前缀，再执行；报告实数最优目标、浮点求解残差、原生 F32 margin、硬保护偏差、真实生成链和未参与拟合的保留结果。任何一项失败都必须保留在记录中。
