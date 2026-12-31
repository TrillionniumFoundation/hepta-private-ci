# 固定网格的线性时间漂移首达与更新

状态：源码与数学合同，尚未执行科学计算或资格。T=2、r=1/4 固定；N 仅允许 32、64、128、256。本文不修改任何既有 renewal 模块。

## 1. 对象与入口

漂移为 \(\mu(t)=a+b\,t/T\)，输入盒为

\[
x\in[1/4,1],\quad \sigma\in[1/2,1],\quad
a,b\in[-1/4,1/4].
\]

operator.py 提供

\[
\mathrm{evaluate}(x,\sigma,a,b,N,\ \mathrm{counters}=\mathrm{None}).
\]

四个参数必须是原始 0-D、strided、CPU、torch.float64 Tensor。保留调用者传入的图，包括非叶张量；不复制出新的参数，不强制开启或关闭 requires_grad。detach/item 仅用于输入检查，传播计算使用原张量。N 须为 Python int，拒绝 bool；拒绝错误 shape、layout、dtype、device、非有限值与出盒值。固定 T、r、N 不求导。没有 clamp、裁剪负密度、概率归一化或重新缩放。

reference.py 为独立 NumPy/SciPy 实现，不导入 Torch 或 operator.py，不用有限差分或自动微分。它只接受 Python float 或 numpy.float64 的四个参数，拒绝 bool、int、其他标量 dtype 和 Tensor；N 合同相同。

两个模块都提供 new_counters()。跨调用累积或需要保存拒绝/异常费用时，调用者传入该字典。文件名 operator.py 与标准库重名，加载时应按文件路径赋独立模块名。

设 \(m=N+1\)。共同输出：

| 字段 | 定义 |
| --- | --- |
| t | 0 到 T 的 m 个固定格点 |
| G、K、F、A | m×m 矩阵；F 的行是到达时刻、列是活动释放时刻 |
| J | m 个格点的更新流率 |
| M | \(h\sum_{i=0}^{N-1}J_i\) |
| F1 | \(h\sum_{i=0}^{N-1}F_{i0}\)，单次首达 CDF 的左矩形近似 |
| JT | \(J_N\)，最后格点流率 |
| N、T、r、h、reset_steps | 固定几何元数据 |
| parameter_order | x、sigma、a、b |
| counts | 本次完成时的累计入口计数快照 |

参考另外返回 dG、dK、dF、dA，形状 4×m×m；dJ 为 4×m；dM、dF1、dJT 为长度 4，参数轴顺序严格如上。

## 2. 消去一项漂移：连续恒等式

对 \(s<t\)，令 \(u=t-s\)、\(m(s,t)=\int_s^t\mu(v)\,dv\)，并记

\[
p_0(s,t)=\frac{\phi((x+m(s,t))/(\sigma\sqrt u))}
{\sigma\sqrt u},\qquad
p(v,t)=\frac{\phi(m(v,t)/(\sigma\sqrt{t-v}))}
{\sigma\sqrt{t-v}}.
\]

在本稿光滑有界漂移、固定吸收边界与非退化扩散合同下，自由转移密度由 killed 密度加首次命中后的转移密度分解。killed 密度的零边界迹为零，故有 Fortet 边界密度恒等式

\[
p_0(s,t)=\int_s^t p(v,t)f(s,v)\,dv.
\tag{1}
\]

[非自治理论稿](../../../research/hcsn_free_boundary_flow_20261230/NONAUTONOMOUS_RENEWAL.zh.md)
的二类式含源项 \(((x+m)/u-2\mu(t))p_0\) 和积分核
\((2\mu(t)-m(v,t)/(t-v))p(v,t)\)。
利用 (1)，给源项加 \(\mu(t)p_0\)，同时给积分项减
\(\mu(t)\int p f\)，总式保持不变。因此

\[
f(s,t)=g(s,t)+\int_s^t\ell(v,t)f(s,v)\,dv,
\]

\[
g=\left[\frac{x+m(s,t)}{t-s}-\mu(t)\right]p_0(s,t),
\qquad
\ell=\left[\mu(t)-\frac{m(v,t)}{t-v}\right]p(v,t).
\tag{2}
\]

仿射漂移给出

\[
m(s,t)=u\left(a+b\frac{t+s}{2T}\right),\qquad
g=\left(\frac xu-\frac{bu}{2T}\right)
\frac{\phi(y)}{\sigma\sqrt u},
\]

