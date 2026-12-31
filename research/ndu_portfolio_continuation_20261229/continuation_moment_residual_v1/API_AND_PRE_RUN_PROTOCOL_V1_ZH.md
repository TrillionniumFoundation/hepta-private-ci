# MomentBox 与完整 critic 残差核心：源码合同

## 1. 当前状态

SOURCE_ONLY，候选导入、调用、P256 根、参考根、Decimal、神经网络、native 与数据校准次数均为 0。本目录不包含正式科学启动命令，不授权模型、数据、provider 或 Git 操作。旧鲁棒 TV、有限树、参数更新及实际负结果不改。

运行依赖只有三份逐字 P256 原件与本目录七份新 Python。文档、原数学、独审和原源身份单独保存在 basis；basis 中的 Python 不是运行依赖。冻结清单同时给相对路径、完整原来源、字节、行数与 SHA256。每个逻辑阅读组严格少于 500 行，历史文稿不按零行压缩包隐藏。

## 2. 三个公开接口

| 接口 | 输入 | 成功输出 | 不能据此声称 |
|---|---|---|---|
| moments.backup | MomentBox、DeterministicFee、Attempt | 一个严格向外备份及两个矩极值包围 | 真实外部矩已校准、费用已测量 |
| bindings.bind_critic | task SHA、max depth、完整节点 tuple、Attempt | 完整 critic SHA 与各动作 context SHA | 动作矩、费用已准入或取得执行权 |
| residual_solver.residual_bounds | ResidualProblem、Attempt、可选完整 policy tuple | 全节点 E+/E−、同一完整 policy、根价值与 regret 上界 | 自动策略是真实最优、自然覆盖、可执行 owner 批次 |

成功调用返回 `(result, attempt_record)`。只有 `invoke` 的最后工作门通过后，该二元组才返回。结果中 `authority` 恒为 `DENY_ALL`，`natural_population_coverage` 和 `actual_host_fee` 恒为 null。

调用者持有一个共享的 `work.Deadline`，为每次公开调用创建新的 `work.Attempt`。不能重复使用已开始的 Attempt。Deadline 可接已有外层的 monotonic 绝对时点，且不能由此放宽本 core 的 120 秒上限；同一到期对象永久拒绝后续科学入口。

## 3. 输入格式与域

只接受本封存模块的确切 dataclass 名义类型。所有有理端点必须是确切 `fractions.Fraction`，规范化后的分子绝对值和分母各≤256 bit；float、bool、其他数值代理不作隐式转换。None 表示未知，不能转换成零。

MomentBox 的四字段依次为 mean_lower、mean_upper、second_lower、second_upper。原始区间须有序；再与平均值 [−4,0]、第二矩 [0,16] 相交，并按精确矩域检查。第二矩不是 variance，不能把已中心化方差放入 second 字段。

DeterministicFee 的 lower、upper 是同一真实确定费用的区间。实际费用闭域固定 [0,1/32]；原始区间与之相交，空则拒绝。它没有随机费用标志，也不接受一个独立随机费 law。若费用取决于后继，必须另建包含净 continuation 的正确任务，不能调用此合同并漏掉协方差。

TerminalBox 描述已到叶子的 payoff 区间；与 [−4,0] 相交后必须非空。叶子不再隐式求逆。critic 本身必须已在盒内，不替调用者投影或改变其目标身份。

ResidualProblem 的 nodes 为非空 tuple，root 为 0，最大 127 节点。maximum_depth 为确切整数 0–4；每内部节点最多 4 个动作，全树最多 64 动作，每动作最多 8 个 child。每个非根 child 恰有一个父引用；循环、共享节点、孤立分量、root child、空内部动作和超深都拒绝。所有内部节点必须早于 max depth，叶子可以较早结束。

ResidualAction.name 为 1–48 个 ASCII 字母、数字、下划线或短横线，在同节点内唯一。children 是有序 tuple，顺序参与身份；不按值重新排列或重标签。

完整给定 policy 必须是与 nodes 等长的 tuple：叶子项 None，内部项为合法确切整数。未给 policy 时，按每个节点已包围的一步 critic 备份下端选择第一最大动作；这不是另一次求真正最优值的 DP。

## 4. critic 身份与任务真实性

先用 `bind_critic` 从完整结构和值生成身份；动作的 moments/fee 可以在这一步暂缺，因为它仅返回元数据。输出明确标记 `moment_or_fee_validation_performed=false` 且 value=null。

然后每个动作的 TargetMoments 填入同一 critic SHA 及相应 context SHA。residual_bounds 重新独立生成身份并逐项核对；在任何 P256 备份前完成全部结构、policy、矩、费用和绑定检查。

任务摘要由外部冻结任务提供。本模块不会仅因字符串合法便认证其来源；完整 critic 摘要也不证明统计样本、条件过滤族、真实后继集合或费用真实。成功数值结果严格条件于所有输入外界均覆盖同一任务。

