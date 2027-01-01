# 冻结近似右逆下的非线性端点可达性、误差与完整版本延迟界

## 0. 结论与范围

本文给出一个条件性局部结论：对固定可微端点映射，在经过核验的导数 Lipschitz 球内，冻结一个足够准确的近似右逆，可以在它的固定像空间中建立端点解、chord 迭代收敛及有界 oracle 误差带。完整旧向量的有界延迟也有明确的分块收缩率。

这是经典 Newton/chord 与收缩映射思想在本合同下的具体化，不主张新的通用求解器。Newton 与非线性方程迭代的标准背景见出版社原页[1,2]；下文独立证明所用不等式，不以未读取的文献正文代替证明。没有运行模型、数值求解、资格或实验。

三个限制贯穿全文：

1. 唯一性只在经过证明的冻结坐标球及其像集内成立，不是整个非线性参数空间、整个无界子空间或大模型权重的唯一识别。
2. 冻结子空间中的端点解一般不是全参数空间的最小范数编辑。
3. 延迟结论要求同一个 \(F,\theta_0,R,b\) 下的**单一完整旧向量**，并采用本文指定的覆盖式更新；不同版本的分量拼接和“当前点加陈旧残差”不受该结论覆盖。

## 1. 精确合同与三个基本估计

设 \(m\ge1\)，
\[
F:\mathbb R^P\longrightarrow\mathbb R^m
\]
为 \(C^1\)，\(J(\theta)=DF(\theta)\)。参数空间和输出空间各固定一个范数；以下矩阵范数均为对应的诱导算子范数，乘积使用相容范数。固定 \(\theta_0\)、\(d\ge0\)，并假定在闭球
\[
\mathcal B_d=\{\theta:\|\theta-\theta_0\|\le d\}
\]
上有有限的 Jacobian Lipschitz 界
\[
\|J(\theta)-J(\zeta)\|\le L\|\theta-\zeta\|,\qquad L\ge0.
\]

冻结线性映射 \(R:\mathbb R^m\to\mathbb R^P\)，记
\[
J_0=J(\theta_0),\quad F_0=F(\theta_0),\quad
\beta=\|R\|,\quad \delta=\|J_0R-I_m\|<1,
\]
\[
\alpha=L\beta^2,\qquad b\in\mathbb R^m,\qquad \eta=\|b\|.
\]
使用经过证明的上界代替 \(\beta,L,\delta\) 也可，只要同样满足以下不等式；未经验证的采样估计不能自动充当这些界。

由 \(\delta<1\)，\(J_0R\) 可逆。因此 \(R\) 是单射，\(\beta>0\)，且 \(J_0\) 满行秩。若 \(J_0\) 存在未消除的行秩缺失，就不可能满足此近似右逆条件；不能据本定理静默丢弃不相容的原端点约束。

在坐标空间定义
\[
B_r=\{y:\|y\|\le r\},\quad
G(y)=F(\theta_0+Ry)-F_0,\quad
T(y)=y+b-G(y).
\]
只考虑 \(\beta r\le d\)，故 \(B_r\) 的全部像点和连接线段均在 \(\mathcal B_d\)。

由微积分基本定理，
\[
G(y)=J_0Ry+\mathcal R(y),\qquad
\mathcal R(y)=\int_0^1
 [J(\theta_0+tRy)-J_0]Ry\,dt,
\]
从而
\[
\boxed{\|\mathcal R(y)\|\le\tfrac12\alpha\|y\|^2.}\tag{1}
\]
于是
\[
\boxed{\|T(y)\|\le\eta+\delta\|y\|
 +\tfrac12\alpha\|y\|^2.}\tag{2}
\]
另一方面
\[
DT(y)=I_m-J(\theta_0+Ry)R,
\quad
\|DT(y)\|\le\delta+\alpha\|y\|.
\]
沿 \(B_r\) 内的线段积分得到
\[
\boxed{\|T(y)-T(z)\|\le q\|y-z\|,\quad
q=\delta+\alpha r.}\tag{3}
\]
(1) 中的 \(\beta^2\) 来自参数位移和右乘 \(R\) 两次作用，不能只保留一个 \(\beta\)。

