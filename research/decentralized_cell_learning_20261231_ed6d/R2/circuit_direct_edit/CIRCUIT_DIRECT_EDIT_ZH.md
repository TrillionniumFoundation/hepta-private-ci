# 固定收缩 Cell 回路的全局直接编辑

状态：SOURCE_ONLY，等待独立审阅。本文与配套 Fraction 控制尚未执行，不训练模型，不启动原生工具链，不读取用户轨迹。执行计数、算子调用数、求解次数和通过数在执行前均为“未测”。本文给出经典线性代数在本任务中的完整推导，不声称新的数学优先权。

## 1. 固定对象与目标

设状态维数 n、允许编辑的参数维数 d、输出维数 p。一个版本的回路为

\[
x=A x+b+U\delta,\qquad y=Cx.
\]

A、b、U、C 在本次编辑和评价期间全部固定。变量仅为 \(\delta\in\mathbb R^d\)；U 指定参数向哪些 Cell 注入，C 指定待优化输出。“全局”指整个已固定回路的目标，不指训练整个 foundation model。

必须有正权重 \(u_i>0\) 和已验证界

\[
\|A\|_{u,\infty}
=\max_i\frac{\sum_j|A_{ij}|u_j}{u_i}\le q<1,\qquad
\|x\|_{u,\infty}=\max_i|x_i|/u_i.
\tag{1}
\]

A 可以有负元素，但不能用有符号行和替代绝对值界。每个 Cell 自身稳定不证明 (1)，也不证明版本切换稳定。共同维度、状态坐标、编码器语义及参数版本都属于来源契约。

给定目标 r 和固定 \(\lambda>0\)，只优化

\[
J(\delta)=\frac12\|Cx(\delta)-r\|_2^2+
          \frac{\lambda}{2}\|\delta\|_2^2.
\tag{2}
\]

若部署效用 NDU 不是式 (2) 的二次输出目标，须先验证它与此目标的对应关系。平方误差下降不自动代表真实任务收益、分类改善、next-use 改善、独立预算通过或 useful-work 付款。

## 2. 精确全局解及证明

式 (1) 使 Neumann 级数绝对收敛：

\[
M=I-A,\quad R=M^{-1}=\sum_{k=0}^\infty A^k,\quad
\|R\|_{u,\infty}\le(1-q)^{-1}.
\tag{3}
\]

唯一平衡状态为
\(x(\delta)=x_0+S\delta\)，其中 \(x_0=Rb,\ S=RU\)。
令 \(y_0=Cx_0,\ Z=CRU,\ e=r-y_0\)，则

\[
J(\delta)=\tfrac12\|Z\delta-e\|_2^2+
          \tfrac{\lambda}{2}\|\delta\|_2^2.
\]

记 \(H=Z^\top Z+\lambda I_d,\ h=Z^\top e\)。
对非零 v，
\(v^\top Hv=\|Zv\|_2^2+\lambda\|v\|_2^2>0\)。
故唯一无约束全局最优解为

\[
\boxed{\delta^*=(Z^\top Z+\lambda I_d)^{-1}
                  Z^\top(r-CRb).}
\tag{4}
\]

逆矩阵只是数学记号：实现可求解 \(Mx_0=b\)、d 个右端 \(MS=U\)、\(H\delta^*=h\)，不必显式形成完整 R。

展开并使用 \(H\delta^*=h\)，得到

\[
J(\delta)-J(\delta^*)=
\tfrac12(\delta-\delta^*)^\top H(\delta-\delta^*),
\tag{5}
\]
\[
J(0)-J(\delta^*)=\tfrac12h^\top H^{-1}h\ge0.
\tag{6}
\]

严格改善当且仅当 h 非零。这是已知二次目标的代数结论，不是未知数据分布上的泛化定理。

### 2.1 可达性与作用域

