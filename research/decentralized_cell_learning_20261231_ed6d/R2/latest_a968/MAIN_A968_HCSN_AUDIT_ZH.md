# HCSN 最新停止场、先验与参数编辑：固定 a968 只读增量审计

## 0. 身份、范围与结论

**固定仓库：** TrillionniumFoundation/hepta-private-ci  
**固定 commit：** `a9685740129f2033fb1d9d8764977e6da1605fc0`。本审计没有跟随浮动 main。  
**工作类型：** 论文与源码静态审阅、既存 JSON 结果读取及结构核对；本审计新增科学执行、模型前向、原生编译、owner 写入、发布均为 0。

这次增量确实缩小了一个明确的研究缺口：在**已知观测概率、固定有限目标、可表示的有理输入及有界状态数**下，可以把条件未来决策编成精确表头，并在改变初始先验、剩余额度或允许的目标参数时，生成新的明确身份工件。有限额度和有限终端效用已有实际执行记录。多观察通道的推广以及固定策略统计缓存的无求解编辑，目前在本 cut 中仍是条件定理，不能登记成已运行实现。

这些结果没有证明：从自然 Agent/MCP 轨迹识别正确观测模型；不同来源模型的表征可自动合并；真实 owner 的剩余额度、权限和截止时间已经被验证；编辑后的真实任务净收益；或者用这些算子全面取代 BP。它们解决的是**特定已声明决策模型内的精确编译与条件未来等价**。目标本身改变或同一策略换坐标，也不是在固定任务上取得学习收益。

根代理提供的全仓树审计为：a968 含 42,428 个 blobs、6,852 个子 trees，含根共 6,853 个 tree 对象已重算；7600→a968 新增 496、修改 6、删除 0 个 blob 路径，整个 codex-rs 子树未变。**该完整树统计由根代理取得，本子审计没有重新遍历全仓，也不据此宣称重新语义审阅了全部 Rust。** 本文的逐件阅读范围见第 9 节与 READ_SCOPE.json。

## 1. 证据分层

| 项目 | 本 cut 已有内容 | 已有实际资格 | 应保留的边界 |
|---|---|---|---|
| 任意有理先验、单二元观察通道 | 两种不同编译/加载 profile；有限赔率轨道与精确 Bellman 解 | 32 位 profile 原记录为 13 头、70 行；跨旧/新实现另有 16 案例的派生摘要 | 不是覆盖连续全部先验的单个有限表；不同 profile 不能静默互换 |
| 有限观察额度 | 状态显式包含净证据与剩余次数；精确条件未来重基 | **6,328/6,328 检查，53 个主要头、536 行**；原单次本地执行成功 | 真实 owner 计数、物理 deadline、native、签名、生产采用均为 0 |
| 有限终端效用 | 任意允许的有限动作效用、可能为负的效用、正观察成本；独立稠密 oracle | **15 头：13 个直接编译、2 个正仿射变换**；44 行、166 个 Q | 2 个变换改变目标并保持策略，不是同目标收益；0 原生和真实样本 |
| 多观察通道参数场 | 有限 continuation envelope、有限策略改进、固定策略 H/M 缓存与新目标核验定理 | 本次读取的该研究目录只有理论及独立审阅；tools/hcsn 目录未见对应多通道实现 | source/theory 状态；未把单通道 N+1 或三对角求解优势错误搬过去 |
| Colab 任意先验资格 | 原请求、计划、相同幂等身份恢复说明 | **UNKNOWN**；没有已确认分配、执行、结果工件或释放 | 本地可移植性不等于云执行成功 |

原始来源：
[有限额度 STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/STATUS.json)；
[有限额度 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/RESULT.json)；
[有限效用 QUALIFICATION](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_finite_utility_stopping_20261231/QUALIFICATION.json)；
[多通道 THEORY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_multi_observation_parameter_field_20261231/THEORY_ZH.md)；
[云端 CLOUD_STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_arbitrary_prior_20261231/CLOUD_STATUS.json)。

## 2. 任意先验：补上了什么，尚未补上什么

