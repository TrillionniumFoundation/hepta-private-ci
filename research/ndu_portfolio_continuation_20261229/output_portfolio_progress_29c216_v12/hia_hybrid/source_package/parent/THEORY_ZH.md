# 有限时域、现金平移的 G+ 原生区间核

此源码包尚待独立审查及实际执行。新核使用 C11 binary64，保存全部区间运算；独立 Python reader 以精确有理数检查实际保存的端点，没有调用 C、求平方根或搜索最优点。它是可供 HIA 移植对照的算术参考，不是 HIA 执行记录。

## 1. 与现有 Rust NDU 的区别

固定 main d60ed0bd 的 moment_ndu.rs / moment_ndu_range_v2.rs 使用隐式
\[
(1+h\rho)u+h\lambda\log\cosh u
=m-\beta h(\sqrt{1+\operatorname{Var}(v)/h}-1)+h r.
\]
其准入要求 \(\rho>\lambda\) 和严格压缩，不能直接表示本次 \(\gamma=1\) 的有限 DAG。源码没有改动这些已有 API。新接口直接计算有限 G+，终止性来自调用方有限状态图的严格秩下降，而不来自折扣收缩。

## 2. 真实概率约束与严格全支持子域

对整数质量 \(c_i\ge0\)、\(0<\sum c_i\le10^9\)，取精确
\(p_i=c_i/\sum c_i\)。零质量坐标保留在输入中，规定其 \(q_i=0\)。
\[
G^+_{h,\beta}(p,v)=
\min_{\substack{q\in\Delta,\ q_i=0\ (p_i=0),\ \tau\ge0\\
\sum_{p_i>0}(q_i-p_i)^2/p_i+h\tau^2\le h\beta^2}}
\{q\cdot v+h\beta-h\tau\}.
\]
可行集非空紧，且目标连续。由于每个 q 为概率向量，G+ 在所有 v 上单调、常数平移等变、凹且对无穷范数非扩张；常数输入 c 的值恰为 c。

设全部输入位于固定区间 [l,u]，宽度 W=u-l，要求
\[
h>0,\quad\beta\ge0,\quad\beta W<1.
\]
写 \(m=\sum p_iv_i\)、\(s^2=\operatorname{Var}_p(v)\)。去掉 q 非负约束后的椭球线性优化，由 Cauchy–Schwarz 得候选
\[
\tau_*=\frac{\beta}{\sqrt{1+s^2/h}},\qquad
q_i^*=p_i[1-\tau_*(v_i-m)].
\]
质量总和为一，椭球约束饱和，且
\[
q_i^*/p_i\ge1-\beta W>0 \quad(p_i>0).
\]
因此候选也是原概率约束问题最优点，精确值为
\[
G^+=m+h\beta-\sqrt{\beta^2h(h+s^2)}
=m-\frac{\beta s^2}{\sqrt{1+s^2/h}+1}.
\]
\(\beta=0\) 时为精确均值。此核在未证明严格全支持域时拒绝；全局前缀 G+ 求解器继续处理其余域。不得在截断支持区调用本核的平方根公式。

Native 用向外 width_upper、product_upper、margin_lower 保证
\[
W\le W_U,\quad \beta W_U\le P_U,\quad0<M_L\le1-P_U.
\]
Reader 将这些位解释成精确 dyadic 并核对不等式。R14 中真实 \(\beta W<1\)，但 native 的向外界无法证明正 margin，故返回 FULL_SUPPORT_UNPROVEN。该返回表示保守准入失败，不声称数学模型非法。

## 3. 子值区间、费用与原点

若每个真实子值满足 \(v_i\in[L_i,U_i]\)，则
\[
G^+(p,L)\le G^+(p,v)\le G^+(p,U).
\]
若一次共同前置费用在 \([f_L,f_U]\)，最终界为
\[
[G^+(p,L)-f_U,\ G^+(p,U)-f_L].
\]
随机后置费用必须先逐原子包含在 [L_i,U_i] 内；共同前置费用只扣一次。输入接口同时保留计数、子值区间和费用区间，不把真实费用偷换成平均数。