## 2. 局部可达、唯一性与 chord 收敛

### 定理 1

若某个 \(r\ge0\) 满足
\[
\boxed{
\beta r\le d,\qquad
\eta+\delta r+\tfrac12\alpha r^2\le r,\qquad
q=\delta+\alpha r<1,}\tag{4}
\]
则存在唯一 \(y^*\in B_r\) 满足
\[
G(y^*)=b.
\]
相应
\[
\theta^*=\theta_0+Ry^*,\qquad F(\theta^*)=F_0+b
\]
是像集 \(\theta_0+R B_r\) 内唯一的端点解。

从任意 \(y_0\in B_r\) 出发，
\[
y_{n+1}=T(y_n)
\]
全部留在 \(B_r\)，且
\[
\|y_n-y^*\|\le q^n\|y_0-y^*\|,\qquad
\|\theta_n-\theta^*\|\le\beta q^n\|y_0-y^*\|.
\tag{5}
\]

**证明。** (2) 与 (4) 保证自映射，(3) 给严格收缩。令
\(a_n=\|y_{n+1}-y_n\|\)，则 \(a_n\le q^n a_0\)，所以
\[
\|y_{n+p}-y_n\|\le a_0q^n/(1-q).
\]
闭球完备，序列收敛到球内一点；\(T\) 连续使其为不动点，即 \(G(y^*)=b\)。若另一点也固定，二者距离不超过自身的 \(q\) 倍，故相等。由于 \(R\) 单射，坐标唯一性转为像集内的参数唯一性。对迭代与不动点反复使用 (3) 即得 (5)。证毕。

该迭代在参数形式上是
\[
\theta_{n+1}=\theta_n+
 R\{F_0+b-F(\theta_n)\},
\]
并始终使用同一个冻结 \(R\)。它不是每步更新 Jacobian 的 Newton 法，也没有由此获得一般的二次收敛率。

### 首步与后验残差

采用自然初始化 \(y_0=0\) 时，
\[
y_1=b,\qquad \theta_1=\theta_0+Rb.
\]
自映射条件保证 \(\eta\le r\)，所以首步在有效域内。真实端点残差满足
\[
\boxed{\|F(\theta_1)-F_0-b\|
=\|G(b)-b\|
\le\delta\eta+\tfrac12\alpha\eta^2.}\tag{6}
\]
这区分了近似右逆误差与非线性二阶余项。

对任意 \(y\in B_r\)，有
\[
(1-q)\|y-y^*\|
\le\|G(y)-b\|
\le(1+q)\|y-y^*\|.\tag{7}
\]
因为 \(G(y)-b=y-T(y)\)，(7) 直接来自与不动点相减后的正反三角不等式。特别地，
\[
\|y_1-y^*\|
\le\frac{\delta\eta+\alpha\eta^2/2}{1-q}.
\]
从 \(y_0=0\) 出发还可用
\[
\|y_n-y^*\|\le q^n\eta/(1-q).
\]
这些都是精确实数 \(F\) 的界；原生数值误差不能未经估计就忽略。

## 3. 显式半径及全部退化边界

令 \(c=1-\delta>0\)。自映射标量条件等价于
\[
p(r):=\eta-cr+\tfrac12\alpha r^2\le0.
\]

### \(\alpha>0\)

