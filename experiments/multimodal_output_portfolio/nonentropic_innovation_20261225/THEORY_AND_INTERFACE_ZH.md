# 真实中间创新上的非熵递归：源审、条件与最小接线

状态：只读源审与前瞻接口推导，未运行新资格、媒体、模型或训练。本稿不修改已冻结研究，不把改变偏好函数当作相同评分下的生成收益。以下是有限随机差分 profile，不自动构成连续 BSDE 的收敛离散化。

## 1. 查重结果与增量

| 已直接读取的固定来源 | 已有内容 |
|---|---|
| [main recursive.rs][S1]，blob `e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d` | Q32 零噪声有限递归 `U[k]=clip(instant[k]+discount[k]*U[k+1])`、事件/范围/期限/身份准入；不是 learned FBSDE |
| [main coefficient_profile.rs][S2]，blob `6643f52aee0c689142323d967f976b76395c7c8b`；[NDU_FBSDE_SPEC][S3] | 明确鞅坐标、协方差、单位与 Z 转换；`Z Sigma=B`；不满足鞅表示时保留正交项。准入器不是条件律估计器 |
| [c114 finite_ndu.py][S4]，blob `8010cc2e8b3342cee4d745f7b94f7dde7c181909` | 二点 m/z；`f=alpha*tanh(y)+beta*tanh(z)+c`；隐式根、后继单调性、p/h/参数 VJP；有限合成控制 |
| [c114 recursive review][S5]，blob `2e306bc33051edd25d96ee89f4f703f878aef465` | 唯一性与比较的区别；隐式 `CE+h*g(y)`；一般递归误差不具有统一的 CE 单位系数 |
| [bff recursive profile][S6]，blob `fbed01af469a5bdef6dd1779b969741a924e6f6f`；[running cost][S7]，blob `948c4ce5573511a3fd564e72b0ec375ed497ba3b` | 仿射隐式 CE、风险时钟、非线性子矩幂、逐边成本与 shared-node adjoint |
| [StatefulPhaseMedia][S8] 与 [stateful actual][S9] | 真实 16-state sample-and-hold RK4 carry；四初始输出、两次 refinement、每次两个创新、实际 payload feedback；9 节点/73 叶。这不是 400-state QVI |

因此，m/z、隐式根、比较条件与局部 VJP 都不是本轮新发明。真正增量是把它们接到**真实公开结果分支、真实 carry 与冻结外部偏好合同**，补齐 target 条件律、可见信息合并、费用时点、完整信用与身份。

此前交接中“bff 已实现 cubic resolvent”没有定位到确切源码，已降为**未核实线索，不作事实引用**。下面 cubic 是声明的候选算子。若某旧材料定义逐结果先求 F、再取期望，`E[F(X)]` 也不等于这里的 `F(E[X]-risk)`；同一三次方程不意味着目标等价。

## 2. 可见信息：私有 sign 不是免费状态

H_k 包含已经拥有的 input memory、已执行动作、实际 payload cache、公开观测、预算/时钟以及有 owner 的完整物理态。actor 可以只读取已登记的压缩特征，但这只是受限策略类，不证明16坐标是充分统计量；critic 输入同样必须可见。

当前 head 创新 `xi in {-1,+1}` 是私有标签。给定已知模型、公开历史与动作，两个标签若产生不同的下一公开结果，可以由结果反辨，才可将对应二点增量视为下一期可见鞅增量。若 codec 将二者变成相同 payload/cache/state/history，应按**公开结果等价类**合并。单结果时取 z=0，不把隐藏 sign 送进 actor/critic。

不能只按压缩 readout 相同决定合并，缓存/历史仍可能影响未来质量；不同私有节点号也不证明公开历史不同。重标记 sign 不能改变偏好，下述偶风险函数对二点方向反号不敏感。soft 图的固定分支求导需要局部支持/结果区分不变；actual rounding/count16 的合并边界不是普通光滑点。actual 可重新分组精确评分，另用 soft 图提案，但不能混称实际梯度。

### Target 条件律仍是实质缺口

若干净目标 Y 部署不可见，`G(output,Y)` 未必是当前可见 filtration 的终端可测量量。须明确选择：外部 reward 在所有动作结束后揭示 Y，并登记额外终端信息步及条件积分；或规定可见终端条件均值/条件 CE，承认这是另一个合同。若 Y 已由公开输入确定，也须说明任务条件。

离线每样本知道 target 不等于部署状态知道 target。先固定 target 做非线性递归、再平均或 pooled CE，一般不同于在每个可见历史上先按真实条件律积分。正确的外层 pooled 权重不修复内层信息问题。现有8+8 development bank可以支持诚实命名的 fixed-scenario 目标，不证明所有可见历史上的条件 target/continuation 律覆盖，不能将 target-dependent Q 当部署 critic。

