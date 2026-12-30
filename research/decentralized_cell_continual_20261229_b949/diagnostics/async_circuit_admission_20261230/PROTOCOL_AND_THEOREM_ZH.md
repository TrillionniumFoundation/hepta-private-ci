# 有界异步 Cell 组合：从计算误差到实际效用验收

状态：PROSPECTIVE_SOURCE_ONLY。本文在任何新控制执行前冻结。它沿用既有固定参考 Circuit 定理，新增移动参考的时标界，并把数值误差、实际路由、固定 law 的根效用和费用接到同一验收顺序。本文不把合成控制记为训练、真实用户效果、生产采用或结算。

## 1. 固定源、已有结论与本轮增量

工程基线为 hepta-private-ci@1cb9cb0182a39277d2969f8a238c09103f89ffe4。数学补充读取 main@31c959d1f5e25e6bd8399aba1e321dad7fbd489d。SOURCE_SCOPE.json 保存具体文件与 Git blob。

- 既有 circuit_theory/THEOREMS_ZH.md 已证明共同乘积域、共同加权范数、读取延迟 D、滑动公平性 B 下的固定点、静态扰动半径与 D+B 槽衰减。本稿不把这些重复称为新发现。
- Law V2 区分实际生成 law \(P_\theta\)、预测器 \(Q_\phi\) 与完整策略 \(\pi\)，已有固定 law 的区间传播和严格增益门。
- coupled_policy_regret 的新递推利用相同策略动作下的共同 law，收紧 \(V^*-V^\pi\) 的上界；收紧这个上界本身不等于改进 \(V^\pi\)。
- 本轮新增内容是：目标固定点缓慢移动时显式保留延迟和未更新时间的漂移费用；把该误差界送到实际 router 的 action 与 uncertainty 两个门；把局部编辑、组合稳定、策略真实增益和有用工作费用分开验收。所有推导均为有限维、有条件结论。

全文用 \(q\) 表示计算图的压缩系数，用 \(C_0=(1+\rho-\lambda)^{-1}\) 表示 NDU 逆函数的 Lipschitz 常数。两者属于不同层，不能相互替代。

## 2. 当前真实接入点

| 当前代码 | 已有事实 | 本轮条件仍缺的事实 |
|---|---|---|
| CellCircuitRoutePolicyV1::build | 固定 router/children、encoder、同 generation、输入几何、候选集及 policy digest | 全域数值增益、共同不变域、真实任务 law 与增益 |
| evaluate_route / evaluate_selected | 执行真实 Q24 head；依据 uncertainty、最小 action margin 与固定平局顺序路由；selected 再核同一不可变 batch/decision | learned logits 的语义校准及图级稳定性 |
| CircuitDefinitionV2 / compile_plan | 固定 route_policy、parameter_bundle、definition、resource profile；同轮 DAG 与显式有延迟 feedback；有界 rounds/activations | B 槽公平性和 D 槽实际读取延迟、反馈算子的共同范数 |
| LoadedPublishedCellHeadV1 | 真实 payload 冷载、当前 owner 的完整 V2 manifest/依赖与使用前重验 | 跨多个 Cell 的生产采用事务、完整在线训练和本稿数值/效用门 |

CellHead 输出越界时拒绝；实际实现没有把所有输出自动 clip 回域内。本稿的 F05 采用显式定义的合成 clipped-affine 算子，只用于数学反例，不冒充该原生 head。

当前 route API 要求相同 generation。本稿不删改此比较，也不构造可自行授权的 bundle DTO。独立本地 generation 若将来通过显式兼容 bundle 表达，仍须原 owner 绑定真实 artifact、encoder、公共端口、objective/data epoch 与当前源许可。普通非零 digest 不是许可。

## 3. DAG：有限传播，不需要反馈收敛假设

固定一个有限、拓扑有序的计算 DAG，所有比较使用同一输入身份、端口含义与版本组合。若第 i 个实际节点相对参考节点的直接误差为 \(d_i\)，且输入扰动满足非负增益矩阵 A，则按拓扑顺序

\[
e_i\le d_i+\sum_{j<i}A_{ij}e_j.
\]

因此 \(A^m=0\)，并有

\[
e\le (I+A+\cdots+A^{m-1})d.
\]

这是已有 acyclic composition 结论的有限形式。各边增益可以大于 1；无环只使传播有限，不阻止误差沿路径放大。节点的局部 ridge 下降不约束最终任务损失。

若缓存、异步输入或边版本来自不同语义 epoch，不能仅凭拓扑图无环套用同一 d/A。先前状态只有在相同输入和语义合同下，或具有已证明的转换误差时，才属于该比较。真实执行的某条边缺失、越界或 unknown 必须保留拒绝。

