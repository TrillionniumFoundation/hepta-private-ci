# 失败／删失感知的有限观测与原 Owner 接线契约（V1R1，SOURCE_ONLY）

## 结论与状态

本交付给出一个独立的、条件化的数学扩展和纯函数源稿。它保留原有效符号额度，并显式增加必须由真实任务政策提供的有限尝试余额；终态失败不伪造成正负符号，也不退款或重置已发生的原始尝试。本交付未修改、导入或运行原 finite_observation.py、arbitrary_rebase.py、先前微秒时间桥或任何 Owner/Provider/native 路径；没有新科学测试、签名、Git 写入或生产采用。

现有实现与新增建议必须分开：

| 层次 | 此次能够确认的内容 | 尚不能声称 |
|---|---|---|
| 固定 d6 数学源码 | 完整 ± 符号、固定隐藏状态、固定精度与费用下的有限 Bellman 和精确未来 rebase | 任意失败、删失、尝试次数、付款、真实当前 Owner 的闭环 |
| 固定 a968 的现有 Rust Owner | AuthBus 持久额度、保留/派发/结算/重启恢复；ControlRuntimeOwner 原尝试与出版身份；原时钟边界 | 已将一个真实有效符号唯一归因到这些记录并推进 finite cursor |
| 新 V1R1 纯函数 | 声明似然下的终态结果 Bayes 更新；(q,s,a) 有限递推；累计计数和模型成本的局部等式；不重置的 rebase 提案 | 真实似然已校准、真实事件发生、额度授权、幂等、跨库提交、冷恢复或运行正确性已实测 |
| 本次证据 | 完整固定源码读回、文本/文件身份校验、解析推导、未执行源稿与义务映射 | 任何新增模型调用、测试通过、实际吞吐或自然任务收益 |

审计基线：原数学来源 d6c847e9944d7302d9ac47209a0a94bbf05a760e；新增预算/时钟文档及所需 Rust 源读取于 a9685740129f2033fb1d9d8764977e6da1605fc0。新文档的 SOURCE_INDEX 自述来源 d9510860b5238cfa7aab6b9f272104bfba8c4d4d；此次实际读取的 11 件 Rust 源与该索引的 bytes、SHA-256、返回 Git blob 全部相符。并未因此宣称其他 22 件索引文件也在此次逐行复审。

三份新增文档已经全文读完：[预算/时钟审阅][N1]、[33 路径索引][N2]、[三类 stopping profile 核对][N3]。这里应更正一个容易混淆的定位：索引中的 existing_budget_owner 是 **Rust AuthBusAuthorityHost**，不是新发现的 Python observation-budget Owner；索引中唯一 Python 路径是原 finite_observation.py。原 Rust 主人已经存在，不应为这个数学扩展再建第二个预算写入者。

## 一、原模型中失败的真正缺口

原 finite_observation.py 对深度 d=H−h 只建立 k∈{−d,−d+2,…,d} 的三角形；每个分支得到一个 ± 符号，h 减一，净符号指标 k 改变 ±1。它给出的状态数和操作数结论只适用于这个完整符号模型。[M1]

这不意味着“失败应当让原 h 减一但源码漏写”。按新增预算审阅的明确语义，原 h 是剩余有效符号额度：

\[
s=H_s-S,
\]

S 是已经唯一接受的有效符号数。无符号失败时 S 不变，s 不变；原 Owner 中的尝试、保留额、已消耗额度、实际费用和截止时间仍可能改变。[N1]

因此需要区分两件事：

1. 若另一个真实政策明确按尝试计额，则“失败消耗一次尝试但没有 ±”不能用原 h 假冒该额度。此前 d6 审阅中的奇偶反例以这一额外政策为前提，不是说原成功符号定义本身错误。
2. 即使无信息失败使 q 和 s 都不变，付费尝试、剩余尝试数、原 deadline 仍不能在 rebase 后归零。若失败携带信息，q 还会离开原 ± 似然比轨道；寻找碰巧数值相同的旧行也不能证明它有真实当前性。