### 自生成反馈的条件信息边界

令 C 包含原始可见输入、已固定的模型参数、外部偏好合同和初始公开信息。假设推理随机性 U 在给定 C 时与隐藏目标 Y 条件独立，所有后续动作、内部状态、生成输出和自评历史 H 都由 C、U 以及此前生成结果可测地产生，没有新的外部观察。则 H 是 (C,U) 的可测函数，所以 Y 与 H 在给定 C 时条件独立：对任意有界可测函数 f，

\[
E[f(Y)\mid C,H]=E[f(Y)\mid C].
\]

证明只需按执行步归纳：初始状态由 C 决定；若前缀由 (C,U) 决定，下一策略、生成和公开codec也是如此，整个历史保持该可测性，再用条件独立与迭代期望即可。若加入真实外部测量、工具返回或reward揭示，前提不再成立，应显式登记其条件观察核。

这个命题不否定更多计算能够找到更好的输出或改善有限计算critic对同一条件律的近似。它区分新增外部信息与更充分地利用既有信息。若critic只看压缩encoder向量、后续却重新读取原始input memory，相对压缩向量的信息确实可能增加；那也不能把完整C下的posterior自动更新归因于自己生成的随机sign。

## 3. 条件矩与正交残差

动作 a 已选后，公开结果 j 有概率 p_j>0、后继可见值 v_j、可见创新 Delta M_j。要求 E[Delta M]=0，定义

\[
\Sigma=E[\Delta M\Delta M^\top],\quad m=E[v],\quad B=E[(v-m)\Delta M^\top],\quad z\Sigma=B.
\]

在准入的非退化坐标上稳定求解，不显式求逆。令 `nu_j=v_j-m-z Delta M_j`，则 E[nu]=0、E[nu Delta M]=0。非完备坐标下必须保留正交残差，不能将其藏进 z 或宣称 z 风险覆盖完整条件 law。[S3][S4]

最小二点 profile 固定等概率、`Delta M_±=±sqrt(h)`，于是

\[
m=(v_++v_-)/2,\quad z=(v_+-v_-)/(2\sqrt h),\quad\nu_\pm=0.\tag{1}
\]

h 是登记的**效用事件时钟**。若每次 refinement 取 h=1，不代表第二次 head 也执行四物理宏步；原 owner 只在第一次 refinement 后执行未来需要的 carry。固定幅度 head 创新也不因写成 ±sqrt(h) 就成为 Brownian Euler 近似。

## 4. 冻结神经 driver 的可检查候选族

\[
g_\phi(H,a,y,z)=r-\rho y-\kappa y^3-\psi(z),\quad
\psi(z)=\sum_{\ell=1}^L A_\ell\tanh^2(B_\ell z).\tag{2}
\]

规定 rho,kappa,A 非负，所有系数来自单独冻结、可追溯的外部 preference profile，或其有界光滑网络。sigmoid/tanh 参数化可给全域系数范围；phi 不进入生成器最大化器，不靠增大 r、降低风险权重或改变评分定义制造进步。

还须固定输入坐标/单位与外部偏好语义。仅冻结 phi 不防止可训练 latent 的任意重参数化改变分数。初始资格宜用固定系数或外生偏好/时钟；若读取随生成器变化的物理态，需明确既定状态依赖偏好并保留 state VJP。原 NDU 的主动偏好形成状态及费用不会由此自动实现。

定义

\[
y=m+h g_\phi(H,a,y,z),\quad
(1+h\rho)y+h\kappa y^3=m+hr-h\psi(z).\tag{3}
\]

**唯一性。** 左侧导数 `D=1+h*rho+3h*kappa*y²>=1+h*rho_min>0`，两端趋于正负无穷，故实数根唯一。这使用强单调性，不要求 cubic 在全实轴 Lipschitz，也不用假设 h L_y<1。根界为

\[
|y|\le(|m|+h|r|+h\sum A_\ell)/(1+h\rho_{min}).
\]

**比较。** 因 `max |2 tanh(t) sech²(t)|=4/(3sqrt(3))`，有

\[
|g_z|\le L_z:=\frac4{3\sqrt3}\sum A_{\ell,max}|B_{\ell,max}|,\quad
\partial_{v_\pm}y=\frac{1\pm\sqrt h\,g_z}{2D}.\tag{4}
\]

所以 `sqrt(h)*L_z<=1-epsilon` 足够保证严格比较；后继导数和为 `1/D<=1/(1+h*rho_min)`。一项、h=1、A<=1/4、|B|<=1 给界 `1/(3sqrt(3))<1`。这些界须预先给定，不能从训练成功倒推。

一般固定概率/固定坐标条件为