输出改变量位于 \(\operatorname{range}(Z)\)。若 \(Z^\top e=0\)，最优编辑为零，即使目标误差很大。正的 \(\lambda\) 一般会主动保留输出误差以节省编辑成本；即使目标可达，也不保证精确命中。严格约束 \(Z\delta=e\) 是另一个问题。

\(\lambda=0\) 时唯一性需要 Z 满列秩，否则要规定最小范数等选择规则。本候选固定 \(\lambda>0\)。

编辑 A、C、U、编码器或表征会改变 R 或 Z，式 (4) 不再是这些参数的全局最优解。局部 RLS 或单 Cell 读出解不能凭此提升为任意深层网络训练算法。加入参数约束/trust region 后，本节无约束最优性也不能直接继承。

## 3. 全局信用不会因“直接编辑”而消失

令 \(s=Cx-r\)。微分满足 \(M\,dx=U\,d\delta\)。
定义伴随

\[
\boxed{M^\top g=C^\top s.}
\tag{7}
\]

于是

\[
dJ=s^\top CRU\,d\delta+\lambda\delta^\top d\delta,
\qquad
\boxed{\nabla_\delta J=U^\top g+\lambda\delta.}
\tag{8}
\]

式 (7) 沿反向边传递信用，仍在计算梯度。它通过固定点的隐式方程避免时间展开，并没有消除信用分配。若考察 A 的一阶敏感性，有 \(dJ=g^\top(dA\,x+db)\)，但这不提供有限 A 编辑的全局最优或编辑后稳定性。

### 3.1 两 Cell 的局部零误差反例

取

\[
A=\begin{pmatrix}0&0\\1/2&0\end{pmatrix},\
b=0,\ U=\binom10,\ C=(0,1),\ r=1,\ \lambda=1/4.
\]

零编辑时 \(x=(0,0)\)，两个局部状态方程残差都是零。若第一个 Cell 的独立本地目标为 \(x_1=0\)，它的本地损失与梯度也为零。

全局输出目标仍未满足：\(Z=1/2\)，
\(g=(-1/2,-1)\)，全局编辑梯度为 \(-1/2\)。
精确解 \(\delta^*=1\) 使状态为 \((1,1/2)\)，目标由 \(1/2\) 降至 \(1/4\)。
局部方程一致性与全局任务误差是不同目标，不能把前者当作唯一学习信号。

### 3.2 独立局部最优的拼接也会失败

保留上述 A、C，改为 \(U=I_2\)。此时 \(Z=(1/2,1)\)，\(\lambda=1/4\)。
每个坐标各自假设其他坐标为零，会分别得到 1 和 4/5；拼接的目标为 1/4。
联合最优是 \((1/3,2/3)\)，目标为 1/12。

差别来自 H 中的交叉项 \(Z_i^\top Z_j\)。不同 Cell 对同一输出的编辑可能重叠、抵消或重复，不能省略这种耦合。

## 4. 独立的约束参考

参考实现直接求解

\[
\min_{x,\delta}\tfrac12\|Cx-r\|_2^2+
\tfrac{\lambda}{2}\|\delta\|_2^2
\quad\text{s.t.}\quad Mx-U\delta=b.
\]

其 KKT 系统为

\[
\begin{pmatrix}
C^\top C&0&M^\top\\
0&\lambda I&-U^\top\\
M&-U&0
\end{pmatrix}
\begin{pmatrix}x\\\delta\\p\end{pmatrix}
=
\begin{pmatrix}C^\top r\\0\\b\end{pmatrix}.
\tag{9}
\]

候选用前消元/回代求状态与灵敏度，再用独立编写的 LDL 解正定编辑系统；参考直接组装式 (9)，用另一段 Gauss–Jordan 求解，不先形成 R、S 或 Z。参考的 p 等于式 (7) 的负 g，符号来自约束乘子约定。

两条路线共享输入和 Fraction 表示，但不共享求解算法。它们在合成输入上的一致只验证这些控制的实现，不证明真实模型语义、用户分布或学习收益。