D01 冻结一个三节点、有增益大于 1 的 DAG，并用独立路径和与实际有理数前向递推比较；它不是训练或原生 Cell 执行。

## 4. 有反馈图：移动参考的异步误差界

### 4.1 全部前提

块数 m 有限；\(K=\prod_i K_i\) 是非空完备乘积域。每个 \(K_i\) 是所在 Banach 空间的闭集。各时刻参考算子 \(F^t:K\to K\) 满足同一个非负矩阵 A、同一个正向量 v 和同一个 \(0\le q<1\)：

\[
\|F_i^t(x)-F_i^t(z)\|_i\le\sum_j A_{ij}\|x_j-z_j\|_j,\qquad Av\le qv.
\]

定义 \(\|z\|_v=\max_i\|z_i\|_i/v_i\)。每个参考算子因此有唯一固定点 \(y^t\in K\)。如果固定点本身已经作为前提提供，也可直接使用以下证明，不必重复存在性证明。

槽 t 的被更新块 i 读取 \(x_j^{s_{ij}(t)}\)，其中 \(t-D\le s_{ij}(t)\le t\)，把结果写成 \(x_i^{t+1}\)。未更新块保持原值。实际更新 \(G_i^t\) 保证状态仍在 \(K_i\)，且在整个乘积域上

\[
\sup_{z\in K}\|G_i^t(z)-F_i^t(z)\|_i/v_i\le\beta.
\]

这里 \(\beta\ge0\) 是明确的版本、算术等误差合计，同一误差不能重复计入。混合不同时间的坐标仍在 K；只给一个有跨坐标约束的集合不足以保证这一点。

读取延迟 D 为非负整数，公平性 B 为正整数：任意连续 B 个槽，每个块至少被更新一次。这是滑动最坏界，不是平均吞吐。初始历史 \(x^{-D},\ldots,x^0\) 的误差均不超过 \(E_0\)。

目标漂移的前提必须覆盖负历史：

\[
\|y^{t+1}-y^t\|_v\le\nu,\qquad t=-D,-D+1,\ldots.
\]

不允许只在 t≥0 声称漂移界，却用它解释对负时间历史的读取。对有限实验，上述条件覆盖完整已冻结的有限时域；不能由有限轨迹推断无限未来也满足它们。

### 4.2 新的显式界

令 \(L=D+B\)，

\[
R=\frac{\beta+(qD+B)\nu}{1-q},\qquad
M_0=\max\{0,E_0+(B-1)\nu-R\}.
\]

定义 \(a_0=1\)，\(a_k=q^k\)（k≥1），避免 q=0 时使用未定义的 \(0^0\)。则对所有有完整合同的 t≥0，

\[
\boxed{\ \|x^t-y^t\|_v\le R+a_{\lfloor t/L\rfloor}M_0.\ }
\]

\(\nu=0\) 恢复已有固定参考包络；\(\beta=\nu=0\) 才退化为收缩到同一固定点。目标持续移动时，公式是跟踪误差界，不是参数或状态收敛定理。

### 4.3 时标证明

记 \(e_i(t)=\|x_i^t-y_i^t\|_i/v_i\)。在槽 u 写出 x_i^{u+1} 时，插入参考 \(F_i^u(y^u)=y_i^u\)，对每个读取分量把 \(y^{s_{ij}(u)}\) 与 \(y^u\) 的差单独列出，可得

\[
e_i(u+1)
 \le q\max_{j}e_j(s_{ij}(u))+\beta+(qD+1)\nu.
\]

最后的 1 来自 y^u 到 y^{u+1}；qD 来自历史读取相对 y^u 的漂移。

对一个已经更新过的块，状态时刻 t 的最近更新槽 u 满足 \(u\ge t-B\)。写出后至 t 至多经过 B−1 次目标移动，故

\[
e_i(t)\le q\max_{j}e_j(s_{ij}(u))+\beta+(qD+B)\nu.
\]

首次更新前则 \(e_i(t)\le E_0+(B-1)\nu\)。设 \(H=R+M_0\)。由 qH+β+(qD+B)ν≤H 和上述首次更新界，按时间归纳得到整个时域误差≤H；未更新块的漂移通过“最近更新”计账，不能假装它们的误差也保持不变。

现在若所有状态时刻 s≥T 的误差≤R+M，则 t≥T+D+B 时，各块最近更新槽 u≥T+D，所有读取 s≥T。因此上述不等式给出

\[
e_i(t)\le q(R+M)+\beta+(qD+B)\nu=R+qM.
\]

