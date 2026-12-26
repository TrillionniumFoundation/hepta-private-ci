# 原 E6 / 单一三偏置候选：新的未执行 holdout 入口

本目录是源码准备。候选身份和 seed 都尚未绑定；没有新 world、模型调用、PMF、测试或拟合结果。它承接已经准备并完成合成资格的 FullActor 字级入口，不把那一批旧 TRAIN 核对当成新泛化数据。

## 1. 固定任务及阻止提前执行

唯一主比较是原 E6 与一个固定 R=1.0 三偏置研究候选。先由原完整 Actor 入口实际核对全部旧正占用状态，得到原可信终态；然后本入口绑定该候选的32字节、完整原 checkpoint 和上述完整 Actor 的实际 source/request/approval/result/terminal。第四 belief 字和全部其他参数保持原字。候选逐字等于原 E6 会在新 entropy 之前拒绝，因为同一模型不可能证明严格质量提高。

原 FullActor `RUN.py` 身份固定为25954字节、SHA256 `1f7e2abc653bff460ae09260bef759a856ed890463e7d943e3a480d49f3f3b17`。它所绑定的 freeze/protocol 必须由本轮根审请求显式指定，并与原真实 request、approval 和 result 一致。这允许根代理把已经审阅的上游 Colab/本地来源差异准确绑定到其实际版本，不从云端 schema 推断成功，不用旧 tiny 的 source freeze 冒充未来真实 Actor 版本。

`REQUEST.template.json` 保持 `prepared_unbound=true`、candidate/source/input/terminal 未绑定；实际 `REQUEST.json` 必须另经根审形成。`RUN.py` 在加载 NumPy、构建 Actor 或获取随机输入前就拒绝该模板。实际请求中的 `seed_identity` 仍须为 null，表示该次唯一入口将先持久化 entropy intent，再取得唯一新的32768字节随机 tape，保存成功后才构造 world。它不接受外部挑选的 seed，也不支持自动恢复采样或失败后重抽。

## 2. 完整原模型与信息合同

使用原 `joint_deploy.py` 的完整 represent、48×85 第一层、tanh48、完整4×48第二层与四元素偏置加法；没有159 surrogate、重新计算 teacher、改动 core 或缩小 GEMV。两个 Actor 各构造一次，每个新的物理状态/模型最多 predict 一次；同一个 world 内跨两个评价 law 和精确费用别名可复用该动作。缓存绝不跨 world。

模型输入只包含原 public 和原 physical state，其中 charges 是原 F64 状态字段。独立评价 law、该 law 的真实 posterior、形式精确累计 fee 及统计 cohort 都不是模型特征。每个实际 predict 有 intent/return、原输出字、原六动作 mask 和最低索引 tie 核对，并在前后只读检查浮点控制状态。原 E6 和 candidate 的完整参数、core arrays、tables 在开始与结束逐字核验。

独立评价 law 只读取原已固定的 `joint_law.py` 与 `truth_transitions.npz`；后者是原冻结评价定律的数值表，不是旧 TEST 观测。新入口的输入目录只有9个预声明文件，禁止混入旧 TRAIN/TEST、目录符号链接或其他 checkpoint。原 law 中的已审 checked-matmul 行为继续保留；模型自身的 NumPy MatMult 不改写。

## 3. 一次新抽样和完整条件分布

固定1024个采样块，每块各一个 IID 与 OOD world，共2048个。每个 world 使用新 tape 中独立声明的128-bit区块，显式初始化原 NumPy PCG64，再调用原六次 choice 的单次 proposal。保留重复 world；不查旧样本唯一性，不重抽，不先筛选困难 world。独立抽样是外部随机性模型假设，seed hash 本身不证明 IID。

每个 world 计算两种 law × 两个实际 Actor 的4个条件联合 PMF，共8192个。使用原 F64 边概率的精确 Fraction，并按该行精确总和归一。累计 payoff fee 的轴独立于原状态 charges；终端调用数是 global tick+1，STOP收益为−fee，CALL/PUT为±1−fee。完整联合 P(X,N)、其 payoff marginal、calls 恒等式和有限支持逐项核验。

每个 cohort 的风险是先以相同 world 权重混合完整 payoff 分布，再取最差5%的 CVaR。有限样本的描述性数值区间使用 Q96 向下概率质量及两端单位质量补全；它不是总体置信区间。

## 4. 固定总体确认门

固定候选 η=1，不从新数据选择。父策略阈值网格分别为480/300/729点，来自已有政策无关费用字母表及2^-38误差合同。新入口逐原子确认支持覆盖。两种 law 的 IID、OOD、pooled 所有坐标共同形成3030坐标族，α=1/20、log上界12、原向外数值核和单侧 empirical Bernstein 不变。