\[
\ell(v,t)=\frac{b\sqrt{t-v}}{2T\sigma}\phi(z),\quad
y=\frac{x+m(s,t)}{\sigma\sqrt u},\quad
z=\left(a+b\frac{t+v}{2T}\right)\frac{\sqrt{t-v}}{\sigma}.
\tag{3}
\]

b=0 时连续核为零，g 退化为精确逆高斯首达密度。这个事实只适用于首达格点密度；后续更新 J 与积分 M、F1 仍有离散误差。b=0 时 K 对 b 的导数一般不为零，两实现均保留该切向，不使用“b 等于零就跳过核”的分支。

## 3. 固定三角系统

格点 \(t_i=ih\)、\(h=T/N\)、\(i=0,\ldots,N\)。定义

\[
F_{ij}\approx f(t_j,t_i),\qquad
G_{ij}=g(t_j,t_i)\quad(i>j),
\]

对角及上三角置零。这些零仅来自固定时间顺序，不是参数裁剪。

第 k 个积分 cell 为 \([t_k,t_{k+1}]\)，取 \(f(s,v)\) 的左值 \(F_{kj}\)；只把规则 Gaussian 因子放到 \(v_{k+1/2}=t_k+h/2\)。平方根权重在实数算术中精确积分：

\[
w_{ik}=\frac23\{(t_i-t_k)^{3/2}-(t_i-t_{k+1})^{3/2}\},
\]

\[
K_{ik}=
\frac{b\,w_{ik}}{2T\sigma}
\phi\!\left[
\left(a+b\frac{t_i+v_{k+1/2}}{2T}\right)
\frac{\sqrt{t_i-v_{k+1/2}}}{\sigma}
\right],\quad k<i.
\tag{4}
\]

K 严格下三角，所有起点一次求解

\[
(I-K)F=G.
\tag{5}
\]

Torch 用无近邻幂相消的等价权重：设 \(d=t_i-t_k\)，则

\[
w=\frac23 h\,
\frac{d+\sqrt{d(d-h)}+(d-h)}
{\sqrt d+\sqrt{d-h}}.
\]

参考直接用幂差独立求值。两者表示同一实数格式，F64 运算顺序与舍入并不相同，未给区间包含证书。当前 dyadic 格点使 \(d-h\ge0\) 不需 clamp。

不应期恰好对应 \(R=N/8\) 个格点。更新积分采用左矩形：

\[
A_{ik}=
\begin{cases}hF_{i,k+R},&k+R\le N,\\0,&k+R>N,\end{cases}
\qquad (I-A)J=F_{\cdot0}.
\tag{6}
\]

由于 F 的因果零，只有 \(i>k+R\) 的 A 元素可非零；即
A[:, :m−R]=h F[:, R:]，其余列为零。所有格点（含最后时刻 T）求出 J 后，M 和 F1 都明确排除右端点做左矩形积分，不混用梯形或右矩形。

## 4. 独立解析偏导参考

参数轴为 \((x,\sigma,a,b)\)。对 G 的有效元素，记

\[
u=t_i-t_j,\quad q=(t_i+t_j)/(2T),\quad
H=x/u-bu/(2T),\quad
y=(x/u+a+bq)\sqrt u/\sigma,\quad
p=\phi(y)/(\sigma\sqrt u),\quad G=Hp.
\]

参考显式构造

\[
G_x=p\left(\frac1u-\frac{Hy}{\sigma\sqrt u}\right),\qquad
G_\sigma=G(y^2-1)/\sigma,
\]
\[
G_a=-Gy\sqrt u/\sigma,\qquad
G_b=p\left[-\frac{u}{2T}-\frac{Hyq\sqrt u}{\sigma}\right].
\tag{7}
\]

对 K，取 \(u_m=t_i-v_{k+1/2}\)、
\(q_m=(t_i+v_{k+1/2})/(2T)\)、
\(z=(a+bq_m)\sqrt{u_m}/\sigma\)、
\(B=w_{ik}\phi(z)/(2T\sigma)\)，故 K=bB。则

\[
K_x=0,\quad K_\sigma=K(z^2-1)/\sigma,\quad
K_a=-Kz\sqrt{u_m}/\sigma,
\]
\[
K_b=B(1-bzq_m\sqrt{u_m}/\sigma).
\tag{8}
\]

没有除以 b 或 H，故 b=0、源项恰为零的边缘仍保留导数。之后独立解

\[
dF=(I-K)^{-1}(dG+dK\,F),\quad
dA_{ik}=h\,dF_{i,k+R},
\]
\[
dJ=(I-A)^{-1}(dF_{\cdot0}+dA\,J).
\tag{9}
\]

