# 联合可预测参数场 NDU 编辑：独立数学审查

2026-12-30。审查者：rollover_theory。仅作数学静审和标准库身份核验；科学求值、资格执行、模型前向、oracle、拟合、训练、原生调用与参数写入均为 0。未修改被审稿或任何冻结源码、协议、结果。

## 1. 身份与结论

已完整审读 [NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md](NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md)：20,014 B，431 行，30 个编号公式，SHA256：

2c74fca409f01dd55f3592db691b4b277f2adba01b5f03d9aecb956fbcb9f1d6

**没有发现必须修正的数学项。** 在稿件明确的基准唯一弱 law、固定可逆噪声矩阵、原始 canonical 可预测有界特征和共同逐路径能量上界条件下，联合参数族、C2 导数、随机二次变差界与有限 NDU 编辑条件成立。

这是对完整联合路径的换测度推导，没有假设不同 cell 的边际独立，没有用均值闭合代替联合分布。它也没有给出联合 payoff 梯度的解析求值器，不能据此宣称实际网络梯度或真实 checkpoint 收益已闭合。

## 2. canonical 模型与双向换测度

固定连续联合路径 X、初值 x0、可逆 Sigma 及有限时间窗，漂移为 b0(t,X)+Psi(t,X)theta。b0、Psi 是同一个原始 canonical 可预测泛函，参数改变其输入路径的分布，不额外改写泛函。

稿件没有只凭参数线性就假设 SDE 适定。它先要求基准非爆炸弱 law 唯一，并给出 Xi=Sigma^{-1}Psi 有界与

\[
\Gamma(X)=\int_0^T\Xi^T\Xi\,dt\preceq\overline G
\]

的共同逐路径上界。该上界覆盖所有比较 law，而不是从某个样本路径或单一基点经验 Gram 推出。

在基准 law 下，

\[
L_\theta=\exp(\theta^TZ^0-\theta^T\Gamma\theta/2),
\quad Z^0=\int_0^T\Xi^T\,dW^0.
\]

Novikov 由确定上界 exp(theta^T overlineG theta/2) 满足，因而 EL_theta=1，且 L_theta 严格正。换测度后的 W^theta=W^0−integral Xi theta dt 是 Brownian，正确生成所需漂移。所有有限参数点与基准 law 等价。

唯一性也不能省略：从任何同类 theta 弱解用 −Xi theta 的反向随机指数转回基准。共同能量界再次给 Novikov；基准 law 唯一，Sigma 可逆使 Brownian 可由 X 和漂移重建，固定 canonical 密度随之确定原 law。该论证得到唯一弱 law，不承诺强解或同一噪声下路径逐点唯一。

若白化 b0 也有界可预测，稿件以固定 Brownian law 为基准的双向构造可给出一个具体充分类；否则仍需独立建立基准适定性。这一分层正确。

## 3. 固定 reset 映射与模型范围

reset／不应期通过已定义、Borel、因果且无未处理歧义的固定映射 R(X) 进入 payoff 和可预测特征。读取过去或合适左极限可以保留可预测性；同时触界和跨 cell 事件必须已有固定因果规则。正不应期只帮助控制事件数量，不替代整个映射的良定义证明。

连续潜在驱动 X 可以在不应期继续存在，由 R 忽略相应增量。但把 X 本身改成停噪的退化扩散或跳跃 reset 坐标，会改变当前固定可逆扩散合同；稿件明确要求另建表示或换测度证明，没有把这些不同模型自动归入本定理。

完整 n_x 维联合 law 保留 Sigma 的相关噪声、b0 的耦合和 Psi 的跨 cell 历史反馈。该模型不要求各 cell 独立，也没有假装一个 cell 的首达闭式能自动组合出完整联合网络 law。

## 4. 同版本 score、随机 Q 与可微性

使用同一组 Z0、Gamma，当前基点 score 可写成

\[
Z_\delta^\theta=\delta^TZ^0-\delta^T\Gamma\theta,
\quad Q_{\delta,\gamma}=\delta^T\Gamma\gamma.
\]

因此

\[
dP_{\theta+\delta}/dP_\theta
=\exp(Z_\delta^\theta-Q_\delta/2),\qquad
Z_\delta^{\theta+\eta\gamma}
=Z_\delta^\theta-\eta Q_{\delta,\gamma}.
\]

Gamma 是同一个路径泛函，改变 law 时分布变化，但没有显式参数导数。稿件没有将不同 law 下互不协调的随机积分版本拼成一个形式公式。

有界二次变差给所有确定线性组合 v^TZ0 的指数矩上界。有限维中 exp(c||Z0||) 可由有限个线性指数项控制，乘固定次数多项式仍可积。Gamma 有确定范数界，所以任意参数紧集上 L_theta 及其前两阶导数有统一可积支配：

\[
\nabla L_\theta=L_\theta Z^\theta,\qquad
\nabla^2L_\theta=L_\theta(Z^\theta(Z^\theta)^T-\Gamma).
\]