新稿从状态定义上去掉 k 与 H−h 的奇偶约束，直接用精确后验和两个余额。旧源码、旧已保存测试、旧 profile 限额均保持原样。

## 二、失败后 q 何时不变

令 X∈{0,1} 是固定隐藏状态，\(\mathcal F_t\) 是当前决策确实可以使用的全部信息，\(q=P(X=0\mid\mathcal F_t)\)。对于已经确认的一个事件 y，定义条件似然

\[
\lambda_x(y\mid\mathcal F_t)
 =P(Y=y\mid X=x,\mathcal F_t,\text{该次真实尝试及其观测规则}).
\]

只要边际概率 \(m_y=q\lambda_0+(1-q)\lambda_1>0\)，就必须有

\[
q_y=\frac{q\lambda_0}{q\lambda_0+(1-q)\lambda_1},\qquad
q_y-q=\frac{q(1-q)(\lambda_0-\lambda_1)}{m_y}.
\]

所以：

- 当 0<q<1 时，q_y=q 当且仅当该事件在当前条件下满足 λ0=λ1。不能用“这是错误/超时/网络故障”这一标签代替该条件。
- q=0 或 q=1 时，正概率事件不改变已确定后验；若 m_y=0，则观测与声明模型矛盾，应保留原真实记录并拒绝继续这个模型。
- 解析例：q=1/2、P(failure|X=0)=1/4、P(failure|X=1)=3/4 时，失败后 q=1/4。它没有产生有效符号，仍携带状态信息。此例是有理代数说明，不是从 Hepta 实测得到的失败分布。

对于删失，λ 必须对应实际被看见的事件。例如“直到原绝对时刻 D 尚未到达”的似然是生存概率，不是正常成功符号的似然。若已知超时之后同一 attempt 仍可能晚到，超时只是中间信息，不能把它当作一个已经结束的独立失败，再把晚到算作第二次观测。需要显式的 pending 状态、剩余时间和联合到达模型。本次最小源稿只处理完整终态字母表；**不支持把未知执行状态或可晚到的暂时删失直接提交为 settled outcome**。

源码的 DeclaredOutcomeLaw 仅声明 λ、成本及符号分类；没有拟合器、校准数据、失败分类器或可信 Observer。对真实失败未知的 λ，不默认设成相等、不填零，也不从异常字符串构造概率。

## 三、独立的新条件模型与有限 Bellman 递推

### 3.1 明确假设

新 profile 只处理如下条件模型：

- X 固定、二元；终态字母表 \(\mathcal Y\) 完整、有限，每列 \(\sum_y\lambda_x(y)=1\)。
- 在 X 条件下，每次被允许的尝试有同一个声明终态分布。若失败率依赖剩余时间、队列、网络状态、已尝试次数或策略，需要将有关状态加入模型，不能沿用这里的常数 λ。
- 每个 y 有确定的非负**模型成本** c_y；I_y=1 表示该结果具有已经验证的 ± 符号，I_y=0 表示终态无符号结果。成本或其信息性若不是 y 的确定部分，须扩展结果字母表或状态。
- 停止预测奖励为 0/1；没有折扣；并列优先停止，预测并列优先状态 0。
- s 是有效符号余额，a 是允许继续使用的有限尝试余额。每次终态尝试必消耗一 a，只有 I_y=1 才消耗一 s。
- 只有 s>0 且 a>0 才允许发起此模型的一次观测。即使某些结果不消耗符号，发起前也必须能承担可能成功的结果。
- 真实资金、其他保留量、deadline 等不使所建模的可行动作发生额外变化；否则它们也必须进入状态/动作集，或只能使用此结果作条件数学建议，不能称为受这些约束的最优策略。

a 不是本模块新建的生产预算。它只能是原任务已授权的有限次数政策的当前投影，或经单独证明能与该政策相符的上界。AuthBus 的通用 unit、amount 和费用余额并不自动提供该字段。没有这一前件就拒绝使用新有限 profile；不能为让推导可终止而给真实任务随意加一个 cap。

