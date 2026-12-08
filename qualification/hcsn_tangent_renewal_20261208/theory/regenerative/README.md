# 正扩散下的再生边界反馈：恒等反馈即可双稳

**瞬态后续已经完成：** 本文件的稳定性属于 stationary-response 标量控制器。把输入改成真实 population 首达通量后，快反馈可使两个外根失稳；慢反馈的线性谱充分证书、完整 reset/delay 响应及适用域见 `TRANSIENT_THEORY.md` 与 `TRANSIENT_RESULTS.md`。不可用本文件的标量不变区间替代完整瞬态模型的 gap 保持证明。

## 与现有仓库的增量关系

本次先检查 `research/hcsn-rollover-audit-20261206-2eed`、`research/hcsn-continuous-network-20261205-08cd`、`research/hcsn-free-boundary-validation-20261207-99105` 与 `research/hcsn-rollover-continuation-20261207-37ba` 的相关记录。现有 `qualification/hcsn_reset_identification_20261204/phase_followup/REPORT.zh.md` 与 `INDEPENDENT_REVIEW.md` 研究的是去除扩散后，原价反馈 force `H(x)` 的数值候选鞍结及条件瓶颈渐近。本目录保留正扩散、反射上端和确定 refractory 时间，构造不同的 stationary-rate 边界控制器。标准鞍结判据本身不被宣称为新的一般定理。

## 1. 模型与准确语义

固定边界 b 时，活动位置满足

\[
dY=\mu\,dt+\sqrt{2D}\,dW-d\Lambda^L,
\quad D>0,\quad b<a<L.
\]

在 b 吸收，等待确定时间 d>0 后返回固定绝对位置 a；上端 L 反射。令 T(a;b) 为从 a 开始的首达均值。其 backward PDE 为

\[
D T_{yy}+\mu T_y=-1,\qquad T(b;b)=0,\quad T_y(L;b)=0.
\]

解为

\[
T(a;b)=\frac{D}{\mu^2}
\left[e^{\mu(L-b)/D}-e^{\mu(L-a)/D}\right]
-\frac{a-b}{\mu}\quad(\mu\ne0),
\]

\[
T(a;b)=\frac{(L-b)^2-(L-a)^2}{2D}\quad(\mu=0).
\tag{1}
\]

由于区间有限且 D>0，首达均值有限。renewal theorem 给出固定边界的精确长期事件率

\[
\Phi(b)=\frac{1}{d+T(a;b)}.
\tag{2}
\]

以下额外引入神经控制器

\[
\tau_b\dot b=b_0+wS(\Phi(b))-b,
\qquad S(\rho)=\rho,\quad w\ge0,\quad\tau_b>0.
\tag{3}
\]

**S 是恒等函数，没有额外 sigmoid。** (3) 是新增建模选择，不是 He–Xiong 的金融自由边界方程。它每一时刻使用固定 b 下的 stationary response，因此是精确定义的标量控制器模型；不能把其稳定性直接归属于尚未平衡的扩散 population。完整瞬态模型的线性响应另见独立后续文件。

## 2. 正反馈方向与弱增益

在所有 mu 下，

\[
T_b=\frac{1-e^{\mu(L-b)/D}}{\mu}<0,
\qquad T_{bb}=\frac1D e^{\mu(L-b)/D}>0,
\]

零漂移取连续极限。因此

\[
\Phi'(b)=-\frac{T_b}{(d+T)^2}>0.
\]

边界提高使 reset 到边界的距离缩小、事件率增加；正 w 再次提高边界，确有正反馈。

在一个正向不变区间上，若 `M=sup Phi'(b)` 有限且 `wM<1`，则 (3) 的右侧导数最多为 `-(1-wM)/tau_b`。若两端漂移向内，存在唯一平衡点，并且任意两条轨道的距离按不低于该速率指数收缩。对整个 `(-infinity,a)`，上端向内条件为 `b0+w/d<a`；下端因 `Phi->0` 而自动向内。

平衡点 b* 的分支隐梯度是

