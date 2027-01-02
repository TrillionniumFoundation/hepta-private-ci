# 共享隐藏漂移下的匹配障碍、精确反例与正确反馈变量

日期：2027-01-02。状态：本稿已收到独立静态审阅，现按审阅补齐反例的风险约束范围和有界动作条件，待原审阅者确认修订。原 11118B 稿的 blob 为 `3c0fc639ef2599d59ec8a47e3462eed4d1e2be7b`。本文不使用新的数值实验来替代理论证明，也不把表示成 FBSDE 等同于获得解析最优解。

## 1. 问题与已有结果的关系

考虑已经固定的共享静态隐藏漂移模型：同一个隐藏变量 \(\Theta\in\{0,1\}\) 影响多个 cell 的漂移，扩散、reset、不应期及动作域在两种环境中相同。观察记录包含完整活动路径及可辨认的首达、reset 和不应期；执行动作对观察过滤可测。后验为 \(p_t=P(\Theta=1\mid\mathcal F_t^{\rm obs})\)。

[共享静态漂移观察推导](STATIC_DRIFT_OBSERVATION_ZH.md)给出了精确似然、分离生成元、共同 \(+U\) 的最小风险和按段首后验预付的条件期望预算。这里进一步回答：原已知参数模型满足的线性可解控制匹配，能否直接继承到包含后验的完整状态？

结论有三部分。一般隐藏漂移会破坏完整状态上的统一对数线性化；沿观察创新得到的 BSDE 鞅系数 \(Z\) 不再足以使用原来的点态线性公式恢复最优动作；这一差异可以用精确价值函数和严格 Jensen 不等式直接检验。该结论限定于这里的原动力学、观察过滤和费用，不排除特定支付的解析解、其他求解技术或带额外伴随变量的 FBSDE。

## 2. 分离动力学与匹配矩阵

取一个相位不变的活动开域，只列出其中 \(m\) 个活动 cell。等待年龄和累计计数继续是完整状态的一部分，但在本节的扩散块中没有额外 Brownian 分量。记

\[
\Delta\beta_i=\beta_i^1-\beta_i^0,\quad
\bar\beta_i(p)=(1-p)\beta_i^0+p\beta_i^1,\quad q=p(1-p),\quad D_i>0.
\]

在同一观察过滤的创新 Brownian motion \(I_i\) 下，分离系统为

\[
dX_i=(-\bar\beta_i(p)+u_i)dt+\sqrt{2D_i}\,dI_i,
\qquad
dp=-q\sum_{i=1}^{m}\frac{\Delta\beta_i}{\sqrt{2D_i}}\,dI_i. \tag{1}
\]

在后验方程中没有可直接施加的 \(u\,dt\) 项。已知动作已从观测似然中扣除；把已知动作再次作为后验漂移会改变过滤模型。动作仍可通过活动时钟和后续相位改变未来信息数量。

令分离状态为 \(z=(x,p)\)，则局部控制矩阵和扩散矩阵分别为

\[
B=\begin{pmatrix}I_m\\0\end{pmatrix},\qquad
G=\begin{pmatrix}
\operatorname{diag}(\sqrt{2D_i})\\
-q\bigl(\Delta\beta_i/\sqrt{2D_i}\bigr)_{i=1}^{m}
\end{pmatrix}.
\]

因此

\[
A=GG^\top=
\begin{pmatrix}
\operatorname{diag}(2D_i)&-q\Delta\beta\\
-q\Delta\beta^\top&q^2\displaystyle\sum_i\frac{\Delta\beta_i^2}{2D_i}
\end{pmatrix}. \tag{2}
\]

原已知参数控制费用为 \(\sum_i\lambda u_i^2/(4D_i)\)，即
\(R=\operatorname{diag}(\lambda/(2D_i))\)。对应

\[
\lambda BR^{-1}B^\top=
\begin{pmatrix}\operatorname{diag}(2D_i)&0\\0&0\end{pmatrix}. \tag{3}
\]