### 3.2 递推

对 \(m_y(q)=q\lambda_0(y)+(1-q)\lambda_1(y)\)，忽略 m_y=0 的不可能分支。若 s=0 或 a=0：

\[
V(q,s,a)=\max(q,1-q).
\]

否则：

\[
Q_{\rm observe}(q,s,a)
 =\sum_{y:m_y>0}m_y(q)
   \left[V(q_y,s-I_y,a-1)-c_y\right],
\]

\[
V(q,s,a)=\max\{q,\,1-q,\,Q_{\rm observe}(q,s,a)\}.
\]

所有分支的 a 都严格减一，因此有限递推以 a 为归纳序，无须旧 ± 三角形的奇偶条件。无符号失败虽然可能 s 不变、甚至 q 不变，仍不会产生递归环。a=0 的停止边界避免把“h=1 但可无限失败重试”误写成有限 horizon。

该推导没有自动证明任意真实失败系统都应采用这个模型。只有成功符号 cap、没有有限尝试 cap 时，可能需要带失败自环的无限 horizon 或吸收问题；需另证可终止性、期望成本和 admissibility。原 h 有限本身不提供这些结论。

### 3.3 时间、符号、成本和成功概率

在所选最优策略下，令 T 为未来尝试数期望、U 为未来有效符号数期望、K 为未来模型成本期望、Π 为最终预测正确概率。停止时 T=U=K=0、Π=max(q,1−q)；选 observe 时：

\[
\begin{aligned}
T&=1+\sum_y m_yT_y,\\
U&=\sum_y m_y(I_y+U_y),\\
K&=\sum_y m_y(c_y+K_y),\\
\Pi&=\sum_y m_y\Pi_y.
\end{aligned}
\]

由 a 的归纳可得

\[
V=\Pi-K,\quad 0\le U\le\min(s,T),\quad 0\le T\le a,\quad0\le\Pi\le1.
\]

每条路径至多产生 s 个有效符号、至多使用 a 次尝试，故上述界先逐路径成立，再取期望。原 cT 只在每次成本同为 c 时成立；存在成功/失败不同费用时必须保留 K，不能仍用常数 c 乘“成功符号数”。

纯函数源保留这些精确等式作运行时拒绝条件，但此次没有调用任何函数，所以没有声称这些拒绝或正常分支已实际通过。

### 3.4 与旧模型的关系和复杂度

若所有结果都带 ±、其条件分布是原固定对称精度 p、每次成本同为 c，且 a≥s，那么尝试 cap 在整个未来非约束；新递推在数学上退化为旧有限符号递推。若 s≥a，则符号 cap 不限制该有限尝试模型。这两种是条件化等价命题，不是二进制格式、native profile 或已执行测试等价。

一般完整结果字母表的不同似然比会生成更多后验，不能沿用旧的 (H+1)(H+2)/2 或二次构造结论。源码按精确 (q,s,a) memo；当前新稿限制两个初始余额各不超过 64、字母表最多 8、接受的不同状态最多 4096、输入似然/成本最多 64 bit、内部有理数最多 8192 bit。超过则拒绝，不舍入或返回部分最优结果。它没有 artifact 编解码器、OS 资源监督器或已批准运行计划；这些值也不是 CPU/RAM 上界，临时大整数分配及运算次数仍需独立有界资格。

## 四、原累计次数和沉没成本的继承

在无未决结果的投影时刻，定义原授权上限 H_s、H_a，唯一接受的符号数 S，已经归因的尝试数 A，无符号终态数 N，以及已发生的模型成本 C_m：

\[
S+s=H_s,\qquad A+a=H_a,\qquad A=S+N.
\]

一次有唯一 provenance 的终态 y 的数学更新为：

\[
q'=q_y,\ s'=s-I_y,\ a'=a-1,\quad
S'=S+I_y,\ A'=A+1,\ N'=N+(1-I_y),\ C_m'=C_m+c_y.
\]

