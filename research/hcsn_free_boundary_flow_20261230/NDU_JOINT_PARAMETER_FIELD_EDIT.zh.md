# 有限相关 cell 的联合路径参数场与 NDU 有限编辑

2026-12-30。本文只作数学推导；科学求值、资格执行、模型前向、训练与 checkpoint 编辑均为 **0**。本文不修改任何已冻结源码、协议、实验或旧理论稿。

## 1. 结论和新增合同

对有限维联合 canonical 路径、固定可逆噪声矩阵、冻结且有界的可预测漂移特征，本文在明确的弱解 law 条件下建立共享权重的 C2 目标与有限 NDU 增益界。允许不同 cell 通过整个过去路径耦合，不将联合 law 分解为独立边际，也不以边际均值闭合代替联合分布。

收益 \(Y\in[A,B]\) 是同一个固定路径泛函，\(R=B-A\)。记 \(m=E_\theta Y\)、\(v=\operatorname{Var}_\theta Y\)，仍使用

\[
F=m-\lambda(\sqrt{1+v}-1),\qquad
\mathcal H(U)=\kappa U+\varepsilon\log\cosh U=F,
\]

\[
\lambda\ge0,\qquad\kappa>\varepsilon\ge0.
\tag{1}
\]

新增的充分常数为

\[
L_F=\frac R2+\frac{\lambda R^2}{4\sqrt2},\qquad
B_F^{\rm joint}=R+\frac{\lambda R^2}{2}+\frac{\lambda R^4}{32},
\]

\[
B_U^{\rm joint}=
\frac{B_F^{\rm joint}}{\kappa-\varepsilon}
 +\frac{\varepsilon L_F^2}{(\kappa-\varepsilon)^3}.
\tag{2}
\]

这些是对随机二次变差成立的较保守全局界。不能直接复用确定特征 Gaussian 推导中的 \(\varphi(1)\) 常数。

本文承接 [NDU_CONTINUOUS_DRIFT_EDIT.zh.md](NDU_CONTINUOUS_DRIFT_EDIT.zh.md)（21,174 B，SHA256 `9b50e8d9e5d7b4f08542dd9927d1aeccf649e4cfd481bde650a2735c5458154a`）与 [NDU_FINITE_INPUT_DRIFT_EDIT.zh.md](NDU_FINITE_INPUT_DRIFT_EDIT.zh.md)（16,882 B，SHA256 `7c55acf5336a00a2aea12953603a1c3070f6196b25040104a11b9e0748188b7e`）。前两稿在各输入下使用确定特征；本稿允许冻结的特征泛函随随机路径取不同值，因此重新证明 score、Hessian 与光滑性。

## 2. 联合路径、存在唯一 law 与固定 reset

固定 \(T>0\)、有限 cell 路径维数 \(n_x\)、参数维数 \(d\)、初值 \(x_0\in\mathbb R^{n_x}\) 和可逆矩阵 \(\Sigma\in\mathbb R^{n_x\times n_x}\)。在 \(\Omega=C([0,T],\mathbb R^{n_x})\) 上取坐标过程 X 及其自然滤过，按所用 law 作通常增广。W 是 n_x 维标准 Brownian；X 的噪声协方差为 \(\Sigma\Sigma^T\)，不要求 cell 坐标独立。

漂移写为

\[
dX_t=b_\theta(t,X)\,dt+\Sigma\,dW_t^\theta,
\qquad
b_\theta(t,\omega)=b_0(t,\omega)+\Psi(t,\omega)\theta.
\tag{3}
\]

这里 \(b_0\) 和 \(\Psi\) 是相对于原始 canonical 滤过可预测的非前瞻路径泛函，\(\Psi\) 取 \(n_x\times d\) 矩阵值。它们在全部编辑点保持为**同一个泛函**。可以读取其他 cell 的过去、固定记忆状态或固定 reset 读出；不允许在编辑过程中额外改变泛函本身。

使用以下充分条件，而不是仅凭“漂移线性于参数”宣布 SDE 已适定：

