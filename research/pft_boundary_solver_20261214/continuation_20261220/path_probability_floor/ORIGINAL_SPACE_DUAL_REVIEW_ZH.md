# 路径概率求解器的全原坐标下界复核

2026-12-20（America/New_York）。继承求解器 SHA256 为 `22c3bd99789fe503bb687e6a42cecd43c1cb499cef6b2be5d0867bd527ceca57`。原始文件来自上轮尚未提交的 `path_probability_floor` 目录；本轮保持其字节不变，不将已有总路径 NLL、强凸下界或单乘子搜索冒称新算法。

## 1. 已审阅内容和结论

完整审阅了原求解器、理论、协议、七项合成测试及 `path_probability_actual` 的 registration 和 runner_helpers。独立重新运行原七项测试全部通过。新增五项独立检查也全部通过，具体数字与来源摘要见 `independent_review_results.json`。

原实现的目标行空间降维是有根据的：被保留的目标行空间外方向只增加能量；它在下界诊断中还计算完整数值保护空间的梯度，因此没有把被数值目标行空间舍弃的方向直接忽略。原坐标完整词表复核、P U、Q 能量、stationarity 与 gap 门均实质执行。SciPy 的 success 标志没有被用来代替这些检查。当前没有复现到原实现错误接受实际候选的问题。

需要保持一个更细的数学区别：数值 SVD 得到的 N 仅近似精确 ker(P C^(−T))。原理论的 tangent 下界对精确 N 成立；代码的普通 F64 数值诊断不能由此升格为原问题的严格全空间下界。极小 P U 本身也不能保证最优性能量没有偏差，特别是 H 对偏转方向极敏感时。

本轮增加 `original_space_dual.py`，用等式 Lagrange 乘子在全部原始参数坐标上建立另一条下界。它不需要数值 N、目标行空间或原求解器内部变量。原 solver 的字节、门槛和协议保持不变，新诊断另行报告。

## 2. 独立于数值零空间的下界

记 U∈R^(d×k)，P∈R^(m×d)，Q=C C^T 正定，L(U) 为原完整词表的整条路径 NLL，alpha=−log(rho)。目标是

\[
E^*=\inf\{E(U): P U=0,\ L(U)\le\alpha\},\qquad
E(U)=\tfrac12\operatorname{tr}(U^T Q U).
\]

对任意非负路径乘子 mu 和任意有限等式乘子 Zeta∈R^(m×k)，定义原空间 Lagrangian

\[
\mathcal L(U;\mu,\Zeta)=E(U)+\mu(L(U)-\alpha)+\langle\Zeta,P U\rangle.
\tag{1}
\]

L 对仿射 head logits 是凸函数，故 mathcal L 在 Q 度量下 1-强凸。对任意试探点 U，其全部原坐标梯度为

\[
R=Q U+\mu\nabla L(U)+P^T\Zeta.
\]

因此对任意 W，

\[
\mathcal L(W)\ge\mathcal L(U)+\langle R,W-U\rangle
+\tfrac12\|W-U\|_Q^2.
\]

对右边的 W 求无约束极小，得到

\[
\boxed{\mathrm{LB}_{=}(U,\mu,\Zeta)
=E(U)+\mu(L(U)-\alpha)+\langle\Zeta,P U\rangle
-\tfrac12\|C^{-1}R\|_F^2\le E^*.}
\tag{2}
\]

最后一个不等式只用弱对偶：对任意原问题可行 W，mu(L(W)−alpha)≤0 且 P W=0，所以 inf mathcal L≤E(W)。该证明不需要 Slater、不要求试探 U 可行，也不要求 Zeta 最优或线性方程精确求解。

**不能省略的项是 〈Zeta,P U〉。** 只有严格 P U=0 时它才是零。绝对保护残差很小而乘子很大时，该项仍可很大，直接略去可能造成错误的下界。

## 3. 选择等式乘子只影响紧致程度

给定试探 U、mu，最大化式 (2) 对 Zeta 的值，相应正规方程为

\[
(P Q^{-1}P^T)\Zeta=-\mu P Q^{-1}\nabla L(U).
\tag{3}
\]

它来自对 (2) 求导：P U−P Q^(−1)(Q U+mu∇L+P^T Zeta)=0，P U 两项精确消去。令 P_w=P C^(−T)、G_w=C^(−1)∇L，代码以

\[
\min_{\Zeta}\|P_w^T\Zeta+\mu G_w\|_F^2
\]

的有界精度最小二乘产生一个乘子。即使这个计算使用数值 rank 截断或没有精确求解，只要 Zeta 有限，式 (2) 的精确实数有效性不变；改变的是下界的紧致程度。这与把近似 N 当成真正可行子空间的逻辑不同。