三个计数等式直接代入即保持。它们只约束声称的投影数值；不能证明真实 attempt 唯一、签名有效或当下余额可信。

原 Owner 可能在 dispatch fence 就扣记 A，而结果随后才结算。此时 before 投影是该 intent 的冻结前状态，不能再当作当前可用余额。提交 after 时应检查 A+1 与原 Owner 已扣的那一次一致，**不得再对原计数扣第二次**。未决的尝试/保留额始终留在原账本；新数学投影只在全部相关事件已唯一分类、原 pending 条件满足时供 rebase 使用。多并发尝试、乱序回执和部分结算不能靠这个无 pending 字段的 dataclass 自行处理。

在当前加性、风险中性、无额外绑定预算约束的模型下：

\[
J_{\rm total}=V(q,s,a)-C_m.
\]

不同已花成本 C_m 本身只是沉没常数，不一定改变未来最优动作；不能要求两个相同 q,s,a 的未来 V 因 C_m 不同而必然不同。但累计成本绝不能在 rebase/重启中消失。若剩余资金 B−C_m 会限制未来动作，C_m 或可用余额就参与充分状态，现有三个变量不再足够。

同后验但不同余额确实可能有不同未来值。例如完整单次对称符号 p=3/4、c=1/16、q=1/2、s=1 时，a=0 的值为 1/2；a=1 的可选观测值为 3/4−1/16=11/16。此处只是两行代数，不是新试验结果。

## 五、接入已经存在的预算、尝试和时钟 Owner

### 5.1 原 AuthBus 状态不能被新的数学 dataclass 取代

当前 AuthBus 在固定 quota period 内检查

\[
available+reserved+consumed=limit.
\]

reserve 使用真实 quota key、operation ID、effect digest、policy identity/revision、amount、expiry 及当前权限；重复同一 operation 走现有热表/归档查找，精确匹配才返回原 reservation，否则冲突。dispatch fence 后的不确定状态不自动释放保留额；重启把 DispatchAttempted 保守转为 Indeterminate。Completed 按经验证的 observed_cost 结算，未花的 reservation 差额才回 available。[A1][A2][A3][A4]

因此新接线只能读取和引用原 quota/reservation/settlement 及其当前身份，不能：

- 在 rebase 时调用 replace_quota，生成新 key/period 或重置 consumed。
- 把 c_y 或 C_m 当作 AuthBus 的 unit、账单金额或 consumed 的同义字段。
- 为同时表达成功符号额度和尝试/费用额度，给同一 operation 换新 ID 后重新 reserve。当前 operation 幂等查找不是按 quota key 任意分区；真正多配额事务或父子保留关系需原政策明确设计。
- 用 public QuotaSnapshot、QuotaReservation、Settlement 等可构造数据本身代替原 host 的实时核验与可信 evidence。

replace_quota 在同 period 保留已承诺量，在新 period 且无 reserved 时允许重置 consumed；这是原管理接口的有条件行为，不能借模型迁移调用它来获得“新一轮免费余额”。[A2]

### 5.2 原尝试记录与发布恢复是实际接线点

ControlRuntimeOwnerV1 已有 record_dispatch、mark_timeout、mark_indeterminate、record_terminal_observation、revoke_attempt。其 transition_attempt 先处理 pending publication，从原记录克隆尝试，取原 TrustedClock，再发布新版记录；成功 publication receipt 才更新内存。open 从原 publisher/journal 恢复并核对策略 epoch、journal head，拒绝未发布的 journal tail。[C1]

ExecutionAttemptV1 在 dispatched/indeterminate 下可接受与原 dispatch 绑定的晚到终态。这个能力只适用于该类型；不能继承给另一套 DurableInferenceControl 或把所有“indeterminate”名称当成同一状态机。[C2][N1]

最小新增责任是原 Owner 内部一条**版本化的接受关系**，将真实 attempt/operation、原终态证据、原符号解码、模型 law/profile、before/after 数学投影及单次 accounting 归因绑定到原日志/发布头。它是待实现的接线契约，不是已经存在的方法或新的预算 Owner。当前源稿只给出关系中可独立审阅的数学投影函数。

