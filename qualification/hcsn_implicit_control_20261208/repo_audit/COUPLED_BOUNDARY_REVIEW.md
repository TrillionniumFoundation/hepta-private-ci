# 独立复核：同generator联立层、24参数编译和moving-law接口

日期：2026-12-08。下述新组件分别完成了局部同时求解、条件参数编译和
指定边界轨迹下的population演化。它们的资格范围不同；不能把静态law
上的控制器结果描述成已经训练了整个时间演化网络。

## 同一步联立控制与adjoint

`math_work/coupled_boundary/layer.py`使用同一个新Brownian QVI合同，
`c_i=cmin_i+softplus(u_i)`，每cell只读自己的完整固定physical active/age law。
跨cell只经边界`b_j(u_j)`进入affine drive。C为continuation advantage，R为
另行声明source后的平滑risk-plus-event value。

正refractory给出全域导数界。C对cost的导数为`J_b−J_x`，age节点为
`J_b−exp(-r s)J_a`，均在`[0,1/(1-delta)]`；R的b导数由psi导数和再生分母
共同组成。两者在原子位于b时的一阶导数没有jump。

对非负Lipschitz矩阵
`A=diag(sum(abs(gain)*H))+abs(L)*boundary_H`，若存在正v满足
`Av≤kappa v`且kappa<1，则向量tanh映射在weighted infinity norm下收缩。
代码直接解`v=(I-A)^(-1)1`并验收v正、实际Av/v严格小于1，不只是计算一个
数值特征值后宣称安全。其同一步解唯一，矩阵`M=I-J_phi`可逆。

VJP源码正确地解`M.T lambda=seed`，`p=lambda*saturation_derivative`。
drive梯度p，gain梯度p乘当前own observables，link梯度`p_i b_j`。
minimum-cost梯度包含三个部分：own-value显式cost、跨边界`b_c*(L.T p+boundary_seed)`、
输出value的直接cost项。对law的ambient梯度也包含输出value直通项，实际扰动
应处于零质量和的simplex tangent。

weighted contraction只给weighted误差界。换成通常的infinity norm时，
`||M^-1||∞≤(max v/min v)/(1-kappa)`；v比例大仍可能带来梯度条件数问题。

## 本复核额外执行的停止分支覆盖

原六个联立资格case全部位于positive-gap区域。本复核将第三cell drive依次
置为−8、−12、−18，形成release-into-stopping分支，其余参数采用原fixture。
用独立oracle的标量边界root、first-cycle值和renewal重新求整个向量primal，
并检查drive/gain/link/minimum-cost/law五类方向，每类两个差分步。

| 独立检查 | 结果 |
|---|---:|
| 新release-stop联立cases | 3 |
| 方向×步长 | 30 |
| primal最大误差 | 1.5987e−14 |
| VJP方向最大误差 | 8.3217e−10 |

源码与逐例结果为`review_coupled_boundary.py`、`COUPLED_BOUNDARY_REVIEW.json`。
没有重复计入作者原来的180个方向步检验。

## 更紧的risk界

令`h=H(a)`、`d=1-delta h`、`D=1-delta(2h-h²)`，有

`R_b=2k[H(1-delta h²)-H²d]/D²`。

该关于H的凹二次式在`H*=(1-delta h²)/(2d)`取得最大，且H*在[1/2,1]。
乘上`|b_c|=r/(qd)`，得到

`|R_c|≤kr/(2qD²)[(1-delta h²)/d]²≤2kr/[q(1-delta)²]`。

这一界也已独立代数核对。它改善原来的三次分母保守界，但不改变primal
函数或VJP。age节点附加等待折现不会增大该界。`TightLayer`取新旧界之min
符合原实现语义；旧结果与旧源码保留，新的域扩展witness单独记录。

## 24个compact参数的条件编译

`compiler.py`的每个lower row为bias、两个raw-input权重、两own-value gain和
self-boundary link；每个upper row为bias、两own-value gain、self-boundary及
两个lower-boundary link。上层没有raw input或lower value旁路。