存在同时满足 \(p(r)\le0\) 和 \(q<1\) 的非负半径，当且仅当
\[
\boxed{2\alpha\eta<c^2.}\tag{8}
\]
记
\[
\Delta=c^2-2\alpha\eta>0,\quad
r_-=\frac{c-\sqrt\Delta}{\alpha}
=\frac{2\eta}{c+\sqrt\Delta},\quad
r_+=\frac{c+\sqrt\Delta}{\alpha}.
\]
二次式条件给 \(r\in[r_-,r_+]\)，而严格收缩给
\(r<c/\alpha\)。因此可用半径恰为
\[
\boxed{r_-\le r<c/\alpha,\qquad \beta r\le d.}\tag{9}
\]
将参数球限制计入后，存在这样的半径等价于 (8) 及
\(\beta r_-\le d\)。选择 \(r=r_-\) 就有
\[
q=\delta+\alpha r_-=1-\sqrt\Delta<1.
\]

若 \(2\alpha\eta=c^2\)，自映射唯一可能的半径是
\(r=c/\alpha\)，但此时 \(q=1\)，不能由本严格收缩证明验收。若大于该值，标量自映射界无可行半径。两者都只表示本组充分界不能给出结论，不证明原非线性端点必不可达；给定 \(L,\beta,\delta\) 可能保守。

### \(\alpha=0\)

不使用除以 \(\alpha\) 的公式。条件恰为
\[
\boxed{r\ge\eta/c,\qquad \beta r\le d,\qquad q=\delta<1.}\tag{10}
\]
故可用最小半径是 \(\eta/c\)，可行性要求
\(\beta\eta/c\le d\)。特别 \(\delta=0=\alpha\) 时，\(B_r\) 内
\(G(y)=y\)，自然初始化一次即达端点。

### \(\eta=0\)、\(r=0\) 与零维歧义

若 \(\eta=0\)，则 \(b=0\)，\(\theta_0\) 已满足端点，\(y_0=0\) 的精确迭代保持零。可以用 \(r=0\) 表达单点结论；若要一个非平凡邻域，在 \(\alpha>0\) 时选 \(0<r<c/\alpha\) 且 \(\beta r\le d\)，在 \(\alpha=0\) 时只保留参数球限制。

\(r=0\) 的唯一性只是单点像集内唯一，不代表其他参数方向没有解。本文设 \(m\ge1\)，所以 \(\beta=0\) 会导致 \(\delta=\|I_m\|=1\)，已被排除。空端点系统应另作平凡情形处理，不必把它代入上述除法。

## 4. 有界 oracle 误差：增强自映射与误差带

现在迭代实际返回
\[
y_{n+1}=T(y_n)+\xi_n,\qquad \|\xi_n\|\le\varepsilon.
\tag{11}
\]
误差可以随历史变化，不假定为零均值或独立；条件是每次实际查询均满足同一确定上界。若误差是随机的，以下结论只在这些上界同时成立的事件上逐路径成立，不把方差界自动转成统一绝对界。

要求增强自映射
\[
\boxed{\beta r\le d,\qquad
\eta+\delta r+\tfrac12\alpha r^2+\varepsilon\le r,
\qquad q<1.}\tag{12}
\]
于是所有实际迭代仍在 \(B_r\)。理想 \(T\) 的唯一不动点 \(y^*\) 仍存在。记 \(e_n=\|y_n-y^*\|\)，则
\[
e_{n+1}\le qe_n+\varepsilon,
\]
所以
\[
\boxed{e_n\le q^ne_0+
 \frac{\varepsilon(1-q^n)}{1-q},\qquad
\limsup_{n\to\infty}e_n\le\frac{\varepsilon}{1-q}.}\tag{13}
\]
参数误差带乘以 \(\beta\)。变化的有界误差可以使迭代在带内持续振荡；没有假定误差的 Lipschitz 性，因此没有声称实际 noisy operator 存在唯一不动点或序列必收敛。

显式半径只需将第 3 节的 \(\eta\) 换成 \(\eta+\varepsilon\)：

- \(\alpha>0\)：\(2\alpha(\eta+\varepsilon)<c^2\)，且对应最小半径的 \(\beta\) 倍不超过 \(d\)。
- \(\alpha=0\)：\(r\ge(\eta+\varepsilon)/c\)，并满足参数球限制。
- \(\eta=0\) 但 \(\varepsilon>0\) 时不能用半径零掩盖误差。

