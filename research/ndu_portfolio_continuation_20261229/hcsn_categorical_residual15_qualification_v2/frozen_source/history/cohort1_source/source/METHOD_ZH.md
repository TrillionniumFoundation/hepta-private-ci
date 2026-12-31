# 固定 HCSN 特征场上的类别概率残差头

本阶段固定已有 HX、opposed renewal 和 theta memory，直接求解类别概率读出权重。目标是把原同训练池 bigram 纳入参数族，测量 HCSN 上下文带来的增量。状态：方法和源码；候选训练与自然数据新评价尚未执行。源依据为 integrated_operator_20261229_r2/model.py、run.py、probability_revision 的原报告及本仓 predictor/actor 方法。

## 1. 输出分布和可编辑参数

令 \(\phi(x)\in\mathbb R^D\) 为冻结的 HCSN 特征，原文字分支 \(D=33\)。当前字节 b 对应原同池 bigram 正概率 \(B(c\mid b)\)。设置
\[
q_W(c\mid x)=
\frac{\exp\{\log B(c\mid b)+w_c^\top\phi(x)\}}
{\sum_{k=1}^{C}\exp\{\log B(k\mid b)+w_k^\top\phi(x)\}}.
\]
在实数运算下，W=0 恢复 B。新头的目标编码为 categorical logits；原 log-smoothed-one-hot 回归头的 affine inversion 属于另一种目标编码。

只编辑 W。embedding、HX、reset/memory 以及特征归一化均冻结。特征计算与其费用仍是完整运行的一部分。

## 2. 固定经验问题的存在性、唯一性和梯度

固定 N 个训练位置、标签 \(y_n\)、特征行 \(x_n\) 与 offset \(b_{nc}\)。取
\[
\mathcal H=\{W:\sum_c w_c=0\},
\]
\[
\Phi(W)=\frac1N\sum_n
\left[\log\sum_c e^{b_{nc}+w_c^\top x_n}
-b_{n,y_n}-w_{y_n}^\top x_n\right]
+\frac{\lambda}{2}\|W\|_F^2,\qquad\lambda>0.
\]
共同类 logit 平移不改变分布；\(\mathcal H\) 固定这一 gauge。L2 项使目标连续、coercive 且 \(\lambda\)-强凸，因此在 \(\mathcal H\) 上有唯一最小解。

若 Q 是当前类别概率矩阵、Y 是 one-hot 标签矩阵、X 是特征矩阵，则
\[
\nabla\Phi(W)=\frac{(Q-Y)^\top X}{N}+\lambda W.
\]
在实数运算下，W 属于 \(\mathcal H\) 时该梯度也属于 \(\mathcal H\)。实现显式正交投影，控制浮点类均值漂移。

单行 softmax Hessian 为 \(\operatorname{diag}(q)-qq^\top\)。其绝对行和为 \(2q_c(1-q_c)\le1/2\)，故谱范数至多1/2。由此可用
\[
L=\lambda+\frac{\|X\|_F^2}{2N}
\]
作为保守的实数梯度 Lipschitz 上界，无需构造 \(CD\times CD\) Hessian。

## 3. 有限权重编辑和下降性质

令 \(G=P_{\mathcal H}\nabla\Phi(W)\)。对 \(0<\eta\le1/L\)，
\[
W^+=P_{\mathcal H}(W-\eta G),\qquad
\Phi(W^+)\le\Phi(W)-\frac{\eta}{2}\|G\|_F^2.
\]
该式由 L-smooth 下降引理和正交投影得到。从 W=0 出发的实数下降序列满足
\[
\operatorname{CE}(W_{\rm accepted})
\le\Phi(W_{\rm accepted})\le\Phi(0)=\operatorname{CE}(B),
\]
因为正则化项非负且初始正则化为零。这是同一固定训练池上的关系；验证、测试章的结果须实际测量。

实现最多128次更新，每次最多8次缩步。初始步长来自 L 的 float64 计算，每次试探重新计算目标并检查数值下降。缩步耗尽时返回最后已接受权重及 FINITE_DESCENT_SEARCH_EXHAUSTED。试探记录中的 descent_passed 只表示数值下降检查；持久权重保存钩子成功后才采用候选并记录 update_saved，保存失败向外传播。这里对概率头使用显式梯度，冻结生产器不做反向传播。

强凸性还给出同一点的界：
\[
0\le\Phi(W)-\Phi(W^\star)
\le\frac{\|P_{\mathcal H}\nabla\Phi(W)\|_F^2}{2\lambda}.
\]
证明是对强凸下界中的二次函数在 \(\mathcal H\) 上取最小值。实现末次更新后重新计算返回点梯度；gradient_gap_diagnostic 为 float64 诊断，strict_real_optimality_gap 和 floating_gradient_error_bound 保持 null，等待独立舍入界。

## 4. 有限数值与计量契约

入口支持 \(1\le N\le16384,\ 1\le D\le64,\ 2\le C\le256\)。特征与 offset 为有限 float64，绝对值至多 \(10^4\)，\(\lambda\in[10^{-4},1]\)。初始经验目标至多 \(20000+\log256\)；实数下降子水平集的权重 Frobenius 范数小于20004。因此实现的 \(10^6\) 单元素拒绝界保留这一子水平集。

使用平移 log-sum-exp 计算目标，按最多256行分块。非法标签、非有限值、权重越界和概率读出的数值下溢均明确失败。

每次矩阵调用分别记录尝试、完成和逻辑 MAC。调用方持有 mutable work 账本，所有正常和异常退出均须保存；推断也使用这一计量入口。异常调用可能已有部分工作，用 unknown 标记；数值事件、持久化、设备时间和内存由外层真实收据记录。逻辑 MAC 不能替代全部物理费用。

## 5. 与全局 NDU 的接线

类别 cross entropy 提供严格适当的基本评分；有限特征类、有限样本与正则化仍可能带来预测偏差。此头输出带模型世代和目标编码的概率报告，校准误差保持待测。

NDU 层使用实际条件律、风险偏好、资源预算和费用时点选择动作与输出组合。预测频率的拟合与风险偏好的选择分别对应这两个对象。多模态组合还需各自的输出分布、共同任务及真实配对数据。

W=0 的内容恒等不会退还已执行的特征计算费用。若发布 baseline 执行计划，应明确省去 HCSN 生产器；训练、试探及验证已经发生的费用保留。新头按新模型世代接入，旧请求继续绑定旧参数、缓存和状态。

## 6. 首次资格和自然文字比较

先完成有限例资格：零头与基线、可写出最优结构的二分类例、对称例、下降和末点梯度、拒绝及有限预算终止。源、配置和全部输入先冻结，再由 Runtime 执行。

自然比较固定原 seed30301/30302 的 direct 检查点特征生产器，原 RNG30001 的512×32训练池，并核对留存训练池身份。baseline 仅由该池计数，平滑0.1。读出配置固定为 lambda0.01、128更新、8缩步；不扩大为超参数搜索。

验证章 IX/X 按预先固定规则做选择，之后评价测试章 XI/XII 并同时报告 baseline。所有下降记录、失败、所选权重、基线、冻结 stem 身份和完整计算成本均保留。旧测试章已用于前期开发，这一结果属于探索比较。

整个模块解决固定特征场的概率读出问题。后续由独立自然数据评价、完整多模态生产器和 NDU 实际净收益实验决定其在 foundation model 中的作用。