## 5. 稀疏分布式 Neumann 解及通信

对右端 f，令 \(z_0=0,\ z_{t+1}=Az_t+f\)。T 次更新给出
\(z_T=\sum_{k=0}^{T-1}A^kf\)，故

\[
\|Rf-z_T\|_{u,\infty}\le
\frac{q^T}{1-q}\|f\|_{u,\infty}.
\tag{10}
\]

当 \(0<q<1\) 时，一个充分轮数为

\[
T\ge\max\left(0,\left\lceil
\frac{\log(\|f\|_{u,\infty}/[\varepsilon(1-q)])}{-\log q}
\right\rceil\right).
\tag{11}
\]

f 为零时零轮足够；q 为零时 A 为零，一次更新精确。边界整数 T 可由有理数比较确定，不能凭浮点对数的显示值补认资格。

每条非零边每轮传一个标量的理想模型下，单个右端载荷约为 T 乘非零边数。d 个灵敏度右端可批量并行，但载荷维数随 d 增长；稀疏 A 不保证 S、Z 或 H 稀疏。这不是实测网络成本，还没有计算同步、序列化、重试、拥塞与分解成本。

q 接近 1 时，对固定非零 f 和绝对容差，充分轮数约按

\[
O\!\left(\frac{\log(1/[\varepsilon(1-q)])}{1-q}\right)
\]

增长。闭式参数解仍需要获得并传播全局信息。

### 5.1 伴随必须使用对偶范数

状态范数的对偶为
\(\|g\|_{u,*}=\sum_i u_i|g_i|\)，并且

\[
\|A^\top\|_{u,*\to u,*}=
\|A\|_{u,\infty\to u,\infty}\le q.
\]

因此

\[
\left\|g-\sum_{k=0}^{T-1}(A^\top)^k C^\top s\right\|_{u,*}
\le\frac{q^T}{1-q}\|C^\top s\|_{u,*}.
\tag{12}
\]

A 的转置不自动在原加权无穷范数下收缩。控制中有 A 合法加权界为 1/2、转置在同一加权无穷范数下却为 2 的明确反例。

以上是固定同步版本的结论；异步、陈旧消息、拓扑切换需要另行条件。

## 6. 从近似求解到可审的编辑误差门

取经过验证的跨范数界

\[
\|Cv\|_2\le K_C\|v\|_{u,\infty},\qquad
\|U\delta\|_{u,\infty}\le K_U\|\delta\|_2.
\]

T 项截断构造 \(\widehat Z,\widehat e\) 可使用

\[
\varepsilon_Z=K_CK_U\frac{q^T}{1-q},\qquad
\varepsilon_e=K_C\|b\|_{u,\infty}\frac{q^T}{1-q},
\tag{13}
\]

分别支配 \(\|Z-\widehat Z\|_2,\|e-\widehat e\|_2\)。
保守但可精确表示的选择是
\(K_C=\sum_{ij}|C_{ij}|u_j\)，
\(K_U=\max_i\sum_j|U_{ij}|/u_i\)。
所有矩阵二范数均为相容诱导范数，不是随意替换的逐元素误差。

对实际候选字节表示的 \(\widehat\delta\)，需要真实残差上界

\[
\tau\ge
\|(\widehat Z^\top\widehat Z+\lambda I)\widehat\delta
-\widehat Z^\top\widehat e\|_2.
\]

如果矩阵组装、内积或范数计算还有浮点误差，必须纳入 \(\tau\) 或另加认证界；计算器显示的近似 norm 不等于认证上界。

定义

\[
\begin{aligned}
B={}&\tau+
(2\|\widehat Z\|_2+\varepsilon_Z)\varepsilon_Z
\|\widehat\delta\|_2\\
&+\|\widehat Z\|_2\varepsilon_e+
\varepsilon_Z(\|\widehat e\|_2+\varepsilon_e).
\end{aligned}
\tag{14}
\]