### 2.1 有限化定理的实际条件

在固定静态隐变量 H∈{0,1}、已知对称正确概率 p>1/2、给定 H 后条件独立的二元观察模型中，先验赔率 O₀ 与似然比 λ=p/(1−p) 生成 Oₖ=O₀λᵏ。对于正成本 c，准确率目标的继续区间位于 (c,1−c)。因此一条给定先验赔率轨道只需要有限个内部状态；区间外必须停止。

所有允许表策略均为 proper 是关键前提：每个观察方向的概率有统一正下界；有限窗口内一串同方向观察会退出，故策略值可由有限线性方程唯一解出。之后才能使用 Bellman 校验、策略改进和可选停止证明。它不是“任何未知非平稳轨迹”都满足的结果。

单通道、停止/观察两类选择时，从全停止策略出发严格开启观察可给出 N+1 次策略评估的结构界；三对角求解的算术调用复杂度不是任意精度有理数的位复杂度。生产预算还会拒绝输入位宽、内部状态数、运算数或工件尺寸超限。理论上允许某个有理先验，并不代表某个 32/64 位实例一定接收。

特别重要的修正是：边界 Q 必须使用真正相邻后验的停止值，不能把边界粗上界 1−c 当作实际价值。旧/新实现对照中有专门覆盖这一点。

来源：[任意先验停止理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_arbitrary_prior_stopping_20261231/THEORY_ZH.md)；
[64 位先验状态构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/tools/hcsn/binary_stopping_field_20261231/arbitrary_prior.py)；
[64 位求解器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/tools/hcsn/binary_stopping_field_20261231/arbitrary_solver.py)。

### 2.2 必须区分三个 profile

| Profile | 本次核对的加载/验证路径 | 成本与兼容性含义 |
|---|---|---|
| binary_stopping_field 的 64 位任意先验头 | 加载重建声明对象，并重新求解、比较规范工件 | 加载不是只核验一个摘要；重求解成本应计入验证与迁移 |
| arbitrary_prior_stopping 的 32 位头 | 重建赔率网格、边界与任务，核验保存的 Bellman 行；加载不调用求解器 | 可以把编译和使用分开计费，但解析、网格重建、逐行校验仍有成本 |
| finite_utility_stopping 的有限效用头 | 独立 schema/runtime/source 身份；重建网格及终端效用，再检查完整保存行 | 不是前两者新增一个参数就自动兼容；运行时源码和完整 Python 版本参与身份 |

32 位 profile 的原资格记录包含 13 头、70 行、448 次新稠密参考系统、128 次保留策略残差复用、59 个负面控制、13 次同进程保存/恢复，内部计时约 31.434 秒。独立 record review 的 3,919 项检查是在审这些原结果，不是再运行 448 次求解。冷进程、native、CoreVM、GPU、自然样本均为 0。

旧/新实现的 CROSS_VALIDATION_SUMMARY 明确是**派生摘要**：16 个共同可接受案例、122 状态、366 个 Q、32 个条件链，报告精确差为 0；weak_signal 的 109 内部状态被 64 状态上限拒绝。该 cut 的原始比较结果 JSON 尚未上传；不能把派生摘要冒充原始执行日志。本次也没有重新运行比较。

当前总 README 已把三个 profile 的关系说清。归档 v1–v3 中“唯一 canonical compiler”的历史文字不应覆盖今天新增的独立 profile；也不能把归档解释器版本可移植性转授给未执行的新 runtime。

来源：[profile 对账](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)；
[32 位 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_arbitrary_prior_stopping_20261231/qualification01/RESULT.json)；
[32 位记录独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_arbitrary_prior_stopping_20261231/qualification01/INDEPENDENT_RECORD_REVIEW.json)；
[跨实现派生摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_arbitrary_prior_20261231/CROSS_VALIDATION_SUMMARY.json)；
[当前总 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn/README_ZH.md)。

## 3. 有限观察额度：条件未来等价已实测，真实额度来源尚未闭合