\[
\partial_{v_j}y=p_j[1+h\,g_z\Sigma^{-1}\Delta M_j]/D\ge0.\tag{5}
\]

小特征概率/近奇异 covariance 会收紧条件，不能直接推广二点界。tanh² 惩罚并非全局凸；本族未被证明是 coherent/monetary risk measure。cubic 下常数输出一般不保持原数值，而 entropic CE 对常数等于该常数，所以这不是更名旧 kappa。

## 5. Mean–variance 加 cubic 的限制与精确反例

若改为 `g=r-rho*y-kappa*y³-gamma*z²/2`，二点完整基给出

\[
(1+h\rho)y+h\kappa y^3=m+hr-\gamma\operatorname{Var}(v)/2.
\]

固定概率时后继导数分子为 `p_j[1-gamma*(v_j-m)]`。等概率二点、值域[L,U]上，`gamma*(U-L)<=2` 是比较充分条件；一般概率可取安全条件 `gamma*(U-L)<=1`。固定二点概率 p 的更精确条件为 `gamma*max(p,1-p)*|v_+-v_-|<=1`。

精确反例：p=1/2、gamma=3、rho=kappa=r=0，将 v_+ 从3/4提高到4/5，v_-=0不变。算子却从21/128降至4/25，下降13/3200。再套严格递增的 cubic resolvent 仍保留这个错误排序，不能修复比较性。

超过两结果时 `Var(v)=z Sigma z^T+E[nu²]`。仅惩罚 z 忽略正交风险；加入残差惩罚是另一个 driver 合同。两个条件矩不是任意非线性效用的充分统计。

## 6. 真实 VJP 与参数通道

固定支持下对(3)求总微分：

\[
D\,dy=dm+h g_z\,dz+h\,d g|_{y,z}+g\,dh.\tag{6}
\]

二点概率固定时 `dz/dh=-z/(2h)`，故 `dy/dh=(g-g_z*z/2)/D`；冻结 h 时不更新时长。若概率 p 可训练，必须像 c114 代码一样保留 `z=sqrt(p(1-p)/h)*(v_+-v_-)` 的概率归一化导数，不能只微分均值。

给定上游 cotangent b，后继按(4)传播。系数信用为

\[
\bar r=bh/D,\quad\bar\rho=-bhy/D,\quad\bar\kappa=-bhy^3/D,
\]
\[
\bar A_\ell=-bh\tanh^2(B_\ell z)/D,\quad
\bar B_\ell=-2bh A_\ell z\tanh(B_\ell z)\operatorname{sech}^2(B_\ell z)/D.\tag{7}
\]

冻结 phi 只是不更新其权重，**不表示 detach 其状态输入**。如果系数依赖状态，(7)仍穿过固定 preference 网络回到状态。第一版若只用外生固定系数，该通道按定义为零。

接线继续复用 `carry_torch`：终端四模态 decoder 质量、child actor、公开 feedback 的信用先在每个后继 state 相加；每次 `model.observe` 沿完整 F64 trace 回传，并累加 held input/projection/body。所有分支共享 stem/body/head，根 `model.begin` 的 encoder/initial carry 链只计一次，不能把分支 prefix 重新初始化。

若动作层仍用固定 `CE_eta(pi,Q)`，令 `rho_a=pi_a exp(-eta Q_a)/M`。当前 soft floor 是 `pi_a=e+c*s_a`、`s=softmax(logits)`、e=1/16、c=11/16；因此

\[
\partial_{logit_j}V=-\frac c\eta s_j\left[\frac{\rho_j}{\pi_j}-\sum_i s_i\frac{\rho_i}{\pi_i}\right].\tag{8}
\]

不能误套无 floor 的 `(pi-rho)/eta`。完整 autograd 已产生这个 score，不能再加一次。actual count16、argmax/rounding 没有由上述公式获得普通梯度。

## 7. 费用时点必须先登记

建议以当前 decision 前已付费的状态为边界，规定新合同：root 入场 c0 扣一次；STOP 值为当前四输出质量减 stop fee；第一次 refinement 为

\[
Q_a=-c_{1,a}+B_{h,H,a}(V_{child,+},V_{child,-}),
\]

第二次为 `-c2,a+B_h(G_+,G_-)`。c1覆盖该head/codec/copy与后续feedback/projection/carry/child actor；c2不含不存在的终端carry。memory setup/copy费用按既定事件另加一次。context根可固定 `CE4(V_root-c0)`。

这是完整局部收费的**新递归**。cubic 非现金平移等变，把费用全部搬到终端 `G-total_cost` 一般改变目标，不得同时调用旧完整 path_fee 再扣一次。应另报物理终端净回报的 root CE、模态质量和实际费用，避免把偏好变化混称交付收益。