只要 \(0<p<1\) 且至少一个活动坐标的 \(\Delta\beta_i\ne0\)，(2) 的后验方差项严格为正，(3) 的同一项为零，故

\[
\boxed{A\ne\lambda BR^{-1}B^\top.} \tag{4}
\]

实际上，对任何作用在原物理动作上的正定二次费用矩阵 \(R\) 和任何常数 \(\lambda>0\)，矩阵 \(BR^{-1}B^\top\) 的后验行列仍为零。因此，仅调节物理动作的二次费用不能消除这个障碍。

## 3. 对数变换留下的确切项

先在无约束动作域上讨论，以隔离部分观察本身的作用。对光滑价值函数，HJB 的局部形式为

\[
V_t+\bar b\cdot\nabla V+\tfrac12 A:\nabla^2V+\ell
-\tfrac12\nabla V^\top BR^{-1}B^\top\nabla V=0.
\]

代入 \(V=-\lambda\log\Psi\)，\(\Psi>0\)，得到

\[
\Psi_t+\bar b\cdot\nabla\Psi+\tfrac12 A:\nabla^2\Psi
-\frac{\ell}{\lambda}\Psi
-\frac{\nabla\Psi^\top(A-\lambda BR^{-1}B^\top)\nabla\Psi}{2\Psi}=0. \tag{5}
\]

对本模型，最后一项具体为

\[
\boxed{
\frac{q\,\Psi_p}{\Psi}\sum_i\Delta\beta_i\Psi_{x_i}
-\frac{q^2\Psi_p^2}{2\Psi}\sum_i\frac{\Delta\beta_i^2}{2D_i}.
} \tag{6}
\]

只删除 \(\partial_{x_i p}\) 交叉生成元，或以 \(\bar\beta(p)\) 代入已知漂移公式，均不会得到原问题。要求对所有正测试函数统一消去二次项时，(4) 已经给出严格反证；选择某个特定支付使 \(\Psi_p=0\) 只能得到受限子问题。

若还保留 \([-U_i,U_i]\) 等真实动作约束，完成平方后另外出现距动作域的投影项。这个约束项不会恢复 (4) 所缺的矩阵匹配。固定 reset 和已知事件费用可以保持相应边界变换；它们也不能消除活动开域中的 (6)。

### 坐标变换不会修复矩阵不匹配

对局部可逆、足够光滑的状态坐标变换 \(\zeta=F(z)\)，令 \(J=DF\)。二阶协方差与控制二次型分别变成

\[
A'=JAJ^\top,\qquad
B'R^{-1}B'^\top=JBR^{-1}B^\top J^\top.
\]

Itô 修正进入一阶漂移，不改变这个比较。由于 \(J\) 可逆，
\(J(A-\lambda BR^{-1}B^\top)J^\top=0\) 当且仅当原差为零。因而将后验换成 log-odds 或换用另一组可逆坐标，不会自动恢复统一线性化。

## 4. 一个不需要数值求解的精确反例

保留相同过滤、物理系统和对称动作幅度域。取有限终点 \(T\)、常数 \(\kappa>0\)，令终端费用为 \(g(p_T)=\kappa p_T\)，其他状态费用及事件费用为零。这个支付为分析接口而新声明，不是此前优化面板的原 signed count/pair J；本反例也不承继此前面板的 \(\epsilon\)-overflow 风险约束或其他可能排除零动作的可行性条件。若另加约束，需要另外假设零动作满足全部约束，才能沿用下述价值等式。这里没有更改此前实验的 \(\epsilon\) 或宣称其原约束最优值等于 \(\kappa p\)。所考察费用为

\[
J(u)=\mathbb E\left[\kappa p_T+
\int_0^T\sum_{i\ {\rm active}}\frac{\lambda}{4D_i}u_i(t)^2dt\right]. \tag{7}
\]

