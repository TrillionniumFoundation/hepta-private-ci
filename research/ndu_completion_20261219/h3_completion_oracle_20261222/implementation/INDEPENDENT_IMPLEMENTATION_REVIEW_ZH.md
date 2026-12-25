# H≤3 完成约束有限 oracle：独立静态审阅

## 结论与范围

**静态审阅通过：在以下已声明有限、公开 belief、仿射合同内，未发现确定的数学或实现错误。** 已逐字阅读九个 payload，并对七个 Python 文件仅作 AST 解析。此审阅没有导入候选、构造 profiles、求解 Bellman、枚举政策、运行模型、采样、训练或执行资格；所有数值与计数是源码手推的预期，不是运行结果。

审阅绑定 SOURCE_IDENTITIES.json 中的完整 SHA。原两个核心的较早独审保存在 independent_core_review_v1；本报告补齐独立枚举、fixtures、预冻结期望、checker、入口和协议。源码及理论依赖在本次封存前后身份相同。完整读取工具包括核心 2a6244/0、参照 fa2012/0、fixtures 3b5b98/0、期望 169e0f/0、checker/协议 5237c1/0。

## 信息集与完成性

1. Node 以完整公开 action/receipt 历史区分；相同动作和 receipt 必须指向同一 child。child 的剩余时间、硬预算与该 receipt 的 duration/charge 相符。因此已公开收费和持时不能在同一公开 child 下偷偷改变后续可选政策。
2. 隐藏 u/bit 的决定性 refine/guess 发生在揭示潜变量之前；其后只有 STOP，终端才显示 u 或 bit。公开对照先 observe，再选择。当前 fixtures 没有把隐藏原子扩成可独立决策的可见分支。
3. 该结构仍要求输入已经是正确条件化的公开 belief 核；validator 和 public_view 字符串不证明任意潜变量模型的充分性或 Bayesian 条件化。独立 reference 共享这份已声明 kernel，不是第二套物理生成模型。
4. 每个严格正概率 outcome 必须付得起本步时间/硬费用，并具有可完成后继；先算布尔 viability 再取仿射最大值。恰零分支保留在语法库存，却不约束实际完成性。无 epsilon 截断。
5. 未完成状态不能直接 STOP；mask 已完成仍须付 STOP 结算费用/时长。已 committed 节点则可有空 policy。不可行是 None，不能与价值 0 或负最优值混淆。
6. STOP 后吸收，终端 payoff 折扣到共同 root 截止。beta 是单位物理时间折扣，不是此前 CE 风险参数。局部 flow 已声明为本步折扣净收益，硬 charge 与效用费用的单位可以不同。

## 两种算法与同一见证

Oracle 递归读取已可行 child 的值，按菜单顺序破精确动作平局；所有正概率路径的同一公开节点共用同一个动作。replay_witness 用返回的同一 policy 计算完整路径收益、累计 charge、剩余预算与终态。

独立参照只导入 Fraction 和 product，不调用 Oracle/safe/viable/solve。它从所有非 committed 语法节点的原始菜单笛卡尔积开始，空菜单以 None 占位，再自行逐路径筛拒。终端项直接使用 beta**root.remaining；DP 使用局部折扣递推。best=None 保留负最优结果。

checker 将 DP 的可达 policy 填入原始完整 assignment，交独立评价器。它比较同一 policy 的可行性、价值、费用、逐叶 path/probability/value/charges，并检查其属于全部枚举得到的最优可达政策。没有拿最便宜见证为另一个最优值背书。

off-path 赋值不同不代表新可达政策或独立样本。tied_actions 仅是当前节点动作并列；“唯一 root 动作/下游二选一”的 fixture 明确防止将其当成完整政策唯一或训练梯度的严格政策 gap。

## 关键手工预期

