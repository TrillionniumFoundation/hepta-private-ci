# 同一生成元下的初等闭式价值与风险双通道

本目录给出 `../NONLINEAR_GENERATOR_RESET.md` 中生成元一致的 reset/free-boundary 构造的一个**零漂移初等闭式子类**。已有一般非线性漂移结论通过 BVP 求解；这里无需运行时 BVP 就能计算价值、首达风险、renewal count 和所需形状导数，并可直接编译目标边界对应的 reset 成本。

它提供完整人口动力学的解析读出，不替代人口的活动密度、不应期年龄或历史。`../population_operator/` 仍承载实际状态和数值时间演化；`../guarded_feedback/` 提供合法边界与局部网络谱条件。没有把这三个不同层次拼成任意网络的闭式解或全局训练定理。

## 1. 模型、价值与严格适用域

固定 `D>0,r>0,d>0`、固定反射端 `L`、固定绝对 reset `a<L` 和 running reward

\[
 g(y)=y-c,\qquad \mathcal L=D\partial_{yy}.
\]

活动状态在上端 L 反射，在被选定的发放/干预边界 b 吸收；每次事件支付成本 K，随后经过无 running reward 的确定不应期 d，再回到 a。要求 `b<a`。折现率 r 是价值/risk resolvent 的参数，没有把它悄悄加入实际扩散生成元作为额外 leak。

对固定 b 与匹配的 K，最优活跃价值满足

\[
 DU''-rU+(y-c)=0\quad (b<y<L),
 \qquad U'(L)=0,
\]
\[
 U(b)=-K+e^{-rd}U(a),\qquad U'(b)=0.
\tag{D1}
\]

reset 的 value matching 一般是非零的 continuation value；不能套用没有 reset 的零值破产边界。

## 2. 初等解析公式及独立推导

设

\[
 k=\sqrt{r/D},\quad Z=L-b,\quad z=L-y,
 \quad t=\tanh(kZ/2),\quad s=e^{-rd}.
\]

先只施加两端 Neumann 条件。PDE 的特解为 `(y-c)/r`，齐次解是 `cosh(kz)`、`sinh(kz)` 的组合。上端反射确定 sinh 系数为 `1/(rk)`，下端 smooth fit 确定 cosh 系数为 `-t/(rk)`，得到

\[
 \boxed{U_b(y)=\frac{y-c}{r}
      +\frac{\sinh(kz)-t\cosh(kz)}{rk}
 =\frac{y-c}{r}
      +\frac{\sinh(k(z-Z/2))}{rk\cosh(kZ/2)}.}
\tag{D2}
\]

空间导数可写成

\[
 U_b'(y)=\frac1r\left[
 1-\frac{\cosh(k(y-(b+L)/2))}{\cosh(kZ/2)}\right].
\]

因此 `U'(b)=U'(L)=0`，且在 `(b,L)` 严格有 `U'>0`。定义 call-like continuation advantage

\[
 \boxed{C_b(y)=U_b(y)-U_b(b)\ge0.}
\tag{D3}
\]

它满足 `C(b)=C'(b)=0`。这里 call-like 描述的是 continuation 相对干预的价值结构，并不宣称它是原金融模型的同一只 call 合约。

同一扩散的折现首达变换为

\[
 \boxed{h_b(y)=\mathbb E_y e^{-r\tau_b}
 =\frac{\cosh(kz)}{\cosh(kZ)}.}
\tag{D4}
\]

它满足 `D h''-r h=0,h(b)=1,h'(L)=0`。这是折现首达量；本有限反射区间内，最终到达边界的概率本身为 1，所以不把 h 误称为无折现的最终违约概率。

令 `rho_b=1-s h_b(a)>0`。把相同 reset 与不应期包含进风险算子，有

\[
 N_b(y)=h_b(y)[1+sN_b(a)]
 \quad\Longrightarrow\quad
 \boxed{N_b(y)=\frac{h_b(y)}{\rho_b}.}
\tag{D5}
\]

N 是包含首个事件的折现累计发放次数。由 `rho_b>=1-s>0`，固定正 r,d 下它有限；`r->0` 时重复事件的折现总数可以发散，这与有界的 h 是不同的语义。

## 3. 直接边界到成本编译与 QVI

对指定 admissible b，直接定义

\[
 \boxed{K(b)=sU_b(a)-U_b(b).}
\tag{D6}
\]

此时 (D1) 的 value matching 与 smooth fit 同时成立。实现默认要求编译出的 K 为正。若 `c>=L`，running reward 在活动区间非正，Neumann resolvent 给出 `U_b<0`；又有 `C_b(a)>0`，所以

\[
 K(b)=C_b(a)+(s-1)U_b(a)>0.
\]

对更一般的 c，公式仍可计算，但某些目标会给出非正成本；默认 compiler 会拒绝超出正成本模型的目标。

定义 stopping extension