每个允许的控制均使用自身正确的观察过滤和真实后验。由于后验是有界鞅，\(\mathbb E[p_T]=p_0\)。于是对任何具有有限控制费用的允许动作，

\[
J(u)\ge\kappa p_0,
\qquad J(0)=\kappa p_0,
\qquad \boxed{V(t,x,p,\text{phase},\text{count})=\kappa p.} \tag{8}
\]

这里零动作属于原对称有界动作域；等待时不产生控制费用。固定 reset 和不应期不改变鞅恒等式。任何令期望活动能量严格为正的控制，都会严格增加 (7)。

若错误地删除 (6)，再沿零动作的分离系统使用线性 Feynman–Kac 公式，就会得到

\[
\Psi_{\rm wrong}=\mathbb E^{0}\!\left[e^{-\kappa p_T/\lambda}\right],
\qquad V_{\rm wrong}=-\lambda\log\Psi_{\rm wrong}.
\]

假设零动作下终端后验非退化。由严格凸性和 \(\mathbb E^0p_T=p_0\)，

\[
\mathbb E^0e^{-\kappa p_T/\lambda}>e^{-\kappa p_0/\lambda},
\qquad\boxed{V_{\rm wrong}<\kappa p_0=V.} \tag{9}
\]

非退化的一个充分条件是：\(0<p_0<1\)、正时域、初始有正距离的活动 cell，且该 cell 的两环境漂移不同。连续路径在首达前有正活动时长，后验的二次变差

\[
\langle p\rangle_T=\int_0^T p_t^2(1-p_t)^2
\sum_{i\ {\rm active}}\frac{\Delta\beta_i^2}{2D_i}\,dt
\]

在这个条件下具有正期望，因此 \(\operatorname{Var}^{0}(p_T)>0\)。该论证仅要求正常的有限时域过滤模型，不要求从离散资格记录推断真实路径。

还可量化错误。函数 \(e^{-\kappa p/\lambda}\) 在 \([0,1]\) 的二阶导数至少为 \((\kappa/\lambda)^2e^{-\kappa/\lambda}\)。所以

\[
\kappa p_0-V_{\rm wrong}\ge
\lambda\log\left(1+\frac{\kappa^2}{2\lambda^2}
e^{\kappa(p_0-1)/\lambda}\operatorname{Var}^{0}(p_T)\right)>0. \tag{10}
\]

这是一项由模型不等价引起的严格偏差，不能通过提高浮点精度消除。将终端 \(p_T\) 换成真实隐藏支付 \(\mathbf1_{\{\Theta=1\}}\) 时，其观察条件期望相同，原风险中性价值仍是 \(\kappa p\)；不能未经推导把两个不同随机变量的指数矩互换。

## 5. BSDE 的 Z 与物理动作之间多出的项

沿分离状态，价值的鞅系数为

\[
Z_i=(G^\top\nabla V)_i
=\sqrt{2D_i}\,V_{x_i}
-\frac{q\Delta\beta_i}{\sqrt{2D_i}}V_p. \tag{11}
\]

原物理动作的无约束最优条件仍是

\[
u_i^*=-\frac{2D_i}{\lambda}V_{x_i}
=\boxed{-\frac{\sqrt{2D_i}}{\lambda}Z_i
-\frac{q\Delta\beta_i}{\lambda}V_p.} \tag{12}
\]

原已知参数公式只有第一项。在 (8) 的精确反例中，\(V_p=\kappa\)、\(V_{x_i}=0\)，而
\(Z_i=-q\Delta\beta_i\kappa/\sqrt{2D_i}\)。正确的 (12) 两项相消，给出 \(u_i^*=0\)。在无约束动作下，只保留第一项会在信息性活动坐标施加非零动作；若该坐标在正的活动时段存在，就增加 (7) 中的费用。

若动作域是 \([-U_i,U_i]\)，正确的有界公式为