### 5.3 结算完成不等于获得一个有效符号

现有 BaoClient::consume_kv_v2_with_authbus 已真实组合 reserve→dispatch fence→provider→settlement：明确 provider 失败也可能用 Completed 和 admission.amount 结算；不确定派发保留 reservation。由此不能把 Completed 一律映射成 I_y=1。[B1]

settle_observed 会在部分结算错误中返回带原 receipt 的 SettlementPending；但 evidence.trusted_time()? 和 evidence.settlement_evidence(...)? 的早返回并不都经过该包装。这里不改 Bao 源码，也不假定所有错误回传都保存了已知 provider receipt。未来接线必须在这些可失败步骤前将原已知终态/回执纳入原恢复关系；丢失 ACK 或无法观察 receipt 不证明没有产生效应或成本。[B1]

### 5.4 时钟、FinalUse、撤销边界保留

ControlRuntimeOwner 的 TrustedClock 使用原锚定的 Unix 微秒和 monotonic elapsed；AuthBus 用原经验证的毫秒时间证明；Cell 与 FinalUse 的相应时钟、绝对期限和授权仍保持原协议含义。当前时间值的数值乘 1000 不会使一份原签名自动授权另一份消息。[C3][A5][N1]

新数学 rebase 不生成 deadline，不执行 clock sampling，不签名，也不把 DENY_ALL 改成许可。原 generation、policy epoch、revocation fence、owner/ledger identity、current revision、绝对 D 和 clock epoch 都必须在原最终使用边界重新检查。前后 snapshot 不会把多个持久 store 变成一个原子事务。

### 5.5 最短的原 Owner 消费契约

下面是待实现的顺序，不能解释为此次已经调用了这些 API：

1. 从原当前 Owner 取得同一 task/episode 的原 quota policy、H_s、真实 H_a 前件、累计计数、已结算/保留/未决事实、绝对 D、clock domain，以及原 law/profile 和可信 Observer/decoder 身份。缺失任一必要前件就拒绝该数学 profile。
2. 在原事务/发布模型中建立一次 intent，绑定 before projection 与原 attempt/operation。原预算预留、FinalUse、dispatch fence 保持原流程；必要的成功槽和尝试槽归原 Owner 管理，新的纯函数不产生额度。
3. 收到原终态后先保存已知事实。用真实结果分类和原 decoder 决定 y/I_y；用原证据确认结算/费用。未知或可晚到的中间状态只沿原身份恢复，不推进 settled projection，不新派发。
4. 仅当该终态事件具有唯一归因且相关状态确定时，计算纯函数 proposal，并在原 Owner 写入/发布边界核对 read set。after 的 A/S/C 必须与同一原 operation 的已发生事实相符；重复事件和 lost ACK 只返回/恢复原接受结果。
5. 数学更新被拒绝时保留原真实费用、attempt 和 evidence；拒绝新模型不撤销现实。跨 store 中途失败须由原日志/outbox/发布恢复保证保守状态，不能从这份纯函数推导跨库 exactly-once。
6. rebase 只在原账本能够证明相关 pending 条件已满足、当前性未漂移时准备；最终采用仍是原授权/CAS 接口，不由纯函数执行。

没有真实条件失败似然、没有原 attempt cap、没有符号/attempt 唯一接受关系或没有可恢复的原 witness 时，当前应得到具体的 unsupported/missing-provenance 拒绝。它们不能通过补一个模拟 receipt、外部默认费率或新 budget 文件闭合。

## 六、重复 rebase 与冷重开的条件性正确性

### 6.1 充分状态与未来值

在第三节的全部假设成立时，任意两段历史若有同一精确 q、同一 s/a、同一完整 λ/c/I、奖励、折扣、动作允许条件和 tie rule，则它们的未来受控结果分布相同。以 a 归纳：