统一终端原点平移 c 时，所有 terminal/Stop 质量、全部 continuation 和相应数值域均平移；成本、动作集合及物理核保持原值。有限 DAG 的归纳结合 G+ 的现金平移和 max 的平移，给出根值也平移 c。仅移动某些 continuation、保持 Stop 障碍不动不满足这个命题。

相同后继条件律的空转若增加共同严格正费用 f，值降低 f；增加任意非负逐原子费用时，由单调性得弱劣。时间带来新观测、状态变化或不同合法动作时，不适用“相同后继条件律”的假设。29 个固定正例中包括原点平移、收费空转、免费空转、非均匀/稀有/零质量、子值区间、费用区间、相邻 F64 和 subnormal。

## 4. 数值与独立检查

输入 hex 位代表精确 dyadic 区间。原始有理费用（如 1/2000）先转换成包围它的两个 binary64 端点，转换原件保存在 CASES.json。参数 h、beta 在本组输入中必须精确可表示。

Native 使用普通 IEEE binary64 + gradual underflow，禁用 fast math 和乘加收缩，检查 DBL_MANT_DIG=53、FLT_EVAL_METHOD=0、FE_TONEAREST 和最小 subnormal。每个加、减、乘、除、平方和 sqrt 都向外扩一格；完整输出保留节点 ID、操作数 ID 和原始端点位。

Reader 不假定这些操作已经正确：对四则及平方用精确有理数核验，对 sqrt 直接检查端点平方。中心二阶矩另以
\[
s^2=\sum_{i<j}p_ip_j(v_i-v_j)^2
\]
计算，与 native 的中心化逐项算法独立。

最终值还直接核对闭式方程，而非只信中间节点。令
\(a=m+h\beta-f\)、\(z=\beta^2h(h+s^2)\)。下界 L 合法当且仅当
\(a-L\ge0\) 且 \((a-L)^2\ge z\)；上界 U 合法当且仅当
\(a-U\le0\) 或 \((a-U)^2\le z\)。
两次 endpoint 和最终费用界分别通过这个检验，所以 reader 不需构造任何平方根。

每个实际接受结果还要求
\[
\mathrm{width}(out)\le \max_i(U_i-L_i)+(f_U-f_L)+10^{-10}.
\]
这是逐个保存结果的接受条件，不是对所有合法输入自动达到该精度的性能保证。常数保持给 [min v,max v]，Popoviciu 界给 \(s^2\le(\max v-\min v)^2/4\)，用于收紧区间；最终直接平方检验独立覆盖这些收紧步骤的数值结果。

## 5. 图级误差和 HIA 接口

对有限 DAG，若当前 backup 的额外区间宽度不超过 ε，子节点最大宽度为 d，已记录费用转换宽度为 e，则单调与非扩张性给当前宽度不超过 d+e+ε。沿最长路径累加即可，不把无限时域收缩公式套到 \(\gamma=1\)。

HIA 端应实现相同的位级输入、整数计数、正分母约束、nextUp/nextDown 和独立保存结果接口。普通 RNE 的值一致性与向外区间包含关系是不同验收项。本轮 C 实际即使通过，也只支持指定本地编译器/平台和完整固定输入；全图训练梯度、真实生成质量、物理核识别和 HIA 性能仍需另外接线。

## 6. 有限运行和原件

固定源包含 44 个输入：29 正例与 15 准入拒绝，外加 8 个保存 trace 变异。变异以完整原始 trace 加精确单行 patch 保全，可重建完整 mutant 字节并校验 SHA。Reader 不执行 producer。阶段依次为 compile、native、reader，各自独立进程、完整日志和新输出目录；失败结果保留，不覆盖修正后结果。执行身份由源码 manifest、实际输入和进程记录绑定。