\[
u_i^*=\Pi_{[-U_i,U_i]}\!\left(
-\frac{\sqrt{2D_i}}{\lambda}Z_i
-\frac{q\Delta\beta_i}{\lambda}V_p\right). \tag{13}
\]

应对两项之和投影。在反例中仍得到零动作。只保留第一项再投影要产生严格增费，还需要至少一个信息性活动坐标满足 \(U_i>0\)，并在正的活动时段使用该错误反馈。如果全部信息性活动坐标的 cap 都为零，投影后也为零，不能宣称这类退化动作域发生了严格增费。

在非退化点，不能用另一套仅依赖 \(Z\) 的统一点态映射解决这个缺失。取梯度增量

\[
v=\left(\frac{q\Delta\beta_1}{2D_1},\ldots,
\frac{q\Delta\beta_m}{2D_m},1\right)^\top.
\]

有 \(G^\top v=0\)，而 \(B^\top v\ne0\)。对允许局部光滑支付独立变化的整个问题类别，两个局部价值梯度可以产生相同 \(Z\) 而要求不同的无约束物理最优动作。故这一整个类别的统一点态控制表示需要额外的后验方向信息，例如解耦场导数 \(V_p\) 或等价的伴随变量。它不排除某个固定支付、固定策略可达流形的特殊消元，也不排除通过整个价值场及额外求解恢复该信息。

## 6. 对当前 HCSN 重构决定的直接影响

| 范围 | 本稿支持的处理 |
| --- | --- |
| 已知漂移、匹配二次费用、无约束控制 | 保留已有线性可解模块与原已知参数的 FBSDE 反馈式 |
| 共享隐藏漂移、共同物理观察 | 保留联合后验、交叉生成元及 \(V_p\) 信息；使用与原观察合同一致的求解器 |
| 有界动作与首达/reset/不应期 | 保留原动作域、物理边界、活动时钟和预算；分别验证实际策略 |
| 后验预付风险预算 | 使用已推导的条件期望预算；其可行性证明不依赖虚假的全状态线性化 |
| 特定支付的解析子问题 | 可单独求解并标明闭合范围；(8) 就是一个完整解析解 |
| 整个 foundation/RSI 重建 | 本稿不能推出全方位能力收益；真实信息、任务费用和设备消费者仍需各自验收 |

下一实现应当用 (8)、(11)、(12) 作为后验控制接口的精确合同测试：价值 \(\kappa p\)、零最优动作、非零创新 \(Z\) 与两项精确抵消必须同时成立。此测试不需要训练大模型或制造长时计算，也不替代真实任务表现评估。

## 7. 来源、原创范围与验证状态

统一对数线性化的已有条件见仓内 [FBSDE_MATCHING_CONDITION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6f052a4b649ed3e9326a2f02ba79b0a034264b/research/hcsn_fbsde_review_20261231/FBSDE_MATCHING_CONDITION_ZH.md)。共享过滤模型与 (1) 的来源是本研究线已经单独推导并发布的 STATIC_DRIFT_OBSERVATION_ZH.md，blob `2bec8b96b3eb07ee023b5097e51d05410a59f33a`。

Kappen (2005), *Linear Theory for Control of Nonlinear Stochastic Systems*, Physical Review Letters 95, 200201，给出匹配条件下的连续控制线性化；原期刊正文在作者机构网站可读：[正式刊出 PDF](https://www.snn.ru.nl/v2/serve.php?doc=PhysRevLett.95.200201.pdf)，[期刊 DOI](https://doi.org/10.1103/PhysRevLett.95.200201)。本稿只将这一已有原理用于 (2)–(4) 的核对；本文共享后验矩阵、精确支付反例及反馈修正由上述原模型逐式推导，不将它们归因于该论文，也不宣称对数变换的新颖性。

本稿新科学运行次数为零。后续静态审阅、代数合同核验和任何物理实验应分别登记；本稿不会关闭观察来源、设备执行或一般部分观察最优控制的 blocker。
