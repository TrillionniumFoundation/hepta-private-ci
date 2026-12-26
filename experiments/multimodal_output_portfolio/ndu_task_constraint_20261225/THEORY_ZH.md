# 保留递归 NDU 目标的外部任务约束选择

## 1. 问题、对象与两个不同的量

新 profile：`hepta.recursive-ndu.external-net-risk-constrained-selection.v1`。

候选集合是预先冻结的完整策略 \(\Pi=\{\pi_0,\ldots,\pi_{K-1}\}\)。完整策略可在一次请求内依照真实可见历史继续生成、查询、选择模态或停止；这里选择的是一个完整策略，不能把已经校准的局部动作事后任意拼接。

固定 baseline 为 \(\pi_b\)。每个策略具有两个独立定义的量：

- \(U_i\)：使用既定递归 NDU 合同得到的根效用，可以来自已验证的确定性递归求解。若没有真实值，则只提供冻结排序分数 \(s_i\)，不称为已验证 NDU。
- \(J_i\)：外部任务风险指标。实际完整路径净回报 \(R_i=Q_i-C_i\) 定义 \(J_i=-\eta^{-1}\log E e^{-\eta R_i}\)。它包含实际路径成本，不是 NDU 的另一种采样估计。

另有冻结策略的全路径工作上界 \(W_i(\omega)\le b_i\) 与 cap B。\(b_i\) 必须来自 owner 硬限制、冻结策略的结构证明或完整已知 law 的所有可执行路径；样本最大工作量不能替代它。

本 profile 对应有限候选问题

\[
\max_{i\in\mathcal F}U_i,\qquad
\mathcal F=\{i:J_i\ge J_b,\ b_i\le B\}.
\]

baseline 必须先满足 \(b_b\le B\)，相对风险约束自动成立，因而始终可回退。没有宣称它达到尚未验证的绝对质量阈值，当前不引入绝对 CE floor。若输入仅为 \(s_i\)，实际操作最大化该冻结分数；风险可行性仍成立，真实 NDU 最优性不成立。

## 2. 精确已知 population moment

假设真实净回报范围 \(L\le R_i\le U\)，定义

\[
X_i=e^{-\eta(R_i-L)},\quad a=e^{-\eta(U-L)},\quad M_i=E[X_i]\in[a,1].
\]

则 \(J_i=L-\eta^{-1}\log M_i\)，所以

\[
J_i\ge J_b\quad\Longleftrightarrow\quad M_i\le M_b.
\]

真实 \(M_i\) 已知时，筛选 \(M_i\le M_b\) 与 \(b_i\le B\)，再按冻结值排序，即得到整个这个有限可行集合的分数最优解。仅当分数是真实 NDU 值或其正确排序时，才是该有限集合的 NDU 最优解。

`select_known_population_moments` 实现这个分支。Fraction 按准确有理数比较，float 按其实际 binary64 数字解释。函数不能证明调用者给的是真实 population moment，不能把样本均值改名后送进这个分支。

## 3. 有限样本同时置信事件

统计实现逐字节复用冻结 `policy_moment_calibration.py`，SHA256 `22123a0b1931f7c3a3e05ab33396dd0ab74215b72e515bd07afd229f7b728938`，不改变其显著性预算、检查次数或公式。

前提是候选、baseline、净回报单位、eta、真实范围、方法及检查样本量 \(n_1,\ldots,n_m\) 在评估前冻结；请求行独立同分布；每行完整提供所有候选的有界外部 moment 观测，期望为对应真实 \(M_i\)。同一行不同候选可以相关，适用于配对请求和共用随机数。也可提供实际净回报的准确条件指数矩；不能先平均回报再做指数变换。

令 \(D_i=X_i-X_b\)，取值区间长度至多 \(2w\)，精确实数模型中 \(w=1-a\)。冻结数值实现保留已有修复 `max(-expm1(-span),1-floor)`，不缩小实际接受的浮点支持区间。

成对单侧事件继承原协议预算 \(\delta=\alpha/[2(K-1)m]\)。在每个预声明 n，记样本均值 \(\bar D_i\)、无偏样本方差 \(\hat v_i\)。两个已支持的半径分别是

\[
r_H=2w\sqrt{\log(1/\delta)/(2n)},
\]

\[
r_{EB}=\sqrt{2\hat v_i\log(2/\delta)/n}
 +{14w\log(2/\delta)\over3(n-1)}.
\]