新有限状态不是只记净正负证据 k，而是记 (k,h)，h 是剩余观察次数。初始额度 H 的三角网格有 (H+1)(H+2)/2 行，包含未被当前最优策略实际访问的反事实预算行。h=0 时观察动作不可用；源码用 null 和 action mask 表示，不能用数值 0 冒充可选动作价值。价值按 V=S−cT 分解，0≤T≤h。

重基从原当前行的后验创建新初始先验，同时**继承当前 h**。条件未来子图中的动作 mask、全部 Q、后继与价值完全匹配。已经发生的成本是沉没成本，不能通过换初始先验退款；两次相反观察使净证据回到 k=0，也不恢复原 H。

原实际控制中的“正、负”序列由 H=3 到 h=1、k=0，已花模型成本 1/32，未来值 47/64、未来期望步骤 1。来源同时明确：
- 这些是数学 fixture 内的两次观察，未证明真实 owner 消耗了两次；
- 不持有真实 owner 状态的验证者，无法仅靠工件识别“拿合法旧行冒充当前行”；
- deadline 还需要经过测量与权限约束的单步最坏耗时、迁移保留开销和真实时钟，不能由 h 自动推出。

### 3.1 实际结果与计时的准确口径

本次完整取回并解析 RESULT.json，核对 check_count、checks 数量及全部 accepted 标志、主要数组与统计；**没有重新计算每一行数学值，也没有执行源码**。原单次执行记录为：

| 原记录项目 | 数值 |
|---|---:|
| 检查 | 6,328 / 6,328 |
| 主要头 / 主要行 | 53 / 536 |
| 使用的 H | 0、1、3、6 |
| 拒绝记录 | 459 |
| 显式构造尝试 / 完成 | 70 / 60 |
| 显式加载尝试 / 完成 | 595 / 590 |
| forward / observe 调用 | 589 / 226 |
| proposal 尝试 / 完成 | 542 / 541 |
| verification 尝试 / 完成 | 546 / 536 |
| 生成条件策略 / 根策略估值 | 2,984 / 21,790 |
| 标量参考尝试及完成 | 1,244 |
| 映射行 / 映射反事实边 | 3,119 / 3,498 |

H=64 是允许输入上限，不是本轮已覆盖的最大 H。调用数是显式 API 计数；loader、proposal 内部仍可能重建，不能写成所有底层算术成本。源码明确没有把这些计数叫作位操作计数。

RESULT 计时约 17.136601303 秒，范围到结果写入前；独立 receipt 为 17.150988345 秒，范围是模块进入到 RESULT 回读，早于 receipt 自身、stdout 和进程退出。它不包括完整 Python 启动，不是完整进程墙钟。terminal 原记录仅一次、exit 0，内部 60 秒/外部 90 秒预算，Python 3.12.16、Linux x86_64。新外部样本、provider、native、模型训练、owner 写入、签名均为 0；production_adoption=false。

本次对源码 before/after 记录进行了相等性核对。STATUS 还记录了 ZIP 与原始清单保全；**本审计没有重新下载/解压该 ZIP**，不声称独立完成整包逐字验证。

### 3.2 边界拒绝是成果的一部分

源码保留对余额、mask、后继、声明 owner 已核验、声明执行迁移、目标授权、不同 emission/cost 的拒绝。一个合法 64 位先验在观察后可产生超过 64 位的精确后验：旧头可以表示该内部结果，但若作为新头输入违反原输入边界，重基必须拒绝，不能悄悄舍入。源码与负控都保留了这个差异。

来源：[有限额度理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/FINITE_OBSERVATION_THEORY_ZH.md)；
[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/tools/hcsn/binary_stopping_field_20261231/finite_observation.py)；
[完整资格源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/tools/hcsn/binary_stopping_field_20261231/qualify_finite_observation.py)；
[原 protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/PROTOCOL.json)；
[结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/RESULT.json)；
[执行 receipt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/EXECUTION_RECEIPT.json)；
[执行 terminal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/EXECUTION_TERMINAL.json)；
[额度反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/QUOTA_COUNTEREXAMPLE.json)。