更换任一节点 critic 值会改变完整身份；重用旧 TargetMoments 会被拒绝。若调用者将全部身份重新生成，必须同时取得新冻结 critic 的真实矩界或已有共同有效事件；内部一致性不能替代此统计步骤。未知覆盖保持 null。

## 5. 输出细节

所有严格数值端点以整数单位字符串和 `denominator_bits=256` 输出。有理输入用 numerator/denominator 十进制字符串输出。没有将二进制64显示小数当精确结果。

矩极值 lower 的 A 若为无理数，记录其类型和有理 radicand；不会输出一个号称精确的有理 A。备份记录经过支持闭域相交的 phi_min、phi_max、收费 rhs 与最终 value。

树结果包含全部节点、动作备份、节点层数、完整策略、终端区间、E+/E− 上包络。`E_plus` 和 `E_minus` 为 [0,bound]，不声称 exact residual。

`policy_lower_units` 与 `optimal_upper_units` 分别为真实同一策略值的下界与真实最优值的上界。`root_or_subtree_regret_upper_units` 利用同一精确 critic 抵消得到；它不强制等于两个价值端点之差。叶子与内部节点都采用同一规则。

所有节点完成、动作完成计数正确、算术工作门及 deadline 终门通过之后才返回完整 policy。失败时没有已计算节点的“部分可用计划”。

## 6. 工作上界及有限整数规模

| 项 | 单次完整树调用的上限 |
|---|---:|
| moment boxes / inverse entries | 64 / 64 |
| risk values / external sqrt entries | 128 / 128 |
| inverse point calls / iterations | 128 / 16384 |
| h evaluations | 16448 |
| cosh terms / log terms | 1315840 / 2105344 |
| integer square roots | 98944 |
| 新 attempted 账本总量 | 8192 |

endpoint validations≤765，取 127 个 critic、最坏 254 个终端端点及 384 个矩/费端点的保守和。由于真正历史树有 n−1 边，child 总扫描实际比独立的 64×8 更紧；仍使用明确有限的类别帽，不把差额当已发生工作。

每个原始有理端点≤256 bit；常量裁剪与除以 4 至多增加 2 bit。第二矩减均值平方的中间分母至多约 3×256+4 bit，分子在固定绝对值域中仅多常数 bit；送入原 `f.rational` 的整数远低于其 4096-bit 门。P256 的原向外运算与级数循环另按原门，未放宽。

账本类别名区分 attempted 与 completed：tick 先计数再检查；被拒那一次计入；completed_actions/nodes 仅在成功完成对应步骤后计。原算术 WORK 差分只在冻结单线程、不 reset、不被外部调用干扰的上下文有含义。它不是全部 Python/CPU 工作的计价模型。

`elapsed_host_seconds` 的范围为本公开调用 begin、输入验证到最终门，包含其中的结构、哈希、矩处理与结果对象构造；不包含模块导入、外部输入对象构造、Attempt.record 的外部序列化/保存、运输或 caller 其他工作。该字段不代替完整费用；完整 host/native/model 费用仍 null。

## 7. 拒绝、超时与保留

未知输入用 UNKNOWN_INPUT；精确空矩集用 EMPTY_MOMENT_SET；输入类型/结构/身份错误用 INPUT_REJECTED；工作帽用 WORK_LIMIT；已进入算术但没有证明包围的错误用 NOT_ENCLOSED。原错误类型/message 与阶段保留在 Attempt。

普通错误抛 `MomentFailure`，其 root/policy/gap 均为 None。读取算术差分若出现普通异常，单列 retention_error，不覆盖原失败。显式 `except TimeoutError: raise` 保留外部 deadline；原父 core 的吞 timeout 缺陷不继承。

本 core 不写文件。未来资格/运输要在调用前保存 entered 与输入身份，调用后或失败路径保存 Attempt；保留本身失败应作为 secondary，不能覆盖 primary。源级合同不把尚未实现的外部保留器说成已通过。

Deadline 是持久 cooperative 门，每个新 primitive 前后及结构步骤检查。原 P256 primitive 内有固定循环帽，但不保证任意操作系统调度下 120 秒精确抢占；正式运输还必须提供整树截止与已停止进程后收取。当前没有运输运行。

## 8. 后继资格与禁止外推

后继独立资格需要覆盖两个 A 分支、空矩集的精确判断、固定子支持的保守范围、fee 次序、不同叶深、非拓扑编号、同一 complete policy、identity 与 timeout failure。必须先封存候选原输出，再导入独立参考；参考的 Decimal 容差只用于交叉检查，不取代原 P256 outward 证明。

本 core 不包含 confidence-radius/采样/缺失补全数据流，不给自然校准声明，不重算既有实验，不修改旧偏好或价格。其结果只能作为后续真实条件校准与付费决策接口的一件数值组件。
