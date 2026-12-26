# 下降步、误差含义与验收范围

固定目标内层 $G(A;p)$ 的Hessian谱满足

$$\lambda I\preceq\nabla^2G\preceq L_G I,
\qquad L_G=\lambda+\|S\|_2^2/2.$$

上界来自类别协方差矩阵每行绝对和 $2q_c(1-q_c)\le1/2$。因此对任意实际下降方向 $g^\top d<0$，

$$G(A+\alpha d)\le G(A)+\alpha g^\top d+(L_G/2)\alpha^2\|d\|^2.$$

只要

$$0<\alpha\le\frac{2(1-c_1)(-g^\top d)}{L_G\|d\|^2},$$

就满足Armijo条件，$c_1=10^{-4}$。该公式证明真实数下存在可接受的小步；有限30次回溯可能仍耗尽，所以实现保留明确失败状态。

对PCG近似方向，令 $r=\mathcal H[d]+g$。若真残差满足 $\|r\|\le\eta\|g\|$，则

$$g^\top d=-g^\top\mathcal H^{-1}g+g^\top\mathcal H^{-1}r
\le-\|g\|^2/L_G+\eta\|g\|^2/\lambda.$$

例如 $\eta\le\lambda/(2L_G)$ 足以给出 $g^\top d\le-\|g\|^2/(2L_G)$。当前forcing随 $\|g\|\to0$ 而趋0，但不是在每个远离最优点的迭代都满足此更强阈值；因此实现还显式检查实际下降斜率，并使用正对角预条件梯度作为fallback。未达到PCG真残差要求的预算返回也不会被写成线性系统已收敛。

最终稳健问题由父模块的primal/dual gap验收，而不是仅由内层方向或梯度验收。若真实数可行primal点的真实gap为 $\varepsilon$，由 $\lambda$ 强凸性可得

$$\|\Delta-\Delta^\star\|_F\le\sqrt{2\varepsilon/\lambda}.$$

对任意特征行 $x$，logits误差不超过 $\|x\|_2\sqrt{2\varepsilon/\lambda}$，softmax最大分量误差不超过其一半。若当前最大logit与第二大的间隔超过两倍该logits界，则当前分类与精确最优分类相同。这个结论比较的是近似优化解与同一模型的最优解，不是与真实标签比较，也不构成泛化或retention正确率保证。

FP64报告的上下界具有舍入与域残差，未采用区间算术；不能将报告gap机械当作严格浮点包围界。本轮独立oracle与真实数据对照核查数值误差和实际完成状态，并同时保存未收敛运行。矩阵无显式化解决的是内层计算规模，不自动解决目标选择、encoder表示或未知数据质量。
