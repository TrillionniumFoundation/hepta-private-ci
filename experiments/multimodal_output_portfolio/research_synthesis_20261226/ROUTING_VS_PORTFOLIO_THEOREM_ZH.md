# 动作随机化与输出资源组合

## 当前接口

冻结提交 e139aa0fad580285bd70b843691b594236b22029 的 finite_parameter_endpoints_v1/source/research/natural400_objective_walsh_native.py 在 _evaluate 中调用 _ce(node.log_policy, action_values)。三个 action 值是 Emit 与两种细化的净 continuation；创新的两点概率由独立 kernel 给出。动作概率与同时资源配置权重须区分。

以下纯数学推导不增加模型、C0或私有目标调用，不改变任何冻结实验。

## 命题一：固定 continuation 下的概率最优解

给定有限值 \(Q_1,\ldots,Q_k\)、\(\eta>0\)，定义
\[
 C_\eta(\pi,Q)=-\eta^{-1}\log\sum_i\pi_i e^{-\eta Q_i},\qquad
 \pi\in\Delta_k.
\]
则
\[
 \max_{\pi\in\Delta_k}C_\eta(\pi,Q)=\max_iQ_i,
\]
且最优概率的正质量只能在最大值 action 集合上。

**证明。** 因为 \(-\log x\) 严格递减，问题等价于最小化线性函数 \(\sum_i\pi_i e^{-\eta Q_i}\)。这是各指数项的凸组合，最小值及取等号条件直接给出结论。

## 命题二：有 action floor 时

若规定 \(\pi_i\ge\ell_i\ge0\)、\(\sum_i\ell_i\le1\)，则最优解将 floor 之外全部质量分给最大 \(Q_i\) 的 action。并列时可在该集合内任意分配。

**证明。** 写 \(\pi=\ell+r\)，其中 \(r_i\ge0,\sum_i r_i=1-\sum_i\ell_i\)。目标中 floor 项固定，剩余仍是命题一的线性最小化。

这两条是固定 \(Q\) 的局部控制结论。共享参数 \(\theta\) 可能同时改变策略、状态与叶值，不能据此声称已经找到当前参数盒的全局最优。结论是：仅将随机 action 概率称为 portfolio，不能推出资产分散式的内点最优。

确定性的反馈控制仍可根据不同可见历史选择不同动作。局部命题不否认信息与反馈带来的收益，也不把反馈控制等同于对全部输入固定一个 action。

## 有意义的资源组合

若希望优化同时分给多个生成过程的计算比例，应另定义
\[
 w_m\ge0,\quad\sum_mw_m\le1,\quad
 \dot B_t=-c(X_t,w_t),\quad B_t\ge0,
\]
以及联合动态
\[
 dX_t=b(X_t,w_t)dt+\Sigma(X_t,w_t)dW_t,\qquad Y_T=D(X_T).
\]
状态包括各模态未完成表示、共享语义、可见信息、剩余预算和必要的风险状态。此时 \(w\) 改变未来 law 与 \(Q(w)\)，固定 \(Q\) 的前提不再成立。

联合质量必须定义跨模态的一致性。文字、声音、图片和视频的单项得分不能在量纲与依赖不明时直接相加。共享encoder、并行执行、顺序执行与缓存的成本也应分别建模。

随机化还可能由探索正则、跨context的公平性/覆盖率/风险承诺等额外约束产生；这些是模型组成部分，应明确写出，不能在证明时省略、解释结果时再补入。

## 一个有条件的解析例子

若共同量纲的增益向量 \(R\) 为高斯，均值 \(\mu\)、协方差 \(\Gamma\)，联合收益 \(w^\top R\)，则固定 entropic CE 给出
\[
 C_\eta(w^\top R)-c(w)
 =w^\top\mu-\frac{\eta}{2}w^\top\Gamma w-c(w).
\]
它由高斯矩母函数直接得到。若 \(c\) 凸，目标凹；严格凹和合适的紧可行域可给出唯一最优解及KKT条件。这展示协方差进入资源组合的原因，不声称当前多模态增益已经高斯、动态已经校准或解析解已可部署。

Merton的连续时间配置问题先规定财富动态、预算及效用，才推导最优控制。生成任务可以借用其方法，但必须自行定义这些对象。来源：Merton (1969), Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case, Review of Economics and Statistics 51(3), 247–257，[原文](https://r.jordan.im/download/investing/merton1969.pdf)。

## 实际研究的三个独立问题

1. 算子、状态传播与完整参数导数是否正确。
2. 在固定评价语义下，有限参数更新是否提高目标。
3. 在同等可见信息与费用下，新输入上的联合输出是否优于最强静态或直接实现。

局部导数通过不推出后两项。当前固定端点菜单与自然16行实验分别处理这些缺口；固定参考系数评价将进一步分离输出/策略变化与评价尺度变化。

## log_mass与归一化

若保存的是 log_mass，实数解释的权重为保存字指数化所得；它与保存概率字重新取log的图可以不同。对任意固定非负有限质量 \(w\)，且至少一项为正，
\[
 C_w(x)=-\eta^{-1}\log\sum_iw_i e^{-\eta x_i}
\]
仍单调、平移等变、在sup范数下1-Lipschitz。它不要求 \(\sum_iw_i=1\)。但
\[
 C_w(x)=C_{w/\sum w}(x)-\eta^{-1}\log\sum_iw_i,
\]
所以constant-preserving性及概率解释需要处理归一化偏移。跨候选质量总量变化时不能漏掉该项；在非线性递归树中也不能随意删去各节点偏移。上述实数结论不提供整个IEEE计算图的向外误差界。
