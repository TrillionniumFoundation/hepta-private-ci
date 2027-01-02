# Contact 求解器 Π 的实际范围、可观察信息与融合动作接合

状态：源码与解析接合；0候选、0solver、0模型、0H、0Rust、0CI、0普通ref。本稿不重复既有随机化纯化命题，不新增数值资格菜单。

## 1. 已有结论与本稿真正增加的部分

固定 a0d96e0a 的 OUTPUT_PORTFOLIO_SEMANTICS_V2_ZH.md，blob 145537207618ce6c6a9de804730c0fa39aacab60，8810 B / SHA256 68886d010cca9aa3aaf0cbf9b740daefb400cce968a4cc2214a5a5911d2b1b78，其命题1已经证明
J(Y_S)≤E_S J(Y_s)≤sup_s J(Y_s)，
并明确有限历史随机选择的条件纯策略可行性与平均预算例外。本文直接引用该结果。

本次增加的是：把这一前提逐项接到实际 finite_terminal_control/contact 的类型、准入、Bellman 和返回字段；指出缺失的可观察信息约束；给出满足当前结构准入、但不能直接代表隐藏状态控制的纸面反例。最后限定数值融合网格需要的接口和尚缺的全域误差来源。

原 Contact 唯一 actual 的 RESULT/START 已丢失，有限摘要复核单独记录。本文没有据数学接合升级该实际的原件验收状态。

## 2. 精确源码身份

| 固定对象 | 身份与范围 |
|---|---|
| finite_terminal_control.py | blob e794f2888901e088dd6d03d7b705d2129dd5a4b9；17505 B / 9e7061985d7877b0fcbe4c476b379992276378b1a6d0162bbe4581a14f9eb044 |
| contact_region_helpers.py | c6f254788ac04a21f07cd88912e69f364e3513a9 内9070 B / 0151c695891499cbac4c7fa9aeafa12df6fa8d8aa98f99a6dcae8a489828aba1 |
| contact_region_control.py | 同包8991 B / 4da07f58b204ae3dcfdced1d30ec321f6b4872db695d75126905693d768e888a |
| 新7调用资格/owner包 | 27ae53941cdd4796bb72c91265b666625e4a0802；286243 B / 4eca4165624366c48f2a84e76be3b7a2e2b96c176a0552fba616a9837533f962 |
| 既有完整源码独审 | 3961e04209df69cd309607e9bd2d553b3a58a4b2 |
| 既有输出语义命题 | a0d96e0a，research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/OUTPUT_PORTFOLIO_SEMANTICS_V2_ZH.md |

三个运行核在新资格包中仍为原字。全文审查和本次关键函数接合不涉及修改它们。

## 3. 当前数据结构到底定义了哪个 Π

核心类只有：
- Terminal(payoff)；
- Action(name, transitions)，每个 transition 为正有理数概率与 child 下标；
- Branch(actions)；
- Problem(nodes,beta,delta,lower,upper,lambda_upper,policy_scope,payoff_scope)。

admit 的实际结构条件包括：
1. 固定 tuple 节点，1≤nodes≤32；每 Branch 有1至4个唯一名称的 Action，edges≤96。
2. 每 action 的概率全部严格正且精确和为1；child 下标严格大于 parent。
3. root 无 parent；每个非root节点恰有一条 parent edge，不能由两个历史共享一个节点。
4. beta≥0、delta>0、终值在共同[L,U]，辅助宽域满足原支持上界。
5. policy_scope 必须等于 all_pathwise_history；payoff_scope 必须等于 declared_net_terminal。

第2、3项使结构为一棵有限展开树：逆着唯一 parent 走必然在有限步到root，不存在隐藏的第二个根或循环；不同 action/chance 历史拥有不同节点。

对这棵已经给定的树，核心定义的纯策略类恰是
Π_tree=∏_{h为Branch} A(h)。
即每个 Branch 任取一个列出的动作，包含当前策略下不发生的历史。不同完整计划可能诱导同一个law，这不影响最大值。

这是“该输入有限树上的全部历史动作组合”，不是所有真实模型、所有输出、所有输入总体或任意有限时域系统的全部策略。32/4/96等上限也使它不是任意大小有限树的无条件实现。

## 4. Bellman确实覆盖该声明树的全部纯策略

bellman 反向遍历所有节点。Terminal 存固定辅助终端效用；每个 action 计算其完整转移期望，并在该节点所有 action 中取最大值，写入 choices[index]。平局保留先遇到者。节点状态由完整节点下标区分，未强制跨节点共享动作或参数。