1. 基准方程 \(\theta=0\) 在所述 canonical 空间上存在非爆炸弱解，并在这一非爆炸弱解类中具有唯一 law \(P_0\)。\(b_0(t,X)\) 的时间积分在该类中有意义。
2. \(\Xi(t,\omega)=\Sigma^{-1}\Psi(t,\omega)\) 可预测且统一有界。另给一个固定确定半正定矩阵 \(\overline G\)，对共同 canonical 路径域内所有 \(\omega\) 和所有 \(\delta\in\mathbb R^d\) 逐路径满足式(4)，同时覆盖所有待比较的 law。
3. 初值、\(\Sigma\)、噪声维数、时间窗、费用、目标和下述 reset／不应期映射均固定。收益是同一个有界 Borel 泛函，不含参数的额外显式依赖。

第二项的确定控制为

\[
\Gamma(\omega)=\int_0^T \Xi(t,\omega)^T\Xi(t,\omega)\,dt
\preceq\overline G,
\qquad
Q_\delta(\omega)=\delta^T\Gamma(\omega)\delta
\le e_\delta:=\delta^T\overline G\delta.
\tag{4}
\]

例如 \(\|\Xi(t,\omega)\|_{\rm op}\le L\) 给出 \(\overline G=TL^2I\)。更紧的共同矩阵界也可使用，但其逐路径有效性须单独证明；有限样本的最大值不是这种界。

**\(\overline G\) 已包含噪声白化 \(\Sigma^{-1}\)**。它是随机路径能量的确定上界矩阵，不一定等于某个期望 Gram。若退化到标量确定特征与 \(\Sigma=\sigma I\)，才可取物理 Gram 除以 \(\sigma^2\)。后文的余项系数不再额外除以 \(\sigma^2\)。

条件 1 可以通过一个更具体的充分类满足：若 \(\Sigma^{-1}b_0\) 也统一有界且可预测，以固定初值的 \(\Sigma\) Brownian law 为基准作双向 Girsanov 即可构造唯一弱 law。本文不由这个条件声称强解或路径逐点唯一。若 \(b_0\) 不属于该类，则须另外提供条件 1，不能用本稿的收益界代替基准适定性证明。

固定 reset／不应期在本稿中的直接接口，是一个已定义、Borel 可测、因果的映射 \(\mathcal R(X)\)，把连续联合驱动路径映为可观测 cell 状态与 spike 历史。Y 可读取 \(\mathcal R(X)\)，\(\Psi(t,X)\) 可读取其中合适的过去或左极限，使之保持可预测。阈值、reset 位置、恢复规则和不应期不随当前权重编辑改变。

映射必须在共同路径域上定义且无未处理的爆炸／歧义；若有同时触界或跨 cell 事件，应固定其因果处理规则。正的不应期可控制事件数，但不单独替代整个耦合映射的定义。本文未证明某个实际 cell 实现已经满足这些条件。

连续 X 可以在不应期仍保留潜在驱动路径，由 \(\mathcal R\) 忽略暂不使用的增量。如果把 X 改为不应期完全停噪或含 reset 跳跃的物理坐标，则式(3)的固定可逆扩散合同不再自动成立；必须另建相应的 canonical 驱动表示或证明该跳跃／退化扩散 law 的换测度条件，不能直接套用本稿。

## 3. 双向 Girsanov 构造整个参数族

在基准 law 下，由可逆 \(\Sigma\) 可从 X 重建 Brownian：

\[
W_t^0=\Sigma^{-1}\left(X_t-x_0-\int_0^t b_0(s,X)\,ds\right).
\]

\[
Z^0=\int_0^T \Xi(t,X)^T\,dW_t^0\in\mathbb R^d,
\qquad
L_\theta=
\exp\!\left(\theta^TZ^0-\tfrac12\theta^T\Gamma\theta\right).
\tag{5}
\]

式(4)给

\[
E_0\exp\!\left(\tfrac12\int_0^T\|\Xi(t,X)\theta\|^2dt\right)
\le \exp(e_\theta/2)<\infty.
\tag{6}
\]

因此 Novikov 条件成立，随机指数为真 martingale，\(E_0L_\theta=1\)。定义 \(dP_\theta=L_\theta dP_0\)。在 \(P_\theta\) 下，

\[
W_t^\theta=W_t^0-\int_0^t\Xi(s,X)\theta\,ds
\tag{7}
\]

是 Brownian，代回基准方程得到式(3)。\(L_\theta>0\)，故全部有限参数点与 \(P_0\) 等价；基准路径上的非爆炸和固定映射的良定义也在新 law 下保留。