在给定完整law、输入与目标u以后，四行各形成线性等式。
逐行最小范数改变量的和给出整体Frobenius最小改变量。源码随后验收固定
weighted-row contraction域及edit budget；超域时拒绝当前候选，未声称
已经求出受约束QP最优解或证明所有可行编辑不存在。

资格数据中的source program从两个retention context的nullspace构造，
因此保留目标原先仍为其唯一固定点。八个新context和十二个fresh context
验证的是已知内部目标的实现；不是从外部任务标签生成最优神经表示。
上层design condition约`1.28e6`和`1.29e5`，因此无噪声目标恢复成功不代表
带噪目标下权重稳定，报告保留这一条件数是必要的。

本复核发现了一个实际数值缺陷：普通平方和norm对合法`1e200`改变量溢出，
造成有限budget错拒绝或返回infinite norm metadata。作者已改用stable hypot，
并增加有限residual/norm与lstsq异常拒绝，旧源码/结果留在其history。
独立复跑四行bias各`1e200`的反例，现正确返回总norm`2e200`，在`1e201`或
无限budget下均接受。`COUPLED_COMPILER_NORM_REVIEW.json`保留当前源码hash。
该极大幅度API修复不改变正常资格context的数值结果。

## Moving-law守恒与接口抽核

`math_work/moving_boundary/law.py`用`y=x-b(t)`，active漂移为`mu-b_dot`。
内部face flux逐项抵消，active出口、age队列和右侧escape ledger共同守恒。
恢复位置用固定physical `a`形成margin `a-b(t)`；若其不为正，release立即
再计一次事件并进入age起点。正tau保证这不产生Zeno。

半cell Dirichlet出口扩散率`2D/dx²`、最大outgoing rate
`3D/dx²+|mu-b_dot|/dx`及对应CFL一致。队列Courant数为1，事件、释放均在
声明的一阶时间离散下处理。`analytic_oracle.py`的constant-wall多事件分布
利用独立first-hit Laplace transform的distance可加性；refractory概率为
`E N(t)-E N(t-tau)`，没有复用FV更新器。这里只做源码与数学抽核，未重复
作者四网格实验或把初始失败网格伪装成通过。

Torch迁移时需保留两个事实：upwind的`max(v,0)`在零漂移有导数kink，
reset的分段线性grid插值跨cell面也有kink；可以对离散映射做几乎处处adjoint，
但不能因C/R为C1而把整个FV实现称全域C1。

另外，固定physical-law联立层求导时保持x不变。若接moving-grid状态，
求候选边界期间必须区分旧physical support与新边界坐标，不能把rho保持
不动却随candidate b平移physical support。明确采用当前状态obs→target b→
boundary ODE→transport的显式时序，是另一种可验证架构；它不应挪用这里
固定physical-law联立层的唯一性定理。

## 后续C1 moving-law域补充

`math_work/moving_boundary_c1`新增了另一份独立实现，未改写此前upwind记录。
它采用mu=−.5、sigma=.25、a=.2、tau=.1、b和target b均在[−.45,−.05]，
`b_dot=1.5*(target-b)`。因此relative drift属于[−1.1,.1]。
以h=.05、dt=.0125、8个age格点，有D=.03125、Peclet≤1.76；
中心rates `D/h²±v/(2h)`最小为1.5，Dirichlet kill为25，最坏outgoing
rate为48.5，对应CFL=.60625。上述是整个声明域的界，不是只检查若干轨迹。

新reset deposition为cardinal cubic B3，全格点求值，不再用floor索引切换
线性两点权重。B3在0、1、2接点的函数、一阶和二阶导数相接；单位分割与
一阶矩重生成立。reset gap在[.25,.65]，四点支持始终位于网格内部。
cost逆映射在此b域严格单调且取正值。故此前指出的upwind/线性deposit kink
在这个新限定域内确已消除。

B3也引入每次deposition方差h²/3；有限h的reset是数值近似，不是精确点reset。
该方差随网格细化消失，与独立first-passage/renewal refinement验证一致。
本复核仅审数学域与代码，并未重复作者三层网格实验或预先断言未来Torch
实现会保持同一映射。