## 4. 有限终端效用：超出“猜对类别”的实质推广

终端动作 a 在两个隐状态下有固定效用 u(a,0)、u(a,1)，可以为负。给定信念 b，
G(b)=max_a[b u(a,0)+(1−b)u(a,1)]
是当前停止价值；完全信息上界
F(b)=b max_a u(a,0)+(1−b)max_a u(a,1)。
D=F−G 是非负凹分段线性函数，端点为 0。若正观察成本 c 已固定，D≤c 的位置不能获得严格继续优势；D>c 给出有限内部候选窗口或空窗口。源码用精确有理不等式构造窗口，没有靠浮点网格猜阈值。

**本次阅读的 theorem、field.py、oracle.py 与 qualify.py 在这个限定模型内未发现实质代数冲突。** 独立 oracle 自建赔率和稠密方程，枚举停止/观察策略，不调用 candidate solver。实际例子内部状态最多 5；runtime 的 31 状态上限不等于已全范围测试。A≤16、输入 32 位、约分后有理数位宽、操作与工件尺寸等预算仍是实用范围；约分后位宽上限也不能被误写成每次乘积临时值都绝不超过该位宽。

原结果是 15 头、44 行、166 个 Q；其中 13 次直接编译、2 个参数变换。60 个新稠密参考系统、16 个保留策略残差复用，后者不算新线性求解。44 次正常 forward、88 次已存状态 observe 尝试中 14 成功、74 终止拒绝；41 个显式负控、15 次同进程保存/恢复。policy_evaluate 实际 10 次，包括 9 次正向与 1 次预算拒绝。记录的 qualifier 内部耗时约 13.266269409 秒，README 的外层耗时约 13.583527565 秒，两个计时窗口不能混用。资源声明为单 CPU affinity、180 秒 CPU、2 GiB 地址空间和 nice 19；本次审了声明与结果，未逐字读取该外层 launcher。

### 4.1 两个“直接参数变换”不等于学习新能力

对 α>0、依隐状态而不依动作的 v，令
u′(a,H)=αu(a,H)+v_H，c′=αc。
后验对隐状态常量的条件期望是鞅，因此所有 Q 同时按
Q′(b,a)=αQ(b,a)+b v₀+(1−b)v₁
变换，最优策略不变。这是精确的目标重参数化。

实际两个变换分别包含负平移及 α=2 的正仿射变化，均有新目标身份。记录明确 same_objective_improvement=false。不能把“无需重新策略求解得到新 Q”写成“在原目标上更有用”，也不能把改目标后更大的数值当收益。

历史 TERMINAL_UTILITY_EXTENSION 文档保留了实现前的理论状态；当前实际 15 头记录已经补上实现和有限资格。正确做法是并列日期/身份，而不是把历史文档改写成当时就已执行。

来源：[终端效用扩展理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_arbitrary_prior_stopping_20261231/TERMINAL_UTILITY_EXTENSION_ZH.md)；
[有限效用实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/tools/hcsn/finite_utility_stopping_20261231/field.py)；
[独立 oracle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_finite_utility_stopping_20261231/oracle.py)；
[资格程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_finite_utility_stopping_20261231/qualify.py)；
[原资格结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_finite_utility_stopping_20261231/QUALIFICATION.json)；
[README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_finite_utility_stopping_20261231/README_ZH.md)。

## 5. 多观察通道：有效的下一层理论，但还不是已闭合实现

多通道稿把动作扩成“停止或选择观察通道 j”。一个核心限制是各通道似然比可共同写成 r 的正整数次幂 r^{d_j}，r>1 为有理数，d_j 为正整数。这是**可公度的赔率格点条件**，不等于对任意多个 LLM/MCP 概率都成立；不能用浮点 log 拟合把条件强行满足。给定同一静态隐变量与通道后，观察还必须满足规定的条件独立分布。

正的最小观察成本与完全信息差 D 仍给出有限 envelope。即使通道可自适应选择，有限窗口与统一方向概率下界保证所有表策略 proper。更远的 d_j 跳跃要求保留真实后继和边界，不能只验证当前最优路径。

