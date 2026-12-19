# 单条已观测终局样本的精确 ridge 更新

基线为 E：`d8a26c1aac33956999375a1846f766b493e242ca`。
这是对当前单条、固定特征、所选动作、零风险均值问题的进一步推导。
当前 Rust 源仍用 Cholesky 提案加整数残差检查；本文件没有替换它，也没有重新运行冻结实验。

## 1. 一次闭式更新

把常数 bias 一并纳入特征，令 $x\in\mathbb R^d$，$d\le65$，
最后一维为 1；$\theta_0$ 是该动作原参数，$y$ 是 E 得到的 Q24 标签。
在 $\lambda>0$ 时，当前单条经验目标为

\[
L(\theta)=\frac12(x^\top\theta-y)^2+
\frac\lambda2\|\theta-\theta_0\|_2^2.
\]

其 Hessian 为 $xx^\top+\lambda I\succ0$，唯一无约束解是

\[
\theta_* = \theta_0+
\frac{x(y-x^\top\theta_0)}{\lambda+\|x\|_2^2}.
\]

证明直接把右侧代入正规方程：记 $r=y-x^\top\theta_0$、
$c=\lambda+\|x\|^2$，则 $x^\top\theta_*-y=-\lambda r/c$，
梯度 $x(-\lambda r/c)+\lambda xr/c=0$。正定性给出唯一性。
这不需要 BP、迭代梯度或矩阵求逆。固定向量后，产生这份提案只需 $O(d)$ 次算术。
现有统计构建、Gram 保存与摘要仍有 $O(d^2)$ 工作，不能把整个现有调用链称为 $O(d)$。

## 2. 全整数分数形式与舍入

令 $Q=2^{24}$，$a=Qx$、$b=Qy$、$p=Q\theta_0$、$P=Q\lambda$。
全部都是既有输入原字，且 $1\le P\le8Q$。定义

\[
D=PQ+\sum_{i=1}^d a_i^2,\qquad
C=Qb-\sum_{i=1}^d a_ip_i,\qquad
N_i=p_iD+a_iC.
\]

则最优参数的 raw word 精确为 $t_i^*=Q\theta_{*,i}=N_i/D$。
$D>0$，所以可以仅用整数除法和余数做最近格、ties-to-even 舍入。
具体取 Euclidean 商余数 $N_i=q_iD+r_i$，$0\le r_i<D$：
$2r_i<D$ 取 $q_i$，$2r_i>D$ 取 $q_i+1$，相等时取其中的偶数。
这个规则同样处理负分子，不用浮点小数，也不能把负数向零截断误作最近格。

若未来从现有 private statistics 进入此分支，必须先确认该动作 $N=1$。
常数 bias 使原特征有符号可恢复：$a_i=G_{i,d}/Q$，$b=h_d/Q$；
这依赖原统计的构造不变量，不能接受外部任意 Gram 声称具有该结构。
统计摘要、原 prior、动作 ID 次序和全部来源检查仍沿原调用链。

## 3. 对实际舍入参数的直接误差界

令 $\hat t_i=\operatorname{roundEven}(N_i/D)$，
$e_i=N_i-D\hat t_i$。逐坐标 $|e_i|\le D/2$，因此

\[
\|\hat t-t_*\|_2^2=\frac{\sum_i e_i^2}{D^2}
\le\frac d4,\qquad
\|\hat\theta-\theta_*\|_2\le\frac{\sqrt d}{2Q}.
\]

可以检查整数不等式 $\sum_i e_i^2\le E^2D^2$，
从 $E=0,1,\ldots,5$ 中选第一个成立者。
它就是精确 raw L2 误差的最小整数上界；$d\le65$ 保证不超过 5。
先算舍入余数再平方，不能对可能很大的原分子 $N_i$ 直接平方。

这份直接界适用于这一项已证明的单样本闭式结构。
当前通用实现的返回值仍来自 $\|R\|_1/(NPQ)$，并未改为上述新界。
若以后接入，需明确版本、来源和验收条件，不能改写旧 fit 的摘要或旧执行记录。

若原 Q32 标签到 $b/Q$ 的误差最多 $\Delta=2^{-25}$，
结合已证明的标签扰动界，成功输出相对原 Q32 标签的无约束实数 ridge 预测满足

\[
|\hat f-x_{\rm eval}^\top\theta_*^{\rm Q32}|
\le \|x_{\rm eval}\|_2
\left(\frac{\Delta}{2\sqrt\lambda}+\frac E Q\right)+\frac1Q.
\]

这里 $x_{\rm eval}$ 也包括 bias。最后一项仍是当前 `evaluate` 的向零截断。
它不涉及 encoder 泛化、未观察动作、偏差分布或完整 NDU 控制最优性。

## 4. i128 的完整输入域

合法域为最多 64 个普通特征，$|a_i|,|p_i|,|b|\le8Q$，bias 特征恰为 $Q$。
逐项绝对值和给出

\[
\sum a_i^2\le4097Q^2,\quad
\sum|a_ip_i|\le4104Q^2,\quad
D\le4105Q^2<2^{61},\quad |C|\le4112Q^2<2^{61}.
\]

因此每个分子 $|N_i|\le65736Q^3<2^{89}$，所有累积前缀也受相应绝对值和控制。
舍入商的粗界为 $|\hat t_i|<2^{40}$，可以放进 i64；
但现有 head 参数范围仍是 $8Q$，超出时必须拒绝，不能把范围裁剪称作同一无约束最优解。
余数倍增小于 $2^{62}$；$\sum e_i^2\le65D^2/4<2^{127}$；
$E\le5$ 时 $E^2D^2<2^{127}$。这些运算都适合 checked i128。

这些是全声明域的解析界，有限算例只核对实现细节。
HIA 当前标量 profile 的 64 位入口不能直接承载这些中间量；
仍需保留原 i128 实现或另做多字整数语义和执行验证。

## 5. 现阶段怎样使用

这说明当前 E 单条 critic 可以进一步改用全整数、非迭代提案。
它是一项对既定严格凸经验问题的精确结构化求解，不能由此推断所有大模型训练都能替代 BP。
多样本、多层非线性 encoder/decoder、正风险 CE 和一般 NDU 各自需要相应目标的求解与误差分析。
本轮仅提供数学推导与独立 Fraction 算例核对，没有修改 E/F 的冻结或待审 Rust 实现，
也没有测量或声称端到端训练加速。

源码依据：

- [HeadLearningContract 与维数域](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-neuron/src/head_learning_contract.rs)
- [所选动作统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-neuron/src/masked_head_learning.rs)
- [现有 Cholesky 与整数残差实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-neuron/src/masked_head_ridge.rs)
- [当前 head 评价与参数域](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-neuron/src/cell_head.rs)