原首步界 (6) 仅适用于精确首步。若实际 \(y_1=b+\xi_0\)，则真实端点残差的一个有效界是
\[
\|G(y_1)-b\|
\le\delta(\eta+\varepsilon)+\tfrac12\alpha(\eta+\varepsilon)^2
+\varepsilon.
\]
对任意带内迭代，由 (7) 得真实端点残差不超过
\((1+q)e_n\)。一般不能把它直接等同于 oracle 误差 \(\varepsilon\)。

若 oracle 给出当前完整 \(y\) 上的近似 \(T(y)\)，相应观测残差为
\(\widehat r=\|y-\widehat T(y)\|\)，则
\[
\|y-y^*\|\le(\widehat r+\varepsilon)/(1-q).
\]
陈旧点的残差或一次异步更新差，不是当前点残差，不能直接使用这个后验门。

### 数值实现中的误差合同

\(\varepsilon\) 是输出坐标更新的误差界，不能把机器精度符号直接当作它。若 \(F_0\) 和 \(F(\theta)\) 分别有误差界 \(\varepsilon_0,\varepsilon_F\)，其差至少要合并为 \(\varepsilon_0+\varepsilon_F\)；\(R\) 的实际乘法、参数重建、存储舍入及输入点偏移也须按对应合同纳入。若实际存储参数不再严格等于 \(\theta_0+Ry\)，还须控制这一偏移对 \(F\) 的影响。本文没有假定某个 PyTorch kernel 的统一求和误差模型。

## 5. 完整旧向量的有界延迟

只考虑以下**覆盖式**更新：
\[
\boxed{y_{n+1}=T(y_{n-d_n})+\xi_n,\qquad
0\le d_n\le\min(D,n),\quad D\in\mathbb Z_{\ge0}.}\tag{14}
\]
同一 \(n-d_n\) 的全部分量构成一个真实完整旧向量；\(F,\theta_0,R,b\) 不随 worker 或时间改变。每次覆盖都返回一个完整新向量。增强自映射 (12) 保证轨迹留在球内。

记 \(e_0=\|y_0-y^*\|\)，
\[
a_n=\left\lceil\frac{n}{D+1}\right\rceil,\qquad
c_\varepsilon=\frac{\varepsilon}{1-q}.
\]

### 无噪声

若 \(\varepsilon=0\)，则
\[
\boxed{e_n\le q^{a_n}e_0.}\tag{15}
\]
证明用归纳即可。设 \(j=n-d_n\)，则
\(j\ge\max(0,n-D)\)，因此
\[
a_j\ge a_{n+1}-1.
\]
由 \(e_{n+1}\le qe_j\) 和 \(0\le q<1\)，得到
\(e_{n+1}\le q^{a_{n+1}}e_0\)。采用 \(q^0=1\)；若 \(q=0\)，首个完整更新即得到精确不动点。

### 有噪声的通用界

一般情况下
\[
e_{n+1}\le qe_j+\varepsilon.
\]
置 \(z_n=(e_n-c_\varepsilon)_+\)，则
\[
z_{n+1}\le qz_j.
\]
沿用上面的归纳，
\[
\boxed{
e_n\le c_\varepsilon+
 q^{a_n}(e_0-c_\varepsilon)_+
\le q^{a_n}e_0+c_\varepsilon.}\tag{16}
\]
所以有限延迟不放大这个最坏绝对误差带，但保证每至多 \(D+1\) 次完整覆盖获得一个 \(q\) 因子。这里的“次”是逻辑更新计数，不是物理时间或多机加速。

若需要更紧的有限步表达，可以分情况：
\[
e_n\le
\begin{cases}
c_\varepsilon+q^{a_n}(e_0-c_\varepsilon),&e_0\ge c_\varepsilon,\\
c_\varepsilon+q^n(e_0-c_\varepsilon),&e_0\le c_\varepsilon.
\end{cases}\tag{17}
\]
第二行的包围随 \(n\) 非减。若归纳已对旧索引成立，则其旧包围不超过当前包围，代入误差递推即可得下一步。