- 边界处两者只能停止，Q/V/T/U/K/Π 相同。
- 非边界处每个 y 的 m_y、q_y、两余额后继和 c_y 相同；归纳假设使全部子值相同，故三个 Q、所选动作及所有累计期望相同。

这说明可以把当前 (q*,s*,a*) 当成新的数学根，而不是把原额度恢复成 H_s/H_a。跨代码版本或跨 head 格式时，还必须证明或完整验证实现确实保留上述全部未来语义和精确表示；只比当前 q 或 law 文本摘要不够。

原 arbitrary_rebase.py 通过重建、可达状态/边的对应以及未来 Q/V/T/success 校验来做其特定模型的提案；并且已经明确不验证 Owner currentness。[M2] 本新稿没有替代它，也没有提供任意 old/new head 的编解码或全图验证器。

### 6.2 为什么累计锚点不能换成新根的局部计数

新数学根的局部条件额度可以是 s*/a*，但原累计锚点仍是：

\[
(H_s,H_a,S,A,N,C_m,\text{原账本/任务/政策/时钟身份}).
\]

不得用“新 H−新 remaining=0”覆盖原 A/S。propose_conditional_rebase 同时返回新根参数和 unchanged inherited_accounting；它不修改传入 cursor。verify_claimed_rebase 仅检查提案等于**这个传入投影**的期望字段；它不是 Owner 验证器，更不是任意另一实现的 Bellman 等价证明。

无事件的重复 rebase 是该数学状态上的恒等映射；对同一串已经唯一接受的终态 y1,…,yn，在任意位置插入这种恒等映射，逐步 q、s、a、A、S、N、C_m 都保持一致。证明由每次终态转移的确定性和第四节不变量逐步归纳。若同一结果被重复提交、pending 期间换了源、费用政策变化、或新目标更改 λ/c/奖励，则前提不成立，不能拿此命题替代原 Owner 的幂等和授权。

### 6.3 冷重开只在真实持久前件下成立

条件命题如下：若原 Owner 的原 journal/publisher/anchor 确实恢复同一完整、已提交的事件前缀及其当前 witness；原 attempt/reservation/settlement 的未知部分已按原身份处理；law/profile/source/runtime 和精确有理数表示未改变；原 H_s/H_a、累计成本/计数、quota key/unit/period、revocation/epoch/fence、绝对 deadline 和 clock domain 全保留；那么恢复出的数学投影相同，第三节递推自然给出同一未来值。

这不是说读出相同 JSON、同一文件路径或合法 dataclass 就满足前提。AuthBus restart 保留未知占额，ControlRuntimeOwner open 对出版头与 journal 尾有自己的检查；两套 store 的恢复不能从本稿中的等号推断为原子。[A4][C1] 新模块没有 durable load/save，也没有实际不同进程冷恢复资格。本次所有 cold-reopen 内容都是对未来接线的条件要求。

原 signed capture、FinalUse 或时间桥的验证字节不因该证明而改变。错误的单位转换、替换 ledger instance、重新计算 now+duration、清空 pending、重置额度 period，都会使前提失败。

## 七、交付源码的范围及十项义务

独立文件 failure_aware_finite_v1r1.py 只包含：

- DeclaredOutcomeLaw / Outcome：完整终态分布、符号标记和确定模型成本的不可变声明。
- conditional_outcome：给定声明与 q 的精确 Bayes 结果。
- solve_conditional_finite：按 (q,s,a) 的有限数学 DP；无任务发起或 Observer。
- AccountingProjection / CursorProjection：**公开可构造、不可信**的 settled 数值投影。
- advance_claimed_settled_outcome：对声称的一次终态计算 after；不验证事件真实、唯一或授权，不执行 ledger 更新。
- propose_conditional_rebase / verify_claimed_rebase：保留累计数值的数学根提案与局部字段一致性核对；不采用、不签名、不重签时钟。

law_binding 只是声明内容摘要。实际使用还必须单独固定本文件 bytes/SHA、运行 profile 和原数据 provenance；摘要不是执行度量、校准证明或能力票据。