反过来，任一满足条件 1 所述非爆炸类的 \(\theta\) 弱解，可用漂移 \(-\Xi\theta\) 的随机指数转回基准方程。式(4)同样保证其 Novikov 条件。基准 law 唯一，且 Brownian 可由 X 重建，反向密度也是固定 canonical 泛函；故转回后的 law 必为 \(P_0\)，原 law 必为式(5)定义的 \(P_\theta\)。这证明各参数点的唯一弱 law，而不要求强解唯一。

这一构造作用于完整 n_x 维联合路径。\(\Sigma\) 的相关结构、\(b_0\) 的耦合和 \(\Psi\) 的跨 cell 反馈全部留在联合 law 中，没有使用 cell 边际独立假设。

## 4. 随机二次变差、基点 score 与 C2 性

在当前基点 \(\theta\)，对确定参数方向 \(\delta,\gamma\) 定义

\[
Z_\delta^\theta
 =\int_0^T\langle\Xi(t,X)\delta,dW_t^\theta\rangle
 =\delta^TZ^0-\delta^T\Gamma\theta,
\qquad Q_{\delta,\gamma}=\delta^T\Gamma\gamma.
\tag{8}
\]

\(Q_\delta=Q_{\delta,\delta}\) 一般随机。它和 \(\Gamma\) 都是固定的 canonical 路径泛函，随 law 改变分布，但没有额外的显式参数依赖。有限步换测度及 score 的基点变化为

\[
\frac{dP_{\theta+\delta}}{dP_\theta}
 =\exp(Z_\delta^\theta-Q_\delta/2),
\qquad
Z_\delta^{\theta+\eta\gamma}
 =Z_\delta^\theta-\eta Q_{\delta,\gamma}.
\tag{9}
\]

这些身份可从同一组 \(Z^0,\Gamma\) 代数定义所有参数点的版本，避免把不同 law 下的随机积分版本随意拼接。

对任意确定 v 和实数 t，由有界二次变差的指数 martingale，

\[
E_0\exp\!\left(t v^TZ^0-\tfrac12t^2v^T\Gamma v\right)=1,
\qquad
E_0e^{t v^TZ^0}\le
 \exp\!\left(\tfrac12t^2v^T\overline Gv\right).
\tag{10}
\]

所以基准 score 向量具有足够的指数矩，虽不一定是 Gaussian。有限维下 \(e^{c\|Z^0\|}\) 可由有限个线性指数项控制，因此对每个有限 c 可积；再乘固定次数多项式也可积。

令 \(Z^\theta=Z^0-\Gamma\theta\)。直接微分密度得到

\[
\nabla_\theta L_\theta=L_\theta Z^\theta,
\qquad
\nabla_\theta^2L_\theta
 =L_\theta\bigl(Z^\theta(Z^\theta)^T-\Gamma\bigr).
\tag{11}
\]

在任意参数紧集上，\(\Gamma\preceq\overline G\) 给确定范数界，而密度及其一、二阶导数由 \(e^{c\|Z^0\|}\) 乘固定多项式统一支配。式(10)使该支配可积。因此，对任意有界固定 Y，\(E_\theta Y\) 可逐项微分两次，导数连续；双副本的有界收益也满足同一论证。这给有限维 C2 性，而不是假设可对某个不光滑单路径 spike 程序直接求导。

## 5. 为什么这里不沿用 Gaussian 的特殊常数

可预测随机 integrand 的积分，并不一般满足“给定自身二次变差后为 \(N(0,Q)\)”。一个纯数学例子是标准 Brownian 在

\[
\tau=\inf\{t:|W_t|=1\},\qquad
Z=W_{T\wedge\tau},\qquad Q=T\wedge\tau
\tag{12}
\]

处停止。其 integrand \(1_{\{t\le\tau\}}\) 有界且可预测。发生 \(\tau<T\) 时，Z 仅取 \(-1,+1\)；给定这部分 Q 后并不是非退化的中心 Gaussian。这个例子只否定上述条件 Gaussian 假设，不把它当作某个具体常数不等式已失败的数值实验。

因此，确定特征时用到的 \(E|Z^2-e|=4\varphi(1)e\) 不能在本稿直接把 e 换成随机 Q 后套用。下面使用 martingale 的均值、等距和非负二次变差来获得较保守界；没有假设 score 与 Q 独立。

## 6. 固定联合 payoff 的均值界

令 \(m(\theta)=E_\theta Y\)。由式(11)，完整导数为

