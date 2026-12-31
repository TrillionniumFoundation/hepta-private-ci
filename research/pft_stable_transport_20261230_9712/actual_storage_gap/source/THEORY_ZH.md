# 固定族点与 F32 存储更新之间的精确范数差

## 1. 本补充解决的对象差异

scalar_global 对给定精确系数的一维连续族给出目标值界。实际候选先选用一个 F64 u，再经历 F64 运算与 F32 存储舍入。这两个更新不必相等，实际 F32 更新能量也可能低于连续族的全局下界。

本模块不构造候选，不调用 decoder，不打开模型文件。它接收已存在的数组，独立计算理想更新、实际存储更新及两者之差的平方范数，保持输入不变。真实候选需另行冻结输入身份并执行只读审计；本批作者控制仅用合成数组。

核心只审计 base_w1/base_w3。把两块范数解释为完整参数更新范数，须独立证明其余参数字段不变；绑定层将检查完整十字段并逐位比较其余八字段，不能凭模块的 total 字段略过这一前提。

## 2. 输入与理想族

a0、a1、v、w、C、D 为存储 F64 数组；u 为有限正 F64 且不大于 1。old_w1/new_w1 为 d×d 的存储 F32，old_w3/new_w3 为长度 d 的存储 F32，rows 为长度 m 的递增唯一 int64 索引。a 向量长度 d，w 长度 m，C/D 形状 n×m。

固定阈值为 6，按这些存储 F64 值的精确有理数意义定义

\[
\kappa_j(u)=\max\{0,6-C_{\ell j}-uD_{\ell j}:\ell=1,\dots,n\},
\quad X(u)=(a_0+ua_1)w^\top+v\kappa(u)^\top,\quad h(u)=(1/u-1)w.
\]

将 X 的第 j 列转置嵌入 base_w1 的 rows[j] 行，将 h_j 嵌入 base_w3 的 rows[j] 元素。其余理想更新为零。这里 u 是实际存储 F64 u，并非尚未舍入的求解器有理数候选。

expected_proxy_sq 应来自该存储 u 的重新精确评价。若它与本模块独立求得的理想能量不完全一致，直接失败。不能传未舍入候选的最优值或显示小数。

## 3. 精确浮点位解码与范围

原/新数组按位模式解码，不用浮点减法形成更新。任意有限 F32 都是整数乘以 \(2^{-149}\)：指数域 e=0 时整数为带符号的 fraction 域；1≤e≤254 时为

\[
\pm(2^{23}+f)2^{e-1}.
\]

指数域 255 拒绝。F64 按正常数/次正规数规则解码为 \(N/2^E\)，约去二次幂；指数域 2047 拒绝。正负零在范数中都为实数零，位身份仍可不同。

已资格核心使用 native uint view；适用宿主明确限定 little-endian。绑定层在调用前硬检查 sys.byteorder 为 little 和 Python binary64 格式，再要求小端 F64/F32/int64 数组。核心不被事后改成另一套位解码实现。

完整 d×d body 和 d 项 head 的原/新值均被读取。未选行有实际非零改变时，同样计入实际和偏差范数，另报 unselected_update_sq；只改变 signed zero 时，该数值可以为零而 bitwise_unchanged 为 false。

## 4. Body 的共同二次幂分母

把 F64 向量归一为共同二次幂分母，例如 \(a_0=A_0/2^{E_0},a_1=A_1/2^{E_1},u=N_u/2^{E_u}\)。取 \(E_a=\max(E_0,E_1+E_u)\)，得到

\[
a=a_0+ua_1=A/2^{E_a},\qquad
A_i=A_{0i}2^{E_a-E_0}+N_uA_{1i}2^{E_a-E_1-E_u}.
\]

C、D、kappa 同样精确处理，各条线的整数值与零比较。得到 \(v=V/2^{E_v},w=W/2^{E_w},\kappa=K/2^{E_k}\)，可统一约去向量全部元素共享的二次幂；全零向量归一到指数零。

取 \(E=\max(E_a+E_w,E_v+E_k,149)\)。选定行的理想更新在 \(2^{-E}\) 单位下为整数

\[
T_{ij}=A_iW_j2^{E-E_a-E_w}+V_iK_j2^{E-E_v-E_k}.
\]

若实际新减旧的 F32 差为 \(Z_{ij}2^{-149}\)，误差整数为
\(R_{ij}=Z_{ij}2^{E-149}-T_{ij}\)。于是三种 body 平方范数为

\[
s_b=\frac{\sum Z^2}{2^{298}},\qquad
i_b=\frac{\sum T^2}{2^{2E}},\qquad
g_b=\frac{\sum R^2}{2^{2E}}.
\]

未选行令 T=0。遍历只保留整数累加器，最后才把少量总和转为 Fraction，避免逐个矩阵元素建立 Fraction。结果包含所有中间舍入造成的净偏差，无须重演候选构造。

## 5. Head 倒数一般不再是 dyadic

u=3/4 时 \(1/u-1=1/3\)。因此 head 的精确误差可能有奇数分母，不能强制使用纯二次幂分母。

令 \(H=\max(E_w,149)\)，共同分母 \(Q=N_u2^H\)。理想 head 更新的整数分子为

\[
T_j=W_j(2^{E_u}-N_u)2^{H-E_w},
\]

实际差 Z 的分子为 \(ZN_u2^{H-149}\)。对差分子平方求和再除以 Q²，即得精确 head 偏差范数；这里同样不需要逐坐标 Fraction。