实现分别按原坐标梯度和展开白化表达式计算残差，报告两者的差异，并用两者较大的范数计算保守方向的数值诊断。它们在精确算术中相等；该做法仍不构成带舍入方向的区间算法。

## 4. 严格保持和数值容差不是同一个优化问题

原程序使用 max|P U|≤epsilon 的数值接受门。若有意研究这个放宽的数学可行集，任意 Zeta 满足

\[
\langle\Zeta,P W\rangle\le\epsilon\|\Zeta\|_1
\quad\text{whenever }\|P W\|_\infty\le\epsilon.
\]

在 Lagrangian 中减去 epsilon||Zeta||_1，可得该放宽问题的独立下界

\[
\boxed{\mathrm{LB}_{\epsilon}=\mathrm{LB}_{=}-\epsilon\|\Zeta\|_1.}
\tag{4}
\]

模块同时报告 strict_equality 与 protection_tolerance 两套下界及 gap。只有试探点真正满足相应约束，E(U) 才构成对应问题的原始上界；仅仅报告一个数值 gap 不能消除原始可行性检查。普通 F64 的实际 residual 与 loss 不是严格实数包围，因此两个输出都明确为数值诊断，不宣称机器已证明精确下界或可行性。

## 5. 五项新增检查的含义

1. 单 target、非对角 Q、非平凡保护矩阵：二分类式概率条件可解析化为一个线性 logit 阈值，给出独立解析最优能量，验证原空间下界与其关系。
2. 人工构造近似保护方向：P U 小于 1e−8，但 H 的放大使该方向选出的能量约为真正最优值四倍。新下界保留等式项并始终低于解析最优值。这是数值空间区别的数学例子，**不是对原求解器错误接受的复现**。
3. 同 rho=.95、位置代价不等的四位置例子：总路径方案与独立原坐标 SLSQP 一致，能量低于逐位置等概率解；报告各 token 概率，避免将总路径优化误解释为每个位置概率都相同。
4. 父 logits 含 1e18 公共偏移：分组表示能计算小更新，但实际原坐标加法吞掉它；原求解器的完整原词表终检正确拒绝，未把内部可行误报为原数组成功。
5. 同一 prefix 被指定两个不同 target：目标路径乘积上确界为 1/4，总 NLL 下确界为 2 log 2，无法满足 .95。随机数组检查仅辅助验证，结论来自解析熵界。

## 6. 去中心化数据冲突的解析下界

若若干注册观测拥有严格相同的 H 行与父 Z 行，它们对任意共享 U 都给出同一分布 p。设该组有 N 个 target，其中第 v 类出现 n_v 次，q_v=n_v/N。该组贡献

\[
-\sum_v n_v\log p_v=N H(q)+N D_{KL}(q\Vert p)\ge N H(q).
\tag{5}
\]

若 S 为真子集且所有 target 都在 S，有限 softmax 的冻结补集仍有正概率，因此该组的 CE 严格大于 N H(q)。不同严格相同行分组的这个下界可以相加，它不依赖共享 head 是否有足够秩。若 alpha 不超过相加下界，原问题不可行；这是一条解析冲突条件，不能用“增加训练时间”消除。

这说明不同 Cell 上互相矛盾的同一输入标签需要定义概率目标或任务条件，而不是把每条轨迹都要求近乎确定地同时实现。不能把不同输入或仅近似相等的特征归为此种严格冲突。

## 7. 模型与云端执行接口

实际模型 runner 和云数组 runner 可以在原 solver 返回可行 update 后调用：

```python
extra = original_space_dual(H, Z, targets, writable, U, result['multiplier'],
                            protection=P, metric=Q, rho=.95)
```

应在独立输出字段保存 extra，且不得据此修改已经注册的求解器候选、rho 或 F32 安装方式。实际模型检查仍要重新前向、完整目标路径概率、greedy、保护和恢复。云端只跑数组时，不得把它标记为新模型推理或分布式训练收益。

## 参考与已核对一手来源

- Boyd and Vandenberghe, *Convex Optimization*, Cambridge University Press, 2004：[作者公开书页](https://web.stanford.edu/~boyd/cvxbook/)。使用标准凸对偶与强凸不等式，具体式 (2)–(5) 在本文件证明。
- Li, Chen, Tai and E, *Maximum Principle Based Algorithms for Deep Learning*, JMLR 18(165), 2018：[正式论文页](https://jmlr.org/papers/v18/17-653.html)。伴随条件是优化目标导出的条件，不能把文本 label 直接当伴随终值。
- Ma, Protter and Yong, *Solving forward-backward stochastic differential equations explicitly—a four step scheme*, PTRF 98, 339–359, 1994：[作者保存的正式发表稿](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MPY-PTRF93publised.pdf)。Four-Step Scheme 的输入含给定系数及终端函数，不能由一个 input/output pair 自动恢复这些对象。