后向归纳给：每个子树的 choices 可独立拼成一个完整计划；当前 action 的所有 chance children 都由该计划覆盖，所以递推值是这棵树上该节点可达计划的最大固定辅助值。按此归纳返回 root 的精确 G 最大值。没有漏掉 Π_tree 中某个纯计划。

induced_law 从root质量1开始，按 choices 选action、沿固定机会转移传播质量；有限树保证终止。它随后核终端总质量1、精确一阶/二阶矩和非负方差。节点上的终值payoff和转移概率是声明数据，并非本函数实测。

这些事实也解释共享NN约束的界限：若两个历史的动作必须由同一个参数向量实现，或者多个分支的预算决定存在树内尚未编码的耦合，Π_tree可能包含真实家族不能实现的计划。函数开头文档明确不把结果称为 neural parameter family 或 expected-budget constrained problem 的解，返回的 physical_law_admitted/statistical_error_admitted 也都是False。

## 5. 既有随机化命题在这里何时可用

若以下接合成立，则同一树的完整随机历史类与Π_tree的最优J相等：
- 节点代表控制器实际可区分的观测历史；
- A(h)是该历史下完整且真实可行的动作集合；
- Action.transitions是给定该历史和动作的固定条件机会核，在策略比较期间不另变；
- Terminal.payoff确为同单位、同episode的完整净终值，含共同随机费用的联合影响；
- 固定私有随机种子后仍产生Π_tree中的合法完整计划，约束不只在种子平均意义下成立。

此时，条件纯策略与既有命题1逐项对应。至少存在一个确定性完整计划取得同一最优值；不要求所有最优随机策略都是纯的。

机会核可以依赖动作，也可以编码跨时间相关噪声的历史条件分布。这里没有额外要求各时间噪声相互独立。要求的是：条件机会概率是同一真实环境合同，且控制器没有提前获得未观察噪声。

scope字符串、哈希、typed receipt或完整概率总和均不能单独证明以上物理接合。当前源码没有读取生成器/RNG、完整费用owner、真实观察权限或真实行动目录来验证这些前件。

## 6. 具体新缺口：节点区分不等于可观察信息区分

类型没有 observation、information_set、belief 或 observable_history 映射；choices直接以node index索引。因此如果输入生产者把隐藏机会结果展开为两个可独立决策的Branch，核心会允许按隐藏结果选不同动作。结构准入无法识别这一信息泄露。

下面是纸面反例，未执行候选，也不要求增加资格菜单。

| 节点 | 内容 |
|---|---|
| 0 | 唯一动作，概率1/2到1、1/2到2；机会结果H隐藏 |
| 1 | 动作a到3；动作b到4 |
| 2 | 动作a到5；动作b到6 |
| 3、4、5、6 | 终值依次为1、0、0、1 |

所有边向前、每个非root一个parent、概率精确归一、仅7节点/6边/每Branch最多2动作，全部结构上满足当前准入。令support=[0,1]、beta=1/4、delta=1、lambda_upper=3/2，也满足目标/辅助宽域条件。

如果H在动作前可观察，允许节点1选a、节点2选b，终值恒为1。这就是Π_tree里的真实可行计划，核心没有问题。

如果两节点在物理控制器看来是同一观测历史，合法策略必须在两节点选同一个动作分布。任一固定动作或独立随机动作均得到公平{0,1}终值，因此
J=1/2−(sqrt(5/4)−1)/4 < 1/2。
而当前按节点独立选择的计划有J=1。两者差距不是contact近似误差，而是可用信息与策略类不同。

该反例没有推翻完整可观察树的Bellman或随机化纯化。它证明：把一个真实隐藏状态系统输入当前结构时，“全部节点历史策略”不能自动等同“全部可观察历史策略”。实际历史包括什么，必须在输入生产接口处证明。

## 7. 最窄接口补足；不改已冻核或原七例

可先在Problem物化之前独立保存一个语义见证：
1. 每个Branch对应的实际可见历史/信息状态完整定义和来源，不能只存摘要。
2. 真实可行动作到Action.name的映射、缺失动作/禁用原因及预算/权限/权重版本约束。
3. 每条概率的条件变量、机会来源、支持和近似误差；说明隐藏噪声是否被错误暴露。
4. 净终值的原评分、完整费用、单位和来源；quality_only不可改名net_terminal。
5. 每个完整choices计划的可实现性范围，特别是共享NN参数和跨历史约束。
6. 随机化条件纯策略仍在同一可行类的说明，不能由“平均预算通过”代替。

对真正完全可观察、已经展开的有限树，上述见证接合后可继续调用原核，不需要改变数学算法。