手算控制：w=1，原 head 为 0，u=3/4，新 head 为 F32 \(11184811/2^{25}\)。误差为 \(1/(3\,2^{25})\)，平方误差为 \(1/(9\,2^{50})\)，理想能量为 1/9。

## 6. 反三角不等式与能量距离界

将两个参数块展平成同一欧氏向量，实际更新记 Svec、理想更新记 Ivec、误差记 Evec=Svec−Ivec；令

\[
s=\|Svec\|^2,\quad i=\|Ivec\|^2,\quad g=\|Evec\|^2.
\]

两个块对应不同坐标，平方范数可直接相加。三角不等式给出

\[
|\sqrt{s}-\sqrt{i}|\le\sqrt{g}.
\]

展开 \(s-i=2\langle Ivec,Evec\rangle+g\) 并用 Cauchy–Schwarz，得到

\[
|s-i|\le2\sqrt{i}\sqrt{g}+g.
\]

另由平方范数差因式化得到

\[
|s-i|=|\langle Evec,Svec+Ivec\rangle|
\le\sqrt{g}(\sqrt{s}+\sqrt{i}).
\]

实现取两个向上有理数界中较小者，并精确检查
\((s+i-g)^2\le4si\)。该检查来自
\(s+i-g=2\langle Svec,Ivec\rangle\)，同时核对三者的几何一致性。

对非负有理数 \(q=N/D\)，固定 P=96，计算

\[
k=\operatorname{isqrt}\!\left(\left\lfloor N2^{2P}/D\right\rfloor\right).
\]

有 \(k/2^P\le\sqrt q<(k+1)/2^P\)；若整数比较 \(k^2D=N2^{2P}\) 成立，上下端点相同。没有浮点 sqrt 舍入假设。固定宽度 \(2^{-96}\) 对极小数可能相对较宽，不承诺统一相对误差。

还得到实际能量区间

\[
\max(0,\sqrt{i}_{\rm lower}-\sqrt{g}_{\rm upper})^2
\le s\le(\sqrt{i}_{\rm upper}+\sqrt{g}_{\rm upper})^2.
\]

## 7. 实际能量低于 proxy 下界为何不矛盾

即使连续族全局最小值满足 \(F_*\ge L\)，实际存储向量也未必属于该连续族。只有选定理想点的 \(i=F(u_{\rm F64})\ge L\)，s 与 i 之间由本模块量化的 g 联系。

最小反例：理想 body 常量更新为 \(2^{-25}\)，w=1、a1=v=0，原 body 是 F32 1。u=1 时 head 更新为零，故连续族全局最小能量为 \(2^{-50}\)。把小更新加到原参数后存成 F32 仍为 1，实际更新和能量均为零，低于 proxy 下界；偏差平方范数恰为 \(2^{-50}\)。

若另有非负全局下界 L，可对这个已审计点推得
\(s\ge\max(0,\sqrt L-\sqrt g)^2\)。
但 g 仅对应这一个点，不能推广为所有 u 或所有存储候选的统一误差界。因此本审计不声称 F32 族全局最优，更不声称所有模型权重的全局最优。

## 8. API、限制和计数

~~~python
from storage_gap import audit_storage_gap

trace = {}
result = audit_storage_gap(
    a0, a1, v, w, C, D, stored_u,
    old_w1, new_w1, old_w3, new_w3, rows,
    expected_proxy_sq=proxy_at_stored_u, trace=trace,
)
~~~

范围为 1≤m≤d≤768、0≤n≤43、0<u≤1，且 w 精确平方范数为正。整数表示和结果 Fraction 分子/分母上限固定为 16384 位；超限失败，不自动扩大。最大实际位数记录在 work。核心基于 little-endian native uint view，第 3 节的宿主条件必须保留。

trace 须为空普通 dict。进入即初始化共享 work，异常时保留尝试/完成计数、标记 failed 并重新抛出。计数涵盖位解码、向量约分、约束线、body/head 坐标、整数检查、最大观察/完成位数、Fraction 结果、平方根区间。这是高层操作计数，不是底层指令或实际 I/O 字节计量。

结果分 body/head/total 报 stored_update_sq、ideal_update_sq、storage_gap_sq，另报未选行变化、位保持标志及第 6 节的界。source 不打开文件，不证明数组来源身份；实际运行须由绑定层和外层只读加载器核验完整输入、软件、源码和输出身份。其他字段的全参数范围前提见第 1 节。

## 9. 本批合成资格

12 项作者 unittest 一次全部通过：手算矩阵行列对应、精确新减旧、F32 丢失小更新、非 dyadic 倒数、signed zero、F32 次正规数与未选行变化、多条 max 线、空约束与零 w 分量、极端有限 F64 指数、768×768/43 线输入、非法输入/后期非有限值的部分计数、proxy 不匹配和位数门。

768 维合成控制实际遍历 589824 个 body 坐标、768 个 head 坐标，完成 1181184 次 F32 解码，Fraction 结果数小于 64。该例为已知零理想/存储更新，不含真实权重。

执行前后 source/test SHA 完全一致，stdout/stderr、退出码和资源记录保存在 SYNTHETIC_CONTROLS_V1.json 及日志。unittest 报告 10.332 秒；整套外层墙钟 11.153931388 秒，user CPU 8.572713 秒、system CPU 0.427624 秒、最大 RSS 27332 KiB。这不是单个真实审计的性能数据，也不添加到先前候选构造成本。

本批真实 NPZ 读取、真实候选构造、decoder、模型前向均为零。真实指标仅能来自后续冻结的一次独立只读审计。