\[
 V(y)=\begin{cases}U_b(b),&y\le b,\\U_b(y),&b<y\le L.\end{cases}
\]

干预算子为 `M V=-K+sV(a)=U_b(b)`。活动区间满足 PDE，且 `V-MV=C>=0`。停止区间有

\[
 (\mathcal L-r)V+g(y)=y-c-rU_b(b)
 \le b-c-rU_b(b)=-D U_b''(b)<0,
\]

其中 `U_b''(b)=k tanh(kZ/2)/r>0`。于是

\[
 \max\{(\mathcal L-r)V+g,\;MV-V\}=0,
\tag{D7}
\]

并且上端反射条件成立。V 在边界 C1，smooth fit 消去 Itô–Tanaka 的局部时间项。V 有界，正折现使终端项消失；每次事件后的正不应期排除事件积聚，且折现成本和有限。标准停时验证直接表明：对这个固定成本 `K(b)` 的单粒子问题，阈值策略达到 V，其他 admissible 干预策略的价值不超过 V。这是本明确单粒子最优 reset 问题的验证，不是自洽 population/network 的全局最优性结论。

### 成本映射严格单调

记

\[
 A_b=\frac{\cosh(kZ)}{r[\cosh(kZ)+1]},\qquad
 \kappa_b=k\tanh(kZ).
\]

在固定 physical y 下，直接微分得到

\[
 \partial_bU_b(y)=A_bh_b(y),\quad
 \partial_bC_b(y)=A_b[h_b(y)-1],\quad
 \partial_bh_b(y)=\kappa_b h_b(y).
\tag{D8}
\]

由于移动端点的 `U_y(b)` 为零，

\[
 \boxed{K'(b)=-A_b\rho_b<0,\qquad
 \frac{db}{dK}=-\frac1{A_b\rho_b}.}
\tag{D9}
\]

目标 b 可以一次编译成 K，并在给定 admissible bracket 中唯一反解。此操作解决的是指定目标边界的成本配置；它不自动确定数据任务所需的边界、表示或网络权重。

这个最优 reset 的 `b(K)` 映射与再生控制器的 `b=b0+w Phi(b)` 是不同的边界方程。前者在本子类中严格单调；后者可以有双稳态和 fold。不能把前者的单调性当作后者不存在梯度病态的证明。

## 4. 价值—风险的精确敏感度关系

沿匹配成本的最优边界 family `b=b(K)`，(D8) 与 (D9) 给出

\[
 \boxed{\frac{dU_{b(K)}(y)}{dK}
    =-\frac{h_b(y)}{\rho_b}=-N_b(y).}
\tag{D10}
\]

因此 renewal-risk 通道 N 恰好是同一生成元最优价值对每次发放成本的负敏感度。这比给一个价格函数任意指定“panic force”有明确得多的数学含义。continuation advantage 还满足

\[
 \frac{dC_{b(K)}(y)}{dK}
    =\frac{1-h_b(y)}{\rho_b}=N_b(b)-N_b(y).
\]

数值复验对 K 作正负编辑，**重新用非局部 reset BVP 求 smooth-fit 边界与价值**，而不是只在原闭式导数之间做恒等式比较。

### 固定成本和匹配成本 family 不能混用

若成本 K 固定，却任选另一个固定阈值 b，其真实 policy value 为

\[
 V_b^K(y)=U_b(y)+\frac{K(b)-K}{\rho_b}h_b(y).
\tag{D11}
\]

它通常不再有 `V_y(b)=0`。本实现的 `db` 是匹配 family `K=K(b)` 的形状导数；它不是固定 K policy value 的阈值偏导。例如在最优点 `K=K(b)`，固定 K 的 policy value 对阈值的一阶导数为零，而匹配 family 的 `partial_b U=A h` 一般非零。

## 5. 物理坐标、ALE 坐标与 mass readout 梯度

其余固定 physical-y 导数为

\[
 h_y=-kh\tanh(kz),\quad
 N_y=h_y/\rho_b,\quad
 \boxed{N_b=\kappa_b h/\rho_b^2.}
\tag{D12}
\]

对固定 reference cell site `x in[0,1]`，

\[
 y=b+(L-b)x,\qquad \frac{dy}{db}=1-x.
\]

任一通道 `F in{U,C,h,N}` 的总导数为

\[
 \boxed{F_{b,\mathrm{ALE}}=F_b+(1-x)F_y,\qquad
        F_x=(L-b)F_y.}
\tag{D13}
\]

给定活动 cell masses `m_k`，读出是

\[
 R_F=\sum_km_k F(b,y_k),
\]

其 JVP 包含全部三项

\[
 \delta R_F=\sum_k\delta m_kF_k
 +\delta b\sum_km_kF_{b,\mathrm{ALE},k}
 +\sum_km_kF_{x,k}\delta x_k.
\tag{D14}
\]