证明：令 \(\Delta Z=Z-\widehat Z,\Delta e=e-\widehat e\)。
展开正规矩阵的差，得到两个交叉项和一个二阶项，范数不超过
\((2\|\widehat Z\|_2+\varepsilon_Z)\varepsilon_Z\)。
右端之差为
\(\widehat Z^\top\Delta e+\Delta Z^\top\widehat e+
\Delta Z^\top\Delta e\)。
三角不等式遂给出 \(\|\nabla J(\widehat\delta)\|_2\le B\)。

由 \(\lambda_{\min}(H)\ge\lambda\) 及完成平方，

\[
\boxed{
\|\widehat\delta-\delta^*\|_2\le B/\lambda,\qquad
J(\widehat\delta)-J(\delta^*)\le B^2/(2\lambda).
}
\tag{15}
\]

后式也可直接由
\(\tfrac12\nabla J^\top H^{-1}\nabla J\)
得到。这些界针对式 (2) 的无约束最小值；若存在保护约束或 trust region，不能原样称为约束最优性证书。

\(\tau=0\) 只证明近似正规系统解对了，未证明真实系统最优。控制保留此反例。小 \(\lambda\) 会放大参数误差，不能隐去 \(1/\lambda\)。

量化参数必须用其真实 \(\widehat\delta\) 重新计算残差，或单列并传播编码误差。高精度解的资格不能无条件继承给不同量化字节。

## 7. 精度、记忆和临界性

若每轮扰动满足
\(\|\eta_t\|_{u,\infty}\le d_\beta=K2^{-\beta}\)，则

\[
E_T\le q^TE_0+
d_\beta\frac{1-q^T}{1-q}.
\tag{16}
\]

把总容差 \(\varepsilon>0\) 的一半给持久扰动，一个充分位宽为

\[
\beta\ge\max\left(0,\left\lceil
\log_2\frac{2K}{\varepsilon(1-q)}
\right\rceil\right),
\tag{17}
\]

并令 \(q^TE_0\le\varepsilon/2\)。K 为零时无需该位宽预算。式 (17) 假定每增加一位确实把已验证的扰动上界减半；饱和、范围越界或编码模型不符时不能套用。

前一份 criticality_switching/CIRCUIT_MEMORY_COMMUNICATION_ZH.md 的来源 SHA256 为 b73ece00e5de25327346b0bd121d34b2f0ad0311ac97f0254c460a658f817eb6。本节增加的是状态/伴随误差向全局参数修改的传播，未把先前 15 组实测算作本候选运行。

伴随量化需按加权一范数累计，多节点误差会相加，不能套用单节点的无穷范数值。省通信字节是否抵消更多求解与编码 CPU，仍需实际设备和网络测量。

## 8. 非线性只能给出条件有限编辑界

实际回路若为 \(x=F(x,\delta)\)，必须先验证以下共同条件：

- 对所有 \(\|\delta\|_2\le t\)，存在同一个非空、完备不变域 D，F 将 D 映入 D；
- F 在状态范数中具有统一收缩常数 \(q<1\)，且 \(F(x_0,0)=x_0\)；
- 基点导数 \(A=D_xF(x_0,0)\)、\(U=D_\delta F(x_0,0)\) 存在，并独立验证 \(\|A\|_{u,\infty}\le q\)。仅在薄集合 D 上收缩不自动控制所有导数方向；
- 对所用状态和编辑，二阶余项界确实成立。若由二阶导数界推导，必须覆盖从 \((x_0,0)\) 到 \((x(\delta),\delta)\) 的整个联合线段，不能只检查端点。

设 \(v=x(\delta)-x_0\)，已验证

\[
\|F(x_0+v,\delta)-x_0-Av-U\delta\|_{u,\infty}
\le\tfrac12 M_{xx}\|v\|_{u,\infty}^2+
M_{x\delta}\|v\|_{u,\infty}\|\delta\|_2+
\tfrac12 M_{\delta\delta}\|\delta\|_2^2.
\tag{18}
\]

