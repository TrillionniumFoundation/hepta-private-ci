# Joint196 R3 严格解析射线推导（离线后重写稿）

本文件是 2026-12-20 工作区离线后重新撰写的数学推导。它不是原冻结证明或程序的字节恢复。以下论证说明 R3 算法在明确前提下为何有效；历史执行数值来自同目录的结果重述，当前没有重新读取私有系数或执行模型。

## 1. 两个不同中心和固定参数族

记原 parent 头为 \(p\)，已有 reference 头为 \(r\)，待修改头为 \(\theta\in\mathbb R^{196}\)。这 196 个数包括 Q 三行的 147 个权重/偏置和 Belief 一行的 49 个权重/偏置。W1 与 b1 固定为 reference 的既有版本，其中 charge 输入列的删除已经发生。

目标是
\[
f(\theta)=\tfrac12\|\theta-p\|_2^2.
\]
安全价值、tanh 展开和 trust 区域以 \(r\) 为中心。不能把目标中心 \(p\) 和展开中心 \(r\) 混为一谈。

原始编译问题写成 \(s_i(\theta)\ge0\)，共 \(m=36348\) 条。前提是 reference 满足所有 \(s_i(r)>0\)。R3 的历史预检观察满足这一前提；本重写稿不重新验证私有数据。

## 2. reference-safe 动作为何保持全部设计价值

