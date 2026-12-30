# 固定 DS 保存图到共享 actor gate 的有限输入通路

## 交付状态

本包是独立的 **source-only、未执行** 后继。它不修改 DS `bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758`，也不修改原独立区间 gate `846e5ce819e374c885cea81538affcc3cb4939eb9818d09c3c89f6380710b347`。原 gate 完整字节放在 `gate/VERIFY_ACTOR_INTERVALS.py`。全部实际输入 descriptor、root approval 和新执行结果仍为空；模板不是可直接派发的 normal。

补齐的内容是完整、有限的输入路线：

1. `source/EXTRACT_DS.py` 从原 DS **成功 producer 和成功独立 reader** 的两份完整归档、原 normal/receipt/source-close 中提取有限图。它使用原字 inert decoder；不导入 DS 数值、模型、codec、native 或原完整验证器。
2. `source/MAKE_ACTOR.py` 只打开 `VISIBLE_GRAPH.json` 和预先固定的参数，生成一对共享 actor 的预测记录。可调用的纯函数为 `wa_actor.infer_current(visible_node, weights)`。
3. `source/MAKE_WITNESS.py` 分别使用 baseline 的孩子、proposal 的孩子和全合法动作的最优包络孩子，产生原 gate 所需全部平方根区间见证。它明确执行新的有限有理数/isqrt 工作；不把这部分说成零数值计算。
4. `source/VERIFY_ROUTE.py` 从完整已完成阶段的原字输出独立核对图、actor 特征、共享参数、分数、选择、八项 gate prerequisite 和新算术计数。它不求平方根。
5. 原 gate 以独立 CLI 消费 `GATE_INPUT.json`，用不同的方差表达式及平方不等式核算全部区间、own-policy 递归、改进界和有限类 regret。它不导入新 witness generator。

本包没有运行上述任何入口、DS producer/reader、模型或原数值 helper。只进行了源码读取、文件复制、AST 与元数据/字节核验。

## 真正已有的数据与必须新增的数据

| 项目 | 原 DS 保存原件是否已有 | 本包做什么 |
|---|---|---|
| 两个实际请求、固定 W、完整合法节点/孩子 | 有；`ds.complete_generation_row_index`、`ds.current_node`、`ds.complete_node_children` | 逐节点 identity、ACK、前驱、history、cash、时钟和 action mask 连接 |
| 每个可 flow 当前节点的 16 原子条件 law | 有；`jw.complete_current_signals` | 保留固定 T,A,I,V 次序、完整概率、同 parent 关系；不重算 kernel |
| 四模态硬收益、整图 seal 后的原 target release | 有；`ds.bound_hard_return` 等 | 读 exact Fraction；核原 mean/min 合成及先后 ACK；不读取新目标、不重跑 codec |
| root/emit/refine/flow、decision/entry/reset 费用 | 有；`ds.original_and_new_fee_contract` | 前四项逐字接入，后三项严格等于原 `1/2000` |
| 原五类 own policy、dynamic 全合法动作区间 | 有；`ds.complete_class_node_value` 与 comparison | 原样保存为 teacher 原件投影，不作为新 actor 输入 |
| 新共享 actor 的逐状态预测 | 原 DS 没有 | 在只含当前可见资源的文件上执行小型固定 source actor；不训练、不执行原模型 |
| 新 baseline/proposal 的 own children 全动作区间 | 原 DS 通常没有 | 一次有界新 witness 生成；各自使用自己的孩子，禁止借用 teacher 孩子 |
| 新 actor 真实在线集成/训练/泛化 | 没有 | 仍未实现、未资格化；不能由本包离线算术推出 |

## 状态可见性是明确、有限的

九个输入为常数、剩余 flow/2、剩余 reset、cash/(1/16)、entry-paid、physical-ticks/32、第一次实际原子为 0/15 的两个指示量、最后一步是否 reset。另有原合法 action mask。它们来自当前实际状态和已发生历史，均不读 target、hard、teacher Q、概率、未来子节点或 row identity。

这只是一个可部署的**资源状态 actor 函数**。它刻意没有读取 input content、完整物理状态、cache 特征或持久 raw/output 内容；因此不能声称这些九维特征已经充分，也不能把不同 current 的同特征状态当作同一物理状态。`VERIFY_ROUTE` 和原 gate 均要求相同特征字节加 mask 得到相同选择/分数。模型类因此可能存在 alias regret，原 gate 会保留相应误差上界。

该纯函数的合法 mask 仍须由真实当前状态的原预算实现提供。把函数接到新的在线控制循环、训练其参数、替换当前模型 policy，都需要另一个明确 profile。本包不把保存图中的 counterfactual policy 评价冒称已执行了该 policy 的 live rollout。

## 固定研究范围

父图是 DS 的受限稀疏两 flow/一 reset 图：root 只允许 U flow；第一次实际原子 0 或 15 后才开放三份额/一次 reset；没有 root reset。每 row 最多 211 节点、13 flow 动作、208 flow 分支、2 reset；两 row 最多 422 节点、26 flow 动作、452 个含 Stop 的合法动作。

这里的 `optimal` 只针对这个完整、明确的有限合法动作集合。它不是全部连续 allocation、全模态 818 图、任意深度、可更新 W、普通 codec 或一般 inference 的全局最优。teacher 的 selected-own upper 也从未被当作 optimal upper。

同一固定请求测度始终是 `μ=(1/2,1/2)`。原 DS 的 `parent_nu`、全部旧 comparison、owner、normal、原接受/失败结论均保留。新候选的 gate 报告另列，不能改写旧结论。

## 有界新工作

单个 actor pair 最多 78 个 action-risk enclosure，加三个 fixed-μ initial enclosure，共 **81 enclosure / 162 isqrt**。Stop/reset 只做有理加减和向外网格舍入。新 generator 使用 centered variance；原 gate 使用 pairwise variance，不找平方根，仅核保存的两端平方不等式。

每个已登记 case 最多 80 个九特征 action score，即 720 个有理乘法。`data/ACTOR_CASES.json` 固定三例：完全相同 Stop policy、Stop 对固定 U、固定 U 对历史/资源可见的 reset/TA/IV policy。三例都应保留，不依据收益挑选后再报告；如果某例失败，保留完整失败 prefix，不自行改 key 重试。它们不预设任何改善结论，全部实际结果为空。

提取阶段会完整流读原 51 GiB 上限逻辑 archive（两片且不重组第三档）及原 reader 至多 3 GiB+16 MiB 的 archive。该阶段的有限工作钟是 fail-closed 预算，不是对磁盘吞吐的时间保证。详见 `RESOURCE_AND_FAILURE_ZH.md`。

## 运行前仍欠的实际前提

必须取得同一 bfd325 的完整成功 producer、完整成功独立 reader 及根实际准入。模板中的空值不能由 source-only 文稿或以前其他 profile 的 PASS 代填。如果实际 DS 尚未完成，则目前阻断点是实际来源，不是再启动一个 DS producer。

根应先完整审阅本包，再填写正式原件 pins、独立输出目录和 normal 的 host/executable/source/input。执行顺序及最小命令见 `EXECUTION_PROTOCOL_ZH.md`；源文件自身没有 H、service、subprocess 或 Git 调用。