从 T=0 反复应用即可得结论。该证明保留槽 t 的写入属于状态 t+1 的约定。q=0 时 t≥B 已足够，D+B 仍是有效的保守时标。

### 4.4 如何得到漂移与混合版本常数

如果相邻参考算子共用 K/A/v/q，并有
\(\sup_{z\in K}\|F^{t+1}(z)-F^t(z)\|_v\le\omega_t\)，
既有固定点灵敏度给出 \(\|y^{t+1}-y^t\|_v\le\omega_t/(1-q)\)。
这可以供应一个 \(\nu\)，但 \(\omega_t\) 必须覆盖共同全域，不能取训练样本残差代替。

若每次各块从不同已允许版本取行，所有版本必须共用 K/A/v/q，或对同一参考具有已证明的 β。单个完整版本各自有自己的权重范数，不保证行混用、切换或异步调度仍稳定。F05 给出共同有界域上的反例：两个完整版本各自压缩到 0，混合行却出现两个非零固定点和周期 2。

时钟超限、源撤回、拒绝、丢包或 owner 变化可能令某块不再更新。此时 B 不再成立，必须停止使用该界；最大 round 数本身不能补出公平性。

## 5. 送入实际 router 的条件

对冻结参考的 action 分数 s_a，以及实际执行的分数 \(\widetilde s_a\)，分别给出

\[
|\widetilde s_a-s_a|
 \le \eta_a+\sum_j\ell_{aj}\|x_j-y_j\|_j+\zeta_a
 =:\epsilon_a.
\]

\(\eta_a\) 是同一输入上的模型差，\(\ell_{aj}\) 是分数对状态块的增益，\(\zeta_a\) 覆盖未含在前两项内的实际舍入。有限样本上的拟合残差不能直接当全域 \(\eta_a\)。

若实际 winner 为 k，目标 margin \(m>0\)，则

\[
\widetilde s_k-\widetilde s_a
 \ge m+\epsilon_k+\epsilon_a\quad(a\ne k)
\]

保证参考分数也按 margin m 选择 k。m=0 的 greedy 模式用严格大于 \(\epsilon_k+\epsilon_a\) 可避开平局顺序问题；若要利用相等情形，必须使用实际固定的最小索引平局规则。

这只处理 action 行。当前原生 CellHead 还拒绝负 uncertainty，并在 u>τ 时 abstain。要证明两次均允许分派，另需实际执行全部合法，且

\[
0\le \widetilde u-\epsilon_u,\qquad
\widetilde u+\epsilon_u\le\tau.
\]

已有 output/batch/owner 检查也必须成功。强 action margin 不能覆盖 uncertainty 门失败；R02 专门保留该反例。

R01/R02 从 F02 的同一真实合成状态出发，用精确整数模拟既有 Q24 行的“整行累加后一次向零除法”。输入量化、action bias 编辑和 uncertainty 行的舍入分别计入界。它们没有调用 Rust、SharedEncoder、真实模型或发布 owner。对一般原生 Q24 反馈算子，连续权重矩阵小于 1 仍不足以推出实际离散压缩性；已有 Q24 多固定点和周期反例保持有效。

路由合同若成立且两种执行都只通过同一冻结 action 影响外部物理过程，则继续计算到更小状态残差可能不再改变输出 law。它不能因此获得额外质量收益。U05 在这个明确前提下核对更长计算的费用损失，不把“多算了”当有用工作。

## 6. 固定 law 下，模型、policy 与实际生成器分别怎样更新

沿 Law V2，目标是
\(J(\theta,\pi)=V^{P_\theta,\pi}_{root}\)，
预测器是 \(Q_\phi\)。固定目标输入总体不等于固定 \(P_\theta\)：改变生成权重、encoder、decoder、随机化协议或执行时钟，往往改变实际条件 law。

1. 仅改变预测器 \(\phi\)，且真实生成器、完整策略及被计费执行完全相同，则真实 J 不变。预测 NDU 变高不是改进。U03 保留该严格零增益控制。
2. 固定 \(P_\theta\)，改变完整策略 \(\pi\)，可使用同一批预声明、同时覆盖的 history-action 行做策略比较。未声明行、未知或到期的误差、缺失的费用不能填写为 0。
3. 改变实际生成器 \(\theta\)，必须冻结完整候选并建立与新身份相符的 law/费用/终端证据，或先证明统一传输界。计算图 tracking 不提供这种统计保证。

