# 因子重参数化下的有效编辑预算与原生事务接口

本推导针对 Hepta 的低秩权重编辑，不新增模型调用或实验。它补足已经观察到的接口差别：原生存储事务可以严格核对 A 的参数字和范数，而 Pocket4 的科学预算以实际父层的有效权重为中心。两者不能使用同一个未经说明的 `delta_norm` 字段。

## 1. 定义实际父中心

设部署层的基础矩阵为 \(W_0\in\mathbb R^{m\times n}\)，候选采用 \(W=W_0+BA\)，其中 \(B\in\mathbb R^{m\times r}\)、\(A\in\mathbb R^{r\times n}\)。另从已保存的实际父 checkpoint 读取完整有效矩阵 \(P\)。定义

\[
C=P-W_0,\qquad E=BA-C.
\]

科学预算是 \(\|E\|_F\le\rho\)。它既不是 \(\|A-A_{\rm before}\|_F\)，也不是默认以零适配器为中心的 \(\|BA\|_F\)。只有明确核实 \(P=W_0+B A_{\rm before}\)，且本次 B 固定，才可把它化为 \(\|B\Delta A\|_F\)。

Pocket4 的实际父权重预算与 rank4 候选诊断已分别保存于 [预算报告](rank4_norm_bound_v75/RESULT_REPORT_ZH.md) 和 [原参数字差异](rank4_candidate_v75/CANDIDATE_STORAGE_DIFFERENCE_REVIEW.json)。这里不把这些保存结果解释为生产加载器已经接受 rank4。

## 2. 不构造大稠密候选也能核对理想有效范数

固定 B 与实际父中心 C，记

\[
G=B^\top B,\quad H=B^\top C,\quad c=\|C\|_F^2.
\]

则

\[
q(A)=\|BA-C\|_F^2
=\operatorname{tr}(A^\top G A)-2\langle A,H\rangle_F+c.
\tag{1}
\]

证明只需展开平方，使用 \(\langle BA,C\rangle_F=\langle A,B^\top C\rangle_F\)。式 (1) 是精确实数恒等式；将它用普通浮点运算求值，不自动获得保守的接受判据。原生验证器可以对存储浮点字的精确二进制有理数执行整数累积，或者对同一个完整表达式给出向外舍入区间。只有上界不超过 \(\rho^2\) 才能接受，下界超过才可拒绝；跨界则返回未决。

一次性准备 G、H、c 必须绑定 B、W0、P 的实际原字。只收到调用方提供的三个矩阵及其自报 SHA，不能证明它们确实由指定父权重导出。准备成本、依赖来源与后验检查应单独记录。B 改变时必须重新准备 G、H；不能沿用旧系数。若系数以舍入后的浮点数保存，区间必须同时覆盖 G、H、c 的准备误差和式 (1) 的求值误差；不能只包围最后一步运算。精确整数途径所需的容量与缩放见 [整数位宽推导](Effective_Parent_Norm_Integer_Width_ZH.md)。

若 B 满列秩，则 G 正定。对无其他限制的 A，完成平方得

\[
q(A)=\|G^{1/2}(A-G^{-1}H)\|_F^2
+c-\operatorname{tr}(H^\top G^{-1}H).
\tag{2}
\]

最后一项为 \(\|(I-BB^\dagger)C\|_F^2\)，是父中心落在 B 的列空间之外的不可消除分量。若它已经超过预算，则对该固定 B 修改再多 A 元素也不能通过。B 不满秩时用 Moore–Penrose 逆并保留零空间；此时 \(\operatorname{range}(H)\subseteq\operatorname{range}(B^\top)=\operatorname{range}(G)\)，所以方程 \(GA=H\) 有解，最小解族为 \(A=G^\dagger H+Z\)，其中 \(GZ=0\)。不能把 G 的奇异性当成正定优化问题。

## 3. 为什么原始因子范数不能替代有效预算

任取可逆 \(R\in\mathbb R^{r\times r}\)，令

\[
\widetilde B=BR,\qquad \widetilde A=R^{-1}A.
\]

有 \(\widetilde B\widetilde A=BA\)，所以有效矩阵、式 (1) 和固定输入下的理想响应全部不变。存储空间中的 \(\|\widetilde A\|_F\)、\(\|\widetilde B\|_F\) 及各自改变量一般会改变。例如取 \(R=tI\)，A 的存储范数变成原来的 \(1/|t|\)，B 的存储范数变为 \(|t|\) 倍。

这是参数表述的等价变换，不是绕过预算的方法。一个科学上定义为有效矩阵距离的预算应对这种变换不变；原生单独限制 A、B 的存储改变量仍然有用，但它限制的是不同对象，必须以独立字段保留。普通 F32 对该变换的舍入、溢出、乘法顺序也可能改变真实前向，因此理想等价不能替代机器验证。

固定 B 时也可给出保守桥梁：

\[
\sigma_{\min}(B)\|\Delta A\|_F
\le\|B\Delta A\|_F
\le\|B\|_2\|\Delta A\|_F.
\]

这里 \(\sigma_{\min}(B)=\inf_{\|x\|_2=1}\|Bx\|_2\) 指定义域上的最小增益；当 B 不满列秩时它为零，不能取非零奇异值中最小者来冒充该下界。只有在实际父中心相同且 B 固定的前提下，这两界才能用于解释存储 A 预算。对一般 C，则需连同原残差 \(BA_{\rm before}-C\) 一起处理，不能丢掉偏置项。

## 4. 从有效预算到行为保护仍有一层

对固定特征 \(h\)，响应变化满足

\[
\|Eh\|_2\le\|E\|_F\|h\|_2.
\]

这只保护当前特征。如果编辑改变隐藏表示，须改用

\[
(P+E)(h+\delta h)-Ph=Eh+P\delta h+E\delta h.
\]

因此，状态编码、Belief 或 First-Passage/Reset 的变化不能只拿旧 h 的读出预算验收。动作比较还需减去机器误差、处理合法动作与平局规则；整体收益则继续使用实际可达占用和 NDU 风险目标。[动作条件](Action_Margins_Under_Actual_Weight_Budgets_ZH.md) 与 [连续状态推导](Continuous_State_Reachability_And_Edit_Value_ZH.md) 已给出这两层的条件。

## 5. 对 3072 项事务的具体要求

新事务应分别输出 `storage_factor_delta_squared`、`effective_parent_delta_squared` 和 `behavior_quality`，并为未计算的后两者返回明确的未评价状态。完整 before/after 文件摘要与 inverse 证明存储往返；它们不代替式 (1) 的源绑定，也不代替行为质量。

若后继以 HIA 实现式 (1)，其输入应是固定源绑定的系数与参数原字，返回的是实际 owner 测量中的数值和接受状态。调用方声称“已经 HIA 检查”或只提供一串摘要，不构成该 owner 的结果。新接口还需绑定精度、整数容量或区间舍入方式、总运算预算，以及恢复原字的同一事务边界。当前本文只完成推导和接口约束，未执行新的 HIA 核或赋予新候选质量资格。
