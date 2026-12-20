# 学习条件指数矩：可训练的 NDU 停止控制器

2026-12-19。本方法在新的 participant 隔离 cohort 产生模型输出之前固定。

## 目标与训练对象

首个响应后的可观察历史为 h，初始与精修文本质量 q0、q1 属于 [0,1]。
精修费用 c1=eta*n1，最多64个输出token，eta预设为0、1/256、1/64效用/token。
固定rho=1，停止与精修应比较

\[
m_0(h)=E[e^{-q_0}\mid h],\qquad m_1(h)=E[e^{c_1-q_1}\mid h].
\]

预算可行且m1<m0时精修，否则停止。已经支付的initial成本在同一h的比较中抵消；
在跨上下文的全局经验CE中仍必须计入。不能将条件指数矩替换成条件平均质量的指数。

令ma(h)=exp(phi(h)^T wa)，phi仅包含有界initial可观察量。停止标签为exp(-q0)，
精修标签为exp(eta*n1-q1)。对每个动作求解

\[
F_a(w)=\frac1n\sum_i\{\exp(\phi_i^Tw)-z_{a,i}\phi_i^Tw\}
       +\frac\lambda2\|w\|_2^2,\quad\lambda>0.
\]

这是一种正实数条件均值损失，不假定z是Poisson计数。对任意正预测m，
条件风险m-E[z|h]log(m)的唯一最小点为E[z|h]，故它学习NDU需要的量。
有限线性模型的梯度与Hessian为

\[
\nabla F=\Phi^T(\exp(\Phi w)-z)/n+\lambda w,\quad
\nabla^2F=\Phi^T\operatorname{diag}(\exp(\Phi w))\Phi/n+\lambda I.
\]

每项exp(t)-z*t有有限下界，因此F连续、coercive且lambda强凸，存在唯一有限最优解。
真实梯度范数r给出||w-w*||<=r/lambda与F(w)-F(w*)<=r^2/(2lambda)。
浮点残差是数值诊断，未经舍入误差包络不构成严格实数上界；优化误差也不包含函数类、正则化或总体统计误差。
阻尼Newton法只训练小型critic，不对冻结decoder反向传播，不能称为已求解整个大模型参数场。

## 推理与HIA

log单调，所以动作比较只需两个dot product，不需要在gate内计算指数。
停止log-moment属于[-1,0]，精修属于[-1,64*eta]；投影到对应区间不增加相对真实值的绝对误差。
若两个预测在所有h上的log-moment误差都不超过epsilon，贪心条件CE损失最多2*epsilon；
有限多步可按单调性与平移等变性累加。样本内均方误差不等于这一致误差前提。

HIA适合实现有界特征量化、dot product、裁剪、比较、token预留及版本绑定。
若两项实现误差分别不超过e0、e1，比较间隔严格大于e0+e1则动作不变。
本轮CPU严格使用PLAN中的小于/大于比较，只有精确相等才停止；不引入误差deadband。
未来HIA若对数值不确定区间采用停止fallback，需要独立冻结该规则并计入它引入的策略差异，不能把它称为原方案的精确平局。
具体定点误差、权重范数和机器实现仍须独立验证，现有整数质量核不自动证明此新gate。

## 独立评估

cohort选样冻结于315a8e9ab1e64ac650f21b28b108a0419cfb35d8：12名新participant，
train/calibration/sealed_test各4人，每人8条。只用train标签训练，lambda候选1/100、1/10、1；
calibration按含initial与选中精修token费用的全局经验CE选择，数值平局优先较强正则化。
测试目标只在critic权重、全部测试决策与选中输出身份固定以后评分。

保留相同特征及调参菜单的期望净质量ridge critic，以及copy、always-initial、always-refine、
固定规则基线；报告全部费用偏好与participant结果。完整链的前缀重放不等于在线延迟实测。
四个测试participant不足以证明总体优势；公共字幕预训练重合未知，也不建立音视频语义生成结论。

cleaned 与 known-projected 两种终端表示分别训练、分别报告，不依据测试结果挑选表示。
在线比较预先指定 NDU/known-projected/eta=1/256、always-initial、always-refine，按opaque packet index轮换三策略顺序，共享模型载入费用单列。