当前相同 law 的 coupled regret 满足 \(0\le V^*-V^\pi\le r^\pi\)。即使 \(r^{new}<r^{old}\)，也不能相减推断 \(J_{new}>J_{old}\)：两者都是上界。U04 以严格有理数展示：旧真值−1/8、新真值−1/4、最优值0；上界从1降到1/2仍完全有效，却伴随真实退步。

同一完整比较范围内，接受严格根效用提升可沿用

\[
L^{new}_{root}>U^{old}_{root},
\]

或用有条件真实误差界

\[
g:=\widehat J_{new}-\widehat J_{old}-D_{new}-D_{old}>0.
\]

其中每层误差仍需保留 Law V2 的
\[
D_n=\min\{M,C_0[\max_yD_{ny}+L_\Phi\eta_n+d_{c,n}]\},
\quad L_\Phi=M+\beta_{\rm NDU}M^2/2.
\]
这是整体完整策略的界。单 Cell ridge、路由稳定、数值收敛和局部 imitation loss 都不能替代它。

连续 missing-label 外包络与可实现候选也必须分开。main@31c959 的澄清给出
\(D=\{(k+r)/n:r\in\mathbb Z_{\ge0}^K,\sum r_i=m\}\)，
\(C=\operatorname{conv}(D)\)。
到 C 的精确距离不是到 D 的距离；C 可用于保守覆盖，不能声称某个离散补全或 Q24 编辑已经达到连续极值。rational_calibration_v2 返回的半径亦不验证抽样成员、条件 law 或跨行身份。本轮只使用预声明的数学 η 上界，不运行或冒认该新模块的自然校准。

## 7. 有效工作与成本的可计算判据

首先用已经包含服务费用的同一 NDU 定义比较每次实际任务。相同输出 law、相同 continuation 下增加费用 c 会使 F 非增；若两端均在未截断逆函数域内且费用严格增加，则 F 严格下降。U05 使用 \(\rho=1,\lambda=\beta_{\rm NDU}=0\)，所以这个差可精确算为费用差的一半。

如另有未计入每请求 NDU 的一次性训练、验证、发布、通信或迁移成本，必须在冻结目标中显式规定其单位转换 κ。对预声明的 N 次使用，定义独立、明确的摊销目标

\[
W_N=\sum_{t=1}^{N}(J_{new,t}-J_{old,t})-\kappa C_{\rm setup}.
\]

若每次严格增益下界至少 g，setup 成本上界为 \(C^+_{\rm setup}\)，则

\[
W_N\ge Ng-\kappa C^+_{\rm setup}.
\]

因此正有用工作需要 \(Ng>\kappa C^+_{\rm setup}\)，不能只看 g>0。该 W 是显式的有限使用目标，不暗中替换原有递归 NDU；已计入 c 的服务费用不再扣第二次。未知 setup 成本、未知未来使用次数或变化的 law 都阻止这个严格增益结论。实际外部奖励仍由原 owner/结算规则决定。

U02 固定每次根增益下界5/32、setup成本1、κ=1。N=16时下界3/2>0；N=4时下界−3/8，拒绝“已有净收益”的结论。所有数都是合成目标中的已声明单位，并非墙钟、GPU、货币或真实用户数测量。

## 8. 最小组合反例与有限输入范围

U01 是两个串联标量 Cell。旧参数均为1，局部目标均为
\[
\ell(w)=(w-2)^2+(w-1)^2.
\]
各自的精确 ridge 候选为3/2；两个局部目标都从1降至1/2。但输入1、全系统目标输出1时，旧输出1，新完整组合输出9/4，整体平方误差从0升至25/16。取有界终端值 \(-\min\{1,(y-1)^2\}\)、NDU \(\rho=1,\lambda=\beta_{\rm NDU}=c=0\)，真实根值由0降至−1/2。

这是两个完整一致版本之间的反例，不依赖偷偷混用新旧参数。1与3/2均能精确表示为Q24参数；没有把任意连续最优点认作可执行离散解。该合成例子仅反驳“局部 ridge 下降必然带来全系统提升”的逻辑，不声称真实训练分布会出现这些数值。

冻结控制共13类，均来自 INPUTS.json：

| 类别 | 核验对象 |
|---|---|
| D01 | DAG 实际误差达到有限路径和 |
| F01 | 固定参考异步包络 |
| F02 | 包含负历史的移动参考、新 R 及全部有限状态 |
| F03 | 遗漏目标漂移时，旧零误差界立即失败 |
| F04 | 违反滑动公平性，误用收缩界会失败 |
| F05 | 各版本分别稳定、行混合出现多固定点与周期 |
| R01 | 从 F02 状态导出的 Q24 action 和 uncertainty 双门 |
| R02 | action 门通过而 uncertainty 拒绝 |
| U01 | 两个局部 ridge 严格改善、完整组合任务退步 |
| U02 | 固定 law 策略真实增益与两种摊销使用次数 |
| U03 | 预测器乐观变化、实际固定策略零增益 |
| U04 | regret 上界收紧不推出策略改进 |
| U05 | 同一已固定 action 的额外计算费用 |

