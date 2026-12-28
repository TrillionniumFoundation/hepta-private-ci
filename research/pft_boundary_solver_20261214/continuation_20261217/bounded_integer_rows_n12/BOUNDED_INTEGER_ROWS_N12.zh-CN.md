# 一行或两行时，有界整数 Gram / RHS 的完整联合实现

## 已闭合的子问题

设整数 \(Q>0\)，feature 维度 \(m\ge0\)，目标维度 \(q\ge0\)。给定整数矩阵
\[
G\in\mathbb Z^{(m+1)\times(m+1)},\qquad
B\in\mathbb Z^{q\times(m+1)},
\]
以及逐坐标整数界 \(M_j\ge0,T_a\ge0\)。最后一个增广坐标为固定 bias。目标是判断是否存在 \(n\) 行整数 feature \(x_i\in\mathbb Z^m\) 与 target \(y_i\in\mathbb Z^q\)，满足
\[
|x_{ij}|\le M_j,\quad |y_{ia}|\le T_a,\quad
X=[x_i^\top,Q]_{i=1}^n,\quad X^\top X=G,\quad Y^\top X=B.
\]

本说明对 **\(n=1\) 或 \(n=2\)** 给出充要条件、直接构造和标准库实现。判定是联合 Gram/RHS 的判定，逐坐标界允许为零；不要求先给出 PSD 证书。通过时会构造整数行，并重新计算所有 \(G,B\) 条目，因此 PSD、秩与 RHS 相容性自动成立。

实现文件 bounded_integer_rows_n12.py 对其他正样本数返回 status="unsupported", feasible=None。它没有把更大 \(n\) 的问题判成不可行，也没有更改已冻结的 native Rust 入口。

## 1. 公共条件与一行情形

必要条件包括 \(G=G^\top\)、\(G_{bb}=nQ^2\)，以及
\[
s_j=G_{jb}/Q\in\mathbb Z,\qquad
u_a=B_{ab}/Q\in\mathbb Z.
\]
这里 \(s\) 和 \(u\) 分别是各 feature 与 target 的行和。

当 \(n=1\) 时，唯一可能的行是 \(x_1=s,y_1=u\)。因此只需完整核对
\[
G_{ff}=ss^\top,\qquad B_f=us^\top,\qquad
|s_j|\le M_j,\quad |u_a|\le T_a.
\]
这些条件显然必要；取所给唯一行即可证明充分性。所有 bias 条目由前面的整除和 bias 平方条件保证。

## 2. 两行情形的核心恒等式

令
\[
s=x_1+x_2,\quad d=x_1-x_2,\qquad
u=y_1+y_2,\quad v=y_1-y_2.
\]
直接展开可得
\[
A:=2G_{ff}-ss^\top=dd^\top,\qquad
R:=2B_f-us^\top=vd^\top.
\]
候选行必须为
\[
x_1=(s+d)/2,\quad x_2=(s-d)/2,\qquad
y_1=(u+v)/2,\quad y_2=(u-v)/2.
\]

这些式子必须使用同一对行顺序。交换两行时，\(d\) 与所有 action 的 \(v_a\) 同时变号；不能单独交换某个目标坐标而仍假设其 RHS 不变。

### 2.1 非零 \(A\)：固定一个正 anchor

若 \(A\ne0\) 来自 \(dd^\top\)，至少一个对角元为正。选首个正对角位置 \(j\)。交换两行后总能令 \(d_j>0\)，因此无损地规定
\[
d_j=\sqrt{A_{jj}}>0.
\]

以下检查完整决定 feature 是否可能：

1. 所有 \(A_{kk}\) 非负，且存在正对角元。
2. \(A_{jj}\) 是整数完全平方数。
3. 对每个 \(k\)，\(A_{kj}\) 被 \(d_j\) 整除，令 \(d_k=A_{kj}/d_j\)。
4. 逐项验证完整外积 \(A=dd^\top\)，不能只核对对角线或单个 anchor 列。
5. \(s_k+d_k\) 为偶数；这同时保证 \(s_k-d_k\) 为偶数。
6. 构造两行并逐坐标检查
   \[
   |(s_k+d_k)/2|\le M_k,\qquad |(s_k-d_k)/2|\le M_k.
   \]

若非零 \(A\) 的全部对角为零，即使有非零交叉项也必须拒绝；它不能是实向量的外积。零差分坐标不影响构造，选取任意正 anchor 即可。实现使用 math.isqrt 和整数整除，没有浮点特征值、近似平方根或容差。