两个复杂度变化在稿中是正确而重要的：
1. 多通道动作会切换，不能继续用单通道“最多 N+1 次策略评估”；
2. 转移不再一般是三对角。有限策略数量可界为各行允许动作数的乘积，粗界 (m+1)^N；固定块长下有收缩，不等于 Bellman 一步总是严格压缩。

### 5.1 H/M 缓存何时可以支持目标编辑

给定旧策略及固定观测模型，把终端吸收概率和各通道占用次数分别保存为
H=(I−P)^{-1}B，M=(I−P)^{-1}C。
这样旧策略在新终端效用/成本下的价值是这些统计的线性组合。这是复用充分统计的实际数学价值。

但“无新线性求解直接编辑”仍需同时满足：
- 新 continuation envelope 包含在已保存窗口内；
- 观测模型、状态解释、边界与旧缓存身份一致；
- 缓存的线性方程、非负性、完整边界确实通过；
- 新任务身份单独绑定；
- 对**全部行、全部允许动作**检查新 Bellman 最优性，不能只验证初始行或原已选动作；
- 若规范 tie-break 改变最终执行策略，原策略的占用统计只能作为原策略 witness；不能悄悄宣称它也是新规范策略的真实占用统计。

本次完整读 THEORY，查到该研究目录只有 THEORY 和 INDEPENDENT_REVIEW 两项，且 tools/hcsn 列表中没有对应多通道模块。**这支持“本次实际读取范围内仍是理论”的结论，不是扫描全仓后的全局不存在证明。** 没有该多通道实现的执行记录可以借用有限效用 15 头或有限额度 6,328 项资格。

来源：[多观察通道完整理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_multi_observation_parameter_field_20261231/THEORY_ZH.md)。

## 6. 与 NDU、物理成本和 BP 的真实距离

### 6.1 停止效用与完整 NDU 不能等同

这批停止头优化的是已知观察模型下的固定终端效用减正观察成本，或其有额度版本。NDU_FBSDE_SPEC 另有偏好/效用动态、噪声条件矩、层级守恒、独立外部目标、真实成本与未来窗口证据。规范自身明确“文档闭合不等于实现闭合”，并没有把某个精确停止表当作完整 NDU 解。

规范还区分 U、Z 与参数梯度：Z 的协方差校正是对噪声响应的条件回归量，不自动等于 dU/dθ；离散工具调用也不能假设可微。训练章节保留 AdamW 等默认参数，它们是规范，不是这次停止头的新实验结果。因而不能由“编译和编辑阶段不用网络 BP”推成“表征、观测模型、效用校准乃至基础模型从零学习都不需要 BP”。

### 6.2 应怎样计 useful work

本 cut 最可核实的工作量，是在明确任务模型内计算/校验新精确表、条件未来等价或有界可用动作。它可以成为候选有用工作的**内容**，还不能单独成为净收益或可支付奖励：

- 任务效用必须来自独立、固定的外部结果，不能让产物自己定义一个更好看的目标。
- 求解、加载重建、逐行验证、序列化、存储、迁移、撤销和重新计算都要计入成本。loader profile 不同会改变实际成本。
- 保存/回读同一进程不能替代真正冷启动、进程崩溃恢复、当前撤销前沿和 owner 原子采用资格。
- 固定参数、固定已知模型的重复确定性求解可能是验证工作或冗余副本；不能按重复次数自动计新增边际效用。
- 真实并行 Cell 的干扰、共享资源、信用分配与反事实覆盖没有由这几份表头结果解决。
- 比较新旧策略必须维持同一外部目标、预算和有效性范围。目标正仿射变换及等价重基应报告等价，不能报告胜过原 oracle。

规范对状态闭合也有明确要求：必须比较保留状态与额外历史/优化器/细状态对未来结果的预测能力；少量 probes 误差小不证明精确 Markov 充分性。字段自己制造奖励再预测该奖励，只能证明一致性，不能证明独立效用识别。

