# 固定提交下的 belief、部分观测与自适应校准语义审计

## 结论与阅读边界

这三组源码组成了一条条件性数学链：有限已知联合模型中的 belief 控制充分性，初值/核/滤波误差到完整反馈策略损失的传播，以及固定条件律下允许自适应访问、停止和缺失标签的共同校准事件。它们给出了真实 checkpoint 实验可以采用的验收条件，尚未把这些条件从真实 checkpoint 对、自然输入流或实际物理费用中构造出来。源码 review 通过不表示自然联合核、encoder 后验或去中心化训练效率已经闭合。[A §5–7][A-boundary] [B §5][B-implementation] [C §8–9][C-implementation]

固定仓库 `TrillionniumFoundation/hepta-private-ci`，提交 `c472d736030e74df2e29a779d1ae96b0287d25e3`。本次全文阅读 3 份主证明和 8 份正式 review/接受记录，共 **11 文件、1,998 行、122,352 字节**。全部原文字节与 Git blob 身份复算相符。`FULL_READ_MANIFEST.json` 逐文件记录完整 Git blob SHA、SHA256、字节数、阅读区间与固定提交 URL；`REVIEW_CHAIN_BINDINGS.json` 核验 review 指向的正文和彼此引用身份。目录与子树清单仅用于定位，没有算作全文阅读。

未全文阅读的范围包括三目录其余作者脚本、机械审查文件、历史正文、basis 和引用文献。历史 V1 的问题仅根据本次全文阅读的正式 review 与当前 V2 对应公式复核。本次没有运行作者脚本、数值案例、过滤器、模型或优化器，没有读取私有 NPZ，没有改 Git。GitHub 限流通知之后没有新增 Git 查询或重试；审计只使用此前成功取得的缓存。

| 主证明 | 完整阅读范围 | Git blob |
| --- | --- | --- |
| [近似 belief 策略界][A] | 1–195 行 | `36dd6d06d6e052bb40f1338fed2f9a1a860999c2` |
| [belief NDU 控制 V2][B] | 1–180 行 | `c3e0a47dd9a98e20e4b3cde8fe540c7945df2c4b` |
| [条件校准 V2][C] | 1–246 行 | `76cb088ef7ca76b831a0d8d9176aa1cc33f85d35` |

主证明 SHA256 分别为 `20ca12e6de5945af737d95c3bec2f785282e677f06e247a20d081367f1625127`、`14e4f546e2b5849e26835cd37f10d116530d90a74023e6b780e8bca1b0cccf49`、`bdca98b50b06f629ae03e98e9c9cbd8db2f8f2b5e9d92a013bbdf080e2d23ae2`。

## 1. 信息充分性真正提供了什么

belief V2 的控制状态是 `(k,S,b)`。`S` 必须保留影响合法动作、后继律和费用的可见信息，包括前缀、cell 状态、资源、时钟、版本、失败与 pending。隐藏状态、观察、动作和时域均有限，联合核已知；两个合并到同一 `(k,S,b)` 的历史，对每个共同合法动作要有同样的后继控制状态律和当前费用。这个等式支撑 Bellman 归纳；同维向量、相似 embedding 或相同隐状态均值都不能代替它。[B 定义与更新][B-state]

正文给出了明确构造：联合核预测可见标记，正概率标记用 Bayes 更新，再按有限动作中的固定 first-max 规则取得完整反馈。定理覆盖同一信息合同下全部确定、非预见、合法历史策略。它没有把有限树枚举称为多项式，也没有把有限 allocation 网格提升为连续全域最优。[B 定理2][B-theorem]

正文允许隐藏状态包含固定但未知参数，仍把已知联合核和初始后验作为输入，没有给出从 initial input 与最终 output 唯一识别联合核、后验或全部模型权重的方法。本次推论是：即使策略误差项为零，所得也是给定模型及策略类的控制结论，不是权重唯一性结论。单个终局表还不能恢复动作前的信息揭示日程；校准稿给出了终值表相同而反馈最优值不同的反例。[B 定义][B-state] [C 终局表反例][C-timing]

零概率占位后验只在预测质量为零时不影响递归值；真实观察进入模型零支持即违反原合同。近似模型界允许有界支持差，但要预先定义相关历史的合法反馈、失败与费用。这两条边界相容，都不允许事后加 epsilon 后继承旧保证。[B 零概率处理][B-state] [A 支持失配][A-boundary]

## 2. 部分观测与完整统计过滤族不能互换

belief 后验以 actor 能看到的历史为条件。校准证明要求更大的完整分析过滤族 `F_t` 下的条件律；它可以包含事实上已发生、但标签缺失的过去结果。actor 只能使用子过滤族 `O_t`。因此 belief 对控制充分，不自动意味着其预测矩就是 `F_t` 下的统计目标。[B 条件矩][B-moments] [C 样本合同][C-sampling]