**不能无条件将 (13) 中的 \(n\) 全部换成 \(a_n\)。** 手算反例：\(T(y)=y/2\)，球为 \([-2,2]\)，\(\varepsilon=1,D=1,y_0=0\)，实际全部 \(d_n=0,\xi_n=1\)。增强自映射成立，\(c_\varepsilon=2\)，但
\[
y_1=1,\qquad y_2=3/2.
\]
错误表达 \(q^{a_2}e_0+c_\varepsilon(1-q^{a_2})\) 只给上界 \(1\)。正确的通用带 (16) 和分情况式 (17) 均保留此行为。此反例没有做数值执行。

若算法提供 \(-D,\ldots,0\) 的既有完整历史，则须要求全部历史在球内，并把 \(e_0\) 替换为这些历史误差的最大值 \(E_0\)。仍以非正历史索引的收缩指数为零，同样得到 (15)–(17)。不能只核其中最后一个历史点。

## 6. 两种不能套用该延迟定理的更新

### 6.1 混合分量没有共同旧版本

即使 \(T\) 在 Euclidean 范数下严格收缩，不同旧向量的分量拼接也可能离开球，并破坏 (15)。

取 \(q=4/5\)，
\[
U=\begin{pmatrix}0&1\\-1&0\end{pmatrix},\qquad
T(y)=qUy,\qquad y^*=0,\quad B_1\subset\mathbb R^2.
\]
它可由本文模型实现：\(R=I\)、\(\theta_0=0\)、\(b=0\)、
\(F(\theta)=(I-qU)\theta\)，于是 \(\delta=q,\alpha=0\)，全部无噪声条件成立。取 \(y_0=(1,0)\)，第一次完整更新为
\(y_1=(0,-q)\)。

若第二次拼接第一分量来自 \(y_0\)、第二分量来自 \(y_1\)，输入成为
\(\widehat y=(1,-q)\)，不是任何一个真实完整旧向量。更新给
\[
T(\widehat y)=(-q^2,-q),\qquad
\|T(\widehat y)\|^2=q^4+q^2=656/625>1.
\]
它既离开原球，也违反 \(D=1,n=2\) 时完整版本界 \(e_2\le q\)。所以不能仅因每个分量都来自“不超过 \(D\) 步的历史”就沿用本证明。混合分量异步理论需要另选适配的乘积范数、坐标合同及证明。

### 6.2 当前点加陈旧残差是另一个算法

\[
y_{n+1}=y_n+b-G(y_{n-d_n})
\]
一般不等于 (14)。例如标量 \(G(y)=3y/2,b=0\)，理想
\(T(y)=-y/2\) 是 \(q=1/2\) 收缩。但若使用固定一步旧残差，则
\[
y_{n+1}=y_n-\tfrac32y_{n-1}.
\]
特征方程 \(\lambda^2-\lambda+3/2=0\) 的两根模均为
\(\sqrt{3/2}>1\)，一般初值不收敛。故本定理不能自动授权这种常见异步残差累加法。

这两条限制同样阻止将不同父参数、不同 \(R\)、不同目标或不同 body 版本的结果直接当成同一个 \(T\) 的延迟调用；除非其差异另有已证 \(\varepsilon\) 界。

## 7. 冻结子空间端点解不等于非线性最小范数解

在 Euclidean 范数下取
\[
F(\theta_1,\theta_2)=\theta_1(1+\theta_2),\quad
\theta_0=(0,0),\quad R=\binom10,\quad b=1/8.
\]
此时 \(J_0=(1,0)\)，\(R\) 甚至是它的精确 Moore–Penrose 右逆，
\(\beta=1,\delta=0\)。因为
\(J(\theta)=(1+\theta_2,\theta_1)\)，Jacobian 的 Lipschitz 常数可取 \(L=1\)，故 \(\alpha=1\)。