经验 Bernstein 公式沿用 [Maurer–Pontil, COLT 2009, Theorem 4](https://www.learningtheory.org/colt2009/papers/012.pdf) 的区间缩放。方法必须提前确定；不能看过结果后选更容易通过的一种而仍沿用单一预算。

记 \(\widehat d^+_{i,n}=\min(w,\bar D_i+r)\)。对所有候选、所有预声明检查取 union bound：

\[
P\left(\forall n\in\{n_1,\ldots,n_m\},\ \forall i\ne b:
M_i-M_b\le\widehat d^+_{i,n}\right)\ge1-\alpha/2.
\]

嵌套前缀不必彼此独立，每个前缀满足浓缩假设即可。原校准另给候选 moment 双侧区间分配另一半 alpha，也可使用较松的整体 \(1-\alpha\) 事件。本选择器没有重新分配或重复使用这两份预算。

## 4. 可行性定理与最优性范围

定义统计认证集合与选择规则：

\[
\widehat{\mathcal F}_n=\{b\}\cup
\{i\ne b:b_i\le B,\ \widehat d^+_{i,n}\le0\},\qquad
\hat i_n\in\arg\max_{i\in\widehat{\mathcal F}_n}s_i.
\]

分数相同时按冻结候选顺序打破平局。

**定理。** 在上述真实范围、采样、冻结与全路径预算上界假设下，以至少 \(1-\alpha/2\) 的概率，所有预声明检查选出的策略同时满足 \(J_{\hat i_n}\ge J_b\)，并且 \(W_{\hat i_n}(\omega)\le B\)。

证明：在同时置信事件内，非 baseline 获选意味着 \(M_i-M_b\le\widehat d^+_{i,n}\le0\)，由 log 单调性得到外部 CE 非劣。baseline 自己满足相对约束。预算由固定全路径上界与筛选直接得到。排序规则不改变此论证，即使它给危险策略最高分，也不能在该事件内越过风险筛选。证毕。

若 \(s_i=U_i\)，选择在**认证集合**内最大化 NDU，且 NDU 不低于 baseline，因为 baseline 在集合内。真实可行却尚未认证的策略可能被排除；这里没有整个未知真实可行集合的 NDU regret，也没有 neural parameter 的全局最优性。若 \(s_i\) 是近似 critic 或固定分数，只保证外部可行性以及给定分数在认证集合内最大化。

这是一条总体、完整策略的风险约束，不是逐请求、逐状态或任意动态拼接后的条件保证。baseline 固定贯穿全部检查。更换 baseline、增添候选或额外检查，需要新的合法协议与显著性安排。

## 5. 运行契约和算术范围

`FrozenSelectionProtocol` 冻结候选身份、顺序、排序来源、全路径预算来源、cap 和原校准协议；外部风险 `score_kind` 强制为 `joint_net_return`。一般递归 NDU 样本不能进入此字段。

`ConstrainedSession` 使用原 `EvaluationSession` 维护追加式样本、唯一请求 ID 与预声明前缀。实际观测工作量只作额外违约检查，从不生成或证明全路径上界。缺失完整行、重复行、越界回报或工作上界违约会使会话失效，不能丢掉坏行后继续认证。重复同一合法检查不会获得新的 alpha。

来源身份与上界真实性仍是外部前提；API 只能验证提供的形状、数值和 cap 关系。相同字符串不能证明数据独立或策略确实服从其宣称的预算。一个未来观测违背预算上界时，说明原前提不成立，而不是给以前的声明补出真实性。

实数置信定理与 binary64 计算须分开：模块数值计算这些公式，没有声明通用 outward-rounded machine coverage。有限离散资格可以对**实际机器决策**计算准确事件质量，但只证明该已枚举 law 的错误率。

## 6. 原 weighted NDU 反例的外部约束

新模块逐字节复用原 weighted driver SHA256 `12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd`。固定先验1/2、信号条件正确率4/5、偏好特征全零、查询费.02、STOP费.01。候选是只查询一次、查询两次与直接STOP；保持原递归根值不变。

对同一个静态未知目标 Y 和两次潜在观测，独立完整枚举8个 joint atoms。策略决策函数仅接收可见观测，Y只进入事后实际质量评分。只查询一次的策略不执行第二次查询，因而不支付第二次费用；完整 oracle law 的枚举成本与部署路径费用是两个账本。

两条查询策略的正确率严格相同，均为4/5，第二条多支付一个确定查询费 c。因此有解析恒等式

\[
J_{\rm twice}=J_{\rm once}-c<J_{\rm once},\qquad
M_{\rm twice}/M_{\rm once}=e^{\eta c}>1.
\]

它们的 NDU 则分别约 .3560410 与 .3224818，原目标确实更喜欢查询两次。约束选择器保留原 NDU 排序，却因为后者违反外部非劣条件而选择只查询一次。这个排除有 cost-shift 解析恒等式证明，120位 Decimal population moment 计算另作数值核对。

全路径工作上界2、3、1来自完整 law 的全部路径，不是样本最大值。另一个确定性资格例设置两个都安全的候选：一个 NDU 排名较高但 CE 较低，另一个 CE 最高却 NDU 排名较低。选择器确实选择前者；最高 NDU 但超过硬预算的候选被过滤。这证明实现保留“以 NDU 为目标、外部 CE 为约束”的层次。

## 7. 独立的多策略、两次检查枚举

资格使用4个冻结策略与3个 joint row 类型，概率精确为19/50、21/50、10/50。请求行 iid，同一行的候选值有相关性。两个真实更差候选获得最高和次高排序分数，一个真实改进候选分数较低。

每个方法单独冻结 alpha=.05、检查样本量32与64。独立 oracle 用100位 Decimal 从定理公式计算每个配对上界与选择，完全不调用校准的 radius 或选择代码。每种方法核对2,706个完整计数数据集。

两次检查的联合事件按前32行计数与后32行计数枚举，共 \(561^2=314721\) 个块组合。用准确整数 multinomial 权重求“任一检查曾错误采纳”的概率，保留检查之间的相关性；不是只核对最后64行，也不是 Monte Carlo 抽样。结果分别记录 Hoeffding 与经验 Bernstein 两套协议，不把事后挑方法的动作算作同一个冻结协议。

全部数值、概率分数与来源哈希见 `qualification.json`。这类有限解析例验证选择逻辑与统计因子；它没有使用自然媒体或旧 benchmark 优化，也没有替代真实评估数据的独立性审计。