目标检查逐 action 进行，但共用刚才确定的 \(d\)。令 \(r_a\) 为 \(R\) 的第 \(a\) 行，要求
\[
v_a=(r_a)_j/d_j\in\mathbb Z,\qquad r_a=v_a d^\top.
\]
随后要求 \(u_a+v_a\) 为偶数，并检查两行目标的幅度界：
\[
|(u_a+v_a)/2|\le T_a,\qquad |(u_a-v_a)/2|\le T_a.
\]
只检查 anchor 比值不够；必须验证 \(r_a\) 的全部坐标都与同一个 \(v_a\) 相容。每一个 action 都通过后，所有目标一起组成 \(y_1,y_2\)。

**必要性。** 任意可行行都满足两个核心恒等式。一次全局行交换可使 anchor 为正；其余 \(d_k\) 与全部 \(v_a\) 随即由比值唯一决定。整数性、奇偶与幅度条件来自真实行。

**充分性。** 通过上述检查的候选全是满足界的整数。利用
\[
x_1x_1^\top+x_2x_2^\top=(ss^\top+dd^\top)/2=G_{ff},
\]
\[
y_1x_1^\top+y_2x_2^\top=(us^\top+vd^\top)/2=B_f
\]
即可还原全部非 bias 条目，行和及 \(G_{bb}=2Q^2\) 还原其余条目。因此没有遗漏另一种符号分支，也不需要搜索隐藏的行排列。

### 2.2 零 \(A\)：相同 feature、可自由分配的目标

若 \(A=0\)，则 \(dd^\top=0\) 强制 \(d=0\)。两行 feature 必须相同：
\[
x_1=x_2=s/2.
\]
完整条件为 \(s\) 逐坐标为偶数、\(|s_j/2|\le M_j\)，以及
\[
R=2B_f-us^\top=0.
\]
此时 \(B\) 只约束每个目标的总和 \(u_a\)，不约束其两行差。由于没有给定 \(Y^\top Y\)，不同 action 的分配彼此独立。

存在整数 \(y_{1a},y_{2a}\in[-T_a,T_a]\) 且和为 \(u_a\) 的充要条件是
\[
|u_a|\le2T_a.
\]
必要性来自三角不等式。充分性可直接选
\[
y_{1a}=\lfloor u_a/2\rfloor,\qquad
y_{2a}=\lceil u_a/2\rceil.
\]
该构造对负奇数也成立，例如 \(u_a=-3\) 时得到 \((-2,-1)\)。实现以整数向下整除产生第一项，再用 \(u_a-y_{1a}\) 产生第二项。

空 feature 向量 \(m=0\) 属于此分支；没有目标 \(q=0\) 时目标检查为空。这些边界均有实际测试。

## 3. 完整性、复杂度与实现边界

上述必要性与充分性证明覆盖所有 \(m,q\) 和有限逐坐标非负整数界。非零 \(A\) 时，行对由统计量决定到一次共同交换；零 \(A\) 时，目标可能有多个整数分配，算法选择最平衡的一组。

构造只做一次整数平方根以及 \(O(m^2+qm)\) 次整数算术、整除和比较；该计数没有把大整数位复杂度当成常数。它不枚举整个 feature/target 取值盒。标准库实现最后用构造的行独立重算每个 Gram/RHS 条目，防止局部检查遗漏联合相容性。

对不支持的 \(n>2\)，结果为 unsupported，feasible 为 null/None。错误形状、浮点或布尔类型、非正 \(Q\)、负幅度界等属于非法输入，抛出明确异常。对支持的样本数，数值不相容返回 infeasible；通过则返回完整整数行。所有输出均明确 sample_ids_authenticated=false、source_authenticated=false。

调用示例：

~~~python
from bounded_integer_rows_n12 import construct_bounded_integer_rows

answer = construct_bounded_integer_rows(
    gram=[[2, 0], [0, 8]],
    rhs=[[2, 0]],
    sample_count=2,
    bias_word=2,
    feature_bounds=[1],
    target_bounds=[1],
)
assert answer["feasible"] is True
# witness: features [1],[-1], targets [1],[-1], constant bias 2
~~~

若把 RHS 改成 [[1,0]]，feature 仍只能为 \(1,-1\)，目标要求总和为零、差为一；只能得到半整数，构造器会拒绝。这正是只检查 PSD 或实数行可实现性遗漏的联合整数条件。

## 4. 真实执行结果

标准库 Python 3.12.16 实际执行 **16/16 个 unittest，零失败、零错误**。最终固定回执的运行耗时约 0.506 秒；这是这些小规模检查的执行时间，不是模型训练或原生端到端性能结果。

### 一维完整候选空间