对每个冻结 law \(\ell\)，设 reference 值为 \(\bar V_\ell\)。令
\[
\bar Q_\ell(s,a)=R_\ell(s,a)+\sum_{s'}P_\ell(s'|s,a)\bar V_\ell(s').
\]
每条边费用应只按原 evaluator 的约定扣除一次；继续动作在原形式中可写为 \(\sum p(\bar V_\ell(s')-\mathrm{fee}_{ss'})\)。

定义
\[
S(s)=\{a\text{ 合法}:\bar Q_\ell(s,a)\ge\bar V_\ell(s),\ \forall\ell\}.
\]
若候选策略每个状态选择 \(S(s)\) 中的动作，则在有限 DAG 上按逆拓扑序归纳，有 \(V^\pi_\ell(s)\ge\bar V_\ell(s)\)。终止状态由奖励直接成立；后继状态不等式经非负转移权重相加后仍成立，再使用该状态的安全动作不等式即可。这个单调性论证需要非负权重和有限 DAG，不把原 evaluator 的数值概率规范替换为另一种实现。

同 hidden49 和同合法动作 mask 的状态共享头分数，所以使用组内安全集的交集，并固定原 reference 的共同实际动作作为 witness。保证 witness 不被任一 unsafe 动作击败即可保证理想分数的 argmax 安全；选中的动作也可以是另一个 safe 动作。first-argmax 的低编号 tie 规则通过原固定 margin 处理。实际浮点 Actor 仍要独立检查。

此结论只覆盖被冻结的设计状态和两个 law，不覆盖新的市场、新状态或随参数改变的环境 law。

## 3. Belief 非线性与凹约束

令 \(t(z)=\tanh(z/2)\)。直接求导得
\[
t'(z)=\tfrac12(1-t(z)^2),\qquad
t''(z)=-\tfrac12t(z)(1-t(z)^2).
\]
在 \(|u|\le1\) 上，\(\max |u(1-u^2)|=2/(3\sqrt3)\)。因此
\[
\tfrac12\sup_z|t''(z)|=1/(6\sqrt3)<1/10.
\]
设原严格区间给出的中心中点为 \(t_0,g_0\)，误差为 \(\varepsilon_0,\varepsilon_1\)。在 \(|\delta z|\le\rho\) 内，
\[
\beta t(z_0+\delta z)\ge
\beta(t_0+g_0\delta z)
-|\beta|(\varepsilon_0+\rho\varepsilon_1+\delta z^2/10).
\]
这使用原区间的有效性及 clip-free 条件；重写稿没有替代原区间产生程序。它与线性 Q 差相加形成凹二次 slack，故原安全区域是实际动作条件的保守内近似。

## 4. 沿唯一方向得到全部一元多项式

取保存方向 \(d\)，定义理想射线
\[
\theta(\alpha)=r+\alpha d,\qquad 0\le\alpha\le1.
\]
对每条原约束，
\[
s_i(\alpha)=a_i+b_i\alpha-c_i\alpha^2,\qquad a_i>0,\ c_i\ge0.
\]

对比较行，设 \(h\) 是冻结 hidden 行，\(u=h^\top d_B\)，\(v\) 是 witness 与 unsafe 的 Q 方向分数差。则
\[
a_i=k_i^{\mathrm{exact}},\quad
b_i=v+\beta_i g_{i,0}u,\quad
c_i=|\beta_i|u^2/10.
\]
19,943 条比较行全部保留。16,404 条 trust 行是 \(1\pm\alpha u\)。记 \(z=r-p\)，最后一条半径约束为
\[
16-\|z+\alpha d\|^2
=(16-\|z\|^2)-2\alpha z^\top d-\alpha^2\|d\|^2.
\]
因此它也满足同一形式。算法不删行、不改变 witness、不修改原 margin 或半径。

## 5. 每条约束的半余量解析步长

目标是给出 \(u_i>0\)，使 \(0\le\alpha\le u_i\) 时
\(s_i(\alpha)\ge a_i/2\)。

若 \(c_i=0,b_i\ge0\)，该行不限制正步长。若 \(c_i=0,b_i<0\)，取
\[
u_i=\frac{a_i}{-2b_i}.
\]
直接代入即可得到半余量结论。

若 \(c_i>0\)，方程 \(s_i(\alpha)=a_i/2\) 的唯一正根为
\[
\alpha_i^*
=\frac{b_i+\sqrt{b_i^2+2a_ic_i}}{2c_i}
=\frac{a_i}{\sqrt{b_i^2+2a_ic_i}-b_i}.
\]
后一个表达式避免直接使用两个可能接近的数之差作为分子。

为了使上界严格且可用有理数检查，固定 \(K=128\)、\(S=2^K\)。对非负有理数 \(x=P/Q\)，定义
\[
N=\left\lceil\frac{PS^2}{Q}\right\rceil,\quad
M=\lceil\sqrt N\rceil,\quad U=M/S.
\]
整数平方根和整数比较即可计算 \(M\)，并有 \(U^2\ge x\)。令 \(x=b_i^2+2a_ic_i\)，使用这个向上包络 \(U_i\)，定义
\[
u_i=\frac{a_i}{U_i-b_i}.
\]
由于 \(c_i>0,a_i>0\)，精确平方根严格大于 \(|b_i|\)，故分母为正。又因 \(U_i\ge\sqrt x\)，得到 \(0<u_i\le\alpha_i^*\)。凹抛物线在区间 \([0,\alpha_i^*]\) 内至少为 \(a_i/2\)。原构造还对每个有理 \(u_i\) 直接代入核验这个不等式；任何失败都会停止。

## 6. 同时保证相对 parent 的头范数下降

令
\[
g=(r-p)^\top d,\qquad q=\|d\|^2.
\]
只有 \(q>0,g<0\) 时继续。零方向或非下降方向均拒绝，不另选方向。

范数平方变化为
\[
\|r+\alpha d-p\|^2-\|r-p\|^2=2\alpha g+\alpha^2q.
\]
当 \(0<\alpha\le-g/q\) 时，
\[
2\alpha g+\alpha^2q\le\alpha g<0.
\]
因此同时选取
\[
A=\min\{1,-g/q,\text{所有有限 }u_i\},\qquad
\alpha_{\mathrm{target}}=A/2.
\]
所有量均用有理数处理；若无法得到正步长则拒绝。本算法不试验其他步长或候选。

## 7. 四分之三余量证明

每个 slack 是凹函数，且 \(s_i(0)=a_i\)、\(s_i(A)\ge a_i/2\)。对任意 \(0\le\alpha\le A/2\)，令 \(\lambda=\alpha/A\le1/2\)，凹性给出
\[
s_i(\alpha)\ge(1-\lambda)s_i(0)+\lambda s_i(A)
\ge a_i(1-\lambda/2)\ge3a_i/4>0.
\]
同时，\(\alpha\le A/2\le-g/q\) 保证严格范数下降。这个结论说明固定半 cap 是保守可行构造，不说明它是最大可行步长或最优步长。

## 8. binary64 步长与实际参数舍入

把有理 \(\alpha_{\mathrm{target}}\) 转为 binary64；若转换结果大于原有理值，仅调用一次向零的 nextafter。检查正、有限以及
\(0<\hat\alpha\le\alpha_{\mathrm{target}}\)。下溢至零或其他失败则停止。这样第 7 节对使用精确有理 \(\hat\alpha\) 的理想射线仍成立。

然而实际参数是 binary64 乘加得到的
\(\tilde\theta=\mathrm{fl}(r+\hat\alpha d)\)，一般不精确落在理想射线上。四分之三余量证明不能自动转移为对 \(\tilde\theta\) 的结论。

因此原流程先保存再重载实际 196 个参数，逐字检查存储一致；随后将这些 binary64 字作为精确有理数，调用未改动的原 exact_check 重新计算全部原多项式。验收必须同时满足：

- 全部比较、trust、radius slack 严格大于零。
- 头范数相对 parent 严格小于 reference。
- 完整候选 checkpoint 保存重载保持相同参数字。

任何失败均保留，不缩步重试。实际通过后仍须运行原 Actor，确认真实浮点 first-argmax 动作属于原安全集合，并重新计算两个 law 下的全部候选值。这才把“数学射线”“实际保存参数”“真实策略价值”三层证据连接起来。

## 9. 全网络范数及适用限制

若 reference 和候选共享固定 W1 编辑 \(\Delta W_1\)，且其他非头部值相同，则全网络相对 parent 的范数平方为
\[
\|\Delta W_1\|^2+\|\theta-p\|^2.
\]
头部平方范数严格下降会使全网络范数严格下降，但其百分比通常不同，必须分别报告。

R3 的历史结果显示动作和所有 reference 值完全不变，仅参数距离小幅下降。没有对偶 gap、固定凸问题近最优性或全局神经网络最优性结论。此 binary64 联合 Q/Belief 问题不等同于 093ed 的固定 H/B、F32 Q147、半径及标签问题。该推导也不提供新状态泛化、当前 Pocket4 交易收益、F32 执行或 HIA 原生回滚的证据。

本新稿可用于审阅数学逻辑；恢复原私有系数、程序、完整值向量和执行日志后，才能恢复完整可复现实验交付。