对隐藏信息反例，单加一个digest或声明verified=true不能修复。若给相同信息集加相同行动约束，原逐节点独立max一般已不成立；必须另用真实可观测belief/history模型并给出相应算法，或给出受约束求解方法。把两个节点直接合成DAG也不符合当前“一parent edge”准入。当前核返回的只是声明完全可观察树的值，可作为更宽松类的上界，不能称为原隐藏信息问题的可执行最优策略。

建议后继合同明确 returned_policy_kind=deterministic_contingent_plan、policy_domain=declared_finite_full_node_history_tree；物理信息可实现性保持外部未接纳状态。不要借文字接合将当前physical_law_admitted=False变为True。

## 8. 扩展随机化后，contact矩域/每格界的精确接点

三个 moment_bellman 只求同一Π_tree上的 min E[Y]、max E[Y]、max E[Y²]。在线性law混合下，这三个极值不变。helpers/contact_domain随后使用整个均值区间，包括跨零时最小均值平方0，而非只枚举纯策略的均值点。

因此在第5节前件成立时，原方差界
min{D²/4, max_{m∈I}(m−L)(U−m), q_max−min_{m∈I}m²}
也覆盖随机策略。不能误把“最大纯策略方差”当混合方差上界：常数±1各自方差0，随机各半方差却为1；当前矩域构造保留该值。

固定中心的G对law仿射，故其Bellman最大值仍覆盖随机策略。每cell的conditional upper只约束接触点位于该cell的策略；完整cover的max才给全域upper。返回的纯策略是整个随机策略类中的合法incumbent，但其接触点未必位于产生它的cell。

这一量词与保存的INTERRUPTED_SPLIT一致：左child upper可以小于返回策略的全局J；父cover在另一child未完成前保留。无需改双child事务顺序。

有限精度边界也保持：core的256bit/250000操作、256cell与实际时间/资源门可能先拒绝。不能把理想精确细分终止转成工程必达。另一个容易混淆的细节是 policy_lower=max(M,J_band_lower)：即使64bit root区间仍有宽度，精确M本身也是lower，不应仅以root宽度宣称存在不可突破的gap下限。

## 9. 同时数值融合权重如何成为真正动作

当前Action没有output tensor、融合权重、舍入方式、模型bundle或费用执行描述。其transition概率是机会law权重。把这些概率改成w，表示随机走一路，不表示同一场景计算两路再作数值融合。

要使w成为同时融合动作，必须在动作对应的真实执行合同中先固定：
- 相同输出空间、完整输入和两路生成版本；
- 同场景输出耦合以及实际sub/mul/add/输出dtype/舍入/clip流程；
- 包括两路生成与融合的完整费用及与质量的联合law；
- 给定w后的终值law与机会条件；如果融合影响后续观察/控制，须连同后续转移一起建模。

随后每个合法离散w才可物化为一个独立Action及其真实终值/转移law。当前每Branch最多4actions，不能无说明装入任意稠密网格；更大动作目录需要显式新版本资源合同，不是解释概率字段就能获得。

现有资料仅提供冻结权重的实际保存数据接合；root已明确没有可直接引用的整个可行域统一舍入/评分界。因此本稿不提供数值网格精度，不把一处实际w的误差外推全域。

若后续能证明对每个合法连续策略π存在合法网格策略π_h，且统一有 |J(π)−J(π_h)|≤epsilon_grid，那么原contact给出的声明网格gap可加此误差。若每个网格law还统一有声明值与真实值偏差≤epsilon_law，则真实连续最优与真实返回策略的差至多
epsilon_grid + contact_gap + 2 epsilon_law。
这里两个law误差分别来自最优侧与返回侧；不是把未知费用/统计误差设为0。

要取得epsilon_grid，必须使用全域输出/评分/费用误差及相同场景耦合。它可以接统一终值扰动界，但不能把random-router概率作为blend坐标。改变融合权重还改变后续转移时，一步输出误差并不自动控制整个终值差。该后继由root正在准备的新统一证明接续，本稿没有重复网格或模型实验。

## 10. 收口

源码确实完整求解其声明的有限全节点历史类；既有随机化命题可在相同可行类和信息前件下接入，三矩contact覆盖无新增数学阻断。实际新缺口在生产者把“节点历史”与“可观察历史”及动作可实现性相接：当前结构检查没有完成它，隐藏节点纸面反例可区分两者。

不需要改旧核以重复证明纯化；先补真实观察/动作/机会/费用的输入语义桥。数值融合全域网格界仍需真实统一来源，不能从已验证一个冻结权重或摘要身份推出。