取 \(M=T=2,Q=2\)。对固定 \(n\)，所有可能的有界一维统计量均落在整数盒
\[
0\le G_{ff}\le4n,\quad
-4n\le G_{fb},B_f,B_b\le4n,\quad G_{bb}=4n.
\]
测试逐一遍历这个盒中的每个整数候选，包括不满足 bias 整除的候选，没有先用 PSD 或其他结论筛除。独立 oracle 直接枚举所有允许的真实整数行，重算矩，并收集可实现的统计量集合。

| 情形 | 显式有序行或行对 | 穷举候选矩 | 可实现矩 | 不可实现矩 | 与 oracle 不一致 |
|---|---:|---:|---:|---:|---:|
| \(n=1,m=q=1\) | 25 | 3,645 | 25 | 3,620 | 0 |
| \(n=2,m=q=1\) | 625 | 44,217 | 295 | 43,922 | 0 |

每一个被接受的候选还会由测试文件自己的矩计算函数核对返回行、逐坐标幅度、整数类型和全部 \(G,B\) 条目。295 的数量也有简单交叉核对：两个不同 feature 的无序选择有 10 种，各有 25 种目标配对，产生 250 个矩；相同 feature 有 5 种，各有 9 种目标和，产生另外 45 个矩。

### 多维及退化分支

另行验证了 \(m=2,q=1,M=T=1,Q=3\) 下全部 729 组显式有序行对；这是全部显式行的正例测试，不冒称二维完整候选矩空间穷举。

定向反例和边界包括：

- 逐坐标平方看似允许但完整 \(A=dd^\top\) 不成立。
- 全零对角却有非零交叉项，以及负对角、非完全平方、非整数差分。
- 第一 feature 差为零，必须选后续正 anchor。
- 同一个差分方向无法解释所有目标 RHS 坐标。
- 目标差非整数、目标奇偶失败和目标界失败。
- 多 action 必须随 feature 做同一次全局交换。
- 相同 feature、负奇数目标和、最平衡整数分配。
- 逐坐标零界、纯 bias、无 target。
- 使用 \(Q=2^{256}\)、feature 界 \(2^{128}\)、target 界 \(2^{80}\) 的大整数例，未使用浮点平方根。
- \(n>2\) 返回 unsupported，而不是 false/infeasible。

完整测试输出、枚举 oracle 的 SHA256、实际源码 SHA256 与 Git blob SHA1 均保存在 BOUNDED_INTEGER_ROWS_TEST_RECEIPT.json。

## 5. 更大样本数和来源认证仍需分别处理

此构造只判定“存在一组满足声明矩与界的数值行”。统计量不会认证这些行属于声明的 sample ID、由声明的 encoder 产生、已经被某个物理节点训练过，或者对真实任务有效。即使唯一到共同排列，也没有恢复来源身份。

\(n>2\) 的有界问题仍严格强于无界实数可实现性。一个解析例子是：取 \(n=4\)、三个 feature、共同界 \(M>0\)、\(B=0\)，令
\[
G_{ff}=M^2
\begin{pmatrix}4&-2&-2\\-2&4&-2\\-2&-2&4\end{pmatrix},
\qquad G_{fb}=0,\qquad G_{bb}=4Q^2.
\]
该 \(G\) 为 PSD，秩为 3，不超过样本数 4；feature 块甚至是弱对角占优的。可是每个 feature 的平方和均达到 \(4M^2\)，在逐行幅度界下强制每一项都为 \(\pm M\)。feature 零空间向量 \((1,1,1)\) 又强制每一行的三个 feature 之和为零，三个 \(\pm M\) 不可能相加为零。因此连有界实数行也不存在。这个例子说明有界性是独立义务，不是当前已明确限定 scope 的 PSD 验证错误。

该额外例子不改变本实现的支持范围；n=4 仍返回 unsupported。本轮没有修改旧冻结审阅、旧 native Rust 或已提交实验记录，没有把有限样本代数闭合写成普遍去中心化训练收益。

## 6. 交付与复核

文件包括本证明、bounded_integer_rows_n12.py、test_bounded_integer_rows_n12.py 和 BOUNDED_INTEGER_ROWS_TEST_RECEIPT.json。源码只依赖 Python 标准库。可在同一目录运行：

~~~sh
python -m unittest -v test_bounded_integer_rows_n12
~~~

协作中的独立数学复核确认了两项核心恒等式、全局符号约定、负数 balanced split、零方差分支、正 anchor 缺失拒绝及空维/零界边界。源码与真实测试回执可独立复查；这不是对未运行的 native 集成作验收声明。