四个 dF 右端拼成一次多右端求解，四个 dJ 右端同样拼接。不能遗漏 dA J，它是完整更新切向。

比较对象是固定离散实数图的 F64 求值及一阶导数数值实现，不是连续密度闭式梯度，也不是机器舍入映射的实数导数。盒边界处给出光滑公式的环境导数；可采用方向仍须满足盒约束，不靠裁剪扩展合同。

## 5. 实数稳定性与一阶一致性范围

由 \(\phi\le1/\sqrt{2\pi}\) 和权重正性，

\[
\|K\|_\infty\le
\frac{|b|\sqrt T}{3\sigma\sqrt{2\pi}}
\le\frac1{6\sqrt\pi}<\frac1{10}.
\tag{10}
\]

这是理想实数的绝对行和范数；负 b 时 K 可以带负号。因此每个起点列的解稳定，逆的行和范数小于 10/9。固定正 x、sigma 使 G 的最大元素有统一界，F 最大元素也有与 N 无关的界；这不是说 F 完整行和与 N 无关。

A 至少向后跳 R+1 格，T/r=8 给出 A^8=0，

\[
(I-A)^{-1}=\sum_{\ell=0}^{7}A^\ell.
\tag{11}
\]

且 \(\|A\|_\infty\le T\max|F_{ij}|\)，得到与 h 无关但可能保守的逆界。这些结论不覆盖浮点舍入，也未证明离散 F/J 必非负或 F1 必在 [0,1]；资格应保留实际值，不修正失败值。

一致性分析固定 T、r，要求 r/h 为整数，x、sigma 有正下界，连续 f、J 及所讨论参数切向在相应闭三角域/时间区间具有统一有界的一阶时间导数。当前仿射输入的光滑源项在对角平坦；核为 sqrt(t−v) 乘光滑因子，其一次到达时间导数仅含可积的反平方根奇异，配合 Volterra 逆可检查这些一阶正则性。参数方向同理，但不包括可学习 r/T/N。

在这些条件下，每个 cell 冻结 f 左值的误差为 O(h)，规则 Gaussian 因子中点替换也由有界一阶导数控制为 O(h)。后者在 v→t 无隐藏奇异，因为它等于

\[
(2\pi)^{-1/2}
\exp[-(a+b(t+v)/(2T))^2(t-v)/(2\sigma^2)].
\]

精确积分 sqrt 权重后，首达残差统一为 O(h)，由 (10) 得 F 格点误差 O(h)。更新左矩形残差、F 误差和 (11) 再给 J 误差 O(h)；M/F1 的左积分也只是一阶。若要对参数切向作同样结论，必须控制参数化残差的一阶时间正则性并保留 (9) 的完整项，不能对前向误差上界直接求导。

本格式按一阶一致性讨论，不因规则因子取中点或权重精确就称二阶。数学上可考察同一格式在 r/h 为整数网格族的细化；公共入口仅四档 N，尚未运行，更未证明这四档通过任何误差门。本文没有计算统一误差常数或给出连续梯度的浮点包含界。

## 6. 入口计数与异常

入口调用前加 attempts，成功返回后加 completed；异常不补成功数。传入 new_counters() 字典可保留中途异常和拒绝费用。成功调用应有：

| 入口 | operator | reference |
| --- | ---: | ---: |
| evaluate | 1 | 1 |
| gk_build | 1 | 1 |
| reset_build | 1 | 1 |
| torch_exp | 2 | — |
| torch_solve_triangular | 2 | — |
| numpy_exp | — | 2 |
| numpy_matmul | — | 8 |
| scipy_solve_triangular | — | 4 |

合法输入才进入 gk_build；拒绝的数学输入只加 evaluate_attempts。计数覆盖这些 Python 前向入口，不逐一统计分配、索引、sqrt、逐元素乘加、BLAS 内部 kernel 或 Torch 反向内部操作。资格应在实际 autograd 入口另计次数，并记录墙钟、CPU、内存等费用。当前文件没有训练、checkpoint 修改或执行入口。

## 7. 尚待独立资格

三件文件当前只有源码与静态证明。案例、拒绝控制、容差和协议由独立资格文件冻结，源和实际环境另行绑定。必须区分：

- F/J 与参考的离散一致性；
- 三读出 BP 与独立四坐标解析偏导；
- b=0 的精确首达格点，及仍有积分误差的 M/F1/J；
- 连续对象的细化诊断；
- 普通 F64 数值误差与严格区间包含。

这里只提供外给仿射时间漂移、固定 reset 的可执行候选，未实现一般时间输入、人口固定点、有限随机 cell 相关性、学习不应期或全网训练。