随机费用必须与后继公开结果留在 joint kernel。能否移出共同成本取决于具体算子的平移/尺度性质；不能使用平均成本代替随机成本。

## 8. 误差与可见 critic：条件而非已有保证

固定 H,a、同一 driver，若 m/z 估计有**已经证明的统一界** epsilon_m/epsilon_z，求根残差至多 epsilon_F，则

\[
|\hat y-y|\le\frac{\epsilon_m+hL_z\epsilon_z+\epsilon_F}{1+h\rho_{min}}.\tag{9}
\]

有比较条件时，固定状态的 continuation 误差系数至多 `lambda=1/(1+h*rho_min)`；有限树局部数值/critic误差按这些系数沿路径累计。外层正风险 CE 的 sup-norm 系数为1。这是本耗散族的结论，不能推广给任意 NDU。

动作Q的统一误差若为delta，estimated greedy动作的本地真值损失至多2delta。相对固定baseline，两项误差分别为delta_a、delta_b；额外controller费c在同一当前值单位外扣时，只有

\[
\hat Q_a-\hat Q_b>c+\delta_a+\delta_b
\]

才给出保守正改进。若费用已在Q内，不重复扣c；若费用在隐式算子内，直接比较对应净Q。平均训练MSE不提供uniform delta。

拟合仍先固定child的可见策略，再收集parent实际continuation target。所需量是 `E[Vnext|visible H,a]`、`E[Vnext Delta M|visible H,a]` 与 covariance；通常不能每样本先求非线性根再平均。target/label只进入离线评分与监督目标；推理只调用可见状态critic及冻结driver。

## 9. 自由动作与真实物理风险

固定Q、无熵奖励或动作混合约束时 `max_pi CE_eta(pi,Q)=max_a Q_a`，由simplex顶点取得；count16 floor的自由表极点是一动作12份、其余各1份。共享actor不必实现自由表最优，不可删除score/state项。

这里即使动作确定，随后仍有两个真实输出结果。相同均值的安全 `(m,m)` 与风险 `(m-d,m+d)`，在A>0且Bd非零时，后者psi>0、隐式值严格更低。故风险偏好在确定性动作下仍有作用；这不同于无中间外生随机性的QVI动作彩票。它仍未证明自然模型收益、Merton闭式或全局神经最优。

## 10. 拟议 API 与后续资格范围

```python
public_kernel(state_owner, action, generated_events, visible_equivalence)
    # observed classes, exact probabilities, child identities; no targets
conditional_reward_law(external_profile, public_history, terminal_outputs)
    # explicit belief/terminal-revelation contract; never actor features
preference_coefficients(frozen_profile, admitted_visible_features, action)
    # r,rho,kappa,A,B and declared state VJP; not trainable scoring rules
implicit_backup(profile, observed_kernel, child_values, h, local_cost)
    # value,m,z,orthogonal residual,root bracket/residual,D,comparison margin
implicit_pullback(the_same_forward_identity, value_cotangent)
    # child values,visible state,profile sensitivity,local cost
```

先资格一个固定真实carry的合成树：公开双结果、codec合并结果、非零feedback；系数/actor/forward与target无关；完整参数/state VJP及遗漏z/feedback/actor的负对照；保留root残差、比较margin、支持身份与model SHA。必须包含上面的mean–variance精确失败例，不能只查成功配置。

这些资格尚未执行。source/driver/fee/filtration合同冻结并独立审阅后，才讨论新增训练。当前实质剩余项是可见历史上的条件target/continuation律及其误差，不是再换一个kappa。

有限状态 backward stochastic **difference** equation 可独立定义，见 Cohen–Elliott, *A general theory of Finite State Backward Stochastic Difference Equations*, Stochastic Processes and their Applications 120 (2010), 442–466，[DOI:10.1016/j.spa.2010.01.004](https://doi.org/10.1016/j.spa.2010.01.004)。一般过滤空间另见同作者 *Existence, uniqueness and comparisons for BSDEs in general spaces*, Annals of Probability 40(5) (2012), 2264–2297，[DOI:10.1214/11-AOP679](https://doi.org/10.1214/11-AOP679)。上式直接用有限求和/隐式求导，未自动借这些论文宣称实际Hepta或固定创新收敛到连续BSDE。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-ndu/src/recursive.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-ndu/src/coefficient_profile.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/learning/NDU_FBSDE_SPEC.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/conditional_bridge_20261219/discrete_recursive_20261220/finite_ndu.py
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_recursive_profile_20261223/recursive_profile.py
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_recursive_running_cost_20261223/RUNNING_COSTS_AND_ADJOINT_ZH.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_phase_media_20261223/stateful_phase_media.py
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_actual_20261223/stateful_actual.py