pooled 的统计单位为一个 IID/OOD world 对：在相同阈值下先平均两部分函数值，再累计一次平方，因此交叉项保留，n=1024而不是2048。六组结果全部输出，主要确认门为两种 law 的 pooled 行均满足 mean/risk/calls 不退化下界及 J 严格改善下界。程序即使数值门通过，也只返回 `PENDING_TRUSTED_TERMINAL`；必须由外层确认原终态、原件及抽样来源后才可解释总体结论。永不产生生产采纳权限。

失败或负下界不等于证明没有改善。禁止根据这一批数据改候选、η、world数、置信门或采样 seed。有限样本覆盖按原独立抽样模型下的无条件概率解释；不得把“运行完成”这一可能依数据而定的条件再当成额外保证条件覆盖率。失败时不作质量确认，也不重抽到成功。

paired percentile bootstrap 只保留方法接口，本轮计划执行次数为0。若未来单独增加，必须成对重采样完整 world、每次重新 pool PMF 后算 CVaR，并明确它在离散 VaR/ties 下只是近似不确定性评价。它不得替换失败的预先固定同时门。

## 5. 与既有训练比较的边界

本轮只有原 E6 和这一个三偏置候选。此前已完成的159 Direct/Adam、147头编辑和其他训练实验各有其原信息、teacher、目标与参数域；本入口不加载它们，不把它们当作相同三偏置目标下的 BP 对照。它们的原失败、零选择和成本账保持不变，可以在研究总报告中分开陈述。

若未来做同三偏置域的传统训练比较，须另行预声明训练数据、目标、梯度处理、预算、停止规则、候选固定时刻和新评价样本，并保留原 E6 的零增量 forward 语义。本轮不得为补一项比较临时改变 teacher、给予另一 law 的隐藏信息或使用已经曝光的旧 TEST。

## 6. 成本与固定上限

合成资格拟使用原 CPython3.11.15、NumPy2.3.5、OpenBLAS0.3.30 单线程：16方法、40个声明的顶层 API 检查（17返回、23预期拒绝），其中4个手算 toy 条件 PMF；无实际 Actor、新 world、真实 entropy 或旧 TRAIN/TEST。嵌套统计 helper 不另计为这40个顶层调用，其计算时间仍全部入账。只有一个 fake entropy callback，真实 os.urandom 调用为0。预算为1CPU、512MiB、nice19，CPU30/35秒、alarm45秒、外层60秒及3秒grace；来源与数值环境前后均核。

未来实际入口的拟定预算是1CPU、2GiB、nice19，CPU1800/1810秒、alarm1860秒、外层1900秒及5秒grace。运行前要求主机 MemAvailable 至少6GiB、输出文件系统至少1GiB；每工件128MiB、总工件512MiB。不够就保留原失败，不在相同任务中提高上限或重抽样。此预算尚待根审授权，不能据预算大小推测已完成。

8192是完整条件 PMF 数，不是 Actor forward 数。forward 由实际可到达物理状态、两模型及缓存命中决定，逐 intent/return 计数；每个返回所隐含的原 W1/tanh/W2/add/sigmoid 工作单列为源码推论，不伪称独立 BLAS 仪表计数。Oracle posterior、outcomes、successor、检查过的 matmul、精确费用/边/PMF工作、字母表与统计初始化、模型构造、NumPy冷加载及实际CPU/wall全部记录。真实 entropy 计数仅指预声明的新 world tape 获取，不声称整个 Python/NumPy 导入过程没有其他操作系统随机性。

alarm 在最终 after/hash/输出开始前取消，结果显式记录这一边界；外层仍保留独立期限。不得将 alarm 秒数称整个含清理任务的强制上限。supervised cgroup 只界定本子进程，SSH/metadata控制与其他主机服务不在其中。

## 7. 必须依次完成的阶段

1. 完整源码、请求模板、环境与手算菜单冻结；候选与 seed 仍为空。此阶段只 AST/打包，不导入任何研究模块。
2. 根审后可将原字 source ZIP 放入独立 ROG 目录，再按唯一 key 执行一次合成资格；原失败不覆盖。
3. 等待单一 R1 候选及其完整 FullActor 实际核对通过，收齐原 request/approval/binding/result/trusted terminal；由根代理验证来源、准入及非重跑身份。
4. 将这9个实际输入、此前 FullActor 的 entry/freeze/protocol 和 candidate32B 绑定到新的请求。seed_identity 仍为 null；根另行批准唯一实际入口后，才可获取新的随机 tape。
5. 回收所有原件、数值前后门、完整输出与原作业可信终态。程序内部通过只形成待外层确认的研究证据，decision=null、production_eligible=false、adoption_authorized=false 始终保持。

截至本源码准备，没有执行本轮16方法、任何新 world、实际 Actor、条件 PMF、统计门或 entropy；没有改写 checkpoint，也没有新候选选择。
