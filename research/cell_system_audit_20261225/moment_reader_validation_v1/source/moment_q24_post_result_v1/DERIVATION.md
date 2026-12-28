# 最终 Q24 点的对角强凸最优性界

这份推导对应独立的 `q24_diagonal_normal_bound_post_result_v1`。它是在实际 V3 数值拒绝后提出的核验方法。原 `FAILED_NO_CANDIDATE`、原始 solver 返回和原方法保持原样；本文不把新界倒填为旧门通过。

## 固定目标和唯一核验点

原目标为

\[
J(\theta)=\frac1{2n}\sum_{i=1}^{n}(\phi_i^\top\theta-y_i)^2+
\frac12(\theta-p)^\top D(\theta-p),\quad n=256.
\]

所有 \(\phi,y,p,D\) 都来自原 T1、原亲本和原方法。\(D\) 的前 24 维为 \(\eta/1024\)，bias 为 \(1/1024\)；\(\eta=\operatorname{tr}(A-\mu\mu^\top/(1+1/1024))/24\)。没有倍率选择、floor、第二次求解或读取新验证集。

核验点 \(q\) 是实际唯一 raw binary64 向量按原规则作精确最近偶数 Q24 舍入，再裁剪到原 box 的结果。原 box 为前 24 维 \([-1,1]\)、bias \([1/4,3/4]\)。这里不根据 `active_mask` 改动原 raw，不增加边界容差，不搜另一个点。

## 精确界

令 \(C\) 为原 box，\(g=\nabla J(q)\)，并采用 normal cone 定义

\[
N_C(q)=\{n:n^\top(y-q)\le0\text{ 对所有 }y\in C\}.
\]

取任意 \(n\in N_C(q)\)，令 \(r=g+n\)。原目标的 Hessian 是

\[
H=\frac1{256}\sum_i\phi_i\phi_i^\top+D\succeq D\succ0.
\]

对任意可行 \(y\)，记 \(d=y-q\)。由于 \(n^\top d\le0\)，有

\[
\begin{aligned}
J(y)&\ge J(q)+g^\top d+\tfrac12d^\top Dd\\
&\ge J(q)+r^\top d+\tfrac12d^\top Dd\\
&\ge J(q)-\tfrac12r^\top D^{-1}r.
\end{aligned}
\]

最后一步是对完整空间的二次式配方，因此对受 box 限制的点仍成立。令 \(y\) 为 box 上的全局最小点，得到

\[
0\le J(q)-\min_{y\in C}J(y)\le\frac12\sum_j\frac{r_j^2}{D_j}.
\]

当 \(D\) 为正对角矩阵时，可以逐坐标最小化该加权残差。具体是：下边界取 \(r_j=\min(g_j,0)\)，上边界取 \(r_j=\max(g_j,0)\)，严格内点取 \(r_j=g_j\)。所选 \(n_j=r_j-g_j\) 在下边界非正、上边界非负、内点为零，符合上述 normal cone 定义。代码逐项核对这些符号，输出每一维的精确 gradient、normal、residual、\(D_j\) 与 \(r_j^2/(2D_j)\)。

每个有理数由原整数分数和 binary64 的精确有理解释产生；门只比较 Fraction，不比较打印出的近似小数。固定数值门仍为 \(2^{-30}\)。若界超出门，保留新拒绝，不调整阈值。

## 为什么旧界可能很松

原 V3 用 `z=clip(raw)` 处的最小 normal residual，再用统一曲率 \(\min_jD_j\) 构成界，最后加真实的 Q24 目标位移。该推导本身有效。

实际 raw 中两个坐标为 `-0.9999999999999998` 和 `-0.9999999999999999`。它们虽然极接近 -1，按精确实数解释仍是严格内点，不能抵消朝箱外的梯度。原 RNE 投影之后它们恰好等于 -1，最终点的合法 normal cone 因而不同。直接在最终点取 residual 无需引入人为容差。

另外，原 bias ridge 是 \(1/1024\)，非 bias ridge 约 \(6.78\times10^{-10}\)。以最小对角项统一放大 bias 残差会损失大量紧度。新界保留每个方向的实际 \(D_j\)，但不修改它们的数值。

新界已直接作用于最终 \(q\)，所以不再加 raw 到 q 的量化误差项。这不代表量化误差为零，而是已经在 \(g(q)\)、\(J(q)\) 和最终点的 box normal 中处理。代码同时核对新的 \(J(q)\) 与旧失败报告保留的最终 Q24 目标值完全相等，辅助核对量化语义。

## 二进制浮点目标单独核验

实际送给 SciPy 的 top block 是 binary64 \(\phi/16\)，bottom 是实际舍入后的 \(s_j=\sqrt{\mathrm{float}(D_j)}\)，response 是实际 \(t_j=s_jp_j\)。该 bottom loss 是 \((s_jx_j-t_j)^2/2\)，不能用精确的 \(D_j(x_j-p_j)^2/2\) 代替。

冷核验从原 durable actual input 中读取真正的 hex 数组，核对原 raw 的成功状态、primal tolerance、完整 `fun` 和 `cost`。实际增广问题的一致性检查与上述 Fraction 目标的 gradient、normal 和 gap 分开。没有调用求解器、Reader 或 native，也没有把 solver 的 `optimality` 字段当作精确界。

## 结论边界

新界若通过，只支持这个固定表示、固定 T1、固定目标、固定 box 和唯一 Q24 点的数值准入。它不证明实际整数网格的精确最优，不证明 V2 收益或平衡准确率改善，不证明 product adoption，更不关闭原 56-unit/112-generation StudyChain。

新候选必须作为新 post-result 核验产物保存，绑定原失败结果、原 raw/input、原实际终态、新 source/GO 和新数值界。后续 V2 评价需要另一份明确的 scope 和预算，且只能把先前未用于方法选择的合法 V2 评价作为相应证据。
