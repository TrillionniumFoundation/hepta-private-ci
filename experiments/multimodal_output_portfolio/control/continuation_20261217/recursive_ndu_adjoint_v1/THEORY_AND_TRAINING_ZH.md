# 递归 NDU 的有限事件伴随方程与训练接口

## 1. 局部算子

在同一公开节点，后继值x_i∈[0,1]，条件概率q_i≥0且Σq_i=1。设
\[
m=\sum_iq_ix_i,\quad v=\sum_iq_i(x_i-m)^2,\quad
h(Y)=(1+\beta\Delta)Y+\Delta cY^3=m-\alpha v.
\]
取0≤alpha≤1/2，beta,c,Delta≥0。由0≤v≤m(1−m)，右端在[0,1]；h严格递增且h(0)=0、h(1)≥1，所以唯一解Y∈[0,1]。记D=1+beta Delta+3 Delta cY²。隐函数定理给出
\[
Y_{x_i}=\frac{q_i[1-2\alpha(x_i-m)]}{D}.
\]
各偏导非负，总和1/D。因此沿[0,1]^n的线段积分得到
\[
|R(x)-R(z)|\le (1+\beta\Delta)^{-1}\|x-z\|_\infty.
\]
当前implicit cubic profile的alpha=1/4、beta=1、c=1/8、Delta=1/8，故界为8/9；均值及纯均值方差profile只有非扩张界1。该界不包含law变化、状态遗漏或critic偏差。

## 2. 概率law的导数

记A_i=x_i−alpha x_i²+2alpha m x_i。对单纯形切向变化Σδq_i=0，
\[
\delta Y=D^{-1}\sum_i A_i\delta q_i.
\]
A_i加共同常数不影响该式。若q_i=w_i/W，则
\[
Y_{w_j}=\frac{A_j-\sum_iq_iA_i}{WD}.
\]
若q=softmax(ell)，则
\[
Y_{\ell_j}=\frac{q_j(A_j-\sum_iq_iA_i)}D
=\frac{q_j}{D}[(x_j-m)-\alpha((x_j-m)^2-v)].
\]
代码分别返回非归一化weight导数和logit导数。零weight处按可行单侧延拓解释；浮点下溢不等于数学softmax有零概率。

固定叶值0.1和0.9，q=softmax(theta,−theta)。均值目标在theta=0的导数为−0.4；如果冻结law而只求叶值梯度，会错误地得到0。训练控制器不能省略law项。

profile局部偏导为
\[
Y_\alpha=-v/D,\quad Y_\beta=-\Delta Y/D,\quad
Y_c=-\Delta Y^3/D,\quad Y_\Delta=-(\beta Y+cY^3)/D.
\]
改变物理时间步若还改变转移、状态或alpha，必须另加对应链式项。

## 3. 根伴随与共享参数

后向求节点Y_v，再令a_root=1、其它a=0，从根至叶累加
\[
a_i\mathrel{+}=a_v R_{v,Y_i}.
\]
被多个父引用的节点要累加全部贡献。合并节点前必须保证其为同一可观察条件问题；相同embedding或终端分布本身不够。

对共享参数theta，完整导数为
\[
\nabla_\theta Y_0
=\sum_{\ell\ {\rm leaf}}a_\ell\nabla_\theta\Phi_\ell
+\sum_{v,j}a_vR_{v,\ell_j}\nabla_\theta\ell_{vj}
+\sum_{v,r}a_vR_{v,r}\nabla_\theta r_v.
\]
r为profile参数；直接以weights参数化时换成weight项。实现返回的局部梯度已乘节点伴随，调用方不应再乘一次。共享参数出现在多个节点时，继续累加其Jacobian收缩。证明来自局部隐函数定理与无环图链式法则的拓扑归纳。

私有J未公开时，组内后验权重通常是p_j P(g|j)/Σ_kp_kP(g|k)；p变化必须穿过归一化。不能为求梯度而把J改成公开观察。当前两列相同首组reach的简化不适用于任意策略。

## 4. 训练、质量与编辑

每个输入条件的C_m(theta)=E_theta[Q_m]−kappa_m应在同一law上用普通期望计算，不再套递归风险算子。质量promise另需满足条件期望传递关系。

最大化L=Y_0+Σlambda_m C_m，lambda≥0时，theta做上升，lambda做下降：lambda←[lambda−eta C]_+在违反约束时增大惩罚。非凸共享网络并不因此获得全局最优保证；原逐输入/模态约束也不能先合成一条平均门。

直接权重编辑可用根伴随产生候选，例如固定law与状态下的加权残差拟合。参数影响未来状态、反馈和概率law时，冻结近似遗漏的项必须计量。局部拟合最优不能替代完整生成过程最优。固定55的A/B/C结果已经说明，训练上准确实现的方向仍可在开发集退化，下一步要改进条件表示和方向泛化，并用新独立测试验证。

U、martingale系数Z、参数梯度是不同对象。本模块没有提供encoder/动力学/输出头的Jacobian；完整训练须通过有依据的微分或随机梯度方法提供它们。

## 5. 真实整数推理与HIA

实际counts、u64阈值和媒体量化通常分段常数，在边界不连续。这里的连续导数不能直接称为这些离散程序的精确参数梯度；straight-through也不是本推导的结论。

可先训练明确的连续模型或使用正确的score-function估计，再编译到整数控制器，复核完整law、质量、费用和NDU。既有dyadic差界只覆盖其固定策略族；扩族需重新界定误差。

HIA可以先实现局部系数、伴随累加和数值契约，随后接张量Jacobian层。当前实现为双精度功能参考，隐式根采用有限迭代，不提供区间误差证明。代码数值域将beta、c、Delta分别限制为[0,1e6]，节点数≤4096、出度≤512、可达边数≤131072；这是实现范围，数学推导的假设单独列于上文。

## 6. 已完成的功能验证

ROOT唯一运行validate_adjoint.py，正常chunk2e5c88、exit0。12个共享参数嵌套图同时改变多个节点logit、四个叶值及根alpha，用两个步长作中央差分，最大绝对差2.923651945541117e−11。另通过均值/方差手算导数、隐式方程残差、weight缩放、重复节点累加及八种非法输入/图结构拒绝检查。

这是明确解析样例的功能验证，不是模型训练、自然任务或所有浮点输入的形式证明。VALIDATION.json保存数值结果与两个源码SHA。没有运行真实整数策略、模型或optimizer。