belief 独立 review 的 M17 给出纸面例子：持久隐藏位已影响未读的过去结果，actor 仍保留一半一半的 belief，但完整统计过去已包含该位的信息；下一结果的完整条件均值与 actor belief 均值不同。V2 正文明确承认了这个区别。这是实际接线条件，不能只替换公式里的 filtration 名称。[B 独立 review][B-peer]

真实 checkpoint 实验必须说明片段是否独立重置、哪些参数/环境因素在片段间持久存在、哪些结果已发生但不可见、哪些状态影响未来。固定 encoder 桶内若因此改变条件律，就不能把桶当作同质上下文。更完整状态、经验证的近似压缩或明示的条件独立采集设计，均需要具体证据；这三稿没有替实际系统完成这一选择。[B 实现要求][B-implementation] [C 条件及接线要求][C-sampling] [C §8–9][C-implementation]

read/wait 例子说明新观察会改变后续输出；早/晚揭示例子说明同一终值分布也可因信息日程产生不同 NDU 值。比较 checkpoint 时须保持揭示、任务时钟和 backup 次数一致，否则效用差不等于 decoder 质量差。[B 三个例子][B-examples]

## 3. 误差传播有效，误差界的输入仍需证据

近似 belief 稿比较共同历史、动作、费用/终值时点与实际深度下的全部完整策略。核误差通过 `r=C(1+beta M)` 传播；同 law 的 continuation、费用、终值及完整反馈误差通过更紧的 `C` 传播。初始可见历史相同使 `m_0=0`，初始隐藏分布差从第一步开始计入。正文与 review 的常数、TV 半 L1 定义及两次统一模型误差得到的 regret 因子一致。[A 局部与策略界][A-policy] [A 独立 review][A-peer]

无小概率分母控制的是按真实历史概率加权的条件 law 差，不是每条罕见观察后的 posterior 都稳定。在线滤波仍要整张需覆盖反馈上的统一 belief TV 界；动作选择仍要真实完整 Q 的缺口或可信区间。平均预测 loss、单轨迹误差或近似 critic 的一步 backup 不能代替这些量。`r>=1` 时有限公式仍可用，但长时上界可能退化到盒宽 `M`；单调性条件不保证长期稳定。[A 在线滤波][A-filter] [A 边界][A-boundary]

只有初值、核、费用、终值、滤波与选择误差同在事先定义的有效事件上，才能继承另证的概率覆盖。HIA 可以表达概率向量、联合转移、版本、区间算子和成本记录，但表示能力不证明 learned posterior 正确。[A 实现与范围][A-boundary]

## 4. 自适应校准闭合的是条件统计推导

识别假设是每次真实选择上下文 `i` 时，`P(Y_{t+1}=y | F_t,I_t=i)=p_i(y)`。上下文、字母表、版本固定，选择可预测。条件 Bernoulli 指数矩、非负超鞅、可能未达到的第 n 次访问停止，以及对结果子集、上下文和计数的共同并集界，使访问、停止和完整策略可以在看过同一批数据后选择。它不要求访问独立，却要求完整历史条件律本身成立。[C 定理一][C-calibration]

缺失标签通过保留全部真实访问分母及经验补全集处理，不要求随机缺失。零访问是整个 simplex、半径一。如果试验是否发生都未知，或物理结果未定义，定理不能补造访问数。`preadmission rejection` 也不能冒充已执行神经操作样本，除非预先定义的本来就是包含拒绝及相关费用的另一种尝试动作。[C 样本合同][C-sampling] [C 缺失补全][C-missing]

共同事件上的概率不确定集合可包住一张完整可行反馈与真实最优值。不同历史若共享真实上下文，逐节点独立极值是一种放宽，不是所有共享参数耦合约束下的精确鲁棒博弈值。正文明确现有点概率 P256 核尚未实现概率集合优化；点中心接线可先用模型误差路径，但必须带完整策略求解缺口和向外数值误差。[C 策略及点模型接口][C-policy]

更新 encoder/模型后，可在可测版本起点冻结新合同，用未来合格访问及预分配、可求和失败概率取得跨版本覆盖。把旧数据重新分桶或换版本标签不自动有效。若要同一历史数据覆盖连续参数族，还需单独的统一函数族复杂度证明。[C 版本合同][C-version]

## 5. Review 链及历史缺陷

| 主题 | 本次全文读取的链 | 当前源级结论 |
| --- | --- | --- |
| 近似 belief | 30 项独立 review + root 接受 | 条件数学通过；自然核、posterior、覆盖及全成本继续未知 |
| belief 控制 | V1 28 项 + V2 6 项 delta + root 接受 | 有限观察、对称传感似然、固定 law/fee 的 Lipschitz 范围已明确 |
| 条件校准 | V1 26 项 + V2 9 项 delta + root 接受 | V1 保留阻断状态；V2 修复明确问题后按声明范围接受 |

校准 V1 的问题是实质性的：一般树提前叶的误差不能按最大深度多加不存在的收缩层。review 反例的真实差为 `1/16=16/256`，旧上界仅 `11/256`。V2 改为叶节点各自初始化并逐节点递推，只有全部叶深相同时才用层式公式。另两项修复明确完整/可见过滤族及零访问补全集。V1 仍为 `BLOCKED_V1_POINT_MODEL_SCOPE`，没有重标为通过。[C V1 review][C-peer] [C delta][C-delta] [C 当前公式][C-policy]