| 原义务 | 新稿给出的数学/接口约束 | 仍需原 Owner 或未来实际资格 |
|---|---|---|
| FQ-O01 同后验旧行 | 余额与全部继承字段都是投影的一部分 | 当前 revision/head/witness 验证；合法数据仍可陈旧 |
| FQ-O02 单次/重复 rebase | q/s/a 不变；原 H_s/H_a/A/S/N/C_m 不变 | 原授权采用/CAS 与 deadline、quota period 保留 |
| FQ-O03 重复观察/lost ACK | 单次转移有清楚前后数值 | 原 event→attempt 唯一关系和恢复；本函数重复调用不会去重 |
| FQ-O04 未知 append/换 ledger | 不接收未知为 settled；不以格式证明身份 | 原 journal/anchor/instance 与未决恢复 |
| FQ-O05 失败/删失 | λ 相等才保 q；I=0 保 s，终态减 a、加成本 | 真实 λ/分类/结算；中间 timeout/晚到模型 |
| FQ-O06 prepare 后状态漂移 | 提案携带原 source projection | 原时钟/撤销/epoch/fence/read-set 最终检查 |
| FQ-O07 下一真实观测 | 完整 y 后继和双余额/累计不变量 | 真 Observer、原授权、唯一接受与真实下一请求 |
| FQ-O08 真实冷重开 | 同完整状态下未来值的条件性证明 | 不同进程恢复、原持久 witness 和未知操作收尾 |
| FQ-O09 改 law/成本/目标 | law identity、quota 语义和固定目标一起保留 | 新目标/风险/实际资金约束的独立政策与资格 |
| FQ-O10 精度/资源限额 | 本新稿精确算术并显式拒绝越界 | 原 d6 64-bit 新 prior 等拒绝不变；新 profile 独立验证 |

详细接口字段、接线阶段、失败后必须保留的原件，以及逐义务接受/拒绝条件见同包 JSON。表中十项均是未执行义务，没有新“十个测试通过”。

## 八、版本与证据边界

最初独立尝试额度稿 failure_aware_finite_v1.py（13,176 B）在 a968 文档读完前已经作为未执行文本保留。它只按尝试减 h，不能解释为原 finite 的有效符号 h。新 V1R1 保留该原稿，另给完整最小文本差分；主要修订为分离两个余额、携带原 symbol limit、更新投影等式与 rebase 参数。没有覆写 d6 两份源码或旧 Owner 桥。

本次只做源文本组合、固定文件读回/摘要、静态逐段审阅和解析推导；未运行 AST 导入、候选函数、参考数值、Owner、Provider、native、Rust、formatter 或 Git 写入。文本封装发生两次机械错误：差分对象未先取 patch 文本、摘要辅助函数的返回对象未解包。两者均在对应 Page 调用之前失败，原错误已保留并纠正；没有导入或调用候选。

新稿没有可执行运行计划。未来如要资格验证，应先固定原模型的 λ/成本声明、独立字节与算术参考、实际调用预算及进程资源；真实任务没有失败似然/接受关系时，纯软件算例也不能补成生产前件。当前可交付的是完整、可审阅的条件模型与接线契约，未解决的普通产品接入明确保持开放。

## 固定来源

[M1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/tools/hcsn/binary_stopping_field_20261231/finite_observation.py
[M2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/tools/hcsn/binary_stopping_field_20261231/arbitrary_rebase.py
[N1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_REVIEW_ZH.md
[N2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_SOURCE_INDEX.json
[N3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md
[A1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-authbus/src/host.rs
[A2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-authbus/src/quota_store.rs
[A3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-authbus/src/settlement_store.rs
[A4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-authbus/src/recovery.rs
[A5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-authbus/src/trust.rs
[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-control-plane/src/control_runtime_owner.rs
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-control-plane/src/execution_attempt.rs
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-control-plane/src/trusted_clock.rs
[B1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-bao-adapter/src/https_consumer.rs