\[
\frac{\partial b_*}{\partial b_0}
=\frac1{1-w\Phi'(b_*)},\qquad
\frac{\partial b_*}{\partial w}
=\frac{\Phi(b_*)}{1-w\Phi'(b_*)}.
\tag{4}
\]

弱增益使分母至少为 `1-wM>0`；靠近鞍结时分母趋零，光滑公式也会产生梯度病态。

## 3. 零漂移下的锐双稳态条件

设

\[
A=L-a>0,\quad z=L-b>A,\quad q=2Dd-A^2.
\]

由 (1)–(2) 精确得到

\[
\Phi(b)=\frac{2D}{z^2+q},\quad
\Phi'(b)=\frac{4Dz}{(z^2+q)^2},\quad
\Phi''(b)=\frac{4D(3z^2-q)}{(z^2+q)^3}.
\tag{5}
\]

由于 `z>A`，分母始终正。

### 不可能区域

如果 `Dd<=2A^2`，即 `q<=3A^2`，则 `Phi''>0` 于整个开域。控制器右侧为凸函数，至多有两个平衡点，至多一个可以稳定；因此恒等反馈不能产生两个稳定分支。只把边界提高、又没有足够的 refractory 饱和，不会自动得到合法双稳态。

### 可行区域与鞍结

如果

\[
\boxed{Dd>2(L-a)^2,}
\tag{6}
\]

则 `Phi'` 在内部 `z_c=sqrt(q/3)` 达到唯一峰值。对应临界 gain 与 cusp baseline 为

\[
w_c=\frac{4q^{3/2}}{3\sqrt3D},\qquad
b_{0,c}=L-\sqrt{3q}.
\tag{7}
\]

fold 参数曲线是

\[
w(z)=\frac{(z^2+q)^2}{4Dz},\quad
b_0(z)=L-\frac32z-\frac{q}{2z}.
\tag{8}
\]

取 `w_c<w<w(A)`，方程 `w(z)=w` 恰有两个 admissible 根 `A<z_-<z_c<z_+`。对 `H(b)=b-wPhi(b)`，低 b 的转折是严格局部极大，高 b 的转折是严格局部极小。记相应 baseline 为 `B_+>B_-`。当

\[
B_-<b_0<\min\{B_+,a-w/d\},
\tag{9}
\]

恰有三个 b<a 的平衡点，两端稳定、中间不稳定。该区间非空：在高 b 转折之后 `H'>0`，故 `H(a)>B_-`。对未除以 `tau_b` 的残差 `F=b0+wPhi(b)-b`，fold 上的 baseline 横截导数为 `F_b0=1`，二阶 b 导数 `F_bb=wPhi''` 非零，所以都是普通鞍结；ODE 右侧的对应导数均还需除以 `tau_b`。

由此，(6) 对“存在某个 admissible affine gain/baseline，使 (3) 有双稳态”既必要也充分。非线性来自首达均值几何和 refractory 周期，而不是另加的 sigmoid。

## 4. 全部用有理数可核验的例子

取

\[
\mu=0,\ D=1,\ L=1,\ a=9/10,\ d=351/200,
\quad b_0=-5/2,\ w=45/8,\tau_b=1.
\]

此时 `q=7/2`，控制器右侧精确因式分解为

\[
\dot b=
\frac{(z-1/2)(z-1)(z-2)}{z^2+7/2},\qquad z=1-b.
\tag{10}
\]

| 边界 b | 首达均值 T | stationary rate | 标量控制器线性化 | 标量稳定性 |
|---|---:|---:|---:|---|
| -1 | 399/200 | 4/15 | -1/5 | 稳定 |
| 0 | 99/200 | 4/9 | 1/9 | 不稳定 |
| 1/2 | 3/25 | 8/15 | -1/5 | 稳定 |

区间 `[-2,4/5]` 两端的漂移分别是 `2/5` 与 `-36/295`，故正向不变；整个区间 b<a，reset gap 严格正。两个稳定分支都有非零事件率，不把低率分支称为完全静默。

在固定 w 下，两 fold 的 baseline 数值为 `-2.519629525027892` 与 `-2.455970767432919`；二阶导数分别约 `-.6850085` 与 `.4065981`。它们支持参数缓慢扫动时的标量滞回结构，但本文没有把实际 population 的有限速度滞回轨迹当作已完成实验。

## 5. 同一完整 population 的三个 stationary laws

mu=0 时，对任一固定 b，活动密度为

\[
p_b(y)=\frac{\Phi(b)}D
\begin{cases}y-b,&b<y<a,\\a-b,&a\le y\le L,\end{cases}
\]

refractory 年龄密度在 `(0,d)` 上恒为 `Phi(b)`。它满足吸收边界、反射边界、a 处 reinjection 导数跳跃及总质量

\[
\int_b^L p_b(y)dy+d\Phi(b)=\Phi(b)[T(a;b)+d]=1.
\]

因此 (10) 的三个根也给出带 controller 的完整 population 方程的三个精确 stationary solutions。它们的**完整瞬态稳定性**尚不能由 (10) 的三个标量特征值决定。活动密度松弛、refractory 年龄输运和移动边界形状响应都会进入真正特征方程。

## 6. 与 HX 风险通道的映射

在对数坐标，HX 的内部 generator 为 `mu=r-delta-sigma^2/2, D=sigma^2/2`。本目录沿用首次到达结构，但增加反射上端、reset、refractory 与控制器。设同一反射模型的风险通道为

\[
h_s(y;b)=\mathbb E_y[e^{-s\tau_b}],\qquad
D h_s''+\mu h_s'-s h_s=0,
\quad h_s(b)=1,\ h_s'(L)=0.
\]

则 `T(a;b)=-partial_s h_s(a;b)|_{s=0}`，事件率为其再生周期倒数。mu=0 时更有

\[
h_s(y;b)=\frac{\cosh(\sqrt{s/D}(L-y))}
{\cosh(\sqrt{s/D}(L-b))}.
\]

这给出“风险升高—边界提高—首达加快”的严格算子联系；h 是首达风险，不是 vanilla put，Phi 是重复事件率，不是一次违约概率。原 HX equity/credit loss 若要加入此模型，必须按同一改变后的 generator 与边界重新求值。新增控制器不继承金融 smooth-fit 的最优性。

## 7. 实现、验证与复现

`stationary_boundary_feedback.py` 提供 mean-time 及其零漂移连续极限、导数、affine controller、精确 gain 判据、fold 与弱增益隐梯度。`verify_regenerative.py` 的 Fraction 检查独立验证有理数因式分解、三个根、线性化符号、不变区间与 stationary 质量。

另用独立 SciPy BVP 解 mean-time PDE，没有把解析均值代入求解器。在 mu 为 `-.7,-1e-8,0,1e-8,.4`，b 为 `-1,0,.5` 的 15 组组合上，最大均值差 `4.71e-14`。弱 gain `w=2,b0=-8/9` 的唯一根是 b=0，精确梯度为 `81/49` 与 `36/49`；独立重新求根有限差分误差分别为 `7.17e-11` 和 `1.21e-12`。

```bash
python verify_regenerative.py --output stationary_recheck.json
```

这只运行轻量数学验证与标量 ODE，不运行训练或真实神经数据实验。原记录保存在 `RESULTS.json`，stationary 文件身份保存在 `STATIONARY_MANIFEST.json`。真正瞬态线性响应及谱检验在后续独立文件中报告，不能根据本文件的标量结果预判其稳定性。