三组 root 接受记录指向的正文、peer 和 delta SHA 均与取回字节相符。正文首页“待审”是作者冻结时的历史状态，后续接受记录另存；不能仅凭首页判为未审，也不能把 root 接受算作额外独立证明。这些是仓库内源级审阅，不是新采样或模型运行。[A 接受][A-root] [B 接受][B-root] [C 接受][C-root]

## 6. 真实 checkpoint 对的接线义务

下表是由已读定理整理的具体工件要求，不宣称仓库已存在同名生产 API，也不对未审区域作不存在性断言。

| 对象 | 必须能审的材料 | 三组文档提供到哪里 |
| --- | --- | --- |
| 共同任务与版本 | checkpoint/依赖身份，目标、动作、可行域、揭示、评分、时钟与费用位置 | 给出相同性条件，未提供真实 checkpoint 对见证 |
| 初始及后继状态 | pre/post-state、可见性、reset、pending、资源、共享 capture、持久参数 | 给出充分性合同及 Bayes 构造，未识别实际 state-to-kernel 映射 |
| 模型及滤波误差 | 初值 `delta_0`、统一核 `eta_k`、反馈统一 posterior TV 与覆盖域 | 给出传播式，实际数值仍待证 |
| 真实条件访问 | 可预测动作、是否执行、全部失败/缺失、版本、因果及揭示时间 | 给出采集与补全合同，不从终局 plan 表补造访问 |
| 共同统计事件 | 固定上下文/critic、完整条件律、跨上下文/计数/版本失败概率预算 | 给出数学构造，未证明自然流或当前 encoder 满足假设 |
| 完整策略与数值误差 | 同一可行反馈的区间值、求解缺口、节点误差和向外极值界 | 给出接口；概率集合 solver 未由这批文档实现 |
| 改善与效率 | `L_new-U_old-E_new-E_old>0`；提案、采集、失败、通信、解码、验证的全成本 | 给出条件接受式，未知成本不得置零 |

这些义务来自状态、校准、版本与实现段落；工件组织是本次工程整理。[B §5][B-implementation] [A §6][A-boundary] [C 版本][C-version] [C 接线要求][C-implementation]

对原目标的判断：三稿能规范怎样比较并接受已构造的权重/策略提案，尚未完成仅由 initial input 与最终 solution 反推大模型全权重的构造或辨识证明，也未证明去中心化训练已经高效。下一步应把冻结 checkpoint 对、真实状态/访问和费用见证接入这些误差与共同事件接口；有限训练样本拟合、数据包变小或源码 review 数都不能代替这些见证。[A 范围][A-boundary] [B 范围][B-implementation] [C 状态][C-implementation]

[A]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/APPROXIMATE_BELIEF_POLICY_V1_ZH.md
[A-policy]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/APPROXIMATE_BELIEF_POLICY_V1_ZH.md#L41-L129
[A-filter]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/APPROXIMATE_BELIEF_POLICY_V1_ZH.md#L131-L164
[A-boundary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/APPROXIMATE_BELIEF_POLICY_V1_ZH.md#L166-L195
[B]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/BELIEF_NDU_CONTROL_V2_ZH.md
[B-state]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/BELIEF_NDU_CONTROL_V2_ZH.md#L5-L56
[B-theorem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/BELIEF_NDU_CONTROL_V2_ZH.md#L58-L86
[B-moments]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/BELIEF_NDU_CONTROL_V2_ZH.md#L88-L104
[B-examples]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/BELIEF_NDU_CONTROL_V2_ZH.md#L106-L158
[B-implementation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/BELIEF_NDU_CONTROL_V2_ZH.md#L160-L180
[C]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md
[C-sampling]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md#L29-L43
[C-calibration]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md#L45-L83
[C-missing]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md#L85-L111
[C-policy]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md#L113-L180
[C-version]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md#L182-L201
[C-timing]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md#L203-L214
[C-implementation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md#L216-L237
[A-peer]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/reviews/independent/INDEPENDENT_MATH_REVIEW_V1.json
[A-root]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/reviews/root/ROOT_SOURCE_ACCEPTANCE_V1.json
[B-peer]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/reviews/v1/INDEPENDENT_MATH_REVIEW_V1.json
[B-root]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/reviews/root/ROOT_SOURCE_ACCEPTANCE_V2.json
[B-delta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/reviews/v2/DELTA_REVIEW_V2.json
[C-peer]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/reviews/v1/INDEPENDENT_MATH_REVIEW_V1.json
[C-root]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/reviews/root/ROOT_SOURCE_ACCEPTANCE_V2.json
[C-delta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c472d736030e74df2e29a779d1ae96b0287d25e3/research/ndu_portfolio_continuation_20261229/conditional_calibration_v2/reviews/v2/DELTA_REVIEW_V2.json