来源：[NDU_FBSDE_SPEC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/docs/learning/NDU_FBSDE_SPEC.md)。本次读取该文件标题结构及前 342 行，包括坐标/闭合、数据 lineage、成本、失败回滚、资格门；没有声称完整重审全文件的后续内容。

## 7. 还差哪些最小工作，不能如何越级

| 缺口 | 可以直接复用的本 cut 成果 | 下一项可审、可失败的工作 |
|---|---|---|
| 已知模型到授权真实轨迹 | 精确任务/runtime/输入身份、可拒绝的预算、已有普通可见事件采集链 | 从合法可见历史定义观测及缺失机制；独立校准 p 或多通道模型；训练 permission 与读取 permission 分开 |
| 任意 prior / 当前状态 | 精确赔率轨道、有限额度状态与条件未来重基 | 同一实际 owner 提供不可倒退的当前行/剩余数，并验证事件因果前缀；拒绝合法旧行重放 |
| 多通道无求解编辑 | H/M 条件定理、完整 Bellman 核验条件 | 冻结独立有限实现与完整失败控制；记录所有新窗口越界、缓存不兼容、tie-break 占用差异 |
| 物理 NDU 成本 | h 显式、V=S−cT、调用计数 | 绑定同一实测时钟/计费单位与迁移成本，区分模型一步成本和多 Cell 并发墙钟 |
| 真实收益与 BP 对照 | 精确解作为该小模型 oracle | 对未参与选型的实际目标进行预算匹配的比较；保留不改善/退化；不能把 oracle 一致当学习获益 |
| 原生采用 | 各 Python profile 独立 source/runtime/schema 与拒绝门 | 在已有 owner 合同中显式注册、验证、提交、回滚；不能因 codex-rs 本 cut 无变化宣称新的桥已上线 |
| 分布扩展和 foundation model | 条件未来/目标编辑的局部模块 | 新表征学习、跨任务语义与覆盖、长期遗忘、可靠路由、真实外部效用仍需各自证据 |

这个表不是要求新建另一套训练平台。优先复用现有 Cell/Memory/parameter owner、已有观测适配器和独立采用合同；数学头的“accepted”只能保留其原数学含义，不升级为读、训练、网络、迁移或采用授权。

## 8. UNKNOWN 与未验证内容必须保留

CLOUD_STATUS 的原请求标识为 hcsn-f7fe-arbitrary-prior-colab-v3。记录计划已写、发送与同幂等身份恢复，但 H 返回 tunnel_client_not_connected；allocation、execution、release 均 UNKNOWN，原结果工件未确认。本次没有重排队、换身份、重新运行或推测该任务终态。

本次未下载 ZIP 整包、未逐字读多通道独立审阅、未重新运行任何 oracle、没有新冷进程、native 或实际 Agent/MCP 样本。RESULT 数值与时间是已有冻结记录，本审计的新增证据是**源码逻辑与记录口径的独立核对**。

## 9. 实际阅读范围与引用方式

所有引用固定在 a968。READ_SCOPE.json 给出每个实际读取文件的 Git blob、完整/选段/结构解析范围及未执行状态。主要理论、64 位 arbitrary_prior/arbitrary_solver、finite_observation、finite_utility field/oracle/qualify 以及有限额度 qualifier 均逐段阅读。32 位 field.py 读取了类型/约束及完整 LoadedHead 后段，但未在本轮完整重读中间 compiler/parser；其加载不求解结论也由 profile 对账与原记录交叉支持。

有限额度 RESULT 的 526 KB 文本已经完整取回并解析；核对数组大小、所有 accepted、显式计数与 before/after 源身份相等，未把这个读取行为记为 6,328 次新科学检查。目录列表只支持本次列出命名空间的观察，不能代替全仓语义搜索。

**最终判断：** 已经有可复用的精确小模型编译、条件未来与有限目标编辑工具，并且本次把“理论存在”推进到两组真实有限资格。尚未有证据把它们提升为任意用户轨迹的可靠学习系统、真实净 useful work 或通用 BP 替代。保留这些边界，才能把下一次原生接线与真实任务实验做成可判定的增量。