由此有界固定 payoff 的期望及双副本期望为 C2。这个证明不要求单条 spike 路径或 reset 程序可逐点微分，也没有对前向误差界求导。

## 5. 不可把随机 Q 当成条件 Gaussian 方差

稿件用 Brownian 在首出区间时刻停止的例子说明：Z=W_{T∧tau}、Q=T∧tau 时，在 tau<T 部分 Z 只取 ±1，给定 Q 不具有 N(0,Q) 分布。integrand 1_{t≤tau} 有界、适应且左连续，因而可预测；例子的合同成立。

该例只是反驳条件 Gaussian 的错误推断，不声称已经数值反驳任何特定常数不等式。后续推导正确放弃了直接套用 4phi(1)Q 的步骤。

在当前 law 下，Itô 等距给

\[
E Z_\delta=0,\quad E Z_\delta^2=E Q_\delta\le e_\delta,
\quad e_\delta=\delta^T\overline G\delta.
\]

直接利用非负项，

\[
E|Z_\delta^2-Q_\delta|
\le E(Z_\delta^2+Q_\delta)
=2E Q_\delta\le2e_\delta.
\]

中心化固定收益 Y∈[A,B]，R=B−A 后，确得

\[
|Dm[\delta]|\le(R/2)\sqrt{e_\delta},\qquad
|D^2m[\delta,\delta]|\le R e_\delta.
\]

混合 Hessian 的减项必须是随机 Q_delta,gamma，稿件完整保留。e_delta=0 时等距使 score 为零，没有退化方向除零问题。

## 6. 双副本复制的是完整网络

方差表示用两份独立的完整联合网络，而不是把不同 cell 当成独立副本。每份内部的所有相关性仍在同一个 P_theta 中。

D=(Y1−Y2)²/2 的路径范围是 [0,R²/2]。联合 score 和 S 的二次变差是 Q1+Q2，因此

\[
E S_\delta^2=E(Q_\delta^{(1)}+Q_\delta^{(2)})
\le2e_\delta,
\]

\[
E|S_\delta^2-(Q_\delta^{(1)}+Q_\delta^{(2)})|
\le4e_\delta.
\]

将 D 中心化为 D−R²/4 后，

\[
|Dv[\delta]|\le R^2\sqrt{e_\delta}/(2\sqrt2),\qquad
|D^2v[\delta,\delta]|\le R^2e_\delta.
\]

这不要求 score 与 Q 独立。总体方差的 v≤R²/4 也没有被误用成 D 的路径上界。

## 7. NDU 常数、白化与有限编辑

原风险复合仍包含正的 Dv⊗Dv 项；隐式效用包含负的 DF⊗DF 项。逐项代入上述界，得到

\[
L_F=R/2+\lambda R^2/(4\sqrt2),
\]

\[
B_F^{\rm joint}=R+\lambda R^2/2+\lambda R^4/32,
\]

\[
B_U^{\rm joint}
=B_F^{\rm joint}/(\kappa-\varepsilon)
+\varepsilon L_F^2/(\kappa-\varepsilon)^3.
\]

三项系数、符号和设计值代入均核对成立。它们比确定 Gaussian 情形保守，稿件没有继续沿用 phi(1) 系数。

overlineG 已包含 Sigma^{-1} 白化。因此 Hessian 界为 B_joint overlineG，Taylor 系数为 B_joint/2；不能再次除以 sigma²。稿件公式保持这一身份。

指定线性响应的代数最优解最小化 delta^T overlineG delta，即**确定上界能量**。若 overlineG 很松，它不一定最小化真实 E_theta Q_delta；稿件明确没有把两者混同。沿整条线段的统一曲率给有限正 F 增益，并以 kappa+epsilon 为分母给正 U 增益下界。

半正定 overlineG 的核方向使 Q_z=Z_z=0，从密度比得 law 沿该方向恒定，精确梯度消去该核。反过来，保守上界矩阵正定不能证明真实参数化或某个 payoff 可辨识。伪逆、盒和保护条件的范围亦已正确保留。

## 8. 实际梯度、写入与尚未闭合的项

包含门使用真实联合目标梯度区间、实际解码增量、白化上界能量和实际盒／保护，保留量化导致的线性失配。它不假设名义最优方向写入后仍精确满足响应等式。相对同一基点的增益可消去基值，独立绝对目标则仍须根与基值误差。

本稿只证明联合 score 期望存在及曲率有界，没有提供这些联合期望的解析值或严格求值器。不能用单 cell 首达梯度、离散边际近似或一条已观察特征轨迹的冻结结果代替真实联合梯度包含。

特征作为固定路径泛函而随机取值，确实允许状态反馈的分布随参数改变；这不是冻结一条随机轨迹并忽略其分布导数。若特征泛函、payoff、噪声、reset、任务概率或 encoder 在编辑中另有显式变化，则需要新增导数与 law 合同。

数学结论可以按固定身份发布。真实 checkpoint 收益映射、联合梯度的有效包含、数值编辑和训练优势仍未由本稿完成。本独审没有将这些缺口升级为已执行成功。