\[
Dm_\theta[\delta]=E_\theta[YZ_\delta^\theta],
\qquad
D^2m_\theta[\delta,\gamma]
 =E_\theta\left[Y\left(Z_\delta^\theta Z_\gamma^\theta
 -Q_{\delta,\gamma}\right)\right].
\tag{13}
\]

score 与二阶 score 在当前 law 下的均值为零。特别地，Itô 等距给

\[
E_\theta Z_\delta^\theta=0,
\qquad E_\theta (Z_\delta^\theta)^2=E_\theta Q_\delta\le e_\delta,
\]

\[
E_\theta\left|(Z_\delta^\theta)^2-Q_\delta\right|
\le E_\theta\bigl[(Z_\delta^\theta)^2+Q_\delta\bigr]
=2E_\theta Q_\delta\le2e_\delta.
\tag{14}
\]

把 Y 中心化为 \(Y-(A+B)/2\)，得到

\[
\boxed{|Dm_\theta[\delta]|\le\frac R2\sqrt{e_\delta},
\qquad |D^2m_\theta[\delta,\delta]|\le R e_\delta.}
\tag{15}
\]

这些界不需要 Y 非负、单路径可微或 payoff 与 score 独立。\(e_\delta=0\) 时由等距 score 恒为零，两个界直接成立。

## 7. 两份完整联合网络的独立副本

为了表示联合 payoff 方差，取**两个完整联合路径** \(X^{(1)},X^{(2)}\) 独立服从同一个当前 \(P_\theta\)，定义

\[
D=\frac{(Y(X^{(1)})-Y(X^{(2)}))^2}{2},
\qquad 0\le D\le R^2/2,
\qquad v=E_{\theta\otimes\theta}D.
\tag{16}
\]

每一份路径内部仍包含全部 cell 相关性和反馈。这里仅为方差恒等式独立复制整个网络，不是把不同 cell 当成独立样本。

记 \(S_\delta=Z_\delta^{(1)}+Z_\delta^{(2)}\)、\(Q^{\oplus}_{\delta,\gamma}=Q^{(1)}_{\delta,\gamma}+Q^{(2)}_{\delta,\gamma}\)。独立性及等距给

\[
E S_\delta=0,\qquad
E S_\delta^2=E Q^{\oplus}_\delta\le2e_\delta,
\qquad Q^{\oplus}_\delta\ge0.
\]

\[
Dv[\delta]=E[D S_\delta],\qquad
D^2v[\delta,\gamma]
 =E\left[D\left(S_\delta S_\gamma
 -Q^{\oplus}_{\delta,\gamma}\right)\right].
\tag{17}
\]

对角二阶 score 的均值为零，且
\(E|S_\delta^2-Q^{\oplus}_\delta|\le2E Q^{\oplus}_\delta\le4e_\delta\)。把 D 中心化为 \(D-R^2/4\)，得到

\[
\boxed{|Dv[\delta]|\le
 \frac{R^2}{4}\sqrt{2e_\delta}
 =\frac{R^2}{2\sqrt2}\sqrt{e_\delta},}
\]

\[
\boxed{|D^2v[\delta,\delta]|\le
 \frac{R^2}{4}\,4e_\delta=R^2e_\delta.}
\tag{18}
\]

随机 \(Q^{\oplus}\) 与 score 可以相关；证明没有用条件 Gaussian 分布。收益整体有界仍给 \(0\le v\le R^2/4\)，但双副本路径泛函 D 的上界是 \(R^2/2\)，两者不能混用。

## 8. 原 NDU 的完整复合与全局界

固定同一个 payoff 和 profile。原 F 的一、二阶链式法则为

\[
DF=Dm-\frac{\lambda}{2\sqrt{1+v}}Dv,
\]

\[
D^2F=D^2m-\frac{\lambda}{2\sqrt{1+v}}D^2v
 +\frac{\lambda}{4(1+v)^{3/2}}Dv\otimes Dv.
\tag{19}
\]

最后一个外积项带正号。由 \(v\ge0\)、式(15)和式(18)，

\[
|DF[\delta]|\le
 \left(\frac R2+\frac{\lambda R^2}{4\sqrt2}\right)\sqrt{e_\delta},
\]

\[
|D^2F[\delta,\delta]|\le
 \left(R+\frac{\lambda R^2}{2}
 +\frac{\lambda}{4}\left(\frac{R^2}{2\sqrt2}\right)^2\right)e_\delta
=B_F^{\rm joint}e_\delta.
\tag{20}
\]