| 范围 | 独立手推预期 |
|---|---|
| 公开相反 u | 最优值均 31/40，但动作分别 refine0/refine1 |
| 隐藏/公开 u | 13/20 与 31/40，信息差 1/8 |
| 隐藏/公开 bit | 可测最优 1/2 与 1 |
| 正概率高费 | p=1/4 和 1/1000 都不可行；均费低于预算不够 |
| 恰零高费 | 执行忽略该分支，值 9/10，实际叶硬费用 1 |
| STOP 费用与时长 | 两个可行结算值均 7/80；没钱/超时分别拒绝 |
| committed 与 h=0 | 空 policy 值 3/16；已完成 h=0 付费 STOP 值 13/20 |
| 负值 | negative_only 为 −1/4；discounted_path 为 −3/40 |
| 同见证预算 | B=1 选 a，值 2/5/费用 1；B=2 选 b，值 4/5/费用 2 |
| 规划费用 | 计入 1/4+1 超预算，不可行；删费对照才得到可行值 0 |

三个 H=3 新 kernel 的偏好 w 固定在 1/4、1/2、3/4，形成控制/偏好漂移均为 0。它们不是此前真实 HCSN 或一般形成动力学的执行。

端点下 joint 的最优条件终值均值为 59/64，折扣费用为 19/1000，根值 8359/12800；seq 终值 311/320，折扣费用 297/5000，值 207711/320000，joint 优势 79/20000。中点 joint 终值均值 57/64、值 40337/64000；seq 终值 306/320、值 102033/160000，seq 优势 2381/320000。端点各有 9 个最大 raw assignments 但仅 1 个可达最优 policy；中点有 324 个 raw maximizers、4 个可达最优 policy。各 kernel 的 729 个 raw assignments 均可行。

全部 28 行手工对照与冻结表一致：215 nodes、172 actions、187 outcome atoms、2235 raw assignments、2224 feasible assignments；8 个不可行 root、2 个负最优 root。全表最大 raw assignments 合计 362，可达最优 policies 合计 26；后二项是独审补充手算，不冒充新的执行计划检查。

612 科学检查的拆分是 28×(1 个独立选中政策可行性 + 20 项) + 顺序/总数 2 项 + 22 个对照。2506 科学 records 是 28 profile + 215 node_solution + 2235 raw_policy + 28 case_result。checker 的实际循环、命名去重和终态计数与此一致。

## 入口、保存与失败边界

导入本地候选之前，入口核 -I/-S/-B、optimize=0、__debug__、正式 freeze SHA、源码目录闭包、逐源 bytes/SHA、解释器与 stdlib 身份，以及绑定真实 Git 发布的收据。导入后、构造 profiles 前再次检查 loaded-module 闭包，结尾重复身份核验。

外部执行请求仍必须按协议提供独立 fresh pycache 路径与完整实际 runtime 清单；本审阅没有构造这些环境元数据。源目录不能混入 CORE_MANIFEST、静态回包或其他可遮蔽模块。单进程候选不启动科学 child，正式 H 工具直接拥有该实际进程。

日志逐条 flush/fsync；首个不相等即停，失败保留 partial count、traceback 和已有记录。末尾 RESULT/MANIFEST 的 I/O 或 deadline 异常可以发生在内部 passed 已形成之后，所以必须将真实外部非零退出判整体失败，不能仅消费 RESULT.passed。实际 stdout/stderr、双 EOF 和权威终态另行保存。

内部 60 秒从 main 入口算起，检查发生在受控边界；建议外部 90 秒不是对不可抢占 I/O 的数学绝对上界。本静态审阅不承诺性能、完整执行时间或任何未观察的通过状态。

## 明确保留的限制

仅当前有限公开树与仿射 aggregator；全部 fixture 只有一个硬资源分量。代码支持最多四分量不等于已完成多维资格。未求一般非线性 A、受约束共享 actor 的最优政策、连续控制/PDE、隐藏信息 oracle 或真实四模态策略。没有新增训练，也没有重跑旧成功实验。