每个数学系统至多3块，反馈轨迹至多96槽，输入均为规范有理数或有界整数。脚本将保留完整轨迹、读取索引、界与失败检查；不使用随机数或数值容差。Fraction 是计算这些合成系统的工具，不证明自然总体覆盖或真实主机成本。

## 9. 最小实际采用顺序与保持开放的 blocker

本稿的可落实切口是原 route/publication 消费边界上的验收条件，不是新平行 owner。

1. 原 owner 先取得不可变、当前可用的完整 Cell/encoder/route/definition/resource 集合；objective、输入语义、数据来源和撤回 epoch 仍须来自各自原 owner。
2. 对该精确组合验证 K、A/v/q、实际 Q24/拒绝语义、延迟与公平合同，或只验证有限执行误差；不能拿文中合成常数代替 learned 网络常数。
3. 在真实 feature batch 与同一 current view 上执行 route；数值 margin 与 uncertainty 门成功后按现有 Circuit 顺序持久记录决定，再调用 selected child。当前生产 API 的 generation 比较继续生效。
4. 权重候选先通过固定 law、独立评价与全部费用的根效用增益门；在真实提交/CURRENT边界再次检查版本、来源和使用有效性。发布 append 不能冒称 selection/adoption CAS。
5. 状态移交、缓存、冷恢复或撤回使合同失效时，执行既有拒绝与恢复机制。不能保留包含撤回数据的旧参数作为所谓成功 unlearning fallback。

仍开放：一般 learned Cell 全域增益证据；真实异步调度/延迟保证；跨 Cell 原 owner 的生产采用事务；真实反馈运行状态的受控迁移；自然条件 law、成本和任务独立性；生产撤回发布入口；实际 foundation-model 训练/泛化与 PoUW 奖励。本文关闭的是这些验收条件之间的数学连接及可复核合成控制，不把它们一起标成工程闭合。

## 10. 执行纪律

先提交本协议、INPUTS 与源范围，再写独立可审查控制源并冻结全文；第一次执行只能针对这套明确源/输入。源码只使用标准库、有理数及整数。保留所有失败，不在运行后调阈值或换 case。未执行时统一写 SOURCE_ONLY / NOT_AST_OR_EXECUTED。真实执行日志、固定源身份与结果另行附加，绝不反写成预先已通过。

本阶段实际模型训练、真实模型 forward、原生运行、owner发布/采用、真实用户采样和外部支付均为0。合成仿射或Q24行的数学求值将单独记载，不混入真实模型次数。

## 固定原件

- [Law V2 正文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1cb9cb0182a39277d2969f8a238c09103f89ffe4/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md)：实际 law、预测器、策略和根效用增益前提。
- [既有 Circuit 定理](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1cb9cb0182a39277d2969f8a238c09103f89ffe4/research/decentralized_cell_20261229/circuit_theory/THEOREMS_ZH.md)：固定参考与有界异步包络。
- [真实 router](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1cb9cb0182a39277d2969f8a238c09103f89ffe4/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、[Q24 head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1cb9cb0182a39277d2969f8a238c09103f89ffe4/codex-rs/hepta-neuron/src/cell_head.rs)：原生数值、generation、margin 和 uncertainty 语义。
- [Circuit V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1cb9cb0182a39277d2969f8a238c09103f89ffe4/codex-rs/hepta-automation/src/circuit_v2.rs)、[CellHead publication](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1cb9cb0182a39277d2969f8a238c09103f89ffe4/codex-rs/hepta-agentd/src/cell_head_publication.rs)：当前真实结构及 owner 使用入口。
- [同策略 regret 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fe982933f3ac36c3f4d5097f01d910756136808b/research/decentralized_cell_continual_20261229_b949/diagnostics/coupled_policy_regret_20261230/overlay/continuation_moment_ndu_v1/residual_solver.py)：本稿只复用其数值上界含义。
- [离散补全/连续凸包澄清](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/COMPLETION_GEOMETRY_CLARIFICATION_V1_ZH.md)、[有理校准 V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/research/ndu_portfolio_continuation_20261229/source_drafts_v1/rational_calibration_v2/RATIONAL_CALIBRATION_V2_ZH.md)：新读取的数学边界；本稿不代报其执行状态。