这证明式(2)中 \(L_F,B_F^{\rm joint}\)。没有对某个前向误差上界求导，也没有将关于固定收益向量的凹性迁移为关于参数场权重的凹性。

由 \(\kappa>\varepsilon\ge0\)，\(\mathcal H\) 严格递增且映满 \(\mathbb R\)，有唯一全局光滑逆。记 \(s=\mathcal H'(U)=\kappa+\varepsilon\tanh U\)，则

\[
DU=DF/s,
\qquad D^2U=D^2F/s
 -\frac{\varepsilon\operatorname{sech}^2U}{s^3}DF\otimes DF.
\]

\[
|DU[\delta]|\le\frac{L_F}{\kappa-\varepsilon}\sqrt{e_\delta},
\qquad
|D^2U[\delta,\delta]|\le B_U^{\rm joint}e_\delta.
\tag{21}
\]

隐式变换的外积项是负的；用于绝对值控制时由 \(0\le\varepsilon\operatorname{sech}^2U\le\varepsilon\) 得式(2)。因此在每个参数点，

\[
-B_F^{\rm joint}\overline G\preceq\nabla^2F
 \preceq B_F^{\rm joint}\overline G,
\qquad
-B_U^{\rm joint}\overline G\preceq\nabla^2U
 \preceq B_U^{\rm joint}\overline G.
\tag{22}
\]

这些是两侧界，不声称 F/U 全局凹。若 \(R=0\)，同一个 payoff 恒定，所有导数均为零；\(R>0\) 仍不保证某个权重方向具有正梯度。

仓库原 profile 的设计系数 \(\lambda=1/10,\kappa=51/50,\varepsilon=1/200\) 在本合同中对应

\[
B_F^{\rm joint}=R+R^2/20+R^4/320,
\qquad
B_U^{\rm joint}=\frac{200}{203}B_F^{\rm joint}
 +\frac{40000}{203^3}L_F^2.
\tag{23}
\]

\(L_F=R/2+R^2/(40\sqrt2)\) 不变。以上只是精确实数设计值代入；绑定原浮点 profile 时仍需使用其真实位型系数和有效舍入控制，不能将十进制设计分数冒充相同 binary64 输入。

## 9. 有限步增益与最小上界能量

令真实基点梯度 \(g_F=\nabla F(\theta)\)。式(22)沿参数线段积分给

\[
|F(\theta+\delta)-F(\theta)-g_F^T\delta|
\le\frac{B_F^{\rm joint}}2\delta^T\overline G\delta.
\tag{24}
\]

对 U 用 \(g_U,B_U^{\rm joint}\) 得同样的式子。由于 \(\overline G\) 已经白化，此处没有另一个 \(\sigma^{-2}\) 因子。全局界在整条线段成立；若某个工程实现只验证了受限参数域，则该线段必须留在已证明的域内。

若 \(\overline G\) 正定且 \(g_F\ne0\)，对指定正线性响应 \(d_F>0\)，

\[
D_F=g_F^T\overline G^{-1}g_F,
\qquad
\delta_*=
 \frac{d_F\overline G^{-1}g_F}{D_F},
\qquad e_* =\delta_*^T\overline G\delta_*=d_F^2/D_F.
\tag{25}
\]

这是满足 \(g_F^T\delta=d_F\) 的唯一最小**确定上界能量**解。\(\overline G\) 若是松的路径上界，式(25)不一定最小化真实 \(E_\theta Q_\delta\)，也不等于最优真实 NDU 增益。

如果 \(0<\eta<1\) 且 \(B_F^{\rm joint}e_*/2\le\eta d_F\)，则

\[
\Delta F\ge(1-\eta)d_F>0,
\qquad
\Delta U\ge\frac{(1-\eta)d_F}{\kappa+\varepsilon}>0.
\tag{26}
\]

这里使用 \(\mathcal H'\le\kappa+\varepsilon\) 将正 F 增益变为正 U 增益，不需要先对 U 做数值根求解才能提出这一充分条件。

若 \(\overline G\) 半正定，对任意 \(z\in\ker\overline G\)，式(4)与等距给 \(Q_z=Z_z^\theta=0\)，因此

\[
P_{\theta+tz}=P_\theta\quad\text{对全部有限实数 }t,
\qquad
g_F,g_U\perp\ker\overline G.
\tag{27}
\]

可以在值域上用伪逆，得到一个最小上界能量代表；加核向量可能产生同能量解。由于 \(\overline G\) 可能保守，其核未必刻画全部真实不可辨识方向，不能据正定性就断言 payoff 或整个实际参数化已经可辨识。

实际盒与保护条件仍需另加。二维正定矩阵可使用 [BOX_CONSTRAINED_DRIFT_EDIT.zh.md](BOX_CONSTRAINED_DRIFT_EDIT.zh.md) 的直线交段投影，将其中 G 换为当前白化上界矩阵；必须使用受盒约束后的真实上界能量。半正定时不能照搬唯一性结论。某个无约束方向或伪逆代表出盒，不证明整个线性目标在盒内不可达。

若要求精确保护 \(C\delta=0\)，应在允许子空间内解约化问题。保护漂移线性分量、保护参数字节和保护某个随机任务收益是不同条件，不能仅由 \(C\delta=0\) 的形式宣称所有任务均不变。

## 10. 实际增量、梯度包含与严格有限步门

设取得同一联合目标真实基点梯度的包含 \(g_{F,j}\in I_j\)。从实际父参数与写入后参数解码出 \(\delta_{\rm app}\)，并向外计算

\[
I_{\rm lin}\supseteq\sum_j\delta_{{\rm app},j}I_j,
\qquad
\overline e\ge\delta_{\rm app}^T\overline G\delta_{\rm app}\ge0,
\qquad \overline c\ge B_F^{\rm joint}/2.
\tag{28}
\]

则

\[
L_{\rm gain}=\inf I_{\rm lin}-\overline c\,\overline e>0
\quad\Longrightarrow\quad
\Delta U\ge L_{\rm gain}/(\kappa+\varepsilon)>0.
\tag{29}
\]

若目标是相对真实基点的 F 响应 \(d_F\)，有

\[
|\Delta F-d_F|\le
 \max|I_{\rm lin}-d_F|+\overline c\,\overline e.
\tag{30}
\]

还须核对实际盒、父参数身份、固定目标与路径模型，以及任何精确保护。实际量化后的增量不必满足名义线性等式；式(28)—(30)保留该残差。零实际增量不构成非零收益，连续小步可行性也不保证固定格点上存在任意小的非零步。

相对增益中的真实基值代数消去；若改成一个独立绝对 U 目标，则基值与根的包含误差必须另计。原浮点 root 残差或 quad 误差估计不自动提供这种包含。条件概率置信区间也不能不附条件地改成确定性包含界。

本稿只证明所需的 score 期望存在及其曲率有界，**没有给出这些联合期望或真实梯度的解析闭式／严格求值器**。一个 cell 的首达解析式不会自动计算带相关噪声、记忆与反馈的完整网络 payoff 期望。梯度区间 \(I_j\) 的获取仍是独立任务，不能用旧单 cell 梯度或有限状态边际近似冒充。

## 11. 对参数场编辑的适用范围

本稿允许“固定特征泛函，随机状态输入”：例如固定的有界 Call/Put 读出和固定因果状态映射进入每个 cell 的漂移，再由共享权重线性组合。其状态随着参数编辑改变分布，但泛函本身不改；这正是式(8)—(13)捕获的测度变化。它不同于前两稿的确定时间特征，也不同于把已观察到的一条随机特征轨迹固定后假装其分布不变。

为了实际套用，仍须逐项建立：共同 canonical 模型与唯一弱 law、噪声矩阵身份、可预测特征和逐路径能量上界、固定且有界的原 payoff、reset／不应期映射，以及真实梯度和实际存储增量的有效包含。若物理网络采用不同的扩散、跳跃模型、未冻结 encoder、显式参数相关的 payoff，或需要新的输入概率，则不能不补证明而继续使用本稿常数。

联合 score 已保留所有相关 cell。它不要求独立边际 closure，也没有据此推出边际算子的某种闭式可组合性。有限概率状态闭环、真实随机路径网络和硬件上的参数字节替换各自仍有不同的身份与验证合同。

本文的提案使用真实梯度信息，但不要求该信息一定来自 BP 或梯度下降。能否解析获得或低成本严格包含联合梯度、能否保持原 speech/image checkpoint 收益身份、以及是否获得实际训练优势，本文都未完成。这里得到的是在明确条件下有效的有限权重编辑方法及误差界，不是已执行的网络训练或知识注入。