选择坐标半径 \(r=1/4\) 与参数球半径 \(d=1/4\)，则
\[
\beta r=d,\qquad
\eta+\alpha r^2/2=1/8+1/32=5/32<1/4,\qquad q=1/4<1.
\]
本文的局部可达及唯一性条件完全成立。冻结像集中
\(G(y)=y\)，所以得到唯一
\[
\theta^*=(b,0).
\]

但对 \(t\) 在零附近，
\[
\theta(t)=\left(\frac{b}{1+t},\,t\right)
\]
仍严格满足 \(F(\theta(t))=b\)。其平方范数
\[
N(t)=\frac{b^2}{(1+t)^2}+t^2,\qquad
N'(0)=-2b^2=-1/32<0.
\]
因此某些任意小的正 \(t\) 给更小范数；由连续性，这些点还可留在同一个参数球内。冻结子空间解甚至不是全空间的局部最小范数解。

所以“初始线性化的最小范数右逆”不能自动升级为“非线性端点的全局最小能量权重”。若要后一结论，必须另行提出并求解对应约束优化问题，不能只凭端点收敛证明。

## 8. 面向实际研究的接线及费用边界

这个结果可作为一个局部、固定合同的实施前提清单，而不是默认成立的运行门：

- 先固定连续向量端点 \(F_0+b\)、完整约束顺序、父参数及范数；离散 token/argmax 映射本身通常不是这里的 \(C^1\) 端点。
- 取得并核验 \(J_0\)、近似右逆 \(R\)、\(\beta,\delta\) 及整个有效参数球上的 \(L\)；只在若干样点看到小导数变化并不证明全球 Lipschitz 界。
- 选择满足 (4) 或 (12) 的半径，明确 \(\alpha=0,\eta=0\) 等分支；若门不成立，保留“本界未能保证”，不能改写为不可达或自动扩大球。
- 后续只在冻结像集中计算；完整向量版本、oracle 误差、物理参数重建和父参数身份必须一致。
- 若实现覆盖式有界延迟，记录真实完整版本年龄和 \(D\)；若采用混合分量或陈旧残差累加，另行证明，不能借用本率。
- 理想端点、真实存储参数以及原生 kernel 输出是不同对象；必须先建立 \(\varepsilon\) 或独立原生观测门，不能从纯实数证明跳过后者。

冻结 \(R\) 可省去每一步重新构造导数逆的工作，但初始 Jacobian、近似右逆构造、范数/Lipschitz 界核验及每次完整 \(F\) 调用与 \(R\) 乘法都有实际费用。本文没有测量这些费用，没有宣称通信收益、多主机性能、训练统计保持或大模型历史权重可识别。

## 9. 来源与执行状态

[1] C. T. Kelley, *Iterative Methods for Linear and Nonlinear Equations*, Chapter 5, “Newton's Method”, pp. 71–94, SIAM, 1995，DOI [10.1137/1.9781611970944.ch5](https://doi.org/10.1137/1.9781611970944.ch5)。本次核读出版社页面的书目和公开 §5.1 预览；没有声称取得完整章节。

[2] C. T. Kelley, *Numerical methods for nonlinear equations*, Acta Numerica 27 (2018), 207–287，DOI [10.1017/S0962492917000113](https://doi.org/10.1017/S0962492917000113)。本次核读出版社书目与摘要；未取得或审阅付费全文。它提供经典固定点/非线性方程研究背景，不被当作本文所有延迟、误差及存储合同的直接引用来源。

本文所有具体估计均由第 1 节合同及自含证明导出。interval_verify 对延迟噪声界及其反例作了短独立符号核对，但尚未独立审阅此最终全文。0 数值执行、0 模拟、0 模型/数组、0 solver/资格、0 现有源修改、0 H/CI、0 commit/ref。仅生成本文、来源/状态元数据与未引用 Git tree。