这里是**未归一化的活动质量期望**。不额外乘 dx，不除以活动质量，不暗中把 refractory bin mass 混入活动读出。人口状态中的 age bins 仍影响未来动力学。若需要完整状态的 value/risk 期望，refractory age `xi` 应另用 `exp[-r(d-xi)]U_b(a)` 或 `exp[-r(d-xi)]N_b(a)`，并明确已经支付的事件成本记账；本 API 没有假装默认完成这一步。

后接 guard 时，`delta b=m(b)delta q`。当前接口**不提供 D/r/c/a/d 的参数梯度**；连接真实学习任务时这些参数必须固定，或另外补齐所有相应读出导数。仅有 population solver 的 D 梯度而遗漏读出对 D 的梯度不是完整 BP。

## 6. 移动边界时仅为 frozen-family 解析读出

固定 b 且成本配为 K(b) 时，以上是同一实际生成元的精确价值和风险函数。对于 `b=b(t)`，把它们逐时评估为 `U_{b(t)}(y)` 是一种解析 feature/readout family。

真正非平稳未来价值需要满足

\[
 u_t+Du_{yy}-ru+g=0,
 \quad
 u(t,b(t))=-K(t)+e^{-rd}u(t+d,a).
\]

代入冻结函数会出现明确的残差

\[
 \partial_t U_{b(t)}(y)=\dot b(t)A_{b(t)}h_{b(t)}(y),
\]

而未来 reset 项使用的是 `u(t+d,a)`，一般也不同于当前 frozen `U_{b(t)}(a)`。所以当前闭式读出不被宣布为真实非平稳的未来价值。若保持固定 K，它还必须先区分 (D11) 的固定成本 policy value。

同样，若把 C 或 U 的梯度加进实际扩散 drift，当下生成元已改变，这些原零漂移公式就不再解决新的 value equation。本组合实现保持物理 generator 不变，把解析通道用于读出、可微计算和规定目标的成本编译。

## 7. 稳定数值与接口

实现避免直接形成大的 cosh/sinh。以 `v=k(y-b)`、`w=k(L-y)`、`theta=k(L-b)` 为例，

\[
 \frac{\sinh(k(z-Z/2))}{\cosh(kZ/2)}
 =\frac{e^{-v}-e^{-w}}{1+e^{-\theta}},
\quad
 h=e^{-v}\frac{1+e^{-2w}}{1+e^{-2\theta}}.
\]

近 smooth-fit 边界时，C 与 `h-1` 使用去掉一阶抵消的表达式和小参数级数；小 theta 的 U 使用中心化公式。renewal 分母用 `-expm1(-rd+log h(a))`，成本用 `C(a)+expm1(-rd)U(a)`，避免低折现下巨大价值的相减。风险的极小尾值可能到达浮点下溢范围；数值验证是明确网格上的误差检查，不是所有浮点输入的形式化精度证明。

`analytic_channels.py` 的固定参数类为 `Parameters(D,r,c,L,a,d)`。

```python
from analytic_channels import Parameters, evaluate_ale, mass_readout

p = Parameters(D=1., r=.3, c=1., L=1., a=.9, d=1.755)
# b has shape [batch, units]; x has shape [cells].
op = evaluate_ale(b[..., None], x, p)
C, h = op['C'], op['h']
dC_db_total = op['db_ale']['C']
dh_db_total = op['db_ale']['h']
features = mass_readout(b, x, active_cell_masses, p, channels=('C', 'h'))
```

`evaluate(b,y,p)` 返回 channels、固定 physical-y 的 `db`、`dy`、`dyy` 及 K/K_db；`evaluate_ale` 添加总 `db_ale` 和 `dx`。`mass_readout_jvp` 包含 mass、boundary 和可选 reference-site 切向。broadcast 支持 `[batch,units,cells]`。每个 Parameters 使用一个固定 D；若各单元 D 不同，应分别调用或显式组织多个参数实例。

`compile_boundary` 一次给 K(b) 和 `db/dK`，`solve_boundary_for_cost` 在指定 bracket 中反解。为了验证，`verify_channels.py` 还从独立非局部 reset BVP 重解边界；生产读出没有这项 BVP 成本。

复现：

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python verify_channels.py --output channels_recheck.json
```

## 8. 实现组合和剩余限制

当前可执行组合是：完整 population density/age 状态，guarded q/b 控制器，直接 boundary 跨层传输，C/h 或 C/N 的同生成元解析读出，以及贯穿数值时间演化与读出的 BP。双通道闭式计算省去了这些静态读出的运行时 BVP，但没有消除人口状态的维度、时间演化成本或训练目标本身。

本目录闭合固定子类的解析算子、准确形状导数、目标边界直接成本编译和实际接口；不证明任意时变边界的未来 value 闭式解、有限维精确状态闭合、全局网络适定性、跨分岔全局可微性或大模型训练优势。