还需
\(\|F(x_0,\delta)-F(x_0,0)\|_{u,\infty}
\le\kappa\|\delta\|_2\)。
收缩给出
\(\|v\|_{u,\infty}\le\gamma\|\delta\|_2\)，
\(\gamma=\kappa/(1-q)\)。

令 \(v_{\rm lin}=RU\delta\)。因
\((I-A)(v-v_{\rm lin})\) 恰等于余项，

\[
\|Cv-Z\delta\|_2\le\varepsilon_y(\delta)
=\frac{K_C}{1-q}
\left(\tfrac12M_{xx}\gamma^2+
M_{x\delta}\gamma+
\tfrac12M_{\delta\delta}\right)\|\delta\|_2^2.
\tag{19}
\]

这里 q 对状态加权无穷范数有效，\(K_C\) 负责转换到输出二范数，\(\kappa\) 及余项常数的跨范数定义不能省略。

若输出 C 固定线性，且真实与仿射目标使用同一 \(\lambda\) 和相同编辑罚项，则罚项抵消，得到绝对误差界

\[
|J_{\rm actual}(\delta)-J_{\rm affine}(\delta)|
\le \|Z\delta-e\|_2\varepsilon_y(\delta)
+\tfrac12\varepsilon_y(\delta)^2.
\tag{20}
\]

非线性读出还需要自己的余项，不能直接用式 (20)。只有候选位于已验证编辑域，且预测改善严格超过式 (20) 与其他数值/状态误差，才能证明实际改善。若零编辑基线也只是近似值，要另加基线误差。

这不是非线性最优性定理。无约束仿射最优若超出编辑球，不能简单裁剪后继续称为式 (4) 的最优；须另解受约束问题。

### 8.1 可改善，但不是真实非线性最优

合成标量例为

\[
F(x,\delta)=\tfrac12x+\delta+\tfrac14\delta^2,\quad
D=[-1,1],\quad|\delta|\le1/4,\quad
r=1/4,\quad\lambda=1/2.
\]

D 不变，状态收缩常数 1/2，真实平衡
\(x=2\delta+\delta^2/2\)。
仿射最优 \(\delta=1/9\) 的输出误差恰为 \(\delta^2/2\)，足以证明该有限编辑改善；但实际目标在此处的导数为

\[
J_{\rm actual}'(1/9)=29/2916>0.
\]

因此它不是非线性最优。控制另包含状态二次回路
\(F(x,\delta)=x/4+x^2/8+\delta\)，
\(D=[-1/2,1/2]\)，\(|\delta|\le1/8\)，共同 \(q=3/8\)，用于核对状态余项。两个已知合成多项式都不代替实际模型的不变域资格。

## 9. 可实施的直接编辑接口及未闭合边界

一次候选输入至少应冻结：

1. 完整 A、b、U、C、回路版本、共同编码器/坐标、参数和输出语义；
2. u、q 的资格依据、编辑域、固定正 \(\lambda\)；
3. r 的来源、暴露时序、评价命名空间和效用对应关系；
4. 求解方式、轮数、算术和编码格式，以及误差界来源；
5. 完整候选参数字节、来源版本、成本预算和独立后继评价的成员身份。

输出须保留完整 \(\widehat\delta\)、来源摘要、式 (14)–(15) 的实际证书输入、残差及工作计数。非线性使用另需式 (18) 的域和余项依据。

本候选不创建 owner 版本，不另造 ledger，不把历史 Selection/QR 记录当新轨迹，不把本地求解收据当独立 operator、当前授权或付款证据。采用、撤销、next-use、预算和效用评估仍应接原接口。

## 10. 八组有限控制与实际工作计数

| 组 | 问题 | 独立核对或反例 |
|---|---|---|
| 1 | 全局直接解 | 两个固定回路与独立 KKT 对照 |
| 2 | 局部零误差 | 两 Cell 的非零全局伴随信用 |
| 3 | 可达空间 | 正交目标零编辑；可达目标仍被正则化收缩 |
| 4 | 联合耦合 | 完成平方；拼接独立局部最优失败 |
| 5 | 迭代与范数 | 精确尾项；转置错误范数反例 |
| 6 | 近似最优性 | 零近似残差不等于全局最优；误差证书 |
| 7 | 临界代价 | 有扰动实际仿射更新；精确轮数/位宽阈值 |
| 8 | 非线性边界 | 有限改善但非最优；状态二次余项 |

输入均为合成有理数，0 随机样本、0 真实用户、0 模型、0 学习模型训练、0 原生编译、0 网络调用。未来控制会实际执行合成仿射/多项式算子及线性求解；这些工作必须按实际调用记录，不能写作“零计算”。

程序逐项计数：仿射状态映射求值、更新坐标数、Neumann/量化轮数、对应非零边标量贡献、基本矩阵向量乘积、各类直接/伴随/参考线性求解、合成非线性求值和求阈值的有理比较循环。边贡献只是模拟通信量，不是真实网络消息。求解计数按实际调用，不按数学公式中出现的逆矩阵数。

候选和独立参考均为原创 Python 标准库源码，无外部算法库导入。新目录执行、固定资源上限、原始失败保留、无自动重试。提交审阅时运行数为零，所有预期断言仍未验证。

## 11. 对 BP 的限定结论

固定仿射二次子问题允许一次求取可审的全局编辑，避免学习率选择和有限步优化误差；隐式伴随可以避免保存长时间展开轨迹。固定 A 时分解可能复用。

代价仍可能很高：灵敏度和正规矩阵会稠密，d 大时全局求解昂贵，q 接近 1 时通信轮数和精度要求上升，小 \(\lambda\) 放大误差。改变表征、门控、非线性或结构后，原证书不能沿用。

因此这里补齐的是“已验证仿射作用域内，跨 Cell 目标如何转成联合参数修改”的建设性接口。它不证明权重编辑普遍取代 BP，不证明更多用户必然带来有效独立信息，也不证明自发形成新的 foundation model。

## 12. 与最新 R18/R19 的交叉定位

只读截面固定为 hepta-private-ci 提交 8774b736d7b4a78eee98dd594f6e3f24c14e17d9。完整来源字节、Git blob 和 SHA256 见 SOURCE_CROSSCHECK.json；没有运行或导入既有求解器。

- [R18 完整状态 resolvent](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/tools/hcsn/stateful_resolvent_20261231_r18/STATEFUL_RESOLVENT_ZH.md) 已给出 Green 核、活动/不应期状态携带、正质量守恒传播和解析参数导数。它明确说完整状态算子并不自动提供全网目标到所有参数的唯一逆。
- [R19 线性算子理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/tools/hcsn/stateful_linear_operator_20261231_r19/THEORY_ZH.md) 已给出半分离正扫描、受限读出、误差与实际算术分离。本文不把这些已有推导重新命名为本轮成果。
- 本候选新增的任务切片是：在另外明确固定、有限维、严格收缩的仿射反馈模型中，联合优化全部允许的加性编辑，给出 KKT 独立参考、全局伴随和近似编辑证书。其线性代数工具本身同样是经典的。

尤其不能直接把 R19 的完整有限 Markov 投影 Q 当作本文 A：Q 保持常数，满足 \(Q\mathbf1=\mathbf1\)，所以 \(I-Q\) 奇异，严格收缩假设不成立。R18/R19 的正 resolvent 频率与本文小于 1 的收缩常数也不是同一个 q。

若采用折扣 \(\gamma Q\)、已证明收缩的约束子空间/商空间、或有限时域状态传播，需要分别明确新的目标语义、输入/输出映射、质量约束与误差。引入折扣会改变问题；零质量子空间也未必有已验证的统一收缩率。本候选没有替这些连接补认资格。
